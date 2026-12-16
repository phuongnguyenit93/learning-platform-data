# Checking Primary Keys, Foreign Keys, and Referential Relationships

## Lesson Objectives

In the **DATA_QUALITY** module, **referential integrity** ensures that data across tables, sources, and processing steps can join together according to **well-defined keys and business relationships**. An order with a properly typed `customer_id` can still reference a nonexistent customer; a customer key existing in another tenant is not a valid link; and a `JOIN` that executes successfully does not prove that the relationship is valid for the effective time.

This lesson belongs to the **Referential Integrity** chapter, on the topic **"Checking Primary Keys, Foreign Keys, and Referential Relationships"**. The content combines **data profiling**, rule and metric definition, defective record detection, quarantine/replay, and pipeline monitoring using **PostgreSQL SQL and Java 17+**. Referential integrity is closely tied to the six quality dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—but cannot replace each individual dimension.

After this lesson, learners will be able to:

1. Distinguish **primary keys (PK)**, **candidate/unique keys**, **foreign keys (FK)**, **composite keys**, and **business reference keys**.
2. Check for missing keys, duplicate parent keys, **orphan** child records, null foreign keys, and out-of-scope references.
3. Use `LEFT JOIN`, `NOT EXISTS`, profiling, and metrics to detect unverified relationships without dropping rows.
4. Design `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` constraints along with update/delete policies in PostgreSQL.
5. Reconcile relationships **by snapshot and effective time** in warehouses, CDC pipelines, and historical dimensions.
6. Make **PASS / HOLD / BLOCK** decisions, isolate errors, remediate, and replay with evidence.

## 1. What Questions Does Referential Integrity Answer?

Consider a sales system consisting of a customers table and an orders table. A valid relationship can be stated as:

> Every paid order must carry a unique `order_id` and reference **exactly one** existing customer in the **same tenant**, under the accepted data version.

The phrase "**exactly one**" is critical: if the customer key references **zero rows**, it is an **orphan**; if it references **two parent rows**, the child record is **ambiguous** and a JOIN can double-count revenue.

| Component | Example | Role |
| --- | --- | --- |
| **Child PK** | `orders.order_id` | Each order at the "one current order" grain may have only one row. |
| **Parent PK / unique key** | `(customers.tenant_id, customers.customer_code)` | Each tenant has exactly one customer with that code at a given snapshot. |
| **Child FK** | `(orders.tenant_id, orders.customer_code)` | Links the order to the right customer of the same tenant. |
| **Referential relationship** | Order → customer | Business rule on existence, cardinality, and relationship scope. |
| **Technical key** | `customer_row_id` | Distinguishes storage rows; does not automatically guarantee a unique business key. |

In some domains, relationships are not 1:N:

- **One-to-one (1:1):** one identity profile tied to one verified account.
- **One-to-many (1:N):** one customer has many orders.
- **Many-to-many (N:M):** products belong to many campaigns, requiring a separate bridge table with a clear grain.
- **Self-referencing relationship:** an employee manages other employees; requires cycle-prevention rules if the business requires a hierarchy tree.
- **Temporal relationship:** a customer code is reassigned or changes owner; the JOIN must match the right **effective interval**.

**A JOIN returning results does not by itself prove that the relationship is valid.** For example, mistakenly joining code `C101` in tenant A with `C101` in tenant B can still return a format-valid customer, yet the wrong entity.

### 1.1. Distinguishing Keys Across Layers

- **Natural/business key:** a meaningful code from the source, which may need `source_system`, `tenant_id`, and an effective interval to become unique.
- **Surrogate key:** a technical ID of a dimension row, which can differ across snapshots or SCD2 versions.
- **Event ID:** the key of an event; retrying the same event ID must not turn into two business changes.
- **Stable entity ID:** an ID issued by an authoritative registry to track the same entity when business keys change.

If a raw table stores **one row per CDC event**, having multiple rows with the same `order_id` is normal; in that case, the actual PK must be `event_id` or `(order_id, version)`. Do not put `UNIQUE(order_id)` on raw CDC and then label every update as a duplicate.

## 2. A Reference Contract Must Fully Define Scope

Before writing queries, describe a **reference contract**:

| Attribute | Question to Answer |
| --- | --- |
| `child_dataset / parent_dataset` | Which table references which table? What is the authoritative source? |
| `child_grain / parent_grain` | Does each child/parent row represent an entity, a version, or an event? |
| `primary_key` | Which key must be unique and non-null? |
| `foreign_key` | Do one or multiple columns of the child form the reference? |
| `namespace` | Must tenant, source, or country be included to avoid code collisions? |
| `null_policy` | Is the FK mandatory across all business statuses? |
| `expected_cardinality` | Must a child have exactly one parent, zero when optional, or many parents via a bridge? |
| `effective_time / snapshot` | **At what point in time** must the relationship exist? |
| `late_arrival_grace` | Is waiting for a late-arriving parent allowed, and for how long at most? |
| `delete / update_policy` | Soft delete, restrict delete, cascade, or preserve historical reference? |
| `rule_version / owner` | Who is responsible for the rule, evidence, and exception approval? |

For example: `customer_code` is a business key **unique only within a single tenant**. Therefore, the order's FK is not `customer_code` alone, but **`(tenant_id, customer_code)`**. A customer in tenant A cannot serve as the parent for an order in tenant B merely because they share the same code string.

### 2.1. Defining Business-Driven NULL Policies

Three cases must be distinguished:

1. **Mandatory:** a paid order must have a customer code; a null FK is a completeness/validity error on the child.
2. **Optional:** an unauthenticated shopping cart may lack a customer code; `NULL` is allowed within a defined scope.
3. **Unverified:** a customer code is present, but the reference system has not synced yet; do not automatically turn it into `NULL` or fabricate a dummy customer just to pass the check.

In PostgreSQL, for a single-column **nullable** FK, a `NULL` value is **not rejected by the FK**. For a composite FK, the default `MATCH SIMPLE` mode can skip checking if **any FK column is NULL**. `MATCH FULL` requires either **all columns to be NULL** or all to have values and match; however, it still permits the **all-NULL** case if the columns lack `NOT NULL`.

Therefore, when a relationship is mandatory, place **`NOT NULL` on the required columns**, alongside the `FOREIGN KEY` and status-based business rules. Never treat the mere existence of an FK constraint as sufficient to measure missing-key rates.

## 3. Types of Key and Reference Errors

| Illustrative Error Code | Symptom | Related Quality Dimensions |
| --- | --- | --- |
| `MISSING_PK` | Primary key of a row that must be persisted is NULL/empty | Completeness, uniqueness |
| `DUPLICATE_PK` | Two rows share the same key within the same grain/scope | Uniqueness |
| `MISSING_FK` | A mandatory FK field has no value | Completeness, referential integrity |
| `ORPHAN_REFERENCE` | FK is present, but no parent exists in the proper scope/snapshot | Referential integrity, consistency |
| `AMBIGUOUS_PARENT` | One FK matches multiple parent rows when the contract requires exactly one | Parent uniqueness, consistency |
| `WRONG_NAMESPACE` | Code exists in another tenant/source but not in the proper scope | Referential integrity, tenant isolation |
| `OUT_OF_EFFECTIVE_RANGE` | Parent only exists on other dates, not effective at the child's timestamp | Temporal integrity |
| `PENDING_PARENT` | Parent has not arrived yet, but is still within the grace period with evidence | Timeliness, consistency |
| `INVALID_REFERENCE_EVIDENCE` | Parent snapshot is not finalized, catalog is untrusted, or rule did not run | Cannot reach final conclusion |
| `UNEXPECTED_FANOUT` | Child → parent JOIN produces more rows than allowed cardinality | Uniqueness and relationship integrity |

Do not lump all of these errors together as "FK false." Fixing a duplicate parent key differs from backfilling a missing parent record; without granular error codes, operators can easily choose the wrong remediation action.

**Having no child referencing a parent** is not automatically an error: a valid customer may not have placed any orders yet. Checking "every customer must have at least one transaction" is a **separate business cardinality rule**, not the default meaning of an FK.

## 4. Detection with SQL: You Must Keep the Failing Rows

### 4.1. LEFT JOIN and NOT EXISTS

Orphan checks typically start from the child set:

~~~sql
-- Pattern when parent key is already unique and non-null:
SELECT o.order_id, o.customer_code
FROM orders o
LEFT JOIN customers c
  ON c.tenant_id = o.tenant_id
 AND c.customer_code = o.customer_code
WHERE o.customer_code IS NOT NULL
  AND c.customer_code IS NULL;
~~~

Here `LEFT JOIN` preserves unmatched orders. If you use `INNER JOIN` and only count the results, **orphan orders vanish**, misleading dashboards into reporting that all returned records have parents.

With a parent set already verified to be unique, you can use an anti-semi join:

~~~sql
-- Another approach that avoids fanout if parent has duplicates:
SELECT o.order_id, o.tenant_id, o.customer_code
FROM orders o
WHERE o.customer_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers c
      WHERE c.tenant_id = o.tenant_id
        AND c.customer_code = o.customer_code
  );
~~~

`NOT EXISTS` detects **missing parents**, but **does not detect having more than one parent**. Therefore, **parent uniqueness** must still be measured independently. If there is a composite PK/FK, the column list in the JOIN condition must include **the entire key**.

### 4.2. Why Does INNER JOIN Artificially Inflate Monetary Totals?

Suppose an order of 600,000 VND references code C105, but the parent table contains **two rows** for `(tenant=A, customer=C105)`. Joining orders directly to parents produces **two rows**, inflating `SUM(order_amount)` to **1,200,000 VND** if cardinality is uncontrolled.

Do not patch this with an arbitrary `SELECT DISTINCT`: the two parent rows might differ in attributes or represent different valid versions, and `DISTINCT` can mask a mapping bug that needs investigation. Instead, **check the match count for each child row**, and only permit downstream use of children that have **exactly one** parent.

## 5. PostgreSQL Hands-On: Checking Keys and Orphans

The SQL snippets below use **PostgreSQL** syntax and run sequentially in **the same session** because they create temporary tables. The exercise simulates a **staging** area: tables use a row-level technical key so they can **store defective data too**, with business FKs not yet enforced. This is the validation step before loading into curated tables with stricter constraints.

### 5.1. Create the Staging Parent Table

~~~sql
CREATE TEMP TABLE customer_stage (
    customer_row_id bigint PRIMARY KEY,
    tenant_id       text NOT NULL,
    customer_code   text,
    customer_status text NOT NULL
);

INSERT INTO customer_stage
    (customer_row_id, tenant_id, customer_code, customer_status)
VALUES
    (1, 'A', 'C101', 'ACTIVE'),
    (2, 'A', 'C102', 'ACTIVE'),
    (3, 'A', 'C103', 'ACTIVE'),
    (4, 'B', 'C101', 'ACTIVE'),
    (5, 'A', 'C105', 'ACTIVE'),
    (6, 'A', 'C105', 'SUSPENDED'),
    (7, 'A', 'C107', 'ACTIVE'),
    (8, 'A', 'C108', 'ACTIVE');
~~~

There are **8 parent rows**, yet only **7 distinct business keys by `(tenant_id, customer_code)`**, because `A/C105` appears twice. `A/C101` and `B/C101` are **two distinct valid keys**, not a duplicate.

### 5.2. Create 13 Order Receipts

~~~sql
CREATE TEMP TABLE order_stage (
    ingest_row_id bigint PRIMARY KEY,
    order_id      text,
    tenant_id     text NOT NULL,
    customer_code text,
    amount_vnd    numeric(14, 2) NOT NULL,
    business_date date NOT NULL,
    ingested_at   timestamptz NOT NULL
);

INSERT INTO order_stage (
    ingest_row_id, order_id, tenant_id, customer_code,
    amount_vnd, business_date, ingested_at
) VALUES
    (1,  'O001', 'A', 'C101', 100000, '2026-12-09',
     '2026-12-10 00:01+00'),
    (2,  'O002', 'A', 'C102', 200000, '2026-12-09',
     '2026-12-10 00:02+00'),
    (3,  'O003', 'B', 'C101', 300000, '2026-12-09',
     '2026-12-10 00:03+00'),
    (4,  'O004', 'A', 'C999', 400000, '2026-12-09',
     '2026-12-10 00:04+00'),
    (5,  'O005', 'A', NULL,   500000, '2026-12-09',
     '2026-12-10 00:05+00'),
    (6,  'O006', 'A', 'C105', 600000, '2026-12-09',
     '2026-12-10 00:06+00'),
    (7,  'O007', 'A', 'C101', 700000, '2026-12-09',
     '2026-12-10 00:07+00'),
    (8,  'O008', 'A', 'C107', 800000, '2026-12-09',
     '2026-12-10 00:08+00'),
    (9,  'O009', 'A', 'C108', 900000, '2026-12-09',
     '2026-12-10 00:09+00'),
    (10, 'O010', 'A', 'C109',1000000, '2026-12-09',
     '2026-12-10 00:10+00'),
    (11, 'O011', 'A', 'C103',1100000, '2026-12-09',
     '2026-12-10 00:11+00'),
    (12, 'O012', 'B', 'C102',1200000, '2026-12-09',
     '2026-12-10 00:12+00'),
    (13, 'O007', 'A', 'C101', 700000, '2026-12-09',
     '2026-12-10 00:13+00');
~~~

The data has **one duplicate receipt** of O007 with the same business content, while `order_id` remains an order identifier. In real data, if an order has multiple valid change events, do not deduplicate by `order_id` alone: use event ID or version according to the grain.

### 5.3. Profiling Keys Before Joining

~~~sql
-- Parent business key must be unique within each tenant.
SELECT
    tenant_id,
    NULLIF(UPPER(BTRIM(customer_code)), '') AS customer_key,
    COUNT(*) AS parent_rows
FROM customer_stage
GROUP BY tenant_id,
         NULLIF(UPPER(BTRIM(customer_code)), '')
HAVING COUNT(*) > 1
ORDER BY tenant_id, customer_key;

-- Order key must be unique at the "one current order" grain.
SELECT
    order_id,
    COUNT(*) AS received_copies
FROM order_stage
GROUP BY order_id
HAVING COUNT(*) > 1;

SELECT
    COUNT(*) AS raw_order_rows,
    COUNT(DISTINCT NULLIF(BTRIM(order_id), ''))
        AS distinct_nonempty_order_ids,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(order_id), '') IS NULL
    ) AS missing_order_id_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_code), '') IS NULL
    ) AS missing_customer_fk_rows
FROM order_stage;
~~~

Results:

- Parent table: **1 duplicate key group** `A/C105`, with **2 rows**, i.e., **1 excess row** at the parent grain.
- Order table: `O007` has **2 receipts**; total **13 raw rows**, **12 distinct order IDs**, **0 missing order IDs**.
- `O005` has FK `customer_code=NULL`. If relying solely on a nullable database FK, this case can **slip past the constraint** while still violating the paid-order contract.

A standalone `COUNT(DISTINCT customer_code)` query does not reflect tenant namespaces; two tenants can validly use the same code. Also, `COUNT(DISTINCT ...)` ignores NULLs, so a separate missing-key metric is required.

### 5.4. Checking Whether Retries Have the Same Payload

~~~sql
SELECT
    order_id,
    COUNT(*) AS copies,
    COUNT(DISTINCT ROW(
        tenant_id, customer_code, amount_vnd, business_date
    )) AS distinct_business_payloads
FROM order_stage
WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

O007 has **2 copies** and **1 business payload** across the compared fields. This is a retry case that can be deduplicated after confirming the rule: an order only has **one current snapshot in the batch**.

If the same `order_id` has **two different payloads**, you must investigate **key reuse, CDC version, or overwrite bugs**, rather than automatically picking the latest row by `ingested_at` and erasing the evidence.

In this exercise, we pick the earlier-arriving O007 row as the representative after confirming the duplicate payload:

~~~sql
CREATE TEMP VIEW canonical_orders AS
WITH ranked AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (
            PARTITION BY NULLIF(BTRIM(order_id), '')
            ORDER BY ingested_at, ingest_row_id
        ) AS rn
    FROM order_stage o
)
SELECT *
FROM ranked
WHERE NULLIF(BTRIM(order_id), '') IS NULL OR rn = 1;
~~~

With **this fixture**, the view contains **12 canonical orders**. In production, rows missing `order_id` must be **quarantined separately**, never treating all NULLs as the same order; and groups with `distinct_business_payloads > 1` must be held for conflict resolution rather than blindly deduplicated.

### 5.5. Checking Parent Existence and Match Count via Profile

To avoid a JOIN multiplying child rows when a parent is duplicated, we **aggregate parents by key** first:

~~~sql
CREATE TEMP VIEW parent_key_profile AS
SELECT
    tenant_id,
    NULLIF(UPPER(BTRIM(customer_code)), '') AS customer_key,
    COUNT(*) AS parent_matches,
    MIN(customer_row_id) AS representative_row_id
FROM customer_stage
GROUP BY tenant_id,
         NULLIF(UPPER(BTRIM(customer_code)), '');

CREATE TEMP VIEW order_reference_checks AS
SELECT
    o.ingest_row_id,
    o.order_id,
    o.tenant_id,
    o.customer_code,
    o.amount_vnd,
    o.business_date,
    NULLIF(UPPER(BTRIM(o.customer_code)), '') AS customer_key,
    COALESCE(p.parent_matches, 0) AS parent_matches,
    CASE
        WHEN NULLIF(BTRIM(o.order_id), '') IS NULL
            THEN 'MISSING_PK'
        WHEN NULLIF(BTRIM(o.customer_code), '') IS NULL
            THEN 'MISSING_FK'
        WHEN p.parent_matches IS NULL
            THEN 'ORPHAN_REFERENCE'
        WHEN p.parent_matches > 1
            THEN 'AMBIGUOUS_PARENT'
        ELSE 'VALID_REFERENCE'
    END AS reference_status
FROM canonical_orders o
LEFT JOIN parent_key_profile p
  ON p.tenant_id = o.tenant_id
 AND p.customer_key = NULLIF(UPPER(BTRIM(o.customer_code)), '');
~~~

The `representative_row_id` column is only for inspecting a representative record in the **profile**; it **must not be used to assign a parent** when `parent_matches > 1`. Picking `MIN(customer_row_id)` as the "master record" and marking O006 valid would conceal the duplicate parent C105.

### 5.6. Reproducible Classification Results

~~~sql
SELECT
    order_id,
    tenant_id,
    customer_code,
    parent_matches,
    reference_status
FROM order_reference_checks
ORDER BY order_id;

SELECT
    reference_status,
    COUNT(*) AS canonical_orders
FROM order_reference_checks
GROUP BY reference_status
ORDER BY reference_status;
~~~

Expected results:

| Status | Orders | Order IDs |
| --- | ---: | --- |
| **VALID_REFERENCE** | **7** | O001, O002, O003, O007, O008, O009, O011 |
| **ORPHAN_REFERENCE** | **3** | O004, O010, O012 |
| **MISSING_FK** | **1** | O005 |
| **AMBIGUOUS_PARENT** | **1** | O006 |
| **MISSING_PK** | **0** | None in fixture |
| **Total** | **12** | After removing one O007 retry |

Specifically:

- **O004:** `A/C999` does not exist yet.
- **O010:** `A/C109` does not exist yet.
- **O012:** `B/C102` does not exist in tenant B, even though `A/C102` exists. It must not join to A.
- **O005:** lacks a customer code; this is a missing FK, not grouped with orphans that have a key.
- **O006:** has **two** parent records `A/C105`; a valid 1:N relationship cannot be verified until the duplicate is resolved.
- **O003:** `B/C101` correctly references the customer in tenant B; not confused with `A/C101`.

This is a clear example of why **parent, child, and JOIN conditions** must all be checked together. Using `NOT EXISTS` alone misses O006; using `INNER JOIN` alone drops O004/O005/O010/O012 and duplicates O006.

## 6. Measuring Impact and Setting the Denominator

A quality report must distinguish physical rows, business orders, and error types.

~~~sql
WITH summary AS (
    SELECT
        COUNT(*) AS checked_orders,
        COUNT(*) FILTER (
            WHERE reference_status = 'VALID_REFERENCE'
        ) AS valid_references,
        COUNT(*) FILTER (
            WHERE reference_status = 'ORPHAN_REFERENCE'
        ) AS orphans,
        COUNT(*) FILTER (
            WHERE reference_status = 'MISSING_FK'
        ) AS missing_foreign_keys,
        COUNT(*) FILTER (
            WHERE reference_status = 'AMBIGUOUS_PARENT'
        ) AS ambiguous_parent_references
    FROM order_reference_checks
)
SELECT
    *,
    checked_orders - valid_references AS unresolved_references,
    ROUND(
        100.0 * valid_references
              / NULLIF(checked_orders, 0), 2
    ) AS verified_reference_pct,
    ROUND(
        100.0 * orphans
              / NULLIF(checked_orders, 0), 2
    ) AS orphan_pct,
    ROUND(
        100.0 * (checked_orders - valid_references)
              / NULLIF(checked_orders, 0), 2
    ) AS unresolved_pct
FROM summary;
~~~

Results:

| Metric | Value |
| --- | ---: |
| Raw order rows | 13 |
| Duplicate retry rows | 1 |
| **Canonical orders to check** | **12** |
| Correctly verified references | **7** |
| Orphans with FK but no parent | **3** |
| Missing mandatory FK | **1** |
| Multiple parents for one FK | **1** |
| Unresolved references | **5** |
| **verified_reference_pct** | **7/12 ≈ 58.33%** |
| **orphan_pct** | **3/12 = 25%** |
| **unresolved_pct** | **5/12 ≈ 41.67%** |

The verified reference rate here is `7/12`, **not** a claim that "system-wide data is 58.33% accurate." A relationship with a valid parent does not prove the order amount matches source documents or that the entity exists in the real world.

**Zero denominator:** use `NULLIF(checked_orders,0)` to return **NULL/indeterminate** instead of assuming 0 rows equals 100% pass. An empty batch must be reconciled against a manifest/expected count if the source should have produced data.

When aggregating across multiple batches/tenants, only combine **non-overlapping groups at the same grain**. Sum numerators and denominators first before dividing; never take an unweighted average of rates from a 10-order tenant and a 10,000-order tenant.

### 6.1. Never Drop Orphans from Reported Monetary Totals Silently

~~~sql
-- This is NOT a way to assert total batch revenue:
SELECT SUM(o.amount_vnd) AS joined_amount_vnd
FROM canonical_orders o
JOIN customer_stage c
  ON c.tenant_id = o.tenant_id
 AND c.customer_code = o.customer_code;
~~~

This query has two problems: it **drops** orders without parents and **doubles** O006 due to duplicate C105. It must not be used as a trusted revenue total; **dropped rows and fanout** must be measured first. To produce an accepted table, select only `VALID_REFERENCE` orders under verified rules and retain all other orders in the error/quarantine report.

~~~sql
SELECT
    COUNT(*) AS accepted_orders,
    SUM(amount_vnd) AS accepted_amount_vnd
FROM order_reference_checks
WHERE reference_status = 'VALID_REFERENCE';

SELECT
    reference_status,
    COUNT(*) AS affected_orders,
    SUM(amount_vnd) AS affected_amount_vnd
FROM order_reference_checks
WHERE reference_status <> 'VALID_REFERENCE'
GROUP BY reference_status
ORDER BY reference_status;
~~~

In the fixture, **7 orders** passing the reference gate total **4,100,000 VND** (100,000 + 200,000 + 300,000 + 700,000 + 800,000 + 900,000 + 1,100,000). **5 unresolved orders** total **3,700,000 VND**. Do not publish **4.1 million** as full batch revenue if consumers expect all 12 valid orders; explicitly state that it is only the **accepted** portion.

## 7. PK/FK Constraints in PostgreSQL: Protecting Data on Write

Data quality in staging exposes defective records and handles them under control. In the curated layer, use constraints to **prevent new errors from occurring** rather than only detecting them after publication.

### 7.1. Declaring PK and Composite FK with the Proper Namespace

~~~sql
CREATE TEMP TABLE customers_clean (
    tenant_id     text NOT NULL,
    customer_code text NOT NULL,
    full_name     text NOT NULL,
    PRIMARY KEY (tenant_id, customer_code)
);

CREATE TEMP TABLE orders_clean (
    order_id      text PRIMARY KEY,
    tenant_id     text NOT NULL,
    customer_code text NOT NULL,
    amount_vnd    numeric(14, 2) NOT NULL
                  CHECK (amount_vnd > 0),
    CONSTRAINT fk_order_customer
        FOREIGN KEY (tenant_id, customer_code)
        REFERENCES customers_clean (tenant_id, customer_code)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
        DEFERRABLE INITIALLY IMMEDIATE
);

INSERT INTO customers_clean VALUES
    ('A','C101','Customer A-101'),
    ('B','C101','Customer B-101'),
    ('A','C102','Customer A-102');

INSERT INTO orders_clean VALUES
    ('O001','A','C101',100000),
    ('O002','A','C102',200000),
    ('O003','B','C101',300000);

-- If executed, the following row must be rejected because B/C102 does not exist:
-- INSERT INTO orders_clean VALUES ('BAD1','B','C102',10000);
~~~

In this design:

- The customers table PK is a **composite key**, so `A/C101` and `B/C101` coexist.
- The orders table PK allows only one row per `order_id`.
- The FK ensures orders reference **exactly one parent key protected by a PK**.
- `NOT NULL` blocks missing mandatory FKs.
- `RESTRICT` prevents deleting or changing a parent key while dependent orders remain.
- `DEFERRABLE INITIALLY IMMEDIATE` allows controlling check timing in suitable transaction scenarios; by default it checks immediately.

**Do not load staging data into `customers_clean` by arbitrarily picking one of the two C105 rows.** Duplicate parents must be resolved at the authoritative source first, especially since the two rows even have different statuses.

### 7.2. UNIQUE Is Not Automatically a Business Key

`UNIQUE(email)` may fit one product at one point in time, yet emails change, can be shared or reused, and carry personal data concerns. Do not infer that two rows represent the same customer merely because their emails match. If email is unique only within a tenant or time window, the constraint must model the proper scope and validity.

In PostgreSQL, by default a `UNIQUE` constraint can allow multiple `NULL` values depending on its definition; if a business key is mandatory, combine it with **`NOT NULL`**. For historical business keys, a table-wide `UNIQUE` constraint may be too strict; instead use a **non-overlapping effective interval** policy.

### 7.3. Choosing Actions on Parent Delete or Update

| FK Action | Meaning | When to Be Cautious |
| --- | --- | --- |
| `ON DELETE RESTRICT` | Blocks deleting a parent that has dependent children. | Appropriate when order history must not be lost. |
| `ON DELETE NO ACTION` | Detects referential violations; when the constraint is deferrable, checking can be deferred to an appropriate point in the transaction. | Do not confuse with RESTRICT in every scenario. |
| `ON DELETE CASCADE` | Deletes dependent children when the parent is deleted. | Can wipe out transactions, documents, and history; use only when the business truly requires it. |
| `ON DELETE SET NULL` | Sets child FK to NULL when the parent is deleted. | Incompatible with mandatory `NOT NULL` FKs and can break traceability. |
| `ON UPDATE CASCADE` | Updates child FK values when the parent key changes. | Must distinguish fixing a technical code from changing a historical business key. |

For transactional data, typically prefer **not hard-deleting** referenced parents, or use **soft delete / effective status** while preserving lineage. The final decision must follow system business contracts, security, retention, and compliance requirements.

### 7.4. Constraints Do Not Replace Cross-System Reconciliation

PostgreSQL FKs only check relationships **within the tables and transactions the database manages**. When orders live in a warehouse while customers live in a CRM API, you cannot rely on a single database FK spanning both systems. You need **reference snapshots**, anti-join checks, sync watermarks, and late-arrival waiting policies.

When adding a constraint to a large existing table, PostgreSQL provides `NOT VALID` FKs followed by `VALIDATE CONSTRAINT` in an appropriate migration workflow. `NOT VALID` does not mean history is clean: historical data must be actively validated and remediated. Never declare a table with historical orphans "integrity-guaranteed" just because a constraint for new rows was created.

## 8. Temporal Relationships: Existing Key Does Not Guarantee Right Point in Time

A customer code can be **reclaimed and reused**, or a customer can change codes while entity identity remains unchanged. Joining facts only with the **current** customer table can misattribute historical transactions to the wrong person.

Suppose code `A/C201` was assigned to P1 until before Dec 05 and reassigned to P2 starting Dec 08. In between, the code belonged to no one. Customer P3 changed from `C301` to `C302` on Dec 04.

### 8.1. Creating Key History and Facts

~~~sql
CREATE TEMP TABLE customer_key_history (
    assignment_id bigint PRIMARY KEY,
    tenant_id text NOT NULL,
    customer_code text NOT NULL,
    stable_customer_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO customer_key_history VALUES
    (1,'A','C201','P1',
     '2026-11-01 00:00+00','2026-12-05 00:00+00'),
    (2,'A','C201','P2',
     '2026-12-08 00:00+00',NULL),
    (3,'A','C301','P3',
     '2026-11-01 00:00+00','2026-12-04 00:00+00'),
    (4,'A','C302','P3',
     '2026-12-04 00:00+00',NULL);

WITH facts(fact_id, tenant_id, customer_code, occurred_at) AS (
    VALUES
      ('T001','A','C201',TIMESTAMPTZ '2026-12-03 10:00+00'),
      ('T002','A','C201',TIMESTAMPTZ '2026-12-09 10:00+00'),
      ('T003','A','C301',TIMESTAMPTZ '2026-12-03 12:00+00'),
      ('T004','A','C302',TIMESTAMPTZ '2026-12-06 12:00+00'),
      ('T005','A','C301',TIMESTAMPTZ '2026-12-06 12:00+00')
)
SELECT
    f.fact_id,
    f.customer_code,
    f.occurred_at,
    refs.active_assignments,
    CASE
        WHEN refs.active_assignments = 1
            THEN refs.candidate_identity
        ELSE NULL
    END AS resolved_identity,
    CASE
        WHEN refs.active_assignments = 0 THEN 'NO_ACTIVE_PARENT'
        WHEN refs.active_assignments > 1 THEN 'AMBIGUOUS_PARENT'
        ELSE 'VALID_TEMPORAL_REFERENCE'
    END AS temporal_status
FROM facts f
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS active_assignments,
        MIN(h.stable_customer_id) AS candidate_identity
    FROM customer_key_history h
    WHERE h.tenant_id = f.tenant_id
      AND h.customer_code = f.customer_code
      AND f.occurred_at >= h.valid_from
      AND (h.valid_to IS NULL OR f.occurred_at < h.valid_to)
) refs
ORDER BY f.fact_id;
~~~

Results:

| Fact | Source Key | UTC Time | Result |
| --- | --- | --- | --- |
| T001 | C201 | Dec 03 | **P1** – matches old version. |
| T002 | C201 | Dec 09 | **P2** – code was reassigned. |
| T003 | C301 | Dec 03 | **P3** – old alias still active. |
| T004 | C302 | Dec 06 | **P3** – new alias for same entity. |
| T005 | C301 | Dec 06 | **NO_ACTIVE_PARENT** – old alias has expired. |

Even though T005 carries a code that **once existed**, it still has no valid parent **at the time of the transaction**. Never rewrite C301 to C302 without approved evidence/alias rules.

### 8.2. Checking Non-Overlapping Parent History

~~~sql
SELECT
    a.tenant_id,
    a.customer_code,
    a.assignment_id AS left_assignment,
    b.assignment_id AS right_assignment
FROM customer_key_history a
JOIN customer_key_history b
  ON a.assignment_id < b.assignment_id
 AND a.tenant_id = b.tenant_id
 AND a.customer_code = b.customer_code
 AND a.valid_from <
     COALESCE(b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from <
     COALESCE(a.valid_to, 'infinity'::timestamptz);
~~~

The sample query **returns zero rows**: the effective intervals for code C201 do not intersect. In real systems, if two assignments for the same code have **overlapping intervals**, a temporal join can return multiple parents—this must be blocked or recorded as `AMBIGUOUS_PARENT`.

**A standard FK ensures key existence, but does not automatically check `occurred_at BETWEEN valid_from AND valid_to`.** With SCD2/CDC, a temporal join or separate temporal constraint with version governance is needed. At boundaries, use **half-open intervals `[valid_from, valid_to)`** to avoid an instant belonging to both old and new records.

### 8.3. Late-Arriving Dimensions and Temporarily Unverified Relationships

In streaming/batch data, facts can arrive before dimensions:

1. An order event arrives at 10:01, while customer CDC is expected at 10:05.
2. At 10:02, `customer_code` is not yet in the parent snapshot: **PENDING_PARENT** if still within grace.
3. At 10:06, the parent arrives with evidence of the right source version: rerun reconciliation.
4. If the deadline passes and the parent is still absent or carries a different key: transition to **ORPHAN_OVERDUE/BLOCK** per policy.

**Do not automatically label every orphan as permanently invalid before the parent source finalizes.** Conversely, never let orphans remain in PENDING forever. There must be `as_of`, `parent_watermark`, `reference_snapshot_id`, `grace_deadline`, and an owner when overdue.

If a warehouse uses an **unknown dimension member** (such as surrogate key `-1`) to keep pipelines running, treat it as a **controlled placeholder**, not proof that the business FK has been resolved. Retain the original external key and track the unresolved rate for backfill; do not report PASS on the same reference coverage metric as verified records.

## 9. Many-to-Many Relationships and Cardinality Control

A product can belong to many campaigns, and a campaign can include many products. The bridge table `campaign_products` can be declared as:

~~~sql
CREATE TEMP TABLE campaigns_clean (
    campaign_id text PRIMARY KEY,
    campaign_name text NOT NULL
);

CREATE TEMP TABLE products_clean (
    product_id text PRIMARY KEY,
    product_name text NOT NULL
);

CREATE TEMP TABLE campaign_products_clean (
    campaign_id text NOT NULL,
    product_id text NOT NULL,
    PRIMARY KEY (campaign_id, product_id),
    FOREIGN KEY (campaign_id)
        REFERENCES campaigns_clean(campaign_id),
    FOREIGN KEY (product_id)
        REFERENCES products_clean(product_id)
);
~~~

In this design, each `(campaign_id, product_id)` pair can have only one link row; the same product appearing in multiple campaigns is normal. However, if a raw table records **campaign impressions**, multiple rows with the same pair can be valid because the grain is **one impression/event**. Every relationship must be checked according to its **grain**.

### 9.1. Cardinality and Corresponding Check Suite

| Relationship | What Must Be Checked |
| --- | --- |
| 1:1 | Each child key matches at most/exactly one parent, and if required each parent matches at most/exactly one child. |
| 1:N | Child matches exactly one parent if FK is mandatory; one parent may have many children. |
| N:M | Each bridge row matches a parent on **both sides**; pairs are unique if required by contract. |
| Self-referencing | Parent ID exists, does not violate self-reference policy; check for cycles if business requires a tree. |
| Temporal | Exactly one assignment is effective at the target timestamp; no overlaps. |

Do not arbitrarily use `COUNT(DISTINCT)` to hide a JOIN that multiplies rows. Instead, separately measure `fanout_rows = joined_rows - eligible_child_rows` in a one-child-to-one-parent context, and count how many **child keys** have 0, 1, or more than 1 parent match.

## 10. Java 17+: Evaluating Relationships Before Persistence

SQL checks whole batches. For applications or streaming services, each record can be evaluated against a trusted **reference snapshot** before writing to curated data. The following Java snippet uses the standard library and distinguishes statuses; the demo assumes `orderId` is unique at the one-current-order grain.

~~~java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class ReferentialIntegrityGate {
    enum Status {
        VALID_REFERENCE,
        MISSING_PK,
        MISSING_FK,
        INVALID_SCOPE,
        ORPHAN_REFERENCE,
        AMBIGUOUS_PARENT,
        INVALID_EVIDENCE
    }

    enum Gate { PASS, HOLD, BLOCK }

    record ParentKey(String tenant, String customerCode) {}

    record Order(
        String orderId,
        String tenant,
        String customerCode,
        BigDecimal amountVnd
    ) {}

    record Evaluation(
        Status status,
        int parentMatches,
        String finding
    ) {}

    private static String normalize(String value) {
        if (value == null || value.isBlank()) return null;
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static Evaluation evaluate(
        Order order,
        Map<ParentKey, Integer> parentCounts,
        boolean referenceSnapshotVerified
    ) {
        if (order == null || parentCounts == null
                || !referenceSnapshotVerified) {
            return new Evaluation(
                Status.INVALID_EVIDENCE, 0, "REFERENCE_SNAPSHOT_NOT_READY"
            );
        }

        String id = normalize(order.orderId());
        String tenant = normalize(order.tenant());
        String key = normalize(order.customerCode());

        if (id == null) {
            return new Evaluation(Status.MISSING_PK, 0, "ORDER_ID_REQUIRED");
        }
        if (tenant == null) {
            return new Evaluation(Status.INVALID_SCOPE, 0, "TENANT_REQUIRED");
        }
        if (key == null) {
            return new Evaluation(
                Status.MISSING_FK, 0, "CUSTOMER_KEY_REQUIRED"
            );
        }
        // Amount validity is checked by a separate rule before publish.
        int matches = parentCounts.getOrDefault(
            new ParentKey(tenant, key), 0
        );

        if (matches == 0) {
            return new Evaluation(
                Status.ORPHAN_REFERENCE, 0, "PARENT_NOT_FOUND"
            );
        }
        if (matches > 1) {
            return new Evaluation(
                Status.AMBIGUOUS_PARENT, matches, "DUPLICATE_PARENT_KEY"
            );
        }
        if (matches < 0) {
            return new Evaluation(
                Status.INVALID_EVIDENCE, matches, "NEGATIVE_PARENT_COUNT"
            );
        }
        return new Evaluation(Status.VALID_REFERENCE, 1, "OK");
    }

    static Gate decision(List<Evaluation> results) {
        if (results == null || results.isEmpty()) return Gate.HOLD;
        boolean unresolvedEvidence = false;
        for (Evaluation result : results) {
            if (result == null
                    || result.status() == Status.INVALID_EVIDENCE) {
                unresolvedEvidence = true;
            } else if (result.status() != Status.VALID_REFERENCE) {
                return Gate.BLOCK;
            }
        }
        return unresolvedEvidence ? Gate.HOLD : Gate.PASS;
    }

    public static void main(String[] args) {
        Map<ParentKey, Integer> parents = new HashMap<>();
        parents.put(new ParentKey("A","C101"), 1);
        parents.put(new ParentKey("B","C101"), 1);
        parents.put(new ParentKey("A","C105"), 2);

        Order good = new Order(
            "O001", "A", "C101", new BigDecimal("100000")
        );
        Order orphan = new Order(
            "O004", "A", "C999", new BigDecimal("400000")
        );
        Order ambiguous = new Order(
            "O006", "A", "C105", new BigDecimal("600000")
        );

        Evaluation a = evaluate(good, parents, true);
        Evaluation b = evaluate(orphan, parents, true);
        Evaluation c = evaluate(ambiguous, parents, true);

        System.out.println(a.status()); // VALID_REFERENCE
        System.out.println(b.status()); // ORPHAN_REFERENCE
        System.out.println(c.status()); // AMBIGUOUS_PARENT
        System.out.println(decision(List.of(a, b, c))); // BLOCK
    }
}
~~~

**Important limitations:** `referenceSnapshotVerified=true` is only valid if the service has verified **the right snapshot, complete parent data, namespace, version, and watermark**. If the map only loaded a partial customer catalog yet was marked verified, valid FKs can be falsely flagged as orphans.

The Java processor must check **duplicate order IDs at the batch level** before calling `evaluate`; the demo focuses on parent relationships and does not deduplicate events. If data requires effective-time joins, a current `ParentKey → count` map is insufficient; you must look up historical assignments by `event_at` and confirm exactly one active assignment.

With `INVALID_EVIDENCE`, the gate returns **HOLD**. When `MISSING_FK`, `ORPHAN_REFERENCE`, or `AMBIGUOUS_PARENT` is proven, it returns **BLOCK**. When both confirmed errors and HOLD states exist together, **persist all findings**; the gate prioritizes BLOCK because a clear violation is present.

## 11. Quality Gates, Quarantine, and Parent–Child Synchronization

### 11.1. Severity-Based Policies

| Situation | Illustrative Gate | Action |
| --- | --- | --- |
| Mandatory PK missing or duplicated with different payloads | **BLOCK** | Quarantine and verify at producer; do not merge blindly. |
| Mandatory FK empty | **BLOCK** | Require source to supply the key or update contract to allow customerless states. |
| Duplicate parent key within a current snapshot | **BLOCK** | Fix parent key assignment; do not pick `MIN(id)`. |
| Orphan after parent finalized and grace window expired | **BLOCK** | Investigate missing source, wrong tenant, or delete logic. |
| Orphan before parent watermark/grace | **HOLD** | Schedule recheck and alert before SLA expiry. |
| Temporal relationship lacks an effective assignment | HOLD/BLOCK per SLA | Verify effective intervals, mappings, and retroactive fixes. |
| Retry with identical payload and stable event ID | May WARN after safe dedupe | Monitor retries and idempotency. |
| Parent lacks a trusted snapshot | **HOLD**, escalate to BLOCK if overdue | Do not label every key a confirmed orphan. |

A strong quality gate consists of **two kinds of controls**:

1. **Parent table quality:** PK/business key is non-missing and unique at its grain, and snapshot is finalized.
2. **Child table relationship validity:** mandatory FKs are present, match exactly one parent in the right scope and timestamp, and child rows are not dropped in JOINs.

If the parent has not passed quality checks, it must not be used as sole evidence to conclude that all children are defective.

### 11.2. Auditable Processing Flow

~~~mermaid
flowchart TD
    A["Raw child + raw parent + manifest"] --> B["Profile PK/FK / namespace"]
    B --> C["Finalize parent snapshot / effective time"]
    C --> D["Check missing / orphan / fanout"]
    D --> E{"Quality gate"}
    E -->|PASS| P["Publish curated with PK/FK"]
    E -->|HOLD| H["Wait for parent watermark / evidence"]
    E -->|BLOCK| Q["Quarantine + incident"]
    H --> R["Recheck"]
    Q --> S["Fix source/registry + idempotent replay"]
    R --> D
    S --> D
    D --> M["Metrics / lineage / audit"]
~~~

**Do not publish the accepted subset as if the entire batch were complete.** In the example, 7 orders are valid while 5 failed. If consumers permit partial publishing, you must provide:

- Total canonical orders, accepted, quarantined, and counts by `rule_code`.
- Reference coverage rate by source/tenant/partition.
- Accepted monetary total and held monetary total (if exposure is permitted).
- Parent/child snapshots, check timestamp, watermark, and rule version.
- Approved exceptions, remediation deadlines, and replay schedule.

### 11.3. Safe Replay and Relationship Updates

When a late parent arrives or a registry is fixed:

1. Keep raw child records **immutable**, preserving `event_id`, `order_id`, `tenant_id`, original FK, and `ingested_at`.
2. Fetch the parent snapshot matching the exact scope/effective time—never arbitrarily pick the latest version.
3. Verify parent key uniqueness; if multiple matches exist, stop rather than picking arbitrarily.
4. Reprocess the child using the contract's idempotency key to avoid creating two orders on retry.
5. Rerun the full list of mandatory rules and reconcile before/after counts.
6. Publish a new versioned snapshot; record initial status, remediation outcome, and SLA breach history.

If a parent is soft-deleted (for instance `status=INACTIVE`), it may still **validly exist by key**, yet the business relationship is no longer permitted for new orders. This is an **additional status- and time-based reference rule**: do not immediately treat an inactive parent as a technical orphan.

## 12. Monitoring and Anomaly Detection

Measure metrics by **source, tenant, partition, dataset version, rule version, and as-of** to detect localized failures:

| Metric | Grain / Definition | Meaning |
| --- | --- | --- |
| `missing_pk_rows` | Parent/child by dataset and batch | Detects omitted mandatory identifying keys. |
| `duplicate_pk_excess_rows` | Excess rows per key after normalization | Detects retries or PK duplicates at wrong grain. |
| `duplicate_parent_key_groups` | Number of parent key groups with more than one row | Warns of fanout risk during JOINs. |
| `missing_fk_rows` | Number of children missing FK in mandatory scope | Tracks link completeness. |
| `orphan_child_rows` | Children with FK but no valid parent | Measures broken/detached relationships. |
| `ambiguous_parent_rows` | Children matching multiple parents | Measures fact duplication risk. |
| `verified_reference_pct` | Children matching exactly one parent / canonical eligible children | Proven reference coverage. |
| `pending_reference_rows` | Children waiting for parent within grace | Tracks lag without prematurely assigning failure. |
| `overdue_reference_rows` | Overdue children still lacking a parent | Incident requiring action. |
| `unexpected_join_fanout_rows` | Row count difference after JOIN in 1:N relationships | Detects logic/mapping fanout. |
| `reference_resolution_latency` | Time from child arrival until relationship resolution | Measures reference sync SLA. |
| `quarantine_replay_success_pct` | Resolved cases / cases requiring replay in measurement window | Evaluates remediation effectiveness. |

An actionable alert must specify: **source, tenant, partition, parent snapshot, canonical row count, orphan count, ambiguous count, waiting deadline, and owner**. Never use customer codes, addresses, or personal data as time-series labels; record details belong in an access-controlled evidence store.

### 12.1. Distinguishing Causes from Impact

A spike in orphans can stem from:

- Consumer ingesting children before parents.
- Producer dropping a customer partition.
- Stale reference snapshot or mismatched `tenant_id`.
- Keys changed or reused over time.
- Parent deleted, filtered out by status, or schema changed.
- JOIN omitting a namespace column.
- Retries causing duplicate parents and ambiguous/fanout results.
- Business rules changed while the pipeline still uses an old contract.

Never remediate merely by inserting a dummy parent. Identify the **authoritative source and cutoff** to determine whether the relationship actually existed and at what point in time.

### 12.2. Reporting Alongside Other Quality Dimensions

A batch with 100% valid FKs can still:

- **Miss transactions** that the source was supposed to send (**completeness**).
- Contain negative amounts or wrong currencies (**validity**).
- Have totals differing from the settlement ledger (**accuracy**).
- Have conflicting order statuses across tables (**consistency**).
- Contain duplicate event IDs from retries (**uniqueness**).
- Be published past the decision deadline (**timeliness**).

Thus, an overall data quality gate must never equate "has a parent" with overall data goodness; all mandatory rules must run for the **right snapshot, scope, and grain**.

## 13. Hands-On Exercises

Using `customer_stage`, `order_stage`, `canonical_orders`, `parent_key_profile`, and `order_reference_checks` from Section 5:

1. **Concepts:** distinguish PK, FK, and composite keys. Why is `(tenant_id, customer_code)` a more appropriate parent key than `customer_code` alone?
2. **Parent profiling:** run the duplicate-key grouping query. Explain why A/C105 is an error while A/C101 and B/C101 are not.
3. **Child profiling:** verify 13 raw rows, 12 order IDs, and O007 appearing twice. If the second O007 payload changes the amount, is deduplication allowed?
4. **Anti-join:** list the three orphan orders that have an FK but no parent in the same tenant. Why does `INNER JOIN` miss them?
5. **NULL semantics:** why can an SQL FK accept NULL if `NOT NULL` is absent? How does `MATCH FULL` differ from `MATCH SIMPLE`?
6. **Ambiguous parent:** O006 references C105, which has two rows. Why must you not pick a parent with `MIN(customer_row_id)` and mark it valid?
7. **Metrics:** calculate `verified_reference_pct`, `orphan_pct`, and `unresolved_pct` over the 12 canonical orders.
8. **Monetary impact:** compute the total amount of the 7 accepted orders; explain why it must not be called total batch revenue.
9. **Database constraints:** attempt to insert an order `B/C102` into `orders_clean`. Predict the FK error; explain why tenant A's C102 code does not satisfy tenant B's FK.
10. **Historical relationships:** run the `customer_key_history` example; explain why T001 and T002 share C201 yet resolve to two different identities, and why T005 has no active parent.
11. **Grace period:** propose a policy when facts arrive 10 minutes before parents. When should HOLD/PENDING be returned, and when BLOCK?
12. **N:M relationships:** design the key of a campaign-products table; explain why multiple campaigns using the same product are not automatically duplicates.
13. **Java:** run `ReferentialIntegrityGate` with good/orphan/ambiguous orders. Add empty tenant, empty customer code, and unverified reference snapshot cases.
14. **Governance:** design an incident report containing rule ID, snapshot, tenant, orphan count, affected amount, root cause, and owner; describe an idempotent replay.

### Quick-Check Answers

- Parent staging has **8 rows**, **7 distinct parent keys per tenant**, and **1 duplicate group** A/C105.
- Orders have **13 physical rows**, **12 canonical orders**, and **1 retry** O007 with an identical payload.
- Across the 12 canonical orders: **7 VALID_REFERENCE**, **3 ORPHAN_REFERENCE**, **1 MISSING_FK**, **1 AMBIGUOUS_PARENT**.
- `verified_reference_pct = 7/12 ≈ 58.33%`; `orphan_pct = 3/12 = 25%`; `unresolved_pct = 5/12 ≈ 41.67%`.
- Seven valid orders total **4,100,000 VND**, five unresolved orders total **3,700,000 VND**; this is a **control split**, not automatically a complete revenue report.
- For history: `T001→P1`, `T002→P2`, `T003→P3`, `T004→P3`, `T005→NO_ACTIVE_PARENT`.
- In curated table `orders_clean`, FK `B/C102` is invalid even though `A/C102` exists, because the composite FK includes tenant.

## Key Takeaways

**Referential integrity is more than "does the foreign key exist."** You must define the right **grain, namespace, NULL policy, cardinality, snapshot, and effective time**. Check **unique primary keys**, **mandatory foreign keys**, **parent existence in the right scope**, **absence of ambiguous parents**, and **absence of row multiplication/loss via JOINs**. Combine database constraints with profiling, SQL/Java reconciliation, reference source quality, watermarks, quality gates, and auditable replay to ensure trustworthy linked data before publication.
