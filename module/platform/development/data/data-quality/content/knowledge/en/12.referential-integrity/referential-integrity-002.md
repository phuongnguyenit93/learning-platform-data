# Detecting Orphan Records and Missing Relationships

> **Chapter:** Referential Integrity  
> **Module:** DATA_QUALITY  
> **Objective:** Define and detect **orphan records** and **missing required relationships**, design composite keys and temporal conditions, distinguish confirmed defects from late-arriving reference data, compute metrics with proper denominators, and handle them in pipelines with PostgreSQL/Java.

## 1. A Valid Key Does Not Guarantee an Existing Entity

Suppose a sales platform has the following datasets:

- `orders_current`: one row per finalized **order**, keyed by `(tenant_id, source_system, order_id)`.
- `order_lines`: each row is an **order line item**, containing a reference key to the order.
- `payments`: payment transactions for an order. One order may have **multiple** transactions.

Consider the observed data:

| Table | Record Key | Reference Key | Notes |
| --- | --- | --- | --- |
| `orders_current` | `O100` | — | Order exists. |
| `order_lines` | `L001` | `order_id=O100` | Matching parent order exists. |
| `order_lines` | `L002` | `order_id=O999` | Parent order not found yet. |
| `orders_current` | `O200` | — | Order confirmed, but no line items seen yet. |
| `payments` | `P010` | `order_id=O100` | Payment references valid order. |
| `payments` | `P011` | `order_id=O888` | Paid order not seen yet. |

Two distinct questions arise:

1. **From child to parent:** `L002` references `O999`; **does order O999 exist in a trusted parent source?** If not, `L002` may be an **orphan record**.
2. **From parent to mandatory relationship:** Must `O200` have **at least one order line** at this stage? If so, and the order lines source is complete, `O200` is **missing a required relationship**.

Looking at a properly formatted `order_id` alone cannot answer these two questions. The existence of a **semantic relationship** must be verified by key, scope, point in time, and source evidence.

## 2. What Is Referential Integrity?

**Referential integrity** is the requirement that relationships between records/entities are maintained according to a data contract: reference keys must point to permitted targets, and relationships required by business rules must actually be present.

In relational terms:

- **Parent/reference table** holds the referenced entity, such as orders.
- **Child/dependent table** holds the foreign key or link to the parent entity, such as an order line containing `order_id`.
- **Foreign/business reference key** can consist of multiple columns, not just a single `id`.
- **Conditional relationships** may only be mandatory once a certain status is confirmed; for instance, a `PAID` card order may require a reconciled `CAPTURED` transaction under the agreed policy.

A rule definition must answer:

| Question | Example |
| --- | --- |
| What is each table's **grain**? | One current order, one line item, or one status event? |
| What **scope** does the link belong to? | By tenant and source, or organization-wide? |
| Which key identifies the parent? | `(tenant_id, source_system, order_id)`. |
| Is the relationship **mandatory or optional**? | Order lines require an order; coupon codes may be left blank. |
| At **what time** must parent and child be reconciled? | Same snapshot/cutoff period or same effective time. |
| When is the reference source considered **complete**? | Manifest, watermark, snapshot version, or book-closing mechanism. |
| If parent/child is missing, what is the consequence? | Wait, alert, quarantine, or block publish. |

A foreign key declared in a database is a useful tool, but it does not replace comprehensive data quality controls across **cross-system, temporal, conditional-status, and late-arriving** scenarios.

## 3. Three Easily Confused Defects: Missing Key, Orphan, and Missing Relationship

### 3.1. Missing Reference Key

An order line has `order_id = NULL`, `''`, or a whitespace-only string. If `order_id` is mandatory, this is a **reference-key completeness defect**.

When the key is missing, the check "does a parent order exist?" lacks a trustworthy key to look up. You can record:

- `ORDER_LINE_ORDER_ID_REQUIRED = FAIL`.
- `ORDER_LINE_PARENT_EXISTS = INSUFFICIENT_DATA`.

Do not treat `NULL` as a nonexistent parent order code and lump it together with orphans that actually have valid keys.

### 3.2. Orphan Record

An order line has a **known and in-scope** `order_id = 'O999'`, yet no order with the same composite key exists in the parent set **verified as complete at the reconciliation checkpoint**.

In that case, `ORDER_LINE_PARENT_EXISTS = FAIL` with a reason such as `PARENT_NOT_FOUND_AFTER_REFERENCE_READY`.

If the parent table is **partially loaded**, so we do not yet know whether O999 exists at the source, `INSUFFICIENT_DATA` is a more accurate outcome. **Not finding a record in a half-loaded copy** is not equivalent to proving a true orphan.

### 3.3. Missing Required Relationship from the Parent Side

An order `O200` may have **0, 1, or more** order lines depending on its lifecycle. If the contract states that a `CONFIRMED` order must have at least one line item, we need a different rule:

```text
IF order_status = CONFIRMED
THEN EXISTS at least one order_line belonging to this order
```

This is **not** a check that every order line has a parent order; it is a **minimum relationship cardinality** constraint from the order's side.

| Data / Condition | Conclusion |
| --- | --- |
| Order line has order code, parent exists in proper scope and period | `PASS` for child → parent rule. |
| Order line has order code, parent definitely absent after source close | `FAIL` orphan. |
| Order line missing mandatory order code | `FAIL` completeness; parent-existence rule has insufficient data. |
| Confirmed order must have lines; line source finalized yet none exist | `FAIL` missing required parent → child relationship. |
| Order still `DRAFT` and policy does not require lines | `NOT_APPLICABLE` for "confirmed must have line" rule. |
| Order requires lines but line source has not synced yet | `INSUFFICIENT_DATA`, monitor until deadline. |

Do not collapse all of these into a single `is_orphan` column: different names and root causes lead to different remediation actions.

## 4. Valid Reference Keys Must Reflect Context

### 4.1. Composite Keys and Tenant/Source

Suppose both WEB_A and POS_B have an order `O100`. If an order line belongs to POS_B yet the query only joins on `order_id`, a WEB_A order could be mistakenly accepted as a valid parent.

**Wrong scope:**

```sql
-- Wrong if order_id is not globally unique.
SELECT l.line_id, p.order_id
FROM order_lines AS l
LEFT JOIN orders_current AS p
  ON p.order_id = l.order_id;
```

**Correct under the illustrative contract:**

```sql
SELECT l.line_id, p.order_id
FROM order_lines AS l
LEFT JOIN orders_current AS p
  ON p.tenant_id = l.tenant_id
 AND p.source_system = l.source_system
 AND p.order_id = l.order_id;
```

If the parent has multiple rows for the same composite key due to a **uniqueness defect**, the `JOIN` can also multiply child rows. Parent table uniqueness must be checked independently; never use `DISTINCT` to hide broken relationships.

### 4.2. Key Normalization Must Not Alter Meaning

Some linking errors stem from encoding or formatting differences:

- `'O001'` and `'001'` may represent two different code schemes.
- `'C001 '` has trailing whitespace; whether `TRIM` is valid is not for SQL to decide unilaterally.
- Code `'000123'` is a text identifier; casting to integer `123` strips significant leading zeros.
- Case sensitivity and collation can affect comparisons.
- Keys from multiple tenants may collide in string value, yet refer to the same entity only when an approved mapping exists.

Only apply normalization rules from a **versioned data contract**, preserving raw values when needed for traceability. A `COALESCE(id, 'UNKNOWN')` to fill missing keys can falsely join many distinct records onto a single dummy parent.

### 4.3. Existence at the Right Version / Point in Time

In a historical reference table like `customer_versions` or `product_prices`, the same code has multiple effective versions. The customer for a June 01 order must match the **version effective on June 01**, not necessarily the current version.

For example:

```text
customer_id = C10
version 1: [2026-01-01, 2026-07-01)
version 2: [2026-07-01, infinity)
```

A June 15 order needs version 1; a July 15 order needs version 2. Checking only `current_flag = true` can flag valid historical links as false orphans.

Effective intervals commonly use **`valid_from <= timestamp < valid_to`**, with `valid_to = NULL` representing no end date. You must check **active-version uniqueness and overlapping intervals**; finding two parents effective simultaneously is a separate error, so not every `EXISTS` match proves the relationship is completely clean.

### 4.4. Soft Deletes and Entity Lifecycle

A parent may still have a row yet be marked `deleted_at` or `is_active=false`. Rules must specify:

- May historical links point to a soft-deleted parent?
- May a current transaction point to an inactive customer?
- Does a "deleted" parent actually disappear from snapshots, or is it retained for audit?

**Physical existence** differs from **lifecycle-valid existence**. `EXISTS(parent)` only checks key existence; checking whether a parent is still allowed to be referenced requires additional conditions on status, effectiveness, and policy.

## 5. Missing Reference: True Defect or Late-Arriving Data?

In asynchronous pipelines, a child can arrive **before its parent**:

```text
09:00:00  Source creates order O999.
09:00:02  Order line L002 arrives in order_lines stream.
09:00:05  Rule lookup in orders_current does not find O999 yet.
09:00:20  Parent record O999 finally arrives in pipeline.
```

At 09:00:05, an SQL rule checking only currently loaded tables would flag O999 as "nonexistent," when in reality it is merely **differential sync lag**, insufficient to conclude an orphan.

### 5.1. A Reliable Reconciliation Rule Requires Deadlines and Evidence

Minimum design:

1. Record the child's **business timestamp** (`event_time` or `effective_at`).
2. Identify the **parent period/snapshot** against which the rule must reconcile.
3. Verify the **source watermark/manifest** confirming the parent is complete through that period.
4. Define a contractual **deadline/grace period**; waiting is allowed before the deadline.
5. After the deadline, if the parent source is complete and the key does not exist, conclude `FAIL`.
6. If past the deadline yet lacking evidence that the parent source is complete, record `INSUFFICIENT_DATA` for the parent-existence rule and **`FAIL` on a separate SLA/telemetry rule** per policy.

Never automatically treat all records missing a parent as valid: you need retries, an owner, `recheck_at`, pending counts, and wait-age limits.

### 5.2. Why Relying Only on `MAX(updated_at)` Is Not Enough

A new parent record arriving at 09:10 can advance `MAX(updated_at)` even though O999 still has not arrived. A watermark used for reconciliation must carry **source-coverage semantics**: data arrived for the right scope and period; if the source has sequence or partition gaps, the maximum timestamp does not certify completeness.

If an entire parent batch fails to arrive, an anti-join can flag nearly **every child as an orphan**. **Reference readiness** must be checked before enabling data-blocking rules.

## 6. Outcome Classification Flow

```mermaid
flowchart TD
    A["Child record + reference key + policy"] --> B{"Is relationship mandatory in this state?"}
    B -->|No, and no link declared| C["NOT_APPLICABLE"]
    B -->|Unclear| D["INSUFFICIENT_DATA: verify scope"]
    B -->|Yes, or optional key provided| E{"Is reference key complete?"}
    E -->|No| F["FAIL mandatory key rule or U parent lookup rule"]
    E -->|Yes| G{"Is reference in matching snapshot/version?"}
    G -->|Yes| H["PASS relationship; also check uniqueness, lifecycle"]
    G -->|No| I{"Is reference complete for target period?"}
    I -->|No| D
    I -->|Yes| J["FAIL: ORPHAN_CONFIRMED"]
    D --> K["Record reason, owner, recheck_at"]
```

This is general logic. You can also include an **`INVALID_REFERENCE_KEY`** branch for malformed keys or cross-tenant mapping issues; schema/validity status can be a separate `FAIL`, while the relationship on the transformed key is evaluated afterward.

### 6.1. Distinguishing Rule Outcomes from Execution Status

| Outcome Type | Meaning | Must Not Be Confused With |
| --- | --- | --- |
| `PASS` | Relationship verified under **rule, scope, and point in time**. | Does not prove all parent attributes are accurate. |
| `FAIL` | Missing parent/mandatory relationship confirmed, or explicit policy violation. | Not any empty lookup while source is incomplete. |
| `INSUFFICIENT_DATA` | Key, applicability status, reference source, or watermark insufficient to conclude. | Not an implicit `PASS` or `FAIL`. |
| `NOT_APPLICABLE` | Record has evidence placing it outside the specific relationship rule's scope. | Does not exempt from other rules. |
| `execution_status` | Job's `SUCCEEDED/TIMED_OUT/FAILED_TO_READ`. | Not a data quality label. |

A record can **`FAIL` completeness** because the child key is missing, while simultaneously getting **`INSUFFICIENT_DATA`** on the parent-existence rule. Keeping outcomes independent helps the owner pick the right remediation.

## 7. PostgreSQL: Detecting Orphan Records with Anti-Joins

Suppose we have:

```text
orders_current(
    tenant_id text,
    source_system text,
    order_id text,
    order_status text
)

order_lines(
    batch_id text,
    tenant_id text,
    source_system text,
    line_id text,
    order_id text,
    line_amount_minor bigint
)
```

For a **finalized snapshot** and valid parent keys, each order line must have an order with matching `tenant_id + source_system + order_id`. Placeholders `:batch_id` and `:run_id` are application/driver parameters, not automatic PostgreSQL SQL variables.

### 7.1. Quick Inspection with `LEFT JOIN`

```sql
SELECT
    l.batch_id,
    l.tenant_id,
    l.source_system,
    l.line_id,
    l.order_id
FROM order_lines AS l
LEFT JOIN orders_current AS p
  ON p.tenant_id = l.tenant_id
 AND p.source_system = l.source_system
 AND p.order_id = l.order_id
WHERE l.batch_id = :batch_id
  AND p.order_id IS NULL;
```

This is a **list of unmatched rows** in the queried snapshot, **insufficient to assert confirmed orphans**:

- Rows with `l.order_id IS NULL` also appear even though the primary defect is a missing key.
- If the parent is not fully synced, the result produces **false positives**.
- If the composite key omits tenant or scope, it can **miss** orphans.
- If the parent table has duplicate keys, **matched** rows can be multiplied when pulling details.

Treat this query as **initial exploration**. To classify each record, use explicit existence results and readiness flags.

### 7.2. Using `NOT EXISTS` with Key Guards

```sql
SELECT
    l.batch_id,
    l.tenant_id,
    l.source_system,
    l.line_id,
    l.order_id
FROM order_lines AS l
WHERE l.batch_id = :batch_id
  AND l.tenant_id IS NOT NULL
  AND NULLIF(BTRIM(l.tenant_id), '') IS NOT NULL
  AND l.source_system IS NOT NULL
  AND NULLIF(BTRIM(l.source_system), '') IS NOT NULL
  AND l.order_id IS NOT NULL
  AND NULLIF(BTRIM(l.order_id), '') IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM orders_current AS p
      WHERE p.tenant_id = l.tenant_id
        AND p.source_system = l.source_system
        AND p.order_id = l.order_id
  );
```

`NOT EXISTS` avoids multiplying child rows when parents have duplicate keys and clearly expresses "no parent exists." However, it **does not verify parent completeness**. Only call returned rows true orphans if the parent snapshot is trustworthy at the reconciliation checkpoint.

Do not arbitrarily use `NOT IN (SELECT order_id FROM orders_current)`: a subquery containing `NULL` causes three-valued logic to yield unexpected results; moreover, a single-column `order_id` may not be globally unique.

### 7.3. Classifying P/F/U When Reference Readiness Is Known

Suppose a table `dq_reference_readiness` has **exactly one row** per `(run_id, tenant_id, source_system, reference_dataset)`, with `is_complete` verified by manifest/watermark. For example:

```text
dq_reference_readiness(
    run_id text,
    tenant_id text,
    source_system text,
    reference_dataset text,
    is_complete boolean
)
```

For the rule **every order line must have a parent order**, the outcome is:

```sql
WITH assessed AS (
    SELECT
        l.batch_id,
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
            WHEN r.is_complete IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN EXISTS (
                SELECT 1
                FROM orders_current AS p
                WHERE p.tenant_id = l.tenant_id
                  AND p.source_system = l.source_system
                  AND p.order_id = l.order_id
            ) THEN 'PASS'
            ELSE 'FAIL'
        END AS outcome
    FROM order_lines AS l
    LEFT JOIN dq_reference_readiness AS r
      ON r.run_id = :run_id
     AND r.tenant_id = l.tenant_id
     AND r.source_system = l.source_system
     AND r.reference_dataset = 'orders_current'
    WHERE l.batch_id = :batch_id
)
SELECT *
FROM assessed
ORDER BY tenant_id, source_system, line_id;
```

**Design note:** when the parent table has not been certified complete, the rule returns `INSUFFICIENT_DATA` even if a key match happens to exist; this is a **conservative** choice to avoid declaring an unverified snapshot valid. A policy could allow `PASS` for an individually verified parent, but that requires explicit record-level membership and effective-time evidence.

When `is_complete = true` and no parent is found, `FAIL` applies to the child → parent relationship. However, the `is_complete` flag must apply to **the child's exact time period**; if readiness is source-wide without covering each tenant/partition, completeness must not be inferred.

Keep the **mandatory key** rule separate: a row missing `order_id` can simultaneously record `FAIL` completeness and `INSUFFICIENT_DATA` referential lookup.

### 7.4. Grouping Counts and Computing Denominators

```sql
WITH assessed AS (
    SELECT
        l.tenant_id,
        l.source_system,
        CASE
            WHEN l.tenant_id IS NULL OR BTRIM(l.tenant_id) = ''
              OR l.source_system IS NULL OR BTRIM(l.source_system) = ''
              OR l.order_id IS NULL OR BTRIM(l.order_id) = ''
                THEN 'INSUFFICIENT_DATA'
            WHEN r.is_complete IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN EXISTS (
                SELECT 1 FROM orders_current AS p
                WHERE p.tenant_id = l.tenant_id
                  AND p.source_system = l.source_system
                  AND p.order_id = l.order_id
            ) THEN 'PASS'
            ELSE 'FAIL'
        END AS outcome
    FROM order_lines AS l
    LEFT JOIN dq_reference_readiness AS r
      ON r.run_id = :run_id
     AND r.tenant_id = l.tenant_id
     AND r.source_system = l.source_system
     AND r.reference_dataset = 'orders_current'
    WHERE l.batch_id = :batch_id
),
counts AS (
    SELECT
        tenant_id,
        source_system,
        COUNT(*) AS observed_line_rows,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS pass_rows,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS orphan_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS unresolved_rows
    FROM assessed
    GROUP BY tenant_id, source_system
)
SELECT
    *,
    pass_rows + orphan_rows AS decided_rows,
    ROUND(
        pass_rows::numeric /
        NULLIF(pass_rows + orphan_rows, 0), 4
    ) AS referential_pass_share_among_decided,
    ROUND(
        (pass_rows + orphan_rows)::numeric /
        NULLIF(observed_line_rows, 0), 4
    ) AS decision_coverage,
    ROUND(
        orphan_rows::numeric /
        NULLIF(observed_line_rows, 0), 4
    ) AS confirmed_orphan_share_observed
FROM counts
ORDER BY tenant_id, source_system;
```

Because this rule applies to **all lines**, there is no `NOT_APPLICABLE`. An **optional** or **conditional** relationship rule must produce `NOT_APPLICABLE` separately. The calculation above only measures **received line rows**; it does not detect an entire missing line batch, so upstream manifest reconciliation is required.

**Important:** if `dq_reference_readiness` has duplicate keys, the `LEFT JOIN` will multiply result rows and skew every ratio. Enforce uniqueness/constraints on the evidence table. Line rows with blank `tenant_id` or `source_system` are grouped separately; never treat a `NULL` group as a valid tenant.

## 8. PostgreSQL: Detecting Missing Required Relationships from the Parent

Example: a `CONFIRMED` order must have **at least one** order line once the order lines source is finalized. A `DRAFT` order is not yet bound by this rule.

A preliminary check:

```sql
SELECT
    p.tenant_id,
    p.source_system,
    p.order_id
FROM orders_current AS p
WHERE p.order_status = 'CONFIRMED'
  AND NOT EXISTS (
      SELECT 1
      FROM order_lines AS l
      WHERE l.tenant_id = p.tenant_id
        AND l.source_system = p.source_system
        AND l.order_id = p.order_id
  );
```

This is a **list of CONFIRMED orders with no observed line items**, not automatically confirmed defects. If `order_lines` is still loading or only one batch outside `orders_current`'s scope is being read, the list can produce false positives.

### 8.1. Conditional Rules and Child Table Readiness

Assume `dq_reference_readiness` also has a row for `reference_dataset='order_lines'`, confirming the line set for the check period is complete.

```sql
SELECT
    p.tenant_id,
    p.source_system,
    p.order_id,
    p.order_status,
    CASE
        WHEN p.order_status = 'DRAFT'
            THEN 'NOT_APPLICABLE'
        WHEN p.order_status IS NULL
          OR p.order_status NOT IN ('DRAFT', 'CONFIRMED')
            THEN 'INSUFFICIENT_DATA'
        WHEN r.is_complete IS DISTINCT FROM TRUE
            THEN 'INSUFFICIENT_DATA'
        WHEN EXISTS (
            SELECT 1
            FROM order_lines AS l
            WHERE l.tenant_id = p.tenant_id
              AND l.source_system = p.source_system
              AND l.order_id = p.order_id
        ) THEN 'PASS'
        ELSE 'FAIL'
    END AS required_line_relationship_outcome
FROM orders_current AS p
LEFT JOIN dq_reference_readiness AS r
  ON r.run_id = :run_id
 AND r.tenant_id = p.tenant_id
 AND r.source_system = p.source_system
 AND r.reference_dataset = 'order_lines';
```

**The illustrative model only includes `DRAFT` and `CONFIRMED`.** Other statuses are routed to `INSUFFICIENT_DATA` because applicability is not specified for them, not because they are always exempt. If the business requires `PAID` / `SHIPPED` orders to also have lines, add the exact statuses and policy version.

This checks **having at least one line**; it does not prove line amounts sum to the order total, quantities are correct, or lines are non-duplicate. Those belong to independent accuracy/consistency/uniqueness rules.

### 8.2. Payment Relationships: One-to-Many, Not Exactly One

For card payments, assume the contract requires a `PAID` order to have **at least one** reconciled `CAPTURED` transaction. An order can have multiple capture attempts under policy, so do not use `COUNT(payments)=1` as a general condition.

```sql
SELECT
    o.tenant_id, o.source_system, o.order_id,
    CASE
        WHEN o.payment_method = 'CASH'
          OR o.order_status IN ('DRAFT', 'CANCELLED')
            THEN 'NOT_APPLICABLE'
        WHEN o.payment_method IS NULL
          OR o.order_status IS NULL
          OR o.payment_method <> 'CARD'
          OR o.order_status <> 'PAID'
            THEN 'INSUFFICIENT_DATA'
        WHEN pr.is_complete IS DISTINCT FROM TRUE
            THEN 'INSUFFICIENT_DATA'
        WHEN EXISTS (
            SELECT 1
            FROM payments AS t
            WHERE t.tenant_id = o.tenant_id
              AND t.source_system = o.source_system
              AND t.order_id = o.order_id
              AND t.payment_status = 'CAPTURED'
        ) THEN 'PASS'
        ELSE 'FAIL'
    END AS required_payment_link_result
FROM orders_current AS o
LEFT JOIN dq_reference_readiness AS pr
  ON pr.run_id = :run_id
 AND pr.tenant_id = o.tenant_id
 AND pr.source_system = o.source_system
 AND pr.reference_dataset = 'payments';
```

**Assumptions to lock down:** `PAID` means funds actually collected, `CAPTURED` is valid evidence, `payment_method` only uses agreed values, and the payments source for the same tenant and period is complete. Methods like `BANK_TRANSFER`, `WALLET`, or status `REFUNDED` must be handled under separate policies. The example returns `INSUFFICIENT_DATA` for unspecified branches instead of exempting them automatically.

Notably, having a `CAPTURED` transaction **does not prove the amount matches**. This rule only checks **link existence**; amounts, multi-transaction sums, and refunds must be reconciled in separate accuracy/consistency rules.

## 9. Checking Versioned and Effective-Time Relationships

A historical reference table `customer_versions(tenant_id, source_system, customer_id, valid_from, valid_to)`. An order event `order_events` has `customer_id` and `occurred_at`.

If the rule requires the customer to exist **at the time the order occurred**, check:

```sql
SELECT
    e.tenant_id,
    e.source_system,
    e.order_id,
    e.customer_id,
    e.occurred_at,
    CASE
        WHEN e.customer_id IS NULL
          OR NULLIF(BTRIM(e.customer_id), '') IS NULL
          OR e.occurred_at IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN EXISTS (
            SELECT 1
            FROM customer_versions AS c
            WHERE c.tenant_id = e.tenant_id
              AND c.source_system = e.source_system
              AND c.customer_id = e.customer_id
              AND e.occurred_at >= c.valid_from
              AND (c.valid_to IS NULL OR e.occurred_at < c.valid_to)
        ) THEN 'PASS'
        ELSE 'FAIL'
    END AS temporal_reference_candidate
FROM order_events AS e
WHERE e.batch_id = :batch_id;
```

**This is still only a `FAIL` candidate**, because the example lacks a guard verifying that **`customer_versions` is completely synced** up to the event timestamp. In production, add a readiness flag by source/tenant/time range as in Section 7.3 before concluding `FAIL`.

For optional relationships, `customer_id IS NULL` can be exempted (`NOT_APPLICABLE`), yet **a provided `customer_id` value** must still be checked if the contract specifies that optional references must be valid when used.

Beyond parent existence, verify **no two effective versions overlap** for the same customer, and `valid_from < valid_to` whenever `valid_to` is non-NULL. If two versions match simultaneously, `EXISTS` still returns `PASS` for existence, yet the system has an independent **uniqueness/validity defect**.

## 10. Database Constraints: Prevention Without Replacing Monitoring

### 10.1. Foreign Keys and Primary Keys in the Same Database

For transactional tables residing in **the same PostgreSQL database** that can be directly enforced:

```sql
CREATE TABLE parent_orders (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    order_id text NOT NULL,
    order_status text NOT NULL,
    PRIMARY KEY (tenant_id, source_system, order_id)
);

CREATE TABLE order_lines_fk_example (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    line_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY (tenant_id, source_system, line_id),
    CONSTRAINT fk_line_order
        FOREIGN KEY (tenant_id, source_system, order_id)
        REFERENCES parent_orders (tenant_id, source_system, order_id)
);
```

**Effect:** the database rejects inserting/updating a child row pointing to a parent key that does not exist under active constraints. Composite keys must match tenant/source semantics; never force every system to use globally unique `order_id` values.

**Limitations:**

- Default PostgreSQL FKs use semantics equivalent to `MATCH SIMPLE`: if **one child key component is `NULL`**, the referential check may not be enforced as the designer expects. Always put `NOT NULL` on all mandatory components to enforce completeness separately.
- An FK guarantees parent key existence in the **current database state**; it does not prove the parent is semantically valid, active at event time, or complete in another source.
- An FK **does not ensure a parent has at least one child**; that is a reverse-direction rule requiring business/transaction checks or separate mechanisms.
- In asynchronous ingestion, a parent arriving after a child can cause child inserts to fail even though the end-of-period relationship is valid; this requires staging workflows, load ordering, retries, or post-cutoff checks.
- `ON DELETE RESTRICT`, `CASCADE`, and `SET NULL` behave very differently. Never pick `CASCADE` just to "clean up orphans," as it can destroy auditable history.

### 10.2. Batch Staging and Deferrable Constraints

PostgreSQL supports `DEFERRABLE` FKs when checking should happen at transaction end. However, deferring a constraint **within a single transaction** does not solve cases where a parent arrives **hours later or in another transaction**.

For distributed pipelines:

1. Load raw/staging, preserving unreconciled rows along with keys and source.
2. Wait for or verify **parent data readiness** for the target period.
3. Run referential integrity checks outside the target table, classifying `P/F/U/N/A`.
4. Only publish/copy rows meeting target-layer rules; handle failures or wait per SLA.
5. Re-evaluate after retry/backfill without silently overwriting prior results and losing audit trails.

A staging table may temporarily hold suspected orphans, but a curated table published as "referentially complete" must have clear criteria and evidence.

### 10.3. Cross-System References

When orders live in a data warehouse and customers live in another service, physical FKs cannot automatically enforce integrity across both systems without a coordinated architecture. You need versioned reference snapshots/replicas, CDC, manifests, watermarks, and reconciliation mechanisms.

Never call an API once to verify a customer and treat that answer as eternal truth: at another point in time, the customer may be merged, re-keyed, closed, or soft-deleted; rules require **as-of semantics**.

## 11. Measuring Orphan Rates, Missing-Link Rates, and Coverage

### 11.1. Proper Denominators

Suppose out of **500 candidate links from children**, a rule yields:

| Outcome | Row Count |
| --- | ---: |
| `PASS` | 450 |
| `FAIL` (confirmed orphans) | 20 |
| `INSUFFICIENT_DATA` | 20 |
| `NOT_APPLICABLE` (optional link not provided) | 10 |
| **Total** | **500** |

Note that this example is a **mixed conditional rule**. If the relationship is mandatory for all children, `NOT_APPLICABLE` has no reason to appear unless the rule scope genuinely excludes certain records.

```text
candidate_links = PASS + FAIL + INSUFFICIENT_DATA = 490
decided_links = PASS + FAIL = 470

referential_pass_share_among_decided = 450 / 470 ≈ 95.74%
confirmed_orphan_share_on_candidates = 20 / 490 ≈ 4.08%
decision_coverage = 470 / 490 ≈ 95.92%

lower_possible_orphan_share = 20 / 490 ≈ 4.08%
upper_possible_orphan_share = (20 + 20) / 490 ≈ 8.16%
```

These lower/upper bounds are **scenario bounds for the unresolved portion**, **not statistical confidence intervals**. If some `INSUFFICIENT_DATA` records later become `NOT_APPLICABLE`, the actual denominator of mandatory links must be recalculated.

### 11.2. Counting by Row, Key, and Relationship

An order has 10 order lines all referencing nonexistent `O999`:

- **Orphan child rows**: 10 rows.
- **Missing parent business keys**: 1 key `O999` (per tenant/source).
- **Affected orders**: may be one order not yet present in the parent table; not necessarily a **real order** if the key itself is wrong.

These are three different metrics. To convey impact, report **row count**, **distinct affected reference keys**, **source/tenant**, and **related business value**. Never use `COUNT(DISTINCT order_id)` to count all missing-key cases because `NULL` is ignored.

### 11.3. Distinguishing Defect Rates on Received Data vs. Entire Source

If upstream expects 2,000 order lines per manifest yet the system has only received 1,800 rows, 0 orphans across 1,800 rows **does not prove** all 2,000 rows have valid links.

```text
arrival_coverage = observed_distinct_expected_line_ids
                   / expected_line_ids

referential_decision_coverage = (P + F) / (P + F + U)
```

These two rates measure two different things: **how much of the source has arrived** and **within what needs checking, how much has reached a decision**. Without a manifest or independent expected source, never declare 100% referential integrity for the entire source.

## 12. Java 17: Checking Parent Existence with Readiness Evidence

The following example uses a normalized set of parent keys. When `referenceComplete = false`, it does not conclude `FAIL` merely because a lookup misses.

```java
import java.util.Objects;
import java.util.Set;

public final class ReferentialIntegrityEvaluator {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record ParentKey(
        String tenantId,
        String sourceSystem,
        String orderId
    ) {}

    public record ChildLine(
        String lineId,
        String tenantId,
        String sourceSystem,
        String orderId,
        boolean relationshipRequired
    ) {}

    public record ReferenceSnapshot(
        String snapshotId,
        boolean referenceComplete,
        Set<ParentKey> validParentKeys
    ) {}

    public record Evaluation(
        Outcome outcome,
        String reasonCode,
        ParentKey referenceKey
    ) {}

    public static Evaluation evaluate(
        ChildLine child,
        ReferenceSnapshot reference
    ) {
        Objects.requireNonNull(child, "child");
        Objects.requireNonNull(reference, "reference");

        // For optional relationships, omitted key -> not applicable.
        if (!child.relationshipRequired() && blank(child.orderId())) {
            return new Evaluation(
                Outcome.NOT_APPLICABLE,
                "OPTIONAL_REFERENCE_NOT_PROVIDED", null
            );
        }

        if (blank(child.tenantId())
                || blank(child.sourceSystem())
                || blank(child.orderId())) {
            return new Evaluation(
                Outcome.INSUFFICIENT_DATA,
                "REFERENCE_KEY_MISSING_OR_UNRESOLVED", null
            );
        }

        ParentKey key = new ParentKey(
            child.tenantId(), child.sourceSystem(), child.orderId()
        );

        // Without a ready reference snapshot: do not declare orphan.
        if (!reference.referenceComplete()
                || reference.validParentKeys() == null) {
            return new Evaluation(
                Outcome.INSUFFICIENT_DATA,
                "PARENT_SNAPSHOT_NOT_READY", key
            );
        }
        if (reference.validParentKeys().contains(key)) {
            return new Evaluation(
                Outcome.PASS, "PARENT_FOUND_IN_VERIFIED_SCOPE", key
            );
        }
        return new Evaluation(
            Outcome.FAIL, "PARENT_NOT_FOUND_AFTER_REFERENCE_READY", key
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 12.1. Limitations and Production Requirements

- `ReferenceSnapshot` is trustworthy only if metadata confirms the exact **tenant, source, as-of time, code/mapping version, and completeness**. This concise example omits those fields from `ReferenceSnapshot`; real systems must validate them before calling `evaluate`.
- `Set<ParentKey>` checks **key existence** only. For soft-deleted, expired, or non-referenceable parents, construct `validParentKeys` under the agreed as-of policy and check uniqueness/overlaps.
- `referenceComplete=true` must be verified via manifest, watermark, or period-close contract; never set it to `true` just because the Set is non-empty.
- When `relationshipRequired=true` and `orderId` is missing, the example returns `INSUFFICIENT_DATA` for the **lookup rule**; an independent **`ORDER_ID_REQUIRED`** rule must return `FAIL`.
- Java's `String.isBlank()` and PostgreSQL's `BTRIM()` can differ on Unicode whitespace. A shared normalization contract and cross-implementation test suite are needed if strict parity is required.
- Large datasets should not load all parent IDs into a `HashSet` in every worker. Use indexed lookups, hash joins, bloom filters **for pre-screening only**, or partitioned state; a `FAIL` conclusion must still rest on deterministic verification with evidence.
- This code does not monitor **entire missing child batches**, duplicate keys in parent/child, or timeliness. Separate set-level and pipeline rules are required.

### 12.2. Test Matrix

| Child | Parent Reference | Expected Outcome |
| --- | --- | --- |
| Required, complete key, parent exists in same tenant/source, snapshot ready | Yes | `PASS` |
| Required, complete key, parent does not exist, snapshot ready | No | `FAIL` orphan |
| Required, complete key, parent not found, snapshot not ready | Unknown | `INSUFFICIENT_DATA` |
| Required, `orderId = NULL` | Any | `INSUFFICIENT_DATA` lookup; separate completeness rule `FAIL` |
| Optional, `orderId = NULL` | Any | `NOT_APPLICABLE` |
| Optional, key provided, parent missing in ready snapshot | No | `FAIL` because a key was provided without a parent |
| Order `O100` in tenant A, child with same ID in tenant B | Parent exists only in tenant A | `FAIL` if tenant B snapshot is ready |
| Parent expired before event timestamp | Historical parent row exists | Needs temporal rule; never auto-`PASS` using a current Set |

## 13. Diagnosing False Positives and False Negatives

| Situation | Potential Skew | Prevention |
| --- | --- | --- |
| Looking up parent before parent batch arrives | Orphan **FP** | Use reference watermarks, grace periods, and rechecks. |
| Joining only on `order_id` when IDs repeat across tenants | Orphan **FN** | Join on full `tenant_id + source_system + order_id`. |
| Checking only current parent, ignoring historical versions | Historical orphan **FP** | Temporal join by `occurred_at` and `[valid_from, valid_to)`. |
| Parent table has duplicate keys | Row multiplication, skewed metrics, masking other defects | Check parent uniqueness before or alongside. |
| Child missing key treated as orphan by `NOT EXISTS` | Misclassified root cause | Check FK completeness first, keep lookup as `INSUFFICIENT_DATA`. |
| Empty optional FK treated as violation | **FP** | Define scope and `NOT_APPLICABLE`. |
| Soft-deleted parent still passed by `EXISTS` | **FN** on active-parent rules | Check as-of lifecycle and referenceable statuses. |
| Checking only child → parent | **FN** on missing parent → child links | Add conditional "at least one" rules. |
| Using `COUNT(*)` after 1:N JOIN as parent count | Broken KPIs, duplicated results | Check grain before joining, use `EXISTS`, verify key uniqueness. |
| Entire child source missing while remaining rows have parents | Missed lost links/entities | Manifest of expected child keys and pipeline coverage. |
| Replacing missing parent ID with a similar-looking ID | Masks errors, risks wrong customer/order | Never auto-correct links without a business decision. |

### 13.1. Rule False Positives and False Negatives

When an independently verified ground-truth label set exists:

```text
TP: Rule alerts defective link, link is actually defective.
FP: Rule alerts, yet link is valid.
FN: Rule does not alert, yet link is defective.
TN: Rule does not alert and link is valid.

precision = TP / (TP + FP)
recall = TP / (TP + FN)
```

The unit of evaluation must be consistent: one **child row**, one **reference key**, or one **mandatory parent relationship**. Never use missing parent counts as the denominator for predictions assigned per child row.

If you only verify rows flagged by anti-joins, **you will not know the FN rate in the unflagged portion**. You must also verify links passed by the rule or use proper sampling. `INSUFFICIENT_DATA` records lacking ground truth must not be forced into TP/FP/FN/TN.

## 14. Incident Handling and Pipeline Monitoring

```mermaid
flowchart LR
    A["Parent source + child source + manifest"] --> B["Ingest raw, preserve keys and versions"]
    B --> C["Profile keys, NULLs, duplicates, and scope"]
    C --> D["Reference readiness / watermark"]
    D --> E["SQL/Java check child-parent and parent-child"]
    E --> F{"Outcome"}
    F -->|PASS| G["Continue to validity/accuracy/consistency"]
    F -->|FAIL| H["Quarantine / ticket / fix source"]
    F -->|INSUFFICIENT| I["Owner + recheck + SLA telemetry"]
    F -->|N/A| J["Record exemption reason"]
    H --> K["Idempotent replay, reconcile again"]
    I --> K
    K --> E
    G --> L["Metrics, coverage, orphan trends"]
    J --> L
```

**For confirmed orphans:** retain original key, event, source, and version; investigate whether the parent was dropped in ingest, re-keyed, soft-deleted, or mis-joined. Depending on materiality, quarantine the child from curated layers, fix at the producer, or replay from an approved source.

**For missing parent → child relationships:** check child manifests, enrichment deadlines, and applicability conditions. Reprocessing a partition of the child table may be needed, not necessarily modifying the parent row.

**For insufficient evidence:** record the reason and `recheck_at`. Exceeding SLA without a watermark may be a separate **monitoring/timeliness failure**, not automatic proof that the child key is an orphan.

**Never arbitrarily delete raw data:** an orphan child row may represent a critical transaction; deleting it breaks completeness and destroys investigation trails. Keep raw data and reprocess idempotently to avoid duplicates.

### 14.1. Sample Outcome Record

```yaml
run_id: "dq-20261210-1400"
dataset: "sales.order_lines"
dataset_version: "snapshot-20261210-1355"
tenant_id: "T001"
source_system: "WEB_A"
record_key: "L002"
referenced_parent_key: "O999"
rule_id: "ORDER_LINE_PARENT_EXISTS"
rule_version: "1.0"
reference_dataset: "sales.orders_current"
reference_version: "orders-20261210-1355"
reference_watermark: "2026-12-10T13:55:00+07:00"
reference_complete: true
outcome: "FAIL"
reason_code: "PARENT_NOT_FOUND_AFTER_REFERENCE_READY"
evaluated_at: "2026-12-10T14:00:00+07:00"
execution_status: "SUCCEEDED"
owner: "sales-order-ingestion"
recheck_at: "2026-12-10T14:15:00+07:00"
```

This is an **illustrative schema** only. `reference_complete=true` must have verifiable evidence; never hardcode true just to make reports look clean. In real systems, separate run metadata, reference snapshots, and record-level outcomes, storing minimal PII according to access controls.

### 14.2. Key Metrics to Track

| Metric | Meaning | Denominator Note |
| --- | --- | --- |
| `orphan_child_rows` | How many child rows have parents confirmed nonexistent. | Over received in-scope child rows. |
| `missing_parent_keys` | How many distinct parent keys are missing. | Composite key, not `order_id` alone. |
| `parents_without_required_children` | How many finalized parents lack mandatory relationships. | Only parents **at the applicable stage**. |
| `missing_fk_rows` | How many children lack reference keys. | Key completeness, not conflated with orphans. |
| `decision_coverage` | How many cases reached a conclusion. | `(P+F)/(P+F+U)`. |
| `reference_readiness` | Is the reference source/table complete through the target period? | By source, tenant, partition, and version. |
| `age_of_unresolved` | How long have pending links been waiting? | SLA, watermark, and `recheck_at`. |
| `arrival_coverage` | How many expected child rows/keys have arrived? | Independent manifest, not received count as expected. |
| `recheck_resolution_rate` | How many U cases became P/F after evidence arrived? | By run cohort and timestamp. |
| `false_positive / false_negative` | Is the orphan detector over-alerting or missing defects? | Ground-truth labels at right grain, across alerted and unalerted sets. |

Group dashboards by **dataset → source/tenant → partition → rule → record key** to pinpoint where links are broken. Never use table-wide averages to mask small but critical segments.

## 15. Hands-On Exercises

### Exercise 1 — Properly Classifying Root Causes

Assume `orders_current` has been verified complete through 10:00:

| Child | `order_id` | Situation | Appropriate Conclusion |
| --- | --- | --- | --- |
| L1 | O100 | O100 exists in same tenant/source | `PASS` |
| L2 | O999 | O999 does not exist | `FAIL` orphan |
| L3 | `NULL` | Mandatory order key missing | `FAIL` completeness; `INSUFFICIENT_DATA` lookup |
| L4 | O888 | O888 exists in **another tenant** | `FAIL` orphan within current tenant |
| L5 | O777 | Parent not synced through L5's period | `INSUFFICIENT_DATA` |

**Question:** Can L4 `PASS` if joined only on `order_id`? **It can falsely pass**, because the composite key omitted tenant. That is a **false negative** caused by incorrect JOIN scope.

### Exercise 2 — Safe Anti-Join

Write PostgreSQL SQL to find all order lines with complete `tenant_id/source_system/order_id` yet no parent in `orders_current`:

```sql
SELECT l.*
FROM order_lines AS l
WHERE l.tenant_id IS NOT NULL
  AND l.source_system IS NOT NULL
  AND l.order_id IS NOT NULL
  AND BTRIM(l.order_id) <> ''
  AND NOT EXISTS (
      SELECT 1 FROM orders_current AS p
      WHERE p.tenant_id = l.tenant_id
        AND p.source_system = l.source_system
        AND p.order_id = l.order_id
  );
```

**Additional check:** If the parent is not ready, the output must be called **candidate unmatched**, not assigned `FAIL`; readiness guards are needed for the exact source, tenant, and period. If the parent table has duplicate keys, `NOT EXISTS` does not multiply child rows, yet a separate uniqueness rule is required.

### Exercise 3 — Computing Metrics

Out of 600 candidate links, a rule returns `P=540`, `F=30`, `U=30`, with no N/A.

```text
decided = 540 + 30 = 570
decision_coverage = 570 / 600 = 95%
pass_share_among_decided = 540 / 570 ≈ 94.74%
confirmed_orphan_share_on_candidates = 30 / 600 = 5%
upper_possible_orphan_share = (30 + 30) / 600 = 10%
```

**Question:** Can we report "95% of all source data has complete links"? **Not yet**, because 30 candidates remain undecided and additional children may not have reached the target yet. A manifest and `arrival_coverage` metric are needed.

### Exercise 4 — Parent Having at Least One Child

With `orders_current` containing:

- O1: `DRAFT`, no lines yet.
- O2: `CONFIRMED`, two lines.
- O3: `CONFIRMED`, no lines yet; line source complete.
- O4: `CONFIRMED`, no lines yet; line source not ready.

**Answer per Section 8 rule:** O1 `NOT_APPLICABLE`, O2 `PASS`, O3 `FAIL` missing required relationship, O4 `INSUFFICIENT_DATA`. Do not mark O2 as "duplicate" just because it has two lines; `order_lines`'s grain is **one line item**.

### Exercise 5 — Historical Relationships

A customer has versions:

```text
C10: [2026-01-01, 2026-06-01)
C10: [2026-06-01, 2027-01-01)
```

Check two orders referencing C10 on May 15 and Aug 15, 2026:

**Answer:** Both **can `PASS`** point-in-time relationships if tenant/source match, reference is complete, and each interval is valid; the May order joins version 1 and the August order joins version 2. Do not join only against the current version and call old orders orphans.

### Exercise 6 — Java and Race Conditions

Two consumers concurrently receive a payment event for order O100 and both prepare to write reference data.

**Prompt:** Can both workers simply call `exists(parent)` and assume the relationship is guaranteed consistent? What must be done?

**Hint:** No. Coordinate parent/child writes within appropriate transactions/constraints when in the same database; with asynchronous sources, use staging, idempotency keys, reference versions, and rechecks. Checking `EXISTS` is only a point-in-time observation and does not prevent concurrent state changes or duplicate business effects.

### Exercise 7 — Evaluating Statements

| Statement | True/False | Explanation |
| --- | --- | --- |
| "A properly formatted `order_id` proves the parent order exists." | **False** | Format validity differs from referential existence. |
| "Not finding a parent upon child arrival is always a true orphan." | **False** | Parents can arrive late; watermarks/manifests are required. |
| "One order having multiple payments is a referential error." | **False** | One-to-many relationships can be valid; check payment intent separately. |
| "Database FKs ensure every parent has at least one child." | **False** | FKs check child → parent, not parent → child automatically. |
| "A missing mandatory `order_id` and a nonexistent parent share the same cause." | **False** | One is a completeness defect, the other a referential lookup failure. |
| "Joining only on `order_id` can fail when multiple tenants share codes." | **True** | Keys must include all scope dimensions. |
| "Soft-deleted parents may still need retention for historical links." | **True** | Depends on the lifecycle/as-of contract. |
| "`NOT EXISTS` proves orphans even if the reference table is empty due to sync failure." | **False** | Independent reference readiness is required. |
| "A row having a parent does not prove the parent has the right amount or status." | **True** | Accuracy/validity/consistency are checked separately. |
| "Unresolved records must not be counted as `PASS`." | **True** | Track U and decision coverage separately. |

## 16. Key Takeaways

- An **orphan record** is a child with a known reference key that **lacks a valid parent** in a source certified complete for the right scope and point in time. A **missing key** is a separate completeness defect; a **parent missing required children** is a reverse-direction rule.
- Establish the proper **grain, composite keys (tenant/source), lifecycle, versions, and effective time**. A mis-scoped `JOIN` yields false `PASS` outcomes, while late-arriving parents cause false `FAIL` outcomes.
- Use **`NOT EXISTS`, anti-joins, foreign keys, and uniqueness checks** to find failure candidates; only assert `FAIL` with trustworthy **reference readiness/manifest/watermark** evidence. Never use unguarded `NOT IN` over `NULL`s or `SELECT DISTINCT` to mask bad data.
- Track `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`, denominators, and source coverage. Always retain **original keys, reasons, owner, version, and recheck_at**, handling quarantine/replay idempotently rather than deleting data.
- Link control is part of **DATA_QUALITY**: continue evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness** via profiling, SQL/Java, and pipeline monitoring, rather than looking only at key format or physical existence.
