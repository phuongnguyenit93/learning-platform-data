# Profiling Cross-Table Relationships and Orphaned Records

## Learning Objectives

In the **Data Profiling** chapter of the **DATA_QUALITY** service, data profiling must evaluate **relationships between tables**, not merely count NULLs, check data types, and inspect single-column distributions. A non-null foreign key does not guarantee a matching parent record exists; a `JOIN` returning a row does not prove the reference matches the right **tenant, effective timestamp, business lifecycle state, and reference finality**. Conversely, not seeing a parent record at one instant is insufficient to declare the source broken if reference data is lagging or its snapshot is not yet confirmed complete.

This self-contained lab lets learners profile two relationship paths:

- **Orders → customer history (SCD Type 2):** classify missing keys, missing references, wrong tenant, not yet effective, expired references, history gaps, overlapping versions, inactive customers, and unfinalized reference snapshots.
- **Order lines → orders → product catalog:** distinguish missing order keys, missing parent orders, tenant mismatches, missing product keys, wrong product tenant, INACTIVE products, and unfinalized product references.

By the end of this lesson, learners will be able to:

1. Distinguish child records, parent records, surrogate keys, business keys, tenant-scoped composite keys, and data grain.
2. Perform **anti-joins** using `NOT EXISTS` or `LEFT JOIN … IS NULL` without confusing NULL foreign keys with proven orphans.
3. Check **match cardinality** before joining tables, catching fan-out caused by overlapping SCD2 history.
4. Design **[valid_from, valid_to)** effective intervals and join using as-of business time.
5. Evaluate **completeness, validity, accuracy, consistency, uniqueness, and timeliness** across multiple sources rather than merely checking foreign-key existence.
6. Use snapshot finality to distinguish verified **NO_REFERENCE** from **UNKNOWN_REFERENCE_NOT_FINAL**.
7. Profile relationships across **36 orders, 50 order lines, 16 customer versions, 8 products, and 4 snapshot states**.
8. Write PostgreSQL queries for profiling, reconciliation, cardinality, orphans, reference timing, tenant isolation, and grain-safe monetary impact.
9. Implement an in-memory Java 17 validator computing identical statuses and reconciling against SQL and golden cases.
10. Distinguish **MATCH_ACTIVE on one relationship** from a record eligible for publication across **all** required relationships.
11. Diagnose false orphans caused by CDC lag, wrong SCD2 as-of logic, missing source partitions, wrong-namespace joins, or PENDING references.
12. Build a prioritized investigation runbook defining owners, SLIs/SLOs, exception handling, replays, and approved remediation decisions.

## 1. Cross-Table Profiling: From Single Values to Relational Integrity

### 1.1. Why Single-Column Checks Are Insufficient

Consider an order with these values:

~~~json
{
  "order_id": "O011",
  "tenant_id": "T1",
  "customer_id": "C009",
  "business_day": 12,
  "customer_snapshot": "C_FIN"
}
~~~

Single-column checks all PASS: `order_id` is non-NULL, `tenant_id` is properly typed, `customer_id` is syntactically valid, and `business_day` is an integer. Yet customer `C009` exists only in **tenant T2**, so the **T1 order lacks a valid reference**. Joining on `customer_id` alone would **join across tenants**, risking data leakage and wrong attribution.

Another example: O009 uses `T1/C006` on day 25, where **two customer versions** are effective on day 25. A plain JOIN would multiply O009 into 2 rows, inflating order counts and monetary totals.

### 1.2. Distinguishing Reference Outcomes

| Status | Meaning |
|---|---|
| `MISSING_CUSTOMER_KEY` | The order's own FK is NULL |
| `UNKNOWN_REFERENCE_NOT_FINAL` | Customer snapshot is not yet finalized |
| `NO_REFERENCE` | Snapshot FINAL, key does not exist in any tenant |
| `WRONG_TENANT` | Key exists in another tenant, not in the order's tenant |
| `NOT_YET_EFFECTIVE` | Same-tenant record exists, but effective start is after order day |
| `EXPIRED_REFERENCE` | Only versions ending on or before order day exist |
| `TEMPORAL_GAP` | Prior and future versions exist, yet none covers as-of day |
| `AMBIGUOUS_EFFECTIVE` | More than one same-tenant, same-customer record is effective |
| `MATCH_INACTIVE` | Exactly one effective version, but lifecycle is INACTIVE |
| `MATCH_ACTIVE` | Exactly one effective version and lifecycle is ACTIVE |

**MISSING_KEY**, **NO_REFERENCE**, and **UNKNOWN_NOT_FINAL** represent three distinct root causes. Never collapse them into a single `orphan=true/false` flag that erases diagnostic provenance.

### 1.3. Where Is a Relationship Verified?

Every relationship check must specify **subject, predicate, object, time, scope, and truth source**:

- Subject: logical order O009 or order line L049.
- Predicate: `belongs_to_customer`, `contains_product`, `belongs_to_order`.
- Object: customer version or product within the right tenant.
- Identity: `(tenant_id,customer_id)`, `(tenant_id,product_id)`, or order logical ID.
- Time: as-of business day and SCD2 validity interval; never substitute processing time arbitrarily for as-of time.
- Evidence: snapshot manifest/reference state, lineage, version, source partitions, and cutoff.
- Cardinality: one-to-one, many-to-one, or one-to-many history; **never arbitrarily pick one of multiple matches** when the contract requires one.
- Action: this lesson is **profiling**; measure only, without auto-deleting, cascading, publishing, or quarantining without business approval.

## 2. Common Pitfalls with Anti-Joins

### 2.1. `NOT EXISTS`, `LEFT JOIN`, and NULL Semantics

When a child table stores a NULL `customer_id`:

~~~sql
-- Illustrative snippet: do not run before creating fixture tables in Section 5.
SELECT o.order_id
FROM dq_prof_orders AS o
WHERE o.customer_id IS NULL;
~~~

This is a **missing foreign key**, not "looked up customer and found nothing." To count records **lacking any customer record** in the same tenant when the reference source is FINAL:

~~~sql
SELECT o.order_id
FROM dq_prof_orders AS o
JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=o.customer_snapshot_id
 AND s.entity_type='CUSTOMER'
WHERE o.customer_id IS NOT NULL
  AND s.snapshot_state='FINAL'
  AND NOT EXISTS (
    SELECT 1
    FROM dq_prof_customer_history AS c
    WHERE c.tenant_id=o.tenant_id
      AND c.customer_id=o.customer_id
  )
ORDER BY o.order_id;
~~~

This checks **no same-tenant key at any time**, not point-in-time effectiveness. It returns both **WRONG_TENANT** and **NO_REFERENCE**, requiring a follow-up classification step. Omitting the tenant predicate inside `NOT EXISTS` would falsely classify O011 as having a valid reference.

### 2.2. The `NOT IN` Trap When the Reference Side Has NULLs

~~~sql
-- Discouraged in profiling when reference columns can contain NULL:
-- WHERE customer_id NOT IN (SELECT customer_id FROM ...)

-- Prefer NOT EXISTS with explicit tenant/identity predicates:
SELECT o.order_id
FROM dq_prof_orders AS o
WHERE o.customer_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1 FROM dq_prof_customer_history AS c
    WHERE c.tenant_id=o.tenant_id
      AND c.customer_id=o.customer_id
  );
~~~

`NOT IN` evaluates to UNKNOWN whenever the subquery returns a NULL, causing orphans to vanish from the output. Although `customer_history.customer_id` is NOT NULL via PRIMARY KEY in this fixture, safe query design must account for uncleaned staging tables.

### 2.3. Distorted Denominators from `INNER JOIN`

Profiling only the rows below:

~~~sql
SELECT o.order_id,c.customer_version
FROM dq_prof_orders AS o
JOIN dq_prof_customer_history AS c
  ON c.tenant_id=o.tenant_id
 AND c.customer_id=o.customer_id;
~~~

- Every order without a matching customer key **disappears**.
- O009 and O022 appear **multiple times** due to C006's overlap.
- Orders with a key outside effective dates still match without an as-of predicate.
- This output **cannot** serve as the source denominator or build a quality report.

Rule: preserve the child side's raw/source count; compute reference match counts via aggregation or `LATERAL`, and **emit exactly one outcome per child record**.

## 3. Lab Contract and Grain Definitions

### 3.1. Five Entities in the Fixture

| Entity | Grain | Record count |
|---|---|---:|
| `dq_prof_customer_history` | (tenant, customer, version) | **16 versions** |
| `dq_prof_products` | (tenant, product) | **8 products** |
| `dq_prof_orders` | One logical order ID | **36 orders** |
| `dq_prof_order_lines` | One logical line ID | **50 lines** |
| `dq_prof_snapshots` | One entity-type snapshot | **4 snapshot states** |

A manifest additionally declares three batches: B01/WEB 12, B02/POS 12, B03/PARTNER 12 orders. Source input rows remain immutable; never edit or drop O009 or L049 when assessing relationship errors. **All data is synthetic**, containing no PII or real transactions.

### 3.2. Two Temporal Reference Forms

**Customer SCD2:** a version is effective when:

\[
valid\_from \leq business\_day < valid\_to
\]

If `valid_to=NULL`, the interval is open-ended. The lower bound is **inclusive**, the upper bound is **exclusive**. For example:
- T1/C001 version v1 [0,20) and v2 [20,+∞): day 20 belongs to **v2**, no overlap.
- T1/C006 v1 [0,30), v2 [20,+∞): from day 20 to before 30 **overlaps**; never pick one row arbitrarily.
- T1/C012 v1 [0,10), v2 [20,+∞): from day 10 to before 20 is a **temporal gap**.

**Product catalog:** currently has one row per tenant/product and ACTIVE/INACTIVE status, **without SCD2**. Product lookup can be finalized only when the product snapshot is FINAL and the line links to a same-tenant existing order.

### 3.3. Classification Precedence Order

**Order → customer:**

1. `customer_id IS NULL` → MISSING_CUSTOMER_KEY.
2. Snapshot not FINAL → UNKNOWN_REFERENCE_NOT_FINAL.
3. Same-tenant effective versions > 1 → AMBIGUOUS_EFFECTIVE.
4. Exactly one effective version → MATCH_ACTIVE or MATCH_INACTIVE.
5. Zero same-tenant versions → WRONG_TENANT if ID exists in another tenant, else NO_REFERENCE.
6. Same-tenant versions exist, zero effective → TEMPORAL_GAP / NOT_YET_EFFECTIVE / EXPIRED_REFERENCE.

**Line → order → product:**

1. `order_id IS NULL` → MISSING_ORDER_KEY.
2. Order ID absent from orders table → NO_ORDER.
3. `line.tenant_id != order.tenant_id` → TENANT_ORDER_MISMATCH.
4. `product_id IS NULL` → MISSING_PRODUCT_KEY.
5. Product snapshot not FINAL → UNKNOWN_PRODUCT_NOT_FINAL.
6. Exact `(tenant,product)` found → PRODUCT_ACTIVE or PRODUCT_INACTIVE.
7. No exact match, yet product ID exists in another tenant → PRODUCT_WRONG_TENANT.
8. Absent in all tenants → NO_PRODUCT.

This precedence ensures **one primary root-cause status** per record. Production systems should still store secondary flags/evidence so multi-defect records retain full context.

## 4. Sample Data: Intentional Defects and Expected Outputs

### 4.1. Key Scenarios

| Case | Verification |
|---|---|
| O001 and O002 | C001 transitions cleanly at day 20; no fan-out |
| O004/O021 | Customer C003 is effective yet INACTIVE |
| O005/O035 | C004 has a version starting after `as_of_day` |
| O007 | C005 expired prior to order as-of day |
| O009/O022 | C006 has two simultaneously effective versions |
| O011 | T1/C009 exists only in T2: wrong tenant |
| O012/O024/O031 | Customer key absent across all tenants |
| O013/O019/O032 | Missing customer ID; O019 also has pending snapshot |
| O014 | C012 has before/after versions, missing day 15 |
| O017/O018/O033/O034 | Reference pending, not prematurely marked orphan |
| L045/L050 | Order ID absent from orders table |
| L046 | Line missing `order_id` |
| L049 | Order O025 belongs to T2 while line declares T1 |
| L003/L026/L036/L038/L048 | Product INACTIVE |
| L006/L031/L040 | Product absent in every tenant |
| L009/L029/L039/L043 | Product ID exists only in another tenant |
| L014/L042 | Product ID NULL |
| L033/L034/L047 | Product snapshot PENDING |

### 4.2. Source Orders Table (36 Rows)

| Order | Batch | Tenant | Customer | Day | Snapshot | Amount VND |
|---|---|---|---|---:|---|---:|
| O001 | B01 | T1 | C001 | 5 | C_FIN | 101,000 |
| O002 | B01 | T1 | C001 | 25 | C_FIN | 102,000 |
| O003 | B01 | T1 | C002 | 8 | C_FIN | 103,000 |
| O004 | B01 | T1 | C003 | 8 | C_FIN | 104,000 |
| O005 | B01 | T1 | C004 | 5 | C_FIN | 105,000 |
| O006 | B01 | T1 | C004 | 12 | C_FIN | 106,000 |
| O007 | B01 | T1 | C005 | 20 | C_FIN | 107,000 |
| O008 | B01 | T1 | C005 | 5 | C_FIN | 108,000 |
| O009 | B01 | T1 | C006 | 25 | C_FIN | 109,000 |
| O010 | B01 | T1 | C006 | 12 | C_FIN | 110,000 |
| O011 | B01 | T1 | C009 | 12 | C_FIN | 111,000 |
| O012 | B01 | T1 | C999 | 12 | C_FIN | 112,000 |
| O013 | B02 | T1 | — | 12 | C_FIN | 113,000 |
| O014 | B02 | T1 | C012 | 15 | C_FIN | 114,000 |
| O015 | B02 | T1 | C012 | 5 | C_FIN | 115,000 |
| O016 | B02 | T1 | C012 | 25 | C_FIN | 116,000 |
| O017 | B02 | T1 | C007 | 12 | C_WAIT | 117,000 |
| O018 | B02 | T1 | C010 | 12 | C_WAIT | 118,000 |
| O019 | B02 | T1 | — | 12 | C_WAIT | 119,000 |
| O020 | B02 | T1 | C002 | 12 | C_FIN | 120,000 |
| O021 | B02 | T1 | C003 | 12 | C_FIN | 121,000 |
| O022 | B02 | T1 | C006 | 20 | C_FIN | 122,000 |
| O023 | B02 | T1 | C008 | 12 | C_FIN | 123,000 |
| O024 | B02 | T1 | C888 | 12 | C_FIN | 124,000 |
| O025 | B03 | T2 | C009 | 12 | C_FIN | 125,000 |
| O026 | B03 | T2 | C010 | 12 | C_FIN | 126,000 |
| O027 | B03 | T2 | C011 | 12 | C_FIN | 127,000 |
| O028 | B03 | T2 | C002 | 12 | C_FIN | 128,000 |
| O029 | B03 | T2 | C001 | 12 | C_FIN | 129,000 |
| O030 | B03 | T2 | C006 | 12 | C_FIN | 130,000 |
| O031 | B03 | T2 | C777 | 12 | C_FIN | 131,000 |
| O032 | B03 | T2 | — | 12 | C_FIN | 132,000 |
| O033 | B03 | T2 | C009 | 12 | C_WAIT | 133,000 |
| O034 | B03 | T2 | C011 | 12 | C_WAIT | 134,000 |
| O035 | B03 | T1 | C004 | 7 | C_FIN | 135,000 |
| O036 | B03 | T1 | C005 | 8 | C_FIN | 136,000 |

**Note:** `as_of_day` is a relative day offset from a fixed logical epoch in this lesson, not a wall-clock date. `order_amount_vnd` is simulated at order grain; never sum it directly with line amounts to judge accuracy, as the fixture intentionally does not reconcile order totals to line totals.

### 4.3. Source Order Lines Table (50 Rows)

| Line | Order FK | Tenant | Product FK | Product snapshot | Qty | Unit VND |
|---|---|---|---|---|---:|---:|
| L001 | O001 | T1 | P001 | P_FIN | 1 | 5,250 |
| L002 | O002 | T1 | P001 | P_FIN | 1 | 5,500 |
| L003 | O003 | T1 | P003 | P_FIN | 2 | 5,750 |
| L004 | O004 | T1 | P001 | P_FIN | 1 | 6,000 |
| L005 | O005 | T1 | P001 | P_FIN | 1 | 6,250 |
| L006 | O006 | T1 | P999 | P_FIN | 2 | 6,500 |
| L007 | O007 | T1 | P001 | P_FIN | 1 | 6,750 |
| L008 | O008 | T1 | P001 | P_FIN | 1 | 7,000 |
| L009 | O009 | T1 | P006 | P_FIN | 2 | 7,250 |
| L010 | O010 | T1 | P001 | P_FIN | 1 | 7,500 |
| L011 | O011 | T1 | P001 | P_FIN | 1 | 7,750 |
| L012 | O012 | T1 | P001 | P_FIN | 2 | 8,000 |
| L013 | O013 | T1 | P001 | P_FIN | 1 | 8,250 |
| L014 | O014 | T1 | — | P_FIN | 1 | 8,500 |
| L015 | O015 | T1 | P001 | P_FIN | 2 | 8,750 |
| L016 | O016 | T1 | P001 | P_FIN | 1 | 9,000 |
| L017 | O017 | T1 | P001 | P_FIN | 1 | 9,250 |
| L018 | O018 | T1 | P001 | P_FIN | 2 | 9,500 |
| L019 | O019 | T1 | P001 | P_FIN | 1 | 9,750 |
| L020 | O020 | T1 | P001 | P_FIN | 1 | 10,000 |
| L021 | O021 | T1 | P001 | P_FIN | 2 | 10,250 |
| L022 | O022 | T1 | P001 | P_FIN | 1 | 10,500 |
| L023 | O023 | T1 | P001 | P_FIN | 1 | 10,750 |
| L024 | O024 | T1 | P001 | P_FIN | 2 | 11,000 |
| L025 | O025 | T2 | P006 | P_FIN | 1 | 11,250 |
| L026 | O026 | T2 | P007 | P_FIN | 1 | 11,500 |
| L027 | O027 | T2 | P006 | P_FIN | 2 | 11,750 |
| L028 | O028 | T2 | P006 | P_FIN | 1 | 12,000 |
| L029 | O029 | T2 | P005 | P_FIN | 1 | 12,250 |
| L030 | O030 | T2 | P006 | P_FIN | 2 | 12,500 |
| L031 | O031 | T2 | P888 | P_FIN | 1 | 12,750 |
| L032 | O032 | T2 | P006 | P_FIN | 1 | 13,000 |
| L033 | O033 | T2 | P001 | P_WAIT | 2 | 13,250 |
| L034 | O034 | T2 | P007 | P_WAIT | 1 | 13,500 |
| L035 | O035 | T1 | P001 | P_FIN | 1 | 13,750 |
| L036 | O036 | T1 | P003 | P_FIN | 2 | 14,000 |
| L037 | O001 | T1 | P002 | P_FIN | 1 | 14,250 |
| L038 | O004 | T1 | P003 | P_FIN | 1 | 14,500 |
| L039 | O005 | T1 | P006 | P_FIN | 2 | 14,750 |
| L040 | O012 | T1 | P999 | P_FIN | 1 | 15,000 |
| L041 | O025 | T2 | P001 | P_FIN | 1 | 15,250 |
| L042 | O027 | T2 | — | P_FIN | 2 | 15,500 |
| L043 | O030 | T2 | P005 | P_FIN | 1 | 15,750 |
| L044 | O036 | T1 | P001 | P_FIN | 1 | 16,000 |
| L045 | O999 | T1 | P001 | P_FIN | 2 | 16,250 |
| L046 | — | T1 | P001 | P_FIN | 1 | 16,500 |
| L047 | O013 | T1 | P003 | P_WAIT | 1 | 16,750 |
| L048 | O028 | T2 | P007 | P_FIN | 2 | 17,000 |
| L049 | O025 | T1 | P001 | P_FIN | 1 | 17,250 |
| L050 | O888 | T2 | P001 | P_FIN | 1 | 17,500 |

Only `line_id` is a unique surrogate key in the line-items table. `order_id` repeats validly because one order has multiple lines; **that is a valid one-to-many relationship**, not an order duplicate. Conversely, joining a line to multiple product versions (not modeled in this fixture) would be a fan-out needing investigation.

### 4.4. Golden Totals with One Primary Status per Record

**Order → customer (36):**

| Status | Orders | Meaning |
|---|---:|---|
| MATCH_ACTIVE | **14** | Exactly one effective ACTIVE reference |
| MATCH_INACTIVE | **3** | Reference exists yet INACTIVE |
| NOT_YET_EFFECTIVE | **2** | Version not yet effective on order day |
| EXPIRED_REFERENCE | **1** | Only expired versions exist |
| TEMPORAL_GAP | **1** | Gap between versions |
| AMBIGUOUS_EFFECTIVE | **2** | Overlapping versions |
| WRONG_TENANT | **3** | Reference ID exists only in another tenant |
| NO_REFERENCE | **3** | Absent across all tenants |
| MISSING_CUSTOMER_KEY | **3** | NULL foreign key |
| UNKNOWN_REFERENCE_NOT_FINAL | **4** | Reference snapshot PENDING |
| **Total** | **36** | Zero lost orders |

**Line → order → product (50):**

| Status | Lines |
|---|---:|
| PRODUCT_ACTIVE | **29** |
| PRODUCT_INACTIVE | **5** |
| NO_PRODUCT | **3** |
| PRODUCT_WRONG_TENANT | **4** |
| MISSING_PRODUCT_KEY | **2** |
| UNKNOWN_PRODUCT_NOT_FINAL | **3** |
| NO_ORDER | **2** |
| MISSING_ORDER_KEY | **1** |
| TENANT_ORDER_MISMATCH | **1** |
| **Total** | **50** |

**Critical denominators:** 36 source orders; **4 UNKNOWN**, so only 32 orders are decidable at cutoff, with 14 MATCH_ACTIVE. Among lines, **46/50** pass order+tenant integrity (50 minus 1 missing order key, 2 no order, 1 tenant mismatch). Of those 46 lines, 2 lack product keys and 3 are PENDING; **41** have product keys and FINAL references for evaluation: 29 ACTIVE, 5 INACTIVE, 4 WRONG_TENANT, 3 NO_PRODUCT. Never lump UNKNOWN into PASS or divide 29/50 as "accurate product reference rate" without stating the denominator.

## 5. PostgreSQL 14+: Creating All Lab Tables

### 5.1. Four Reference Snapshot States

~~~sql
CREATE TEMP TABLE dq_prof_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    entity_type TEXT NOT NULL,
    snapshot_state TEXT NOT NULL
        CHECK(snapshot_state IN ('FINAL','PENDING'))
);
INSERT INTO dq_prof_snapshots VALUES
 ('C_FIN','CUSTOMER','FINAL'),
 ('C_WAIT','CUSTOMER','PENDING'),
 ('P_FIN','PRODUCT','FINAL'),
 ('P_WAIT','PRODUCT','PENDING');

CREATE TEMP TABLE dq_prof_manifest (
    batch_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    expected_orders INTEGER NOT NULL CHECK(expected_orders>0)
);
INSERT INTO dq_prof_manifest VALUES
 ('B01','WEB',12),
 ('B02','POS',12),
 ('B03','PARTNER',12);
~~~

FINAL/PENDING flags in the fixture represent **assumed authoritative evidence**. In real systems, snapshot status must be issued by the catalog/CDC manifest owner with version, cutoff, accepted partitions, and completion timestamp; **never trust a FINAL flag sent by the order producer itself**.

### 5.2. Customer History (16 Versions) and Products (8 Rows)

~~~sql
CREATE TEMP TABLE dq_prof_customer_history (
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    customer_version TEXT NOT NULL,
    valid_from_day INTEGER NOT NULL,
    valid_to_day INTEGER,
    lifecycle TEXT NOT NULL
       CHECK(lifecycle IN ('ACTIVE','INACTIVE')),
    PRIMARY KEY(tenant_id,customer_id,customer_version),
    CHECK(valid_to_day IS NULL OR valid_to_day>valid_from_day)
);
INSERT INTO dq_prof_customer_history VALUES
  ('T1', 'C001', 'v1', 0, 20, 'ACTIVE'),
  ('T1', 'C001', 'v2', 20, NULL, 'ACTIVE'),
  ('T1', 'C002', 'v1', 0, NULL, 'ACTIVE'),
  ('T1', 'C003', 'v1', 0, NULL, 'INACTIVE'),
  ('T1', 'C004', 'v1', 10, NULL, 'ACTIVE'),
  ('T1', 'C005', 'v1', 0, 10, 'ACTIVE'),
  ('T1', 'C006', 'v1', 0, 30, 'ACTIVE'),
  ('T1', 'C006', 'v2', 20, NULL, 'ACTIVE'),
  ('T1', 'C007', 'v1', 0, NULL, 'ACTIVE'),
  ('T1', 'C008', 'v1', 0, NULL, 'ACTIVE'),
  ('T2', 'C002', 'v1', 0, NULL, 'ACTIVE'),
  ('T2', 'C009', 'v1', 0, NULL, 'ACTIVE'),
  ('T2', 'C010', 'v1', 0, NULL, 'INACTIVE'),
  ('T2', 'C011', 'v1', 0, NULL, 'ACTIVE'),
  ('T1', 'C012', 'v1', 0, 10, 'ACTIVE'),
  ('T1', 'C012', 'v2', 20, NULL, 'ACTIVE');

CREATE TEMP TABLE dq_prof_products (
    tenant_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    product_status TEXT NOT NULL
      CHECK(product_status IN ('ACTIVE','INACTIVE')),
    PRIMARY KEY(tenant_id,product_id)
);
INSERT INTO dq_prof_products VALUES
  ('T1', 'P001', 'ACTIVE'),
  ('T1', 'P002', 'ACTIVE'),
  ('T1', 'P003', 'INACTIVE'),
  ('T1', 'P004', 'ACTIVE'),
  ('T1', 'P005', 'ACTIVE'),
  ('T2', 'P001', 'ACTIVE'),
  ('T2', 'P006', 'ACTIVE'),
  ('T2', 'P007', 'INACTIVE');
~~~

T1/C006 overlaps; T1/C012 has a temporal gap. They are **intentionally kept in the fixture** for detection rather than adding an exclusion constraint blocking bad data from loading. Production tables may add range-exclusion constraints after cleanup and business-ownership sign-off.

### 5.3. Orders and Order Lines Without Enforced FOREIGN KEY Constraints

~~~sql
CREATE TEMP TABLE dq_prof_orders (
    order_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    customer_id TEXT,
    as_of_day INTEGER NOT NULL,
    customer_snapshot_id TEXT NOT NULL,
    order_amount_vnd NUMERIC(14,0) NOT NULL
);
INSERT INTO dq_prof_orders VALUES
  ('O001', 'B01', 'WEB', 'T1', 'C001', 5, 'C_FIN', 101000),
  ('O002', 'B01', 'WEB', 'T1', 'C001', 25, 'C_FIN', 102000),
  ('O003', 'B01', 'WEB', 'T1', 'C002', 8, 'C_FIN', 103000),
  ('O004', 'B01', 'WEB', 'T1', 'C003', 8, 'C_FIN', 104000),
  ('O005', 'B01', 'WEB', 'T1', 'C004', 5, 'C_FIN', 105000),
  ('O006', 'B01', 'WEB', 'T1', 'C004', 12, 'C_FIN', 106000),
  ('O007', 'B01', 'WEB', 'T1', 'C005', 20, 'C_FIN', 107000),
  ('O008', 'B01', 'WEB', 'T1', 'C005', 5, 'C_FIN', 108000),
  ('O009', 'B01', 'WEB', 'T1', 'C006', 25, 'C_FIN', 109000),
  ('O010', 'B01', 'WEB', 'T1', 'C006', 12, 'C_FIN', 110000),
  ('O011', 'B01', 'WEB', 'T1', 'C009', 12, 'C_FIN', 111000),
  ('O012', 'B01', 'WEB', 'T1', 'C999', 12, 'C_FIN', 112000),
  ('O013', 'B02', 'POS', 'T1', NULL, 12, 'C_FIN', 113000),
  ('O014', 'B02', 'POS', 'T1', 'C012', 15, 'C_FIN', 114000),
  ('O015', 'B02', 'POS', 'T1', 'C012', 5, 'C_FIN', 115000),
  ('O016', 'B02', 'POS', 'T1', 'C012', 25, 'C_FIN', 116000),
  ('O017', 'B02', 'POS', 'T1', 'C007', 12, 'C_WAIT', 117000),
  ('O018', 'B02', 'POS', 'T1', 'C010', 12, 'C_WAIT', 118000),
  ('O019', 'B02', 'POS', 'T1', NULL, 12, 'C_WAIT', 119000),
  ('O020', 'B02', 'POS', 'T1', 'C002', 12, 'C_FIN', 120000),
  ('O021', 'B02', 'POS', 'T1', 'C003', 12, 'C_FIN', 121000),
  ('O022', 'B02', 'POS', 'T1', 'C006', 20, 'C_FIN', 122000),
  ('O023', 'B02', 'POS', 'T1', 'C008', 12, 'C_FIN', 123000),
  ('O024', 'B02', 'POS', 'T1', 'C888', 12, 'C_FIN', 124000),
  ('O025', 'B03', 'PARTNER', 'T2', 'C009', 12, 'C_FIN', 125000),
  ('O026', 'B03', 'PARTNER', 'T2', 'C010', 12, 'C_FIN', 126000),
  ('O027', 'B03', 'PARTNER', 'T2', 'C011', 12, 'C_FIN', 127000),
  ('O028', 'B03', 'PARTNER', 'T2', 'C002', 12, 'C_FIN', 128000),
  ('O029', 'B03', 'PARTNER', 'T2', 'C001', 12, 'C_FIN', 129000),
  ('O030', 'B03', 'PARTNER', 'T2', 'C006', 12, 'C_FIN', 130000),
  ('O031', 'B03', 'PARTNER', 'T2', 'C777', 12, 'C_FIN', 131000),
  ('O032', 'B03', 'PARTNER', 'T2', NULL, 12, 'C_FIN', 132000),
  ('O033', 'B03', 'PARTNER', 'T2', 'C009', 12, 'C_WAIT', 133000),
  ('O034', 'B03', 'PARTNER', 'T2', 'C011', 12, 'C_WAIT', 134000),
  ('O035', 'B03', 'PARTNER', 'T1', 'C004', 7, 'C_FIN', 135000),
  ('O036', 'B03', 'PARTNER', 'T1', 'C005', 8, 'C_FIN', 136000);

CREATE TEMP TABLE dq_prof_order_lines (
    line_id TEXT PRIMARY KEY,
    order_id TEXT,
    tenant_id TEXT NOT NULL,
    product_id TEXT,
    product_snapshot_id TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity>0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
       CHECK(unit_price_vnd>=0)
);
INSERT INTO dq_prof_order_lines VALUES
  ('L001', 'O001', 'T1', 'P001', 'P_FIN', 1, 5250),
  ('L002', 'O002', 'T1', 'P001', 'P_FIN', 1, 5500),
  ('L003', 'O003', 'T1', 'P003', 'P_FIN', 2, 5750),
  ('L004', 'O004', 'T1', 'P001', 'P_FIN', 1, 6000),
  ('L005', 'O005', 'T1', 'P001', 'P_FIN', 1, 6250),
  ('L006', 'O006', 'T1', 'P999', 'P_FIN', 2, 6500),
  ('L007', 'O007', 'T1', 'P001', 'P_FIN', 1, 6750),
  ('L008', 'O008', 'T1', 'P001', 'P_FIN', 1, 7000),
  ('L009', 'O009', 'T1', 'P006', 'P_FIN', 2, 7250),
  ('L010', 'O010', 'T1', 'P001', 'P_FIN', 1, 7500),
  ('L011', 'O011', 'T1', 'P001', 'P_FIN', 1, 7750),
  ('L012', 'O012', 'T1', 'P001', 'P_FIN', 2, 8000),
  ('L013', 'O013', 'T1', 'P001', 'P_FIN', 1, 8250),
  ('L014', 'O014', 'T1', NULL, 'P_FIN', 1, 8500),
  ('L015', 'O015', 'T1', 'P001', 'P_FIN', 2, 8750),
  ('L016', 'O016', 'T1', 'P001', 'P_FIN', 1, 9000),
  ('L017', 'O017', 'T1', 'P001', 'P_FIN', 1, 9250),
  ('L018', 'O018', 'T1', 'P001', 'P_FIN', 2, 9500),
  ('L019', 'O019', 'T1', 'P001', 'P_FIN', 1, 9750),
  ('L020', 'O020', 'T1', 'P001', 'P_FIN', 1, 10000),
  ('L021', 'O021', 'T1', 'P001', 'P_FIN', 2, 10250),
  ('L022', 'O022', 'T1', 'P001', 'P_FIN', 1, 10500),
  ('L023', 'O023', 'T1', 'P001', 'P_FIN', 1, 10750),
  ('L024', 'O024', 'T1', 'P001', 'P_FIN', 2, 11000),
  ('L025', 'O025', 'T2', 'P006', 'P_FIN', 1, 11250),
  ('L026', 'O026', 'T2', 'P007', 'P_FIN', 1, 11500),
  ('L027', 'O027', 'T2', 'P006', 'P_FIN', 2, 11750),
  ('L028', 'O028', 'T2', 'P006', 'P_FIN', 1, 12000),
  ('L029', 'O029', 'T2', 'P005', 'P_FIN', 1, 12250),
  ('L030', 'O030', 'T2', 'P006', 'P_FIN', 2, 12500),
  ('L031', 'O031', 'T2', 'P888', 'P_FIN', 1, 12750),
  ('L032', 'O032', 'T2', 'P006', 'P_FIN', 1, 13000),
  ('L033', 'O033', 'T2', 'P001', 'P_WAIT', 2, 13250),
  ('L034', 'O034', 'T2', 'P007', 'P_WAIT', 1, 13500),
  ('L035', 'O035', 'T1', 'P001', 'P_FIN', 1, 13750),
  ('L036', 'O036', 'T1', 'P003', 'P_FIN', 2, 14000),
  ('L037', 'O001', 'T1', 'P002', 'P_FIN', 1, 14250),
  ('L038', 'O004', 'T1', 'P003', 'P_FIN', 1, 14500),
  ('L039', 'O005', 'T1', 'P006', 'P_FIN', 2, 14750),
  ('L040', 'O012', 'T1', 'P999', 'P_FIN', 1, 15000),
  ('L041', 'O025', 'T2', 'P001', 'P_FIN', 1, 15250),
  ('L042', 'O027', 'T2', NULL, 'P_FIN', 2, 15500),
  ('L043', 'O030', 'T2', 'P005', 'P_FIN', 1, 15750),
  ('L044', 'O036', 'T1', 'P001', 'P_FIN', 1, 16000),
  ('L045', 'O999', 'T1', 'P001', 'P_FIN', 2, 16250),
  ('L046', NULL, 'T1', 'P001', 'P_FIN', 1, 16500),
  ('L047', 'O013', 'T1', 'P003', 'P_WAIT', 1, 16750),
  ('L048', 'O028', 'T2', 'P007', 'P_FIN', 2, 17000),
  ('L049', 'O025', 'T1', 'P001', 'P_FIN', 1, 17250),
  ('L050', 'O888', 'T2', 'P001', 'P_FIN', 1, 17500);
~~~

**Intentionally omit FKs** `dq_prof_order_lines.order_id REFERENCES dq_prof_orders` and `orders.customer_id REFERENCES customer_history.customer_id`: orphan records and SCD2 ambiguities must **exist in the raw profiling zone** to be analyzed. Consumption tables may apply controls or rejections per approved policy; never let database load rejections "hide" true upstream defect rates.

### 5.4. Start with Pure Reconciliation

~~~sql
SELECT 'customers_versions' AS object,COUNT(*) AS rows
FROM dq_prof_customer_history
UNION ALL
SELECT 'products',COUNT(*) FROM dq_prof_products
UNION ALL
SELECT 'orders',COUNT(*) FROM dq_prof_orders
UNION ALL
SELECT 'order_lines',COUNT(*) FROM dq_prof_order_lines
UNION ALL
SELECT 'snapshots',COUNT(*) FROM dq_prof_snapshots;
~~~

Expected: **16, 8, 36, 50, 4 rows** respectively. If input counts differ from expected, stop before checking goldens: never treat only the rows that joined successfully as the source denominator.

## 6. PostgreSQL: Evaluating Order → Customer Point-in-Time Relationships

### 6.1. Count Effective Versions Without Multiplying Rows via JOIN

First produce **one evidence row per order**. Both `LATERAL` subqueries below aggregate, so every order yields exactly one row even when customer history holds multiple versions.

~~~sql
CREATE TEMP VIEW dq_prof_order_evidence AS
SELECT
    o.*,
    s.snapshot_state,
    c.same_tenant_versions,
    c.effective_versions,
    c.effective_active_versions,
    c.has_past_version,
    c.has_future_version,
    x.other_tenant_versions
FROM dq_prof_orders AS o
LEFT JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=o.customer_snapshot_id
 AND s.entity_type='CUSTOMER'
LEFT JOIN LATERAL (
    SELECT
        COUNT(*) AS same_tenant_versions,
        COUNT(*) FILTER (
            WHERE h.valid_from_day<=o.as_of_day
              AND (
                h.valid_to_day IS NULL
                OR o.as_of_day<h.valid_to_day
              )
        ) AS effective_versions,
        COUNT(*) FILTER (
            WHERE h.valid_from_day<=o.as_of_day
              AND (
                h.valid_to_day IS NULL
                OR o.as_of_day<h.valid_to_day
              )
              AND h.lifecycle='ACTIVE'
        ) AS effective_active_versions,
        COALESCE(BOOL_OR(
          h.valid_to_day IS NOT NULL
          AND h.valid_to_day<=o.as_of_day
        ),FALSE) AS has_past_version,
        COALESCE(BOOL_OR(
          h.valid_from_day>o.as_of_day
        ),FALSE) AS has_future_version
    FROM dq_prof_customer_history AS h
    WHERE h.tenant_id=o.tenant_id
      AND h.customer_id=o.customer_id
) AS c ON TRUE
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS other_tenant_versions
    FROM dq_prof_customer_history AS h
    WHERE h.customer_id=o.customer_id
      AND h.tenant_id<>o.tenant_id
) AS x ON TRUE;
~~~

**Note:** Computing evidence fields does not yet declare violations. For example, O018 lacks a same-tenant key, yet snapshot `C_WAIT` is not FINAL so its primary status must be **UNKNOWN_REFERENCE_NOT_FINAL**, not NO_REFERENCE. `effective_versions` uses an **exclusive** upper bound to avoid double-matching on version-transition days.

### 6.2. Single-Status Classifier per Order

~~~sql
CREATE TEMP VIEW dq_prof_order_assessed AS
SELECT
    e.*,
    CASE
      WHEN e.customer_id IS NULL
        THEN 'MISSING_CUSTOMER_KEY'

      WHEN e.snapshot_state IS NULL
        THEN 'REFERENCE_SNAPSHOT_MISSING'

      WHEN e.snapshot_state<>'FINAL'
        THEN 'UNKNOWN_REFERENCE_NOT_FINAL'

      WHEN e.effective_versions>1
        THEN 'AMBIGUOUS_EFFECTIVE'

      WHEN e.effective_versions=1
        THEN CASE
          WHEN e.effective_active_versions=1
            THEN 'MATCH_ACTIVE'
          ELSE 'MATCH_INACTIVE'
        END

      WHEN e.same_tenant_versions=0
        THEN CASE
          WHEN e.other_tenant_versions>0
            THEN 'WRONG_TENANT'
          ELSE 'NO_REFERENCE'
        END

      WHEN e.has_past_version
       AND e.has_future_version
        THEN 'TEMPORAL_GAP'

      WHEN e.has_future_version
        THEN 'NOT_YET_EFFECTIVE'

      WHEN e.has_past_version
        THEN 'EXPIRED_REFERENCE'

      ELSE 'UNCLASSIFIED_TEMPORAL'
    END AS relationship_status
FROM dq_prof_order_evidence AS e;
~~~

Branches `REFERENCE_SNAPSHOT_MISSING` and `UNCLASSIFIED_TEMPORAL` are **defensive guards for non-fixture data**; golden outputs do not trigger them. In production, hitting them signals a **control/data contract issue**—never map them to PASS.

### 6.3. Compare Counts Against the Right Population

~~~sql
SELECT
    relationship_status,
    COUNT(*) AS order_rows,
    SUM(order_amount_vnd) AS order_amount_vnd
FROM dq_prof_order_assessed
GROUP BY relationship_status
ORDER BY relationship_status;

SELECT
    COUNT(*) AS assessed_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    SUM(order_amount_vnd) AS source_order_amount
FROM dq_prof_order_assessed;
~~~

Expected: **36 rows, 36 unique order IDs, 4,266,000 VND source total**. Status counts sum to 36 as in Section 4.4; `MATCH_ACTIVE=14`, `UNKNOWN_REFERENCE_NOT_FINAL=4`. This is **source order-grain money**, not confirmed loss or blocked amount; business impact/severity and source authority are needed before classifying impact.

### 6.4. Check Eligibility by Snapshot and Key

~~~sql
SELECT
    COUNT(*) FILTER (
      WHERE customer_id IS NULL
    ) AS missing_customer_keys,
    COUNT(*) FILTER (
      WHERE customer_id IS NOT NULL
        AND snapshot_state='FINAL'
    ) AS finalized_nonnull_fk_rows,
    COUNT(*) FILTER (
      WHERE relationship_status='MATCH_ACTIVE'
    ) AS effective_active,
    COUNT(*) FILTER (
      WHERE relationship_status='UNKNOWN_REFERENCE_NOT_FINAL'
    ) AS pending_nonnull_fk
FROM dq_prof_order_assessed;
~~~

Expected: **3 missing, 29 finalized nonnull FK, 14 active matches, 4 pending nonnull FK**. Among the **29** having both a key and FINAL reference, active-match share is **14/29≈48.28%**. Report **3 missing/36** and **4 pending/36** separately; never announce 14/29 as "only 48.28% of orders in the whole system are valid," since money, product rules, and inactive-customer policies remain separate.

## 7. PostgreSQL: Finding Invalid References and SCD2 Timing Issues

### 7.1. Distinguish Strict Anti-Join from Point-in-Time Anti-Join

**No same-tenant key in any version (FINAL and nonnull FK):**

~~~sql
SELECT o.order_id,o.tenant_id,o.customer_id
FROM dq_prof_orders AS o
JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=o.customer_snapshot_id
 AND s.entity_type='CUSTOMER'
WHERE o.customer_id IS NOT NULL
  AND s.snapshot_state='FINAL'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_prof_customer_history AS h
      WHERE h.tenant_id=o.tenant_id
        AND h.customer_id=o.customer_id
  )
ORDER BY o.order_id;
~~~

Expected **6 rows**: O011, O012, O024, O029, O030, O031. Of these, **3 are WRONG_TENANT** (O011, O029, O030) and **3 are NO_REFERENCE** (O012, O024, O031). Thus **anti-join 6 does not mean 6 "exist nowhere."**

**No effective version at `as_of_day` (FINAL and nonnull FK):**

~~~sql
SELECT o.order_id,o.tenant_id,o.customer_id,o.as_of_day
FROM dq_prof_orders AS o
JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=o.customer_snapshot_id
 AND s.entity_type='CUSTOMER'
WHERE o.customer_id IS NOT NULL
  AND s.snapshot_state='FINAL'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_prof_customer_history AS h
      WHERE h.tenant_id=o.tenant_id
        AND h.customer_id=o.customer_id
        AND h.valid_from_day<=o.as_of_day
        AND (
          h.valid_to_day IS NULL
          OR o.as_of_day<h.valid_to_day
        )
  )
ORDER BY o.order_id;
~~~

Expected **10 rows**: the 6 lacking same-tenant keys, plus O005/O035 NOT_YET_EFFECTIVE, O007 EXPIRED_REFERENCE, and O014 TEMPORAL_GAP. **MATCH_INACTIVE is excluded here** because an effective version exists, even if it may fail business eligibility.

### 7.2. The Multi-Row JOIN Trap: O009 and O022

~~~sql
SELECT
    o.order_id,
    COUNT(h.customer_version) AS effective_matches
FROM dq_prof_orders AS o
JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=o.customer_snapshot_id
 AND s.entity_type='CUSTOMER'
LEFT JOIN dq_prof_customer_history AS h
  ON h.tenant_id=o.tenant_id
 AND h.customer_id=o.customer_id
 AND h.valid_from_day<=o.as_of_day
 AND (
   h.valid_to_day IS NULL
   OR o.as_of_day<h.valid_to_day
 )
WHERE o.customer_id IS NOT NULL
  AND s.snapshot_state='FINAL'
GROUP BY o.order_id
HAVING COUNT(h.customer_version)>1
ORDER BY o.order_id;
~~~

Expected: **O009=2, O022=2**. Using a direct JOIN to SUM `order_amount_vnd` would **double-count** both orders. Always verify cardinality first, then SUM strictly at order grain in `dq_prof_order_assessed` or a proven-unique source.

### 7.3. Profiling the History Table Directly: Overlaps and Gaps

Use window functions to compare consecutive **versions per tenant/customer**, even before any order references them:

~~~sql
WITH sequenced AS (
    SELECT
        tenant_id,customer_id,customer_version,
        valid_from_day,valid_to_day,
        LAG(valid_to_day) OVER (
            PARTITION BY tenant_id,customer_id
            ORDER BY valid_from_day,customer_version
        ) AS previous_valid_to_day,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id,customer_id
            ORDER BY valid_from_day,customer_version
        ) AS version_number
    FROM dq_prof_customer_history
)
SELECT
    tenant_id,customer_id,customer_version,
    previous_valid_to_day,valid_from_day,
    CASE
      WHEN version_number=1 THEN 'FIRST_VERSION'
      WHEN previous_valid_to_day IS NULL
        THEN 'OPEN_ENDED_OVERLAP'
      WHEN valid_from_day<previous_valid_to_day
        THEN 'SCD_OVERLAP'
      WHEN valid_from_day>previous_valid_to_day
        THEN 'SCD_GAP'
      ELSE 'CONTIGUOUS'
    END AS scd_relation
FROM sequenced
ORDER BY tenant_id,customer_id,valid_from_day;
~~~

T1/C001 v2: **CONTIGUOUS** (starts at 20 right when v1 ends at 20); T1/C006 v2: **SCD_OVERLAP** (starts at 20 before v1 ends at 30); T1/C012 v2: **SCD_GAP** (starts at 20 after v1 ends at 10).

**Caution:** this `LAG` query inspects version ordering in the fixture; it does not prove version rows are free of full-row duplicates or have unique business identities. When SCD2 includes same-day versions, null starts, or technical replays, verify duplicate versions/source grain and tie-breaking **per contract**, rather than ordering arbitrarily by a timestamp.

### 7.4. Key Cases to Inspect by Individual ID

~~~sql
SELECT
    order_id,tenant_id,customer_id,as_of_day,
    snapshot_state,same_tenant_versions,
    effective_versions,effective_active_versions,
    other_tenant_versions,relationship_status
FROM dq_prof_order_assessed
WHERE order_id IN (
 'O001','O002','O005','O007','O009','O011',
 'O013','O014','O017','O019','O022','O029'
)
ORDER BY order_id;
~~~

These results cross-check against the golden ID mapping in Section 11. During debugging, **retain full columns** so learners distinguish missing keys, ineffective versions, wrong tenants, overlaps, and PENDING states instead of seeing one generic "orphan" label.

## 8. PostgreSQL: Order Line → Order → Product Relationships

### 8.1. Why Check Order Before Product?

If a line lacks `order_id` or points to a nonexistent order, product lookup cannot make the line publishable. For instance, L045 points to nonexistent O999 while referencing active product T1/P001; joining only `products` would falsely mark L045 valid. L049 points to existing O025 yet declares T1 while the order belongs to T2, so `TENANT_ORDER_MISMATCH` must fire **before** checking whether P001 is valid in T1.

### 8.2. Evidence View Checking Namespace and Snapshot

~~~sql
CREATE TEMP VIEW dq_prof_line_evidence AS
SELECT
    l.*,
    l.quantity * l.unit_price_vnd AS line_amount_vnd,
    o.tenant_id AS parent_tenant_id,
    o.order_id AS parent_order_id,
    s.snapshot_state AS product_snapshot_state,
    p.product_status,
    x.other_tenant_products
FROM dq_prof_order_lines AS l
LEFT JOIN dq_prof_orders AS o
  ON o.order_id=l.order_id
LEFT JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=l.product_snapshot_id
 AND s.entity_type='PRODUCT'
LEFT JOIN dq_prof_products AS p
  ON p.tenant_id=l.tenant_id
 AND p.product_id=l.product_id
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS other_tenant_products
    FROM dq_prof_products AS other_p
    WHERE other_p.product_id=l.product_id
      AND other_p.tenant_id<>l.tenant_id
) AS x ON TRUE;
~~~

Products are keyed by `(tenant_id,product_id)` so exact joins yield at most one row. If a production catalog uses SCD2, compute effective-match cardinality just like customers rather than assuming uniqueness in SQL.

### 8.3. Standard Classifier per Line

~~~sql
CREATE TEMP VIEW dq_prof_line_assessed AS
SELECT
    e.*,
    CASE
      WHEN e.order_id IS NULL
        THEN 'MISSING_ORDER_KEY'

      WHEN e.parent_order_id IS NULL
        THEN 'NO_ORDER'

      WHEN e.tenant_id IS DISTINCT FROM e.parent_tenant_id
        THEN 'TENANT_ORDER_MISMATCH'

      WHEN e.product_id IS NULL
        THEN 'MISSING_PRODUCT_KEY'

      WHEN e.product_snapshot_state IS NULL
        THEN 'PRODUCT_SNAPSHOT_MISSING'

      WHEN e.product_snapshot_state<>'FINAL'
        THEN 'UNKNOWN_PRODUCT_NOT_FINAL'

      WHEN e.product_status='ACTIVE'
        THEN 'PRODUCT_ACTIVE'

      WHEN e.product_status='INACTIVE'
        THEN 'PRODUCT_INACTIVE'

      WHEN e.other_tenant_products>0
        THEN 'PRODUCT_WRONG_TENANT'

      ELSE 'NO_PRODUCT'
    END AS relationship_status
FROM dq_prof_line_evidence AS e;
~~~

Expected **50 rows, 50 unique line IDs**: **29 PRODUCT_ACTIVE**, **5 PRODUCT_INACTIVE**, **4 PRODUCT_WRONG_TENANT**, **3 NO_PRODUCT**, **3 UNKNOWN_PRODUCT_NOT_FINAL**, **2 MISSING_PRODUCT_KEY**, **2 NO_ORDER**, **1 MISSING_ORDER_KEY**, **1 TENANT_ORDER_MISMATCH**. Defensive branch `PRODUCT_SNAPSHOT_MISSING` equals 0 on the fixture.

### 8.4. Line-Grain Counts and Monetary Totals

~~~sql
SELECT
    relationship_status,
    COUNT(*) AS lines,
    SUM(line_amount_vnd) AS amount_vnd
FROM dq_prof_line_assessed
GROUP BY relationship_status
ORDER BY relationship_status;

SELECT
    COUNT(*) AS source_lines,
    COUNT(DISTINCT line_id) AS distinct_lines,
    SUM(line_amount_vnd) AS source_line_amount_vnd
FROM dq_prof_line_assessed;
~~~

Expected: **50 source lines, 50 distinct IDs, 750,750 VND total simulated line amount**. Never call the amount of failing lines a financial loss: lines may be fixable, rejected, or part of multi-line orders; business impact and reference truth are needed first.

### 8.5. SQL Anti-Joins Must Classify Root Causes Properly

**Missing parent order:**

~~~sql
SELECT
    l.line_id,l.order_id,
    CASE WHEN l.order_id IS NULL
      THEN 'MISSING_ORDER_KEY'
      ELSE 'NO_ORDER'
    END AS reason
FROM dq_prof_order_lines AS l
WHERE l.order_id IS NULL
   OR NOT EXISTS (
    SELECT 1 FROM dq_prof_orders AS o
    WHERE o.order_id=l.order_id
  )
ORDER BY l.line_id;
~~~

Expected: **L045 NO_ORDER, L046 MISSING_ORDER_KEY, L050 NO_ORDER**. L049 does **not** appear because order O025 exists; that is a **tenant mismatch** checked next. Unlike strict parent anti-joins, the full classifier also checks product ID, tenant, and snapshot.

**Tenant mismatch against an existing order:**

~~~sql
SELECT
    l.line_id,l.order_id,
    l.tenant_id AS line_tenant,
    o.tenant_id AS order_tenant
FROM dq_prof_order_lines AS l
JOIN dq_prof_orders AS o
  ON o.order_id=l.order_id
WHERE l.tenant_id IS DISTINCT FROM o.tenant_id
ORDER BY l.line_id;
~~~

Expected: **L049 only (T1 vs T2)**. Never mutate a line's `tenant_id` to match the product catalog, as that corrupts relationship audits.

## 9. Combining Both Relationship Paths and Publication Eligibility

### 9.1. `PRODUCT_ACTIVE` Alone Does Not Make a Line Publishable

L001 has product ACTIVE and order O001 MATCH_ACTIVE → passes both relationship checks. Conversely, L011 has product ACTIVE while order O011 has WRONG_TENANT for customer → **not** eligible for publication if business rules require both customer and product validity.

~~~sql
SELECT
    COUNT(*) AS all_source_lines,
    COUNT(*) FILTER (
      WHERE l.relationship_status='PRODUCT_ACTIVE'
    ) AS product_active_lines,
    COUNT(*) FILTER (
      WHERE o.relationship_status='MATCH_ACTIVE'
    ) AS customer_active_parent_lines,
    COUNT(*) FILTER (
      WHERE l.relationship_status='PRODUCT_ACTIVE'
        AND o.relationship_status='MATCH_ACTIVE'
    ) AS both_relations_active,
    SUM(l.line_amount_vnd) FILTER (
      WHERE l.relationship_status='PRODUCT_ACTIVE'
        AND o.relationship_status='MATCH_ACTIVE'
    ) AS both_relations_amount_vnd
FROM dq_prof_line_assessed AS l
LEFT JOIN dq_prof_order_assessed AS o
  ON o.order_id=l.order_id;
~~~

Expected: **50 source lines**, **29 product-active lines**, **14 lines with both product ACTIVE and customer MATCH_ACTIVE**, and **164,750 VND total line amount across those 14 lines**. This shows only **joint eligibility across these two relationships**—it does not prove monetary accuracy, schema compliance, uniqueness, or SLAs across all quality dimensions.

### 9.2. Stratifying Denominators in Line Relationships

Evaluation layers:

1. Source raw: 50 lines.
2. Lines with existing parent order and matching tenant: **46** (excluding L045/L046/L049/L050).
3. Of those 46 lines, missing product ID: **2** → 44 remaining.
4. Product snapshot PENDING: **3** → **41** FINAL/comparable product lines.
5. Of those 41, **29 PRODUCT_ACTIVE**, 5 INACTIVE, 4 WRONG_TENANT, 3 NO_PRODUCT.

Defining "product match-active among comparable" gives 29/41≈**70.73%**. Defining "both relationships active over raw lines" gives 14/50=**28%**. Each ratio answers a different question; always state numerator, denominator, and exclusion reasons.

### 9.3. Classification Flow Diagram

~~~mermaid
flowchart TD
  A["Raw orders 36 / lines 50"] --> B["Source identity + manifest + grain"]
  B --> C["Order → customer snapshot FINAL?"]
  C -->|No| D["UNKNOWN / hold evidence"]
  C -->|Yes| E["Match count by tenant + as-of SCD2"]
  E --> F{"Effective versions?"}
  F -->|0| G["No key / wrong tenant / time gap"]
  F -->|1| H["Active or inactive"]
  F -->|more than 1| I["AMBIGUOUS overlap"]
  B --> J["Line → parent order exists + tenant"]
  J -->|Missing/mismatch| K["Missing order / tenant error"]
  J -->|Valid| L["Product snapshot FINAL?"]
  L -->|No| M["UNKNOWN_PRODUCT"]
  L -->|Yes| N["Product status / cross-tenant / no ref"]
  H --> O["Cross-check business eligibility"]
  N --> O
  O --> P["Metrics, issue ledger, owner review"]
  P --> Q["Approved remediation / re-evaluation"]
~~~

### 9.4. Join Pitfalls That Inflate Monetary Totals

Never write:

~~~sql
-- Intentionally unsafe example: multiplies orders when customer overlaps.
-- SELECT SUM(o.order_amount_vnd)
-- FROM dq_prof_orders AS o
-- JOIN dq_prof_customer_history AS c
--   ON c.tenant_id=o.tenant_id
--  AND c.customer_id=o.customer_id
--  AND c.valid_from_day<=o.as_of_day
--  AND (c.valid_to_day IS NULL OR o.as_of_day<c.valid_to_day);
~~~

For O009 and O022, two effective rows double-count order amounts. To measure impacted amount at order grain, aggregate **on the grain-preserved orders table**. To measure line amount, aggregate **on the grain-preserved lines table**—never sum order amounts and line amounts together.

## 10. Partitioning, Rates, and Reconciliation

### 10.1. Grouping by Batch and Source

~~~sql
SELECT
    batch_id,source_system,relationship_status,
    COUNT(*) AS order_count
FROM dq_prof_order_assessed
GROUP BY batch_id,source_system,relationship_status
ORDER BY batch_id,relationship_status;

SELECT
    m.batch_id,m.expected_orders,
    COUNT(o.order_id) AS received_orders,
    COUNT(DISTINCT o.order_id) AS distinct_orders,
    m.expected_orders=COUNT(DISTINCT o.order_id)
        AS count_matches
FROM dq_prof_manifest AS m
LEFT JOIN dq_prof_orders AS o
  ON o.batch_id=m.batch_id
 AND o.source_system=m.source_system
GROUP BY m.batch_id,m.expected_orders
ORDER BY m.batch_id;
~~~

Expected: **12 order IDs per batch, 36 total**. Yet **`count_matches=TRUE` does not prove key-set completeness**: one expected ID could vanish while an extra ID arrives, keeping counts equal. Production manifests need ID lists, hashes, source offsets, or expected partitions reconciled at cutoff.

### 10.2. SLI Metrics Separating Finality and Applicability

~~~sql
WITH counts AS (
 SELECT
   COUNT(*) AS source_orders,
   COUNT(*) FILTER (
     WHERE relationship_status='MATCH_ACTIVE'
   ) AS active_matches,
   COUNT(*) FILTER (
     WHERE relationship_status='MISSING_CUSTOMER_KEY'
   ) AS missing_fk,
   COUNT(*) FILTER (
     WHERE relationship_status='UNKNOWN_REFERENCE_NOT_FINAL'
   ) AS pending_ref,
   COUNT(*) FILTER (
     WHERE customer_id IS NOT NULL
       AND snapshot_state='FINAL'
   ) AS comparable_order_fk
 FROM dq_prof_order_assessed
)
SELECT
   *,
   active_matches::NUMERIC
      /NULLIF(comparable_order_fk,0)
      AS active_match_share_among_comparable,
   pending_ref::NUMERIC
      /NULLIF(source_orders,0)
      AS pending_share_of_raw
FROM counts;
~~~

Expected: `source_orders=36, active_matches=14, missing_fk=3, pending_ref=4, comparable_order_fk=29`. Ratios `active_match_share=14/29` and `pending_share=4/36` are not interchangeable. **Missing reference evidence** is an operational quality signal, never something to silently drop from dashboards.

### 10.3. NULL Does Not Mean Orphan

Order O019 has `customer_id=NULL` and snapshot `C_WAIT`. By rule precedence, O019 gets `MISSING_CUSTOMER_KEY` rather than UNKNOWN, because no catalog lookup is needed to detect a missing mandatory source key. O018 has `customer_id=C010` and snapshot `C_WAIT`; it must not be called WRONG_TENANT even though in this fixture C010 exists only in T2. Once the reference finalizes, re-evaluation determines the outcome against the authoritative catalog at that point.

In real pipelines, if `customer_id` is **legitimately optional** (guest checkout), a missing key may be `NOT_APPLICABLE` rather than a business violation. This lesson assumes customer IDs are required to teach profiling; real policies must define applicability by order type, channel, and customer type.

## 11. Golden Tests G01–G90 and Per-ID Verification Queries

### 11.1. G01–G36: Expected Relationship Status per Order

This table pins **each logical order ID ↔ one status** under the lesson's source/customer snapshots; never auto-update expected values from actual SQL output to make tests pass.

| Golden ID | Order / batch | Expected order→customer |
|---|---|---|
| G01 | O001 / B01 | `MATCH_ACTIVE` |
| G02 | O002 / B01 | `MATCH_ACTIVE` |
| G03 | O003 / B01 | `MATCH_ACTIVE` |
| G04 | O004 / B01 | `MATCH_INACTIVE` |
| G05 | O005 / B01 | `NOT_YET_EFFECTIVE` |
| G06 | O006 / B01 | `MATCH_ACTIVE` |
| G07 | O007 / B01 | `EXPIRED_REFERENCE` |
| G08 | O008 / B01 | `MATCH_ACTIVE` |
| G09 | O009 / B01 | `AMBIGUOUS_EFFECTIVE` |
| G10 | O010 / B01 | `MATCH_ACTIVE` |
| G11 | O011 / B01 | `WRONG_TENANT` |
| G12 | O012 / B01 | `NO_REFERENCE` |
| G13 | O013 / B02 | `MISSING_CUSTOMER_KEY` |
| G14 | O014 / B02 | `TEMPORAL_GAP` |
| G15 | O015 / B02 | `MATCH_ACTIVE` |
| G16 | O016 / B02 | `MATCH_ACTIVE` |
| G17 | O017 / B02 | `UNKNOWN_REFERENCE_NOT_FINAL` |
| G18 | O018 / B02 | `UNKNOWN_REFERENCE_NOT_FINAL` |
| G19 | O019 / B02 | `MISSING_CUSTOMER_KEY` |
| G20 | O020 / B02 | `MATCH_ACTIVE` |
| G21 | O021 / B02 | `MATCH_INACTIVE` |
| G22 | O022 / B02 | `AMBIGUOUS_EFFECTIVE` |
| G23 | O023 / B02 | `MATCH_ACTIVE` |
| G24 | O024 / B02 | `NO_REFERENCE` |
| G25 | O025 / B03 | `MATCH_ACTIVE` |
| G26 | O026 / B03 | `MATCH_INACTIVE` |
| G27 | O027 / B03 | `MATCH_ACTIVE` |
| G28 | O028 / B03 | `MATCH_ACTIVE` |
| G29 | O029 / B03 | `WRONG_TENANT` |
| G30 | O030 / B03 | `WRONG_TENANT` |
| G31 | O031 / B03 | `NO_REFERENCE` |
| G32 | O032 / B03 | `MISSING_CUSTOMER_KEY` |
| G33 | O033 / B03 | `UNKNOWN_REFERENCE_NOT_FINAL` |
| G34 | O034 / B03 | `UNKNOWN_REFERENCE_NOT_FINAL` |
| G35 | O035 / B03 | `NOT_YET_EFFECTIVE` |
| G36 | O036 / B03 | `MATCH_ACTIVE` |

Key cases:
- G01/G02: C001 transitions cleanly without overlap.
- G09/G22: C006 overlaps; never arbitrarily pick one ACTIVE version.
- G11/G29/G30: wrong tenant, distinct from NO_REFERENCE.
- G13/G19/G32: missing customer key, with G19 also PENDING.
- G14: C012 temporal gap; distinct from future-only or expired-only.
- G17/G18/G33/G34: UNKNOWN because snapshot is not FINAL.

### 11.2. G37–G86: Expected Relationship Status per Order Line

| Golden ID | Line / parent order | Expected line→order→product |
|---|---|---|
| G37 | L001 / O001 | `PRODUCT_ACTIVE` |
| G38 | L002 / O002 | `PRODUCT_ACTIVE` |
| G39 | L003 / O003 | `PRODUCT_INACTIVE` |
| G40 | L004 / O004 | `PRODUCT_ACTIVE` |
| G41 | L005 / O005 | `PRODUCT_ACTIVE` |
| G42 | L006 / O006 | `NO_PRODUCT` |
| G43 | L007 / O007 | `PRODUCT_ACTIVE` |
| G44 | L008 / O008 | `PRODUCT_ACTIVE` |
| G45 | L009 / O009 | `PRODUCT_WRONG_TENANT` |
| G46 | L010 / O010 | `PRODUCT_ACTIVE` |
| G47 | L011 / O011 | `PRODUCT_ACTIVE` |
| G48 | L012 / O012 | `PRODUCT_ACTIVE` |
| G49 | L013 / O013 | `PRODUCT_ACTIVE` |
| G50 | L014 / O014 | `MISSING_PRODUCT_KEY` |
| G51 | L015 / O015 | `PRODUCT_ACTIVE` |
| G52 | L016 / O016 | `PRODUCT_ACTIVE` |
| G53 | L017 / O017 | `PRODUCT_ACTIVE` |
| G54 | L018 / O018 | `PRODUCT_ACTIVE` |
| G55 | L019 / O019 | `PRODUCT_ACTIVE` |
| G56 | L020 / O020 | `PRODUCT_ACTIVE` |
| G57 | L021 / O021 | `PRODUCT_ACTIVE` |
| G58 | L022 / O022 | `PRODUCT_ACTIVE` |
| G59 | L023 / O023 | `PRODUCT_ACTIVE` |
| G60 | L024 / O024 | `PRODUCT_ACTIVE` |
| G61 | L025 / O025 | `PRODUCT_ACTIVE` |
| G62 | L026 / O026 | `PRODUCT_INACTIVE` |
| G63 | L027 / O027 | `PRODUCT_ACTIVE` |
| G64 | L028 / O028 | `PRODUCT_ACTIVE` |
| G65 | L029 / O029 | `PRODUCT_WRONG_TENANT` |
| G66 | L030 / O030 | `PRODUCT_ACTIVE` |
| G67 | L031 / O031 | `NO_PRODUCT` |
| G68 | L032 / O032 | `PRODUCT_ACTIVE` |
| G69 | L033 / O033 | `UNKNOWN_PRODUCT_NOT_FINAL` |
| G70 | L034 / O034 | `UNKNOWN_PRODUCT_NOT_FINAL` |
| G71 | L035 / O035 | `PRODUCT_ACTIVE` |
| G72 | L036 / O036 | `PRODUCT_INACTIVE` |
| G73 | L037 / O001 | `PRODUCT_ACTIVE` |
| G74 | L038 / O004 | `PRODUCT_INACTIVE` |
| G75 | L039 / O005 | `PRODUCT_WRONG_TENANT` |
| G76 | L040 / O012 | `NO_PRODUCT` |
| G77 | L041 / O025 | `PRODUCT_ACTIVE` |
| G78 | L042 / O027 | `MISSING_PRODUCT_KEY` |
| G79 | L043 / O030 | `PRODUCT_WRONG_TENANT` |
| G80 | L044 / O036 | `PRODUCT_ACTIVE` |
| G81 | L045 / O999 | `NO_ORDER` |
| G82 | L046 / NULL | `MISSING_ORDER_KEY` |
| G83 | L047 / O013 | `UNKNOWN_PRODUCT_NOT_FINAL` |
| G84 | L048 / O028 | `PRODUCT_INACTIVE` |
| G85 | L049 / O025 | `TENANT_ORDER_MISMATCH` |
| G86 | L050 / O888 | `NO_ORDER` |

Key cases:
- G81 (L045) and G86 (L050): NO_ORDER.
- G82 (L046): MISSING_ORDER_KEY.
- G85 (L049): TENANT_ORDER_MISMATCH.
- G69/G70/G83: PENDING product source.
- G51 (L015) is PRODUCT_ACTIVE while parent O015 has customer MATCH_ACTIVE; that proves only **both relationships pass together**, not that every quality dimension PASSes.

### 11.3. G87–G90: Population-Level and Governance Invariants

| Test | Requirement |
|---|---|
| **G87** | Source entities contain 16 customer versions, 8 products, 36 orders, 50 lines, 4 snapshots; 3 batches × 12 orders |
| **G88** | 36 order outcomes distributed 14/3/2/1/2/3/3/3/1/4; 50 line outcomes distributed 29/5/3/4/2/3/2/1/1 with exact status names |
| **G89** | Order amount total 4,266,000 VND; line amount total 750,750 VND; **14 both-active lines** totaling 164,750 VND |
| **G90** | T1/C006 overlap; T1/C012 gap; 4 pending nonnull customer refs + 3 pending product lines stay UNKNOWN; **no auto-publish or auto-block from fixture** |

G87–G90 are **complementary checks**, not replacements for G01–G86: two swapped records could leave histograms valid while per-ID relationships fail.

### 11.4. SQL Expected Order Statuses: 36 Literal Vectors

~~~sql
CREATE TEMP TABLE dq_prof_golden_order_status (
    order_id TEXT PRIMARY KEY,
    expected_status TEXT NOT NULL
);
INSERT INTO dq_prof_golden_order_status VALUES
    ('O001','MATCH_ACTIVE'),
    ('O002','MATCH_ACTIVE'),
    ('O003','MATCH_ACTIVE'),
    ('O004','MATCH_INACTIVE'),
    ('O005','NOT_YET_EFFECTIVE'),
    ('O006','MATCH_ACTIVE'),
    ('O007','EXPIRED_REFERENCE'),
    ('O008','MATCH_ACTIVE'),
    ('O009','AMBIGUOUS_EFFECTIVE'),
    ('O010','MATCH_ACTIVE'),
    ('O011','WRONG_TENANT'),
    ('O012','NO_REFERENCE'),
    ('O013','MISSING_CUSTOMER_KEY'),
    ('O014','TEMPORAL_GAP'),
    ('O015','MATCH_ACTIVE'),
    ('O016','MATCH_ACTIVE'),
    ('O017','UNKNOWN_REFERENCE_NOT_FINAL'),
    ('O018','UNKNOWN_REFERENCE_NOT_FINAL'),
    ('O019','MISSING_CUSTOMER_KEY'),
    ('O020','MATCH_ACTIVE'),
    ('O021','MATCH_INACTIVE'),
    ('O022','AMBIGUOUS_EFFECTIVE'),
    ('O023','MATCH_ACTIVE'),
    ('O024','NO_REFERENCE'),
    ('O025','MATCH_ACTIVE'),
    ('O026','MATCH_INACTIVE'),
    ('O027','MATCH_ACTIVE'),
    ('O028','MATCH_ACTIVE'),
    ('O029','WRONG_TENANT'),
    ('O030','WRONG_TENANT'),
    ('O031','NO_REFERENCE'),
    ('O032','MISSING_CUSTOMER_KEY'),
    ('O033','UNKNOWN_REFERENCE_NOT_FINAL'),
    ('O034','UNKNOWN_REFERENCE_NOT_FINAL'),
    ('O035','NOT_YET_EFFECTIVE'),
    ('O036','MATCH_ACTIVE');

SELECT
    COALESCE(g.order_id,a.order_id) AS order_id,
    g.expected_status,
    a.relationship_status AS actual_status
FROM dq_prof_golden_order_status AS g
FULL OUTER JOIN dq_prof_order_assessed AS a
  ON a.order_id=g.order_id
WHERE g.order_id IS NULL
   OR a.order_id IS NULL
   OR g.expected_status
      IS DISTINCT FROM a.relationship_status
ORDER BY order_id;
~~~

**Expected: 0 rows.** `FULL OUTER JOIN` catches both extra non-golden source events and dropped expected orders; `IS DISTINCT FROM` handles NULL safely. Never overwrite goldens to match buggy query output.

### 11.5. SQL Expected Line Statuses: 50 Literal Vectors

~~~sql
CREATE TEMP TABLE dq_prof_golden_line_status (
    line_id TEXT PRIMARY KEY,
    expected_status TEXT NOT NULL
);
INSERT INTO dq_prof_golden_line_status VALUES
    ('L001','PRODUCT_ACTIVE'),
    ('L002','PRODUCT_ACTIVE'),
    ('L003','PRODUCT_INACTIVE'),
    ('L004','PRODUCT_ACTIVE'),
    ('L005','PRODUCT_ACTIVE'),
    ('L006','NO_PRODUCT'),
    ('L007','PRODUCT_ACTIVE'),
    ('L008','PRODUCT_ACTIVE'),
    ('L009','PRODUCT_WRONG_TENANT'),
    ('L010','PRODUCT_ACTIVE'),
    ('L011','PRODUCT_ACTIVE'),
    ('L012','PRODUCT_ACTIVE'),
    ('L013','PRODUCT_ACTIVE'),
    ('L014','MISSING_PRODUCT_KEY'),
    ('L015','PRODUCT_ACTIVE'),
    ('L016','PRODUCT_ACTIVE'),
    ('L017','PRODUCT_ACTIVE'),
    ('L018','PRODUCT_ACTIVE'),
    ('L019','PRODUCT_ACTIVE'),
    ('L020','PRODUCT_ACTIVE'),
    ('L021','PRODUCT_ACTIVE'),
    ('L022','PRODUCT_ACTIVE'),
    ('L023','PRODUCT_ACTIVE'),
    ('L024','PRODUCT_ACTIVE'),
    ('L025','PRODUCT_ACTIVE'),
    ('L026','PRODUCT_INACTIVE'),
    ('L027','PRODUCT_ACTIVE'),
    ('L028','PRODUCT_ACTIVE'),
    ('L029','PRODUCT_WRONG_TENANT'),
    ('L030','PRODUCT_ACTIVE'),
    ('L031','NO_PRODUCT'),
    ('L032','PRODUCT_ACTIVE'),
    ('L033','UNKNOWN_PRODUCT_NOT_FINAL'),
    ('L034','UNKNOWN_PRODUCT_NOT_FINAL'),
    ('L035','PRODUCT_ACTIVE'),
    ('L036','PRODUCT_INACTIVE'),
    ('L037','PRODUCT_ACTIVE'),
    ('L038','PRODUCT_INACTIVE'),
    ('L039','PRODUCT_WRONG_TENANT'),
    ('L040','NO_PRODUCT'),
    ('L041','PRODUCT_ACTIVE'),
    ('L042','MISSING_PRODUCT_KEY'),
    ('L043','PRODUCT_WRONG_TENANT'),
    ('L044','PRODUCT_ACTIVE'),
    ('L045','NO_ORDER'),
    ('L046','MISSING_ORDER_KEY'),
    ('L047','UNKNOWN_PRODUCT_NOT_FINAL'),
    ('L048','PRODUCT_INACTIVE'),
    ('L049','TENANT_ORDER_MISMATCH'),
    ('L050','NO_ORDER');

SELECT
    COALESCE(g.line_id,a.line_id) AS line_id,
    g.expected_status,
    a.relationship_status AS actual_status
FROM dq_prof_golden_line_status AS g
FULL OUTER JOIN dq_prof_line_assessed AS a
  ON a.line_id=g.line_id
WHERE g.line_id IS NULL
   OR a.line_id IS NULL
   OR g.expected_status
      IS DISTINCT FROM a.relationship_status
ORDER BY line_id;
~~~

**Expected: 0 rows.** Both golden tables serve as regression inputs. Production requires versioned policy/source/reference snapshots and signed-off expected deltas whenever business semantics evolve, preserving history intact.

### 11.6. Input/Output Counts and Per-Batch Breakdown

~~~sql
SELECT
    'ORDER' AS object,COUNT(*) AS evaluated,
    COUNT(DISTINCT order_id) AS distinct_ids
FROM dq_prof_order_assessed
UNION ALL
SELECT
    'LINE',COUNT(*),COUNT(DISTINCT line_id)
FROM dq_prof_line_assessed;

SELECT
    a.batch_id,a.relationship_status,
    COUNT(*) AS source_orders
FROM dq_prof_order_assessed AS a
GROUP BY a.batch_id,a.relationship_status
ORDER BY a.batch_id,a.relationship_status;
~~~

Expected: `ORDER=36/36`, `LINE=50/50`. Seeing 37 order rows due to SCD2 fan-out, even if `COUNT(DISTINCT order_id)=36`, is a **cardinality failure**; never mask it with a downstream `SELECT DISTINCT`.

## 12. Deep Profiling: True Orphans vs. Insufficient Evidence

### 12.1. Classification Table to Avoid Overbroad "Orphan" Labels

| Status | Has FK? | Same-tenant key exists? | Effective row exists? | Conclusion |
|---|---|---|---|---|
| MISSING_CUSTOMER_KEY | No | Cannot check | Cannot check | Missing source field |
| UNKNOWN_REFERENCE_NOT_FINAL | Yes | Untrusted | Untrusted | Awaiting reference finality |
| NO_REFERENCE | Yes | No | No | Strict orphan at FINAL snapshot |
| WRONG_TENANT | Yes | No | No | Reference namespace mismatch |
| NOT_YET_EFFECTIVE | Yes | Yes | No | Future-dated record exists |
| EXPIRED_REFERENCE | Yes | Yes | No | Past-dated record exists |
| TEMPORAL_GAP | Yes | Yes | No | Gap between versions |
| AMBIGUOUS_EFFECTIVE | Yes | Yes | More than one | SCD2 cardinality violation |
| MATCH_INACTIVE | Yes | Yes | Exactly one | Existing yet business-inactive |
| MATCH_ACTIVE | Yes | Yes | Exactly one | Valid at this relationship layer |

A `WRONG_TENANT` record is **no safer** than `NO_REFERENCE`: joining without a tenant filter can expose another user's PII or identity. Lock tenant boundaries in both joins and access controls.

### 12.2. Different Reference Failures Demand Different Actions

- **Producer missing FK:** add upstream contract/validation; do not measure as lookup misses.
- **Reference absent at finalized snapshot:** inspect source CDC/manifest, ingestion order, deleted/merged identities, then verify with steward.
- **Temporal gap/overlap:** fix versioned SCD2 effective intervals; never pick latest via `ORDER BY` without business policy.
- **Inactive reference:** historical orders may remain valid if the customer became inactive after the sale; check ACTIVE state as-of order time rather than arbitrary current status.
- **Reference PENDING:** record UNKNOWN, enforce deadline/grace window, and re-evaluate against the authoritative snapshot upon finalization; never label `NO_REFERENCE`.
- **Wrong tenant:** inspect namespace mapping, data entry, leakage/security exposure, and identity owner.

### 12.3. Cross-System Latency and False Orphans

Suppose an order is created at 09:00 while customer master CDC arrives at 09:04. Evaluating the order at 09:01 against an unfinalized snapshot lacks evidence to declare "customer missing." With finality tracking:
1. Pin source event identity and as-of time.
2. Read the right reference snapshot instead of an unversioned mutable table.
3. Verify reference completeness, cutoff, and manifest.
4. Re-evaluate under the new revision while retaining prior decisions as of their known state.
5. Trigger recovery or downstream restatement if needed.
6. If the grace window expires while reference remains unfinalized, escalate to the owner rather than auto-passing.

### 12.4. Not Every Unmatched Row Is a Quality Defect

A line item might reference a product purged under retention policy, or a legitimate guest-checkout order might lack `customer_id`. The **business contract** must specify applicability, temporal rules, and aging/deletion policies. This lab requires customer and product FKs to teach profiling, not to impose rigid assumptions on every business domain.

## 13. Metrics, Multi-Dimensional Quality, and Monitoring

### 13.1. Mapping to Quality Dimensions

| Quality dimension | Relational manifestation | Test examples |
|---|---|---|
| Completeness | NULL FKs, missing batches/partitions | O013/O019/O032; L046, L014/L042 |
| Validity | Key formats, tenant codes, status domains | Check types/enums/snapshot IDs |
| Accuracy | References right authoritative entity, amount reconciliation | O011 wrong tenant; line order/amount |
| Consistency | Parent-child link, status, SCD2 as-of, tenant | O009 overlap; L049 mismatch |
| Uniqueness | One logical entity, one effective version per contract | O009/O022 effective-count 2 |
| Timeliness | CDC/reference finality, late arrivals, as-of version | O017/O018/O033/O034 pending |

These dimensions interact without replacing one another. A `MATCH_ACTIVE` relation does not prove amount accuracy, batch completeness, or duplicate-free products.

### 13.2. Metrics with Explicit Denominators and Phrasing

| SLI | Numerator / denominator | Notes |
|---|---|---|
| Raw order coverage | 36 observed / 36 manifest expected | Requires key sets, not counts alone |
| Raw line evaluation coverage | 50 status rows / 50 raw lines | Missing outcomes must report ERROR |
| Customer known-finality coverage | 32 classified / 36 raw | 3 missing keys still classified; 4 PENDING kept separate |
| Customer comparable FK | 29 nonnull+FINAL / 36 raw | Never confuse missing with pending |
| Customer effective ACTIVE share | 14 MATCH_ACTIVE / 29 nonnull+FINAL | 48.28% within eligible group |
| Product parent+tenant eligibility | 46 lines / 50 raw | Excludes 4 parent/mismatch defects |
| Product FINAL+nonnull comparable | 41 lines / 50 raw | 2 missing product key + 3 PENDING |
| Product ACTIVE among comparable | 29/41 | ≈70.73% |
| Strict orphan customers | 3 NO_REFERENCE / 29 nonnull+FINAL | Wrong-tenant and temporal cases separate |
| Strict orphan order lines | 2 NO_ORDER / 49 nonnull-order-key lines | NULL order key kept separate |
| Join fan-out incident | 2 orders AMBIGUOUS / 29 nonnull+FINAL | Causes downstream sum inflation |
| Finality unknown rate | 4 customer orders / 36; 3 product lines / 50 | Never counts as PASS |
| Two-relationship eligibility | 14 lines / 50 raw | Not end-to-end data quality |

Name metrics by **business grain** (order, line, reference version) and denominator. A dashboard showing "20% customer orphan rate" without separating wrong-tenant, temporal, PENDING, and NULL causes teams to fix the wrong system.

### 13.3. Production SLIs/SLOs Require Source Evidence

Depending on criticality, organizations may define:
- Orders fully profiled by cutoff: approved target, never blindly assumed 100%.
- Missing customer FK: ≤ channel threshold when required.
- `NO_REFERENCE` past grace window: ≤ threshold with clear escalation.
- `AMBIGUOUS` effective join: critical severity due to monetary inflation and duplication.
- Snapshot/reference pending lag: bound by source latency SLO with an owner.
- Remediation/replay completion: backlog and time-to-close.
- Rule-hold false-positive rate: audited independently, never inferred from hit counts.

SLOs must cite measurement source, accountability, and risk acceptance. **Never treat unverified fixture thresholds as real enterprise SLAs.**

## 14. Java 17: Profiling Relationships with SCD2 and Tenant Isolation

### 14.1. Purpose of the Java Class

PostgreSQL profiles multi-table datasets directly. Inside ingestion pipelines or CI, a Java evaluator must uphold identical logic. The Java program below:

- Uses the **exact 16 customer versions, 8 products, 36 orders, and 50 lines** from SQL.
- Pins **per-ID** golden statuses in two Maps independent of evaluation logic.
- Evaluates SCD2 effectiveness via `[valid_from,valid_to)` instead of "last write wins."
- Separates cross-tenant references from strict no-reference, and PENDING from FINAL.
- Returns one disposition per order/line without dropping child records during joins.
- Reconciles sums at matching **order grain** and **line grain**.
- Tests boundary cases: C001 transitioning at day 20, C006 overlap, C012 gap, O019 missing key + pending, L049 tenant mismatch, L045/L050 missing order.
- Verifies idempotency when identical order payloads are physically retried, rejecting same-ID payload conflicts.
- **Does not block/publish/quarantine**; evaluates purely for profiling and regression.

The code is self-contained **Java 17 with zero external libraries**. Because no compiler or runtime executed during authoring, the printed block below represents **expected golden-fixture output**, not an observed runtime log.

### 14.2. Complete Java 17 Implementation

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RelationProfileLab {
    record CustomerVersion(
        String tenant,String id,String version,
        int validFrom,Integer validTo,String lifecycle
    ) {}
    record Product(
        String tenant,String id,String status
    ) {}
    record Order(
        String id,String batch,String source,String tenant,
        String customer,int asOfDay,String snapshot,long amountVnd
    ) {}
    record Line(
        String id,String orderId,String tenant,String productId,
        String snapshot,int quantity,long unitPriceVnd
    ) {}

    static void require(boolean ok,String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    static List<CustomerVersion> customers() {
        return List.of(
            new CustomerVersion("T1", "C001", "v1", 0, 20, "ACTIVE"),
            new CustomerVersion("T1", "C001", "v2", 20, null, "ACTIVE"),
            new CustomerVersion("T1", "C002", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T1", "C003", "v1", 0, null, "INACTIVE"),
            new CustomerVersion("T1", "C004", "v1", 10, null, "ACTIVE"),
            new CustomerVersion("T1", "C005", "v1", 0, 10, "ACTIVE"),
            new CustomerVersion("T1", "C006", "v1", 0, 30, "ACTIVE"),
            new CustomerVersion("T1", "C006", "v2", 20, null, "ACTIVE"),
            new CustomerVersion("T1", "C007", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T1", "C008", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T2", "C002", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T2", "C009", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T2", "C010", "v1", 0, null, "INACTIVE"),
            new CustomerVersion("T2", "C011", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T1", "C012", "v1", 0, 10, "ACTIVE"),
            new CustomerVersion("T1", "C012", "v2", 20, null, "ACTIVE")
        );
    }

    static List<Product> products() {
        return List.of(
            new Product("T1", "P001", "ACTIVE"),
            new Product("T1", "P002", "ACTIVE"),
            new Product("T1", "P003", "INACTIVE"),
            new Product("T1", "P004", "ACTIVE"),
            new Product("T1", "P005", "ACTIVE"),
            new Product("T2", "P001", "ACTIVE"),
            new Product("T2", "P006", "ACTIVE"),
            new Product("T2", "P007", "INACTIVE")
        );
    }

    static List<Order> orders() {
        return List.of(
            new Order("O001", "B01", "WEB", "T1", "C001", 5, "C_FIN", 101000),
            new Order("O002", "B01", "WEB", "T1", "C001", 25, "C_FIN", 102000),
            new Order("O003", "B01", "WEB", "T1", "C002", 8, "C_FIN", 103000),
            new Order("O004", "B01", "WEB", "T1", "C003", 8, "C_FIN", 104000),
            new Order("O005", "B01", "WEB", "T1", "C004", 5, "C_FIN", 105000),
            new Order("O006", "B01", "WEB", "T1", "C004", 12, "C_FIN", 106000),
            new Order("O007", "B01", "WEB", "T1", "C005", 20, "C_FIN", 107000),
            new Order("O008", "B01", "WEB", "T1", "C005", 5, "C_FIN", 108000),
            new Order("O009", "B01", "WEB", "T1", "C006", 25, "C_FIN", 109000),
            new Order("O010", "B01", "WEB", "T1", "C006", 12, "C_FIN", 110000),
            new Order("O011", "B01", "WEB", "T1", "C009", 12, "C_FIN", 111000),
            new Order("O012", "B01", "WEB", "T1", "C999", 12, "C_FIN", 112000),
            new Order("O013", "B02", "POS", "T1", null, 12, "C_FIN", 113000),
            new Order("O014", "B02", "POS", "T1", "C012", 15, "C_FIN", 114000),
            new Order("O015", "B02", "POS", "T1", "C012", 5, "C_FIN", 115000),
            new Order("O016", "B02", "POS", "T1", "C012", 25, "C_FIN", 116000),
            new Order("O017", "B02", "POS", "T1", "C007", 12, "C_WAIT", 117000),
            new Order("O018", "B02", "POS", "T1", "C010", 12, "C_WAIT", 118000),
            new Order("O019", "B02", "POS", "T1", null, 12, "C_WAIT", 119000),
            new Order("O020", "B02", "POS", "T1", "C002", 12, "C_FIN", 120000),
            new Order("O021", "B02", "POS", "T1", "C003", 12, "C_FIN", 121000),
            new Order("O022", "B02", "POS", "T1", "C006", 20, "C_FIN", 122000),
            new Order("O023", "B02", "POS", "T1", "C008", 12, "C_FIN", 123000),
            new Order("O024", "B02", "POS", "T1", "C888", 12, "C_FIN", 124000),
            new Order("O025", "B03", "PARTNER", "T2", "C009", 12, "C_FIN", 125000),
            new Order("O026", "B03", "PARTNER", "T2", "C010", 12, "C_FIN", 126000),
            new Order("O027", "B03", "PARTNER", "T2", "C011", 12, "C_FIN", 127000),
            new Order("O028", "B03", "PARTNER", "T2", "C002", 12, "C_FIN", 128000),
            new Order("O029", "B03", "PARTNER", "T2", "C001", 12, "C_FIN", 129000),
            new Order("O030", "B03", "PARTNER", "T2", "C006", 12, "C_FIN", 130000),
            new Order("O031", "B03", "PARTNER", "T2", "C777", 12, "C_FIN", 131000),
            new Order("O032", "B03", "PARTNER", "T2", null, 12, "C_FIN", 132000),
            new Order("O033", "B03", "PARTNER", "T2", "C009", 12, "C_WAIT", 133000),
            new Order("O034", "B03", "PARTNER", "T2", "C011", 12, "C_WAIT", 134000),
            new Order("O035", "B03", "PARTNER", "T1", "C004", 7, "C_FIN", 135000),
            new Order("O036", "B03", "PARTNER", "T1", "C005", 8, "C_FIN", 136000)
        );
    }

    static List<Line> lines() {
        return List.of(
            new Line("L001", "O001", "T1", "P001", "P_FIN", 1, 5250),
            new Line("L002", "O002", "T1", "P001", "P_FIN", 1, 5500),
            new Line("L003", "O003", "T1", "P003", "P_FIN", 2, 5750),
            new Line("L004", "O004", "T1", "P001", "P_FIN", 1, 6000),
            new Line("L005", "O005", "T1", "P001", "P_FIN", 1, 6250),
            new Line("L006", "O006", "T1", "P999", "P_FIN", 2, 6500),
            new Line("L007", "O007", "T1", "P001", "P_FIN", 1, 6750),
            new Line("L008", "O008", "T1", "P001", "P_FIN", 1, 7000),
            new Line("L009", "O009", "T1", "P006", "P_FIN", 2, 7250),
            new Line("L010", "O010", "T1", "P001", "P_FIN", 1, 7500),
            new Line("L011", "O011", "T1", "P001", "P_FIN", 1, 7750),
            new Line("L012", "O012", "T1", "P001", "P_FIN", 2, 8000),
            new Line("L013", "O013", "T1", "P001", "P_FIN", 1, 8250),
            new Line("L014", "O014", "T1", null, "P_FIN", 1, 8500),
            new Line("L015", "O015", "T1", "P001", "P_FIN", 2, 8750),
            new Line("L016", "O016", "T1", "P001", "P_FIN", 1, 9000),
            new Line("L017", "O017", "T1", "P001", "P_FIN", 1, 9250),
            new Line("L018", "O018", "T1", "P001", "P_FIN", 2, 9500),
            new Line("L019", "O019", "T1", "P001", "P_FIN", 1, 9750),
            new Line("L020", "O020", "T1", "P001", "P_FIN", 1, 10000),
            new Line("L021", "O021", "T1", "P001", "P_FIN", 2, 10250),
            new Line("L022", "O022", "T1", "P001", "P_FIN", 1, 10500),
            new Line("L023", "O023", "T1", "P001", "P_FIN", 1, 10750),
            new Line("L024", "O024", "T1", "P001", "P_FIN", 2, 11000),
            new Line("L025", "O025", "T2", "P006", "P_FIN", 1, 11250),
            new Line("L026", "O026", "T2", "P007", "P_FIN", 1, 11500),
            new Line("L027", "O027", "T2", "P006", "P_FIN", 2, 11750),
            new Line("L028", "O028", "T2", "P006", "P_FIN", 1, 12000),
            new Line("L029", "O029", "T2", "P005", "P_FIN", 1, 12250),
            new Line("L030", "O030", "T2", "P006", "P_FIN", 2, 12500),
            new Line("L031", "O031", "T2", "P888", "P_FIN", 1, 12750),
            new Line("L032", "O032", "T2", "P006", "P_FIN", 1, 13000),
            new Line("L033", "O033", "T2", "P001", "P_WAIT", 2, 13250),
            new Line("L034", "O034", "T2", "P007", "P_WAIT", 1, 13500),
            new Line("L035", "O035", "T1", "P001", "P_FIN", 1, 13750),
            new Line("L036", "O036", "T1", "P003", "P_FIN", 2, 14000),
            new Line("L037", "O001", "T1", "P002", "P_FIN", 1, 14250),
            new Line("L038", "O004", "T1", "P003", "P_FIN", 1, 14500),
            new Line("L039", "O005", "T1", "P006", "P_FIN", 2, 14750),
            new Line("L040", "O012", "T1", "P999", "P_FIN", 1, 15000),
            new Line("L041", "O025", "T2", "P001", "P_FIN", 1, 15250),
            new Line("L042", "O027", "T2", null, "P_FIN", 2, 15500),
            new Line("L043", "O030", "T2", "P005", "P_FIN", 1, 15750),
            new Line("L044", "O036", "T1", "P001", "P_FIN", 1, 16000),
            new Line("L045", "O999", "T1", "P001", "P_FIN", 2, 16250),
            new Line("L046", null, "T1", "P001", "P_FIN", 1, 16500),
            new Line("L047", "O013", "T1", "P003", "P_WAIT", 1, 16750),
            new Line("L048", "O028", "T2", "P007", "P_FIN", 2, 17000),
            new Line("L049", "O025", "T1", "P001", "P_FIN", 1, 17250),
            new Line("L050", "O888", "T2", "P001", "P_FIN", 1, 17500)
        );
    }

    static Map<String,String> snapshotStates() {
        return Map.of(
            "C_FIN","FINAL",
            "C_WAIT","PENDING",
            "P_FIN","FINAL",
            "P_WAIT","PENDING"
        );
    }

    static Map<String,String> goldenOrders() {
        Map<String,String> m=new LinkedHashMap<>();
        m.put("O001","MATCH_ACTIVE");
        m.put("O002","MATCH_ACTIVE");
        m.put("O003","MATCH_ACTIVE");
        m.put("O004","MATCH_INACTIVE");
        m.put("O005","NOT_YET_EFFECTIVE");
        m.put("O006","MATCH_ACTIVE");
        m.put("O007","EXPIRED_REFERENCE");
        m.put("O008","MATCH_ACTIVE");
        m.put("O009","AMBIGUOUS_EFFECTIVE");
        m.put("O010","MATCH_ACTIVE");
        m.put("O011","WRONG_TENANT");
        m.put("O012","NO_REFERENCE");
        m.put("O013","MISSING_CUSTOMER_KEY");
        m.put("O014","TEMPORAL_GAP");
        m.put("O015","MATCH_ACTIVE");
        m.put("O016","MATCH_ACTIVE");
        m.put("O017","UNKNOWN_REFERENCE_NOT_FINAL");
        m.put("O018","UNKNOWN_REFERENCE_NOT_FINAL");
        m.put("O019","MISSING_CUSTOMER_KEY");
        m.put("O020","MATCH_ACTIVE");
        m.put("O021","MATCH_INACTIVE");
        m.put("O022","AMBIGUOUS_EFFECTIVE");
        m.put("O023","MATCH_ACTIVE");
        m.put("O024","NO_REFERENCE");
        m.put("O025","MATCH_ACTIVE");
        m.put("O026","MATCH_INACTIVE");
        m.put("O027","MATCH_ACTIVE");
        m.put("O028","MATCH_ACTIVE");
        m.put("O029","WRONG_TENANT");
        m.put("O030","WRONG_TENANT");
        m.put("O031","NO_REFERENCE");
        m.put("O032","MISSING_CUSTOMER_KEY");
        m.put("O033","UNKNOWN_REFERENCE_NOT_FINAL");
        m.put("O034","UNKNOWN_REFERENCE_NOT_FINAL");
        m.put("O035","NOT_YET_EFFECTIVE");
        m.put("O036","MATCH_ACTIVE");
        return Map.copyOf(m);
    }

    static Map<String,String> goldenLines() {
        Map<String,String> m=new LinkedHashMap<>();
        m.put("L001","PRODUCT_ACTIVE");
        m.put("L002","PRODUCT_ACTIVE");
        m.put("L003","PRODUCT_INACTIVE");
        m.put("L004","PRODUCT_ACTIVE");
        m.put("L005","PRODUCT_ACTIVE");
        m.put("L006","NO_PRODUCT");
        m.put("L007","PRODUCT_ACTIVE");
        m.put("L008","PRODUCT_ACTIVE");
        m.put("L009","PRODUCT_WRONG_TENANT");
        m.put("L010","PRODUCT_ACTIVE");
        m.put("L011","PRODUCT_ACTIVE");
        m.put("L012","PRODUCT_ACTIVE");
        m.put("L013","PRODUCT_ACTIVE");
        m.put("L014","MISSING_PRODUCT_KEY");
        m.put("L015","PRODUCT_ACTIVE");
        m.put("L016","PRODUCT_ACTIVE");
        m.put("L017","PRODUCT_ACTIVE");
        m.put("L018","PRODUCT_ACTIVE");
        m.put("L019","PRODUCT_ACTIVE");
        m.put("L020","PRODUCT_ACTIVE");
        m.put("L021","PRODUCT_ACTIVE");
        m.put("L022","PRODUCT_ACTIVE");
        m.put("L023","PRODUCT_ACTIVE");
        m.put("L024","PRODUCT_ACTIVE");
        m.put("L025","PRODUCT_ACTIVE");
        m.put("L026","PRODUCT_INACTIVE");
        m.put("L027","PRODUCT_ACTIVE");
        m.put("L028","PRODUCT_ACTIVE");
        m.put("L029","PRODUCT_WRONG_TENANT");
        m.put("L030","PRODUCT_ACTIVE");
        m.put("L031","NO_PRODUCT");
        m.put("L032","PRODUCT_ACTIVE");
        m.put("L033","UNKNOWN_PRODUCT_NOT_FINAL");
        m.put("L034","UNKNOWN_PRODUCT_NOT_FINAL");
        m.put("L035","PRODUCT_ACTIVE");
        m.put("L036","PRODUCT_INACTIVE");
        m.put("L037","PRODUCT_ACTIVE");
        m.put("L038","PRODUCT_INACTIVE");
        m.put("L039","PRODUCT_WRONG_TENANT");
        m.put("L040","NO_PRODUCT");
        m.put("L041","PRODUCT_ACTIVE");
        m.put("L042","MISSING_PRODUCT_KEY");
        m.put("L043","PRODUCT_WRONG_TENANT");
        m.put("L044","PRODUCT_ACTIVE");
        m.put("L045","NO_ORDER");
        m.put("L046","MISSING_ORDER_KEY");
        m.put("L047","UNKNOWN_PRODUCT_NOT_FINAL");
        m.put("L048","PRODUCT_INACTIVE");
        m.put("L049","TENANT_ORDER_MISMATCH");
        m.put("L050","NO_ORDER");
        return Map.copyOf(m);
    }

    static boolean effective(CustomerVersion c,int day) {
        return c.validFrom()<=day
            && (c.validTo()==null || day<c.validTo());
    }

    static String orderStatus(
        Order o,List<CustomerVersion> history,
        Map<String,String> states
    ) {
        if (o.customer()==null) {
            return "MISSING_CUSTOMER_KEY";
        }
        String state=states.get(o.snapshot());
        if (state==null) {
            return "REFERENCE_SNAPSHOT_MISSING";
        }
        if (!"FINAL".equals(state)) {
            return "UNKNOWN_REFERENCE_NOT_FINAL";
        }

        List<CustomerVersion> same=new ArrayList<>();
        List<CustomerVersion> matched=new ArrayList<>();
        for (CustomerVersion c:history) {
            if (o.tenant().equals(c.tenant())
                    && o.customer().equals(c.id())) {
                same.add(c);
                if (effective(c,o.asOfDay())) {
                    matched.add(c);
                }
            }
        }

        if (matched.size()>1) {
            return "AMBIGUOUS_EFFECTIVE";
        }
        if (matched.size()==1) {
            return "ACTIVE".equals(matched.get(0).lifecycle())
                ?"MATCH_ACTIVE":"MATCH_INACTIVE";
        }

        if (same.isEmpty()) {
            boolean otherTenant=false;
            for (CustomerVersion c:history) {
                if (o.customer().equals(c.id())
                    && !o.tenant().equals(c.tenant())) {
                    otherTenant=true;
                    break;
                }
            }
            return otherTenant?"WRONG_TENANT":"NO_REFERENCE";
        }

        boolean hasPast=false,hasFuture=false;
        for (CustomerVersion c:same) {
            if (c.validTo()!=null
                && c.validTo()<=o.asOfDay()) hasPast=true;
            if (c.validFrom()>o.asOfDay()) hasFuture=true;
        }
        if (hasPast && hasFuture) return "TEMPORAL_GAP";
        if (hasFuture) return "NOT_YET_EFFECTIVE";
        if (hasPast) return "EXPIRED_REFERENCE";
        return "UNCLASSIFIED_TEMPORAL";
    }

    static String lineStatus(
        Line l,Map<String,Order> byOrder,
        List<Product> catalog,
        Map<String,String> states
    ) {
        if (l.orderId()==null) return "MISSING_ORDER_KEY";
        Order parent=byOrder.get(l.orderId());
        if (parent==null) return "NO_ORDER";

        if (!l.tenant().equals(parent.tenant())) {
            return "TENANT_ORDER_MISMATCH";
        }
        if (l.productId()==null) return "MISSING_PRODUCT_KEY";

        String state=states.get(l.snapshot());
        if (state==null) return "PRODUCT_SNAPSHOT_MISSING";
        if (!"FINAL".equals(state)) {
            return "UNKNOWN_PRODUCT_NOT_FINAL";
        }

        Product exact=null;
        boolean otherTenant=false;
        for (Product p:catalog) {
            if (!l.productId().equals(p.id())) continue;
            if (l.tenant().equals(p.tenant())) {
                exact=p;
            } else {
                otherTenant=true;
            }
        }

        if (exact!=null) {
            return "ACTIVE".equals(exact.status())
                ?"PRODUCT_ACTIVE":"PRODUCT_INACTIVE";
        }
        return otherTenant?"PRODUCT_WRONG_TENANT":"NO_PRODUCT";
    }

    static Map<String,Order> byOrderId(List<Order> source) {
        Map<String,Order> result=new LinkedHashMap<>();
        for (Order o:source) {
            Order previous=result.putIfAbsent(o.id(),o);
            if (previous!=null && !previous.equals(o)) {
                throw new IllegalStateException(
                    "Conflicting order ID "+o.id());
            }
        }
        return Map.copyOf(result);
    }

    static List<Order> deduplicateDeliveries(
        List<Order> physicalDeliveries
    ) {
        Map<String,Order> byId=new LinkedHashMap<>();
        for (Order o:physicalDeliveries) {
            Order old=byId.putIfAbsent(o.id(),o);
            if (old!=null && !old.equals(o)) {
                throw new IllegalStateException(
                    "Replay payload conflict "+o.id());
            }
        }
        return List.copyOf(byId.values());
    }

    static void assertCount(
        Map<String,Integer> actual,String status,int expected
    ) {
        require(actual.getOrDefault(status,0)==expected,
            "Unexpected count "+status+" expected "+expected
            +" got "+actual.getOrDefault(status,0));
    }

    static void negativeTests(
        List<CustomerVersion> customers,
        List<Product> products,
        List<Order> orders,
        List<Line> lines
    ) {
        Map<String,String> states=snapshotStates();
        Map<String,Order> byId=byOrderId(orders);

        Order boundary=new Order(
            "X001","TEST","WEB","T1","C001",
            20,"C_FIN",1000);
        require("MATCH_ACTIVE".equals(
            orderStatus(boundary,customers,states)),
            "End-exclusive SCD2 boundary day20");

        Order overlapping=new Order(
            "X002","TEST","WEB","T1","C006",
            20,"C_FIN",1000);
        require("AMBIGUOUS_EFFECTIVE".equals(
            orderStatus(overlapping,customers,states)),
            "Overlapping versions must not be arbitrarily picked");

        Order gap=new Order(
            "X003","TEST","WEB","T1","C012",
            10,"C_FIN",1000);
        require("TEMPORAL_GAP".equals(
            orderStatus(gap,customers,states)),
            "Temporal gap at closed upper bound");

        Order pending=new Order(
            "X004","TEST","WEB","T1","C999",
            12,"C_WAIT",1000);
        require("UNKNOWN_REFERENCE_NOT_FINAL".equals(
            orderStatus(pending,customers,states)),
            "Do not claim orphan on PENDING snapshot");

        Order missingPending=new Order(
            "X005","TEST","WEB","T1",null,
            12,"C_WAIT",1000);
        require("MISSING_CUSTOMER_KEY".equals(
            orderStatus(missingPending,customers,states)),
            "Missing source FK takes precedence over finality");

        Order wrongTenant=new Order(
            "X006","TEST","WEB","T1","C009",
            12,"C_FIN",1000);
        require("WRONG_TENANT".equals(
            orderStatus(wrongTenant,customers,states)),
            "Tenant boundary must not be crossed");

        Line missingOrder=new Line(
            "X101","O999","T1","P001","P_FIN",1,5000);
        require("NO_ORDER".equals(
            lineStatus(missingOrder,byId,products,states)),
            "Active product cannot fix missing parent order");

        Line badTenant=new Line(
            "X102","O025","T1","P001","P_FIN",1,5000);
        require("TENANT_ORDER_MISMATCH".equals(
            lineStatus(badTenant,byId,products,states)),
            "Do not accept product on wrong order tenant");

        Line pendingProduct=new Line(
            "X103","O001","T1","P003","P_WAIT",1,5000);
        require("UNKNOWN_PRODUCT_NOT_FINAL".equals(
            lineStatus(pendingProduct,byId,products,states)),
            "Pending product catalog not authoritative");

        Line missingProduct=new Line(
            "X104","O001","T1",null,"P_WAIT",1,5000);
        require("MISSING_PRODUCT_KEY".equals(
            lineStatus(missingProduct,byId,products,states)),
            "NULL product FK takes precedence over pending");

        List<Order> retries=new ArrayList<>(orders);
        retries.add(orders.get(0));
        require(deduplicateDeliveries(retries).size()==36,
            "Identical physical retry must not count twice");

        Order first=orders.get(0);
        retries.add(new Order(
            first.id(),first.batch(),first.source(),
            first.tenant(),first.customer(),first.asOfDay(),
            first.snapshot(),first.amountVnd()+1));
        boolean rejected=false;
        try {
            deduplicateDeliveries(retries);
        } catch (IllegalStateException expected) {
            rejected=true;
        }
        require(rejected,
            "Conflicting payload of same logical order rejects");
    }

    static void goldenTest() {
        List<CustomerVersion> history=customers();
        List<Product> catalog=products();
        List<Order> orders=orders();
        List<Line> lines=lines();
        Map<String,String> snapshots=snapshotStates();
        Map<String,String> orderGold=goldenOrders();
        Map<String,String> lineGold=goldenLines();
        Map<String,Order> parent=byOrderId(orders);

        require(history.size()==16 && catalog.size()==8
                && orders.size()==36 && lines.size()==50
                && snapshots.size()==4,
            "Source population mismatch");
        require(orderGold.size()==36 && lineGold.size()==50,
            "Golden population mismatch");

        Map<String,Integer> orderCounts=new HashMap<>();
        Map<String,Integer> lineCounts=new HashMap<>();
        Map<String,Integer> batchCounts=new HashMap<>();
        Set<String> orderKeys=new HashSet<>();
        Set<String> lineKeys=new HashSet<>();
        long orderAmount=0,lineAmount=0,bothActiveAmount=0;
        int bothActive=0,productActive=0;

        for (Order o:orders) {
            require(orderKeys.add(o.id()),"Duplicate order ID");
            batchCounts.merge(o.batch(),1,Integer::sum);
            String actual=orderStatus(o,history,snapshots);
            require(Objects.equals(orderGold.get(o.id()),actual),
                "Golden mismatch for order "+o.id());
            orderCounts.merge(actual,1,Integer::sum);
            orderAmount+=o.amountVnd();
        }

        for (Line l:lines) {
            require(lineKeys.add(l.id()),"Duplicate line ID");
            String actual=lineStatus(l,parent,catalog,snapshots);
            require(Objects.equals(lineGold.get(l.id()),actual),
                "Golden mismatch for line "+l.id());
            lineCounts.merge(actual,1,Integer::sum);
            long amount=(long)l.quantity()*l.unitPriceVnd();
            lineAmount+=amount;

            if ("PRODUCT_ACTIVE".equals(actual)) {
                productActive++;
                Order o=parent.get(l.orderId());
                require(o!=null,"Active product line missing order");
                if ("MATCH_ACTIVE".equals(
                    orderStatus(o,history,snapshots))) {
                    bothActive++;
                    bothActiveAmount+=amount;
                }
            }
        }

        assertCount(orderCounts,"MATCH_ACTIVE",14);
        assertCount(orderCounts,"MATCH_INACTIVE",3);
        assertCount(orderCounts,"NOT_YET_EFFECTIVE",2);
        assertCount(orderCounts,"EXPIRED_REFERENCE",1);
        assertCount(orderCounts,"TEMPORAL_GAP",1);
        assertCount(orderCounts,"AMBIGUOUS_EFFECTIVE",2);
        assertCount(orderCounts,"WRONG_TENANT",3);
        assertCount(orderCounts,"NO_REFERENCE",3);
        assertCount(orderCounts,"MISSING_CUSTOMER_KEY",3);
        assertCount(orderCounts,"UNKNOWN_REFERENCE_NOT_FINAL",4);

        assertCount(lineCounts,"PRODUCT_ACTIVE",29);
        assertCount(lineCounts,"PRODUCT_INACTIVE",5);
        assertCount(lineCounts,"PRODUCT_WRONG_TENANT",4);
        assertCount(lineCounts,"NO_PRODUCT",3);
        assertCount(lineCounts,"MISSING_PRODUCT_KEY",2);
        assertCount(lineCounts,"UNKNOWN_PRODUCT_NOT_FINAL",3);
        assertCount(lineCounts,"NO_ORDER",2);
        assertCount(lineCounts,"MISSING_ORDER_KEY",1);
        assertCount(lineCounts,"TENANT_ORDER_MISMATCH",1);

        require(orderCounts.values().stream()
                .mapToInt(Integer::intValue).sum()==36,
            "Order conservation");
        require(lineCounts.values().stream()
                .mapToInt(Integer::intValue).sum()==50,
            "Line conservation");
        require(batchCounts.get("B01")==12
                && batchCounts.get("B02")==12
                && batchCounts.get("B03")==12,
            "Three source batches must have 12 orders each");
        require(orderAmount==4_266_000L
                && lineAmount==750_750L,
            "Amount should be summed at correct grain");
        require(productActive==29 && bothActive==14
                && bothActiveAmount==164_750L,
            "Customer + product joint eligibility");

        List<Order> shuffled=new ArrayList<>(orders);
        Collections.reverse(shuffled);
        for (Order o:shuffled) {
            require(Objects.equals(orderGold.get(o.id()),
                orderStatus(o,history,snapshots)),
                "Order input order must not change classification");
        }

        List<Line> lineReverse=new ArrayList<>(lines);
        Collections.reverse(lineReverse);
        for (Line l:lineReverse) {
            require(Objects.equals(lineGold.get(l.id()),
                lineStatus(l,parent,catalog,snapshots)),
                "Line input order must not change classification");
        }

        negativeTests(history,catalog,orders,lines);
        System.out.println(
            "sources customer_versions=16 products=8 "
            +"orders=36 lines=50 snapshots=4");
        System.out.println(
            "orders MATCH_ACTIVE=14 MATCH_INACTIVE=3 "
            +"PENDING=4 MISSING_KEY=3");
        System.out.println(
            "lines PRODUCT_ACTIVE=29 NO_ORDER=2 "
            +"PENDING_PRODUCT=3");
        System.out.println(
            "order_amount_vnd=4266000 line_amount_vnd=750750");
        System.out.println(
            "both_active_lines=14 both_active_line_vnd=164750");
        System.out.println("Goldens G01-G90 PASS");
    }

    public static void main(String[] args) {
        goldenTest();
    }
}
~~~

### 14.3. Expected Output, Not a Runtime Log

~~~text
sources customer_versions=16 products=8 orders=36 lines=50 snapshots=4
orders MATCH_ACTIVE=14 MATCH_INACTIVE=3 PENDING=4 MISSING_KEY=3
lines PRODUCT_ACTIVE=29 NO_ORDER=2 PENDING_PRODUCT=3
order_amount_vnd=4266000 line_amount_vnd=750750
both_active_lines=14 both_active_line_vnd=164750
Goldens G01-G90 PASS
~~~

Learners can save the class as `RelationProfileLab.java` and run it with Java 17 during practice. Some print lines highlight only key totals; **assertions check all 86 per-ID statuses and totals**. On mismatch, keep goldens fixed, inspect rule version/snapshot/source rows, and analyze the divergence before updating expected outputs.

### 14.4. Limitations and Production Extensions

- The program holds small Lists in memory and is **not** an optimal solution for billions of rows; production systems can use partitioned SQL, partition-pruned JOINs, checkpoint/replay, and incremental profiling.
- `CustomerVersion` stores integer logical days without handling time zones, DST, or overlapping effective dates across different tenants/countries.
- FINAL/PENDING snapshots are trusted from a synthetic manifest; production needs an authoritative catalog, source event lineage, checksums/cutoffs, and reference SLAs.
- The product catalog is assumed unique per tenant/product; multi-version products require as-of/fan-out checks.
- A single primary outcome can hide secondary errors. Issue ledgers should record ordered reason codes alongside all observed evidence.
- One verified relation does not prove full amount consistency/accuracy or owner-approved release.
- **Never run JOINs across unauthorized sources or log real customer/order IDs in public logs**; enforce PII protection and RBAC.
- The dataset omits physical retries of lines, though negative tests on orders demonstrate idempotency; production requires idempotency for **both order and line IDs/revisions**.

## 15. Additional Investigation Queries and Grain-Safe Reconciliation

### 15.1. Check Reference Matches Without Multiplying Orders

~~~sql
SELECT
    COUNT(*) AS evidence_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    SUM(order_amount_vnd) AS source_order_amount
FROM dq_prof_order_evidence;
~~~

Expected: 36 / 36 / 4,266,000. If `evidence_rows>36`, a join/reference caused fan-out; fix the model instead of slapping `DISTINCT` at the end of the pipeline.

### 15.2. Risk Breakdown by Reason Code

~~~sql
SELECT
    relationship_status,
    COUNT(*) AS affected_orders,
    SUM(order_amount_vnd) AS affected_order_vnd
FROM dq_prof_order_assessed
WHERE relationship_status NOT IN ('MATCH_ACTIVE')
GROUP BY relationship_status
ORDER BY affected_orders DESC,relationship_status;
~~~

**Never** call this query's sum "lost revenue": orders with PENDING references may resolve cleanly, INACTIVE customer orders may be valid in context, and source order amounts have not been reconciled against an authoritative ledger.

### 15.3. Count Lines by Parent Customer Status Without Fan-Out

~~~sql
SELECT
    COALESCE(o.relationship_status,'PARENT_ABSENT')
        AS parent_customer_status,
    l.relationship_status AS product_relation_status,
    COUNT(*) AS line_count
FROM dq_prof_line_assessed AS l
LEFT JOIN dq_prof_order_assessed AS o
  ON o.order_id=l.order_id
GROUP BY
    COALESCE(o.relationship_status,'PARENT_ABSENT'),
    l.relationship_status
ORDER BY parent_customer_status,product_relation_status;
~~~

Preserves all **50 order lines** without customer-history multiplication. The denominator is raw lines; multi-line orders count once per line for **line-level** questions, whereas counting unique impacted orders requires `COUNT(DISTINCT order_id)` guarded by valid order keys.

### 15.4. Join Pitfalls That Produce False Success

- Using `COALESCE(customer_id,'UNKNOWN')` when a dummy customer named `UNKNOWN` exists in the reference → NULL keys accidentally MATCH.
- `LEFT JOIN c ON o.customer_id=c.customer_id` without tenant → wrong-tenant records match.
- `JOIN c ON valid_from<=current_date AND current_date<valid_to` instead of business as-of → historical orders evaluated against today's date.
- `ROW_NUMBER ORDER BY updated_at DESC=1` to suppress overlaps without business winner rules → masks SCD2 defects.
- Filtering `WHERE reference_state='FINAL'` before computing source denominator → all pending rows disappear.
- Using `COUNT(*)` after `LEFT JOIN` to count matches instead of `COUNT(c.customer_version)` → unmatched rows still count as 1 null-extended row.
- Joining products before parent order and looking only at ACTIVE products → L045/L049 look valid erroneously.
- Reading newest current catalog instead of as-of reference after a customer changes status → historical false orphans.

### 15.5. Avoid High-Cardinality Metric Labels

Good metric labels: dataset, tenant type/cohort, source, reference type, status, rule version, window, owner team. Never attach `customer_id`, `order_id`, `line_id`, raw payloads, or email/PII as labels; drill down via a **secure issue ledger** with RBAC, redaction, TTL, and audit logging.

## 16. When Can a Record Be Called an Orphan?

### 16.1. Three Conditions Must All Be Verified

In this lesson, a **strict orphan** is a record with a **non-NULL** required FK and a **FINAL** reference source that **cannot find a valid parent record within the contracted namespace**. For orders → customer, at least two definitions exist:

1. **Key absence within the right tenant:** customer ID absent across all same-tenant SCD2 versions. **6 orders** fall here, comprising 3 wrong-tenant and 3 missing across all tenants.
2. **Strict `NO_REFERENCE` across all tenants:** customer ID absent in every namespace in the finalized fixture. Only **3 orders: O012, O024, O031**.

Which definition to pick depends on the question:
- **For production source integrity:** wrong-tenant is also a reference failure needing repair.
- **For investigating master data truly missing IDs:** isolate the `NO_REFERENCE` group.
- **For as-of relationship accuracy:** also evaluate future/expired/gap/overlap versions.
- **For proven data incidents:** require finality and reference authority rather than treating PENDING as `NO_REFERENCE`.

### 16.2. Stratifying Checks by Condition

~~~sql
SELECT
   CASE
     WHEN relationship_status='MISSING_CUSTOMER_KEY'
       THEN 'SOURCE_KEY_MISSING'
     WHEN relationship_status='UNKNOWN_REFERENCE_NOT_FINAL'
       THEN 'REFERENCE_UNDECIDABLE'
     WHEN relationship_status IN (
       'NO_REFERENCE','WRONG_TENANT'
     ) THEN 'KEY_NOT_LINKABLE_IN_TENANT'
     WHEN relationship_status IN (
       'NOT_YET_EFFECTIVE','EXPIRED_REFERENCE',
       'TEMPORAL_GAP'
     ) THEN 'KEY_EXISTS_BUT_NOT_EFFECTIVE'
     WHEN relationship_status='AMBIGUOUS_EFFECTIVE'
       THEN 'MULTIPLE_EFFECTIVE_REFERENCES'
     WHEN relationship_status='MATCH_INACTIVE'
       THEN 'BUSINESS_INACTIVE'
     WHEN relationship_status='MATCH_ACTIVE'
       THEN 'ONE_ACTIVE_REFERENCE'
     ELSE 'UNCLASSIFIED_OR_EVALUATOR_ERROR'
   END AS investigation_bucket,
   COUNT(*) AS orders
FROM dq_prof_order_assessed
GROUP BY investigation_bucket
ORDER BY investigation_bucket;
~~~

Expected buckets: **3 missing key, 4 reference undecidable, 6 key-not-linkable, 4 key-exists-not-effective, 2 multiple, 3 inactive, 14 one-active**; total 36. This is **root-cause bucketing**, not a single composite pass/fail ratio to trigger immediate blocking.

### 16.3. The Fallacy of "If `customer_id` Exists, a Customer Record Must Exist"

Some sources are eventually consistent: orders commit before customer master CDC catches up. Looking up against an unfinalized snapshot cannot prove an orphan. Proper workflow:

1. Measure source watermarks and reference snapshot coverage.
2. Verify tenant/namespace mapping and as-of business time.
3. If the reference is not FINAL, return UNKNOWN/WAIT, never PASS.
4. Define a grace window and escalation owner for overdue references rather than holding forever.
5. Once FINAL, re-evaluate against the new snapshot and version the decision.
6. When `NO_REFERENCE` is confirmed, have the source/master owner inspect keys, merges, deletions, or ingest bugs.
7. Execute quarantine/replay/correction only under approved policy and business authority.

## 17. Validating SCD2, Temporal Joins, and Late-Arriving Data

### 17.1. Time Boundaries Must Never Be Ambiguous

SCD2 uses **[valid_from,valid_to)**:
- `[0,20)` includes 0, excludes 20;
- `[20,+∞)` includes 20;
- Adjacent C001 versions therefore **do not** overlap.
- C006 v1 ends at 30 while v2 starts at 20 → days 20–29 have two matches.
- C012 v1 ends at 10 while v2 starts at 20 → days 10–19 have zero matches.

Never substitute current date or ingestion date for `as_of_day`. With real timestamps, align **time zone, DST, precision, event-time vs. system-time, and inclusive/exclusive boundaries**.

### 17.2. Broken SCD2 Where SQL JOINs Still Execute

| Case | What a SQL JOIN may produce | Right classification |
|---|---|---|
| C001 day 20 | One v2 match if bounds are right | MATCH_ACTIVE |
| C006 day 25 | Two effective matches | AMBIGUOUS_EFFECTIVE |
| C012 day 15 | Zero effective despite key existing | TEMPORAL_GAP |
| C004 day 5 | Key exists, future-only | NOT_YET_EFFECTIVE |
| C005 day 20 | Key exists, expired-only | EXPIRED_REFERENCE |
| C003 day 8 | One effective INACTIVE row | MATCH_INACTIVE |
| C009 in T1 order | T2 has key; T1 does not | WRONG_TENANT |
| PENDING customer snapshot | Tentative JOIN returns rows | UNKNOWN_NOT_FINAL |

Picking `MAX(valid_from)` as winner on overlaps destroys evidence. If business rules define a winner preference, **contract and version** that rule explicitly rather than silently applying it during profiling.

### 17.3. Catching Multi-Version Keys Directly in the Reference Table

An auxiliary query finds customers with >1 version per tenant/key before checking overlap:

~~~sql
SELECT
    tenant_id,customer_id,
    COUNT(*) AS version_rows,
    COUNT(DISTINCT customer_version)
      AS distinct_technical_versions
FROM dq_prof_customer_history
GROUP BY tenant_id,customer_id
HAVING COUNT(*)>1
ORDER BY tenant_id,customer_id;
~~~

Expected: **T1/C001=2, T1/C006=2, T1/C012=2**. These are **not** three SCD2 bugs: C001 has two valid contiguous versions; C006's overlap and C012's gap must be detected separately via interval bounds. **Version count > 1 does not mean ambiguity.**

### 17.4. Production Edge Cases Requiring Contracts

- **Soft delete:** a customer valid at sale time was later deleted; current-state joins create false orphans.
- **Customer merge:** alias/survivor IDs need authoritative as-of mappings.
- **Event correction:** source later corrects `customer_id`; retain both original and corrected revisions for reconciliation.
- **GDPR/retention:** master purged PII; may need tombstones or hashed surrogates instead of retaining personal profiles.
- **Multitenant:** `customer_id` may collide across tenants; never drop tenant predicates from joins.
- **Reference split-brain:** two replicas both declare FINAL yet differ in checksums/partitions.
- **Late event:** an order with a historical event time arrives late; never compare against the latest current SCD2 row.
- **One-to-many:** one order having multiple lines is normal; set cardinality metrics at the right grain.

## 18. Building an Issue Ledger for Monitoring Without Mutating Source Data

### 18.1. Unified Ledger Preserving Entity Grain

~~~sql
CREATE TEMP VIEW dq_prof_issue_ledger AS
SELECT
    'ORDER'::TEXT AS entity_type,
    order_id AS entity_id,
    batch_id,
    source_system,
    tenant_id,
    relationship_status AS reason_code,
    customer_snapshot_id AS reference_snapshot,
    order_amount_vnd AS amount_at_entity_grain_vnd
FROM dq_prof_order_assessed

UNION ALL

SELECT
    'LINE'::TEXT AS entity_type,
    l.line_id AS entity_id,
    o.batch_id,
    o.source_system,
    l.tenant_id,
    l.relationship_status AS reason_code,
    l.product_snapshot_id AS reference_snapshot,
    l.line_amount_vnd AS amount_at_entity_grain_vnd
FROM dq_prof_line_assessed AS l
LEFT JOIN dq_prof_orders AS o
  ON o.order_id=l.order_id;
~~~

Expected **86 issue/evaluation rows** (36 ORDER + 50 LINE). Although named an issue ledger, in this lesson it retains `MATCH_ACTIVE`/`PRODUCT_ACTIVE` to preserve denominators; production deployments may separate immutable outcome ledgers from sampled diagnostic details, **never computing counters from sampled-only rows**.

**Never SUM all 86 amount rows** as revenue: the amount column holds **order amounts** at one grain and **line amounts** at another, double-counting the same transactions. Aggregate strictly per `entity_type` when metric contracts allow.

### 18.2. Separating Metrics by Entity Type

~~~sql
SELECT
    entity_type,reason_code,
    COUNT(*) AS entity_rows,
    SUM(amount_at_entity_grain_vnd)
        AS value_at_this_entity_grain_vnd
FROM dq_prof_issue_ledger
GROUP BY entity_type,reason_code
ORDER BY entity_type,reason_code;

SELECT
    entity_type,
    COUNT(*) AS evaluated_rows,
    COUNT(DISTINCT entity_id) AS unique_ids
FROM dq_prof_issue_ledger
GROUP BY entity_type
ORDER BY entity_type;
~~~

Expected: `LINE 50/50, ORDER 36/36`. For parentless lines (L045/L046/L050), `source_system`/`batch_id` in the ledger are NULL because no order exists to look up. In production, raw line sources should **carry their own source/batch metadata** rather than relying solely on parent lookups. Preserve NULL metadata explicitly rather than inventing a batch.

### 18.3. Useful Alerts

- Source batch counts drop vs. manifest even when orphan % stays flat.
- Customer snapshot remains PENDING past grace SLA or backlog grows.
- New `NO_REFERENCE` spikes after upstream releases or CDC outages.
- `WRONG_TENANT` rises per tenant/source, risking identity misrouting.
- `AMBIGUOUS_EFFECTIVE` rises after SCD2 merges or bulk updates.
- PENDING product snapshots leave many lines UNKNOWN—never report 100% PASS.
- Line `NO_ORDER` increases after ingest-ordering changes.
- Evaluator errors, query timeouts, or ledger write lag cause **missing status outputs**—never treat unmeasured as "no errors."

Alerts need **owner, severity, runbook link, and per-source thresholds**. Never emit raw customer identifiers as dashboard labels; use tokenized evidence pointers in an authorized system.

## 19. Scaling Performance and Avoiding Fan-Out at Scale

### 19.1. Indexes Help Only When Matching Predicates

Example indexes for the PostgreSQL lab:

~~~sql
CREATE INDEX dq_prof_hist_lookup_idx
    ON dq_prof_customer_history (
       tenant_id,customer_id,valid_from_day,valid_to_day
    );

CREATE INDEX dq_prof_lines_parent_idx
    ON dq_prof_order_lines(order_id);

CREATE INDEX dq_prof_lines_product_lookup_idx
    ON dq_prof_order_lines(tenant_id,product_id);

CREATE INDEX dq_prof_products_id_lookup_idx
    ON dq_prof_products(product_id);

ANALYZE dq_prof_customer_history;
ANALYZE dq_prof_products;
ANALYZE dq_prof_orders;
ANALYZE dq_prof_order_lines;
~~~

These indexes apply inside a **TEMP learning session**; on 36/50 rows, the planner may rightly pick sequential scans. Never claim an index creates a speedup without measuring. Production requires benchmarks on real data volumes/skew, partition pruning, index coverage, reference-version cardinality, and plan stability.

### 19.2. Running `EXPLAIN` on a Clearly Scoped SELECT

~~~sql
EXPLAIN (ANALYZE,BUFFERS)
SELECT
   relationship_status,
   COUNT(*) AS source_orders
FROM dq_prof_order_assessed
GROUP BY relationship_status;
~~~

This pattern **actually executes the query**, so run it only on the TEMP fixture during practice. For `UPDATE`/`DELETE` or side-effecting functions, `EXPLAIN ANALYZE` still executes mutations and must never be run casually on production. This lesson contains **no live execution logs**, so no fabricated latency/CPU/buffer stats are shown.

### 19.3. Techniques for Large Datasets

- **Partitioned snapshots/profiles:** compute ratios and reason counts by tenant/source/day with manifest and cutoff.
- **Incremental updates:** re-evaluate only orders/lines impacted by source changes or reference version updates; store affected-key sets and snapshot provenance.
- **Hash joins/pre-aggregation:** compute effective reference cardinality before joining in warehouses; never join full SCD2 history against billions of facts and deduplicate afterward.
- **Temporal indexes/ranges:** with real timestamps, consider PostgreSQL range types, GiST, and exclusion constraints while still handling existing dirty history.
- **Bloom filters/candidate lookup:** cut I/O, yet never rely on probabilistic false positives to prove reference existence when exact keys are required.
- **Batch lookups/caching:** key caches by tenant/customer/as-of/ref-version; caching by `customer_id` alone breaks tenant and temporal isolation.
- **Backpressure and timeouts:** when references are unavailable, emit UNKNOWN/ERROR, never FAIL/NO_REFERENCE.
- **Sampling:** use for distribution estimates/exploration; never use samples to prove **exhaustive** orphan counts or manifest completeness.
- **Source skew:** a tenant with many versions or a hot product key can trigger fan-out or partition hotspots.
- **Resource guardrails:** cap queues, concurrent lookups, key-state memory, and issue-detail retention.

### 19.4. Avoid Optimizing the Wrong Objective

A "faster" version might:
- `INNER JOIN` matched customers, dropping missing source records.
- Pick the latest SCD2 version, hiding overlaps.
- Drop the tenant predicate, inflating match rates falsely.
- Turn `UNKNOWN_REFERENCE` into PASS to skip waiting.
- Drop lines lacking orders, shrinking source denominators.
- Apply `DISTINCT` or `GROUP BY order_id` before counting lines.
- Persist only sampled issue rows and claim they are all violations.

Every optimization must verify **identical source snapshots, grain, per-ID reason vectors, and full output coverage** before claiming speedups.

## 20. Operational Remediation and Decision Authority

### 20.1. Ownership Assignment by Root Cause

| Reason / symptom | Proposed owner | Safe action |
|---|---|---|
| Missing customer/product/order key | Source producer + data steward | Verify field contract/applicability, apply correction |
| NO_REFERENCE at FINAL | Reference master owner | Check master source, CDC/manifest, deletion/merge |
| WRONG_TENANT | Identity/source owner + security | Check namespace mapping, prevent data leakage |
| NOT_YET_EFFECTIVE | Temporal contract owner | Check event as-of and reference start boundary |
| EXPIRED_REFERENCE | Master lifecycle owner | Check end boundary, retroactive corrections |
| TEMPORAL_GAP | SCD2 history owner | Repair version intervals with full audit |
| AMBIGUOUS_EFFECTIVE | Master history owner | Never auto-pick winner; fix overlap |
| MATCH_INACTIVE/PRODUCT_INACTIVE | Business product owner | Define business applicability as-of |
| UNKNOWN_NOT_FINAL | Reference pipeline/SRE | Monitor watermark, finality, grace, escalation |
| NO_ORDER / tenant-order mismatch | Ingestion/source owner | Check ordering, FK identity, replay |
| Missing outcomes / fan-out | DQ implementation owner | Check join cardinality, evaluator coverage |
| Confirmed false orphan | Incident commander + steward | Source snapshot RCA, versioned re-evaluation |

### 20.2. Controlled Remediation Workflow

1. Capture source/order/line logical IDs, snapshot versions, and current reason codes.
2. Verify manifest completeness, event grain, retries, and output cardinality.
3. Inspect evidence: source FK, tenant, reference-key candidates, as-of, and FINAL/PENDING.
4. Separate **known defects** from **not yet decidable**.
5. Segment by source/tenant/day/campaign and severity.
6. Pull redacted samples and verify independently with source/master owners.
7. If snapshot is PENDING, wait until grace deadline; never hand-edit reference flags.
8. For wrong-tenant cases, assess security/exposure scope and downstream impact.
9. For SCD2 overlaps/gaps, ticket history contract owners and fix versioned truth rather than running unaudited updates.
10. For missing source keys, have producers fix records or obtain policy exemptions from business owners.
11. Re-evaluate on a **new** authoritative snapshot, preserving old/new decisions and cutoff.
12. Reconcile counts, amounts, and consumer outputs after correction and replay.
13. Release held/quarantined data only with **authorization** and idempotent keys, never bulk auto-publishing.
14. Measure post-fix stability and SLA backlog/age, not merely current error counts.
15. Close incidents only upon owner sign-off, consistent references, and scheduled follow-up reviews.

### 20.3. Guarding Against False Blocks

At the **data profiling** stage, findings should not automatically block pipelines:
- `NO_REFERENCE` at FINAL may be a real bug, yet retention, merges, and source corrections must be checked.
- `WRONG_TENANT` is severe, yet does not authorize exposing cross-tenant identities to unprivileged investigators.
- `AMBIGUOUS_EFFECTIVE` risks row multiplication; block erroneous derived aggregates inside an **authorized action router** rather than having the evaluator alter history.
- Overdue `UNKNOWN_REF` requires alerts and hold/retry policies, never silent "PASSes" to beautify dashboards.
- `MATCH_INACTIVE` can be valid on historical orders; evaluate effective business status rather than current customer status arbitrarily.

**SHADOW/CANARY/ENFORCE** rollouts, hold/quarantine policies, and rollbacks belong to separate governance approved by business owners, stewards, and SREs. Profiling supplies evidence; it never grants approvals or mutates downstream state on its own.

## 21. Practice Exercises A–AD with Solutions

### Exercise A — Identifying the Right Grain

The fixture has 36 orders, 50 order lines, 16 customer versions, 8 products, and 4 snapshot states.

**Solution:** Grains are **order ID**, **line ID**, **(tenant,customer,version)**, **(tenant,product)**, and **(entity-type,snapshot ID)**. Never sum 36+50=86 and call them "orders"; they are two entities with distinct grains. Use `COUNT(DISTINCT order_id)` when asking how many orders are impacted by line defects.

### Exercise B — Why Does C001 Not Overlap on Day 20?

T1/C001 has v1 [0,20) and v2 [20,+∞).

**Solution:** The right condition is `valid_from<=day AND (valid_to IS NULL OR day<valid_to)`. On day 20, v1 is ineffective and v2 is effective → exactly **one match**; order O002 is `MATCH_ACTIVE`. Using `day<=valid_to` creates a false overlap.

### Exercise C — Conclusion for O009

O009 references T1/C006 on day 25; v1=[0,30) and v2=[20,+∞).

**Solution:** Both versions are effective → **AMBIGUOUS_EFFECTIVE**. Never use `ORDER BY valid_from DESC LIMIT 1` to hide historical overlaps.

### Exercise D — C012's Gap

O014 references T1/C012 on day 15; history has [0,10) and [20,+∞).

**Solution:** **Two versions exist** yet neither covers day 15, bounded before and after → **TEMPORAL_GAP**, not `NO_REFERENCE`.

### Exercise E — C004 Not Yet Effective

O005 uses T1/C004 on day 5; C004's version starts on day 10.

**Solution:** **NOT_YET_EFFECTIVE**. O006 on day 12 with the same C004 is `MATCH_ACTIVE`. Seeing a customer ID in the table does not guarantee validity at order time.

### Exercise F — C005 Expired

O007 uses T1/C005 on day 20; the version ended at day 10.

**Solution:** **EXPIRED_REFERENCE**. O008 on day 5 with the same customer hits an effective ACTIVE version → `MATCH_ACTIVE`.

### Exercise G — Existing Customer Yet INACTIVE

O004/O021 use T1/C003 and O026 uses T2/C010; both records have `lifecycle = INACTIVE` at as-of time.

**Solution:** **3 MATCH_INACTIVE**, not `NO_REFERENCE`. Business owners decide whether INACTIVE excludes historical orders.

### Exercise H — Why Is O011 Not MATCH?

O011 has tenant T1 and `customer_id=C009`. Customer C009 exists only in T2.

**Solution:** **WRONG_TENANT**. Joining by `customer_id` alone can link the wrong customer; joins require at least `tenant_id+customer_id` plus effective dates.

### Exercise I — Which IDs Are Truly `NO_REFERENCE`?

The fixture contains customer IDs absent across all tenants: C999, C888, and C777.

**Solution:** **O012, O024, O031 = 3 NO_REFERENCE** at FINAL, distinct from the three `WRONG_TENANT` orders (O011, O029, O030) whose keys exist in another tenant.

### Exercise J — Missing Foreign Key on Orders

O013, O019, and O032 have `customer_id=NULL`; O019 uses snapshot `C_WAIT`.

**Solution:** **3 MISSING_CUSTOMER_KEY**. O019 classifies as missing key first rather than UNKNOWN, since no reference lookup is required to detect a NULL FK.

### Exercise K — Reference Not Yet FINAL

O017, O018, O033, and O034 have non-NULL `customer_id` with snapshot `C_WAIT`.

**Solution:** **4 UNKNOWN_REFERENCE_NOT_FINAL**. Never declare `NO_REFERENCE` or `MATCH_ACTIVE` from incomplete master data; await finality and re-evaluate.

### Exercise L — Same-Tenant Anti-Join Count

How many orders have non-NULL FK, FINAL snapshot, and zero same-tenant customer versions?

**Solution:** **6 orders**: O011, O012, O024, O029, O030, O031. Three are wrong-tenant and three exist nowhere; classify further instead of merging all six into `NO_REFERENCE`.

### Exercise M — Point-in-Time Anti-Join Count

Adding the requirement that a version be effective at `as_of_day`, how many FINAL/non-null-FK orders lack an effective customer?

**Solution:** **10 orders**: the 6 lacking same-tenant keys plus O005/O035 (not yet effective), O007 (expired), and O014 (gap). INACTIVE customers have an effective row and are not caught by this anti-join.

### Exercise N — Overlapping Record Count

C006 has 2 overlapping versions in the same tenant. How many orders suffer `AMBIGUOUS_EFFECTIVE`?

**Solution:** **O009 and O022 = 2 orders**. Aggregating after a direct JOIN would double both; check cardinality before summing.

### Exercise O — How Many Customer Keys Have >1 Version?

T1/C001, T1/C006, and T1/C012 each have 2 versions.

**Solution:** **3 customer keys** have version count > 1, yet only **C006 overlaps**, **C012 has a gap**, and **C001 is validly contiguous**. High version count alone is not a defect.

### Exercise P — Right Order Population Count

Three batches B01/B02/B03 have 12 orders each.

**Solution:** **36 distinct order IDs** total. If a JOIN yields 38 rows because O009/O022 multiplied, never report 38 source orders; preserve source/manifest grain of 36.

### Exercise Q — Order-Grain Monetary Total

What is the sum of the 36 `order_amount_vnd` values?

**Solution:** **4,266,000 VND**. This sums the amount field in the order source fixture; it neither proves funds were collected nor represents financial loss from orphans.

### Exercise R — ACTIVE Product Yet Nonexistent Order

L045 has `order_id=O999` and ACTIVE product T1/P001.

**Solution:** **NO_ORDER**, not `PRODUCT_ACTIVE`. Check parent order before product, because a line lacking a valid parent order fails regardless of product validity.

### Exercise S — Line Completely Missing Order Key

L046 has `order_id=NULL` and ACTIVE product T1/P001.

**Solution:** **MISSING_ORDER_KEY**, not `NO_ORDER` or `PRODUCT_ACTIVE`. In SQL, `NOT EXISTS` combined with NULL checks can pull in L046 if NULL isn't separated first; preserve distinct reasons.

### Exercise T — Line Tenant Mismatches Order

L049 declares tenant T1 with `order_id=O025`; O025 belongs to T2.

**Solution:** **TENANT_ORDER_MISMATCH**. Even though T1/P001 is an ACTIVE product, the line cannot be accepted when its order-tenant link is wrong.

### Exercise U — Nonexistent Product

L006, L031, and L040 point to P999/P888/P999, which exist in no tenant.

**Solution:** **3 NO_PRODUCT** in the fixture. Lines whose product ID is absent in their own tenant yet present in another belong separately to `PRODUCT_WRONG_TENANT`.

### Exercise V — Product in Wrong Tenant

L009 uses T1/P006 while P006 exists only in T2; similar cases are L029, L039, L043.

**Solution:** **4 PRODUCT_WRONG_TENANT**. Never join by `product_id` alone, which turns namespace violations into false passes.

### Exercise W — Retired/Inactive Product

L003, L026, L036, L038, and L048 match an existing same-tenant product row with status INACTIVE.

**Solution:** **5 PRODUCT_INACTIVE**. This is not `NO_PRODUCT`; business policy for historical orders or retired SKUs must be approved independently.

### Exercise X — NULL Product FK

L014 points to O014 with missing product ID; L042 points to O027 with missing product ID.

**Solution:** **2 MISSING_PRODUCT_KEY**. Both lines still have parent orders, so never mix them into missing-order counts.

### Exercise Y — Product Snapshot Not FINAL

L033, L034, and L047 use `P_WAIT`.

**Solution:** **3 UNKNOWN_PRODUCT_NOT_FINAL**. Even though L034 references P007 (recorded INACTIVE in the available catalog), `P_WAIT` is not authoritative yet; the classifier holds UNKNOWN by precedence.

### Exercise Z — Lines with Valid Order and Tenant Link

Out of 50 lines, L045/L050 lack parents, L046 lacks an order key, and L049 has a tenant mismatch.

**Solution:** **50 − 2 − 1 − 1 = 46 lines** have an existing parent order and matching tenant. Do not assume all 46 have ACTIVE products: missing keys, PENDING, inactive, wrong-tenant, and missing-product lines remain.

### Exercise AA — Comparable Product References

Among the 46 parent+tenant-valid lines, 2 have NULL `product_id` and 3 have PENDING product snapshots.

**Solution:** **41 comparable product lines**: 29 PRODUCT_ACTIVE, 5 INACTIVE, 4 WRONG_TENANT, 3 NO_PRODUCT. ACTIVE share among lines with sufficient evidence is **29/41 ≈ 70.73%**.

### Exercise AB — Both Relationships Simultaneously ACTIVE

There are 29 `PRODUCT_ACTIVE` lines, yet many of their parent orders lack customer `MATCH_ACTIVE`.

**Solution:** Only **14 lines** have both product ACTIVE and parent customer `MATCH_ACTIVE`, totaling **164,750 VND** in line value. Never treat 29 `PRODUCT_ACTIVE` lines as 29 end-to-end valid rows.

### Exercise AC — Why Not Sum Order Amounts and Line Amounts?

Total source order amounts = 4,266,000 VND; total source line amounts = 750,750 VND.

**Solution:** These two totals sit at **different grains**, and the fixture does not enforce `order_total = SUM(lines)`. Adding them to get 5,016,750 VND "revenue" double-counts and corrupts semantics; never use it to evaluate accuracy.

### Exercise AD — Investigating Two Contrasting Alerts

O018 has `customer_id=C010` with reference `C_WAIT`; O012 has `C999` with `C_FIN`.

**Solution:** O018 is currently **UNKNOWN_REFERENCE_NOT_FINAL** and must wait for an authoritative snapshot / grace cutoff. O012 is **verified NO_REFERENCE at FINAL**, requiring source/master owner investigation. Never trigger the same auto-fix or auto-block for both.

## 22. Negative and Regression Test Suite for Relationships

### 22.1. Intentional Input Mutations Must Flip the Exact Reason Code

When validating a new implementation, compare more than histograms. Create **temporary source mutations** with golden expectations while leaving frozen G01–G90 untouched.

| Mutation / scenario | Expected | Meaning |
|---|---|---|
| O001 set `customer_id` to NULL | MISSING_CUSTOMER_KEY | Source completeness |
| O001 set customer to C999, C_FIN | NO_REFERENCE | Key absence |
| O001 set customer to C009, tenant T1 | WRONG_TENANT | Tenant namespace |
| O001 set snapshot to C_WAIT | UNKNOWN_REFERENCE_NOT_FINAL | Snapshot precedence |
| O019 keep NULL customer with C_WAIT | MISSING_CUSTOMER_KEY | Missing key outranks finality |
| O002 change day 25→20 | MATCH_ACTIVE | C001 end-exclusive boundary |
| O002 change day 25→19 | MATCH_ACTIVE | C001 v1 effective |
| O009 change day 25→19 | MATCH_ACTIVE | C006 pre-overlap |
| O009 change day 25→20 | AMBIGUOUS_EFFECTIVE | C006 overlap onset |
| O014 change day 15→10 | TEMPORAL_GAP | C012 v1 expires at day 10 |
| O014 change day 15→20 | MATCH_ACTIVE | C012 v2 starts |
| O005 change day 5→10 | MATCH_ACTIVE | C004 becomes effective |
| O007 change day 20→9 | MATCH_ACTIVE | C005 not yet expired |
| O007 change day 20→10 | EXPIRED_REFERENCE | C005 end-exclusive |
| O011 change tenant T1→T2 | MATCH_ACTIVE with C009 | Tenant identity |
| O004 set C003 lifecycle ACTIVE in new version | MATCH_ACTIVE in new snapshot | Business status |
| L045 change order O999→O001 | PRODUCT_ACTIVE | Order parent fixed |
| L046 change order NULL→O001 | PRODUCT_ACTIVE | Missing FK fixed |
| L049 change line tenant T1→T2, product P001 | PRODUCT_ACTIVE | Parent tenant fixed |
| L014 change product NULL→P001, P_FIN | PRODUCT_ACTIVE | Product key fixed |
| L033 change P_WAIT→P_FIN with P001 | PRODUCT_ACTIVE | Newly finalized product snapshot |
| L034 change P_WAIT→P_FIN with P007 | PRODUCT_INACTIVE | Finality reveals inactive |
| L009 change product P006→P002 | PRODUCT_ACTIVE | Same-tenant product |
| L003 change product P003→ACTIVE in catalog revision | PRODUCT_ACTIVE on new snapshot | Business lifecycle |
| L050 change order O888→O025 | PRODUCT_ACTIVE if tenant/order T2 matches | Missing parent fixed |
| Two identical physical deliveries of O001 | 1 logical order | Idempotency |
| Two deliveries of `order_id` O001 with different customers | CONFLICT, not last-write-wins | Correction version |
| SCD2 C001 v2 starts day 19 (v1 unchanged) | Overlap at day 19 | Detect temporal regression |
| SCD2 C006 v1 ends at day 20 | O009/O022 MATCH_ACTIVE if v2 valid | Approved history fix |
| Reference snapshot missing from registry | REFERENCE_SNAPSHOT_MISSING | Metadata coverage |
| Product snapshot missing | PRODUCT_SNAPSHOT_MISSING after parent+product key validation | Metadata coverage |
| Source manifest drops O024 while another row fills issue count | FAIL key-set reconciliation | Count-only blind spot |
| Line→order JOIN yields 2 matched orders due to duplicate order ID | FAIL cardinality before aggregating | One-to-many/fan-out |

**Note:** Mutations altering customer history or product catalogs must generate a **new simulated snapshot/version** rather than mutating frozen source goldens illegally. Valid contract updates require recording approved expected-deltas alongside cutoff and source version.

### 22.2. Verify Source Identity and Coverage After Implementation Changes

Automated SQL check:

~~~sql
WITH sources AS (
 SELECT 'ORDER'::TEXT AS entity_type,
        COUNT(*) AS rows,
        COUNT(DISTINCT order_id) AS unique_ids
 FROM dq_prof_orders

 UNION ALL

 SELECT 'LINE',
        COUNT(*),
        COUNT(DISTINCT line_id)
 FROM dq_prof_order_lines
),
results AS (
 SELECT 'ORDER'::TEXT AS entity_type,
        COUNT(*) AS rows,
        COUNT(DISTINCT order_id) AS unique_ids
 FROM dq_prof_order_assessed

 UNION ALL

 SELECT 'LINE',
        COUNT(*),
        COUNT(DISTINCT line_id)
 FROM dq_prof_line_assessed
)
SELECT
    s.entity_type,
    s.rows AS source_rows,
    r.rows AS result_rows,
    s.unique_ids AS source_distinct,
    r.unique_ids AS result_distinct,
    s.rows=r.rows AND s.unique_ids=r.unique_ids
      AS population_count_pass
FROM sources AS s
JOIN results AS r
  ON r.entity_type=s.entity_type
ORDER BY s.entity_type;
~~~

Expected: **ORDER 36/36/36/36** and **LINE 50/50/50/50**, `population_count_pass=TRUE`. This is a **count gate**, not a replacement for **G01–G86 per-ID golden tests**: losing one ID while multiplying another can still keep count gates green. Production adds symmetric key-set anti-joins and manifest checksums.

### 22.3. Writing Tests That Catch Real Bugs

To make tests genuinely effective:
1. Cover every status branch of the evaluator with at least one case.
2. Lock matching source/reference snapshots and rule versions across expected and actual.
3. Assert **primary relation status** per ID, not merely aggregate error counts.
4. Test nullable keys, tenant mismatches, SCD2 bounds, overlaps/gaps, and pending sources explicitly.
5. Assert **MATCH_ACTIVE/PRODUCT_ACTIVE** cases too to catch false positives.
6. Test source completeness and finality authority independently of predicates.
7. Add mutation tests proving each rule fails when violated.
8. Never call the SQL implementation under test to generate expected golden values inside assertions.
9. Separate outcomes from actions: profiling tests must not auto-block or quarantine.
10. For real data, maintain owner-verified golden truth rather than lookup tables supplied by the source producer itself.

## 23. Handover and Incident-Handling Checklist

### 23.1. Technical Checklist

- [ ] Self-contained lesson matching `menuLevel2` within DATA_QUALITY scope.
- [ ] Source grain, order ID, line ID, and SCD2 version grain clearly defined.
- [ ] Tenant isolation enforced across customer, product, and order relationships.
- [ ] As-of day and `[from,to)` validity intervals use an exclusive upper bound.
- [ ] NULL `customer_id` checked prior to reference lookup.
- [ ] PENDING snapshot checked before declaring orphans.
- [ ] `NO_REFERENCE` and `WRONG_TENANT` kept separate.
- [ ] Future, expired, gap, overlap, and inactive customer states separated.
- [ ] Order parent and tenant verified before product lookup.
- [ ] `NO_ORDER`, `MISSING_ORDER_KEY`, and `TENANT_ORDER_MISMATCH` separated.
- [ ] `MISSING_PRODUCT_KEY`, `UNKNOWN_PRODUCT`, `NO_PRODUCT`, `WRONG_TENANT`, and `INACTIVE` separated.
- [ ] SQL uses tenant-scoped `NOT EXISTS` instead of `NOT IN` with NULLs.
- [ ] `INNER JOIN` avoided where it drops unmatched source rows.
- [ ] Order amounts never summed after fan-out SCD2 joins.
- [ ] Customer SCD2 overlaps caught on O009/O022; gap caught on O014.
- [ ] C001 day-20 boundary matches exactly one effective version.
- [ ] Every profiling query specifies input population, snapshot, and cutoff.
- [ ] Source tables preserve 16 customer versions, 8 products, 36 orders, 50 lines, 4 snapshots.
- [ ] Order relationship outputs hold 36 rows with 36 distinct IDs.
- [ ] Line relationship outputs hold 50 rows with 50 distinct IDs.
- [ ] G01–G36 order golden statuses verified per ID.
- [ ] G37–G86 line golden statuses verified per ID.
- [ ] G87/G88 population totals and distributions match exactly.
- [ ] G89 sums respect grain without adding orders + lines into revenue.
- [ ] G90 preserves UNKNOWN/reference finality, overlaps/gaps, and governance.
- [ ] Order counts: MATCH_ACTIVE 14, MATCH_INACTIVE 3, UNKNOWN 4.
- [ ] Order NO_REFERENCE 3, WRONG_TENANT 3, MISSING_CUSTOMER_KEY 3.
- [ ] Order AMBIGUOUS 2, future 2, expired 1, temporal_gap 1.
- [ ] Line PRODUCT_ACTIVE 29, INACTIVE 5, WRONG_TENANT 4, NO_PRODUCT 3.
- [ ] Line missing product 2, unknown product 3, missing order key 1, no order 2, tenant-order mismatch 1.
- [ ] Parent+tenant-valid lines 46; comparable product lines 41.
- [ ] Both customer and product ACTIVE: 14 lines, 164,750 VND line value.
- [ ] Order amount sum 4,266,000 VND; line amount sum 750,750 VND.
- [ ] Zero real PII; logs/metrics avoid arbitrary customer/order IDs.
- [ ] Independently verified reference snapshots and source manifest documented.
- [ ] CDC/late reference, grace deadline, and versioned re-evaluation covered.
- [ ] Java 17 shares fixture/goldens with SQL and includes negative tests.
- [ ] No claim that Java/PostgreSQL actually executed when only authored as material.
- [ ] Owners assigned for source, master, SCD2, reference finality, and downstream.
- [ ] Source-accuracy defects separated from evaluator implementation defects.
- [ ] All remediation enforces approvals, idempotency, audits, and rollback/recovery.
- [ ] STEP 6 Content QA performed separately without equating technical readback to academic review.

### 23.2. Alerts Requiring Rapid Escalation

- **Tenant boundary violation:** spike in wrong-tenant matches, especially risking cross-tenant PII/identity links.
- **Ambiguous references:** SCD2 effective count > 1 threatens row/monetary multiplication.
- **Reference PENDING past SLA:** entire groups remain undecidable beyond reasonable deadlines.
- **Unexpected `NO_REFERENCE` spike:** possible CDC lag, upstream schema change, or lost master partitions.
- **Unmatched child records:** lines lacking parent orders surge after ingestion releases.
- **Evidence count mismatch:** evaluator fails to emit outcomes for every source order/line.
- **Soft-deleted customers:** current reference state cannot validate historical orders.
- **Unauthorized remediation:** staff manually editing `customer_id`/tenant or deleting orphans without approval.

### 23.3. Decisions Before Promoting a Finding to a Blocking Gate

This lesson performs **profiling** only. Promoting a finding to a hard gate requires:
- Verifying source/reference finality, population coverage, and an independent false-positive sample.
- Proving the business genuinely treats missing/INACTIVE/future/gap states as violations in that context.
- Establishing owner/incident procedures for source lag, hold/replay, and source corrections.
- Running in SHADOW mode first without adding new blocks; retaining legacy gates.
- Canarying with measured exposure and SLIs, stop triggers, and tested rollbacks.
- Releasing held data only upon approval rather than bulk-publishing everything.

When prerequisites are unmet, the right disposition is **NOT_ASSESSED, UNKNOWN, or HOLD_FOR_REVIEW** as appropriate—never "turn on blocking to make data look clean."

## 24. Summary

1. **Cross-table profiling begins with grain and source denominators.** 36 orders and 50 lines are distinct populations; every record requires an evaluation outcome even when no parent is found.
2. **NULL FKs differ from orphan records.** O013/O019/O032 lack customer keys; O012/O024/O031 carry keys absent from a FINAL reference.
3. **Tenant is part of the relational key.** O011/O029/O030 must never join to customers in another tenant; L049 references an existing order ID with the wrong line tenant.
4. **Having a key does not mean valid at the right time.** O005 is not yet effective, O007 is expired, and O014 falls in a temporal gap. C001 transitions cleanly on its boundary.
5. **SCD2 can multiply counts and monetary totals.** O009/O022 have two effective customer versions; naive joins cause fan-out, requiring cardinality checks before aggregation.
6. **An existing yet INACTIVE reference is its own state.** O004/O021/O026 are not `NO_REFERENCE`; L003/L026/L036/L038/L048 reference existing INACTIVE products.
7. **Unfinalized sources must remain UNKNOWN.** Four orders and three lines referencing PENDING snapshots must never be counted as PASS or confirmed orphans.
8. **One ACTIVE relation does not validate the entire chain.** 29 lines have ACTIVE products, yet only 14 lines have both an ACTIVE product and a parent order linked to an ACTIVE customer (164,750 VND line value).
9. **Monetary sums must preserve grain.** Order source total 4,266,000 VND and line source total 750,750 VND must never be summed together into "revenue" or "losses."
10. **SQL and Java align when verified down to individual IDs.** G01–G86 lock statuses across all 36 orders + 50 lines; G87–G90 lock populations, distributions, sums, and safety boundaries.
11. **Data profiling supplies evidence rather than replacing business decisions.** True orphans, source lag, temporal repairs, and tenant misrouting each require distinct owners, snapshots, reviews, audits, and sometimes incident responses.
12. **DATA_QUALITY protects all six dimensions:** completeness, validity, accuracy, consistency, uniqueness, and timeliness. A dataset with non-NULL keys everywhere can still hold broken relationships, missing references, or insufficient evidence; what matters is **pinpointing true causes, preserving right denominators, and acting only on trustworthy evidence**.
