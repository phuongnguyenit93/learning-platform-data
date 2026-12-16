# Comparing Database Constraints with External Quality Checks

> **Chapter:** Referential Integrity  
> **Module:** DATA_QUALITY  
> **Objective:** Distinguish **write-time defect prevention** via database constraints from **observation, reconciliation, and quality certification** via external checks. Learners compare `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, and `CHECK` against SQL/Java data-quality checks; handle cross-source links, late-arriving data, temporal rules, metrics, and pipeline monitoring.

## 1. A Table Full of Foreign Keys Can Still Have Quality Problems

Suppose an operational sales database has two tables: `orders` and `order_lines`. The database defines a `FOREIGN KEY` so an order line cannot point to an order that does not exist at write time. This is a strong measure for **preventing orphan records within the same database**.

Yet the analytics team receives data via CDC, batches, and independent services:

- Order `O101` already has valid lines in the source DB, yet the `orders` load job arrives at the analytics warehouse **slower** than the `order_lines` job. In the warehouse, order lines temporarily cannot find their parent order.
- Order `O102` exists and all order lines point to it, yet the order transitioned to `CONFIRMED` with **zero order lines**. An FK from lines to orders cannot catch this.
- Order `O103` points to customer `C09` present in the customers table, yet that customer had **expired as of the transaction date**. ID existence does not prove point-in-time relationship validity.
- An entire store's `payments` table failed to ingest for an hour. Zero rows exist to violate constraints; a dashboard checking only received rows might report 0 defects.

These scenarios show:

> **Database constraints** generally enforce an invariant within the data and transaction scope controlled by the database. **External quality checks** verify compliance with data contracts, independent sources, business periods, and downstream consumer conditions.

The two mechanisms are **complementary**, not two names for the same check. Never drop FKs just because a data quality job exists; equally, never stop measuring quality just because a migration created constraints cleanly.

## 2. Two Control Layers Answer Two Different Questions

| Criterion | In-Database Constraints | External Quality Checks |
| --- | --- | --- |
| **Primary question** | Should this operation be permitted to mutate table state? | Does received/published data meet expectations with sufficient evidence? |
| **Timing** | Typically on `INSERT/UPDATE/DELETE` or transaction commit. | By batch, schedule, event, watermark, publish gate, or reconciliation. |
| **Visibility scope** | Tables, keys, transactions, and versions inside the database scope. | Can combine multiple DBs, warehouses, APIs, manifests, event streams, documents. |
| **Action** | Typically **blocks** writes violating active constraints. | Records `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`, alerts, quarantines, requests fixes, or blocks publish per policy. |
| **Evidence** | Constraint errors, schema/catalog, transaction status. | `run_id`, rule version, snapshot, keys, reference readiness, expected counts, reconciliation results. |
| **Strengths** | Enforced close to data, synchronous with transactions; prevents many errors before persistence. | Extends to business semantics, history, source completeness, deadlines, and cross-system links. |
| **Typical limits** | Blind to external sources; FKs do not require parents to have children; cannot measure freshness or accuracy alone. | Often runs after defects enter raw/staging; depends on reference freshness; outcomes can shift when late data arrives. |

**Do not equate "data-quality test passed" with "constraint is enforced."** A nightly check catches issues yet cannot stop bad writes between runs. Conversely, a constraint blocks bad writes yet cannot tell which records **should** have arrived and never reached the database.

### 2.1. Two Meanings of "Referential Integrity"

1. **Physical link existence:** a child holds a foreign key pointing to a parent key stored in the same database at check time.
2. **Valid business relationship:** the child points to the right **tenant, source, record, version, effective interval, and permitted status**, with the reference source complete through the target period.

A `FOREIGN KEY` is an excellent safeguard for (1). Evaluating (2) requires additional checks—sometimes expressible via schema/constraint design, and sometimes requiring external reconciliation logic.

## 3. Common Constraints and What They Truly Guarantee

| Constraint / Mechanism | What Is Protected | What Is **Not Automatically Guaranteed** |
| --- | --- | --- |
| `NOT NULL` | A column cannot store SQL `NULL`. | Whether `''`, whitespace-only, or `'UNKNOWN'` is business-valid. |
| `PRIMARY KEY` | Key is **unique** and non-`NULL` inside the table. | Whether the key matches true grain or whether upstream records were dropped. |
| `UNIQUE` | Blocks keys **duplicated under DB uniqueness rules**. | Whether all components are populated; semantic duplicates after normalization or outside DB scope. |
| `FOREIGN KEY` | When checked successfully, child key cannot reference a nonexistent parent key in the DB. | Whether parent is still effective, temporally aligned, must have children, or matches external systems. |
| `CHECK` | Expression cannot evaluate to `FALSE` for a row. | Cross-row business truth; in PostgreSQL `UNKNOWN/NULL` **does not fail a CHECK**. |
| **Unique/partial index** | Enforces uniqueness within the index predicate/scope. | Relationship contracts outside index scope; a partial unique index is not automatically a valid FK target. |
| **Transactions / locking** | Multi-table consistency inside designed transactions. | Event ordering from external systems, dropped batches, closed-period reconciliation. |

In PostgreSQL, `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` are represented in inspectable catalog metadata. Yet **the mere presence of a constraint definition** does not prove historical data and all environments are verified. Check validation state, legacy data, ingestion architecture, and which environments actually enforce constraints.

### 3.1. `CHECK` and Three-Valued Logic

Consider:

```sql
CREATE TABLE dq_amount_example (
    total_amount_minor bigint
        CHECK (total_amount_minor >= 0)
);
```

In PostgreSQL, `CHECK` does not reject `NULL`: when `total_amount_minor IS NULL`, `total_amount_minor >= 0` evaluates to `UNKNOWN`, not `FALSE`.

If the contract mandates an amount:

```sql
CREATE TABLE dq_amount_required (
    total_amount_minor bigint NOT NULL
        CHECK (total_amount_minor >= 0)
);
```

**Completeness** and **range validity** should still be tracked separately in data quality results, even when enforced together in one schema.

### 3.2. `UNIQUE` and `NULL` Values

Under standard default semantics in PostgreSQL, `NULL` values are not treated as equal for uniqueness; thus a unique constraint on a nullable column may allow multiple `NULL` rows. Newer PostgreSQL versions support `NULLS NOT DISTINCT` to choose different semantics, yet you should never assume every environment and version shares the same behavior.

For mandatory business keys, put **`NOT NULL` on required components** alongside a properly scoped unique key. For composite keys, include `tenant_id` or `source_system` when `order_id` is unique only per source.

### 3.3. `FOREIGN KEY` Does Not Replace Reverse-Direction Rules

If an order line must belong to an existing order, a child → parent FK fits. Yet if **every `CONFIRMED` order must have at least one order line**, an FK on `order_lines` alone does not prevent creating a `CONFIRMED` order with zero lines. That is a **conditional** parent → child constraint needing workflow/transaction logic or separate data-quality checks.

## 4. PostgreSQL: Building Two Tables with Explicit Constraints

The SQL below uses a learning schema named `dq_demo`; run only in a test environment where creating schemas and tables is permitted. Tables assume one row per order and one row per order line within the same tenant and source.

```sql
CREATE SCHEMA IF NOT EXISTS dq_demo;

CREATE TABLE dq_demo.orders (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    order_id text NOT NULL,
    order_status text NOT NULL,
    total_amount_minor bigint NOT NULL,
    CONSTRAINT pk_orders
        PRIMARY KEY (tenant_id, source_system, order_id),
    CONSTRAINT ck_order_status
        CHECK (
            order_status IN (
                'DRAFT', 'CONFIRMED', 'PAID', 'SHIPPED', 'CANCELLED'
            )
        ),
    CONSTRAINT ck_order_amount
        CHECK (total_amount_minor >= 0)
);

CREATE TABLE dq_demo.order_lines (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    line_id text NOT NULL,
    order_id text NOT NULL,
    quantity integer NOT NULL,
    unit_amount_minor bigint NOT NULL,
    CONSTRAINT pk_order_lines
        PRIMARY KEY (tenant_id, source_system, line_id),
    CONSTRAINT ck_line_quantity
        CHECK (quantity > 0),
    CONSTRAINT ck_unit_amount
        CHECK (unit_amount_minor >= 0),
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (tenant_id, source_system, order_id)
        REFERENCES dq_demo.orders (tenant_id, source_system, order_id)
        DEFERRABLE INITIALLY IMMEDIATE
);
```

**What the DB protects in this example:**

- No two orders share `tenant_id + source_system + order_id`.
- Every order line has non-`NULL` `tenant_id`, `source_system`, `order_id`, and `line_id`.
- Order lines cannot point to orders from another tenant/source, or nonexistent order keys, at FK check time.
- Line quantities are positive; order totals are non-negative; status codes belong to the illustrative set.

**What is not yet proven:** whether a `PAID` order actually collected payment, whether line sums match order total after discounts/taxes, whether a `CONFIRMED` order has at least one line, whether external sources sent all orders, or whether data met SLAs.

### 4.1. Running a Successful Transaction

```sql
BEGIN;

INSERT INTO dq_demo.orders (
    tenant_id, source_system, order_id, order_status, total_amount_minor
) VALUES (
    'T1', 'WEB_A', 'O100', 'CONFIRMED', 250000
);

INSERT INTO dq_demo.order_lines (
    tenant_id, source_system, line_id, order_id, quantity,
    unit_amount_minor
) VALUES (
    'T1', 'WEB_A', 'L001', 'O100', 2, 125000
);

COMMIT;
```

These rows satisfy the constraints above. Still, the database **does not check** total formulas involving discounts, taxes, or fees. Reconciling order totals against line items requires a separate policy.

### 4.2. An Operation Blocked by FK

```sql
-- Illustrates a rejected insert if O999 does not exist yet.
INSERT INTO dq_demo.order_lines (
    tenant_id, source_system, line_id, order_id, quantity,
    unit_amount_minor
) VALUES (
    'T1', 'WEB_A', 'L999', 'O999', 1, 100000
);
```

Under default `INITIALLY IMMEDIATE`, the FK checks immediately per current constraint semantics; this statement cannot add a parentless child row into the curated table. **That alone does not tell the system O999 is a bad order:** the parent source may arrive later. To ingest asynchronous data, use raw/staging and reconciliation rather than inserting children directly into FK-protected tables and dropping failures.

### 4.3. `DEFERRABLE` Does Not Mean Deferring Forever

With an FK declared `DEFERRABLE`, checking can be deferred until the end of **the same transaction**:

```sql
BEGIN;
SET CONSTRAINTS fk_order_lines_order DEFERRED;

INSERT INTO dq_demo.order_lines (
    tenant_id, source_system, line_id, order_id, quantity,
    unit_amount_minor
) VALUES (
    'T1', 'WEB_A', 'L002', 'O200', 1, 50000
);

INSERT INTO dq_demo.orders (
    tenant_id, source_system, order_id, order_status, total_amount_minor
) VALUES (
    'T1', 'WEB_A', 'O200', 'CONFIRMED', 50000
);

COMMIT;
```

Core concept: **parent and child can be inserted in any order within the same transaction** before the constraint checks at commit. If the parent arrives in a different transaction minutes later, `DEFERRED` cannot help. Staging and retry/reconcile workflows are needed. The example assumes keys `L002` and `O200` do not yet exist in test data.

## 5. Are Constraints Actually Protecting Production Data?

Reading a migration script is insufficient to assert that production databases enforce the schema. In PostgreSQL, inspect catalog metadata:

```sql
SELECT
    ns.nspname AS schema_name,
    cls.relname AS table_name,
    con.conname AS constraint_name,
    con.contype AS constraint_type,
    con.convalidated AS is_validated,
    con.condeferrable AS is_deferrable,
    con.condeferred AS initially_deferred,
    pg_get_constraintdef(con.oid) AS definition
FROM pg_constraint AS con
JOIN pg_class AS cls
  ON cls.oid = con.conrelid
JOIN pg_namespace AS ns
  ON ns.oid = cls.relnamespace
WHERE ns.nspname = 'dq_demo'
ORDER BY cls.relname, con.conname;
```

Common `contype` codes include `p` (primary key), `u` (unique), `f` (foreign key), and `c` (check). `convalidated` reveals whether constraints subject to deferred historical checking have been validated across existing data. Understand the exact state of each constraint type.

### 5.1. `NOT VALID` Constraints and Historical Data

When adding an FK to a large existing table, you can roll it out in stages:

```sql
-- Formal example; inspect actual schema before running.
ALTER TABLE dq_demo.order_lines
ADD CONSTRAINT fk_order_lines_order_new
FOREIGN KEY (tenant_id, source_system, order_id)
REFERENCES dq_demo.orders (tenant_id, source_system, order_id)
NOT VALID;

-- After reconciling and fixing legacy rows:
ALTER TABLE dq_demo.order_lines
VALIDATE CONSTRAINT fk_order_lines_order_new;
```

**Do not run this verbatim after Section 4** when an equivalent FK already exists, unless testing separately on another table/constraint. Key takeaway: in PostgreSQL, an FK or `CHECK` added with `NOT VALID` is **enforced for new writes**, yet **pre-existing rows have not been scanned and certified**. Only after `VALIDATE CONSTRAINT` succeeds do you have validation evidence for historical rows under that constraint.

`NOT VALID` **is not a universal option for all constraints** such as `PRIMARY KEY` or `UNIQUE`. Failed unique index builds or unattached partitions must also be checked independently per environment/version.

### 5.2. Constraints Created Yet Bypassed by Other Layers/Staging

A pipeline may look like:

```text
source DB (FK enforced)
    -> CDC / Kafka
    -> raw object storage (no FK)
    -> staging database (no FK)
    -> curated warehouse / mart (separate rules)
```

FKs in the source DB **do not automatically carry over to raw/staging/warehouse**. CDC bugs, key mappings, soft/hard delete filters, dropped partitions, or bad joins can create warehouse orphans even when the source DB is protected.

Additionally, some warehouses or analytics engines **allow declaring constraints as metadata only without full enforcement**. Always verify **actual engine and version behavior**; never infer from `FOREIGN KEY` DDL text that violating writes are blocked.

## 6. When Are External Quality Checks Needed?

| Need | Suitable for DB Constraint? | What External Checks Add |
| --- | --- | --- |
| Order line points to order in same DB | **Very well suited to FK**. | Checks cross-DB snapshots/CDC, readiness, historical data, and defect reporting. |
| Non-`NULL` IDs, unique keys | `NOT NULL`, `PRIMARY KEY`, `UNIQUE`. | Detects `''`/placeholders, wrong business-key scope, cross-source duplicates, or entity resolution. |
| Non-negative amounts | `CHECK`. | Verifies currency/source, units, formulas, accuracy, and transaction-type differences. |
| Every `CONFIRMED` order has ≥1 line | Child → parent FK **is insufficient**. | Conditional child-existence rule plus finalized order-line readiness evidence. |
| Customer active on transaction date | FK to current ID **is insufficient**. | Temporal lookup on `valid_from/valid_to`, soft deletes, and versions. |
| Data from external API must link | Same-DB FK usually **cannot apply directly**. | Reference snapshots, source mappings, watermarks, async reconciliation. |
| All 1,000 source events reached warehouse | FKs cannot see events that never arrived. | Manifests, event IDs/offsets, batch completeness, and timeliness. |
| All updates published before SLA | Not an FK's job. | Tracks event/ingest/publish times, watermarks, group deadlines. |
| Post-load table has zero orphans | FKs may have blocked one defect class. | Checks persisted data, valid exceptions, inconclusive groups, and wait ages. |

**Selection rule:** Use constraints for invariants **accurately expressible and synchronously enforceable within the same DB**. Use external DQ for **evidence/scope outside the transaction**, multi-dimensional scoring, historical monitoring, and coverage measurement. Avoid pushing synchronously enforceable constraints into late batch jobs without an architectural reason.

### 6.1. Not Every "Missing" Relationship Is a Confirmed Orphan

Suppose `order_lines` updates 30 seconds before `orders` in an asynchronous system. At second 10, an anti-join finds no parent; that is an orphan **candidate**, not confirmed proof.

Outside the database, you need to:

1. Identify exact `tenant_id`, `source_system`, keys, and `as_of`.
2. Record the `reference_version` or parent snapshot used.
3. Verify `reference_complete` via manifests/CDC watermarks for the exact source and period.
4. Apply `deadline_at`, grace periods, and documented exceptions.
5. When evidence is insufficient: `INSUFFICIENT_DATA` with `recheck_at`.
6. When the source is complete yet parent remains absent: `FAIL` and investigate root cause.

Conversely, if a parent record **is verified present** in a trusted source, the existence check can conclude `PASS` within that scope even if source-wide completeness checks are still running. Policies must clearly state **record-level vs. source-level evidence reliability**.

## 7. Distinguishing In-Transaction Checks from Post-Close Checks

### 7.1. Protecting New Writes

Constraints execute close to the data, usually inside the write transaction. If a child insert violates an FK at check time, the database rejects the statement or transaction. This is **direct prevention**, atomic within database boundaries.

Application/Java pre-checks should also run to return clear business errors, yet **app checks never replace constraints**: between `SELECT parent` and `INSERT child`, another transaction can mutate data, or another write path may bypass the app.

### 7.2. Verifying Persisted Data

External DQ inspects data at a specific `run_id + dataset_version`. It excels at uncovering:

- Historical defects predating FK creation or `VALIDATE CONSTRAINT`.
- Defects in warehouses/raw/staging lacking constraints.
- Broken links caused by CDC/ETL mappings, JOIN conditions, or soft deletes.
- **Parent-must-have-children** rules, monetary reconciliations, or temporal versions.
- Missing partitions/tenants and late-arriving data.

However, external DQ **does not automatically protect future transactions**. If rules run hourly, bad records can enter between runs; blocking publication requires pipeline gating and defect-handling workflows.

### 7.3. Capturing Exact Snapshots and Point-in-Time (*As-Of*)

An anti-join between a 09:00 child table and an 08:00 parent table can falsely flag defects whose parents already existed at 09:00. Joining 09:00 children with 10:00 parents can hide defects that existed at the 09:00 publish point.

Reconciliation must align on **the same period/snapshot**, or define explicit lag tolerances. Persist `evaluated_at`, `dataset_version`, `reference_version`, watermarks, and transaction/snapshot IDs where appropriate.

Specifically, `MAX(updated_at)` on the parent table **does not prove all keys arrived** for the period. A fresh record from tenant A does not certify tenant B has synced.

## 8. Designing External Rules Before Execution

A data-quality rule should never just say "check FK." Specify:

| Attribute | Purpose | Example |
| --- | --- | --- |
| `rule_id`, `rule_version` | Identity and result reproducibility | `ORDER_LINE_PARENT_EXISTS`, `2.0`. |
| `dataset`, `grain` | What one row represents | One row of `stg_order_lines` is one line in the batch. |
| `key_fields` | Properly scoped link keys | `tenant_id, source_system, order_id`. |
| `reference_dataset` | Approved parent source | `verified_orders_snapshot`. |
| `reference_version` | Parent snapshot/version | `orders-20261210-1400`. |
| `applicability` | Mandatory vs. optional by status | Lines require orders; coupons optional. |
| `readiness_contract` | Evidence parent is complete for period | Manifest + CDC watermark per tenant/source. |
| `deadline_at` | Reconciliation/wait cutoff | Per owner-approved SLA. |
| `outcome_policy` | When PASS/FAIL/U/N/A applies | Parent missing when ready → `FAIL`. |
| `severity`, `owner`, `action` | Impact-based response | Quarantine line / alert data producer. |

**Illustrative** configuration example:

```yaml
rule_id: ORDER_LINE_PARENT_EXISTS
rule_version: "2.0"
dataset: sales.stg_order_lines
reference_dataset: sales.verified_orders_snapshot
grain: one_order_line
child_key: [tenant_id, source_system, order_id]
parent_key: [tenant_id, source_system, order_id]
required: true
reference_policy:
  use_verified_snapshot: true
  readiness_scope: tenant_source_and_period
outcomes:
  missing_reference_key: INSUFFICIENT_DATA
  reference_not_ready: INSUFFICIENT_DATA
  matching_parent: PASS
  unmatched_after_ready: FAIL
owner: sales-data-platform
```

`missing_reference_key = INSUFFICIENT_DATA` here is the **parent lookup rule's outcome**. An independent `ORDER_LINE_ORDER_ID_REQUIRED` rule will `FAIL` when the mandatory key is missing. Keeping two rules distinguishes root causes for remediation and avoids double-counting one missing key as an orphan.

## 9. PostgreSQL: External Checks on Staging with Source Evidence

Suppose the pipeline has these **illustrative** tables (not pre-existing production schemas):

```text
stg_order_lines(
  run_id text, raw_row_id text,
  tenant_id text, source_system text,
  line_id text, order_id text,
  quantity integer
)

verified_orders_snapshot(
  reference_version text,
  tenant_id text, source_system text,
  order_id text, order_status text
)

dq_reference_readiness(
  run_id text, reference_version text,
  tenant_id text, source_system text,
  reference_complete boolean
)
```

**Assumptions:** each `(reference_version, tenant_id, source_system, order_id)` has at most one parent row; each `(run_id, reference_version, tenant_id, source_system)` has strictly one readiness row. `reference_complete` rests on source evidence (manifests, watermarks, period closes), not merely the snapshot table being non-empty. `:run_id` and `:reference_version` are bound by the SQL client/driver.

### 9.1. Separating Missing Keys, Unready Sources, and Orphans

```sql
WITH assessed AS (
    SELECT
        l.run_id,
        l.raw_row_id,
        l.tenant_id,
        l.source_system,
        l.line_id,
        l.order_id,
        CASE
            WHEN l.tenant_id IS NULL
              OR NULLIF(BTRIM(l.tenant_id), '') IS NULL
              OR l.source_system IS NULL
              OR NULLIF(BTRIM(l.source_system), '') IS NULL
              OR l.order_id IS NULL
              OR NULLIF(BTRIM(l.order_id), '') IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN r.reference_complete IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN EXISTS (
                SELECT 1
                FROM verified_orders_snapshot AS p
                WHERE p.reference_version = :reference_version
                  AND p.tenant_id = l.tenant_id
                  AND p.source_system = l.source_system
                  AND p.order_id = l.order_id
            ) THEN 'PASS'
            ELSE 'FAIL'
        END AS outcome
    FROM stg_order_lines AS l
    LEFT JOIN dq_reference_readiness AS r
      ON r.run_id = l.run_id
     AND r.reference_version = :reference_version
     AND r.tenant_id = l.tenant_id
     AND r.source_system = l.source_system
    WHERE l.run_id = :run_id
)
SELECT *
FROM assessed
ORDER BY tenant_id, source_system, raw_row_id;
```

**Explanation:**

- Missing reference keys are marked `INSUFFICIENT_DATA` for the **parent lookup rule**; key completeness runs separately.
- When reference data is incomplete through the target period, not finding a parent does not prove an orphan. The example picks a **conservative** policy, keeping even matches inside unverified snapshots as `INSUFFICIENT_DATA`.
- Only when readiness is trusted and no parent exists does it return `FAIL`.
- Uses `EXISTS` rather than direct parent joins so lines are not multiplied if the parent table accidentally has duplicates. Even so, parent uniqueness remains an independent rule to check.
- If `dq_reference_readiness` has **two rows with duplicate keys**, the `LEFT JOIN` itself still multiplies results. Enforce unique constraints/quality checks on metadata.
- The query assumes the parent snapshot matches each line's exact **as-of**. If parent snapshots vary by period, include period/version keys in the rule rather than one blanket `:reference_version`.

### 9.2. Independent Key Completeness Rule

```sql
SELECT
    COUNT(*) AS observed_line_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR source_system IS NULL OR BTRIM(source_system) = ''
           OR order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_reference_key_rows,
    COUNT(*) FILTER (
        WHERE quantity IS NULL
    ) AS missing_quantity_rows,
    COUNT(*) FILTER (
        WHERE quantity IS NOT NULL AND quantity <= 0
    ) AS invalid_quantity_rows
FROM stg_order_lines
WHERE run_id = :run_id;
```

This measures **completeness/validity**, not confirmed orphans. With `quantity = NULL`, `quantity <= 0` does not evaluate to `TRUE`, so `NULL`s must be counted separately.

### 9.3. Persisting Results per Rule

Store `dq_rule_results` with one row per `run_id + raw_row_id + rule_id + rule_version`, containing `outcome`, `reason_code`, `reference_version`, `evaluated_at`, and `execution_status`. Example for one line:

| Rule | Outcome | Reason |
| --- | --- | --- |
| `ORDER_ID_REQUIRED` | `FAIL` | `MISSING_ORDER_ID`. |
| `ORDER_LINE_PARENT_EXISTS` | `INSUFFICIENT_DATA` | `REFERENCE_KEY_MISSING`. |
| `POSITIVE_QUANTITY` | `PASS` | `QUANTITY_IN_ALLOWED_RANGE`. |

Never persist just a boolean `row_is_valid=false` and lose remediation context. If the checker engine times out, record `execution_status=FAILED` separately rather than marking rows `PASS` or `FAIL`.

## 10. PostgreSQL: Parent-Must-Have-Children and Temporal Rules

### 10.1. Mandatory Relationships from Parent → Child

Suppose the order contract requires `CONFIRMED` orders to have at least one loaded order line once `order_lines` is verified complete. FKs from `order_lines` to `orders` **do not enforce this condition**.

```sql
-- Candidate: CONFIRMED orders with zero observed lines.
-- Needs line-source readiness before assigning FAIL.
SELECT
    o.tenant_id,
    o.source_system,
    o.order_id
FROM verified_orders_snapshot AS o
WHERE o.reference_version = :reference_version
  AND o.order_status = 'CONFIRMED'
  AND NOT EXISTS (
      SELECT 1
      FROM stg_order_lines AS l
      WHERE l.run_id = :run_id
        AND l.tenant_id = o.tenant_id
        AND l.source_system = o.source_system
        AND l.order_id = o.order_id
  );
```

**Do not automatically mark all returned rows `FAIL`.** Some lines might sit in another batch, or the line source may not have reached watermark; `:run_id` must genuinely correspond to **the complete child set for the same period**. When lines are not ready, the rule returns `INSUFFICIENT_DATA` with `recheck_at`. Only when the line source is finalized complete with zero children does it conclude `FAIL`.

`DRAFT` orders may be **not applicable** under this rule; other statuses must be defined by contract rather than guessed. For payment links, **one order may have multiple valid payments**; never write "`COUNT(payments)=1`" if the business only requires "at least one `CAPTURED` transaction."

### 10.2. Historical Relationships (*Temporal Referential Integrity*)

Suppose `customer_history` has `valid_from` and `valid_to` for each customer version. A May 15 order must point to the version effective **on the transaction date**, not just the current version.

```sql
SELECT
    o.tenant_id,
    o.source_system,
    o.order_id,
    o.customer_id,
    o.occurred_at,
    CASE
        WHEN o.customer_id IS NULL
          OR o.occurred_at IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN EXISTS (
            SELECT 1
            FROM customer_history AS h
            WHERE h.tenant_id = o.tenant_id
              AND h.source_system = o.source_system
              AND h.customer_id = o.customer_id
              AND o.occurred_at >= h.valid_from
              AND (
                  h.valid_to IS NULL
                  OR o.occurred_at < h.valid_to
              )
        ) THEN 'PASS'
        ELSE 'FAIL'
    END AS temporal_membership_candidate
FROM orders_with_customer AS o
WHERE o.batch_id = :batch_id;
```

In this example, the `FAIL` branch should be viewed only as a **candidate** because it lacks a **`customer_history` readiness check**. Production requires guards on source/tenant/time range plus checks that versions do not overlap. An `EXISTS` returns `PASS` even when **two** versions are concurrently effective; that is a separate uniqueness/temporal consistency defect.

### 10.3. Parent Exists in Database Yet Was Deactivated

An FK can `PASS` because the customer code still exists in the table, yet business rules forbid new transactions from using customers with `deactivated_at < occurred_at`. Then:

- **Physical FK:** relationship exists in the database, violating no declared constraint.
- **Business reference validity:** can `FAIL` because the entity was no longer permitted to be referenced at business time.
- **Accuracy:** whether the customer was matched to the right person still requires independent evidence.

Never delete expired parents if historical transactions still need lookup; soft deletes, history, and reference policies must align with retention/audit requirements.

## 11. Reconciling Constraint Results with External DQ

### 11.1. A Comparison Table That Must Not Mix Denominators

Suppose during a time window:

- Upstream manifest expects **1,050** order lines.
- Ingestion receives **1,000** format-valid write attempts.
- The DB enforces constraints and **rejects 60 writes** due to one or more defects; **940** rows persist cleanly (assuming each write is one distinct row, no retries/UPSERTs, and all rows belong to the same cohort).
- Across the **940 persisted rows**, a conditional external rule returns: `PASS=850`, `FAIL=30`, `INSUFFICIENT_DATA=50`, `NOT_APPLICABLE=10`.

```text
source_arrival_coverage = 1,000 / 1,050 ≈ 95.24%
database_rejection_share = 60 / 1,000 = 6.00%

external_candidates = 850 + 30 + 50 = 930
external_decided = 850 + 30 = 880
external_decision_coverage = 880 / 930 ≈ 94.62%
external_pass_share_among_decided = 850 / 880 ≈ 96.59%
external_confirmed_failure_share = 30 / 930 ≈ 3.23%
```

Never add **60 DB rejects + 30 external FAILs** and divide by 940 as if they shared the same set, because the 60 rejected rows **are not inside the 940 persisted rows**. Also never report "96.59% of the entire source passed" because the external percentage covers only the **880 decided rows**, excluding 50 inconclusive, 10 not applicable, and 50 expected rows that never arrived.

**In reality**, one transaction can roll back multiple rows, retries/UPSERTs generate multiple writes for one event, or one operation triggers multiple rules. The example above assumes 1 request ↔ 1 row purely for illustration. Production KPIs should join by `ingest_attempt_id`, `raw_row_id`, `run_id`, idempotency key, and rule/version before comparing.

### 11.2. Recommended Measurements

| Metric | Unit and Denominator | Purpose |
| --- | --- | --- |
| `db_constraint_reject_attempts` | Operations rejected by DB over **all logged write operations**. | Measures early prevention; separate retries. |
| `db_rejected_distinct_records` | Distinct `raw_row_id`s rejected. | Avoids counting one retried record as multiple bad records. |
| `external_orphan_rows` | Child rows `FAIL`ing over eligible candidates for rule. | Sliced by tenant/source/period and readiness. |
| `external_parent_without_child` | Parents requiring children yet lacking them. | Do not put all parents in the denominator. |
| `reference_decision_coverage` | `(P+F)/(P+F+U)`. | Shows how many links reached a conclusion. |
| `arrival_coverage` | Arrived expected rows/event IDs / independent expected total. | Catches whole dropped sources/batches. |
| `unvalidated_constraint_count` | Constraints needing historical validation. | Monitors migration/validation progress. |
| `oldest_unresolved_age` | Age of `INSUFFICIENT_DATA` cases. | Prevents infinite "waiting for watermark." |
| `rule_execution_failure_count` | Checks hitting timeouts/technical failures. | Keep separate from data-quality failures. |

If the denominator is 0, return **indeterminate** or `NOT_APPLICABLE` per rule definition; never emit 100% merely because zero violating rows exist.

### 11.3. Aggregating P/F/U/N/A with PostgreSQL

Assume the system stores `dq_rule_results(run_id, rule_id, rule_version, raw_row_id, outcome)` with an appropriate unique key. An aggregation:

```sql
WITH counts AS (
    SELECT
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS p,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS f,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS u,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_APPLICABLE'
        ) AS a
    FROM dq_rule_results
    WHERE run_id = :run_id
      AND rule_id = 'ORDER_LINE_PARENT_EXISTS'
)
SELECT
    p, f, u, a,
    p + f + u AS candidates,
    ROUND((p + f)::numeric / NULLIF(p + f + u, 0), 4)
        AS decision_coverage,
    ROUND(f::numeric / NULLIF(p + f + u, 0), 4)
        AS confirmed_failure_share,
    ROUND(p::numeric / NULLIF(p + f, 0), 4)
        AS pass_share_decided
FROM counts;
```

This query counts only **recorded results**. Reconcile `COUNT(DISTINCT raw_row_id)` between raw input and rule outcomes to catch missing results or engine timeouts; otherwise a pipeline silently dropping 100 rows can produce an artificially high `PASS` rate.

## 12. Java 17: Implementing External Checks with Evidence Status

Applications can classify staging rows before inserting them into FK-protected tables. The Java 17 example checks **child → parent links** while preserving four independent outcomes:

```java
import java.util.Objects;
import java.util.Set;

public final class ExternalReferenceQuality {
    enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    record ParentKey(
        String tenantId,
        String sourceSystem,
        String orderId
    ) {}

    record Line(
        String rawRowId,
        String tenantId,
        String sourceSystem,
        String orderId,
        boolean relationshipRequired
    ) {}

    record VerifiedParentSnapshot(
        String snapshotVersion,
        boolean referenceComplete,
        Set<ParentKey> parentKeys
    ) {}

    record Evaluation(
        String ruleId,
        Outcome outcome,
        String reasonCode,
        ParentKey referenceKey
    ) {}

    static Evaluation checkParent(
        Line line, VerifiedParentSnapshot snapshot
    ) {
        Objects.requireNonNull(line, "line");
        Objects.requireNonNull(snapshot, "snapshot");

        if (!line.relationshipRequired() && isBlank(line.orderId())) {
            return new Evaluation(
                "ORDER_LINE_PARENT_EXISTS",
                Outcome.NOT_APPLICABLE,
                "OPTIONAL_REFERENCE_ABSENT", null
            );
        }

        if (isBlank(line.tenantId())
                || isBlank(line.sourceSystem())
                || isBlank(line.orderId())) {
            return new Evaluation(
                "ORDER_LINE_PARENT_EXISTS",
                Outcome.INSUFFICIENT_DATA,
                "REFERENCE_KEY_MISSING", null
            );
        }

        ParentKey key = new ParentKey(
            line.tenantId(), line.sourceSystem(), line.orderId()
        );
        if (!snapshot.referenceComplete()
                || snapshot.parentKeys() == null) {
            return new Evaluation(
                "ORDER_LINE_PARENT_EXISTS",
                Outcome.INSUFFICIENT_DATA,
                "VERIFIED_PARENT_SNAPSHOT_NOT_READY", key
            );
        }

        if (snapshot.parentKeys().contains(key)) {
            return new Evaluation(
                "ORDER_LINE_PARENT_EXISTS",
                Outcome.PASS,
                "PARENT_FOUND_IN_VERIFIED_SNAPSHOT", key
            );
        }
        return new Evaluation(
            "ORDER_LINE_PARENT_EXISTS",
            Outcome.FAIL,
            "PARENT_MISSING_AFTER_REFERENCE_READY", key
        );
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 12.1. Lessons from the Java Snippet

- `referenceComplete=true` must rest on evidence for the **exact tenant, source, snapshot, and period**. `VerifiedParentSnapshot` is simplified here: production needs scope fields validated before calling `checkParent`.
- `Set<ParentKey>` holds parent keys verified for the exact point in time, not an atemporal dump of all current customer/order IDs.
- An **optional relationship whose key is provided** still needs to point to a valid parent; `NOT_APPLICABLE` applies only when policy allows omitting the link and no key was declared.
- `relationshipRequired=true` with `orderId=null` returns `INSUFFICIENT_DATA` on the **lookup rule**; it can simultaneously `FAIL` the `ORDER_ID_REQUIRED` rule.
- Java's `String.isBlank()` and PostgreSQL's `BTRIM()` can differ on Unicode whitespace; normalize per contract and share cross-implementation tests so SQL and Java agree.
- The code checks existence—it **does not prevent concurrent writes**. Target-table FK/transaction constraints remain necessary whenever database writes allow them. Standalone check-then-insert is vulnerable to race conditions.
- For very large datasets or multi-worker setups, do not keep all parents in a `HashSet` per worker; use optimized lookups/joins and governed reference snapshots/versions. Bloom filters are only a pre-screen and cannot prove key absence.

### 12.2. Important Test Cases

| Condition | External Lookup | DB FK on Direct Insert into Constrained Table |
| --- | --- | --- |
| Complete key, parent exists in scope | `PASS` | Allowed by FK. |
| Complete key, parent absent, parent snapshot complete | `FAIL` | Rejects insert/update pointing to nonexistent parent. |
| Parent not synced yet, parent snapshot incomplete | `INSUFFICIENT_DATA` | May reject insert immediately if parent is not in target DB yet. |
| `order_id` missing, mandatory | `INSUFFICIENT_DATA` lookup; `FAIL` completeness | Rejected by `NOT NULL`. |
| Optional relationship and key omitted | `NOT_APPLICABLE` | FK may skip check if column is nullable, depending on definition. |
| Key points to parent in another tenant | `FAIL` when scope is right and ready | Composite FK rejects if no same-tenant parent exists. |
| Parent ID exists yet expired on business date | Temporal rule may `FAIL` | Standard FK typically lets it pass while ID exists. |
| `CONFIRMED` order has zero lines | Parent → child rule may `FAIL` | FK on order lines cannot reject because no child row exists. |
| Entire child batch fails to arrive | Manifest/arrival coverage must catch it | Zero bad writes exist for FK to reject. |

Do not treat DB rejection of a row awaiting a parent in an asynchronous source as a "confirmed business defect." **DB reject is an execution event**, whereas external `FAIL/INSUFFICIENT_DATA` is a **quality conclusion for a specific scope and evidence checkpoint**.

## 13. Designing Pipelines Combining Constraints and External QA

```mermaid
flowchart TD
    A["Producer + data contract + manifest"] --> B["Raw ingest, preserve payload & keys"]
    B --> C["Profiling, schema, nulls & duplicates"]
    C --> D["Reference snapshot + readiness/watermark"]
    D --> E["External DQ: domain, FK, temporal, parent-child"]
    E --> F{"Rule outcome"}
    F -->|PASS| G["Load curated DB with constraints"]
    F -->|FAIL| H["Quarantine / fix upstream / ticket"]
    F -->|INSUFFICIENT| I["Recheck per SLA; do not drop rows"]
    F -->|NOT_APPLICABLE| J["Record reason, run other rules"]
    G --> K["DB PK / UK / FK / CHECK protect transactions"]
    K --> L{"Write succeeded?"}
    L -->|Yes| M["Publish, monitoring & reconciliation"]
    L -->|DB reject| N["Capture constraint error and cause"]
    N --> H
    H --> O["Idempotent replay + recheck"]
    I --> O
    O --> D
    J --> M
```

**Note that this diagram is an illustrative architecture**; not every system routes every row through an external checker prior to insert. Some systems write raw/staging first, evaluate rules in batches, and gate curated publishing; some constraints apply only at the sink. The guiding principle remains: **prevent defects early when possible, validate contracted quality once evidence is sufficient, and never lose data or traceability when blocking**.

### 13.1. Error Logging and Action Decisions

For DB errors:

- Store **constraint name**, SQLSTATE, source, `raw_row_id`, `ingest_attempt_id`, and traceability fields; avoid exposing sensitive payloads in logs.
- Distinguish FK, unique, check, not-null, timeout, deadlock, and connection errors; infrastructure errors are not confirmed data defects.
- Never retry the same invalid payload infinitely. When parents arrive later by design, route to a time-bounded, idempotent recheck queue.

For external QA:

- Store `rule_id`, version, scope, `PASS/FAIL/U/N/A`, reason code, `reference_version`, watermark, `evaluated_at`, owner, and `recheck_at`.
- Quarantine when required by policy; low-criticality flows may allow **preliminary** publishing with warnings without hiding inconclusive states.
- Fix at the producer or via approved mappings; on replay, verify uniqueness/idempotency so duplicate transactions/rows are never created.

### 13.2. Sample Evidence Recorded for One Link

```yaml
run_id: "dq-20261210-1500"
dataset: "sales.stg_order_lines"
dataset_version: "orders-lines-20261210-1455"
record_key: "raw-L099"
tenant_id: "T1"
source_system: "WEB_A"
rule_id: "ORDER_LINE_PARENT_EXISTS"
rule_version: "2.0"
reference_dataset: "sales.verified_orders_snapshot"
reference_version: "orders-20261210-1450"
reference_watermark: "2026-12-10T14:50:00+07:00"
reference_complete: false
outcome: "INSUFFICIENT_DATA"
reason_code: "VERIFIED_PARENT_SNAPSHOT_NOT_READY"
execution_status: "SUCCEEDED"
evaluated_at: "2026-12-10T15:00:00+07:00"
owner: "sales-data-platform"
recheck_at: "2026-12-10T15:10:00+07:00"
```

Never record `FAIL` when `reference_complete=false` merely because an anti-join found no parent. Timestamps above are **illustrative assumptions**, not default SLAs. Keep evidence both before and after reference arrival to track wait durations and source latency.

### 13.3. Aggregate Status and Publication Decisions

A batch can contain:

- `FAIL` from confirmed orphan links.
- `INSUFFICIENT_DATA` because a source has not finalized.
- `PASS` for reconciled portions.
- `NOT_APPLICABLE` for optional relationships omitting keys.

A **zero-tolerance** aggregation rule may prioritize `FAIL` over `INSUFFICIENT_DATA`, while other datasets accept small thresholds. Owners must explicitly define severity, blocking scope, and thresholds. Never emit `PASS` just because `MAX(updated_at)` is recent or DB error counts are near zero.

## 14. Common Traps When Choosing Between Constraints and External QA

| Trap | Consequence | Remedy |
| --- | --- | --- |
| "Source DB has FKs, so warehouse definitely has no orphans." | Misses CDC, mapping, staging, and late-parent defects. | Re-verify at target with proper snapshot and readiness. |
| "Anti-join returned 0 rows, so entire source is clean." | Whole child or parent table may be missing. | Manifests, expected IDs, arrival coverage, and key checks. |
| "If parent hasn't arrived yet, child is definitely defective." | False alarms on asynchronous sources. | Record U, await watermark and deadline; track SLA separately. |
| "Joining on `order_id` alone is enough." | Cross-matches tenants/sources, causing false PASS. | Composite business keys and exact scope. |
| "FK guarantees every parent has a child." | Misses parents lacking mandatory links. | Conditional parent → child rules with min cardinality. |
| "Constraint was just added, so all legacy data passes." | Misses unvalidated legacy rows. | Check `convalidated`; run `VALIDATE CONSTRAINT` appropriately. |
| "`CHECK(x > 0)` also forbids `NULL`." | Missing data slips through. | `NOT NULL` and separate completeness checks. |
| "Unique constraints always block rows with NULL keys." | Missing keys and duplicates get hidden. | Understand NULL semantics; design keys and `NOT NULL`. |
| "Hourly external checks replace DB FKs." | Race conditions and bad writes between checks. | Enforce synchronous invariants in transactions whenever possible. |
| "Parent key exists, so historical link is valid." | Ignores effective windows, soft deletes, and versions. | Temporal/as-of quality checks. |
| "One DB rejection equals one new defective record." | Retries inflate defect counts. | `raw_row_id`, idempotency keys, distinguish attempts from records. |
| "Checker timeout is a data violation." | False FAIL counts and wrong remediation. | Track `execution_status` separately; keep U for unrun checks. |

## 15. Hands-On Exercises

### Exercise 1 — Correctly Assigning Constraint Responsibilities

Given `orders` with a PK and `order_lines` with an FK to orders. Evaluate these scenarios:

| Scenario | Does FK Prevent It Automatically? | Additional Check Needed |
| --- | --- | --- |
| Line points to an order ID absent from DB | **Yes**, if FK is enforced and key is not exempted by NULL. | Retain insert error to reconcile late parents in streaming. |
| `CONFIRMED` order has zero lines | **No**. | Conditional parent → child rule. |
| Line points to existing order that expired at event time | Usually **not** with a simple key FK alone. | Temporal/lifecycle validity. |
| Another tenant's orders batch was dropped in warehouse | **No**, since source FKs do not protect downstream pipelines. | Manifest, warehouse anti-join, and readiness. |
| Line has `order_id = NULL` on a nullable FK | Potentially **not**, depending on FK NULL semantics. | `NOT NULL`/completeness per contract. |

### Exercise 2 — Explaining `CHECK` with `NULL`

Schema:

```sql
CREATE TABLE q (
    quantity integer CHECK (quantity > 0)
);
```

**Question:** Can a row with `quantity = NULL` be inserted? How do you enforce always having a positive quantity?

**Answer:** `NULL` can be inserted under this `CHECK` because `quantity > 0` evaluates to `UNKNOWN`, not `FALSE`. Use `quantity integer NOT NULL CHECK(quantity > 0)`. In the DQ store, still separate **missing** and **out-of-range** metrics to pinpoint causes.

### Exercise 3 — Late-Arriving Parents

At 09:00 line `L500` references `O500`; parent snapshot covers only through 08:55. At 09:03 the snapshot finalizes through 09:00 and `O500` exists.

**Question:** Should an anti-join at 09:00 alone mark L500 `FAIL`? What is the conclusion after 09:03?

**Answer:** Not yet. Before snapshot readiness, mark `INSUFFICIENT_DATA` and schedule recheck. After 09:03, if tenant/source/period keys align, mark `PASS` on the existence rule. If the target DB's FK blocked the insert earlier, log the **DB reject** separately and replay idempotently once the parent arrives.

### Exercise 4 — Calculating Rates Accurately

An external rule returns `P=720`, `F=30`, `U=40`, `A=10`. An ingestion gate rejected 20 write attempts; assume the rule outcomes above cover only the **800 rows that entered staging**, excluding those 20 attempts.

```text
candidate_rows = 720 + 30 + 40 = 790
decided_rows = 720 + 30 = 750
decision_coverage = 750 / 790 ≈ 94.94%
pass_share_decided = 720 / 750 = 96%
confirmed_failure_share_candidates = 30 / 790 ≈ 3.80%
```

**Question:** May you add the 20 DB reject attempts to the 30 external `FAIL`s and divide by 800?

**Answer:** No. The two input sets and measurement units differ; attempts may include retries. Join by key within the same cohort, separate `record` from `attempt`, and only then build combined reports.

### Exercise 5 — Adding Point-in-Time Rules

Given `customer_history`:

```text
customer_id: C100
version_1: [2026-01-01, 2026-06-01)
version_2: [2026-06-01, 2027-01-01)
```

Two orders dated May 15, 2026 and August 15, 2026 both carry `customer_id=C100`.

**Answer:** Both can validly reference C100, yet the May order must link to version 1 and the August order to version 2, matching tenant/source and reference readiness. A plain FK to `customer_id` does not prove historical joins are right. If two versions overlap, also check uniqueness/temporal consistency.

### Exercise 6 — Designing Paired Constraint–External DQ Checks

Build a matrix for `orders`, `order_lines`, and `payments` covering:

1. DB-level constraints blocking missing keys, duplicates, and children referencing nonexistent parents.
2. External rules verifying `CONFIRMED` orders have lines and `PAID` orders have status-consistent transactions under agreed semantics.
3. Manifests checking full event/line/payment arrival from sources within SLA.
4. `P/F/U/N/A` outcomes, denominators, and handling when references are unready.
5. Tests for `NULL` keys, cross-tenant links, soft-deleted parents, historical versions, retries, and one parent with many valid children.

**Hint:** Separate **existence constraints** from **payment amount accuracy**. One order can have multiple valid capture transactions, so "must have at least one captured payment" does not mean "must have strictly one payment."

### Exercise 7 — True/False Statements

| Statement | True/False | Explanation |
| --- | --- | --- |
| "If the source database has FKs, warehouse data is guaranteed orphan-free." | **False** | CDC/ETL/late references can cause target drift from source. |
| "A DB FK inside a single transaction is a great way to block parentless children." | **True** | When declared/enforced on the right scope and keys. |
| "`CHECK(x >= 0)` always rejects `NULL`." | **False** | `CHECK` lets `UNKNOWN` pass; `NOT NULL` is required. |
| "An FK from child to parent guarantees the parent has at least one child." | **False** | Needs a conditional reverse-direction rule. |
| "Delayed external DQ can replace all DB constraints with equal safety." | **False** | Fails to protect atomic transactions and intervals between runs. |
| "An anti-join showing missing parents may lack proof if parent source is unsynced." | **True** | Requires readiness/watermarks. |
| "A newly added `NOT VALID` constraint may not certify legacy data meets the FK." | **True** | Must validate the constraint per DB workflow. |
| "Zero defects over zero received rows proves 100% source quality." | **False** | Needs manifest/expected coverage. |
| "DB reject counts and external FAIL counts can have different denominators." | **True** | One measures attempts/transactions, the other persisted records. |
| "An existing parent key proves the link is valid at every timestamp." | **False** | Needs version, lifecycle, and temporal checks. |

## 16. Key Takeaways

- **Database constraints** protect invariants enforceable **synchronously inside the database**: `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, and `FOREIGN KEY`. Understand `NULL` semantics, validation states, transactions, and composite keys.
- **External data-quality checks** do more than "re-check FKs": they reconcile cross-system links, **parents missing children, point-in-time versions, late-arriving data, missing batches, business rules, and SLAs**, complete with per-run evidence.
- **A missing reference alone does not prove an orphan.** You need exact `tenant/source/as-of`, snapshot versions, and reference readiness; keep `INSUFFICIENT_DATA` while evidence is lacking, and assign `FAIL` only for confirmed violations.
- Measure and report **DB rejected attempts**, **distinct records**, **external P/F/U/N/A**, denominators, arrival coverage, and wait ages **separately**. Never claim 100% pass from zero errors on an empty set.
- Combine **profiling, DB constraints, PostgreSQL/Java, pipeline monitoring, quarantine/recheck/idempotent replay**, and the dimensions **completeness, validity, accuracy, consistency, uniqueness, and timeliness** to ensure safe and trustworthy data.
