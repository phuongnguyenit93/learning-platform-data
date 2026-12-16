# Detecting Orphan Records with NOT EXISTS and Joins

A system has 17 confirmed orders. Some orders contain a customer ID that has **no corresponding customer in the authoritative source**; some have a blank or null customer ID; one ID exists only in another tenant; one customer expired before the order date; another customer has two overlapping active profiles. If you only run a standard inner join (`INNER JOIN`), orders without a parent record can **silently disappear from the result**. If you only count rows that fail to match (`LEFT JOIN ... IS NULL`), cases of **missing child keys, wrong tenant scope, not-yet-effective dates, or unclosed reference sources** can all be conflated under a single defect type.

The lesson **"Detecting Orphan Records with NOT EXISTS and Joins"** belongs to the **SQL Implementation** chapter of the **DATA_QUALITY** module. Its focus is how to use **`NOT EXISTS`, anti-joins with `LEFT JOIN ... IS NULL`, and conditional joins** to accurately detect **orphan records**, classify root causes, and produce trustworthy data quality metrics. Learners practice **PostgreSQL** with an example reproducible in a single session, cross-check the logic in **Java 17**, and govern metrics, anomalies, and pipelines without confusing format checks with **referential integrity, validity, completeness, accuracy, consistency, uniqueness, and timeliness**.

> **Key takeaway:** A record that "fails to join" is not enough to conclude "orphan." You must define the **parent–child relationship, business/tenant key, effective time, parent status, authoritative source, and snapshot completeness**. Only when all of these conditions are explicitly stated do anti-join results become meaningful.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain **parent record, child record, reference key, and orphan record**, distinguishing orphans from NULL foreign keys.
2. Define **grain**, composite keys, and tenant/source scope before joining.
3. Write `NOT EXISTS` to detect child records that have a nonblank key without a corresponding parent.
4. Write an equivalent `LEFT JOIN ... IS NULL` when the `IS NULL` check targets a parent key column guaranteed to be **NOT NULL**.
5. Explain why `INNER JOIN` hides orphan records and why `NOT IN` can return wrong results when `NULL` is present.
6. Understand **three-valued logic (TRUE/FALSE/UNKNOWN)** in SQL and the difference between `IS NULL`, `= NULL`, empty strings, and whitespace-only strings.
7. Include tenant, namespace, version, effective time, and parent status in join conditions.
8. Separate **missing child key**, **truly missing parent**, **expired/not-yet-effective parent**, **inactive parent**, **multiple active parents**, and **reference not ready**.
9. Avoid false results when the parent table has **multiple SCD Type 2 versions**, duplicate records, or overlapping validity intervals.
10. Interpret **orphan / eligible**, **valid reference / populated**, and **reference coverage** rates without confusing denominators.
11. Write SQL to detect **anti-matches**, **unexpected cross-tenant matches**, and **temporal ambiguity**.
12. Optimize anti-joins with appropriate indexes, sargable predicates, partitioning, and `EXPLAIN`.
13. Explain when to use a `FOREIGN KEY` constraint and when offline checks are required due to multi-system or historical data.
14. Design pipeline controls: manifests, source-close, watermarks, reference freshness, retry/re-evaluation, and quarantine.
15. Use Java 17 to replicate PostgreSQL's classification on the same synthetic dataset.
16. Build deterministic test cases with verifiable counts and solve exercises with answers.

## 2. Core Concepts

| Concept | Definition | Example |
|---|---|---|
| **Parent** | The entity referenced according to business rules | Customer in MDM |
| **Child** | The entity storing the reference key pointing to the parent | Order with `customer_id` |
| **Reference key** | Key identifying the parent entity within the proper scope | `(tenant_id,customer_id)` |
| **Orphan** | Child having a reference key for which **no matching parent can be found** under an explicitly stated contract | T1/O003 → C999 does not exist |
| **Missing reference key** | Child lacks a key value needed to perform matching | O004 `customer_id IS NULL` |
| **Dangling reference** | Key has a value that does not resolve to the required parent entity | C009 only exists in T2, not in T1 |
| **Temporal orphan** | Parent exists in history but is not valid on the child's **business date** | O007/C004 falls into a validity gap |
| **Reference conflict** | **More than one parent** qualifies at the as-of date | Two overlapping ACTIVE records for C006 |
| **Authority snapshot** | Version published by an authoritative reference source | `MDM-20261210-01` |
| **UNKNOWN** | Cannot be verified because the authoritative source is not ready/incomplete | MDM missing a tenant partition |
| **Rule outcome** | Conclusion on an entity/rule/snapshot | PASS, FAIL, UNKNOWN, SKIPPED |
| **Finding** | Violation evidence carrying key, type, and reason | `ORPHAN_NO_PARENT` at O003 |

An orphan under a **key-existence condition** can differ from an orphan under a **business condition**:

- Physical existence check: does `customer_id` have any row at all in `customer_ref`?
- Tenant-scoped check: does `(tenant_id,customer_id)` have a row?
- Temporal check: is the parent row effective on `order_date`?
- Status check: does the parent row have `status='ACTIVE'` per the contract?
- Uniqueness check: is there **exactly one** matching parent row?
- Authority check: is the MDM snapshot `CLOSED/EXHAUSTIVE`?

These questions are **not equivalent**. A `NOT EXISTS` query only answers the **exact predicate placed inside it**.

### 2.1. Do Not Confuse Quality Dimensions

| DQ Dimension | Example | Why it cannot replace the orphan problem |
|---|---|---|
| **Completeness** | `customer_id` nonblank | Having an ID does not prove the ID exists |
| **Validity** | ID matches pattern/length | `C999` can match the pattern yet have no parent |
| **Referential integrity** | Exactly one valid parent exists | Must check relationship, tenant, and time |
| **Accuracy** | ID is assigned to the **true real-world customer** | A parent existing in the wrong source table does not prove accuracy |
| **Consistency** | Order and Customer share tenant/status | Requires multiple attributes and dedicated rules |
| **Uniqueness** | No overlapping valid parents | `EXISTS` only needs at least one parent, easily hiding conflicts |
| **Timeliness** | Parent snapshot is fresher than the SLA cutoff | Looking up an unclosed MDM snapshot can report false orphans |

**Database foreign keys** can prevent some orphans within **the same database**, but they do not automatically guarantee all temporal semantics, cross-system alignment, historical snapshots, or real-world ID accuracy.

## 3. Data Model and Join Direction Must Be Right

~~~mermaid
flowchart TD
  A["Orders: child / source snapshot"] --> B["Normalize customer ID + tenant scope"]
  B --> C{"Reference snapshot CLOSED & exhaustive?"}
  C -- "No" --> D["UNKNOWN reference status"]
  C -- "Yes" --> E{"Child key NULL / blank?"}
  E -- "Yes" --> F["MISSING_CHILD_KEY"]
  E -- "No" --> G["Find scoped parent candidates"]
  G --> H{"Any scoped parent?"}
  H -- "No" --> I["ORPHAN_NO_PARENT"]
  H -- "Yes" --> J{"Effective at business date?"}
  J -- "No" --> K["PARENT_NOT_EFFECTIVE"]
  J -- "Yes" --> L{"Active parent count"}
  L -- "0" --> M["PARENT_INACTIVE"]
  L -- "1" --> N["PASS"]
  L -- "2+" --> O["AMBIGUOUS_PARENT"]
~~~

In the diagram, a blank/null child key is identified by the **child completeness rule**, rather than concluding orphan due to a missing parent record. Even when the MDM source is unavailable, **MISSING_CHILD_KEY** findings can still be recorded from child data; children that have keys but cannot yet be looked up require **UNKNOWN**.

### 3.1. Grain and Composite Keys

In the running example:

- One logical Order: `(tenant_id,order_id)`, with the source snapshot holding one version of the order.
- One Customer identity: `(tenant_id,customer_id)`.
- One Customer SCD2 physical row: `(snapshot_id,tenant_id,customer_id,valid_from)`.
- One **point-in-time valid** parent: matching tenant + ID, `valid_from ≤ business_date < valid_to` (or `valid_to IS NULL`), `status='ACTIVE'`.
- One rule evaluation: `(run_id,tenant_id,order_id,rule_id,rule_policy_version)`.
- One finding: `(evaluation_id,issue_type,reference_snapshot)`.

The composite key must include **all components**. Joining solely on `customer_id` turns O014/T1/C009 into a false PASS because C009 exists in tenant T2.

### 3.2. Cardinality Matters More Than Returned Row Count

The expected Order → Customer relationship is **logical N:1**: many orders can reference the same customer, but **on a given business date only one Customer version should be valid**. An SCD2 table can store multiple physical rows for the same ID, so an unrestricted `JOIN` without time bounds can multiply one order into multiple rows. `COUNT(*)` after such a `JOIN` is no longer an "order count."

## 4. SQL Strategies to Distinguish

| Strategy | What does it return? | Risks/Scope |
|---|---|---|
| `INNER JOIN` | Matching pairs | **Hides orphans** and can multiply rows |
| `LEFT JOIN` with `p.pk IS NULL` | Children with no match per `ON` | Valid anti-join if checking a `NOT NULL` parent column |
| `WHERE NOT EXISTS (SELECT 1 ...)` | Children with no parent satisfying the predicate | Explicit for anti-semi join, does not multiply by parent count |
| `WHERE EXISTS (...)` | Children with at least one parent satisfying the predicate | Does not detect multiple overlapping parents |
| `NOT IN (subquery)` | Anti-membership under three-valued logic | Error-prone if the right-hand set contains NULL |
| `EXCEPT` | Difference between two key sets | Set/dedup semantics, can lose child lineage |
| `GROUP BY ... HAVING COUNT(*)=0` after left join | No match or few matches depending on predicate | Error-prone if counting nullable columns or with duplicates |
| `LEFT JOIN LATERAL` counting candidates | One summary row per child | Great when needing reason and candidate count; can be costly |

**Use `NOT EXISTS`** when the question is **"does this child have at least one qualifying parent?"** Use **`LEFT JOIN ... IS NULL`** when you want a simple, readable anti-join and control `ON` carefully. Use **candidate counts/LATERAL** when you need to distinguish **0 – 1 – many** matches.

## 5. Sample Dataset and Inspection Contract

Assume a source `ORDER_API` publishes **19 orders** in snapshot `ORD-20261210-01`; among them, **17 CONFIRMED orders** are in scope for **required customer reference**, while two `DRAFT/CANCELLED` orders are outside the eligible set. Orders may carry a business date earlier than the snapshot publication date due to late arrival or reprocessing; each Order's own date must be used for effective-time checks.

The authoritative source **CUSTOMER_MDM** publishes snapshot `MDM-20261210-01` for tenants `T1` and `T2`; in this fixture, both tenant scopes are **CLOSED and EXHAUSTIVE**. Customer SCD2 rows are not necessarily active across all time; ACTIVE status is evaluated on the business date. It is **the closed state of the authoritative source** that allows `NOT_FOUND` within the checked scope to serve as negative evidence.

### 5.1. Orders in Scope for Required Reference

| Order | Tenant | Customer raw | Business date | Expected outcome |
|---|---|---|---|---|
| O001 | T1 | C001 | 2026-12-09 | PASS |
| O002 | T1 | C002 | 2026-12-09 | PASS |
| **O003** | T1 | **C999** | 2026-12-09 | **ORPHAN_NO_PARENT** |
| **O004** | T1 | **SQL NULL** | 2026-12-09 | **MISSING_CHILD_KEY** |
| **O005** | T1 | **three spaces** | 2026-12-09 | **MISSING_CHILD_KEY** |
| **O006** | T1 | **C003** | 2026-12-09 | **PARENT_NOT_EFFECTIVE** (expired) |
| **O007** | T1 | **C004** | 2026-12-06 | **PARENT_NOT_EFFECTIVE** (gap) |
| O008 | T1 | C004 | 2026-12-09 | PASS |
| **O009** | T1 | **C005** | 2026-12-09 | **PARENT_INACTIVE** |
| **O010** | T1 | **C006** | 2026-12-09 | **AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS** |
| O011 | T1 | C007 | 2026-12-09 | PASS |
| O012 | T1 | C008 | 2026-12-09 | PASS |
| O013 | T1 | C001 | 2026-11-20 | PASS (historical as-of) |
| **O014** | T1 | **C009** | 2026-12-09 | **ORPHAN_NO_PARENT**; C009 only exists in T2 |
| O015 | T2 | C001 | 2026-12-09 | PASS |
| O016 | T2 | C002 | 2026-12-09 | PASS |
| **O017** | T2 | **C888** | 2026-12-09 | **ORPHAN_NO_PARENT** |

The two orders **O018/T1/C999/CANCELLED** and **O019/T2/NULL/DRAFT** are present in the snapshot but excluded by `WHERE order_status='CONFIRMED'` in the inspection contract. This **does not mean** all CANCELLED/DRAFT statuses never require a reference: it is merely the **policy applicability of this lesson**, which must be versioned and owned in a real system.

### 5.2. Parent SCD2 Has 13 Physical Rows

| Tenant / Customer | `valid_from` | `valid_to` exclusive | Status | Meaning |
|---|---|---|---|---|
| T1 / C001 | 2026-01-01 | NULL | ACTIVE | Valid |
| T1 / C002 | 2026-01-01 | NULL | ACTIVE | Valid |
| T1 / C003 | 2026-01-01 | 2026-12-01 | ACTIVE | Expired before O006 |
| T1 / C004 | 2026-01-01 | 2026-12-05 | ACTIVE | Old version |
| T1 / C004 | 2026-12-07 | NULL | ACTIVE | Gap on Dec 5–6 |
| T1 / C005 | 2026-01-01 | NULL | INACTIVE | Record exists but not active |
| T1 / C006 | 2026-01-01 | 2026-12-31 | ACTIVE | Overlaps other C006 |
| T1 / C006 | 2026-12-01 | NULL | ACTIVE | Overlaps Dec 1–30 |
| T1 / C007 | 2026-01-01 | NULL | ACTIVE | Valid |
| T1 / C008 | 2026-01-01 | NULL | ACTIVE | Valid |
| T2 / C001 | 2026-01-01 | NULL | ACTIVE | Same ID as T1 but different tenant |
| T2 / C002 | 2026-01-01 | NULL | ACTIVE | Valid |
| T2 / C009 | 2026-01-01 | NULL | ACTIVE | Does not rescue orphan T1/O014 |

On O007 dated Dec 6, neither C004 version is effective: the first interval ends **before Dec 5** because `valid_to` is exclusive, and the next version starts Dec 7. On O008 dated Dec 9, only one C004 version is valid. C006 has two ACTIVE versions simultaneously effective on Dec 9, which is a **conflict**—you must not pick `LIMIT 1` to turn it into PASS.

### 5.3. Verifiable Classification Results

| Outcome | Order count | IDs |
|---|---:|---|
| **PASS** | **8** | O001,O002,O008,O011,O012,O013,O015,O016 |
| **ORPHAN_NO_PARENT** | **3** | O003,O014,O017 |
| **MISSING_CHILD_KEY** | **2** | O004,O005 |
| **PARENT_NOT_EFFECTIVE** | **2** | O006,O007 |
| **PARENT_INACTIVE** | **1** | O009 |
| **AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS** | **1** | O010 |
| **Total eligible** | **17** | O001–O017 |

Among the 17 eligible orders, **15 have nonblank keys**, **3 have no parent found at all in the right tenant**, **6 have no valid ACTIVE parent at the as-of date** (`3 missing + 2 out-of-time + 1 inactive`), **8 have exactly one ACTIVE parent**, and **1 has multiple ACTIVE parents**. The following sections build SQL queries to prove every number while avoiding confusing **anti-match** with **ambiguity**.


## 6. PostgreSQL: Creating Sample Data in TEMP TABLEs

All SQL in this lesson uses **PostgreSQL**. Tables prefixed with `dq_orphan_` are **temporary objects** scoped to the current session only. During practice, run the snippets sequentially in the same DB session, and do not execute this DDL on production. Real master/customer tables do not need to be modified.

### 6.1. Order Table – Child Reference

~~~sql
CREATE TEMP TABLE dq_orphan_orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    order_status TEXT NOT NULL CHECK (
      order_status IN ('CONFIRMED','DRAFT','CANCELLED')
    ),
    customer_id TEXT,
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd>=0),
    PRIMARY KEY (tenant_id,order_id)
);

INSERT INTO dq_orphan_orders
    (tenant_id,order_id,source_snapshot_id,
     business_date,order_status,customer_id,amount_vnd)
VALUES
('T1','O001','ORD-20261210-01','2026-12-09','CONFIRMED','C001',100000),
('T1','O002','ORD-20261210-01','2026-12-09','CONFIRMED','C002',100000),
('T1','O003','ORD-20261210-01','2026-12-09','CONFIRMED','C999',100000),
('T1','O004','ORD-20261210-01','2026-12-09','CONFIRMED',NULL,100000),
('T1','O005','ORD-20261210-01','2026-12-09','CONFIRMED','   ',100000),
('T1','O006','ORD-20261210-01','2026-12-09','CONFIRMED','C003',100000),
('T1','O007','ORD-20261210-01','2026-12-06','CONFIRMED','C004',100000),
('T1','O008','ORD-20261210-01','2026-12-09','CONFIRMED','C004',100000),
('T1','O009','ORD-20261210-01','2026-12-09','CONFIRMED','C005',100000),
('T1','O010','ORD-20261210-01','2026-12-09','CONFIRMED','C006',100000),
('T1','O011','ORD-20261210-01','2026-12-09','CONFIRMED','C007',100000),
('T1','O012','ORD-20261210-01','2026-12-09','CONFIRMED','C008',100000),
('T1','O013','ORD-20261210-01','2026-11-20','CONFIRMED','C001',100000),
('T1','O014','ORD-20261210-01','2026-12-09','CONFIRMED','C009',100000),
('T2','O015','ORD-20261210-01','2026-12-09','CONFIRMED','C001',100000),
('T2','O016','ORD-20261210-01','2026-12-09','CONFIRMED','C002',100000),
('T2','O017','ORD-20261210-01','2026-12-09','CONFIRMED','C888',100000),
('T1','O018','ORD-20261210-01','2026-12-09','CANCELLED','C999',100000),
('T2','O019','ORD-20261210-01','2026-12-09','DRAFT',NULL,100000);
~~~

Orders O007 and O013 have business dates earlier than most other records. This represents reprocessing within the source snapshot, so **the as-of join uses each order's `business_date`**, rather than hardcoding `2026-12-09` for every row.

### 6.2. Customer Reference Table – Parent SCD2

~~~sql
CREATE TEMP TABLE dq_orphan_customer_ref (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    customer_status TEXT NOT NULL CHECK (
      customer_status IN ('ACTIVE','INACTIVE')
    ),
    PRIMARY KEY (
      snapshot_id,tenant_id,customer_id,valid_from
    ),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO dq_orphan_customer_ref
(snapshot_id,tenant_id,customer_id,
 valid_from,valid_to,customer_status)
VALUES
('MDM-20261210-01','T1','C001','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T1','C002','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T1','C003','2026-01-01','2026-12-01','ACTIVE'),
('MDM-20261210-01','T1','C004','2026-01-01','2026-12-05','ACTIVE'),
('MDM-20261210-01','T1','C004','2026-12-07',NULL,'ACTIVE'),
('MDM-20261210-01','T1','C005','2026-01-01',NULL,'INACTIVE'),
('MDM-20261210-01','T1','C006','2026-01-01','2026-12-31','ACTIVE'),
('MDM-20261210-01','T1','C006','2026-12-01',NULL,'ACTIVE'),
('MDM-20261210-01','T1','C007','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T1','C008','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T2','C001','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T2','C002','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T2','C009','2026-01-01',NULL,'ACTIVE');
~~~

The `valid_to` column is an **exclusive boundary**: a version with `valid_to='2026-12-05'` is effective only through the end of **Dec 4**, and is no longer effective on Dec 5. The next version of C004 starts on Dec 7, leaving Dec 5–6 as a validity gap.

### 6.3. Closed Authoritative Source Per Tenant

~~~sql
CREATE TEMP TABLE dq_orphan_ref_control (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    authority_id TEXT NOT NULL,
    is_closed BOOLEAN NOT NULL,
    is_exhaustive BOOLEAN NOT NULL,
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_id,tenant_id)
);

INSERT INTO dq_orphan_ref_control
(snapshot_id,tenant_id,authority_id,
 is_closed,is_exhaustive,published_at)
VALUES
('MDM-20261210-01','T1','CUSTOMER_MDM_AUTHORITY_V1',
 TRUE,TRUE,TIMESTAMPTZ '2026-12-10 08:00:00+07'),
('MDM-20261210-01','T2','CUSTOMER_MDM_AUTHORITY_V1',
 TRUE,TRUE,TIMESTAMPTZ '2026-12-10 08:00:00+07');
~~~

This is a **fixture assumption**, not proof that a production MDM snapshot is complete. In a real system, `closed/exhaustive` status must be confirmed through **source publication manifests, partition watermarks, shard completeness, and authority approval**. With only a partial snapshot, `NOT EXISTS` can report false missing parents.

### 6.4. Normalizing Child Keys and Fixing the Eligible Population

~~~sql
CREATE TEMP VIEW dq_orphan_scope AS
SELECT
    tenant_id,order_id,source_snapshot_id,
    business_date,order_status,customer_id,
    NULLIF(btrim(customer_id),'') AS customer_key,
    amount_vnd
FROM dq_orphan_orders
WHERE source_snapshot_id='ORD-20261210-01'
  AND order_status='CONFIRMED'
  AND tenant_id IN ('T1','T2');
~~~

`NULLIF(btrim(customer_id),'')` turns `NULL` or an ASCII space-only string into `NULL` in the **normalized key**; it **does not alter** the raw source `customer_id`. By default, PostgreSQL `btrim` strips regular ASCII spaces, which is not equivalent to "stripping all Unicode whitespace." If business rules require Unicode normalization or case folding, it must be published, versioned, parity-tested against Java, and preserve the raw value.

~~~sql
SELECT
    (SELECT COUNT(*) FROM dq_orphan_orders)
      AS all_source_rows,
    COUNT(*) AS eligible_orders,
    COUNT(*) FILTER (WHERE customer_key IS NOT NULL)
      AS nonblank_child_keys,
    COUNT(*) FILTER (WHERE customer_key IS NULL)
      AS missing_child_keys
FROM dq_orphan_scope;
~~~

Expected result: **19 all, 17 eligible, 15 nonblank, 2 missing**.

## 7. First Approach: Using NOT EXISTS to Find Tenant-Scoped Orphans

### 7.1. Anti-Semi Join for Pure Key Existence

~~~sql
SELECT
    o.tenant_id,o.order_id,
    o.customer_id,o.customer_key
FROM dq_orphan_scope AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dq_orphan_customer_ref AS p
      WHERE p.snapshot_id='MDM-20261210-01'
        AND p.tenant_id=o.tenant_id
        AND p.customer_id=o.customer_key
  )
ORDER BY o.tenant_id,o.order_id;
~~~

The result is **three records with nonblank keys that have no parent at all in the matching tenant/snapshot**:

~~~text
T1  O003  C999  C999
T1  O014  C009  C009
T2  O017  C888  C888
~~~

Explanation:

- The subquery is a **correlated subquery**: its predicate references `o.tenant_id` and `o.customer_key` from the outer order.
- `EXISTS` only requires **at least one** matching parent; `NOT EXISTS` inverts this to **no parent at all**.
- `SELECT 1` is a convention because the select list is not used to evaluate `EXISTS`.
- Even when a parent has two physical versions, `EXISTS` still returns a boolean; it does not duplicate the order.
- `o.customer_key IS NOT NULL` excludes orders missing a child key from the "missing parent" list. Records missing keys get a **separate completeness finding**.
- Both `snapshot_id` and `tenant_id` are part of the **reference scope** and must never be dropped to obtain a higher PASS rate.
- This query only checks **physical existence**, not active status or effective time. O006, O007, O009, and O010 all **have at least one parent row**, even if they do not satisfy business conditions.

### 7.2. NOT EXISTS with ACTIVE and As-Of Conditions

If the question is **"Which orders have no valid ACTIVE parent at the order's business date?"**:

~~~sql
SELECT
    o.tenant_id,o.order_id,
    o.customer_key,o.business_date
FROM dq_orphan_scope AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dq_orphan_customer_ref AS p
      WHERE p.snapshot_id='MDM-20261210-01'
        AND p.tenant_id=o.tenant_id
        AND p.customer_id=o.customer_key
        AND p.customer_status='ACTIVE'
        AND p.valid_from<=o.business_date
        AND (
          p.valid_to IS NULL
          OR o.business_date<p.valid_to
        )
  )
ORDER BY o.tenant_id,o.order_id;
~~~

Result **six orders**: **O003, O006, O007, O009, O014, O017**.

**Important:** this means **"no valid ACTIVE parent"**, which is not synonymous with **"parent ID has never existed"**. Both numbers can be simultaneously true:

\[
\mathrm{PhysicalMissingParent}=3,
\quad
\mathrm{NoEligibleActiveParent}=6.
\]

O010 **does not appear in either anti-join result** because C006 has parent rows—in fact, **two simultaneously effective ACTIVE rows**. To enforce an N:1 relationship as of the business date, you must **count matches** and classify **ambiguous** separately.

## 8. Second Approach: LEFT JOIN ... IS NULL

Use a left outer join to keep **all order rows**, attach a parent when present, and then filter for orders **without a match**.

### 8.1. Anti-Join Equivalent to NOT EXISTS

~~~sql
SELECT
    o.tenant_id,o.order_id,
    o.customer_id,o.customer_key
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key
WHERE o.customer_key IS NOT NULL
  AND p.customer_id IS NULL
ORDER BY o.tenant_id,o.order_id;
~~~

The result is also **O003, O014, O017**, equivalent to the `NOT EXISTS` query in `7.1`.

Because `dq_orphan_customer_ref.customer_id` is **NOT NULL**, the condition `p.customer_id IS NULL` **is true only for rows generated by `LEFT JOIN` when no match exists**. If you check a nullable parent column instead, a parent row that **matches while that column is NULL** could be misclassified as an orphan.

### 8.2. As-Of Effective-Date Anti-Join

~~~sql
SELECT
    o.tenant_id,o.order_id,
    o.customer_key,o.business_date
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key
 AND p.customer_status='ACTIVE'
 AND p.valid_from<=o.business_date
 AND (
   p.valid_to IS NULL
   OR o.business_date<p.valid_to
 )
WHERE o.customer_key IS NOT NULL
  AND p.customer_id IS NULL
ORDER BY o.tenant_id,o.order_id;
~~~

Returns the same six orders as `7.2`. **Status/time predicates must live in `ON`** when asking "which orders lack a parent meeting all conditions," rather than being placed arbitrarily in `WHERE`.

### 8.3. Putting Predicates in WHERE Can Break an Outer Join

Wrong:

~~~sql
-- INTENTIONALLY WRONG: p.status in WHERE eliminates NULL-extended rows.
SELECT o.order_id
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key
WHERE p.customer_status='ACTIVE'
  AND p.customer_id IS NULL;
~~~

For unmatched rows, `p.customer_status` is SQL NULL; `NULL='ACTIVE'` evaluates to UNKNOWN and is filtered out by `WHERE`. The query can return **0 rows** even when orphans actually exist.

Right: put `p.customer_status='ACTIVE'` inside `ON`, while keeping `p.customer_id IS NULL` in `WHERE`. Effective-date conditions must also go in `ON` when checking **active-at-as-of**.

### 8.4. When Is NOT EXISTS More Readable?

If you only need the list of orphans, `NOT EXISTS` directly expresses an **anti-semi join** and does not require picking a parent column to test for NULL. In PostgreSQL, the planner can optimize both forms into an **anti join** depending on statistics, predicates, and query plans; **there is no guarantee that `NOT EXISTS` is always faster than `LEFT JOIN`**. Choose semantic clarity first, then measure with `EXPLAIN` on your actual workload.

## 9. NULL Traps and NOT IN

SQL uses **three-valued logic**: TRUE, FALSE, and UNKNOWN. In a `WHERE` clause, only TRUE rows are retained.

### 9.1. Comparing Against NULL

~~~sql
SELECT
    NULL = NULL AS equality_unknown,
    NULL IS NULL AS is_null_true,
    '' IS NULL AS empty_is_null_false,
    NULLIF(btrim('   '),'') IS NULL
        AS blank_normalizes_to_null_true;
~~~

Result: `equality_unknown` is NULL (UNKNOWN), `is_null_true` is TRUE, `empty_is_null_false` is FALSE, and `blank_normalizes_to_null_true` is TRUE.

**Never use `customer_id = NULL`**; always use `IS NULL`. You must also account for blank/padding/case/Unicode according to the domain's data representation policy.

### 9.2. NOT IN with NULL on the Right-Hand Side

~~~sql
SELECT
    'C999' NOT IN ('C001',NULL::TEXT)
        AS unsafe_not_in;
~~~

The result is **NULL/UNKNOWN**, not TRUE. Because `C999` is not equal to `C001` while comparing to NULL yields UNKNOWN, `NOT IN` cannot confirm TRUE. Placing that expression in `WHERE` fails to select row C999 even though it is absent from the list of known IDs.

The main reference table in this lesson has `customer_id NOT NULL`, so this example simulates **a subquery or staging source containing NULL**, rather than claiming the parent table violated its constraint. In real pipelines, `UNION`, `LEFT JOIN`, mappings, or unnormalized sources can introduce NULL into an `IN` set.

### 9.3. NOT EXISTS Is Safer When NULL Exists Inside the Subquery

~~~sql
SELECT 'C999' AS customer_id
WHERE NOT EXISTS (
    SELECT 1
    FROM (
      VALUES ('C001'::TEXT),(NULL::TEXT)
    ) AS p(customer_id)
    WHERE p.customer_id='C999'
);
~~~

The query returns **C999**. `NOT EXISTS` checks whether any matching row exists in the subquery, so another row containing NULL does not turn the entire negation into UNKNOWN.

**However, `NOT EXISTS` does not normalize a NULL child key by itself.** If `o.customer_key=NULL`, the predicate `p.customer_id=o.customer_key` will not match and `NOT EXISTS` will evaluate to TRUE, so you must **separate completeness before labeling orphans**.

### 9.4. NOT IN on Composite Keys Is Even Trickier

With a composite `(tenant_id,customer_id)`, row-value comparisons are also subject to NULL logic and can be harder for reviewers to verify when data has nulls or normalized keys. Practical recommendation: **`NOT EXISTS` with explicit per-column equality**, or `LEFT JOIN` with complete `ON` components followed by a check on a `NOT NULL` parent PK column.

## 10. Classification with a Single LEFT JOIN LATERAL and Candidate Counts

A single `NOT EXISTS` answers **match vs. no match**. To distinguish why a match failed and to detect **multiple valid parents**, you need to count each tier of candidates:

1. How many parent rows share `(snapshot,tenant,customer_key)` **regardless of status/time**?
2. Among those, how many rows have a **valid interval containing the business date**?
3. Among those, how many rows are both date-valid and have **status ACTIVE**?
4. Is the reference snapshot control **CLOSED and EXHAUSTIVE**?

### 10.1. A Classification View with Exactly One Row per Eligible Order

~~~sql
CREATE TEMP VIEW dq_orphan_classified AS
SELECT
    o.tenant_id,o.order_id,o.source_snapshot_id,
    o.business_date,o.customer_id,o.customer_key,
    c.snapshot_id AS reference_snapshot_id,
    c.is_closed,c.is_exhaustive,
    stats.any_ref_rows,
    stats.effective_ref_rows,
    stats.active_ref_rows,
    CASE
      WHEN o.customer_key IS NULL
        THEN 'MISSING_CHILD_KEY'
      WHEN c.is_closed IS DISTINCT FROM TRUE
        OR c.is_exhaustive IS DISTINCT FROM TRUE
        THEN 'UNKNOWN_REFERENCE_NOT_READY'
      WHEN stats.any_ref_rows=0
        THEN 'ORPHAN_NO_PARENT'
      WHEN stats.effective_ref_rows=0
        THEN 'PARENT_NOT_EFFECTIVE'
      WHEN stats.active_ref_rows=0
        THEN 'PARENT_INACTIVE'
      WHEN stats.active_ref_rows=1
        THEN 'PASS'
      ELSE 'AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS'
    END AS outcome
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_ref_control AS c
  ON c.snapshot_id='MDM-20261210-01'
 AND c.tenant_id=o.tenant_id
LEFT JOIN LATERAL (
    SELECT
      COUNT(*) AS any_ref_rows,
      COUNT(*) FILTER (
        WHERE p.valid_from<=o.business_date
          AND (
            p.valid_to IS NULL
            OR o.business_date<p.valid_to
          )
      ) AS effective_ref_rows,
      COUNT(*) FILTER (
        WHERE p.customer_status='ACTIVE'
          AND p.valid_from<=o.business_date
          AND (
            p.valid_to IS NULL
            OR o.business_date<p.valid_to
          )
      ) AS active_ref_rows
    FROM dq_orphan_customer_ref AS p
    WHERE p.snapshot_id='MDM-20261210-01'
      AND p.tenant_id=o.tenant_id
      AND p.customer_id=o.customer_key
) AS stats ON TRUE;
~~~

**LATERAL** lets the subquery see `o.business_date`, `o.tenant_id`, and `o.customer_key` from the outer Order. Because the subquery is a `COUNT(*)` aggregate with no `GROUP BY`, it returns **exactly one summary row**, even when no parent is found. As a result, it **never multiplies the Order row** even when the parent table has multiple SCD2 versions.

**The CASE precedence is a business decision:**

- First: missing child key → completeness defect verifiable immediately from child data.
- Next: nonblank key but source lacks sufficient evidence → UNKNOWN, do not assign a false absence.
- Once reference is ready: no row at all with that key → physical orphan.
- Row exists but is not effective → temporal failure.
- Effective row exists but is not ACTIVE → inactive failure.
- Exactly one ACTIVE row → PASS.
- Multiple ACTIVE rows → ambiguity/conflict.

Under a different contract, `INACTIVE` **might be valid** for a historical order; in that case, you must update the **policy/semantic predicate** and version the results, rather than silently altering `CASE`.

### 10.2. Detailed Results

~~~sql
SELECT
    tenant_id,order_id,customer_key,business_date,
    any_ref_rows,effective_ref_rows,active_ref_rows,
    outcome
FROM dq_orphan_classified
ORDER BY tenant_id,order_id;
~~~

Notable rows:

| Order | Physical refs | Effective refs | ACTIVE effective refs | Outcome |
|---|---:|---:|---:|---|
| O003 | 0 | 0 | 0 | ORPHAN_NO_PARENT |
| O004 | 0 | 0 | 0 | MISSING_CHILD_KEY |
| O005 | 0 | 0 | 0 | MISSING_CHILD_KEY |
| O006 | 1 | 0 | 0 | PARENT_NOT_EFFECTIVE |
| O007 | 2 | 0 | 0 | PARENT_NOT_EFFECTIVE |
| O008 | 2 | 1 | 1 | PASS |
| O009 | 1 | 1 | 0 | PARENT_INACTIVE |
| O010 | 2 | 2 | 2 | AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS |
| O014 | 0 | 0 | 0 | ORPHAN_NO_PARENT |
| O017 | 0 | 0 | 0 | ORPHAN_NO_PARENT |

**For O004/O005**, `any_ref_rows=0` is merely the physical count from a predicate with `customer_key=NULL`; the **outcome must be missing key**, not `ORPHAN_NO_PARENT`. That is why checking `customer_key IS NULL` precedes candidate-count conditions.

### 10.3. Summary Table from the Ledger

~~~sql
SELECT outcome,COUNT(*) AS order_count
FROM dq_orphan_classified
GROUP BY outcome
ORDER BY outcome;
~~~

Expected output:

~~~text
AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS   1
MISSING_CHILD_KEY                   2
ORPHAN_NO_PARENT                    3
PARENT_INACTIVE                     1
PARENT_NOT_EFFECTIVE                2
PASS                                8
~~~

**The sum is always 17**, not the count of physical parent rows and not the row count of a raw join.

## 11. Joins That Easily Skew Rates

### 11.1. INNER JOIN Hides Orphans

~~~sql
-- This query is NOT an orphan report.
SELECT o.order_id,p.customer_id
FROM dq_orphan_scope AS o
JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key;
~~~

Orders without a matching Customer are dropped. Meanwhile, O007 and O008 join to **two rows each** because C004 has two SCD2 versions; O010 joins to two rows because C006 overlaps. Thus, **the join row count is not a valid order count**.

### 11.2. A Physical SCD2 LEFT JOIN Can Also Multiply Rows

~~~sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT (o.tenant_id,o.order_id))
      AS distinct_orders
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key;
~~~

The sample dataset yields **20 joined rows for only 17 distinct orders**:

- O007/C004 adds 1 extra row.
- O008/C004 adds 1 extra row.
- O010/C006 adds 1 extra row.
- Remaining orders still count as one row (matched or null-extended).

If KPIs use `COUNT(*)` over this table, the denominator is inflated and per-record defect counts can also be multiplied. The fix is to establish the **entity grain** and count/group by the true key, or use `NOT EXISTS`/`LATERAL aggregate` instead of a direct join when checking existence.

### 11.3. Joining Without Tenant Can Turn an Orphan into a False PASS

~~~sql
-- INTENTIONALLY WRONG: omits tenant_id in the predicate.
SELECT o.tenant_id,o.order_id,o.customer_key,
       p.tenant_id AS false_parent_tenant
FROM dq_orphan_scope AS o
JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.customer_id=o.customer_key
WHERE o.order_id='O014';
~~~

Expect `O014/T1/C009` to match **wrongly** against `p.tenant_id='T2'`. In real systems, you may also need `source_system`, `identity_namespace`, `region`, or `business_version` to isolate the proper parent authority scope.

### 11.4. Separately Checking Keys Present in Another Tenant

~~~sql
SELECT
    o.tenant_id AS order_tenant,
    o.order_id,o.customer_key,
    p.tenant_id AS reference_tenant
FROM dq_orphan_scope AS o
JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.customer_id=o.customer_key
 AND p.tenant_id<>o.tenant_id
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dq_orphan_customer_ref AS scoped
      WHERE scoped.snapshot_id='MDM-20261210-01'
        AND scoped.tenant_id=o.tenant_id
        AND scoped.customer_id=o.customer_key
  )
ORDER BY o.order_id;
~~~

The fixture returns **O014** with reference tenant **T2**. Do not automatically assume "order O014 should be moved to T2"; it is a suspected ID namespace or mapping error that must be verified with the source owner and authority.

### 11.5. One Parent Match Does Not Prove Uniqueness

~~~sql
SELECT
    o.order_id,
    COUNT(p.customer_id) AS eligible_active_parents
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key
 AND p.customer_status='ACTIVE'
 AND p.valid_from<=o.business_date
 AND (
   p.valid_to IS NULL
   OR o.business_date<p.valid_to
 )
WHERE o.customer_key IS NOT NULL
GROUP BY o.order_id
HAVING COUNT(p.customer_id)>1;
~~~

Result **O010, count=2**. `COUNT(p.customer_id)` only counts rows with a non-null parent ID (excluding null-extended unmatched rows), whereas `COUNT(*)` over a `LEFT JOIN` is at least 1 even when unmatched. When multiple tenants can share `order_id`, you must `GROUP BY o.tenant_id,o.order_id`; Order IDs happen to be unique in this fixture, but production must not rely on that.

### 11.6. COUNT(DISTINCT) Does Not Fix Everything

`COUNT(DISTINCT order_id)` can avoid some SCD2 multiplication, but still fails to resolve:

- Cross-tenant and wrong-authority joins.
- ACTIVE/INACTIVE status classification.
- Overlapping intervals that require **reporting a conflict**, not just deduplicating.
- An order ingested twice due to raw retries with a **mismatched payload**.
- Records missing a `NULL` key that need a completeness finding distinct from orphans.
- Duplicate Order IDs across tenants or business versions.

**Fix the semantics first; apply DISTINCT only after confirming the right grain.**

## 12. The Time Dimension: SCD2 Validity, Corrections, and Late Data

A parent may exist today yet not have existed on a historical business date; or it may be INACTIVE today while it was ACTIVE when the order was placed. Therefore, you must define **as-of semantics**:

\[
\mathrm{validFrom}\leq t <\mathrm{validTo},
\]

where `validTo = NULL` means no upper bound.

### 12.1. Detecting Overlapping Validity Intervals

~~~sql
SELECT
    a.snapshot_id,a.tenant_id,a.customer_id,
    a.valid_from AS from_a,a.valid_to AS to_a,
    b.valid_from AS from_b,b.valid_to AS to_b
FROM dq_orphan_customer_ref AS a
JOIN dq_orphan_customer_ref AS b
  ON a.snapshot_id=b.snapshot_id
 AND a.tenant_id=b.tenant_id
 AND a.customer_id=b.customer_id
 AND a.valid_from<b.valid_from
 AND daterange(a.valid_from,a.valid_to,'[)')
     && daterange(b.valid_from,b.valid_to,'[)')
WHERE a.customer_status='ACTIVE'
  AND b.customer_status='ACTIVE'
ORDER BY a.tenant_id,a.customer_id;
~~~

Expected to detect the **two overlapping ACTIVE versions of C006** (returning **one pair**, not symmetric duplicates). The two C004 rows **do not overlap**; they have a gap, which **cannot be detected by an overlap check alone**.

In systems where two rows can share `valid_from`, the sample primary key prevents duplicate `(snapshot,tenant,id,valid_from)`. If production allows multiple versions with the same start date but different `recorded_time`, you must enforce a **bitemporal policy** and distinguish superseded rows rather than picking an arbitrary `LIMIT 1`.

### 12.2. Finding Gaps Between Effective Versions

~~~sql
WITH ordered AS (
    SELECT
      tenant_id,customer_id,valid_from,valid_to,
      LEAD(valid_from) OVER (
        PARTITION BY snapshot_id,tenant_id,customer_id
        ORDER BY valid_from
      ) AS next_valid_from
    FROM dq_orphan_customer_ref
    WHERE snapshot_id='MDM-20261210-01'
)
SELECT
    tenant_id,customer_id,
    valid_to AS gap_from,
    next_valid_from AS gap_to_exclusive
FROM ordered
WHERE valid_to IS NOT NULL
  AND next_valid_from IS NOT NULL
  AND valid_to<next_valid_from;
~~~

The fixture detects **C004/T1 has a gap from 2026-12-05 to before 2026-12-07**. `O007` has business date Dec 6 inside the gap. Note: a gap **is not necessarily a defect** if policy permits an entity to have no valid record during that period; this is why an authority/policy decision is required.

### 12.3. Bitemporality and Corrections

Two distinct timelines:

- **Valid/business time:** when the Customer record is effective in business terms.
- **System/recorded time:** when that version became known or was published by the system.

A correction today can restate a valid period from last month. To reproduce a previously published report as of an earlier point in time, you need the **reference snapshot ID** and sometimes also recorded-time filtering. Querying a live current master table indiscriminately for history will cause historical orphan KPIs to shift without any change in source orders.

### 12.4. Do Not Label an Inactive Parent a Physical Orphan

C005/T1 has a row in the MDM snapshot, but its status is INACTIVE. Because the example contract requires ACTIVE at the business date, O009 **has no eligible ACTIVE parent**; however, this is **PARENT_INACTIVE**, not `ORPHAN_NO_PARENT`. If you need a count of "IDs completely absent from master" to send to the identity mapping team, count only the three `ORPHAN_NO_PARENT` cases—do not bundle C005 into them.


## 13. Orphan Metrics: Numerators, Denominators, and Coverage

The rates below are computed over the **17 CONFIRMED orders** in the closed source, not over SCD2 join row counts. KPI labels must explicitly state whether they measure "parent physically exists" or "parent ACTIVE and valid at business date."

### 13.1. Computing Counters with Exactly One Row per Order

~~~sql
WITH counts AS (
  SELECT
    COUNT(*) AS eligible_n,
    COUNT(*) FILTER (
      WHERE customer_key IS NOT NULL
    ) AS populated_n,
    COUNT(*) FILTER (
      WHERE outcome='MISSING_CHILD_KEY'
    ) AS missing_child_n,
    COUNT(*) FILTER (
      WHERE outcome='PASS'
    ) AS passed_n,
    COUNT(*) FILTER (
      WHERE outcome='ORPHAN_NO_PARENT'
    ) AS orphan_n,
    COUNT(*) FILTER (
      WHERE outcome='PARENT_NOT_EFFECTIVE'
    ) AS ineffective_n,
    COUNT(*) FILTER (
      WHERE outcome='PARENT_INACTIVE'
    ) AS inactive_n,
    COUNT(*) FILTER (
      WHERE outcome='AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS'
    ) AS ambiguous_n,
    COUNT(*) FILTER (
      WHERE outcome='UNKNOWN_REFERENCE_NOT_READY'
    ) AS unknown_n
  FROM dq_orphan_classified
)
SELECT
  eligible_n,populated_n,missing_child_n,
  passed_n,orphan_n,ineffective_n,inactive_n,
  ambiguous_n,unknown_n,
  ROUND(
    100.0*populated_n/NULLIF(eligible_n,0),2
  ) AS child_key_presence_pct,
  ROUND(
    100.0*orphan_n/NULLIF(populated_n,0),2
  ) AS strict_orphan_among_populated_pct,
  ROUND(
    100.0*(orphan_n+ineffective_n+inactive_n)
    /NULLIF(populated_n,0),2
  ) AS no_active_parent_pct,
  CASE WHEN unknown_n>0 THEN NULL
    ELSE ROUND(
      100.0*passed_n/NULLIF(populated_n,0),2
    )
  END AS unique_active_parent_among_populated_pct,
  CASE WHEN unknown_n>0 THEN NULL
    ELSE ROUND(
      100.0*passed_n/NULLIF(eligible_n,0),2
    )
  END AS verified_reference_across_eligible_pct
FROM counts;
~~~

Fixture results:

| Metric | Numerator | Denominator | Value |
|---|---:|---:|---:|
| Total eligible Orders | 17 | — | **17** |
| Nonblank child key | 15 | 17 | **88.24%** |
| NULL/blank child key | 2 | 17 | **11.76%** |
| **Strict orphan: no parent row** | 3 | 15 populated | **20.00%** |
| **No ACTIVE parent on date** | 6 | 15 populated | **40.00%** |
| More than one ACTIVE parent | 1 | 15 populated | **6.67%** |
| **Exactly one ACTIVE parent / populated** | 8 | 15 populated | **53.33%** |
| Exactly one ACTIVE parent / eligible | 8 | 17 | **47.06%** |

**Do not call 8/17 "Customer ID completeness"**: it is a stronger condition requiring key presence plus reference verification across tenant, time, and uniqueness. `3/15` (parent completely absent) differs from `6/15` (no ACTIVE parent at the as-of date).

### 13.2. Breakdown by Tenant

~~~sql
SELECT
  tenant_id,
  COUNT(*) AS eligible_n,
  COUNT(*) FILTER (WHERE outcome='PASS') AS passed_n,
  COUNT(*) FILTER (
    WHERE outcome='ORPHAN_NO_PARENT'
  ) AS strict_orphan_n,
  COUNT(*) FILTER (
    WHERE outcome='MISSING_CHILD_KEY'
  ) AS missing_child_n,
  COUNT(*) FILTER (
    WHERE outcome IN (
      'PARENT_NOT_EFFECTIVE','PARENT_INACTIVE'
    )
  ) AS time_or_status_n,
  COUNT(*) FILTER (
    WHERE outcome='AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS'
  ) AS ambiguous_n
FROM dq_orphan_classified
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

| Tenant | Eligible | PASS | Orphan | Missing child key | Not effective/inactive | Ambiguous |
|---|---:|---:|---:|---:|---:|---:|
| T1 | 14 | 6 | 2 | 2 | 3 | 1 |
| T2 | 3 | 2 | 1 | 0 | 0 | 0 |
| **Total** | **17** | **8** | **3** | **2** | **3** | **1** |

When aggregating across tenants/sources/cohorts, compute **sum of numerators divided by sum of denominators**; never take a simple average of percentages when denominators differ.

### 13.3. Separating Findings for Proper Owner Routing

~~~sql
SELECT
  tenant_id,order_id,customer_id,
  business_date,outcome
FROM dq_orphan_classified
WHERE outcome<>'PASS'
ORDER BY tenant_id,order_id;
~~~

Returns **9 Orders requiring investigation**, not nine physical orphans. Each type has a distinct owner and remediation path: the producer fixes missing child keys; the MDM owner fixes namespace/identity mapping; the effective-time steward resolves gaps; the business owner approves inactive semantics; the reference owner resolves overlaps.

### 13.4. Evidence Ledger per Evaluation

A finding requires:

~~~text
evaluation_id, run_id, rule_id, rule_policy_version
tenant_id, order_id, source_snapshot_id, business_date
raw_customer_id, normalized_customer_key
reference_snapshot_id, reference_authority_id
reference_closed, reference_exhaustive
physical_candidate_count, effective_candidate_count
active_candidate_count, outcome, reason_code
evaluated_at, query_build_id, execution_status
source_owner, reference_owner, incident_id
correction_generation, superseded_result_id
~~~

Never reuse a finding from an older snapshot as the FINAL result of the current run without checking version, as-of date, and lineage.


## 14. Unclosed Reference: UNKNOWN, Not Orphan

`NOT EXISTS` against an MDM table missing a partition can return "no parent" even when the parent actually exists. Until the source is proven **CLOSED and EXHAUSTIVE within the proper scope**, a negative lookup must carry the status **UNKNOWN_REFERENCE_NOT_READY**.

### 14.1. Simulating an Incomplete T1 MDM Snapshot

This snippet alters only a **TEMP control** inside a transaction and rolls back to the initial state:

~~~sql
BEGIN;

UPDATE dq_orphan_ref_control
SET is_exhaustive=FALSE
WHERE snapshot_id='MDM-20261210-01'
  AND tenant_id='T1';

SELECT tenant_id,outcome,COUNT(*) AS order_n
FROM dq_orphan_classified
GROUP BY tenant_id,outcome
ORDER BY tenant_id,outcome;

ROLLBACK;
~~~

Inside the transaction:

- T1 has **14 eligible orders**; the two **O004/O005 MISSING_CHILD_KEY** findings are still detected from child data.
- **12 T1 Orders with nonblank customer keys** become **UNKNOWN_REFERENCE_NOT_READY**, and are no longer concluded PASS/ORPHAN/INACTIVE/AMBIGUOUS under an incomplete source.
- T2 is unaffected: **2 PASS, 1 ORPHAN_NO_PARENT**.
- After `ROLLBACK`, the fixture returns to its original state.

**Do not label the 12 T1 Orders as orphans** when the T1 snapshot is incomplete. If the business requires reference verification prior to publishing, it must HOLD or mark PROVISIONAL per policy and wait for source-close and re-evaluation.

### 14.2. Authoritative Source Readiness Checklist

| Condition | Question |
|---|---|
| Authority | Does MDM have authority to verify customer identity for this tenant/namespace? |
| Snapshot completeness | Have all shards/partitions for the tenant arrived? |
| Closed/source watermark | Does the publisher provide evidence that no data is still missing for the period? |
| Effective-time history | Does the snapshot include sufficient history for backfilled orders? |
| Reference health | Were there any outages, replication gaps, or timeouts causing incomplete results? |
| Uniqueness | Are there unresolved conflicting effective records? |
| Mapping | Has cross-system identity mapping been approved? |
| Consumer eligibility | Are the orders/statuses within the contract's scope? |
| Evaluation execution | Did the SQL actually complete without timeout or resource exhaustion? |
| Version consistency | Are source/ref snapshots and rule policy compatible? |

**Absence of a row in an incomplete snapshot only proves "parent not yet observed,"** not "Customer does not exist." This is the boundary between data quality and **measurement trustworthiness**.

### 14.3. Source Snapshots Must Also Be Stable

A late-arriving order changes the denominator; a reference correction changes matches for the same business date. Therefore, you must pin **source snapshot, reference snapshot, rule version, evaluation generation, and publication version**. When re-evaluating, preserve the prior record and publish the change with reason and impact; never silently overwrite historical figures.

## 15. Uniqueness Checks: EXISTS Alone Does Not Guarantee a Single Parent

### 15.1. Overlapping ACTIVE Parents

~~~sql
SELECT
  tenant_id,order_id,customer_key,
  active_ref_rows
FROM dq_orphan_classified
WHERE active_ref_rows>1
ORDER BY tenant_id,order_id;
~~~

Result **O010**, active count=2. `EXISTS` for O010 is TRUE, yet the business relationship requires **exactly one** valid parent, so it must raise `AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS`.

### 15.2. LIMIT 1 Can Mask Defects

~~~sql
-- INTENTIONALLY WRONG: arbitrarily picks the latest version
-- without resolving the underlying overlap.
SELECT o.order_id,p.customer_id,p.valid_from
FROM dq_orphan_scope AS o
JOIN LATERAL (
  SELECT r.customer_id,r.valid_from
  FROM dq_orphan_customer_ref AS r
  WHERE r.snapshot_id='MDM-20261210-01'
    AND r.tenant_id=o.tenant_id
    AND r.customer_id=o.customer_key
  ORDER BY r.valid_from DESC
  LIMIT 1
) AS p ON TRUE
WHERE o.order_id='O010';
~~~

Picking one arbitrary row does not prove **it is the single source of truth**. If the business has a supersession or priority policy, it must be approved by an owner, with version and resolution evidence stored. Never turn a conflict into PASS by taking the first or last row.

### 15.3. Preventing Overlaps in the Source System

PostgreSQL supports **range exclusion constraints** with GiST and appropriate operator classes to prevent overlapping ACTIVE intervals per tenant/customer. Deployment requires DBA review, potentially `btree_gist`, and prior data cleanup. **Do not apply this constraint to the fixture**, because the example intentionally includes the C006 overlap to teach conflict detection.

### 15.4. Count Affected Orders, Do Not Multiply Evidence Rows

O010 has two parent candidates, yet it remains **one affected Order**. The findings ledger may attach both linked reference records for investigation; the KPI `affected_order_count` must count `(tenant_id,order_id)` once, without inflating into two source defects.

## 16. Preventive FOREIGN KEY vs. Detective Anti-Join

### 16.1. Database Constraints Help in Certain Models

If you have a stable identity table with unique key `(tenant_id,customer_id)` in the same database, orphans can be prevented at write time:

~~~sql
-- REFERENCE DDL for a separate schema;
-- do not run on the lesson's SCD2 fixture.
CREATE TABLE customer_identity_example (
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id,customer_id)
);

CREATE TABLE order_fk_example (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id,order_id),
    FOREIGN KEY (tenant_id,customer_id)
      REFERENCES customer_identity_example(
        tenant_id,customer_id
      )
);
~~~

With `customer_id NOT NULL`, the key is mandatory. If a nullable child key is allowed, a standard `FOREIGN KEY` (`MATCH SIMPLE`) can **skip enforcement** whenever a referencing key component is NULL; a separate completeness/`NOT NULL` policy is required. `MATCH FULL` treats partially-null composite keys differently, yet still does not verify that a parent is ACTIVE and valid at the business date.

### 16.2. When FOREIGN KEY Is Not Enough

- The parent lives in a different database/service, making reliable cross-system FKs impossible.
- Inputs arrive out of order: the child temporarily precedes the parent.
- An SCD2 master has multiple rows per identity, so a standard FK cannot target `(tenant_id,customer_id)` unless it is unique.
- The parent expires after the child is created; a static FK does not enforce as-of business time.
- The parent is soft-deleted or inactive while its physical row remains.
- Data loaded from CSV/data lakes bypasses database constraints.
- Historical snapshots have corrections and versioning that differ from live tables.
- Policy requires **exactly one ACTIVE reference**, not merely physical existence.

In these cases, you still need `NOT EXISTS`/anti-joins and **reference health + valid-time checks** for monitoring. Constraints and audit SQL **complement** rather than replace each other.

### 16.3. FK Enforcement Does Not Prove Accuracy

A `customer_id=C001` may satisfy the FK yet be assigned to the wrong real-world customer. An FK verifies **consistency with a designated reference table**, not **external ground truth**. Proving accuracy requires independent business evidence, such as verification records, an authoritative ledger, or identity reconciliation workflows.

## 17. Anti-Join Performance at Scale

With hundreds of millions of child rows and large SCD2 parent tables, a query that is semantically right yet too heavy can still cause DQ pipelines to miss SLAs. You must protect resources without "shedding load" by skipping hard-to-check records.

### 17.1. Keys and Indexes Aligned with Predicates

The fixture parent table has the primary key:

~~~sql
PRIMARY KEY (
  snapshot_id,tenant_id,customer_id,valid_from
)
~~~

PostgreSQL normally creates a B-tree index supporting lookups on the leading columns `(snapshot_id,tenant_id,customer_id)`. On real production tables, verify query plans, selectivity, distribution, and index maintenance overhead. Do not add a redundant index identical to the primary key just because a tutorial shows one.

If consumers routinely filter by:

~~~sql
WHERE source_snapshot_id = '...'
  AND order_status = 'CONFIRMED'
  AND tenant_id IN ('T1','T2')
~~~

you might consider an index on **`source_snapshot_id,order_status,tenant_id`** on the child table or partition pruning by tenant/date, weighing write amplification and DBA policy.

### 17.2. Reading Execution Plans

~~~sql
EXPLAIN (VERBOSE, COSTS)
SELECT o.tenant_id,o.order_id
FROM dq_orphan_scope AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM dq_orphan_customer_ref AS p
    WHERE p.snapshot_id='MDM-20261210-01'
      AND p.tenant_id=o.tenant_id
      AND p.customer_id=o.customer_key
  );
~~~

The planner may choose a **Hash Anti Join**, **Nested Loop Anti Join**, or equivalent plan depending on statistics and data volume. Never claim `NOT EXISTS` is always faster than `LEFT JOIN`; both can compile to the same physical plan. Inspect estimated rows, join keys, filters, scan types, and memory/temp spills.

**Do not run `EXPLAIN (ANALYZE, BUFFERS)` unconditionally on production**: `ANALYZE` executes the query. Use it only after assessing cost and in an authorized environment/scope.

### 17.3. Optimize Before Raising Timeouts

1. Narrow source/tenant/date scope via manifests and partition pruning.
2. Project only required key columns; avoid `SELECT *` from wide parent tables.
3. Ensure indexes match join keys/filters and verify uniform data types/collations.
4. Do not wrap indexed parent columns in functions that defeat index usage unless an expression index/policy exists.
5. Normalize keys into an approved staging/materialized normalized column instead of recomputing on every join.
6. Avoid casting `DATE` to `TEXT` in temporal predicates.
7. Use `NOT EXISTS` to avoid row multiplication when only anti-match is needed.
8. Use `LATERAL` counts when 0/1/many classification is genuinely required; consider preaggregation at very high volume.
9. Batch workloads, use incremental keys, and maintain change logs to minimize full rescans.
10. Measure P95/P99 latency, CPU, IOPS, buffer/cache hits, temp bytes, pool wait times, and timeout rates.
11. Cap worker concurrency and apply backpressure so DQ jobs do not starve OLTP resources.
12. Preserve query timeouts and record execution outcomes when incomplete—never turn a timeout into an orphan or PASS.

### 17.4. Anti-Joins Must Be Semantically Right Before Being Fast

Dropping tenant to make a query faster produces **false PASS** results like O014. Dropping effective-time predicates causes O006/O007/O009 to be reported as having valid parents. An ultra-fast query with wrong semantics delivers zero DATA_QUALITY value.


## 18. SQL Regression: Verifying Key Sets, Edge Cases, and Counts

A golden test suite must catch regressions whenever someone edits SQL and accidentally drops tenant scoping, flips temporal comparisons, moves predicates from `ON` to `WHERE`, or multiplies rows via SCD2.

### 18.1. Comparing the Key Sets of NOT EXISTS and LEFT JOIN

~~~sql
WITH anti_exists AS (
    SELECT o.tenant_id,o.order_id
    FROM dq_orphan_scope AS o
    WHERE o.customer_key IS NOT NULL
      AND NOT EXISTS (
        SELECT 1
        FROM dq_orphan_customer_ref AS p
        WHERE p.snapshot_id='MDM-20261210-01'
          AND p.tenant_id=o.tenant_id
          AND p.customer_id=o.customer_key
      )
),
anti_left AS (
    SELECT o.tenant_id,o.order_id
    FROM dq_orphan_scope AS o
    LEFT JOIN dq_orphan_customer_ref AS p
      ON p.snapshot_id='MDM-20261210-01'
     AND p.tenant_id=o.tenant_id
     AND p.customer_id=o.customer_key
    WHERE o.customer_key IS NOT NULL
      AND p.customer_id IS NULL
),
only_exists AS (
    SELECT * FROM anti_exists
    EXCEPT
    SELECT * FROM anti_left
),
only_left AS (
    SELECT * FROM anti_left
    EXCEPT
    SELECT * FROM anti_exists
)
SELECT 'EXISTS_ONLY' AS mismatch_type,*
FROM only_exists
UNION ALL
SELECT 'LEFT_ONLY',*
FROM only_left;
~~~

**Expect 0 rows**. `EXCEPT` compares **sets of logical keys**; it does not replace the original lineage/findings ledger. You must also run the equivalent parity test with the full ACTIVE-as-of predicate if production supports both implementations.

### 18.2. Golden Assertion for 17 Orders and 20 Raw Join Rows

~~~sql
DO $audit$
DECLARE
    n_total INTEGER;
    n_pass INTEGER;
    n_orphan INTEGER;
    n_missing INTEGER;
    n_ineffective INTEGER;
    n_inactive INTEGER;
    n_ambiguous INTEGER;
    n_unknown INTEGER;
    n_joined INTEGER;
BEGIN
    SELECT
      COUNT(*),
      COUNT(*) FILTER (WHERE outcome='PASS'),
      COUNT(*) FILTER (
        WHERE outcome='ORPHAN_NO_PARENT'
      ),
      COUNT(*) FILTER (
        WHERE outcome='MISSING_CHILD_KEY'
      ),
      COUNT(*) FILTER (
        WHERE outcome='PARENT_NOT_EFFECTIVE'
      ),
      COUNT(*) FILTER (
        WHERE outcome='PARENT_INACTIVE'
      ),
      COUNT(*) FILTER (
        WHERE outcome='AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS'
      ),
      COUNT(*) FILTER (
        WHERE outcome='UNKNOWN_REFERENCE_NOT_READY'
      )
    INTO
      n_total,n_pass,n_orphan,n_missing,
      n_ineffective,n_inactive,n_ambiguous,n_unknown
    FROM dq_orphan_classified;

    SELECT COUNT(*) INTO n_joined
    FROM dq_orphan_scope AS o
    LEFT JOIN dq_orphan_customer_ref AS p
      ON p.snapshot_id='MDM-20261210-01'
     AND p.tenant_id=o.tenant_id
     AND p.customer_id=o.customer_key;

    IF n_total<>17 OR n_pass<>8 OR n_orphan<>3
       OR n_missing<>2 OR n_ineffective<>2
       OR n_inactive<>1 OR n_ambiguous<>1
       OR n_unknown<>0 OR n_joined<>20 THEN
        RAISE EXCEPTION
          'Orphan fixture changed: %/%/%/%/%/%/%/%/%',
          n_total,n_pass,n_orphan,n_missing,
          n_ineffective,n_inactive,n_ambiguous,
          n_unknown,n_joined;
    END IF;

    IF NOT EXISTS (
      SELECT 1 FROM dq_orphan_classified
      WHERE tenant_id='T1' AND order_id='O014'
        AND outcome='ORPHAN_NO_PARENT'
    ) THEN
      RAISE EXCEPTION
        'Cross-tenant false match at O014';
    END IF;

    IF NOT EXISTS (
      SELECT 1 FROM dq_orphan_classified
      WHERE tenant_id='T1' AND order_id='O010'
        AND active_ref_rows=2
        AND outcome='AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS'
    ) THEN
      RAISE EXCEPTION
        'Overlapping parent versions hidden';
    END IF;
END
$audit$;
~~~

The constants above apply only to the **golden fixture**. In production, expected population counts must come from the source manifest and rule catalog for the right scope—never hardcode target counts to make reports look green.

### 18.3. Checking Out-of-Scope Rows and Row Inflation

~~~sql
SELECT order_id,order_status,customer_id
FROM dq_orphan_orders
WHERE order_status<>'CONFIRMED'
ORDER BY order_id;
~~~

Returns **O018 CANCELLED C999** and **O019 DRAFT NULL**: excluded from the 17 eligible Orders under the example policy.

~~~sql
SELECT
    COUNT(*) AS physical_join_rows,
    COUNT(DISTINCT (o.tenant_id,o.order_id))
      AS distinct_logical_orders
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key;
~~~

Expect **20 physical rows / 17 logical orders**. Use `DISTINCT` only after confirming you are counting the true grain; never use it to mask unresolved SCD2 overlaps.


## 19. From Anti-Join to Pipeline: Detection, Remediation, and Monitoring

An orphan-detection query is just one control in the data lifecycle. A DATA_QUALITY program must capture **defect evidence**, verify execution completeness, handle failed records, and track recovery.

~~~mermaid
flowchart TD
 A["Orders manifest/source snapshot"] --> C["Eligible keys + normalize"]
 B["Authoritative MDM CLOSED + SCD2"] --> D["Reference candidates"]
 C --> E["NOT EXISTS + temporal match counts"]
 D --> E
 E --> F["PASS / missing / ineffective / conflict / unknown"]
 F --> G["Evidence ledger + metric versions"]
 G --> H{"Blocking defect or unknown?"}
 H -- "Yes" --> I["Hold / quarantine / incident"]
 H -- "No" --> J["Publish certified metrics"]
 I --> K["Approved source/MDM correction"]
 K --> L["Versioned replay + re-evaluation"]
 L --> E
~~~

### 19.1. Owners for Each Finding Type

| Finding | Party able to fix root cause | Closure criteria |
|---|---|---|
| MISSING_CHILD_KEY | Order producer/owner | Valid ID provided and revalidated |
| ORPHAN_NO_PARENT | Producer mapping or MDM owner | Authoritative identity added or ID corrected |
| PARENT_NOT_EFFECTIVE | MDM validity owner/data steward | Valid-time verified and approved |
| PARENT_INACTIVE | Business owner of status policy | Active semantics/exception approved |
| AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS | MDM owner | Overlap resolved to exactly one valid version |
| UNKNOWN_REFERENCE_NOT_READY | MDM publication/platform owner | Source-close completed and re-evaluated |
| CHECK_TIMEOUT | DQ runner/DB resource owner | Rerun completed cleanly; not labeled data FAIL |
| STALE_RESULT | DQ publication owner | Aligned to correct snapshot/version and publication |

**Do not route all nine non-PASS Orders to MDM with a request to "create new Customers."** O004/O005 require fixing the child field; O010 requires resolving an overlap; O006/O007 require reviewing valid-time; O009 has an inactive parent; O003/O014/O017 require verifying authority and source mapping.

### 19.2. Child Arriving Before Parent in Async Pipelines

An Order may arrive before the Customer's CDC event. If the reference watermark is not yet closed, assign `PENDING_REFERENCE`/`UNKNOWN` and re-evaluate after a grace period rather than immediately declaring a FINAL orphan.

~~~text
10:00  Order O003 -> C999 received
10:01  MDM cache does not yet see C999; watermark still open
10:03  CDC event C999 appears in reference stream
10:05  MDM publisher closes partition/watermark
~~~

If C999 is an effective identity on the business date and confirmed by the authoritative source, the run after 10:05 can PASS. Only when it is absent from a closed and complete snapshot is there evidence to conclude a strict orphan.

### 19.3. Corrective Actions Must Be Versioned and Idempotent

- Source Order fixes C999 → C007: emit a **correction version/event**, rather than overwriting historical raw data without a trace.
- MDM adds identity/validity: preserve **valid time and recorded time** for historical reporting.
- Re-evaluate under a **new run/generation** and link to the prior result.
- Do not open duplicate tickets every time the same orphan is re-scanned.
- If KPIs were already published, enforce a **restate policy** and consumer notification.
- Never default to evaluating history against current MDM without pinning the reference snapshot.

### 19.4. HOLD, PROVISIONAL, and Retry

- **HOLD/QUARANTINE:** critical transactions requiring valid references that have missing/ambiguous parents or unverified master data.
- **PROVISIONAL:** analytics consumers accepting data with exceptions per policy; coverage and usage limits must be disclosed.
- **DEFER:** non-critical profiling/diagnostics with an assigned owner and resolution deadline.
- **RETRY:** transient reference service failures, with backoff, idempotency, and a deadline.
- **CONTINUE_WITH_EXCEPTION:** approved exception with expiration/scope, without marking the underlying data PASS.

An approved exception **does not automatically make the data valid**. The finding must retain exception ID, owner, rationale, effective period, and closure evidence.


## 20. Java 17: Replicating Orphan Classification and Temporal Reference Checks

The example `OrphanDetectionDemo.java` uses **standard Java 17 JDK**, requiring no JDBC or external libraries. It implements the same logic as `dq_orphan_classified`:

1. Keep raw Orders and select only the 17 `CONFIRMED` orders.
2. Normalize `customer_id` using the fixture's simple policy.
3. Match parents by exact `snapshot_id, tenant_id, customer_id`.
4. Count physical, effective, and ACTIVE effective candidates.
5. Keep missing child key status separate.
6. If the reference is not closed/exhaustive, return UNKNOWN for Orders with keys.
7. Classify physical orphan, not effective, inactive, ambiguity, and PASS.
8. Verify fixture assertions; never arbitrarily pick one parent when multiple match.

### 20.1. Complete Source Code

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class OrphanDetectionDemo {

    static final String ORDER_SNAPSHOT =
        "ORD-20261210-01";
    static final String REFERENCE_SNAPSHOT =
        "MDM-20261210-01";

    record Order(
        String tenant,
        String orderId,
        String sourceSnapshot,
        LocalDate businessDate,
        String orderStatus,
        String rawCustomerId
    ) {}

    record CustomerVersion(
        String referenceSnapshot,
        String tenant,
        String customerId,
        LocalDate validFrom,
        LocalDate validTo,
        String customerStatus
    ) {
        boolean effectiveAt(LocalDate businessDate) {
            return !validFrom.isAfter(businessDate)
                && (validTo==null
                    || businessDate.isBefore(validTo));
        }

        boolean activeAt(LocalDate businessDate) {
            return effectiveAt(businessDate)
                && "ACTIVE".equals(customerStatus);
        }
    }

    record ReferenceHealth(
        String tenant,
        boolean closed,
        boolean exhaustive
    ) {
        boolean ready() {
            return closed && exhaustive;
        }
    }

    enum Outcome {
        PASS,
        ORPHAN_NO_PARENT,
        MISSING_CHILD_KEY,
        PARENT_NOT_EFFECTIVE,
        PARENT_INACTIVE,
        AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS,
        UNKNOWN_REFERENCE_NOT_READY
    }

    record Evaluation(
        Order order,
        String normalizedCustomerId,
        int physicalParents,
        int effectiveParents,
        int activeParents,
        Outcome outcome
    ) {}

    static Order order(
        String tenant,String id,String date,
        String status,String customerId
    ) {
        return new Order(
            tenant,id,ORDER_SNAPSHOT,
            LocalDate.parse(date),status,customerId);
    }

    static CustomerVersion parent(
        String tenant,String customer,
        String from,String to,String status
    ) {
        return new CustomerVersion(
            REFERENCE_SNAPSHOT,tenant,customer,
            LocalDate.parse(from),
            to==null?null:LocalDate.parse(to),
            status
        );
    }

    static List<Order> orders() {
        return List.of(
            order("T1","O001","2026-12-09","CONFIRMED","C001"),
            order("T1","O002","2026-12-09","CONFIRMED","C002"),
            order("T1","O003","2026-12-09","CONFIRMED","C999"),
            order("T1","O004","2026-12-09","CONFIRMED",null),
            order("T1","O005","2026-12-09","CONFIRMED","   "),
            order("T1","O006","2026-12-09","CONFIRMED","C003"),
            order("T1","O007","2026-12-06","CONFIRMED","C004"),
            order("T1","O008","2026-12-09","CONFIRMED","C004"),
            order("T1","O009","2026-12-09","CONFIRMED","C005"),
            order("T1","O010","2026-12-09","CONFIRMED","C006"),
            order("T1","O011","2026-12-09","CONFIRMED","C007"),
            order("T1","O012","2026-12-09","CONFIRMED","C008"),
            order("T1","O013","2026-11-20","CONFIRMED","C001"),
            order("T1","O014","2026-12-09","CONFIRMED","C009"),
            order("T2","O015","2026-12-09","CONFIRMED","C001"),
            order("T2","O016","2026-12-09","CONFIRMED","C002"),
            order("T2","O017","2026-12-09","CONFIRMED","C888"),
            order("T1","O018","2026-12-09","CANCELLED","C999"),
            order("T2","O019","2026-12-09","DRAFT",null)
        );
    }

    static List<CustomerVersion> parents() {
        return List.of(
            parent("T1","C001","2026-01-01",null,"ACTIVE"),
            parent("T1","C002","2026-01-01",null,"ACTIVE"),
            parent(
                "T1","C003","2026-01-01",
                "2026-12-01","ACTIVE"),
            parent(
                "T1","C004","2026-01-01",
                "2026-12-05","ACTIVE"),
            parent("T1","C004","2026-12-07",null,"ACTIVE"),
            parent("T1","C005","2026-01-01",null,"INACTIVE"),
            parent(
                "T1","C006","2026-01-01",
                "2026-12-31","ACTIVE"),
            parent("T1","C006","2026-12-01",null,"ACTIVE"),
            parent("T1","C007","2026-01-01",null,"ACTIVE"),
            parent("T1","C008","2026-01-01",null,"ACTIVE"),
            parent("T2","C001","2026-01-01",null,"ACTIVE"),
            parent("T2","C002","2026-01-01",null,"ACTIVE"),
            parent("T2","C009","2026-01-01",null,"ACTIVE")
        );
    }

    static Map<String,ReferenceHealth> closedReferences() {
        return Map.of(
            "T1",new ReferenceHealth("T1",true,true),
            "T2",new ReferenceHealth("T2",true,true)
        );
    }

    static String normalized(String raw) {
        if (raw==null) {
            return null;
        }

        // Only ASCII whitespace cases in the golden fixture.
        // Production must use a shared Unicode ID policy.
        String trimmed=raw.trim();
        return trimmed.isEmpty()?null:trimmed;
    }

    static List<Evaluation> classify(
        List<Order> allOrders,
        List<CustomerVersion> reference,
        Map<String,ReferenceHealth> health
    ) {
        List<Evaluation> output=new ArrayList<>();

        for (Order o : allOrders) {
            if (!ORDER_SNAPSHOT.equals(o.sourceSnapshot())
                || !"CONFIRMED".equals(o.orderStatus())
                || !(o.tenant().equals("T1")
                    || o.tenant().equals("T2"))) {
                continue;
            }

            String key=normalized(o.rawCustomerId());
            int physical=0,effective=0,active=0;

            if (key!=null) {
                for (CustomerVersion p : reference) {
                    if (!REFERENCE_SNAPSHOT.equals(
                            p.referenceSnapshot())
                        || !p.tenant().equals(o.tenant())
                        || !p.customerId().equals(key)) {
                        continue;
                    }

                    physical++;

                    if (p.effectiveAt(o.businessDate())) {
                        effective++;

                        if (p.activeAt(o.businessDate())) {
                            active++;
                        }
                    }
                }
            }

            ReferenceHealth status=health.get(o.tenant());
            Outcome outcome;

            if (key==null) {
                outcome=Outcome.MISSING_CHILD_KEY;
            } else if (status==null || !status.ready()) {
                outcome=Outcome.UNKNOWN_REFERENCE_NOT_READY;
            } else if (physical==0) {
                outcome=Outcome.ORPHAN_NO_PARENT;
            } else if (effective==0) {
                outcome=Outcome.PARENT_NOT_EFFECTIVE;
            } else if (active==0) {
                outcome=Outcome.PARENT_INACTIVE;
            } else if (active==1) {
                outcome=Outcome.PASS;
            } else {
                outcome=Outcome.AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS;
            }

            output.add(new Evaluation(
                o,key,physical,effective,active,outcome));
        }

        return List.copyOf(output);
    }

    static Map<Outcome,Integer> countOutcomes(
        List<Evaluation> evaluated
    ) {
        Map<Outcome,Integer> counts =
            new EnumMap<>(Outcome.class);

        for (Outcome outcome : Outcome.values()) {
            counts.put(outcome,0);
        }

        for (Evaluation e : evaluated) {
            counts.merge(e.outcome(),1,Integer::sum);
        }

        return counts;
    }

    static void require(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+" expected="+expected+
                " actual="+actual);
        }
    }

    static void requireOutcome(
        Map<String,Evaluation> byId,
        String id,Outcome expected
    ) {
        Evaluation actual=byId.get(id);
        if (actual==null || actual.outcome()!=expected) {
            throw new AssertionError(
                "Wrong outcome for "+id+": "+actual);
        }
    }

    static String pct(int numerator,int denominator) {
        if (denominator==0) return "N/A";

        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            )
            .toPlainString()+"%";
    }


    public static void main(String[] args) {
        List<Order> source=orders();
        List<CustomerVersion> reference=parents();
        Map<String,ReferenceHealth> ready=closedReferences();

        List<Evaluation> results=
            classify(source,reference,ready);
        Map<Outcome,Integer> counts=countOutcomes(results);

        Map<String,Evaluation> byId=new LinkedHashMap<>();

        int populated=0;
        for (Evaluation e : results) {
            if (e.normalizedCustomerId()!=null) {
                populated++;
            }
            if (byId.putIfAbsent(
                e.order().orderId(),e)!=null) {
                throw new IllegalStateException(
                    "Duplicate Order in fixture");
            }
        }

        int pass=counts.get(Outcome.PASS);
        int orphan=counts.get(Outcome.ORPHAN_NO_PARENT);
        int missing=counts.get(Outcome.MISSING_CHILD_KEY);
        int ineffective=counts.get(
            Outcome.PARENT_NOT_EFFECTIVE);
        int inactive=counts.get(Outcome.PARENT_INACTIVE);
        int ambiguous=counts.get(
            Outcome.AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS);
        int unknown=counts.get(
            Outcome.UNKNOWN_REFERENCE_NOT_READY);
        int noActive=orphan+ineffective+inactive;

        require(source.size(),19,"source rows");
        require(reference.size(),13,"physical MDM rows");
        require(results.size(),17,"eligible orders");
        require(populated,15,"nonblank child keys");
        require(pass,8,"PASS");
        require(orphan,3,"strict orphan");
        require(missing,2,"missing child key");
        require(ineffective,2,"not effective");
        require(inactive,1,"inactive");
        require(ambiguous,1,"multiple active parents");
        require(unknown,0,"unknown reference");
        require(noActive,6,"no active parent");
        require(
            pass+orphan+missing+ineffective
              +inactive+ambiguous+unknown,
            results.size(),"classification conservation");

        requireOutcome(
            byId,"O003",Outcome.ORPHAN_NO_PARENT);
        requireOutcome(
            byId,"O004",Outcome.MISSING_CHILD_KEY);
        requireOutcome(
            byId,"O005",Outcome.MISSING_CHILD_KEY);
        requireOutcome(
            byId,"O006",Outcome.PARENT_NOT_EFFECTIVE);
        requireOutcome(
            byId,"O007",Outcome.PARENT_NOT_EFFECTIVE);
        requireOutcome(
            byId,"O008",Outcome.PASS);
        requireOutcome(
            byId,"O009",Outcome.PARENT_INACTIVE);
        requireOutcome(
            byId,"O010",
            Outcome.AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS);
        requireOutcome(
            byId,"O014",Outcome.ORPHAN_NO_PARENT);
        requireOutcome(
            byId,"O015",Outcome.PASS);
        requireOutcome(
            byId,"O017",Outcome.ORPHAN_NO_PARENT);

        require(
            byId.get("O008").physicalParents(),2,
            "O008 SCD2 physical rows");
        require(
            byId.get("O008").activeParents(),1,
            "O008 effective active row");
        require(
            byId.get("O007").effectiveParents(),0,
            "O007 gap at 2026-12-06");
        require(
            byId.get("O010").activeParents(),2,
            "O010 overlapping active refs");
        require(
            byId.get("O014").physicalParents(),0,
            "O014 no parent in T1");

        if (byId.containsKey("O018")
            || byId.containsKey("O019")) {
            throw new AssertionError(
                "Out-of-scope orders leaked");
        }

        System.out.printf(Locale.ROOT,
            "orders_all=%d parents=%d eligible=%d "+
            "populated=%d missing_child=%d%n",
            source.size(),reference.size(),
            results.size(),populated,missing);

        System.out.printf(Locale.ROOT,
            "PASS=%d ORPHAN_NO_PARENT=%d "+
            "PARENT_NOT_EFFECTIVE=%d PARENT_INACTIVE=%d "+
            "AMBIGUOUS=%d UNKNOWN=%d%n",
            pass,orphan,ineffective,inactive,
            ambiguous,unknown);

        System.out.printf(Locale.ROOT,
            "key_presence=%d/%d=%s "+
            "strict_orphan=%d/%d=%s "+
            "no_active=%d/%d=%s%n",
            populated,results.size(),
            pct(populated,results.size()),
            orphan,populated,pct(orphan,populated),
            noActive,populated,pct(noActive,populated));

        System.out.printf(Locale.ROOT,
            "unique_active_populated=%d/%d=%s "+
            "verified_across_eligible=%d/%d=%s%n",
            pass,populated,pct(pass,populated),
            pass,results.size(),pct(pass,results.size()));

        // Source T1 becomes incomplete: do not infer
        // orphan, PASS or ambiguous from partial master.
        Map<String,ReferenceHealth> notReady=
            new HashMap<>(ready);
        notReady.put(
            "T1",new ReferenceHealth("T1",true,false));

        List<Evaluation> uncertain=
            classify(source,reference,notReady);
        Map<Outcome,Integer> afterOutage=
            countOutcomes(uncertain);

        require(
            afterOutage.get(
                Outcome.UNKNOWN_REFERENCE_NOT_READY),
            12,"T1 nonblank keys become UNKNOWN");
        require(
            afterOutage.get(
                Outcome.MISSING_CHILD_KEY),
            2,"child completeness remains visible");
        require(
            afterOutage.get(Outcome.PASS),
            2,"T2 pass unaffected");
        require(
            afterOutage.get(Outcome.ORPHAN_NO_PARENT),
            1,"T2 orphan unaffected");
    }
}
~~~

### 20.2. Expected Output from Java

~~~text
orders_all=19 parents=13 eligible=17 populated=15 missing_child=2
PASS=8 ORPHAN_NO_PARENT=3 PARENT_NOT_EFFECTIVE=2 PARENT_INACTIVE=1 AMBIGUOUS=1 UNKNOWN=0
key_presence=15/17=88.24% strict_orphan=3/15=20.00% no_active=6/15=40.00%
unique_active_populated=8/15=53.33% verified_across_eligible=8/17=47.06%
~~~

The final assertions produce no console output when they PASS; they prove the fixture's policy logic **under a simulated incomplete T1 reference**: T1's 12 nonblank Orders become UNKNOWN, T1's two missing child keys remain visible, and T2's two PASSes and one orphan stay unchanged.

### 20.3. Logic Comparison with SQL and Production Limits

- `List<Order>` and `List<CustomerVersion>` simulate source snapshots; the program **does not access a real MDM** and does not verify `CLOSED` status from a real publisher.
- `String.trim()` (Java) and `btrim()` (PostgreSQL) **are not completely equivalent across all Unicode whitespace**. The fixture uses ASCII spaces only; production must pick a shared normalization policy and add golden Unicode tests.
- `LocalDate` represents business dates with valid interval **[from,to)**, not `Instant` timestamps; intraday events require an as-of timestamp and timezone policy.
- The SQL query uses a primary key on order identity; the Java demo keys a map by `orderId` because the 19 IDs happen to be unique across tenants. Production must key by **(tenant,orderId,version)** to prevent ID collisions across tenants.
- `REFERENCE_SNAPSHOT` is pinned rather than defaulting to the latest record to inflate PASS KPIs.
- `activeParents>1` is classified as a conflict rather than selecting one parent.
- Rates use explicit denominators and never mix physical parent rows into affected Order counts.
- Java serves as an **independent algorithmic illustration**, not an integration test suite running against PostgreSQL; the queries and code were not executed during the STEP 4 authoring step.

## 21. Parity Checks Between the Two Technologies

In a real deployment, run both SQL and Java on the **same immutable source/reference snapshots and rule policy**, then compare:

| Check | PostgreSQL | Java 17 | PASS Criterion |
|---|---|---|---|
| Eligible child keys | `dq_orphan_scope` | `classify` filters | Same 17 logical orders |
| Raw child key normalization | `NULLIF(btrim(...),'')` | `normalized(...)` | Same NULL/blank outcomes |
| Parent authority scope | Snapshot+tenant join | Matching snapshot+tenant | Same candidate set |
| Temporal interval | `valid_from≤date<valid_to` | `effectiveAt` | Same intervals |
| ACTIVE status | `status='ACTIVE'` | `activeAt` | Same semantics |
| Number of parents | LATERAL counts | Count loop | Same 0/1/2 |
| Outcome taxonomy | CASE in view | Outcome enum | Same classification |
| Metrics | COUNT FILTER | EnumMap counters | Same numerators/denominators |
| Reference health | Control rows | ReferenceHealth | UNKNOWN when incomplete |
| Cross-tenant collision | O014 T1/C009 | O014 assert physical=0 | No false PASS |
| Duplicate SCD2 | O010 active=2 | O010 assert active=2 | Conflict not hidden |

Do not compare only a single final percentage. Two implementations can both return **8/17** due to **offsetting mismatches** across different Orders. Compare **key sets, reason codes, parent candidate counts, versions, source/ref readiness, and evidence**.


## 22. Advanced Cases: Composite Keys, Soft Deletes, and Hierarchical Data

Real-world cases are more complex than one `orders.customer_id` linking to one `customers` table. You must establish the **exact grain of each relationship** before applying an anti-join.

### 22.1. Composite Keys with Multiple Required Attributes

An `order_line` may reference Product via `(tenant_id,catalog_id,product_code)`. Omitting `catalog_id` allows an identical SKU in a different catalog to create a false PASS.

~~~sql
-- Hypothetical schema, not the fixture TEMP tables.
SELECT
    l.tenant_id,l.order_id,l.line_no,
    l.catalog_id,l.product_code
FROM order_lines AS l
WHERE l.product_code IS NOT NULL
  AND l.catalog_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM product_catalog AS p
      WHERE p.tenant_id=l.tenant_id
        AND p.catalog_id=l.catalog_id
        AND p.product_code=l.product_code
  );
~~~

If `catalog_id IS NULL` or `product_code IS NULL`, raise a separate **missing composite key finding**. Do not treat `NOT EXISTS` on a partially NULL key as proof that the product does not exist.

### 22.2. Soft Deletion and Parent Status

A Customer table may keep a row with `deleted_at` populated rather than physically deleting it. A `NOT EXISTS` checking only the ID will PASS even though the parent is soft-deleted, unless policy adds:

~~~sql
AND p.deleted_at IS NULL
~~~

However, historical orders may exist prior to the Customer's deletion. An **as-of** policy must decide whether current status or deletion applies retroactively. Never add `deleted_at IS NULL` blindly to all historical validations.

### 22.3. Self-Referencing Relationships and Hierarchies

A `category.parent_category_id` can reference the Category table itself. An anti-join finds nodes that have a parent ID with no matching parent row; it does **not** automatically detect:

- A node referencing itself.
- Cycles like A → B → C → A.
- Excessive tree depth.
- Two nodes sharing the same business identity with different physical IDs.
- A node whose parent lives in a different tenant or namespace.

Detecting cycles requires a recursive CTE or graph traversal tracking visited nodes, and cannot be replaced by a simple `NOT EXISTS`.

### 22.4. One Child with Multiple References in JSON/Arrays

An Order may contain multiple `participants[*].customer_id` entries. Once expanded, the grain becomes `(order_id,json_path_or_array_index)`. Counting only `DISTINCT order_id` can hide multiple orphans across different participants; counting every array element as an "invalid order count" inflates the order count.

~~~sql
-- Hypothetical schema.
WITH references AS (
    SELECT
      o.tenant_id,o.order_id,
      member.ordinality AS participant_position,
      NULLIF(
        btrim(member.value->>'customer_id'),''
      ) AS customer_key
    FROM order_payloads AS o
    CROSS JOIN LATERAL jsonb_array_elements(
      o.participants_json
    ) WITH ORDINALITY AS member(value,ordinality)
)
SELECT
    r.tenant_id,r.order_id,
    r.participant_position,r.customer_key
FROM references AS r
WHERE r.customer_key IS NOT NULL
  AND NOT EXISTS (
    SELECT 1 FROM customer_identity AS p
    WHERE p.tenant_id=r.tenant_id
      AND p.customer_id=r.customer_key
  );
~~~

This only illustrates defining **reference-edge grain**; verify JSON type/nulls/missing fields and source schemas before calling JSON functions. An empty array may represent **missing required participants**, rather than producing an orphan edge.

### 22.5. Polymorphic References

A `source_entity_id` may point to Customer or Supplier depending on `source_entity_type`. You must join to the **matching table/namespace for that type**, or union a reference registry where `entity_type` is part of the key. Joining every ID to the Customer table reports false orphans for Suppliers and false PASSes when both entity types happen to share IDs.

### 22.6. Many-to-Many Relationships and Bridge Tables

In `order_product_bridge`, each bridge row is a **link**. Possible defects include:
- Orphan Product with a valid Order.
- Orphan Order with a valid Product.
- Both missing.
- Duplicate bridge row.

Each edge must be checked individually rather than collapsing everything into one `orphan` label. **Affected Orders**, **affected bridge links**, and **count of missing parent keys** are three distinct KPIs.

### 22.7. Do Not Equate Orphans with Real-World Accuracy Errors

A Customer ID with an ACTIVE parent in MDM can still belong to the wrong person because the source order entered the wrong ID. `NOT EXISTS` cannot detect a wrong-person mistake **if the chosen ID exists**. This is a boundary of **referential integrity** checks; accuracy requires independent business authority or evidence.

## 23. Common SQL Pitfalls and Safeguards

| Pitfall | Consequence | Safeguard |
|---|---|---|
| Using `INNER JOIN` to list orphans | Unmatched records disappear | `NOT EXISTS` or anti `LEFT JOIN` |
| `NOT IN` when right-hand side has NULL | Returns UNKNOWN, misses orphans | `NOT EXISTS` or prove RHS non-NULL |
| `customer_id = NULL` | Fails to match NULLs | `IS NULL` and normalized key |
| Merging child NULLs with missing parents | Blames MDM wrongly | Check completeness first |
| Checking format/regex only | `C999` can still lack a parent | Existence + authority |
| Joining Customer without tenant | Cross-tenant false PASS O014 | Composite key join |
| Joining without source/namespace | False parent from another system | Full authority scope |
| Omitting time predicate | PASS even when parent expired/gapped | Valid-time as-of join |
| Using current master for history | Wrong reports/reprocessing | Pin snapshot, as-of, recorded-time |
| Using `LIMIT 1` to resolve SCD2 overlap | Masks conflict O010 | Count eligible refs, steward resolution |
| Using `EXISTS` alone to prove N:1 | Misses 2 ACTIVE rows | Require `COUNT=1` for uniqueness |
| `p.status` in WHERE after LEFT JOIN | Turns outer join into inner/filter | Put match predicates in `ON` |
| Checking `p.nullable_field IS NULL` | Matched rows flagged as orphans | Check `NOT NULL` parent PK |
| `COUNT(*)` after SCD2 LEFT JOIN | 20 rows instead of 17 orders | Count true grain / candidate aggregate |
| `COUNT(*)` parent instead of `COUNT(p.pk)` | Null-extended row gets counted | Count `NOT NULL` PK column |
| Using `DISTINCT` to hide all duplicates | Loses SCD2 conflict evidence | Classify 0/1/many first |
| Mixing missing child key and inactive parent | Routes fix to wrong team | Distinct reason codes |
| Omitting CONFIRMED status scope | DRAFT/CANCELLED skew KPI | Policy applicability |
| Scoring FINAL orphans before MDM closes | False orphans from lag | Snapshot readiness gate |
| Ignoring snapshot version | Non-reproducible results | Pin source/ref versions |
| Comparing 17 orders to 13 physical MDM rows | Mismatched grain | Use consistent denominator |
| Unindexed full-table anti-join | High I/O and timeouts | Index/partition/capacity review |
| Raising timeout instead of fixing wrong JOIN | Still wrong, wastes more load | Semantics first, then performance |
| Sampling 1% and reporting full orphan count | Misstated measurement coverage | Label sampled/estimated |
| Retries creating duplicate findings for same key | Inflated issue counts | Idempotent evaluation key |
| Reporting timed-out queries as PASS | Artificially clean score | UNKNOWN and coverage monitoring |
| Editing raw orders to "erase orphans" | Destroys evidence/audit trail | Versioned corrections |
| Using an authority copied from the same source | Circular accuracy check | Verify reference provenance |
| Logging full Customer PII in findings | Security/privacy exposure | Mask/tokenize, least privilege |
| No owner or action when defects appear | KPI exists while defects linger | Steward/incident SLA |

### 23.1. Two-Layer Verification Principle

For an orphan KPI to be trustworthy, it simultaneously needs:

- **Sound measurement:** accurate anti-join, normalization, predicates, and temporal matching.
- **Sound evidence:** authoritative source/reference snapshots, sufficient coverage, completed rule execution, and no unresolved conflicts.

Only when both layers pass should **certified orphan findings** be published. If either layer fails, report **UNKNOWN, PROVISIONAL, or CHECK_ERROR** with a reason and owner.


## 24. Independent Exercise: Multi-Tenant Order – Customer and SCD2

An `ORDER_EDGE` service has **16 Order rows** in a closed source snapshot, but policy only inspects the **14 CONFIRMED Orders**. Each Order references a Customer via `(tenant_id,customer_id)`. Two tenants `T9` and `T8` have reference master snapshot `REF-20261210` marked **CLOSED/EXHAUSTIVE** for both tenants, unless a question explicitly changes that assumption.

### 24.1. Child Order Set to Analyze

| Order | Tenant | Status | Customer ID | Business date |
|---|---|---|---|---|
| Y01 | T9 | CONFIRMED | A01 | 2026-12-09 |
| Y02 | T9 | CONFIRMED | A99 | 2026-12-09 |
| Y03 | T9 | CONFIRMED | SQL NULL | 2026-12-09 |
| Y04 | T9 | CONFIRMED | three spaces | 2026-12-09 |
| Y05 | T9 | CONFIRMED | A02 | 2026-12-09 |
| Y06 | T9 | CONFIRMED | A03 | 2026-12-09 |
| Y07 | T9 | CONFIRMED | A04 | 2026-12-09 |
| Y08 | T9 | CONFIRMED | A05 | 2026-12-06 |
| Y09 | T9 | CONFIRMED | A05 | 2026-12-09 |
| Y10 | T9 | CONFIRMED | A06 | 2026-12-09 |
| Y11 | T9 | CONFIRMED | A07 | 2026-12-09 |
| Y12 | T9 | CONFIRMED | A08 | 2026-12-09 |
| Y13 | T8 | CONFIRMED | A01 | 2026-12-09 |
| Y14 | T8 | CONFIRMED | A06 | 2026-12-09 |
| Y15 | T9 | DRAFT | A99 | 2026-12-09 |
| Y16 | T8 | CANCELLED | SQL NULL | 2026-12-09 |

### 24.2. Customer Reference Has 11 Physical Versions

| Tenant / Customer | Valid from | Valid to (exclusive) | Status |
|---|---|---|---|
| T9 / A01 | 2026-01-01 | NULL | ACTIVE |
| T9 / A02 | 2026-01-01 | 2026-12-01 | ACTIVE |
| T9 / A03 | 2026-01-01 | NULL | INACTIVE |
| T9 / A04 | 2026-01-01 | 2026-12-31 | ACTIVE |
| T9 / A04 | 2026-12-01 | NULL | ACTIVE |
| T9 / A05 | 2026-01-01 | 2026-12-05 | ACTIVE |
| T9 / A05 | 2026-12-07 | NULL | ACTIVE |
| T9 / A07 | 2026-01-01 | NULL | ACTIVE |
| T9 / A08 | 2026-01-01 | NULL | ACTIVE |
| T8 / A01 | 2026-01-01 | NULL | ACTIVE |
| T8 / A06 | 2026-01-01 | NULL | ACTIVE |

In this exercise, a parent qualifies when it has **matching tenant + customer ID, ACTIVE, valid_from ≤ business_date < valid_to** (or NULL upper bound). Outcome is **PASS** only when there is **exactly one** qualifying parent. Missing child keys and UNKNOWN reference readiness must be classified before declaring a missing parent.

### 24.3. Theory and Metrics Questions

1. How many source Order rows exist? How many Orders are eligible?
2. What are the grains of Order, parent identity, and parent SCD2 physical row?
3. How many Customer reference physical rows exist? How many distinct `(tenant,customer_id)` pairs?
4. How many eligible Orders have a NULL/blank customer key?
5. How many eligible Orders have a nonblank customer key?
6. Using `NOT EXISTS` to check physical parent existence in the right tenant, how many strict orphans exist? List their keys.
7. How many Orders have no ACTIVE parent on their business date? List them.
8. How many Orders have exactly one ACTIVE parent? List them.
9. How many Orders have multiple ACTIVE parents? Specify the ID.
10. How many Orders have a physical parent that is not effective on the business date?
11. How many Orders have an effective parent on the right date that is INACTIVE?
12. How many Orders have a Customer that exists only in another tenant? Specify the case.
13. Explain the difference between Y08 and Y09 even though both reference A05.
14. Why does Y07 not appear in the active-reference anti-join?
15. Why should Y03 and Y04 not be included in the strict orphan rate?
16. Compute child key completeness in the eligible population.
17. Compute strict orphan rate among populated keys.
18. Compute no-ACTIVE-parent rate among populated keys.
19. Compute exactly-one-ACTIVE-parent rate among populated keys.
20. Compute exactly-one-ACTIVE-parent rate across all eligible Orders.
21. Compute ambiguous-parent share among populated Orders.
22. If you left-join the 14 eligible Orders to the 11 physical Customer versions on tenant and ID only, how many joined rows result? Why?
23. How many PASSes occur in T9 and in T8?
24. Why must you not take a simple average of T9's and T8's PASS rates to get the overall rate?
25. If Y15/Y16 were included in the eligible scope, how would the denominator be wrong?
26. If the tenant condition were dropped from the join, how would Y10 be misclassified?
27. If `NOT IN` were used when the RHS contains NULL, what would happen to Y02/A99?
28. Explain when checking `p.pk IS NULL` after a `LEFT JOIN` is safe.
29. If you place `p.status='ACTIVE'` in `WHERE` alongside `p.pk IS NULL`, what goes wrong with the query?
30. If you use `INNER JOIN`, how will orphans and missing keys be reported?

### 24.4. SQL, Operations, and Governance Questions

31. Sketch the SQL for physical orphans using `NOT EXISTS` with composite key and nonblank child check.
32. Write the equivalent SQL using `LEFT JOIN ... IS NULL`.
33. Write SQL filtering Orders that lack an ACTIVE parent on the business date.
34. Write SQL to detect overlapping parent intervals per tenant/ID.
35. Write SQL to count how many valid parents match each child without inflating logical Order counts.
36. Write SQL using `CASE` to separate source missing keys from missing parents.
37. If the T9 reference is marked incomplete, how many Orders become UNKNOWN and how many remain MISSING_CHILD_KEY?
38. When T9 is incomplete, how many PASSes remain in T8? Should a FINAL global orphan rate be published?
39. Explain why using today's master snapshot to check a Dec 6 Order requires valid-time and possibly recorded-time.
40. Propose a policy for handling Y07's overlapping references without using an arbitrary `LIMIT 1`.
41. When Y02/A99 is added by MDM after close, what versions/evidence must be retained to restate KPIs?
42. If the anti-join query is too slow, list at least five optimizations that do not alter semantics.
43. If you only sample 10% of Orders to run the anti-join, may you report "100% references verified"?
44. List at least 12 metadata fields needed in a finding for others to reproduce it.
45. List golden tests guarding against NULL traps, cross-tenant joins, SCD2 overlaps, time-gaps, and incomplete sources.
46. If a physical FK is enabled while a Customer is inactive, does the FK guarantee the active-at-date rule PASSes?
47. Who is responsible for fixing child IDs, parent time/status, and unclosed reference sources?
48. How do you prevent the same orphan from generating duplicate incidents on hourly reprocessing?
49. Does a reference table built with `SELECT DISTINCT customer_id FROM orders` suffice to prove Customer ID **accuracy**?
50. Design a pre-publication checklist for an orphan KPI serving multiple consumers with different business needs.

## 25. Exercise Answers: Quantitative Results

### 25.1. Population, Physical vs. Logical Grain

**Q1.** There are **16** source rows, of which **14** have `status=CONFIRMED` and are therefore eligible. Y15 DRAFT and Y16 CANCELLED are excluded under the example policy.

**Q2.** Order grain is `(tenant_id,order_id)` within a source snapshot. Parent identity grain is `(tenant_id,customer_id)`. Parent physical SCD2 grain is `(snapshot_id,tenant_id,customer_id,valid_from)`; multiple rows may exist for one logical Customer ID.

**Q3.** There are **11 physical rows**; two IDs, T9/A04 and T9/A05, have two versions each. Thus, unique tenant+customer identities = **11−2=9**.

**Q4.** **Two**: Y03 (SQL NULL) and Y04 (three spaces).

**Q5.** **12** nonblank child keys out of 14 eligible.

**Q6.** **Two** strict physical orphans: **Y02/T9/A99** and **Y10/T9/A06** (A06 only exists in T8).

**Q7.** **Five** Orders have no ACTIVE parent as of their business date: **Y02, Y05, Y06, Y08, Y10**. This covers two with no physical parent, one expired, one inactive, and one in a gap.

**Q8.** **Six PASS**: **Y01, Y09, Y11, Y12, Y13, Y14**.

**Q9.** **One** ambiguous: **Y07/T9/A04**, which has two ACTIVE parent rows effective on Dec 9.

**Q10.** **Two**: Y05/A02 expired before Dec 9, and Y08/A05 fell into the Dec 6 gap.

**Q11.** **One**: Y06/A03 has an effective reference whose status is INACTIVE.

**Q12.** **Y10/T9/A06**, because A06 exists only in T8.

**Q13.** Y08's date Dec 6 falls in the gap between the two A05 versions; Y09's date Dec 9 matches the version starting Dec 7, so Y08 is NOT_EFFECTIVE while Y09 PASSes.

**Q14.** An anti-join only finds **0 matches**, whereas Y07 has **2 ACTIVE matches**. Enforcing N:1 requires counting matches and reporting a conflict.

**Q15.** Y03/Y04 have missing child keys; their lookup must not be evaluated as a populated customer key. They belong to **completeness**, not strict physical orphans.

### 25.2. Rates and Cardinality

**Q16.** Key completeness \(12/14\approx\boxed{85.71\%}\).

**Q17.** Strict orphan among populated \(2/12\approx\boxed{16.67\%}\).

**Q18.** No ACTIVE parent among populated \(5/12\approx\boxed{41.67\%}\).

**Q19.** Exactly one ACTIVE reference among populated \(6/12=\boxed{50\%}\).

**Q20.** Exactly one ACTIVE reference across eligible \(6/14\approx\boxed{42.86\%}\). This is not Customer ID completeness; it incorporates referential verification and uniqueness.

**Q21.** Ambiguous among populated \(1/12\approx\boxed{8.33\%}\).

**Q22.** There are **17 physical joined rows** for only 14 eligible Orders: Y07/A04 has two versions adding 1; Y08/A05 and Y09/A05 each match two versions, adding 1 per Order. Never use `COUNT(*)=17` as the Order count.

**Q23.** T9 has **4 PASS** out of 12 eligible (Y01,Y09,Y11,Y12); T8 has **2 PASS** out of 2 eligible (Y13,Y14).

**Q24.** T9 pass across eligible is \(4/12=33.33\%\); T8 is \(2/2=100\%\). The simple average of the two rates is 66.67%, which does not equal the overall rate \(6/14=42.86\%\). You must use the ratio of sums with true denominators.

**Q25.** Including Y15/Y16 inflates the population denominator from 14 to 16 even though policy only checks CONFIRMED, and introduces out-of-scope findings. Eligibility must be defined prior to calculation.

**Q26.** Joining without tenant picks T8's A06 to validate Y10/T9, turning a strict orphan into a **false PASS**.

**Q27.** `NOT IN` with a NULL on the RHS can evaluate to UNKNOWN, causing Y02/A99 **not to be selected** by `WHERE` despite having no match; use `NOT EXISTS` or prove the RHS is non-NULL.

**Q28.** Safe when `p.pk` is guaranteed **NOT NULL** and all predicates defining a parent match reside in `ON`, so NULL can only come from a null-extended unmatched left-join row.

**Q29.** On null-extended rows, `p.status='ACTIVE'` evaluates to UNKNOWN in `WHERE`, dropping all unmatched rows. Place status predicates in `ON` when running status-scoped anti-joins.

**Q30.** `INNER JOIN` only returns matched rows, hiding Y02/Y10 and Y03/Y04 completely while risking row multiplication from SCD2 and corrupting denominators.


## 26. Exercise Answers: SQL and Operational Handling

### 26.1. Sample SQL for Physical and Temporal Orphans

**Q31.** With `eligible_orders` and `customer_ref` as the exercise's hypothetical tables, with `customer_key` already normalized:

~~~sql
SELECT o.tenant_id,o.order_id,o.customer_key
FROM eligible_orders AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM customer_ref AS p
    WHERE p.snapshot_id='REF-20261210'
      AND p.tenant_id=o.tenant_id
      AND p.customer_id=o.customer_key
  );
~~~

Expect two keys: Y02, Y10. Neither ACTIVE status nor valid-time is checked yet; this finds strict physical orphans.

**Q32.** Equivalent using anti `LEFT JOIN`:

~~~sql
SELECT o.tenant_id,o.order_id,o.customer_key
FROM eligible_orders AS o
LEFT JOIN customer_ref AS p
  ON p.snapshot_id='REF-20261210'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key
WHERE o.customer_key IS NOT NULL
  AND p.customer_id IS NULL;
~~~

Assumes `p.customer_id` is `NOT NULL` in the parent table and the `JOIN` uses full composite keys.

**Q33.** Lacking a **valid ACTIVE reference at the business date**:

~~~sql
SELECT o.tenant_id,o.order_id
FROM eligible_orders AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
    SELECT 1 FROM customer_ref AS p
    WHERE p.snapshot_id='REF-20261210'
      AND p.tenant_id=o.tenant_id
      AND p.customer_id=o.customer_key
      AND p.status='ACTIVE'
      AND p.valid_from<=o.business_date
      AND (
        p.valid_to IS NULL
        OR o.business_date<p.valid_to
      )
  );
~~~

Expect five keys: **Y02,Y05,Y06,Y08,Y10**. Y07 does not appear because it has two active parents.

**Q34.** Finding overlapping ACTIVE versions:

~~~sql
SELECT
    a.tenant_id,a.customer_id,
    a.valid_from AS from_a,a.valid_to AS to_a,
    b.valid_from AS from_b,b.valid_to AS to_b
FROM customer_ref AS a
JOIN customer_ref AS b
  ON a.snapshot_id=b.snapshot_id
 AND a.tenant_id=b.tenant_id
 AND a.customer_id=b.customer_id
 AND a.valid_from<b.valid_from
 AND daterange(a.valid_from,a.valid_to,'[)')
     && daterange(b.valid_from,b.valid_to,'[)')
WHERE a.status='ACTIVE'
  AND b.status='ACTIVE';
~~~

Returns one pair of versions for T9/A04. The sample assumes the primary key prevents duplicates with the same `valid_from`; in production, also check same-start duplicates and `recorded_time` if the schema allows them.

**Q35.** Counting candidates per Order without inflating Order counts:

~~~sql
SELECT o.tenant_id,o.order_id,
       candidates.active_count
FROM eligible_orders AS o
LEFT JOIN LATERAL (
  SELECT COUNT(*) AS active_count
  FROM customer_ref AS p
  WHERE p.snapshot_id='REF-20261210'
    AND p.tenant_id=o.tenant_id
    AND p.customer_id=o.customer_key
    AND p.status='ACTIVE'
    AND p.valid_from<=o.business_date
    AND (
      p.valid_to IS NULL
      OR o.business_date<p.valid_to
    )
) AS candidates ON TRUE;
~~~

`COUNT(*)` inside the `LATERAL` aggregate counts matching parent rows, returning one summary per Order; `Y07 active_count=2`. To evaluate the full reference rule, exclude/separate Orders with missing child keys and verify reference snapshot readiness.

**Q36.** A short classification step (not yet including time/active):

~~~sql
SELECT o.tenant_id,o.order_id,
  CASE
    WHEN o.customer_key IS NULL
      THEN 'MISSING_CHILD_KEY'
    WHEN c.is_closed IS DISTINCT FROM TRUE
      OR c.is_exhaustive IS DISTINCT FROM TRUE
      THEN 'UNKNOWN_REFERENCE_NOT_READY'
    WHEN NOT EXISTS (
      SELECT 1
      FROM customer_ref AS p
      WHERE p.snapshot_id='REF-20261210'
        AND p.tenant_id=o.tenant_id
        AND p.customer_id=o.customer_key
    )
      THEN 'ORPHAN_NO_PARENT'
    ELSE 'HAS_PHYSICAL_PARENT_CHECK_TIME_STATUS'
  END AS preliminary_outcome
FROM eligible_orders AS o
LEFT JOIN ref_control AS c
  ON c.snapshot_id='REF-20261210'
 AND c.tenant_id=o.tenant_id;
~~~

To evaluate the full **N:1 ACTIVE-as-of** rule, continue by counting effective/active candidates like `dq_orphan_classified` in the main lesson. Do not treat `HAS_PHYSICAL_PARENT_CHECK_TIME_STATUS` as PASS.

### 26.2. Snapshots, Validity, and Data Governance

**Q37.** T9 has 12 eligible Orders; two (Y03/Y04) have missing keys, and **10 T9 Orders with nonblank keys become UNKNOWN_REFERENCE_NOT_READY** when T9 MDM is incomplete. Missing keys are child-data defects and remain detectable.

**Q38.** T8 still has **2 PASS**. Do not publish a FINAL global reference KPI because 10 T9 Orders are unverified, even though T8 has full evidence; you may publish a T8-specific metric with explicit scope, while the overall metric stays UNKNOWN/PROVISIONAL/HOLD per policy.

**Q39.** Y08's valid time is Dec 6; the Dec 10 master contains an A05 version active from Dec 7 that was **not valid on Dec 6**. Beyond valid time, reproducing historical decisions also requires the snapshot/recorded time known when the prior report was published.

**Q40.** Y07/A04 has two overlapping active versions; the Data Steward/MDM owner must investigate source and policy, verify the intended effective intervals, and fix via an approved versioned correction. Until resolved, report **AMBIGUOUS_PARENT**—do not pick a newer row with `ORDER BY ... LIMIT 1`.

**Q41.** When A99 is added after source-close, store old/new **reference snapshots, customer valid-time, recorded-time, source order snapshot, rule policy version, original finding/evaluation ID, new evaluation generation, correction/approval ID, and publication/restatement version**. Y02 can re-evaluate to PASS if authority confirms A99 existed in the right tenant and as-of date; never silently overwrite historical KPIs.

**Q42.** Optimizations include: (1) indexes on snapshot/tenant/customer; (2) partition pruning by tenant/date; (3) projecting only join keys; (4) avoiding casts/functions on indexed parent columns; (5) precomputing normalized child keys per policy; (6) incremental changed-key checks; (7) inspecting `EXPLAIN`/row cardinality; (8) throttling concurrency and temp spills; (9) batching workloads; (10) updating source/reference statistics. **Never drop tenant or as-of predicates for speed**.

**Q43.** No. Sampling 10% checks only a 10% sample and must document sample frame, sample size, selection method, uncertainty/estimator, and an **estimated** label. Critical FK checks may demand the full population; you cannot change the semantics while still claiming 100% certified.

**Q44.** At minimum: `run_id, rule_id, rule_policy_version, tenant_id, order_id, business_date, source_snapshot_id, raw_customer_id, normalized_customer_key, reference_snapshot_id, reference_authority_id, reference_health, physical_candidate_count, active_candidate_count, outcome, reason_code, evaluated_at, SQL_build_id, owner, correction_version`.

**Q45.** Golden tests: right-side NULL makes `NOT IN` UNKNOWN; child NULL/blank must be missing key; Y10 cross-tenant must be orphan; Y07 active overlap must be ambiguous; Y08 gap not effective while Y09 PASSes; Y06 inactive; T9 incomplete → UNKNOWN; Y15/Y16 ineligible; `NOT EXISTS` and anti `LEFT JOIN` yield the exact same keys; joined-row count not used as denominator.

**Q46.** No. A physical FK only verifies parent key existence in the referenced table; it does not enforce `status='ACTIVE'`, temporal intervals, or closed source/reference snapshots.

**Q47.** The producer/source Order owner fixes missing/wrong child IDs; the MDM/reference owner fixes identity mapping, valid-time/status, and overlapping versions; the MDM publication/platform owner fixes unclosed snapshots; the business data owner/steward approves semantics and exceptions; the DQ owner tracks evaluations, metrics, and revalidation.

**Q48.** Use a stable issue identity on `(rule_type,tenant,order_key,source_version,reference_scope)` with lifecycle OPEN/RESOLVED/REOPENED, deduplicated notifications, linked attempts/runs, and retention. When snapshots or policies change and a genuinely new issue arises, create a new generation linked by lineage rather than spawning duplicate tickets every hour.

**Q49.** No. A Customer ID list generated via `DISTINCT` from `orders` itself only proves self-referential consistency—it does not verify that IDs exist in an independent authority or belong to the true customers. You must verify reference provenance, domain, and validation authority.

**Q50.** Pre-publish checklist: define scope/eligible statuses; verify source manifest and closed reference; pin business as-of/valid-time; normalize null/blank; join full tenant/namespace; separate missing child, strict orphan, expired/inactive, ambiguous; preserve 0/1/many counts; verify query completion; parity-test SQL/Java golden keys; store metric numerator/denominator; assess consumer-specific severity; assign owner/action/SLA; enable correction/restate; protect PII; notify downstream consumers of rule/authority changes.

### 26.3. Extension Exercise: How Results Change When Assumptions Change

- **Y10 moved to tenant T8:** Can PASS if source/authority permits fixing the tenant and an approved source snapshot/correction is issued; never alter tenant merely to evade orphans.
- **Y08's business date changes from Dec 6 to Dec 9:** A05 has a valid ACTIVE row on Dec 9; NOT_EFFECTIVE → PASS in a new input version.
- **Y07 is adjusted by MDM so the two intervals no longer overlap on Dec 9:** If exactly one ACTIVE row remains, conflict → PASS after the approved correction.
- **Y02 is set to NULL instead of A99:** Strict orphan drops 2→1, missing child rises 2→3, out of 14 eligible; the orphan-among-populated KPI also shifts denominator 12→11. Never compare rate shifts without reporting both numerator and denominator.
- **T9 reference is not yet closed:** All 10 Orders with populated keys become UNKNOWN; T9's 2 strict orphans must no longer be reported as FINAL.
- **T9/A06 master row is added but not yet effective on Dec 9:** Y10 ceases to be a strict physical orphan yet can still be NOT_EFFECTIVE; parent existence and active-at-date are distinct rules.

Every change must record **input/reference snapshots, policy, correction reason, expected affected keys, and re-evaluation outcome**. Never keep historical KPIs static while erasing methodological changes.


## 27. SQL Orphan Detection Implementation Checklist

### 27.1. Pre-Run Context and Source Checks

- [ ] Confirm the exact **parent–child relationship** and meaning of Customer/Order in the business domain.
- [ ] Identify the **data owner** for source Orders and the authority owner for MDM.
- [ ] Lock the **entity grain** for child, logical parent, and physical SCD2 versions.
- [ ] Include all applicable reference key components: **tenant, namespace, source/type, business key**.
- [ ] Define which statuses/events/tenants are in rule scope; do not include DRAFT/CANCELLED in the denominator unless contracted.
- [ ] Ensure source manifest and reference snapshot carry trustworthy **ID, watermark, and close/completeness** signals.
- [ ] Verify source and reference have valid-time coverage supporting backfills and corrections.
- [ ] Route incomplete reference state to **UNKNOWN**, never treating missing rows as definitive orphans.
- [ ] Establish an explicit normalization policy: NULL, blank, spaces, Unicode, case, encoding, and leading zeros.
- [ ] Use independent evidence sources whenever the goal is **accuracy** rather than just referential consistency.
- [ ] Define business date/as-of, exclusive `valid_to`, and recorded-time rules where needed.
- [ ] Record rule/catalog version, owner, severity, expected run window, and SLO.

### 27.2. Anti-Join SQL Logic Checks

- [ ] Use `NOT EXISTS`/`LEFT JOIN ... IS NULL` with complete relationship predicates.
- [ ] For anti `LEFT JOIN`, ensure the parent column tested with `IS NULL` is guaranteed **NOT NULL** on a match.
- [ ] Place status/as-of predicates inside **`ON`** when finding rows lacking a qualifying parent.
- [ ] Avoid `NOT IN` unless the RHS is proven NULL-free or three-valued logic is explicitly handled.
- [ ] Separate `MISSING_CHILD_KEY` before concluding `ORPHAN_NO_PARENT`.
- [ ] Separate physical existence from active/effective-time matching.
- [ ] Count eligible ACTIVE parents to distinguish `0/1/many`; do not let multiple matches auto-PASS.
- [ ] Never use `LIMIT 1` to hide SCD2 ambiguity.
- [ ] Never use `COUNT(*)` on a raw physical `JOIN` as the child denominator.
- [ ] Detect reference overlaps and gaps if the business rule requires continuous coverage.
- [ ] Check for cross-tenant false matches and wrong-reference-source false matches.
- [ ] Verify parent soft-delete/inactive semantics against historical business rules.
- [ ] For composite keys containing NULL, keep a separate completeness finding.
- [ ] For JSON arrays/bridge tables, distinguish **reference-edge grain** from affected-entity grain.
- [ ] Verify `NOT EXISTS` and `LEFT` anti-join return the exact same logical key set on golden fixtures.
- [ ] Maintain regression tests for NULL, blank, wrong tenant, expired, inactive, conflict, missing reference, and outdated snapshot.

### 27.3. Checks for Running at Scale

- [ ] Align indexes and statistics with actual join/filter predicates; avoid adding duplicate PK indexes.
- [ ] Inspect `EXPLAIN` before large runs; do not run `EXPLAIN ANALYZE` on production without authorization.
- [ ] Avoid arbitrary casts or functions on indexed parent keys.
- [ ] Restrict partitions/sources/windows via manifests while preserving the full eligible population.
- [ ] Evaluate partition skew, high-cardinality keys, and SCD2 fan-out.
- [ ] Enforce concurrency caps, bounded queues, DB connection pools, and reasonable statement timeouts.
- [ ] Monitor CPU/I/O/temp spills, lock waits, and P95/P99 query latency.
- [ ] Never convert `TIMEOUT`/`RESOURCE_EXHAUSTED` into data PASS or orphan FAIL.
- [ ] Ensure incremental CDC/key-change processing has a completeness/replay policy without silently skipping unchecked records.
- [ ] Use sampling only when the metric contract explicitly allows estimated results; never label sampled results exact/full.
- [ ] Apply privacy guards: never expose Customer PII or raw identifiers in public logs or unrestricted alerts.

### 27.4. Publishing KPIs and Managing Findings

- [ ] Include **metric ID, definition version, numerator/denominator, snapshot, and business window** on dashboards.
- [ ] Distinguish **child key presence**, **strict orphan**, **no active parent**, and **unique active parent** rates.
- [ ] Report **UNKNOWN/NOT_EVALUATED/CHECK_ERROR** counts and required-rule coverage.
- [ ] Break down cohorts by tenant/source/status/time so aggregates do not hide localized failures.
- [ ] Count each logical order once in affected order counts.
- [ ] Retain candidate reference rows as evidence without inflating finding counts.
- [ ] Assign incident owner, severity, remediation action, due date, and closure criteria per issue type.
- [ ] Enforce HOLD/PROVISIONAL/QUARANTINE or approved-exception policies aligned with risk.
- [ ] Keep corrections and replays versioned, idempotent, and linked to evaluation history.
- [ ] Require approval and consumer notices for restatements when published KPIs change.
- [ ] Review authoritative sources and data contracts when legacy rules no longer fit.
- [ ] Alert when reference snapshots miss partitions or evaluation engines fail to run.
- [ ] Run SQL/Java parity tests comparing **every affected key and reason**, not just aggregate rates.
- [ ] Ensure every finding is traceable to source key/snapshot, reference authority, and SQL/rule version.

### 27.5. Five Questions Before Concluding "Orphan"

1. **Is the child key present and in the right format/namespace**, or is it NULL/blank?
2. **Did we query the right authoritative source** for the tenant/source/key and snapshot?
3. **Is the authoritative source closed and exhaustive** enough to conclude "row absent"?
4. **Did we account for business date, status, and ACTIVE version count**, or only physical row existence?
5. **Did the query complete without multiplying JOIN rows, and was full evidence stored** for reproducibility?

Only when all five questions are clearly answered can an `ORPHAN_NO_PARENT` or `PARENT_NOT_EFFECTIVE` finding be interpreted and routed to the right owner.

## 28. Summary: Anti-Join Is the Technique, Proper Classification Is Quality

1. **`NOT EXISTS`** directly expresses "no parent satisfies the predicate," detecting orphans without multiplying child rows.
2. **`LEFT JOIN ... p.pk IS NULL`** yields equivalent results if matching predicates sit in `ON` and the NULL-checked parent column is guaranteed `NOT NULL` on a match.
3. **`INNER JOIN`** returns only matched records; never use it to list orphans because the very records you seek are dropped.
4. **`NOT IN` and `NULL`** produce UNKNOWN under three-valued logic, causing orphans to be skipped.
5. **NULL/blank child keys are missing child keys**, not proof that the Customer truly does not exist.
6. **Tenant, identity namespace, source, and business key** are essential parts of the relationship. Omitting tenant turns O014/T1/C009 into a false PASS because C009 exists in T2.
7. **Time validity and status** determine whether a parent qualifies on the business date. O006 expired, O007 fell in a gap, O009 is inactive—none are synonymous with strict physical orphans.
8. **`EXISTS` confirms at least one match, not exactly one match**. O010 has two overlapping ACTIVE parent rows and must raise a conflict.
9. **Physical SCD2 joins can inflate Order counts**: the main dataset has 17 eligible Orders yet produces 20 joined rows when matching by key without date bounds.
10. In the main fixture, there are **8 PASS, 3 strict orphans, 2 missing child keys, 2 parent not effective, 1 inactive, and 1 ambiguous**, summing to exactly **17**.
11. Among the 15 Orders with nonblank keys, **3/15=20% are strict orphans**, **6/15=40% lack an ACTIVE parent**, and **8/15=53.33% have exactly one ACTIVE parent**.
12. **8/17=47.06%** is the verified-reference rate across all eligible Orders, not customer key completeness. Key completeness is **15/17=88.24%**.
13. When MDM is not **CLOSED/EXHAUSTIVE**, a missing row is not proof of an orphan; report **UNKNOWN_REFERENCE_NOT_READY** for the affected scope.
14. **Source-of-truth/referential integrity alone does not prove business accuracy**. An existing ID can still be assigned to the wrong person.
15. PostgreSQL `NOT EXISTS`, anti `LEFT JOIN`, `LATERAL` counts, temporal self-joins, and golden assertions uncover missing parents alongside other defects.
16. **Java 17** can replicate predicates and counters for parity checking, while production must share snapshots, normalization, recorded/valid time, and governance policies.
17. **Foreign keys** are useful preventive guards when relationships live in one database with unique keys; with SCD2, multi-source data, or async CDC, DQ audits remain essential.
18. **Optimize via indexes, partitioning, incremental runs, and profiling**—never speed up queries by dropping tenant/as-of filters or shrinking scope silently.
19. When orphans are fixed, use **versioned corrections + idempotent re-evaluation + audit trails**; never alter raw data or historical KPIs silently.
20. A trustworthy **DATA_QUALITY** system both detects broken relationships accurately and explains **why, in what scope, against which source and point in time, who fixes it, and what evidence confirms closure**.

**The most critical question:** *"Did an order fail to join to a customer because the parent record is genuinely missing, because the child lacks a key, because of a wrong tenant, because the master is not yet synced, because the parent expired, or because conflicting versions exist?"* Answering that through SQL, source/reference snapshots, rule policies, and an evidence ledger is what turns **`NOT EXISTS` and joins** into an **auditable and actionable data quality evaluation process**.
