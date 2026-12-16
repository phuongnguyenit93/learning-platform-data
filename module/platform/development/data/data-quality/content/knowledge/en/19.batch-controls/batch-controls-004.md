# Checking Data Before and After Transformations

## Lesson Objectives

An ETL/ELT pipeline can finish successfully while transformed results remain wrong: a `JOIN` multiplies records, a filter drops valid transactions, retry handling double-counts revenue, normalization turns valid values into NULL, or an aggregation sums two tenants' money into one bucket.

In the **DATA_QUALITY** module, quality control goes beyond format checks. You must prove **completeness, validity, accuracy, consistency, uniqueness, and timeliness** **before, during, and after every transformation**. For batches, that requires evidence on **row counts, key sets, values, partitions, lineage, exclusion rules, and downstream release eligibility**.

This lesson belongs to the **Batch Controls** chapter, titled **"Checking Data Before and After Transformations."** Examples focus on an order pipeline from source data to checked target tables, with error rows quarantined to protect reports.

After this lesson, learners can:

1. Establish **input/output contracts** and invariants for `deduplicate`, version selection, filtering, normalization, `JOIN`, calculation, and aggregation.
2. Distinguish **raw rows**, **event versions**, **canonical business keys**, **accepted**, **quarantine**, **published rows**, and **expected manifests**.
3. Perform **before–after** controls on counts and values without assuming every transformation preserves `COUNT(*)`.
4. Detect **join fanout**, missing references, mapping-induced NULLs, monetary total mismatches, and duplicates/replays; classify outcomes as **PASS/WARN/HOLD/BLOCK**.
5. Write **PostgreSQL** SQL executable continuously over a synthetic dataset of 16 raw rows, 12 canonical orders, and 4 quarantined error orders.
6. Use **Java 17+** to verify conservation conditions on the same batch and distinguish **reconciliation PASS** from **publication gate HOLD**.
7. Design alerts, audits, snapshots, and reprocessing workflows when transformations alter data unexpectedly.

## 1. How Pre/Post-Transformation Checks Differ from Field-Level Checks

**Field-level validation** answers: "Is `quantity` valid?" or "Is `customer_id` missing?" **Transformation control** also asks:

- **Is the input complete?** Are manifests, watermarks, or frozen source snapshots present?
- **How many business units enter each step?** Is one raw row an order or a CDC event?
- **Is the transformation allowed to change row counts?** If so, why, and is there an accounting ledger?
- **Which records were lost, multiplied, or quarantined?**
- **Do output values conserve quantities that must be conserved?**
- **Is the result reproducible from the same data, policy, and reference snapshot?**
- **After a technical success, are consumers permitted to use the output?**

A batch is considered **controlled**—not merely **executed**—when every change is explained by rules and remaining discrepancies are detected, classified, and handled.

### 1.1. Data Layers Do Not Share the Same Grain

| Layer | Grain | What to check |
| --- | --- | --- |
| **Raw intake** | One physical delivery in staging | `raw_row_id`, offset, timestamps, schema, retries. |
| **Versioned events** | One `(tenant, business_key, source_version)` | Payload conflicts and technical duplicates. |
| **Canonical current state** | One `(tenant, business_key)` at snapshot | Latest version, authoritative source, no duplicate keys. |
| **Validated/classified** | One business key with defined outcome | Rule findings, evidence, reference scope. |
| **Accepted target** | Business key eligible for curated layer | Exact key set, valid values, idempotency. |
| **Quarantine** | Held business key with reason and lineage | No silent drops; reprocessable. |
| **Aggregated mart** | e.g., `(business_date, tenant, currency)` | Counts and sums within proper scope, no fanout. |
| **Published snapshot** | Snapshot/version served to consumers | Quality gates, SLA, lineage, correction versions. |

**Never compare `COUNT(raw)` directly to `COUNT(curated)` and conclude data is missing.** If raw includes retries, superseded CDC versions, and four intentionally quarantined error records, a lower output count is expected. However, **every reduction must reconcile**.

### 1.2. Three Control Stages

**Pre-control:** verify source, manifest, schema, keys, versions, references, and authorization before transforming.

**In-process control:** verify cardinality, mappings, record counts across steps, and outcomes produced during execution.

**Post-control:** reconcile key sets, records, quantity/amount totals, quarantine, and downstream state; evaluate gates on a **stable output snapshot**.

All three stages must share the same **batch_id, source_snapshot_id, business_date, tenant, currency, rule_set_version, and as_of**. Never take source totals at \(T_1\), compare against a target still mutating at \(T_2\), and blame transformation errors without snapshot isolation.

## 2. Designing Invariants Matched to Transformation Type

An **invariant** is a condition expected to remain true or explainable after a step. Not every invariant is "equal counts."

| Transformation | Can cardinality change? | Invariant to check |
| --- | --- | --- |
| `CAST`/one-to-one normalization | Normally no | Business key sets match; values/units match contract. |
| `DEDUP` technical retries | Yes | `raw = valid unique technical events + exact retry rows`. |
| Select current source version | Yes | One authoritative business key/version; no stale version picked. |
| Business `FILTER` | Yes | `input = retained + excluded`, cataloged exclusion reasons. |
| One-to-one `JOIN` | Should not | Each parent matches 1 reference, or emits missing/multiple outcome. |
| Intentional one-to-many `JOIN` | Yes | Children/parent per contract; never sum parent money across fanout. |
| `VALIDATE` | Should not drop keys | `classified = accepted + rejected + held` by business key. |
| `AGGREGATE` | Yes, by group | Total orders/amounts on eligible source match grouped output. |
| `UNION` two sources | Yes | Source lineage retained; cross-source dedup per explicit policy. |
| External `ENRICH` | Risk of NULL/fanout | Separate missing references, multi-matches, and non-applicable records. |
| `PUBLISH` | Can exclude approved quarantine | Accepted counts/keys/totals accurate, unpublished status tracked. |

### 2.1. Count Conservation Algebra

A pipeline moving raw → technical versions → current-state → classified:

\[
N_{\mathrm{raw}}
=N_{\mathrm{versioned}}+N_{\mathrm{retry\_copies}},
\]

\[
N_{\mathrm{versioned}}
=N_{\mathrm{canonical}}+N_{\mathrm{superseded\_versions}},
\]

\[
N_{\mathrm{canonical}}
=N_{\mathrm{accepted}}+N_{\mathrm{quarantined}}+N_{\mathrm{held}}.
\]

These equations hold **only when** groups are non-overlapping at the defined grain, no data is dropped unclassified, and no rows are multiplied by `JOIN`s.

For the example batch:

\[
16=14+2,\qquad 14=12+2,\qquad 12=8+4+0.
\]

This is a **step-by-step row ledger**, not an assumption that all 16 raw rows are 16 distinct orders.

### 2.2. Conditional Value Conservation

If `reported_amount_vnd` is copied unaltered from the 12 canonical rows into the two branches:

\[
\sum_{\mathrm{canonical}}\mathrm{reported\_amount}
=\sum_{\mathrm{accepted}}\mathrm{reported\_amount}
+\sum_{\mathrm{quarantine}}\mathrm{reported\_amount}.
\]

In the fixture:

\[
3,390,000=2,540,000+850,000\quad\text{(VND)}.
\]

This is **conservation of source-reported amounts**; it **does not prove every amount is business-accurate**. A record with `quantity × unit_price = 300,000` yet reported amount **350,000** still enters the raw/canonical sum; it must be flagged **AMOUNT_MISMATCH** and quarantined.

For currency conversion, tax, discount, or unit normalization, **do not enforce raw equality if the contract transforms numbers**. Instead verify **conversion formula, rate source, timestamp, rounding, counts, and explainable deltas**.

### 2.3. Key-Set Conservation

Let \(K_{\mathrm{in}}\) be the current-state key set and \(K_A,K_Q,K_H\) be accepted/quarantine/hold:

\[
K_{\mathrm{in}}=K_A\cup K_Q\cup K_H,
\]

\[
K_A\cap K_Q=K_A\cap K_H=K_Q\cap K_H=\varnothing.
\]

**Count equality does not replace key-set equality.** Two 12-row tables where the second lacks O012 and adds O999 are still invalid. Likewise, monetary totals can match when two erroneous records cancel out.

## 3. Required Metadata for a Batch Control

An accountable control should carry:

| Field | Example | Purpose |
| --- | --- | --- |
| `batch_id` | `BATCH-20261209-01` | Batch identifier. |
| `business_date` | 2026-12-09 | Business partition. |
| `source_snapshot_id` | `src-orders-20261209-v1` | Immutable input set. |
| `manifest_id/version` | `manifest-v1` | Evidence of expected record counts. |
| `source_as_of` | 08:00 VN time on Dec 10 | Avoids reading future events on replay. |
| `tenant / source_system` | A, B / POS | Namespace and business grouping. |
| `grain` | `(tenant_id, order_id)` | Prevents fanout/false duplicate counts. |
| `source_version_key` | `source_version` | Picks current record after CDC/replay. |
| `reference_snapshot` | `product-catalog-v1` | Point-in-time reference table selection. |
| `rule_set_version` | `dq-batch-v1` | Validity conditions and NULL handling. |
| `input/output_count` | Raw, versioned, canonical, accepted, rejected | Pipeline ledger. |
| `input/output_amount` | VND per tenant | Value conservation check. |
| `quarantine_reason` | `AMOUNT_MISMATCH` | Prevents bad rows from disappearing. |
| `run_id` | `DQ-RUN-004` | Audit and retry linkage. |
| `gate / approval_ref` | PASS, HOLD, BLOCK | Release eligibility. |
| `published_snapshot_id` | Approved release version | Prevents silent overwrites of old reports. |

A **technically successful** run can still receive `HOLD` because four orders are quarantined. Only when consumers explicitly allow **partial publish** under clear scope and critical rules pass can the 8 accepted orders be published with labels.

### 3.1. Source Manifest vs. Output Data

Suppose the source manifest declares **6 orders for A and 6 for B**, with total **reported amounts** of **1,350,000** and **2,040,000 VND**. That is a verifiable claim about **what the source sent**, not proof that monetary calculations are business-valid.

Pre-transformation checks compare the **canonical source snapshot** against the **independent manifest**. Post-transformation checks compare **accepted + quarantined** against **canonical**, never using accepted counts to regenerate expected counts.

Without a manifest, you cannot infer "all data arrived" simply because ETL finished or `COUNT(*)` stayed constant across two steps.

## 4. Result Statuses That Must Stay Separate

| Status | When | Handling |
| --- | --- | --- |
| **ACCEPT** | Complete fields, valid, formula matches, exactly 1 reference match. | Eligible for curated layer after gate. |
| **MISSING_CUSTOMER** | Required customer ID missing. | Quarantine or HOLD per contract. |
| **INVALID_QUANTITY** | Quantity NULL/0/negative where >0 is required. | Quarantine, fix at authoritative source. |
| **INVALID_AMOUNT_DOMAIN** | Unit price/amount missing or out of domain. | Quarantine, never auto-fill 0. |
| **AMOUNT_MISMATCH** | Reported total differs from `qty×unit_price` per contract. | Reconcile tax/discount/source. |
| **UNKNOWN_PRODUCT** | No matching product by tenant/time. | Quarantine, inspect catalog and scope. |
| **AMBIGUOUS_PRODUCT** | Multiple product references effective concurrently. | BLOCK reference config, never pick randomly. |
| **CONFLICTING_RETRY** | Same event+version yet different payload. | BLOCK input gate, verify source sequence. |
| **MISSING_MANIFEST** | Expected source lacks evidence. | HOLD, never auto-PASS completeness. |
| **NOT_APPLICABLE** | Rule does not apply to defined record. | Label explicitly, never silently FAIL/PASS. |
| **UNKNOWN_EVIDENCE** | Insufficient evidence to conclude PASS or FAIL. | HOLD, never "coalesce infinity" past the gate. |

**One record can have multiple findings.** To simplify counting here, `classification` assigns one **primary status** by priority order, while production should store a `(key, rule_code, severity, evidence)` table for all evaluated rules so secondary errors on the same record are never hidden.

## 5. PostgreSQL Example: From 16 Raw Rows to 8 Accepted + 4 Quarantined

The dataset and thresholds below are completely **synthetic**. Examples use **PostgreSQL**, executed sequentially in the **same session** since temporary tables and views are created.

**Scope:** business date **2026-12-09**, tenants **A/B**, currency **VND**, current-state table where each `(tenant_id, order_id)` has one active row. Evaluation as-of is **2026-12-10 08:00 Vietnam time**.

**Data flow:**

- **12 current-state source orders:** 6 per tenant.
- Plus **2 older versions** of O009/O010 (tenant B), kept in CDC history yet outside current state.
- Plus **2 same-payload retries** of O002 and O007.
- Total **16 raw rows**, **14 unique event versions**, **12 canonical orders**.
- Four failing orders: O004 unknown product, O005 quantity 0, O008 missing customer, O011 wrong monetary formula.
- Output: **8 accepted**, **4 quarantined**.

### 5.1. Independent Source Manifest

~~~sql
CREATE TEMP TABLE batch_manifests (
    source_snapshot_id text NOT NULL,
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    expected_orders bigint NOT NULL CHECK (expected_orders >= 0),
    expected_reported_amount_vnd numeric(18,0) NOT NULL
        CHECK (expected_reported_amount_vnd >= 0),
    manifest_version text NOT NULL,
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (source_snapshot_id, business_date, tenant_id)
);

INSERT INTO batch_manifests VALUES
    ('src-orders-20261209-v1',DATE '2026-12-09','A',
     6,1350000,'manifest-v1',TIMESTAMPTZ '2026-12-10 06:00+07'),
    ('src-orders-20261209-v1',DATE '2026-12-09','B',
     6,2040000,'manifest-v1',TIMESTAMPTZ '2026-12-10 06:00+07');
~~~

The source contract here specifies **current-state order count and total *reported* amount**, not raw CDC event count. Because business-invalid amounts can already exist at the source, **manifest sum matching does not replace amount validation**.

### 5.2. Creating the Raw Ingestion Table

~~~sql
CREATE TEMP TABLE raw_orders (
    raw_row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    source_version integer NOT NULL CHECK (source_version > 0),
    source_event_id text NOT NULL,
    business_date date NOT NULL,
    product_id text,
    customer_id text,
    quantity integer,
    unit_price_vnd numeric(18,0),
    reported_amount_vnd numeric(18,0),
    received_at timestamptz NOT NULL
);

-- Twelve current-state records sent by the source.
WITH seeds(
    tenant_id, order_id, source_version,
    product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd
) AS (
    VALUES
        ('A','O001',1,'P1','C001',2,100000,200000),
        ('A','O002',1,'P2','C002',1,300000,300000),
        ('A','O003',1,'P1','C003',3,100000,300000),
        ('A','O004',1,'P3','C004',2,150000,300000),
        ('A','O005',1,'P1','C005',0,100000,     0),
        ('A','O006',1,'P2','C006',1,250000,250000),
        ('B','O007',1,'P1','C007',2,200000,400000),
        ('B','O008',1,'P2',NULL,  1,200000,200000),
        ('B','O009',2,'P1','C009',3,150000,450000),
        ('B','O010',2,'P2','C010',2,120000,240000),
        ('B','O011',1,'P1','C011',1,300000,350000),
        ('B','O012',1,'P2','C012',4,100000,400000)
)
INSERT INTO raw_orders (
    tenant_id, order_id, source_version, source_event_id,
    business_date, product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd, received_at
)
SELECT
    tenant_id, order_id, source_version,
    tenant_id || '-' || order_id || '-v' || source_version::text,
    DATE '2026-12-09',
    product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd,
    TIMESTAMPTZ '2026-12-10 06:30+07'
FROM seeds;

-- Two historically valid older source versions, not current.
INSERT INTO raw_orders (
    tenant_id, order_id, source_version, source_event_id,
    business_date, product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd, received_at
)
VALUES
    ('B','O009',1,'B-O009-v1',DATE '2026-12-09',
     'P1','C009',1,150000,150000,
     TIMESTAMPTZ '2026-12-10 06:15+07'),
    ('B','O010',1,'B-O010-v1',DATE '2026-12-09',
     'P2','C010',1,120000,120000,
     TIMESTAMPTZ '2026-12-10 06:15+07');

-- Two technical retries with identical event ID, version, and payload.
INSERT INTO raw_orders (
    tenant_id, order_id, source_version, source_event_id,
    business_date, product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd, received_at
)
SELECT
    tenant_id, order_id, source_version, source_event_id,
    business_date, product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd,
    TIMESTAMPTZ '2026-12-10 06:40+07'
FROM raw_orders
WHERE (tenant_id,order_id,source_version) IN (
    ('A','O002',1),
    ('B','O007',1)
);
~~~

The raw table omits `UNIQUE(source_event_id)` because the fixture **intentionally includes retries** to show detection and reconciliation. In production, add an idempotency/delivery control layer separating raw receipt from canonical state.

### 5.3. Profiling Raw and Detecting Payload-Conflicting Retries

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT (tenant_id,order_id,source_version))
        AS distinct_versioned_keys,
    COUNT(DISTINCT (tenant_id,order_id))
        AS distinct_business_keys,
    SUM(reported_amount_vnd) AS raw_reported_amount
FROM raw_orders
WHERE received_at <= TIMESTAMPTZ '2026-12-10 08:00+07'
GROUP BY tenant_id
ORDER BY tenant_id;

CREATE TEMP VIEW version_integrity AS
SELECT
    tenant_id, order_id, source_version,
    COUNT(*) AS raw_copies,
    COUNT(DISTINCT ROW(
        source_event_id, business_date, product_id, customer_id,
        quantity, unit_price_vnd, reported_amount_vnd
    )) AS distinct_payloads
FROM raw_orders
WHERE received_at <= TIMESTAMPTZ '2026-12-10 08:00+07'
GROUP BY tenant_id, order_id, source_version;

SELECT *
FROM version_integrity
WHERE raw_copies > 1
ORDER BY tenant_id, order_id, source_version;
~~~

Results:

| Tenant | Raw rows | Versioned keys | Business keys | Raw reported amount |
| --- | ---: | ---: | ---: | ---: |
| A | **7** | **6** | **6** | **1,650,000 VND** |
| B | **9** | **8** | **6** | **2,710,000 VND** |
| **Total** | **16** | **14** | **12** | **4,360,000 VND** |

There are **two groups with `raw_copies=2`**: A/O002/v1 and B/O007/v1, each with `distinct_payloads=1`. This confirms they are **technical copies of the same source version** in the fixture.

**If `distinct_payloads > 1`, BLOCK pre-control** before selecting any record. Never use `ROW_NUMBER()=1` to silently drop a conflicting payload. In CDC, two **different `source_version`s** are not treated as retries even if they share `order_id`.

### 5.4. Selecting Current State Once by Version

~~~sql
CREATE TEMP VIEW canonical_orders AS
SELECT DISTINCT ON (tenant_id, order_id)
    tenant_id, order_id, source_version, source_event_id,
    business_date, product_id, customer_id, quantity,
    unit_price_vnd, reported_amount_vnd
FROM raw_orders
WHERE received_at <= TIMESTAMPTZ '2026-12-10 08:00+07'
ORDER BY
    tenant_id, order_id,
    source_version DESC,
    received_at DESC,
    raw_row_id DESC;

SELECT
    tenant_id,
    COUNT(*) AS canonical_orders,
    SUM(reported_amount_vnd) AS canonical_reported_amount
FROM canonical_orders
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

Current-state results:

| Tenant | Canonical keys | Reported amount |
| --- | ---: | ---: |
| A | **6** | **1,350,000 VND** |
| B | **6** | **2,040,000 VND** |
| **Total** | **12** | **3,390,000 VND** |

**Version selection rule:** O009/v2 (450,000 VND) and O010/v2 (240,000 VND) supersede v1 (150,000 and 120,000 VND). You cannot sum both versions as revenue from two independent orders.

`DISTINCT ON` here is safe only after **`version_integrity` confirms zero same-version payload conflicts**, the source has trustworthy version ordering, and the target contract is current-state. If policy requires event history or SCD Type 2, preserve versions and effective intervals separately.

### 5.5. Reconciling Canonical Against Manifest Before Proceeding

~~~sql
WITH actual AS (
    SELECT
        business_date, tenant_id,
        COUNT(*) AS actual_orders,
        SUM(reported_amount_vnd) AS actual_reported_amount
    FROM canonical_orders
    GROUP BY business_date, tenant_id
)
SELECT
    m.tenant_id, m.expected_orders,
    COALESCE(a.actual_orders,0) AS actual_orders,
    m.expected_reported_amount_vnd,
    COALESCE(a.actual_reported_amount,0)
        AS actual_reported_amount_vnd,
    CASE
        WHEN m.finalized_at >
             TIMESTAMPTZ '2026-12-10 08:00+07'
            THEN 'MANIFEST_NOT_FINAL'
        WHEN COALESCE(a.actual_orders,0) <> m.expected_orders
          OR COALESCE(a.actual_reported_amount,0)
             <> m.expected_reported_amount_vnd
            THEN 'SOURCE_NOT_RECONCILED'
        ELSE 'SOURCE_COUNT_RECONCILED'
    END AS source_gate
FROM batch_manifests m
LEFT JOIN actual a
  ON a.business_date = m.business_date
 AND a.tenant_id = m.tenant_id
WHERE m.source_snapshot_id = 'src-orders-20261209-v1'
ORDER BY m.tenant_id;
~~~

Both tenants yield **SOURCE_COUNT_RECONCILED**. Yet before writing a real target, you also need at least:

- A list of **all mandatory tenants/partitions** from an independent source contract, so a tenant lacking a manifest does not vanish from the query.
- Verification of **snapshot ID/hash**, source versions, and per-scope record counts.
- `COUNT(*) FILTER (WHERE distinct_payloads > 1) = 0` from `version_integrity`.
- Rules for source revisions/tombstones, timezones, and source offsets.
- Evidence of manifest finalization time and input observations through `as_of`.

This exercise starts with two manifests; this query alone cannot detect a **missing tenant C** if the real system required C yet omitted its metadata. That coverage check belongs at the orchestration layer.

## 6. Checking Lookups/References Before and After JOINs

### 6.1. Product Table Keyed by Tenant and Time

~~~sql
CREATE TEMP TABLE product_catalog (
    tenant_id text NOT NULL,
    product_id text NOT NULL,
    valid_from date NOT NULL,
    valid_to date,
    PRIMARY KEY (tenant_id, product_id, valid_from),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO product_catalog VALUES
    ('A','P1',DATE '2026-12-01',NULL),
    ('A','P2',DATE '2026-12-01',NULL),
    ('B','P1',DATE '2026-12-01',NULL),
    ('B','P2',DATE '2026-12-01',NULL);
~~~

Tenant A's O004 carries product `P3`, **absent from the catalog**, so it must receive finding **UNKNOWN_PRODUCT**. All other orders use P1/P2 for their respective tenants.

In production, an SCD/time-ranged reference table can hold **multiple non-overlapping versions** or erroneous **overlapping effective windows**. Before joining, lock **event business time**, namespace/tenant, and expected match count per contract. When an order needs one active product, it is valid only when `matches=1`.

### 6.2. Evaluating Reference Cardinality Without Fanout

~~~sql
CREATE TEMP VIEW classified_orders AS
SELECT
    c.*,
    ref.product_matches,
    CASE
        WHEN NULLIF(BTRIM(c.customer_id), '') IS NULL
            THEN 'MISSING_CUSTOMER'
        WHEN c.quantity IS NULL OR c.quantity <= 0
            THEN 'INVALID_QUANTITY'
        WHEN c.unit_price_vnd IS NULL
          OR c.reported_amount_vnd IS NULL
          OR c.unit_price_vnd <= 0
          OR c.reported_amount_vnd < 0
            THEN 'INVALID_AMOUNT_DOMAIN'
        WHEN c.reported_amount_vnd
             <> c.quantity * c.unit_price_vnd
            THEN 'AMOUNT_MISMATCH'
        WHEN ref.product_matches = 0
            THEN 'UNKNOWN_PRODUCT'
        WHEN ref.product_matches > 1
            THEN 'AMBIGUOUS_PRODUCT'
        ELSE 'ACCEPT'
    END AS outcome
FROM canonical_orders c
CROSS JOIN LATERAL (
    SELECT COUNT(*)::int AS product_matches
    FROM product_catalog p
    WHERE p.tenant_id = c.tenant_id
      AND p.product_id = c.product_id
      AND c.business_date >= p.valid_from
      AND (
          p.valid_to IS NULL
          OR c.business_date < p.valid_to
      )
) ref;
~~~

Using `CROSS JOIN LATERAL` with `COUNT(*)` and no `GROUP BY` makes the subquery return **one count row per canonical order**, even on zero matches. Hence `classified_orders` must contain **12 rows**, never multiplied by multiple product catalog versions.

This classifies the **primary status**; to store every finding per order, add a separate `rule_findings` table. Never replace `product_matches>1` with `ORDER BY updated_at DESC LIMIT 1` to arbitrarily sanitize overlapping references.

### 6.3. Inspecting Outcomes

~~~sql
SELECT
    outcome,
    COUNT(*) AS business_orders,
    SUM(reported_amount_vnd) AS reported_amount_vnd
FROM classified_orders
GROUP BY outcome
ORDER BY outcome;

SELECT
    tenant_id, order_id, customer_id, product_id,
    quantity, unit_price_vnd, reported_amount_vnd,
    product_matches, outcome
FROM classified_orders
WHERE outcome <> 'ACCEPT'
ORDER BY tenant_id, order_id;
~~~

Results:

| Outcome | Keys | Orders | Reported amount |
| --- | --- | ---: | ---: |
| **ACCEPT** | O001, O002, O003, O006, O007, O009, O010, O012 | **8** | **2,540,000 VND** |
| **UNKNOWN_PRODUCT** | O004 | **1** | 300,000 VND |
| **INVALID_QUANTITY** | O005 | **1** | 0 VND |
| **MISSING_CUSTOMER** | O008 | **1** | 200,000 VND |
| **AMOUNT_MISMATCH** | O011 | **1** | 350,000 VND |
| **Total quarantine** | O004, O005, O008, O011 | **4** | **850,000 VND** |

Order O011 has `qty=1` and `unit_price=300,000`, giving calculated amount **300,000 VND**, whereas source reported **350,000 VND**. Store **350,000** in quarantine so source numbers are preserved, and record the delta/formula in findings. **Never overwrite source reported to 300,000** without authority and adjustment policy.

### 6.4. When Is Row Reduction Valid?

Row count in `classified_orders` must **equal canonical orders** (12) because classification must not delete keys. When branching:

\[
12=8_{\text{accepted}}+4_{\text{quarantine}}.
\]

If a `WHERE outcome='ACCEPT'` filter leaves 8 rows without storing the remaining 4 in quarantine, that is **uncontrolled data loss**, even if all 8 accepted records are valid.

**A batch-wide quality gate may return HOLD due to four error records**, even when both branches reconcile accurately. "Routing properly" differs from "final data eligible to serve consumers."

## 7. Avoiding Join Fanout That Inflates Counts and Totals

Common scenario: a product labels table has **two languages** per product. Joining to orders at order grain without filtering locale turns every valid order into **two rows**.

~~~sql
CREATE TEMP TABLE product_labels (
    tenant_id text NOT NULL,
    product_id text NOT NULL,
    locale text NOT NULL,
    product_name text NOT NULL,
    PRIMARY KEY (tenant_id, product_id, locale)
);

INSERT INTO product_labels VALUES
    ('A','P1','vi','Sản phẩm A1'),
    ('A','P1','en','Product A1'),
    ('A','P2','vi','Sản phẩm A2'),
    ('A','P2','en','Product A2'),
    ('B','P1','vi','Sản phẩm B1'),
    ('B','P1','en','Product B1'),
    ('B','P2','vi','Sản phẩm B2'),
    ('B','P2','en','Product B2');

-- INTENTIONALLY WRONG: joins 2 locales without a locale key.
SELECT
    COUNT(*) AS joined_rows,
    SUM(c.reported_amount_vnd) AS inflated_reported_amount
FROM classified_orders c
JOIN product_labels l
  ON l.tenant_id = c.tenant_id
 AND l.product_id = c.product_id
WHERE c.outcome = 'ACCEPT';

-- RIGHT: selects consumer-specified locale.
SELECT
    COUNT(*) AS joined_rows,
    SUM(c.reported_amount_vnd) AS reported_amount
FROM classified_orders c
JOIN product_labels l
  ON l.tenant_id = c.tenant_id
 AND l.product_id = c.product_id
 AND l.locale = 'vi'
WHERE c.outcome = 'ACCEPT';
~~~

Results:

| Join | Rows | Total reported amount |
| --- | ---: | ---: |
| Without locale filter | **16** | **5,080,000 VND** |
| With `vi` locale filter | **8** | **2,540,000 VND** |

**The bug is not in `SUM`**, but in **changing the relation's grain**: from 8 order rows to 16 order×locale rows. If both locales are needed, store them as an **array/JSON labels field** or a separate child table, and never sum parent amounts after a one-to-many join.

### 7.1. Detecting Fanout Before Publication

~~~sql
WITH joined AS (
    SELECT
        c.tenant_id, c.order_id,
        COUNT(*) AS matched_label_rows
    FROM classified_orders c
    JOIN product_labels l
      ON l.tenant_id = c.tenant_id
     AND l.product_id = c.product_id
    WHERE c.outcome = 'ACCEPT'
    GROUP BY c.tenant_id, c.order_id
)
SELECT
    COUNT(*) AS accepted_order_keys,
    SUM(matched_label_rows) AS joined_rows,
    COUNT(*) FILTER (WHERE matched_label_rows <> 1)
        AS orders_with_fanout
FROM joined;
~~~

Output: **8 order keys / 16 joined rows / 8 orders_with_fanout**. Under a "one-to-one lookup" contract, this is a **BLOCK**, not revenue growth.

If a JOIN can drop unmatched parents, add a **left anti-join** to count missing lookups. `COUNT(DISTINCT order_id)` can hide fanout in counts yet **never fixes inflated monetary sums**; fix the join/cardinality logic first.

## 8. Materializing Post-Check Results Without Dropping Error Records

The demo writes two tables with unique keys:

- `curated_orders`: only the 8 **ACCEPT** orders.
- `quarantine_orders`: the 4 error orders with reason, source version, and original reported amount.

Production also needs **rule_findings**, immutable raw sources, owners, SLAs, transactions/outbox, business time, and reference snapshots for investigation.

### 8.1. Creating Target Tables

~~~sql
CREATE TEMP TABLE curated_orders (
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    customer_id text NOT NULL,
    product_id text NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    amount_vnd numeric(18,0) NOT NULL CHECK (amount_vnd > 0),
    source_version integer NOT NULL,
    source_event_id text NOT NULL,
    load_run_id text NOT NULL,
    PRIMARY KEY (business_date, tenant_id, order_id)
);

CREATE TEMP TABLE quarantine_orders (
    business_date date NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    reason_code text NOT NULL,
    reported_amount_vnd numeric(18,0),
    source_version integer NOT NULL,
    source_event_id text NOT NULL,
    load_run_id text NOT NULL,
    PRIMARY KEY (business_date, tenant_id, order_id)
);
~~~

The fixture's quarantine table stores only a few reconciliation fields. Production must keep **full raw references/before-images, observed/expected values, rule versions, timestamps, reasons, and access controls**; never expose PII in public logs.

### 8.2. Transaction with Versioned Upsert and No-Op Retry

Run only after preflight proves:

- Manifest has all expected tenants and current-state source counts.
- `version_integrity` has zero payload conflicts.
- Product catalog is validated for effective time.
- Error handling policy and batch scope are approved.

~~~sql
BEGIN;

INSERT INTO curated_orders (
    business_date, tenant_id, order_id,
    customer_id, product_id, quantity, amount_vnd,
    source_version, source_event_id, load_run_id
)
SELECT
    business_date, tenant_id, order_id,
    customer_id, product_id, quantity, reported_amount_vnd,
    source_version, source_event_id, 'DQ-RUN-004'
FROM classified_orders
WHERE outcome = 'ACCEPT'
ON CONFLICT (business_date, tenant_id, order_id)
DO UPDATE SET
    customer_id = EXCLUDED.customer_id,
    product_id = EXCLUDED.product_id,
    quantity = EXCLUDED.quantity,
    amount_vnd = EXCLUDED.amount_vnd,
    source_version = EXCLUDED.source_version,
    source_event_id = EXCLUDED.source_event_id,
    load_run_id = EXCLUDED.load_run_id
WHERE curated_orders.source_version <= EXCLUDED.source_version
  AND (
      curated_orders.customer_id
          IS DISTINCT FROM EXCLUDED.customer_id
      OR curated_orders.product_id
          IS DISTINCT FROM EXCLUDED.product_id
      OR curated_orders.quantity
          IS DISTINCT FROM EXCLUDED.quantity
      OR curated_orders.amount_vnd
          IS DISTINCT FROM EXCLUDED.amount_vnd
      OR curated_orders.source_version
          IS DISTINCT FROM EXCLUDED.source_version
      OR curated_orders.source_event_id
          IS DISTINCT FROM EXCLUDED.source_event_id
  );

INSERT INTO quarantine_orders (
    business_date, tenant_id, order_id, reason_code,
    reported_amount_vnd, source_version, source_event_id,
    load_run_id
)
SELECT
    business_date, tenant_id, order_id, outcome,
    reported_amount_vnd, source_version, source_event_id,
    'DQ-RUN-004'
FROM classified_orders
WHERE outcome <> 'ACCEPT'
ON CONFLICT (business_date, tenant_id, order_id)
DO UPDATE SET
    reason_code = EXCLUDED.reason_code,
    reported_amount_vnd = EXCLUDED.reported_amount_vnd,
    source_version = EXCLUDED.source_version,
    source_event_id = EXCLUDED.source_event_id,
    load_run_id = EXCLUDED.load_run_id
WHERE quarantine_orders.source_version <= EXCLUDED.source_version
  AND (
      quarantine_orders.reason_code
          IS DISTINCT FROM EXCLUDED.reason_code
      OR quarantine_orders.reported_amount_vnd
          IS DISTINCT FROM EXCLUDED.reported_amount_vnd
      OR quarantine_orders.source_version
          IS DISTINCT FROM EXCLUDED.source_version
      OR quarantine_orders.source_event_id
          IS DISTINCT FROM EXCLUDED.source_event_id
  );

COMMIT;
~~~

**Why `IS DISTINCT FROM`?** So retries on the same source snapshot avoid unnecessary UPDATEs while preserving NULL comparisons. **Why the source version predicate?** To stop older replays from overwriting newer states.

**Limitation:** these two tables serve **one immutable snapshot**. In production, when a record moves from quarantine to accepted under a new source version, use a **state transition transaction** that deletes/closes the old row with audit trails or uses a unified status table. Never merely INSERT into the new branch leaving the same key in **both branches**. The postcheck below detects cross-branch overlap.

### 8.3. Grouping Branches After Write

~~~sql
SELECT
    'ACCEPT'::text AS branch,
    tenant_id,
    COUNT(*) AS business_orders,
    SUM(amount_vnd) AS reported_amount_vnd
FROM curated_orders
GROUP BY tenant_id

UNION ALL

SELECT
    'QUARANTINE'::text AS branch,
    tenant_id,
    COUNT(*) AS business_orders,
    SUM(reported_amount_vnd) AS reported_amount_vnd
FROM quarantine_orders
GROUP BY tenant_id

ORDER BY branch, tenant_id;
~~~

Results:

| Branch | Tenant | Count | Reported amount |
| --- | --- | ---: | ---: |
| ACCEPT | A | **4** | **1,050,000 VND** |
| ACCEPT | B | **4** | **1,490,000 VND** |
| QUARANTINE | A | **2** | **300,000 VND** |
| QUARANTINE | B | **2** | **550,000 VND** |

Branch sums per tenant match the manifest: A `4+2=6`, `1,050,000+300,000=1,350,000`; B `4+2=6`, `1,490,000+550,000=2,040,000`.

## 9. Post-Transformation Reconciliation at Three Levels

### 9.1. Level 1: Aggregation by Tenant and Branch

~~~sql
WITH canonical_group AS (
    SELECT
        tenant_id,
        COUNT(*) AS canonical_count,
        SUM(reported_amount_vnd) AS canonical_amount
    FROM canonical_orders
    GROUP BY tenant_id
),
accepted_group AS (
    SELECT
        tenant_id,
        COUNT(*) AS accepted_count,
        SUM(amount_vnd) AS accepted_amount
    FROM curated_orders
    GROUP BY tenant_id
),
quarantined_group AS (
    SELECT
        tenant_id,
        COUNT(*) AS quarantine_count,
        SUM(reported_amount_vnd) AS quarantine_amount
    FROM quarantine_orders
    GROUP BY tenant_id
)
SELECT
    m.tenant_id,
    m.expected_orders,
    COALESCE(c.canonical_count,0) AS canonical_count,
    COALESCE(a.accepted_count,0) AS accepted_count,
    COALESCE(q.quarantine_count,0) AS quarantine_count,
    m.expected_reported_amount_vnd,
    COALESCE(c.canonical_amount,0) AS canonical_amount,
    COALESCE(a.accepted_amount,0) AS accepted_amount,
    COALESCE(q.quarantine_amount,0) AS quarantine_amount,
    CASE
        WHEN m.expected_orders = COALESCE(c.canonical_count,0)
         AND m.expected_orders
             = COALESCE(a.accepted_count,0)
             + COALESCE(q.quarantine_count,0)
         AND m.expected_reported_amount_vnd
             = COALESCE(c.canonical_amount,0)
         AND m.expected_reported_amount_vnd
             = COALESCE(a.accepted_amount,0)
             + COALESCE(q.quarantine_amount,0)
            THEN 'TOTALS_RECONCILED'
        ELSE 'TOTALS_NOT_RECONCILED'
    END AS totals_gate
FROM batch_manifests m
LEFT JOIN canonical_group c USING (tenant_id)
LEFT JOIN accepted_group a USING (tenant_id)
LEFT JOIN quarantined_group q USING (tenant_id)
WHERE m.source_snapshot_id = 'src-orders-20261209-v1'
ORDER BY m.tenant_id;
~~~

Both tenants return **TOTALS_RECONCILED**.

**Yet right totals do not guarantee the right key set.** For example, missing O003 and adding O999 with the same amount leaves totals unchanged while business keys are wrong. Level 2 is always needed.

### 9.2. Level 2: No Lost or Overlapping Keys Across Branches

~~~sql
WITH expected_keys AS (
    SELECT business_date, tenant_id, order_id
    FROM canonical_orders
),
actual_keys AS (
    SELECT business_date, tenant_id, order_id
    FROM curated_orders
    UNION ALL
    SELECT business_date, tenant_id, order_id
    FROM quarantine_orders
),
missing_keys AS (
    SELECT * FROM expected_keys
    EXCEPT
    SELECT * FROM actual_keys
),
extra_keys AS (
    SELECT * FROM actual_keys
    EXCEPT
    SELECT * FROM expected_keys
),
overlap_keys AS (
    SELECT a.business_date, a.tenant_id, a.order_id
    FROM curated_orders a
    JOIN quarantine_orders q
      ON q.business_date = a.business_date
     AND q.tenant_id = a.tenant_id
     AND q.order_id = a.order_id
)
SELECT
    (SELECT COUNT(*) FROM missing_keys) AS missing_output_keys,
    (SELECT COUNT(*) FROM extra_keys) AS extra_output_keys,
    (SELECT COUNT(*) FROM overlap_keys) AS keys_in_both_branches,
    (SELECT COUNT(*) FROM expected_keys) AS canonical_keys,
    (SELECT COUNT(*) FROM actual_keys) AS materialized_rows;
~~~

Result: **0 missing / 0 extra / 0 overlap / 12 canonical / 12 materialized**.

**Note on `EXCEPT`:** set difference checks set membership and does not detect *duplicate multiplicity* if targets lack unique keys. Therefore check **PK/unique constraints** or `COUNT(*) = COUNT(DISTINCT key)`, plus cross-branch overlap separately.

### 9.3. Level 3: Per-Record Content Reconciliation

The following comparisons use **symmetric difference** (two-way `EXCEPT`) so extra rows, missing rows, and wrong values are never missed. PostgreSQL `EXCEPT` compares NULLs using set semantics, suited for full-row comparison.

~~~sql
WITH expected AS (
    SELECT
        business_date, tenant_id, order_id, customer_id,
        product_id, quantity,
        reported_amount_vnd AS amount_vnd,
        source_version, source_event_id
    FROM classified_orders
    WHERE outcome = 'ACCEPT'
),
actual AS (
    SELECT
        business_date, tenant_id, order_id, customer_id,
        product_id, quantity, amount_vnd,
        source_version, source_event_id
    FROM curated_orders
),
differences AS (
    (SELECT * FROM expected EXCEPT SELECT * FROM actual)
    UNION ALL
    (SELECT * FROM actual EXCEPT SELECT * FROM expected)
)
SELECT COUNT(*) AS accepted_row_differences
FROM differences;
~~~

Result **0**: every accepted record matches field-level classification on the same snapshot.

~~~sql
WITH expected AS (
    SELECT
        business_date, tenant_id, order_id,
        outcome AS reason_code,
        reported_amount_vnd, source_version, source_event_id
    FROM classified_orders
    WHERE outcome <> 'ACCEPT'
),
actual AS (
    SELECT
        business_date, tenant_id, order_id,
        reason_code,
        reported_amount_vnd, source_version, source_event_id
    FROM quarantine_orders
),
differences AS (
    (SELECT * FROM expected EXCEPT SELECT * FROM actual)
    UNION ALL
    (SELECT * FROM actual EXCEPT SELECT * FROM expected)
)
SELECT COUNT(*) AS quarantine_row_differences
FROM differences;
~~~

Result **0**: exact four quarantined keys, reasons, and original values match source.

**Scaling consideration:** full `EXCEPT` on huge datasets can be expensive. Partition hashing/checksums can screen partitions before key-level drill-down; yet **matching hashes never replace grain/manifest checks** and require canonical serialization rules for NULL, currency, decimal, ordering, and timezone. High-risk data still requires key-level verification rather than aggregate hashing alone.

### 9.4. Pipeline-Wide Invariants

| Layer | Row count | Reconciliation equality |
| --- | ---: | --- |
| Raw received | **16** | All physical deliveries as of cutoff. |
| Versioned unique | **14** | `16 − 2 exact retries = 14`. |
| Canonical current-state | **12** | `14 − 2 superseded versions = 12`. |
| Classified | **12** | One outcome per canonical key. |
| Accepted | **8** | Four orders A and four orders B. |
| Quarantine | **4** | Four orders barred from publishing. |
| Accepted + quarantine | **12** | No missing/extra/duplicate keys. |
| Canonical reported amount | **3,390,000 VND** | Matches both tenants' manifests. |
| Accepted amount | **2,540,000 VND** | Only the eight passing orders. |
| Quarantined reported amount | **850,000 VND** | Original numbers for audit/investigation. |

**A pipeline can satisfy all equations above and still be ineligible to publish** if four critical records are quarantined. Verifying **proper processing flow** and deciding **data acceptance** are two separate concerns.

## 10. Classifying Quality Gates by Stage

### 10.1. Pre-Transform Gate

| Condition | Gate |
| --- | --- |
| Manifest missing or unfinalized | **HOLD**, do not assume expected=0. |
| Snapshot/source version unverified | **HOLD**. |
| Duplicate same version with different payload | **BLOCK**. |
| Canonical key count differs from manifest | **BLOCK/HOLD** per contract; do not proceed as complete. |
| Product reference has overlapping scope/intervals | **BLOCK configuration**, never pick randomly. |
| Source covers only part of partitions | **HOLD** pending timeliness/manifest checks. |
| Identical verified retries present | Dedup step may PASS; still monitor retry rate. |

### 10.2. Transform Gate

| Condition | Gate |
| --- | --- |
| Normalization mutates keys without mapping/lineage | **BLOCK**. |
| One-to-one `JOIN` emits multiple rows/parent | **BLOCK** unless contract permits. |
| Record dropped after filter with no reason | **BLOCK**. |
| Accepted + quarantine differs from canonical | **BLOCK**. |
| NULL/invalid/domain mismatches classified with reason | Route to **quarantine**, exclude from accepted. |
| Currency/UOM and rounding cannot reconcile | **HOLD**, monetary figures unverified. |
| Reference lookup not found | Quarantine/HOLD by severity. |

### 10.3. Post-Transform / Publication Gate

| Condition | Gate |
| --- | --- |
| Count/amount/key-set/record mismatch | **BLOCK**. |
| Cross-branch duplicate in accepted and quarantine | **BLOCK**. |
| Accepted contains a record failing a hard rule | **BLOCK**. |
| Four quarantined records, consumer requires 100% | **HOLD/BLOCK publish**, even if reconciliation PASSed. |
| Partial publish approved by consumer | Only **PASS_PARTIAL** with missing metadata, SLA, and exception ID. |
| Data complete yet arrived past deadline | Record `COUNT_RECOVERED_LATE` or separate timeliness verdict. |
| Rules/manifest change post-publication | Publish correction version with audit. |

**Never use `AVG(score)` to dilute hard failures.** Eight accepted orders passing all rules do not erase four unresolved orders. `8/12 ≈ 66.67% accepted` does not satisfy a consumer requiring 100% batch completeness.

## 11. Java 17+: Reconciling Batch Against Manifest and Two Branches

The Java example uses **standard library only**, `BigDecimal` for money, composite `(tenant_id,order_id)` keys, and an independent manifest verified by orchestration.

The output separates two conclusions:

- `reconciled=true`: both branches wrote exact key sets, counts, amounts, and versions for the snapshot.
- `publishGate=HOLD`: four quarantined orders remain; under a strict completeness contract, the full batch cannot publish yet.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class BatchTransformReconciliationGate {
    enum Outcome {
        ACCEPT, MISSING_CUSTOMER, INVALID_QUANTITY,
        INVALID_AMOUNT_DOMAIN, AMOUNT_MISMATCH,
        UNKNOWN_PRODUCT, AMBIGUOUS_PRODUCT
    }

    enum Gate { PASS, HOLD, BLOCK }

    record Key(String tenant, String orderId) {}

    record Canonical(
        String tenant, String orderId,
        BigDecimal reportedAmountVnd, int sourceVersion,
        Outcome outcome
    ) {
        Key key() { return new Key(tenant, orderId); }
    }

    record Accepted(
        String tenant, String orderId,
        BigDecimal amountVnd, int sourceVersion
    ) {
        Key key() { return new Key(tenant, orderId); }
    }

    record Rejected(
        String tenant, String orderId,
        BigDecimal reportedAmountVnd,
        int sourceVersion, Outcome reason
    ) {
        Key key() { return new Key(tenant, orderId); }
    }

    record Manifest(long expectedOrders, BigDecimal reportedAmountVnd) {}

    record Report(
        boolean reconciled,
        Gate publishGate,
        int canonicalCount,
        int acceptedCount,
        int quarantineCount,
        BigDecimal canonicalAmount,
        BigDecimal outputAmount,
        String finding
    ) {}

    static BigDecimal number(long n) {
        return BigDecimal.valueOf(n);
    }

    static Map<Key, Canonical> canonicalIndex(List<Canonical> values) {
        Map<Key, Canonical> indexed = new HashMap<>();
        for (Canonical c : values) {
            if (c == null || c.tenant() == null
                    || c.tenant().isBlank()
                    || c.orderId() == null || c.orderId().isBlank()
                    || c.reportedAmountVnd() == null
                    || c.sourceVersion() <= 0
                    || c.outcome() == null
                    || indexed.putIfAbsent(c.key(), c) != null) {
                throw new IllegalArgumentException(
                    "INVALID_OR_DUPLICATE_CANONICAL_KEY"
                );
            }
        }
        return indexed;
    }

    static Report fail(
        int canonical, int accepted, int quarantine,
        String reason
    ) {
        return new Report(
            false, Gate.BLOCK, canonical, accepted, quarantine,
            null, null, reason
        );
    }

    static Report check(
        List<Canonical> canonical,
        List<Accepted> accepted,
        List<Rejected> rejected,
        Map<String, Manifest> manifest
    ) {
        if (canonical == null || accepted == null
                || rejected == null || manifest == null
                || manifest.isEmpty()) {
            return new Report(
                false, Gate.HOLD, 0, 0, 0,
                null, null, "MISSING_SNAPSHOT_OR_MANIFEST"
            );
        }

        int n = canonical.size();
        int aCount = accepted.size();
        int qCount = rejected.size();
        Map<Key, Canonical> input;
        try {
            input = canonicalIndex(canonical);
        } catch (IllegalArgumentException err) {
            return fail(n, aCount, qCount, err.getMessage());
        }

        Set<Key> outputKeys = new HashSet<>();
        Map<String, Long> sourceCount = new HashMap<>();
        Map<String, BigDecimal> sourceAmount = new HashMap<>();
        Map<String, Long> outputCount = new HashMap<>();
        Map<String, BigDecimal> outputAmount = new HashMap<>();
        BigDecimal totalCanonical = BigDecimal.ZERO;
        BigDecimal totalOutput = BigDecimal.ZERO;

        for (Canonical c : canonical) {
            sourceCount.merge(c.tenant(), 1L, Long::sum);
            sourceAmount.merge(
                c.tenant(), c.reportedAmountVnd(), BigDecimal::add
            );
            totalCanonical = totalCanonical.add(
                c.reportedAmountVnd()
            );
        }

        for (Accepted a : accepted) {
            if (a == null || a.amountVnd() == null
                    || a.sourceVersion() <= 0
                    || !outputKeys.add(a.key())) {
                return fail(n,aCount,qCount,"INVALID_OR_DUPLICATE_ACCEPTED");
            }
            Canonical source = input.get(a.key());
            if (source == null
                    || source.outcome() != Outcome.ACCEPT
                    || source.sourceVersion() != a.sourceVersion()
                    || source.reportedAmountVnd().compareTo(
                        a.amountVnd()) != 0) {
                return fail(n,aCount,qCount,"ACCEPTED_ROW_DIFFERS");
            }
            outputCount.merge(a.tenant(), 1L, Long::sum);
            outputAmount.merge(
                a.tenant(), a.amountVnd(), BigDecimal::add
            );
            totalOutput = totalOutput.add(a.amountVnd());
        }

        for (Rejected q : rejected) {
            if (q == null || q.reportedAmountVnd() == null
                    || q.sourceVersion() <= 0
                    || q.reason() == null
                    || q.reason() == Outcome.ACCEPT
                    || !outputKeys.add(q.key())) {
                return fail(n,aCount,qCount,"INVALID_OR_DUPLICATE_QUARANTINE");
            }
            Canonical source = input.get(q.key());
            if (source == null
                    || source.outcome() != q.reason()
                    || source.sourceVersion() != q.sourceVersion()
                    || source.reportedAmountVnd().compareTo(
                        q.reportedAmountVnd()) != 0) {
                return fail(n,aCount,qCount,"QUARANTINE_ROW_DIFFERS");
            }
            outputCount.merge(q.tenant(), 1L, Long::sum);
            outputAmount.merge(
                q.tenant(), q.reportedAmountVnd(), BigDecimal::add
            );
            totalOutput = totalOutput.add(q.reportedAmountVnd());
        }

        if (!outputKeys.equals(input.keySet())) {
            return fail(n,aCount,qCount,"MISSING_OR_EXTRA_OUTPUT_KEYS");
        }

        if (!sourceCount.keySet().equals(manifest.keySet())
                || !outputCount.keySet().equals(manifest.keySet())) {
            return fail(n,aCount,qCount,"MANIFEST_TENANT_SCOPE_MISMATCH");
        }

        for (String tenant : manifest.keySet()) {
            Manifest m = manifest.get(tenant);
            if (m == null || m.expectedOrders() < 0
                    || m.reportedAmountVnd() == null
                    || sourceCount.get(tenant) != m.expectedOrders()
                    || outputCount.get(tenant) != m.expectedOrders()
                    || sourceAmount.get(tenant).compareTo(
                        m.reportedAmountVnd()) != 0
                    || outputAmount.get(tenant).compareTo(
                        m.reportedAmountVnd()) != 0) {
                return fail(n,aCount,qCount,"TENANT_TOTALS_NOT_RECONCILED");
            }
        }

        if (totalCanonical.compareTo(totalOutput) != 0
                || aCount + qCount != n) {
            return fail(n,aCount,qCount,"BATCH_CONSERVATION_FAILED");
        }

        // Strict consumer contract: requires all valid orders.
        Gate publishGate = qCount > 0 ? Gate.HOLD : Gate.PASS;
        return new Report(
            true, publishGate, n, aCount, qCount,
            totalCanonical, totalOutput,
            qCount > 0 ? "RECONCILED_BUT_QUARANTINE_REMAINS"
                       : "RECONCILED_AND_NO_QUARANTINE"
        );
    }

    public static void main(String[] args) {
        List<Canonical> source = new ArrayList<>();
        for (int i = 1; i <= 12; i++) {
            String tenant = i <= 6 ? "A" : "B";
            String orderId = "O%03d".formatted(i);
            long amount = switch (i) {
                case 5 -> 0;
                case 11 -> 350000;
                default -> switch (i) {
                    case 1 -> 200000;
                    case 2, 3, 4 -> 300000;
                    case 6 -> 250000;
                    case 7, 12 -> 400000;
                    case 8 -> 200000;
                    case 9 -> 450000;
                    case 10 -> 240000;
                    default -> throw new IllegalStateException();
                };
            };
            Outcome status = switch (i) {
                case 4 -> Outcome.UNKNOWN_PRODUCT;
                case 5 -> Outcome.INVALID_QUANTITY;
                case 8 -> Outcome.MISSING_CUSTOMER;
                case 11 -> Outcome.AMOUNT_MISMATCH;
                default -> Outcome.ACCEPT;
            };
            int version = (i == 9 || i == 10) ? 2 : 1;
            source.add(new Canonical(
                tenant, orderId, number(amount), version, status
            ));
        }

        List<Accepted> accepted = source.stream()
            .filter(s -> s.outcome() == Outcome.ACCEPT)
            .map(s -> new Accepted(
                s.tenant(), s.orderId(),
                s.reportedAmountVnd(), s.sourceVersion()
            ))
            .toList();

        List<Rejected> quarantined = source.stream()
            .filter(s -> s.outcome() != Outcome.ACCEPT)
            .map(s -> new Rejected(
                s.tenant(), s.orderId(), s.reportedAmountVnd(),
                s.sourceVersion(), s.outcome()
            ))
            .toList();

        Map<String, Manifest> declared = Map.of(
            "A", new Manifest(6, number(1350000)),
            "B", new Manifest(6, number(2040000))
        );

        System.out.println(check(source, accepted, quarantined, declared));
        // reconciled=true, publishGate=HOLD
        // canonical=12, accepted=8, quarantine=4,
        // canonicalAmount=3390000, outputAmount=3390000.

        List<Accepted> incomplete = accepted.stream()
            .filter(a -> !a.orderId().equals("O012"))
            .toList();
        System.out.println(check(source, incomplete, quarantined, declared));
        // reconciled=false, publishGate=BLOCK:
        // MISSING_OR_EXTRA_OUTPUT_KEYS.
    }
}
~~~

### 11.1. Boundaries of the Java Example

- Java receives a **canonical list already profiled at the right grain**; it does not process raw CDC or look up references.
- `manifest` is assumed **independent** in the example; production must verify signatures/versions/scopes and authority, never deriving it from `canonical` to polish results.
- Java compares `amount` and `sourceVersion` across both branches; SQL tables also hold `customer_id,product_id,quantity`, so field-level SQL postchecks are still required for those fields.
- `publishGate=HOLD` when quarantine exists reflects a **strict consumer contract**. Partial publish may PASS only with approval, impact disclosure, and passing critical rules.
- Java neither executes nor certifies committed DB transactions and does not replace transaction audits/CDC logs.
- `sourceVersion` is ordered within the same source/namespace; versions across different sources are not necessarily comparable.
- Preserve `as_of` and effective policies when applying this across multiple periods or late arrivals.
- `BigDecimal` preserves exact arithmetic for represented money, yet does not verify currency, FX rates, taxes, fees, discounts, or rounding rules.
- For large batches, do not load all keys into memory; use streaming/partitioned reconciliation and per-chunk total verification.

## 12. Idempotency, Late Arrivals, Policy Changes, and Backfills

### 12.1. Re-Running the Same Batch Must Not Alter Already Valid Data

If a job retries after `COMMIT`:

- Accepted/quarantine records share `(business_date,tenant_id,order_id)` and source version.
- `ON CONFLICT ... WHERE IS DISTINCT FROM` executes no unnecessary UPDATE when content matches.
- `COUNT` and `SUM` after replay stay **8 accepted + 4 quarantine = 12**, amount **3,390,000 VND**.
- Do not treat a retry as 12 new orders or stamp a new `published_at` merely because the job re-ran.

Production needs a **durable run ledger**, idempotency tokens, transaction/outbox patterns, and duplicate-message protection. `PRIMARY KEY` is one safeguard, not a solution for all CDC or external side-effect risks.

### 12.2. A New Source Version Can Switch Branches

Suppose the source repairs O008 and supplies an authoritative `customer_id`. Under the same contract:

- The new source snapshot replaces O008/v1 with O008/v2 carrying complete fields.
- O008 transitions **MISSING_CUSTOMER → ACCEPT**.
- On the new snapshot, expected results become **9 accepted / 3 quarantine** if nothing else changed.
- Record the new version, **remove/close the old quarantine state**, and insert into accepted in the same audited transaction.
- Run a postcheck verifying O008 does not exist in both branches simultaneously.

Never silently mutate the old snapshot or turn v1's status into PASS; store **as-was-known conclusions at each timestamp**, correction figures, and downstream impact.

### 12.3. Late-Arriving Manifests/Sources

An event with `business_date=09/12` yet `received_at=11/12` must not appear in the batch **as-of 10/12 08:00**. When supplemented on Dec 11:

1. Record the new corrected source snapshot/version.
2. Recompute canonical and quality controls under approved as-of policy.
3. Do not mutate historical timestamp metrics without versioning.
4. Reconcile manifest/expected and accepted/quarantine post-arrival.
5. Retain the timeliness incident if the original deadline was breached.
6. Publish the corrected downstream snapshot and notify consumers of the restatement.

**Restoring completeness does not erase a historical lateness event.**

### 12.4. Never Apply Current Lookup Tables Blindly to Historical Data

If the product catalog changed on Dec 10, Dec 09 orders must be checked against the **business effective time** for Dec 09. Using an unversioned "current" lookup table causes pre/post lookups to shift simply because the catalog updated.

Best practice is storing `reference_snapshot_id` and `[valid_from,valid_to)` intervals. Without historical reference evidence, mark results **UNKNOWN_REFERENCE_AS_OF** rather than auto-PASSing.

### 12.5. When Is Partial Publish Allowed?

A system can publish **eight accepted orders** while **four error orders stay quarantined** if:

- The consumer approves missing/partial scope in writing or via a versioned policy.
- Expected, accepted, rejected counts and monetary impacts are disclosed.
- Accepted records contain zero critical errors and satisfy all other contract terms.
- The eight-order total is never reported as "complete revenue" for all 12 orders.
- Held records have owners, SLAs, retry strategies, and escalation paths.
- Downstream has a mechanism to ingest corrected snapshots/backfills once fixed.
- Workflow clearly distinguishes `PASS_PARTIAL` from `PASS_FULL` without hiding coverage.

If the consumer requires 100% completeness, the gate must be **HOLD/BLOCK** regardless of how clean the eight accepted orders are.

## 13. Monitoring and Batch Control Metrics

A production system should emit metrics at **every pipeline edge**, not just the final outcome.

| Metric | Grain and measurement |
| --- | --- |
| `source_manifest_expected_count` | Business date × tenant × source snapshot. |
| `raw_received_count` | Physical deliveries as of cutoff. |
| `exact_retry_count` | Verified raw copies of identical source version/payload. |
| `conflicting_retry_count` | Same identity/version, different payload; critical. |
| `versioned_key_count` | Unique `(tenant,order,version)` keys. |
| `superseded_version_count` | Versioned − canonical per contract. |
| `canonical_key_count` | Current-state business keys. |
| `source_manifest_coverage` | Canonical / expected when manifest is trustworthy. |
| `classification_count_by_outcome` | One primary outcome per canonical key. |
| `accepted_key_count` | Accepted keys, not raw rows. |
| `quarantine_key_count` | Held keys, never omitted from denominator. |
| `unknown_evidence_count` | Insufficient evidence for PASS/FAIL. |
| `accepted_plus_quarantine_gap` | Canonical − accepted − quarantine, when none HELD. |
| `cross_branch_overlap_count` | Keys present in both accepted and quarantine. |
| `postcheck_row_diff_count` | Symmetric differences between materialized output and classified. |
| `reported_amount_delta_by_tenant` | Accepted+quarantine − canonical/manifest. |
| `computed_amount_mismatch_count` | Source amounts differing from approved calculation. |
| `join_cardinality_violations` | Parent matches 0 or >1 when contract requires 1. |
| `publish_gate` | `PASS_FULL`, `PASS_PARTIAL`, `HOLD`, or `BLOCK`. |
| `source_as_of / last_ingested_at` | Data cutoff and late-arrival detection. |
| `rule/reference_versions` | Result reproducibility. |
| `retry_noop_rate` | Replays causing no unintended state changes. |
| `incident_resolution_lag` | Detection → repair → post-verification duration. |

**Ratios need explicit denominators:** `quarantine_rate = 4/12 ≈ 33.33%` in the fixture, not `4/16 = 25%` when measuring **error canonical business orders**. `raw_retry_rate = 2/16 = 12.50%` answers a different question. `accepted_rate = 8/12 ≈ 66.67%` is not the "valid rate across all raw source events."

### 13.1. Example Monitoring Record

~~~text
DATA_QUALITY / BATCH_CONTROLS
batch_id=BATCH-20261209-01
source_snapshot_id=src-orders-20261209-v1
as_of=2026-12-10T08:00:00+07:00
rule_set_version=dq-batch-v1
business_date=2026-12-09
tenants=A,B
manifest_expected_orders=12
raw_rows=16
versioned_events=14
exact_retry_copies=2
superseded_versions=2
canonical_orders=12
accepted_orders=8
quarantine_orders=4
cross_branch_overlap=0
missing_output_keys=0
extra_output_keys=0
accepted_row_differences=0
quarantine_row_differences=0
canonical_reported_amount_vnd=3390000
accepted_amount_vnd=2540000
quarantine_reported_amount_vnd=850000
amount_conservation_delta_vnd=0
transform_reconciliation=PASS
publish_gate=HOLD
publish_reason=STRICT_CONSUMER_REQUIRES_COMPLETE_ORDERS
~~~

This is a **synthetic fixture**. Reconciliation passes, yet publication stays on HOLD because the full set has not met completeness/validity requirements for a strict consumer.

### 13.2. Key Alerts

- **MANIFEST_MISSING:** insufficient source evidence.
- **RAW_RETRY_CONFLICT:** same source event/version with differing payloads.
- **CANONICAL_COUNT_GAP:** mismatch between expected and canonical.
- **LOSS_WITHOUT_LEDGER:** accepted+quarantine+held fails to match canonical.
- **JOIN_FANOUT:** cardinality shifts outside contract.
- **CROSS_BRANCH_DUPLICATE:** key present in both accepted and quarantine.
- **POSTCHECK_ROW_DIFF:** target values differ from evaluation results.
- **AMOUNT_CONSERVATION_BREAK:** unexplained monetary sum discrepancy.
- **QUARANTINE_BACKLOG:** error record backlog growing or breaching SLA.
- **POLICY_VERSION_DRIFT:** producer/transform/consumer using mismatched policies.
- **REPLAY_CHANGED_GOOD_DATA:** retry altered previously verified records.
- **COUNT_RECOVERED_LATE:** counts backfilled completely yet past deadline.

Tag each alert with **owner, batch_id, source snapshot, tenant, severity, sample affected keys, run version, and next action**. Never put sensitive identifiers in metric labels or public logs.

## 14. Common Design Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Compare raw count directly to curated count | Retries and quarantines mistaken for data loss. | Reconcile per layer/grain. |
| Check `COUNT(*)` only | Missing and extra keys cancel out in counts. | Check key sets and row values. |
| Check `SUM(amount)` only | Per-row errors can offset each other. | Field-level reconciliation. |
| `SELECT DISTINCT` over raw to "fix duplicates" | Can drop valid CDC versions. | Source event/version and explicit dedup policy. |
| Pick `ROW_NUMBER()=1` on payload conflict | Masks bad source data and makes results nondeterministic. | Duplicate-content check before picking. |
| `INNER JOIN` with reference | Silently drops orders missing products. | Match-count 0/1/>1, quarantine. |
| Join labels without filtering locale | Multiplies parent counts and amounts. | Grain and cardinality controls. |
| Compute error rates only on accepted | Makes quality look artificially clean. | Keep canonical denominator and quarantine. |
| Treat NULL automatically as 0 | Breaks validity or hides missing evidence. | Separate UNKNOWN/MISSING explicitly. |
| Build manifest from filtered target | Cannot detect missing data. | Independent manifest from source. |
| Sum amounts across mixed currencies | Meaningless metric. | Group by currency/UOM with authoritative FX rates. |
| Re-run UPDATE across entire table | Generates extra CDC, mutates timestamps, wastes compute. | Conditional idempotent upsert. |
| Omit branch-transition management | Same key sits in both curated and quarantine. | Audited state transition + overlap gate. |
| Publish immediately when reconcile PASSes | Releases incomplete sets or critical errors. | Independent publication gate. |
| Evaluate as-of using later-arriving data | History becomes non-reproducible. | Snapshot/time bounds and corrected versions. |
| Single rule status hides multiple violations | Loses root-cause evidence. | Multi-rule findings table. |
| Monitor only at pipeline end | Cannot tell which step introduced errors. | Stage-by-stage control ledger. |

## 15. Practice Exercises

Use `batch_manifests`, `raw_orders`, `version_integrity`, `canonical_orders`, `product_catalog`, `classified_orders`, `product_labels`, `curated_orders`, and `quarantine_orders`:

1. **Concept:** why does a technically successful transformation not guarantee quality output?
2. **Grain:** explain `raw_row_id`, `(tenant,order,version)`, and `(tenant,order)`; which count matches expected orders?
3. **Raw profile:** verify A has 7 raw rows and B has 9, totaling 16; why can we not call those 16 orders?
4. **Retries:** locate O002/O007 with two raw copies sharing version/payload. If one retry's amount changes while keeping the same version, what must pre-control do?
5. **CDC:** explain why version 1 of O009/O010 is excluded from current-state amounts.
6. **Canonical:** compute business keys and amounts for A/B and compare against the independent manifest.
7. **Manifest gap:** delete tenant B's manifest (in a separate exercise copy) and explain why source cannot be marked complete.
8. **Time:** if an event arrives after `08:00+07`, can it enter the snapshot frozen at 08:00?
9. **Nulls:** why must `customer_id=NULL` on O008 be recorded as MISSING_CUSTOMER rather than coerced into a valid empty string?
10. **Validity:** for O005 with quantity 0, why should it not be coerced to 1 to pass the quality gate?
11. **Accuracy/consistency:** O011 has amount 350,000 yet computed 300,000. Should 350,000 be accepted just because the source manifest signed the total?
12. **Reference:** why must product lookups key on tenant and time? How do you handle `product_matches=0` or `>1`?
13. **Classification:** verify 8 ACCEPT and the four error outcomes (O004, O005, O008, O011).
14. **Branch sums:** compute accepted/quarantine for A and B; confirm each tenant conserves reported amount.
15. **Fanout:** run the product_labels join without locale and explain why 8 accepted become 16 rows and double the amount.
16. **Dedupe insufficient:** why can `COUNT(DISTINCT order_id)` after a join equal 8 while `SUM(amount)` remains wrong?
17. **Transaction:** re-run UPSERT on the same snapshot; do key counts or amounts change? When is a new UPDATE permitted?
18. **Extra key:** insert O999 into curated; which reconciliation check catches it?
19. **Cross-branch overlap:** put O004 in accepted while keeping it in quarantine; why is checking total count alone insufficient?
20. **Symmetric EXCEPT:** alter an accepted record's amount and analyze why two-way reconciliation catches it despite matching keys.
21. **Hashing:** design a per-partition checksum with canonical serialization; why does a checksum not prove manifest completeness on its own?
22. **Java:** run `BatchTransformReconciliationGate` with 12 canonical, 8 accepted, 4 rejected. Why is `reconciled=true` yet `publishGate=HOLD`?
23. **Java fault test:** remove O012 from accepted and re-run the gate. Why must it BLOCK?
24. **Partial publish:** if a consumer accepts the eight valid orders, what metrics, limits, and approvals must be published?
25. **Late arrival:** if a fix for O008 arrives on Dec 11, how must the pipeline switch branches and publish the correction?
26. **Timeliness:** once counts are complete post-deadline, may historical status be changed from late to on-time?
27. **Multi-currency:** if tenant B starts sending USD, what schema/metric/control changes are required before summing amounts?
28. **Downstream:** if a fact-to-customer join creates duplicates, at which layers must grain and amounts be checked?
29. **Observability:** propose a dashboard covering raw/versions/canonical, accepted/quarantine, key and amount reconciliation, fanout, and backlog.
30. **Six quality dimensions:** give an example where deduplication increases uniqueness yet reduces completeness or drops valid history.

### Quick-Check Answers

- Raw **16**, versioned keys **14**, canonical **12**: **2 exact retry copies** and **2 older source versions**.
- Independent manifest: **A 6 / 1,350,000 VND**, **B 6 / 2,040,000 VND**; canonical total **12 / 3,390,000 VND**.
- **ACCEPT 8 orders / 2,540,000 VND**, **QUARANTINE 4 orders / 850,000 VND**; branches have zero overlapping business keys.
- **O004 UNKNOWN_PRODUCT**, **O005 INVALID_QUANTITY**, **O008 MISSING_CUSTOMER**, **O011 AMOUNT_MISMATCH**.
- Accepted A **4 / 1,050,000**, B **4 / 1,490,000**; quarantine A **2 / 300,000**, B **2 / 550,000**.
- Joining eight accepted rows with **two locales** unfiltered yields **16 joined rows / 5,080,000 VND**; filtering `locale='vi'` preserves **8 / 2,540,000**.
- Expected postchecks: **0 missing keys, 0 extra keys, 0 overlap keys, 0 accepted row differences, 0 quarantine row differences**.
- Input conservation **does not** certify monetary validity: O011 is quarantined for investigation, not auto-fixed.
- `reconciled=true` does not mean `publishGate=PASS` while four error records remain; requires a partial-publish contract or clearing quarantine.
- Every check must record **source snapshot, manifest, business_date, rule/reference versions, and as_of**; never retroactively alter historical results without a correction version.

## Key Takeaways

**Checking data before and after transformations means reconciling intentional changes, not demanding every table keep the same row count.** Always define grain and snapshots, prove source completeness with independent manifests, maintain the ledger **raw → versioned → canonical → accepted/quarantine**, catch cardinality fanout, and verify **key sets, individual records, and monetary sums** by tenant and currency. Retain error records and evidence, design idempotent upserts/replays, post-verify by version, and separate the **reconciliation gate** from the **publication gate**. That is how ETL/ELT outputs earn trust without hiding errors introduced during processing.
