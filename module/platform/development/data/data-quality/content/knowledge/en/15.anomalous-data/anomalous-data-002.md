# Detecting Anomalies Using Business Limits

## Lesson Objectives

In the **DATA_QUALITY** module, anomalous data (*anomalous data*) is data that is **noteworthy and requires contextual inspection**, not data that is wrong by default. A 25 million VND order may be unusual for retail customers yet completely normal for wholesale orders. Conversely, a quantity of 0 on a paid order can violate a business rule even if historical statistics contain many such records.

This lesson belongs to the **Anomalous Data** chapter, topic **"Detecting Anomalies Using Business Limits"**, focusing on **thresholds, value domains, and relationships approved by the business**. Unlike methods that only search for distributional deviations using z-score or IQR, this approach answers: **does the value exceed the permitted conditions for the exact transaction type, time, source, and currency?**

The lesson connects **data profiling**, **rule and metric design**, defective-record handling, **quality gates**, pipeline monitoring, and hands-on **PostgreSQL/Java 17+**. These rules must work alongside the dimensions of **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; a single threshold does not replace holistic quality control.

After completing this lesson, learners can:

1. Distinguish **statistically rare values**, **soft alerts**, **hard-limit breaches**, and **data with insufficient evidence**.
2. Define thresholds by **unit, tenant, business channel, status, effective period, and policy version**.
3. Select the exact **threshold effective at transaction time**, even when events arrive late to the pipeline.
4. Write PostgreSQL SQL to classify records, detect **missing or overlapping policies**, and compute metrics with the right denominators.
5. Build a Java 17 evaluator using `BigDecimal` and gate decisions `PASS/WARN/HOLD/BLOCK`.
6. Govern legitimate exceptions, reduce false alerts, and preserve evidence for investigation, replay, and auditing.

## 1. What Is a Business Limit?

A **business limit** (*business limit* or *domain bound*) is a constraint on values or relationships confirmed by an authorized business owner to apply to a **specific scope**.

Examples:

| Limit Type | Illustrative Rule | Meaning |
| --- | --- | --- |
| Mandatory value domain | Paid orders must have `quantity > 0`. | Zero/negative values may be **validity** errors. |
| Hard limit | Retail tenant A allows at most 10 items/order in the old policy version. | Exceeding it requires investigation or **BLOCK** per contract. |
| Soft limit | Retail orders over 2,000,000 VND need extra inspection. | May be valid; generates **WARN/REVIEW**. |
| Cross-field relationship | `total_amount = quantity × unit_price` per rounding rules. | Mismatched totals are **consistency/accuracy** errors, not merely a "large order". |
| Exception cases | Wholesale orders have different thresholds than retail. | Do not apply one threshold to every segment. |
| Time-bound threshold | From the approval milestone, max quantity rises from 10 to 12. | Must match against **effective time**. |
| Timeliness threshold | Source manifest must arrive before the cutoff deadline. | A pipeline **timeliness** anomaly. |
| Dataset-level threshold | Share of orders exceeding soft limit must not exceed X% in a finalized partition. | **Set-level gate**, distinct from per-record limits. |

The numbers in this lesson are **synthetic policies for practice**. Do not infer them as real-world limits for any industry, bank, or commercial system.

### 1.1. Anomalies Differ From Defective Data

| Situation | Can We Conclude? | What Should We Do? |
| --- | --- | --- |
| Revenue of one order exceeds typical levels | **Anomaly candidate**, not necessarily wrong | Check channel, customer, promotion, limits, and documentation. |
| Quantity sold exceeds hard limit of the exact contract | **Rule violation**, if policy evidence is trustworthy | BLOCK/approved exception, investigate root cause. |
| Amount exceeds soft threshold without breaching hard max | **Warning**, does not mean the transaction is wrong | Review by risk, preserve original transaction. |
| Missing currency code or no applicable policy | **Limit cannot be evaluated yet** | HOLD, supply context/reference; do not auto-PASS. |
| Negative amount on a `PAID` transaction prohibited by contract | **Domain error** | BLOCK using a dedicated validity rule. |
| Very rare value covered by an approved exception policy | May be **valid**, not an error by default | Record exception ID, validity window, scope, and audit trail. |

**Key point:** an *unusual* value is not always *invalid*, and a statistically *normal* value does not by itself prove **business correctness**.

### 1.2. Hard Limits, Soft Limits, and Dynamic Limits

- **Hard limit:** a threshold whose exceedance violates the currently effective policy, unless a formal exception process applies. For example, `amount > 5,000,000 VND` for a defined segment.
- **Soft limit:** a threshold to elevate monitoring. For example, `amount > 2,000,000 VND` triggers `SOFT_LIMIT_ALERT` but is not yet a `HARD_LIMIT_BREACH`.
- **Dynamic/contextual limits:** vary by status, segment, market, channel, seasonality, or rule version. This does not mean "auto-raising thresholds whenever errors occur".
- **Unacceptable domain:** `quantity <= 0` on `PAID` orders in the example contract. This is a **validity check prior to limit checks**.

If the condition is "**not exceeding 5 million**", a value **exactly equal to 5 million is permitted**; SQL must use `>`, not `>=`. Every comparison must explicitly specify equality semantics and rounding behavior.

## 2. Define the Exact Context Before Setting Limits

A useful limit must answer at least the following questions:

| Attribute | Example | Why Does It Matter? |
| --- | --- | --- |
| `measure_name` | `order_total`, `quantity` | Are we comparing money, item counts, or time? |
| `unit / currency` | `VND`, `USD`, items, minutes | Never compare 5,000,000 VND to 5,000,000 USD. |
| `tenant / source` | A, B, CRM, POS | Parties have different contracts; namespace matters. |
| `business_channel` | `RETAIL`, `WHOLESALE` | Normal quantities/values differ. |
| `business_status` | `PAID`, `PENDING`, `CANCELLED` | Only certain statuses are in scope of the rule. |
| `valid_from / valid_to` | Policy effective interval | Old transactions must not be evaluated against new rules. |
| `effective_time_field` | `ordered_at` or `posted_at` | Must pick the right business timestamp. |
| `boundary_semantics` | `amount > soft_max`, `amount > hard_max` | Avoid off-by-one errors right at the threshold. |
| `owner / approval` | Business owner approval | Do not arbitrarily adjust thresholds based on current error rates. |
| `policy_version / evidence_ref` | `retail-a-v1` | Reproducibility and auditing. |
| `severity / action` | WARN, HOLD, BLOCK | Outcomes must have clear handling actions. |

**Note on units:** if one source sends money in **dong** and another sends **thousands of dong**, both saying `currency='VND'` is still insufficient for comparison. Define `amount_unit` or agree on normalizing values to the smallest/reporting unit before applying thresholds.

### 2.1. Limits Must Be Tied to Effective Time

Suppose tenant A / RETAIL / VN / VND changes policy at **2026-12-10 00:00 UTC**:

| Effective Interval UTC | Max Quantity | Soft Amount | Hard Amount |
| --- | ---: | ---: | ---: |
| From Nov 01 to **before Dec 10 00:00** | 10 | 2,000,000 VND | 5,000,000 VND |
| From **Dec 10 00:00** onward | 12 | 2,500,000 VND | 6,000,000 VND |

Use a **half-open** interval `[valid_from, valid_to)`:

\[
\operatorname{applies}(p,t)
\iff p.valid\_from \le t
\land (p.valid\_to=\mathrm{NULL}\ \lor\ t<p.valid\_to).
\]

A transaction dated **Dec 09** that reaches the pipeline on **Dec 11** must still use the **old policy** if the contract is based on `ordered_at`. Selecting by `ingested_at` produces wrong conclusions and breaks reproducibility.

### 2.2. Do Not Auto-Generate Limits From Defective Data

Distinguish:

- **Business limit:** defined by an authoritative policy/contract.
- **Statistical threshold:** suggested by data distributions (quantiles, z-score, IQR, MAD), used to surface anomaly candidates.
- **Adaptive threshold:** models adjusting over time and context; must be monitored and validated.

If a source continuously sends errors inflating totals 100x, an algorithm auto-updating quantiles from the corrupted data itself can **raise the threshold and stop raising alerts**. For hard limits such as non-negativity, approved maxima, or regulatory conditions, never allow automatic adjustment without a policy change.

## 3. Separating Detection Types and Certainty Levels

A quality system should return **status + reason + evidence**, not just `is_anomaly=true/false`.

| Status | Illustrative Condition | Action |
| --- | --- | --- |
| **WITHIN_LIMIT** | Valid input, arithmetic matches, and neither soft nor hard limit exceeded. | PASS the limit rule. |
| **SOFT_LIMIT_ALERT** | Exceeds soft without exceeding hard, and other conditions pass. | WARN/REVIEW. |
| **HARD_LIMIT_BREACH** | Exceeds max quantity or hard amount under the matching policy. | BLOCK per contract. |
| **INVALID_DOMAIN** | Quantity/amount falls outside the mandatory domain for PAID orders. | BLOCK validity check. |
| **TOTAL_MISMATCH** | Total amount disagrees with the standardized calculation. | BLOCK or reconcile; do not use the faulty total for further checks. |
| **MISSING_EVIDENCE** | Missing required quantity, unit price, or amount. | HOLD/quarantine per SLA; do not auto-conclude normal. |
| **NO_ACTIVE_POLICY** | No policy found for that source/tenant/channel/currency and timestamp. | HOLD; supplement/reconcile catalog, do not substitute another threshold. |
| **AMBIGUOUS_POLICY** | More than one policy matches the same scope and timestamp. | BLOCK policy config or HOLD per policy; do not pick arbitrarily. |
| **PENDING_FINALIZATION** | Unsettled transaction, outside current PAID set. | Track timeliness; re-evaluate when status changes. |
| **NOT_APPLICABLE** | CANCELLED transaction excluded from PAID rules. | Exclude from denominator, record reason. |

**Two situations never to confuse:** `SOFT_LIMIT_ALERT` has complete data requiring business review; `MISSING_EVIDENCE` lacks enough data to evaluate. Never treat records with missing values as "within limit" merely because SQL comparisons with NULL do not return TRUE.

### 3.1. Evaluation Order to Prevent False Conclusions

A sound order for limit rules:

1. Verify source and snapshot trustworthiness.
2. Classify business status `PAID / PENDING / CANCELLED`.
3. Check required fields and value domains; never treat NULL as 0.
4. Select exactly one policy by scope + `ordered_at`.
5. Reconcile `total_amount` against `quantity × unit_price` per contract.
6. Check hard quantity / hard amount first.
7. Check soft threshold.
8. Record status and full reasons/metrics.

One record can **violate multiple rules simultaneously**. The primary status serves as the prioritized output for the quality gate; independent *rule findings* must be stored so evidence is not lost. For instance, an order with quantity 13 and amount exceeding max must emit **two findings**, yet when counting BLOCKed orders, it still counts as **one order_id**.

## 4. Why a Single System-Wide Fixed Threshold Easily Fails

### 4.1. Thresholds Must Follow Transaction Type

Consider the same amount of 25,000,000 VND:

- For **tenant A / RETAIL**, it exceeds hard amount in both policy versions in this lesson.
- For **tenant A / WHOLESALE**, it only exceeds the 20M soft threshold and stays below the 50M hard threshold.
- For **tenant C**, if no policy exists yet, you cannot borrow tenant A's limit to draw a conclusion.
- For a transaction with `currency=USD`, you cannot compare it against a VND threshold without converting using the authoritative exchange rate and timestamp.

**Same numeric amount and same threshold do not imply the same business meaning.** If segment or currency is absent, return **UNKNOWN/HOLD** rather than guessing from magnitude.

### 4.2. Limits Depend on Status

A `CANCELLED` order with `total_amount=0` may be valid if the contract defines that as the cancelled state. However, `total_amount=0` on a `PAID` order may be a validity error. An unfinished `PENDING` transaction might only carry a provisional amount; enforcing final-total hard limits before settlement triggers false alerts.

Nevertheless, **NOT_APPLICABLE/PENDING does not mean skipping all checks**. These statuses may still require ID, timestamp, uniqueness, or settlement timeliness checks—just without applying **PAID-order limit rules** prematurely.

### 4.3. Authorized Exceptions Differ From Raising Thresholds

Special wholesale orders may be permitted above general limits by an authorized approver. This requires:

- `exception_id`/`approval_ref`, principal, and reason.
- `order_id` or order scope granted the exception.
- Special allowed threshold, currency, unit, and time window.
- Approver, expiration, reconciliation data, and audit trail.
- Precedence rule between general policy and exception.
- Expiration checks and safeguards preventing reuse on other orders.

**Do not modify the general policy just to turn one out-of-bounds record into PASS.** When an exception is valid, give it a dedicated `APPROVED_EXCEPTION` status while continuing to monitor exception counts and total value.

## 5. PostgreSQL Example: Thresholds by Tenant, Channel, and Time

This lab uses **PostgreSQL**, running SQL blocks sequentially within the **same session** because temporary tables and views are created. All data and thresholds are **synthetic**; do not use them as real limits.

Scenario: a sales pipeline ingests orders from tenants A, B, and C. There are two channels: `RETAIL` and `WHOLESALE`. Only `PAID` orders belong to the finalized limit-evaluation set. Monetary values are integers in the **currency recorded in `currency`**: VND or USD, with no automatic currency conversion.

### 5.1. Create the Effective Limit Catalog

~~~sql
CREATE TEMP TABLE business_limit_policies (
    policy_id       text PRIMARY KEY,
    tenant_id       text NOT NULL,
    channel         text NOT NULL,
    country_code    text NOT NULL,
    currency        text NOT NULL,
    valid_from      timestamptz NOT NULL,
    valid_to        timestamptz,
    min_quantity    bigint NOT NULL CHECK (min_quantity > 0),
    max_quantity    bigint NOT NULL,
    soft_max_amount numeric(18, 0) NOT NULL,
    hard_max_amount numeric(18, 0) NOT NULL,
    CHECK (max_quantity >= min_quantity),
    CHECK (soft_max_amount >= 0),
    CHECK (hard_max_amount >= soft_max_amount),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO business_limit_policies (
    policy_id, tenant_id, channel, country_code, currency,
    valid_from, valid_to, min_quantity, max_quantity,
    soft_max_amount, hard_max_amount
) VALUES
    ('A-RETAIL-v1', 'A','RETAIL','VN','VND',
     '2026-11-01 00:00+00','2026-12-10 00:00+00',
     1,10,2000000,5000000),
    ('A-RETAIL-v2', 'A','RETAIL','VN','VND',
     '2026-12-10 00:00+00',NULL,
     1,12,2500000,6000000),
    ('A-WHOLESALE-v1','A','WHOLESALE','VN','VND',
     '2026-11-01 00:00+00',NULL,
     1,100,20000000,50000000),
    ('B-RETAIL-v1','B','RETAIL','VN','VND',
     '2026-11-01 00:00+00',NULL,
     1,8,1000000,3000000);
~~~

The table has **4 policies**, with no policy for tenant C or for USD orders. Policies `A-RETAIL-v1` and `A-RETAIL-v2` are **contiguous** at Dec 10 00:00 UTC with no overlap thanks to half-open intervals.

### 5.2. Synthetic 22-Order Dataset

~~~sql
CREATE TEMP TABLE sales_orders (
    order_id       text PRIMARY KEY,
    tenant_id      text NOT NULL,
    channel        text NOT NULL,
    country_code   text NOT NULL,
    currency       text NOT NULL,
    order_status   text NOT NULL
                   CHECK (order_status IN ('PAID','PENDING','CANCELLED')),
    quantity       bigint,
    unit_price     numeric(18, 0),
    total_amount   numeric(18, 0),
    ordered_at     timestamptz NOT NULL,
    ingested_at    timestamptz NOT NULL
);

INSERT INTO sales_orders (
    order_id, tenant_id, channel, country_code, currency,
    order_status, quantity, unit_price, total_amount,
    ordered_at, ingested_at
) VALUES
    ('O001','A','RETAIL','VN','VND','PAID',
     2,100000,200000,
     '2026-12-09 09:00+00','2026-12-09 09:02+00'),
    ('O002','A','RETAIL','VN','VND','PAID',
     5,500000,2500000,
     '2026-12-09 10:00+00','2026-12-09 10:02+00'),
    ('O003','A','RETAIL','VN','VND','PAID',
     10,500000,5000000,
     '2026-12-09 11:00+00','2026-12-09 11:02+00'),
    ('O004','A','RETAIL','VN','VND','PAID',
     11,100000,1100000,
     '2026-12-09 12:00+00','2026-12-09 12:02+00'),
    ('O005','A','RETAIL','VN','VND','PAID',
     2,3000000,6000000,
     '2026-12-09 13:00+00','2026-12-09 13:02+00'),
    ('O006','A','RETAIL','VN','VND','PAID',
     2,150000,310000,
     '2026-12-09 14:00+00','2026-12-09 14:02+00'),
    ('O007','A','RETAIL','VN','VND','PAID',
     NULL,200000,200000,
     '2026-12-09 15:00+00','2026-12-09 15:02+00'),
    ('O008','A','RETAIL','VN','VND','PAID',
     11,200000,2200000,
     '2026-12-10 01:00+00','2026-12-10 01:02+00'),
    ('O009','A','RETAIL','VN','VND','PAID',
     12,250000,3000000,
     '2026-12-10 02:00+00','2026-12-10 02:02+00'),
    ('O010','A','RETAIL','VN','VND','PAID',
     13,100000,1300000,
     '2026-12-10 03:00+00','2026-12-10 03:02+00'),
    ('O011','A','WHOLESALE','VN','VND','PAID',
     60,200000,12000000,
     '2026-12-09 09:00+00','2026-12-09 09:03+00'),
    ('O012','A','WHOLESALE','VN','VND','PAID',
     50,500000,25000000,
     '2026-12-09 10:00+00','2026-12-09 10:03+00'),
    ('O013','A','WHOLESALE','VN','VND','PAID',
     101,100000,10100000,
     '2026-12-09 11:00+00','2026-12-09 11:03+00'),
    ('O014','B','RETAIL','VN','VND','PAID',
     5,200000,1000000,
     '2026-12-09 09:00+00','2026-12-09 09:04+00'),
    ('O015','B','RETAIL','VN','VND','PAID',
     6,250000,1500000,
     '2026-12-09 10:00+00','2026-12-09 10:04+00'),
    ('O016','C','RETAIL','VN','VND','PAID',
     2,150000,300000,
     '2026-12-09 11:00+00','2026-12-09 11:05+00'),
    ('O017','A','RETAIL','VN','VND','CANCELLED',
     3,50000,150000,
     '2026-12-09 16:00+00','2026-12-09 16:02+00'),
    ('O018','A','RETAIL','VN','VND','PENDING',
     3,50000,150000,
     '2026-12-09 17:00+00','2026-12-09 17:02+00'),
    ('O019','A','RETAIL','VN','VND','PAID',
     0,100000,0,
     '2026-12-09 18:00+00','2026-12-09 18:02+00'),
    ('O020','A','RETAIL','VN','VND','PAID',
     1,-100000,-100000,
     '2026-12-09 19:00+00','2026-12-09 19:02+00'),
    ('O021','A','RETAIL','VN','USD','PAID',
     4,100000,400000,
     '2026-12-09 20:00+00','2026-12-09 20:02+00'),
    ('O022','A','RETAIL','VN','VND','PAID',
     4,100000,400000,
     '2026-12-09 21:00+00','2026-12-11 09:00+00');
~~~

Intentional test cases included:

- **O002, O003:** exceed soft amount without exceeding hard max of A/RETAIL v1.
- **O004:** exceeds v1 quantity limit; **O005:** exceeds v1 hard amount limit.
- **O006:** `2 × 150,000 = 300,000`, yet reported total is **310,000**.
- **O007:** missing quantity; do not treat `NULL` as 0 or auto-PASS.
- **O008:** quantity 11 would breach **v1** but is **valid under v2** which is now active.
- **O009:** exceeds v2 soft amount; **O010:** exceeds v2 max quantity.
- **O011–O013:** wholesale channel has its own limits; O013 exceeds max quantity 100.
- **O014:** equals tenant B's soft amount, **no** soft alert; **O015** exceeds it.
- **O016, O021:** missing policy for tenant/currency.
- **O017/O018:** CANCELLED and PENDING are outside PAID rules at this stage.
- **O019/O020:** zero quantity and negative amounts violate the value domain.
- **O022:** event on Dec 09 arriving in the pipeline on Dec 11; must still select **policy v1**.

In real data, revenue may involve discounts, taxes, fees, and rounding. This lesson **assumes** `total_amount=quantity×unit_price` with no discounts/taxes/fees; where those exist, use the **approved business formula** instead of this simplified rule.

### 5.3. Selecting a Fixed Evaluation Cutoff

For reproducible results, the lesson evaluates at `2026-12-12 00:00 UTC`, when **all 22 records have been ingested**. Do not use `NOW()` because re-running tomorrow could pull in extra data and change the denominator.

~~~sql
SELECT
    COUNT(*) AS visible_orders,
    COUNT(*) FILTER (WHERE order_status = 'PAID') AS paid_orders,
    COUNT(*) FILTER (
        WHERE order_status = 'CANCELLED'
    ) AS cancelled_orders,
    COUNT(*) FILTER (
        WHERE order_status = 'PENDING'
    ) AS pending_orders
FROM sales_orders
WHERE ingested_at <= TIMESTAMPTZ '2026-12-12 00:00+00'
  AND ordered_at <= TIMESTAMPTZ '2026-12-12 00:00+00';
~~~

Result: **22 orders**, comprising **20 PAID**, **1 CANCELLED**, **1 PENDING**. **20 PAID** is the primary denominator for finalized limit rules; do not take 22 and call the two out-of-scope transactions errors.

### 5.4. Validating the Policy Table

Before joining data, verify that every `(tenant, channel, country, currency, event time)` combination has **at most one policy**. Find policy pairs with overlapping effective intervals:

~~~sql
SELECT
    a.policy_id AS first_policy,
    b.policy_id AS second_policy,
    a.tenant_id, a.channel, a.country_code, a.currency
FROM business_limit_policies a
JOIN business_limit_policies b
  ON a.policy_id < b.policy_id
 AND a.tenant_id = b.tenant_id
 AND a.channel = b.channel
 AND a.country_code = b.country_code
 AND a.currency = b.currency
 AND a.valid_from <
        COALESCE(b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from <
        COALESCE(a.valid_to, 'infinity'::timestamptz);
~~~

On the fixture, the query **returns 0 rows**. If overlaps exist, that is a **reference/policy quality** issue; never pick one policy via `ORDER BY updated_at DESC LIMIT 1` without an approved precedence rule.

Also check for **gaps** between policies if the contract requires continuity. A policy gap may be valid when the business **halted trading**, but if a PAID transaction occurs inside that gap, it must return `NO_ACTIVE_POLICY` and be investigated.

### 5.5. As-Of Matching by Business Time Without Multiplying Rows

~~~sql
CREATE TEMP VIEW order_limit_evaluations AS
WITH visible_orders AS (
    SELECT o.*
    FROM sales_orders o
    WHERE o.ingested_at <= TIMESTAMPTZ '2026-12-12 00:00+00'
      AND o.ordered_at <= TIMESTAMPTZ '2026-12-12 00:00+00'
),
matched AS (
    SELECT
        o.*,
        p.active_policies,
        p.policy_id,
        p.min_quantity,
        p.max_quantity,
        p.soft_max_amount,
        p.hard_max_amount
    FROM visible_orders o
    CROSS JOIN LATERAL (
        SELECT
            COUNT(*)::int AS active_policies,
            MIN(b.policy_id) AS policy_id,
            MIN(b.min_quantity) AS min_quantity,
            MIN(b.max_quantity) AS max_quantity,
            MIN(b.soft_max_amount) AS soft_max_amount,
            MIN(b.hard_max_amount) AS hard_max_amount
        FROM business_limit_policies b
        WHERE b.tenant_id = o.tenant_id
          AND b.channel = o.channel
          AND b.country_code = o.country_code
          AND b.currency = o.currency
          AND o.ordered_at >= b.valid_from
          AND (b.valid_to IS NULL OR o.ordered_at < b.valid_to)
    ) p
)
SELECT
    m.*,
    CASE
        WHEN m.order_status = 'CANCELLED'
            THEN 'NOT_APPLICABLE'
        WHEN m.order_status = 'PENDING'
            THEN 'PENDING_FINALIZATION'
        WHEN m.quantity IS NULL
          OR m.unit_price IS NULL
          OR m.total_amount IS NULL
            THEN 'MISSING_EVIDENCE'
        WHEN m.quantity <= 0
          OR m.unit_price <= 0
          OR m.total_amount <= 0
            THEN 'INVALID_DOMAIN'
        WHEN m.active_policies = 0
            THEN 'NO_ACTIVE_POLICY'
        WHEN m.active_policies > 1
            THEN 'AMBIGUOUS_POLICY'
        WHEN m.total_amount <> m.quantity * m.unit_price
            THEN 'TOTAL_MISMATCH'
        WHEN m.quantity < m.min_quantity
          OR m.quantity > m.max_quantity
          OR m.total_amount > m.hard_max_amount
            THEN 'HARD_LIMIT_BREACH'
        WHEN m.total_amount > m.soft_max_amount
            THEN 'SOFT_LIMIT_ALERT'
        ELSE 'WITHIN_LIMIT'
    END AS rule_status
FROM matched m;
~~~

`CROSS JOIN LATERAL` here always yields **one aggregated row** per order because the subquery uses `COUNT(*)`, `MIN(...)` without `GROUP BY`. This avoids duplicating an order when policies overlap. **`MIN(policy_id)` and `MIN(threshold)` are only used to record representative values when `active_policies=1`; if >1, the outcome must be `AMBIGUOUS_POLICY`, never using the MIN values to enforce limits.**

**Do not reorder `CASE` branches arbitrarily.** `MISSING_EVIDENCE` differs from `NO_ACTIVE_POLICY`; `TOTAL_MISMATCH` cannot be "legitimized" simply because the faulty total is below hard max.

### 5.6. Inspecting Per-Order Status

~~~sql
SELECT
    order_id,
    tenant_id, channel, currency, order_status,
    quantity, total_amount,
    active_policies, policy_id,
    max_quantity, soft_max_amount, hard_max_amount,
    rule_status
FROM order_limit_evaluations
ORDER BY order_id;
~~~

Expected output:

| Order | Status | Short Explanation |
| --- | --- | --- |
| O001 | WITHIN_LIMIT | A/RETAIL v1, values within limits. |
| O002 | SOFT_LIMIT_ALERT | 2.5M > soft 2M. |
| O003 | SOFT_LIMIT_ALERT | 5M equals hard, still not exceeding hard. |
| O004 | HARD_LIMIT_BREACH | Quantity 11 > v1 max 10. |
| O005 | HARD_LIMIT_BREACH | 6M > v1 hard 5M. |
| O006 | TOTAL_MISMATCH | Total 310,000 differs from 2 × 150,000. |
| O007 | MISSING_EVIDENCE | Quantity NULL, cannot evaluate yet. |
| O008 | WITHIN_LIMIT | Quantity 11 <= v2 max 12. |
| O009 | SOFT_LIMIT_ALERT | 3M > v2 soft 2.5M. |
| O010 | HARD_LIMIT_BREACH | Quantity 13 > v2 max 12. |
| O011 | WITHIN_LIMIT | WHOLESALE 12M <= soft 20M. |
| O012 | SOFT_LIMIT_ALERT | WHOLESALE 25M > soft 20M. |
| O013 | HARD_LIMIT_BREACH | WHOLESALE quantity 101 > max 100. |
| O014 | WITHIN_LIMIT | Tenant B 1M equals soft, not exceeded. |
| O015 | SOFT_LIMIT_ALERT | Tenant B 1.5M > soft 1M. |
| O016 | NO_ACTIVE_POLICY | Tenant C has no limits defined. |
| O017 | NOT_APPLICABLE | CANCELLED, outside PAID rules. |
| O018 | PENDING_FINALIZATION | PENDING, order not settled. |
| O019 | INVALID_DOMAIN | Quantity 0 and total 0 on PAID. |
| O020 | INVALID_DOMAIN | Negative unit price/total on PAID. |
| O021 | NO_ACTIVE_POLICY | USD order has no USD policy. |
| O022 | WITHIN_LIMIT | Late arrival, but Dec 09 ordered_at uses v1. |

**Do not interpret `WITHIN_LIMIT` as "the order is 100% accurate".** It only means the order met eligibility and did not breach **these specific limits** in the example. An order could still reference a non-existent customer, be a duplicate event, or be a synthetic transaction.

### 5.7. Profiling Status Groups and Rates

~~~sql
SELECT
    rule_status,
    COUNT(*) AS orders
FROM order_limit_evaluations
GROUP BY rule_status
ORDER BY rule_status;

WITH counts AS (
    SELECT
        COUNT(*) AS visible_orders,
        COUNT(*) FILTER (
            WHERE order_status = 'PAID'
        ) AS eligible_paid_orders,
        COUNT(*) FILTER (
            WHERE order_status = 'PAID' AND active_policies = 1
        ) AS paid_with_unique_policy,
        COUNT(*) FILTER (
            WHERE rule_status = 'WITHIN_LIMIT'
        ) AS within_limit,
        COUNT(*) FILTER (
            WHERE rule_status = 'SOFT_LIMIT_ALERT'
        ) AS soft_alerts,
        COUNT(*) FILTER (
            WHERE rule_status = 'HARD_LIMIT_BREACH'
        ) AS hard_limit_breaches,
        COUNT(*) FILTER (
            WHERE rule_status IN ('INVALID_DOMAIN','TOTAL_MISMATCH')
        ) AS known_data_errors,
        COUNT(*) FILTER (
            WHERE rule_status IN (
                'MISSING_EVIDENCE','NO_ACTIVE_POLICY','AMBIGUOUS_POLICY'
            )
        ) AS unresolved_or_unknown,
        COUNT(*) FILTER (
            WHERE rule_status IN ('NOT_APPLICABLE','PENDING_FINALIZATION')
        ) AS out_of_current_limit_scope
    FROM order_limit_evaluations
)
SELECT
    *,
    within_limit + soft_alerts + hard_limit_breaches
        AS limit_evaluable_orders,
    ROUND(
        100.0 * paid_with_unique_policy
              / NULLIF(eligible_paid_orders,0), 2
    ) AS unique_policy_coverage_pct,
    ROUND(
        100.0 * (soft_alerts + hard_limit_breaches)
              / NULLIF(
                  within_limit + soft_alerts + hard_limit_breaches, 0
              ), 2
    ) AS limit_alert_pct_on_evaluable,
    ROUND(
        100.0 * hard_limit_breaches
              / NULLIF(
                  within_limit + soft_alerts + hard_limit_breaches, 0
              ), 2
    ) AS hard_breach_pct_on_evaluable
FROM counts;
~~~

Results:

| Metric | Value | Interpretation |
| --- | ---: | --- |
| `visible_orders` | **22** | All records present in the fixture. |
| `eligible_paid_orders` | **20** | Business denominator for PAID rules. |
| `paid_with_unique_policy` | **18** | 20 PAID minus 2 orders lacking a policy. |
| `WITHIN_LIMIT` | **5** | Evidenced within limits. |
| `SOFT_LIMIT_ALERT` | **5** | Possibly valid, needs review. |
| `HARD_LIMIT_BREACH` | **4** | Exceeds quantity/hard amount. |
| `known_data_errors` | **3** | 2 INVALID_DOMAIN + 1 TOTAL_MISMATCH. |
| `unresolved_or_unknown` | **3** | 1 missing evidence + 2 missing policy. |
| `out_of_current_limit_scope` | **2** | 1 CANCELLED + 1 PENDING. |
| `limit_evaluable_orders` | **14** | 5 within + 5 soft + 4 hard. |
| `unique_policy_coverage_pct` | **18/20 = 90%** | Has one effective policy; does **not** guarantee complete data. |
| `limit_alert_pct_on_evaluable` | **9/14 ≈ 64.29%** | 5 soft + 4 hard in the evaluable set. |
| `hard_breach_pct_on_evaluable` | **4/14 ≈ 28.57%** | Hard breach rate in the evaluable set. |

**Why not call 9/20 the anomaly rate with the same meaning as 9/14?** The denominator of 20 includes 6 orders whose limits could not be evaluated (3 data errors, 3 missing policy/evidence). `9/20 = 45%` is the share of **detected limit exceedances** across all PAID orders, but **not** the limit violation rate among orders **eligible for limit comparison**.

The two rates answer **two different questions**; explicitly name both the metric and its denominator. If the denominator is 0, use `NULLIF` and render **N/A** or **NO_DATA**, never defaulting to 100%.

### 5.8. Measuring Multiple Rule Findings While Counting Distinct Orders

In a real quality system, one order can simultaneously breach quantity and amount. Thus, an independent findings table should also be recorded:

~~~sql
CREATE TEMP VIEW business_limit_findings AS
SELECT
    order_id, 'INVALID_QUANTITY'::text AS rule_code
FROM order_limit_evaluations
WHERE order_status = 'PAID'
  AND quantity IS NOT NULL
  AND quantity <= 0

UNION ALL

SELECT
    order_id, 'INVALID_PRICE_OR_AMOUNT'
FROM order_limit_evaluations
WHERE order_status = 'PAID'
  AND unit_price IS NOT NULL
  AND total_amount IS NOT NULL
  AND (unit_price <= 0 OR total_amount <= 0)

UNION ALL

SELECT
    order_id, 'TOTAL_MISMATCH'
FROM order_limit_evaluations
WHERE rule_status = 'TOTAL_MISMATCH'

UNION ALL

SELECT
    order_id, 'QUANTITY_HARD_LIMIT'
FROM order_limit_evaluations
WHERE order_status = 'PAID'
  AND active_policies = 1
  AND quantity IS NOT NULL
  AND quantity > max_quantity

UNION ALL

SELECT
    order_id, 'AMOUNT_HARD_LIMIT'
FROM order_limit_evaluations
WHERE order_status = 'PAID'
  AND active_policies = 1
  AND total_amount IS NOT NULL
  AND total_amount > hard_max_amount;
~~~

~~~sql
SELECT rule_code, COUNT(*) AS finding_occurrences
FROM business_limit_findings
GROUP BY rule_code
ORDER BY rule_code;

SELECT
    COUNT(*) AS finding_occurrences,
    COUNT(DISTINCT order_id) AS affected_orders
FROM business_limit_findings;
~~~

In the **current fixture**, there are **3** `QUANTITY_HARD_LIMIT` occurrences (O004, O010, O013), **1** `AMOUNT_HARD_LIMIT` (O005), **1** `TOTAL_MISMATCH` (O006), **1** `INVALID_QUANTITY` (O019), and **1** `INVALID_PRICE_OR_AMOUNT` (O020): **7 findings across 7 orders**. Yet if one order breaches both quantity and amount, `finding_occurrences` can be **greater than** `affected_orders`. Do not sum finding occurrences and call it the number of defective rows.

The findings view holds **detailed evidence**, whereas `rule_status` is the **primary status** driving the gate. If new rules are added, findings can be appended without erasing historical versioned classifications.

## 6. Critical Issues When Interpreting Limits

### 6.1. Currency-Specific Limits: Never Convert Arbitrarily

For example, A/RETAIL's hard max is declared in **VND**. An order with `currency=USD` cannot be directly compared to 5,000,000 VND. To support multiple currencies:

1. Maintain separate policies per currency; **or**
2. Convert via a contract-approved FX rate table with **source, rate type, effective date, and version**.
3. Define explicit currency rounding rules and total calculation methods.
4. If FX rate/currency is missing, return **UNKNOWN/HOLD** rather than defaulting to 0.
5. Do not evaluate converted historical transactions using today's FX rate if the contract requires the rate at `ordered_at`.

Hence, O021 is **NO_ACTIVE_POLICY**, rather than being judged as "exceeding 5 million VND" or implicitly treated as 400,000 VND.

### 6.2. Late-Arriving Events and As-Of Policy

O022 has:

~~~text
ordered_at  = 2026-12-09T21:00:00Z
ingested_at = 2026-12-11T09:00:00Z
quantity    = 4
total       = 400000 VND
~~~

At the time it occurred, `A-RETAIL-v1` was active, even though `v2` had begun by ingestion time. The system must evaluate **by event/business time** per the contract.

If asked "by Dec 10 at 12:00 UTC, how many orders did the pipeline know about?", filter **`ingested_at <= as_of`**. At that point O022 **was not yet present** and must not be in that point-in-time denominator; current evaluation uses Dec 12 so O022 appears. Two time rules go together:

- **Effective time** selects the policy.
- **Ingestion/processing time** defines what a historical snapshot knew.

Do not retroactively overwrite the historical evaluation prior to O022's arrival; create a **new run/snapshot** to preserve late-arrival trails and completeness deltas.

### 6.3. Overlapping Policies or Missing Effective Boundaries

If two policies both match A/RETAIL/VN/VND at a given instant, a direct JOIN can **duplicate one order into two rows** and corrupt metrics. The query uses `COUNT(*)` to catch `AMBIGUOUS_POLICY` before applying numbers.

In production, add non-overlapping constraints, such as `tstzrange` combined with a GiST exclusion constraint over scope columns (which may require `btree_gist`). Where unsupported, enforce checks at policy publish time and transactionally.

Do not make `valid_to` closed on both ends: at the exact transition timestamp, two policies would both be active. **Half-open intervals** ensure the old policy ends and the new one starts cleanly.

### 6.4. Missing Policy Is Not a Normal Value

Tenant C's record O016 has positive quantity/amount and matching multiplication. However, it **has no approved policy**. If evaluation code writes `COALESCE(hard_max_amount, 999999999)`, the system turns a **control gap** into a false PASS.

Instead, report `NO_ACTIVE_POLICY`, log the looked-up scope, and route to the owner to populate the reference catalog. If the business **intentionally imposes no limits** on tenant C, there must be an **explicit no-limit policy** with conditions, owner, and version—never inferred from the absence of a policy row.

### 6.5. Hard Breaches Can Stem From Policy Errors

A transaction hitting `HARD_LIMIT_BREACH` is not enough to assert staff misconduct or fraud. Possible causes include:

- Policy changed, but catalog update lagged.
- Misassigned channel, e.g., WHOLESALE tagged as RETAIL.
- Wrong `currency` or monetary unit.
- Quantity aggregated by package instead of item.
- Total amount includes fees/taxes while the rule assumed pre-tax/fee.
- Order has an approved exception not yet loaded.
- Duplicate events caused quantity/total to be double-counted.

**Quality conclusion:** a violation occurred against **the provided rules**; root cause requires evidence-based investigation rather than attributing blame.

## 7. Java 17+: Evaluator by Effective Policy

The Java 17+ example below uses `BigDecimal` to avoid binary floating-point errors when comparing monetary values. It evaluates **one order**, separates business status from missing-evidence types, and picks **exactly one policy** active at `orderedAt`.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class BusinessLimitAnomalyGate {
    enum OrderStatus { PAID, PENDING, CANCELLED }

    enum Finding {
        WITHIN_LIMIT,
        SOFT_LIMIT_ALERT,
        HARD_LIMIT_BREACH,
        INVALID_DOMAIN,
        TOTAL_MISMATCH,
        MISSING_EVIDENCE,
        NO_ACTIVE_POLICY,
        AMBIGUOUS_POLICY,
        PENDING_FINALIZATION,
        NOT_APPLICABLE,
        INVALID_CONTEXT,
        NOT_VISIBLE_AS_OF
    }

    enum Gate { PASS, WARN, HOLD, BLOCK }

    record LimitPolicy(
        String id,
        String tenant,
        String channel,
        String country,
        String currency,
        Instant validFrom,
        Instant validTo,
        long minQuantity,
        long maxQuantity,
        BigDecimal softMaxAmount,
        BigDecimal hardMaxAmount
    ) {}

    record Order(
        String id,
        String tenant,
        String channel,
        String country,
        String currency,
        OrderStatus status,
        Long quantity,
        BigDecimal unitPrice,
        BigDecimal totalAmount,
        Instant orderedAt,
        Instant ingestedAt
    ) {}

    record Evaluation(
        Finding finding,
        Gate gate,
        String policyId,
        String reason
    ) {}

    static Evaluation result(
        Finding finding, Gate gate, String policyId, String reason
    ) {
        return new Evaluation(finding, gate, policyId, reason);
    }

    static boolean inRange(Instant t, Instant from, Instant to) {
        return from != null && !t.isBefore(from)
            && (to == null || t.isBefore(to));
    }

    static Evaluation evaluate(
        Order o, List<LimitPolicy> catalog, Instant asOf
    ) {
        if (o == null || catalog == null || asOf == null
                || o.id() == null || o.id().isBlank()
                || o.tenant() == null || o.channel() == null
                || o.country() == null || o.currency() == null
                || o.status() == null || o.orderedAt() == null
                || o.ingestedAt() == null) {
            return result(
                Finding.INVALID_CONTEXT, Gate.HOLD, null,
                "MISSING_CONTEXT_OR_TIME"
            );
        }

        if (o.orderedAt().isAfter(asOf())
                || o.ingestedAt().isAfter(asOf())) {
            return result(
                Finding.NOT_VISIBLE_AS_OF, Gate.HOLD, null,
                "EVENT_NOT_YET_OBSERVABLE_AT_ASOF"
            );
        }
        if (o.status() == OrderStatus.CANCELLED) {
            return result(
                Finding.NOT_APPLICABLE, Gate.PASS, null,
                "PAID_LIMIT_RULE_EXCLUDED"
            );
        }
        if (o.status() == OrderStatus.PENDING) {
            return result(
                Finding.PENDING_FINALIZATION, Gate.HOLD, null,
                "WAIT_FOR_FINAL_STATE"
            );
        }
        if (o.quantity() == null || o.unitPrice() == null
                || o.totalAmount() == null) {
            return result(
                Finding.MISSING_EVIDENCE, Gate.HOLD, null,
                "REQUIRED_AMOUNT_OR_QUANTITY_MISSING"
            );
        }
        if (o.quantity() <= 0
                || o.unitPrice().signum() <= 0
                || o.totalAmount().signum() <= 0) {
            return result(
                Finding.INVALID_DOMAIN, Gate.BLOCK, null,
                "PAID_ORDER_NONPOSITIVE_VALUE"
            );
        }

        List<LimitPolicy> active = new ArrayList<>();
        for (LimitPolicy p : catalog) {
            if (p == null || p.validFrom() == null
                    || p.softMaxAmount() == null
                    || p.hardMaxAmount() == null) {
                return result(
                    Finding.INVALID_CONTEXT, Gate.HOLD, null,
                    "POLICY_CATALOG_INVALID"
                );
            }
            if (Objects.equals(o.tenant(), p.tenant())
                    && Objects.equals(o.channel(), p.channel())
                    && Objects.equals(o.country(), p.country())
                    && Objects.equals(o.currency(), p.currency())
                    && inRange(o.orderedAt(), p.validFrom(), p.validTo())) {
                active.add(p);
            }
        }

        if (active.isEmpty()) {
            return result(
                Finding.NO_ACTIVE_POLICY, Gate.HOLD, null,
                "NO_POLICY_FOR_SCOPE_AND_BUSINESS_TIME"
            );
        }
        if (active.size() > 1) {
            return result(
                Finding.AMBIGUOUS_POLICY, Gate.BLOCK, null,
                "OVERLAPPING_POLICIES"
            );
        }

        LimitPolicy p = active.get(0);
        // Lesson assumes total = quantity * unitPrice, excluding tax/fees.
        BigDecimal computed = o.unitPrice().multiply(
            BigDecimal.valueOf(o.quantity())
        );
        if (o.totalAmount().compareTo(computed) != 0) {
            return result(
                Finding.TOTAL_MISMATCH, Gate.BLOCK, p.id(),
                "AMOUNT_NOT_EQUAL_QUANTITY_TIMES_PRICE"
            );
        }
        if (o.quantity() < p.minQuantity()
                || o.quantity() > p.maxQuantity()
                || o.totalAmount().compareTo(p.hardMaxAmount()) > 0) {
            return result(
                Finding.HARD_LIMIT_BREACH, Gate.BLOCK, p.id(),
                "BUSINESS_HARD_BOUND_EXCEEDED"
            );
        }
        if (o.totalAmount().compareTo(p.softMaxAmount()) > 0) {
            return result(
                Finding.SOFT_LIMIT_ALERT, Gate.WARN, p.id(),
                "SOFT_THRESHOLD_EXCEEDED"
            );
        }
        return result(
            Finding.WITHIN_LIMIT, Gate.PASS, p.id(),
            "PASSED_CURRENT_BUSINESS_LIMITS"
        );
    }

    public static void main(String[] args) {
        List<LimitPolicy> policies = List.of(
            new LimitPolicy(
                "A-RETAIL-v1","A","RETAIL","VN","VND",
                Instant.parse("2026-11-01T00:00:00Z"),
                Instant.parse("2026-12-10T00:00:00Z"),
                1,10,
                new BigDecimal("2000000"),
                new BigDecimal("5000000")
            ),
            new LimitPolicy(
                "A-RETAIL-v2","A","RETAIL","VN","VND",
                Instant.parse("2026-12-10T00:00:00Z"),
                null,1,12,
                new BigDecimal("2500000"),
                new BigDecimal("6000000")
            )
        );

        Instant asOf = Instant.parse("2026-12-12T00:00:00Z");
        Order oldLimitBreach = new Order(
            "O004","A","RETAIL","VN","VND",OrderStatus.PAID,
            11L,new BigDecimal("100000"),new BigDecimal("1100000"),
            Instant.parse("2026-12-09T12:00:00Z"),
            Instant.parse("2026-12-09T12:02:00Z")
        );
        Order newLimitValid = new Order(
            "O008","A","RETAIL","VN","VND",OrderStatus.PAID,
            11L,new BigDecimal("200000"),new BigDecimal("2200000"),
            Instant.parse("2026-12-10T01:00:00Z"),
            Instant.parse("2026-12-10T01:02:00Z")
        );
        Order badTotal = new Order(
            "O006","A","RETAIL","VN","VND",OrderStatus.PAID,
            2L,new BigDecimal("150000"),new BigDecimal("310000"),
            Instant.parse("2026-12-09T14:00:00Z"),
            Instant.parse("2026-12-09T14:02:00Z")
        );

        System.out.println(evaluate(oldLimitBreach, policies, asOf));
        // HARD_LIMIT_BREACH / BLOCK / A-RETAIL-v1
        System.out.println(evaluate(newLimitValid, policies, asOf));
        // WITHIN_LIMIT / PASS / A-RETAIL-v2
        System.out.println(evaluate(badTotal, policies, asOf));
        // TOTAL_MISMATCH / BLOCK / A-RETAIL-v1
    }
}
~~~

### 7.1. Why Does Java Avoid `double` for Money?

`double` uses binary representation, which can introduce rounding errors in decimal arithmetic. For money and thresholds, `BigDecimal` allows exact `compareTo` comparisons against explicitly represented decimals. Real systems also need:

- Currency-specific rounding modes and tax/discount rules.
- Valid decimal places per currency unit.
- Distinction between raw and standardized values.
- Alignment of SQL/Java formulas on the same test fixtures.
- Policy versions and catalog snapshots.
- Full evidence verification before letting a batch PASS.

The example only uses VND when looking up the two Java policies; a USD order cannot borrow VND limits for evaluation. Java returns `NO_ACTIVE_POLICY` when the catalog lacks a threshold for that scope, rather than applying an infinite default limit.

### 7.2. Production Cases Java Still Needs to Handle

This snippet is an **illustrative model**. A real system must add:

1. Uniqueness, effective bounds, and approval authority of policy records.
2. Verification that policy versions and rule sets are fully loaded; never trust a cache missing partitions.
3. Clock-skew, timezone, and future-timestamp rules.
4. Optional/nullable fields conditioned on business status.
5. Checks for discounts, taxes, shipping fees, refunds, and unit conversions.
6. Multiple rule findings on the same record.
7. Duplicate event / idempotent replay checks and manifest coverage.
8. Measuring status from the consumer perspective, not merely successful function calls.
9. False-alert cost, escalation, and exception workflows.
10. Boundary tests **equal to the threshold**, immediately before/after effective time, and with missing policies.

## 8. Designing Quality Gates at Record and Batch Levels

### 8.1. Per-Record Decisions

| Status | Illustrative Gate | Required Action |
| --- | --- | --- |
| `WITHIN_LIMIT` | PASS | Can proceed to remaining rules. |
| `SOFT_LIMIT_ALERT` | WARN or REVIEW | Do not auto-delete; verify documentation/business group. |
| `HARD_LIMIT_BREACH` | BLOCK | Quarantine/block publishing within required scope. |
| `INVALID_DOMAIN` | BLOCK | Investigate producer/schema; do not blindly coerce to positive. |
| `TOTAL_MISMATCH` | BLOCK | Reconcile monetary components, tax/discount, and version. |
| `MISSING_EVIDENCE` | HOLD; BLOCK if SLA exceeded | Collect or repair missing data. |
| `NO_ACTIVE_POLICY` | HOLD | Supply authoritative reference contract. |
| `AMBIGUOUS_POLICY` | BLOCK config | Do not pick one limit arbitrarily. |
| `PENDING_FINALIZATION` | Monitor timeliness | Exclude from PAID evaluation rate for now. |
| `NOT_APPLICABLE` | N/A for this rule | Do not count as a false PASS in the PAID set. |

**A record can PASS limit rules yet BLOCK on another rule** (bad FK reference, ledger mismatch, duplicate order). The overall decision must aggregate results across **the entire mandatory rule suite**, not just one classification from this lesson.

### 8.2. Batch Gate: Hard Failures Must Not Be "Averaged Out"

Out of the 22 fixture rows:

- **5 WITHIN_LIMIT**
- **5 SOFT_LIMIT_ALERT**
- **4 HARD_LIMIT_BREACH**
- **1 TOTAL_MISMATCH**
- **2 INVALID_DOMAIN**
- **1 MISSING_EVIDENCE**
- **2 NO_ACTIVE_POLICY**
- **1 PENDING_FINALIZATION**
- **1 NOT_APPLICABLE**

If the contract requires **every PAID order to pass**, the batch has **7 explicitly BLOCKed orders** (4 hard-limit + 1 total mismatch + 2 invalid-domain) and **3 HOLD orders** (1 missing evidence + 2 missing policy). The batch-level gate is **BLOCK**—it cannot be called PASS simply because pass/warn rows outnumber failures.

A company may permit **partial publish** after quarantining defective orders, provided it retains:

- `expected_paid_orders` from source/manifest.
- Counts of `accepted`, `warned`, `blocked`, `held`, and out-of-scope records.
- Monetary totals and row counts per group **in the same currency**, never summing VND and USD.
- Referenced policy/rule versions and snapshots.
- Consumer approval to consume an incomplete set.
- Replay path for held orders and downstream report adjustment mechanisms.

**Do not turn `HARD_LIMIT_BREACH` into `WITHIN_LIMIT` simply by excluding breached records from the denominator.** If the contract forbids partial publishing, block the data product.

### 8.3. Policy Catalog Governance Needs a Gate Too

Publishing the **policy catalog** must be protected:

~~~mermaid
flowchart TD
    A["Business proposes soft/hard limits"] --> B["Approve scope, currency, interval, owner"]
    B --> C["Check overlap/gap/priority"]
    C --> D{"Policy gate"}
    D -->|PASS| E["Publish versioned policy snapshot"]
    D -->|BLOCK| F["Quarantine config / fix contract"]
    E --> G["Select as-of policy per event"]
    G --> H["Check values / arithmetic"]
    H --> I{"Data quality gate"}
    I -->|PASS| J["Publish trusted snapshot"]
    I -->|WARN| K["Review / accepted exception"]
    I -->|HOLD/BLOCK| L["Quarantine / incident / replay"]
    G --> M["Metrics + audit + lineage"]
    L --> G
~~~

Never let a catalog with overlapping policies or unapproved missing scopes become a "trusted" reference source for downstream consumers.

## 9. Measuring Anomalies by Partition, Group, and Time

A high alert rate in the fixture exists because we intentionally injected defective rows. In real systems, monitoring needs **contextual baselines**, spike thresholds, and explainability.

| Metric | Numerator/Denominator or Grain | Meaning |
| --- | --- | --- |
| `eligible_paid_orders` | Observed PAID orders in partition | Clear business denominator. |
| `limit_evaluable_orders` | Unique policy, valid numbers, matching total | Rows truly eligible for limit evaluation. |
| `soft_limit_alerts` | Orders above soft, not above hard | Tracks volume requiring review. |
| `hard_limit_breaches` | Orders breaching quantity/hard amount | Detects block-worthy violations. |
| `invalid_domain_orders` | PAID orders with out-of-domain values | Separates validity errors from outliers. |
| `missing_evidence_orders` | Orders missing required calculation fields | Measures completeness gap. |
| `no_active_policy_orders` | Orders without an active policy | Measures reference coverage. |
| `ambiguous_policy_orders` | Orders with multiple active policies | Detects overlapping configurations. |
| `policy_coverage_pct` | PAID with unique policy / PAID | Does not guarantee limit-evaluable data. |
| `limit_alert_pct` | (Soft + hard) / limit-evaluable | Analyzes exceedances within comparable set. |
| `unresolved_pct` | HOLD/UNKNOWN / PAID | Surfaces inconclusive records. |
| `exception_count` | Approved and currently active exceptions | Monitors overuse of exceptions. |
| `late_event_count` | Events arriving late per SLA/partition | Tracks timeliness separately from magnitude anomalies. |
| `rule_policy_version` | Version per run/partition | Reproducibility and historical comparison. |

### 9.1. Aggregating Numerators and Denominators Properly

Do not take a simple average of `limit_alert_pct` across tenant A (10,000 orders) and tenant B (10 orders). The aggregate rate is:

\[
\frac{\text{sum of (soft + hard) across non-overlapping groups}}
{\text{sum of limit-evaluable across those groups}}.
\]

When groups use different currencies, you may sum **order counts** when threshold definitions and statuses match; **never directly sum VND and USD monetary amounts** without an approved conversion rule.

If there are zero evaluable records (denominator 0), the rate metric must be **NULL/N/A**, never reporting 0% or 100% to mask missing data.

### 9.2. Distinguishing Anomaly Rate From Data-Quality Failure Rate

- **Business-limit alert rate:** share of orders exceeding soft or hard limits within the limit-evaluable set.
- **Hard data-quality failure rate:** share BLOCKed by any approved hard rule, including invalid-domain and total-mismatch.
- **Reference gap rate:** share missing policies/context.
- **Completeness:** received orders vs. manifest.
- **Timeliness:** orders/snapshots ready on time.
- **Accuracy:** whether transaction values match authoritative source documents.

A system with 0% hard-limit breaches could still have **lost 40% of source orders**; monitoring only anomaly rates makes missing data look "better". Therefore, every anomaly dashboard needs **coverage and pipeline health** metrics.

### 9.3. Spike Patterns Requiring Investigation

- Soft-breach rate spikes for one tenant after a legitimate campaign.
- Hard-breach orders jump in a single hour after an ETL change.
- `INVALID_DOMAIN` rises when a producer alters refund conventions while downstream still applies PAID rules.
- `NO_ACTIVE_POLICY` rises after launching a new country or currency.
- `AMBIGUOUS_POLICY` appears after a catalog deploy without overlap checks.
- `TOTAL_MISMATCH` increases when a new pricing model adds taxes or fees.
- Orders entering REVIEW surge, exceeding team capacity within SLA.
- Pass rate rises simultaneously as manifest coverage drops: likely missing data rather than improved quality.

Never diagnose solely from a metric spike: inspect **source, policy version, effective times, recent deployments, and approved business changes**.

## 10. Investigating and Remediating Out-of-Limit Records

A resilient handling workflow:

1. **Isolate:** find `order_id`, tenant, channel, currency, business date, source, and rule code.
2. **Preserve raw data:** retain quantity, unit price, total, timestamps, source event ID, and ingestion time.
3. **Verify policy:** right owner, scope, currency, version, effective interval, and business status.
4. **Distinguish source defect from valid exception:** inspect order details, promo contracts, supporting docs, and approval evidence.
5. **Do not tamper to pass thresholds:** never change amounts, split orders, switch channels, or inject `approved=true` without evidence.
6. **Remediate at the authoritative source:** fix mapping/contract/policy or supply missing data.
7. **Versioned replay:** use event IDs and idempotency keys; re-evaluate against the right source snapshot/policy.
8. **Reconcile:** counts of PAID, accepted, quarantined, totals by currency, and other hard rules before/after.
9. **Record history:** status at detection, handler, evidence, versions, and post-check outcomes.
10. **Monitor post-fix:** confirm the anomaly does not recur from the new change.

For **O003** (5M = hard limit), never escalate it to `HARD_LIMIT_BREACH` due to misusing `>=`. For **O008** (11 items after v2 took effect), do not flag a v1 breach by picking the wrong timestamp.

### 10.1. Root-Cause Analysis and Troubleshooting Guide

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Mass hard quantity breaches | SKU packaging changed, unit conversion bug | Unit contracts, UOM, packs/units. |
| Total amount mismatch | Taxes/discounts omitted or ETL bug | Reconcile against approved source formula. |
| Hard amount breaches only in new tenant | Missing scoped policy or misassigned tenant | Catalog coverage, namespace, owner. |
| USD amounts checked against VND limit | Missing currency in JOIN | Scope keys, mixed-currency tests. |
| Alerts right at policy transition hour | Overlapping or gapped effective intervals | Half-open intervals, timezone, effective timestamp. |
| Anomaly rate rises after release | Producer changed format or pricing logic | Schema version, deployment timeline, raw diff. |
| Many transactions at exact max amount | Valid price cap or data *capping* | Distribution around boundary, source verification, app logs. |
| Over-limit order yet approved | Authorized exception | Exception ID, amount, timestamp, and approver. |

### 10.2. "Quarantine" Must Preserve Evidence and Blast Radius

A held record needs:

| Field | Example | Purpose |
| --- | --- | --- |
| `record_ref` | O005 | Business key searchable in incident store. |
| `rule_code` | `AMOUNT_HARD_LIMIT` | Specific finding. |
| `rule_version / policy_id` | `A-RETAIL-v1` | Reproduces threshold values. |
| `observed_value / allowed_value` | 6,000,000 / 5,000,000 VND | Comparison evidence with units. |
| `ordered_at / ingested_at` | Two UTC timestamps | Verifies as-of policy and latency. |
| `source_snapshot / evaluation_run` | Input/check versions | Prevents relying on stale evidence. |
| `quality_status` | BLOCK | Controls publishing. |
| `owner / recheck_due_at` | Owning team and due date | Prevents endless quarantine accumulation. |
| `exception_ref` | When present | Distinguishes approved exceptions from policy gaps. |

If records contain personal data, never put sensitive IDs, names, or transaction details onto common metric labels; the quarantine store must enforce access control and retention policies.

## 11. Advanced Cases

### 11.1. Seasonality, Business Days, and Campaign Rules

A store may temporarily raise limits during a trade fair. The safe approach is creating a **new policy with explicit `valid_from/valid_to` and conditions**, rather than making it permanent.

If policy precedence keys on `campaign_id`, require:

- Source-verified Campaign ID active at event time.
- Explicit scope: tenant, country, channel, SKU/campaign group.
- Explicit precedence rule when general and special policies overlap.
- Verification that **exactly one effective policy matches** after precedence.
- Post-campaign audit.

Never use an over-limit order amount as justification to auto-assign a campaign.

### 11.2. Per-Customer Limits Without Inferred Attributes

A tenant may have limits tied to **customer contracts**. Use **authoritative and authorized** segment/contract attributes; never infer income, age, or sensitive attributes from addresses/phone numbers to set limits.

If segment is unverified, return `UNKNOWN_SEGMENT` or use an **explicitly approved fallback policy**, rather than picking a favorable tier to inflate PASS rates.

### 11.3. Statistical Quantiles Assist Detection but Do Not Replace Hard Bounds

A process can additionally monitor `p99` by tenant/channel to detect distribution shifts. However:

- p99 only describes the **observed distribution**, not what is permitted.
- With small samples or mixed currencies, p99 loses meaning.
- A dataset missing high-value records can make p99 drop abnormally.
- If historical data contains errors, quantiles will learn those errors.
- Change hard policies only after approval and impact assessment.

Thus, **business bounds** and **statistical anomaly detectors** should emit **two distinct sets of findings with separate provenance**; they can be combined in an investigation view, not merged into an unexplainable single score.

### 11.4. Totals, Ratios, and Cross-Field Limits

Examples of contract checks:

- `net_amount <= gross_amount` unless defined exceptions apply.
- `discount_pct BETWEEN 0 AND 100` when the unit is percent; if the source uses a 0–1 fraction, convert properly.
- `shipped_quantity <= ordered_quantity` in systems prohibiting overshipment.
- `paid_at >= created_at` once timezone/clock skew is handled.
- `inventory_after = inventory_before + receipts - issues` when the ledger is finalized.

An individual field may fall within limits while **cross-field relationships still conflict**. That is why this lesson checks `TOTAL_MISMATCH` before applying total-amount limits.

### 11.5. Set-Level Limits Instead of Row-Level Limits

For example, "each customer may have at most 3 completed orders per day" requires aggregation over `(customer_identity, business_date)`, not just single-order checks. This requires:

1. Starting from a **completeness-verified** order set without dropping hard-to-process orders.
2. Deduplicating event/order IDs at grain.
3. Defining business date/timezone and which statuses count toward the quota.
4. Grouping by verified identity, avoiding accidental merging via shared phone/email.
5. Comparing total counts against the effective contract threshold.
6. Reporting both affected customers and affected orders—two different grains.

Never run `COUNT(*)` on raw CDC ignoring retries, as one order can produce multiple technical events.

## 12. Hands-On Exercises

Using `business_limit_policies`, `sales_orders`, and the views `order_limit_evaluations` and `business_limit_findings`:

1. **Concepts:** state the differences among statistical outlier, soft alert, hard breach, and invalid-domain. Is a very large order necessarily wrong data?
2. **Policy scope:** why does the same 25,000,000 VND have different meanings in RETAIL vs. WHOLESALE?
3. **Boundaries:** O003 equals hard amount, O014 equals soft amount. Why are they not hard breach and soft alert, respectively?
4. **Effective date:** O004 and O008 both have quantity 11, yet yield two different statuses. Which policies apply?
5. **Late events:** O022 arrives Dec 11 for business date Dec 09. Select policy by `ordered_at` or `ingested_at`? Why?
6. **Denominators:** verify 22 visible, 20 PAID, 14 limit-evaluable. Why are 20 and 14 not interchangeable?
7. **Missing evidence:** O007 lacks quantity. Why must `NULL` not be interpreted as 0 or "within limit"?
8. **Missing policy:** what statuses must O016 and O021 return? What goes wrong if A/VND policy is applied to USD?
9. **Amount reconciliation:** O006 has `total_amount=310000` and `quantity×unit_price=300000`. Why block before checking amount limits?
10. **Rule findings:** query `business_limit_findings`; check total finding occurrences and affected orders. Add one order breaching both quantity and hard amount and explain why the two counts diverge.
11. **Catalog governance:** write SQL or pseudo-SQL to detect policy overlap. Why do half-open intervals prevent transition-time errors?
12. **Java:** run `BusinessLimitAnomalyGate` on O004/O008/O006. Add tests for O005, O007, O021, and an overlapping policy.
13. **Soft thresholds:** if v1 soft max rises from 2M to 3M while hard stays at 5M, which statuses in A/RETAIL v1 could change? May historical results be retroactively altered?
14. **Partial publish:** suppose a consumer accepts only complete reports. Can 5 WITHIN_LIMIT and 5 SOFT_LIMIT_ALERT be published while dropping the rest?
15. **Set limits:** design a rule for total orders per customer/day, explaining how to avoid counting retries.
16. **Exchange rates:** if a source sends a USD order, what reference data is needed to compare against a VND limit? Why not use current spot rates arbitrarily?
17. **Monitoring:** when hard breaches rise post-deploy, list at least five hypotheses and the metric suite to inspect.
18. **End-to-end evaluation:** propose a quality gate combining business limits with completeness, validity, accuracy, consistency, uniqueness, and timeliness.

### Quick Check Answers

- **22 rows** in the Dec 12 snapshot, consisting of **20 PAID**, **1 CANCELLED**, **1 PENDING**.
- **5 WITHIN_LIMIT:** O001, O008, O011, O014, O022.
- **5 SOFT_LIMIT_ALERT:** O002, O003, O009, O012, O015.
- **4 HARD_LIMIT_BREACH:** O004, O005, O010, O013.
- **1 TOTAL_MISMATCH:** O006; **2 INVALID_DOMAIN:** O019, O020.
- **1 MISSING_EVIDENCE:** O007; **2 NO_ACTIVE_POLICY:** O016, O021.
- **14 limit-evaluable orders = 5+5+4**; soft + hard rate on this set is **9/14 ≈ 64.29%**, hard alone **4/14 ≈ 28.57%**.
- **18/20 = 90%** of PAID orders have exactly one effective policy, yet some of them are still missing/invalid.
- **7 verified BLOCK orders** counting 4 hard breaches + 1 total mismatch + 2 invalid-domain; **3 HOLD orders** lack sufficient basis; batch-wide gate under a strict contract is **BLOCK**.
- **O004** uses v1 (max quantity 10), **O008** uses v2 (max 12), **O022** uses v1 despite late ingestion.
- `MAX` or `COALESCE(policy_limit, very_large_number)` is not how to handle missing policies; records must be held in an unverified state.

## Key Takeaways

**Detecting anomalies via business limits must rely on exact context and effective policies, not merely spotting big or small numbers.** Distinguish **soft alerts, hard breaches, invalid-domain, missing evidence, and missing/overlapping policies**; check units/currencies, status, and calculation formulas before comparing thresholds; match by **business time**, not late ingestion time. Preserve **raw data + findings + policy/rule versions + snapshots**, measure exact denominators, and combine quality gates, PostgreSQL, Java 17, quarantine, and auditable replay to detect anomalies without auto-deleting valid data or letting real defects slip through.
