# Handling Missing Values and Unknown States in Quality Rules

## Learning objectives

After this lesson, you can:

1. Distinguish **missing values**, **unknown values**, **not applicable**, **pending enrichment**, and **invalid values** in business contexts.
2. Explain SQL's three-valued logic—**TRUE**, **FALSE**, **UNKNOWN**—especially when expressions encounter `NULL`.
3. Design quality rules returning **PASS / FAIL / UNKNOWN / NOT_APPLICABLE**, with explicit applicability and criticality-based handling.
4. Measure rule pass rates, unevaluated rates, and completeness accurately without silently dropping failing records from denominators.
5. Build PostgreSQL queries and Java 17 evaluators to classify records while avoiding common pitfalls with `WHERE`, `CHECK`, `COUNT`, `COALESCE`, and `NOT IN`.
6. Route indeterminate records into observation, quarantine, enrichment, reconciliation, and deadline-driven re-evaluation workflows.

## 1. Why must a rule handle unknown states?

In the **DATA_QUALITY** module, quality goes beyond matching data types or formats. All six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—are affected differently when data is missing or unverified.

For instance, an order has `status = 'PAID'` without a `paid_at` timestamp. If the business contract requires payment time immediately upon entering `PAID`, that violates **conditional consistency/completeness**. Conversely, if the order is still `PENDING`, omitting `paid_at` is completely normal.

More subtly, if `status` is SQL `NULL`, the question “is the order PAID yet missing `paid_at`?” **lacks enough information to answer**. If `status` holds the string `'UNKNOWN'` outside allowed states, the status field itself **is invalid**; do not default the order to PENDING merely to simplify computation.

A sound rule engine must distinguish:

- **FAIL:** evidence proves the defined condition was violated.
- **UNKNOWN:** insufficient evidence to decide PASS or FAIL.
- **NOT_APPLICABLE:** rule does not apply to the subject per verified conditions.
- **PASS:** sufficient evidence confirms the rule is satisfied.

Ignoring these states leads to two mistakes: letting unverified data **pass as valid**, or flagging errors on fields **that never needed to exist**.

## 2. Classifying missing values and business states

### 2.1. Easily confused states

| State/cause | Meaning | Example | Handling |
|---|---|---|---|
| **Required missing** | Value mandated by contract is absent | `order_id = NULL` on a confirmed order | **FAIL** on completeness rule |
| **Unknown** | A real value may exist, yet reliable evidence is lacking | Beneficiary not yet identified | **UNKNOWN** on dependent rules; investigate/enrich |
| **Not applicable** | Rule or attribute does not apply to this subject | `paid_at` on a PENDING order | **NOT_APPLICABLE** on paid-at rule |
| **Pending update** | Data is expected to arrive within the business SLA window | PAID record awaiting payment-event sync | Temporary state; re-evaluate on deadline |
| **Invalid** | Value is present yet violates domain or constraints | `status = 'UNKNOWN'` when domain allows only PAID/PENDING/... | **FAIL** on validity; dependent rules may be **UNKNOWN** |
| **Redacted** | Value masked due to access controls | Account number displayed as `'***'` | Never treat masked placeholder as real value; verify via authorized source |
| **Valid zero value** | Numeric 0 carries real business meaning | Zero-fee promo = 0 VND | Never convert 0 to NULL out of confusion with missing |
| **Blank from cleanup defect** | Empty/whitespace string instead of real data | `customer_id = '   '` | Normalize when checking completeness, retain error origin |

Tokens such as `'UNKNOWN'`, `'N/A'`, `'NULL'`, and `'-'` are **ordinary text strings**, not SQL `NULL`. Treat them as placeholders only if **that field's data contract** explicitly defines them as such. For instance, `'N/A'` could be a real business code in another system.

**Missingness is context-dependent.** An empty field on an unpaid order may be not applicable; the same empty field on a settled order can be a critical defect.

### 2.2. Two questions to ask when encountering empty values

1. **Is a value required?** Check subject type, status, timestamp, data product, and contract rules.
2. **If required, is it due yet?** If sync allows 5 minutes, do not emit a final failure at 30 seconds; monitor and transition to FAIL once past deadline.

You can track `missing_reason` or `evidence_status` using agreed codes such as `NOT_PROVIDED`, `NOT_YET_AVAILABLE`, `NOT_APPLICABLE`, `REDACTED`. Generate these flags from **real evidence**, never guessing solely from a `NULL`.

## 3. Three-valued logic in SQL

SQL uses **TRUE / FALSE / UNKNOWN** logic whenever expressions encounter `NULL`. In PostgreSQL, an indeterminate boolean expression evaluates to `NULL`.

~~~sql
SELECT
    NULL = NULL         AS equals_null,     -- NULL (UNKNOWN)
    NULL <> 100         AS not_equal_100,   -- NULL (UNKNOWN)
    NOT (NULL = 100)    AS negated_unknown, -- NULL (UNKNOWN)
    NULL IS NULL        AS is_missing,      -- TRUE
    NULL IS NOT NULL    AS is_present,      -- FALSE
    100 IS DISTINCT FROM NULL AS differs;  -- TRUE
~~~

Never write `column = NULL` or `column <> NULL` to find missing data. Use `IS NULL` and `IS NOT NULL`. When comparing two values where `NULL` itself counts as a comparable state, PostgreSQL offers `IS DISTINCT FROM` and `IS NOT DISTINCT FROM`.

### 3.1. Basic truth table

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | TRUE | FALSE | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | TRUE | UNKNOWN | TRUE |
| UNKNOWN | FALSE | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Negation: `NOT TRUE = FALSE`, `NOT FALSE = TRUE`, and `NOT UNKNOWN = UNKNOWN`.

Thus, the expression:

~~~sql
status <> 'PAID' OR paid_at IS NOT NULL
~~~

evaluates to **UNKNOWN** when `status IS NULL` and `paid_at IS NULL`. It can also evaluate to **TRUE** if `status = 'UNKNOWN'` (invalid string) because `'UNKNOWN' <> 'PAID'` is TRUE. Returning TRUE there **is not valid proof that consistency passed**, since a valid status is a prerequisite.

### 3.2. `WHERE` retains only TRUE conditions

~~~sql
-- The orders table may contain NULL status values.
SELECT * FROM orders WHERE status = 'PAID';
SELECT * FROM orders WHERE status <> 'PAID';
~~~

If `status` is NULL, **neither query returns that row**, because `UNKNOWN` is not TRUE. Consequently, you cannot sum row counts from both queries and claim every row was inspected.

To classify transparently:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_rows,
    COUNT(*) FILTER (WHERE status <> 'PAID') AS known_non_paid_rows,
    COUNT(*) FILTER (WHERE status IS NULL) AS missing_status_rows
FROM orders;
~~~

Interpret outputs with domain rules in mind: `known_non_paid_rows` can still hold invalid statuses like `'UNKNOWN'` or `'PAIX'`. Measure status validity separately.

### 3.3. `CASE WHEN` and `CHECK` pitfalls

In `CASE WHEN condition THEN ...`, the `THEN` branch runs only when `condition` is **TRUE**. For FALSE or UNKNOWN, execution falls through to the next branch or `ELSE`.

~~~sql
SELECT CASE
         WHEN NULL > 0 THEN 'PASS'
         ELSE 'FAIL'
       END AS result;
-- Returns FAIL, even though NULL has not proven > 0 is false.
~~~

When four outcomes are needed, classify `NULL` explicitly first:

~~~sql
SELECT CASE
         WHEN amount_vnd IS NULL THEN 'UNKNOWN'
         WHEN amount_vnd >= 0 THEN 'PASS'
         ELSE 'FAIL'
       END AS amount_validity
FROM orders;
~~~

Crucial PostgreSQL behavior: `CHECK (amount_vnd >= 0)` **permits** `amount_vnd IS NULL`, because CHECK rejects only **FALSE** and accepts UNKNOWN. If amount is mandatory, combine **NOT NULL** or an explicit null-rejecting CHECK:

~~~sql
CREATE TABLE invoice_lines (
    line_id BIGINT PRIMARY KEY,
    amount_vnd NUMERIC(18, 2) NOT NULL,
    CONSTRAINT amount_nonnegative CHECK (amount_vnd >= 0)
);
~~~

Do not enforce NOT NULL on **validly optional** fields; define constraints per data type.

### 3.4. The `NOT IN` trap when subqueries contain NULL

~~~sql
-- May unexpectedly return 0 rows if reference_ids.id contains NULL.
SELECT id
FROM candidate_ids
WHERE id NOT IN (SELECT id FROM reference_ids);
~~~

When the subquery returns any `NULL`, `NOT IN` evaluates to UNKNOWN for every non-matching value, filtering out all rows. To find keys absent from a reference table, prefer `NOT EXISTS`:

~~~sql
SELECT c.id
FROM candidate_ids AS c
WHERE c.id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM reference_ids AS r
      WHERE r.id = c.id
  );
~~~

`c.id IS NULL` must be reported separately under **key completeness**. `NOT EXISTS` validates referential existence for present IDs; it does not resolve missing source keys.

## 4. Designing rules with applicability and pass conditions

A quality rule should specify **two layers**:

1. **Does it apply?** E.g., `paid_at` is required only for confirmed `PAID` orders.
2. **If applicable, is evidence sufficient to evaluate and pass?** If `status` is NULL or out of domain, it is uncertain whether the order falls in scope.

Specification example:

~~~text
rule_id: DQ-ORDER-PAIDAT-01
dimension: CONSISTENCY
dataset: orders_current
grain: order_id (one row per current order)
prerequisite: status belongs to approved enum
applicability: status = PAID
assertion: paid_at IS NOT NULL
when_status_missing_or_invalid: UNKNOWN for this rule
when_non_paid_status: NOT_APPLICABLE
when_paid_without_paid_at: FAIL
when_paid_with_paid_at: PASS
owner: Order Data Owner
allowed_convergence: only if documented and bounded
evidence: status, paid_at, rule_version, observed_at
~~~

**Important distinction:** if `status = 'UNKNOWN'` violates the enum, it receives **FAIL on the status validity rule** and **UNKNOWN on the status-dependent `paid_at` rule**. There is no contradiction: one record can fail rule A while being unevaluatable under rule B.

### 4.1. Decision matrix for the `paid_at` rule

| status | paid_at | Status validity | PAID order `paid_at` rule | Reason |
|---|---|---|---|---|
| PAID | Present | PASS | **PASS** | In scope and evidence present |
| PAID | NULL | PASS | **FAIL** | Applicable yet missing required field |
| PENDING | NULL | PASS | **NOT_APPLICABLE** | Order not paid |
| CANCELLED | NULL | PASS | **NOT_APPLICABLE** | Outside this rule |
| NULL | NULL | UNKNOWN | **UNKNOWN** | Applicability scope cannot be determined |
| String `'UNKNOWN'` out of domain | NULL | FAIL | **UNKNOWN** | Input status untrusted |
| SHIPPED | Present | PASS | **NOT_APPLICABLE** | Current rule applies only to PAID |

If business requires `paid_at` on SHIPPED orders, create a **separate rule** or explicitly expand applicability. Never silently alter rules across time periods, as that breaks comparability.

### 4.2. When to use UNKNOWN instead of FAIL

- **UNKNOWN** when evidence is insufficient to prove pass/fail for that specific rule—for instance, missing unverified reference data.
- **FAIL** when a mandatory value remains missing **past deadline**, or a present value violates the rule.
- **NOT_APPLICABLE** when confirmed **outside scope**.
- **PASS** when applicability holds and all mandatory conditions are verified met.

Depending on data-product requirements, higher-level gates can turn UNKNOWN into **do not publish / do not execute**. Strict operational handling does not mean rule evidence became FALSE: store **evaluation state** and **operational decision** in separate fields.

## 5. Running data example

Suppose `orders_current` holds **one current row per `order_id`**. Allowed statuses are `PENDING`, `PAID`, `SHIPPED`, `CANCELLED`. `customer_id` is mandatory; order amount is non-negative. `paid_at` is required for PAID orders, and assume at this snapshot **the allowed sync grace period has expired**.

| order_id | customer_id | amount_vnd | status | paid_at |
|---|---|---:|---|---|
| O01 | C01 | 100 | PAID | 09:02 |
| O02 | C02 | 200 | PAID | NULL |
| O03 | C03 | 50 | PENDING | NULL |
| O04 | Empty string | 70 | NULL | NULL |
| O05 | C05 | -5 | `'UNKNOWN'` | NULL |
| O06 | C06 | NULL | SHIPPED | 09:15 |
| O07 | C07 | 80 | CANCELLED | NULL |
| O08 | NULL | 150 | PAID | 09:45 |

From these 8 rows:

| Rule | PASS | FAIL | UNKNOWN | NOT_APPLICABLE |
|---|---:|---:|---:|---:|
| Mandatory `customer_id` completeness | 6 | 2 | 0 | 0 |
| `amount_vnd >= 0` validity (NULL evaluated separately) | 6 | 1 | 1 | 0 |
| `status` domain validity | 6 | 1 | 1 | 0 |
| `paid_at` required **if** status = PAID | 2 | 1 | 2 | 3 |

Key conclusions:

- `O04` has NULL status → **UNKNOWN** for status validity and **UNKNOWN** for the `paid_at` rule since applicability is unknown.
- `O05` has string `'UNKNOWN'` → **FAIL** on validity, **UNKNOWN** on `paid_at`; amount `-5` also **FAILs** amount validity.
- `O06` has NULL amount → **UNKNOWN** for non-negative comparison, yet **FAIL** on amount completeness if amount is mandatory.
- `O03`, `O06`, and `O07` do not fall under the PAID-only `paid_at` rule → **NOT_APPLICABLE**.

**Never combine defects across dimensions by summing FAIL counts across rules.** One row can violate multiple rules or simultaneously FAIL a prerequisite rule and be UNKNOWN on a dependent rule.

## 6. PostgreSQL practice: classifying each record

The **PostgreSQL** snippets below create temporary tables so they can run standalone. Timestamps are illustrative; all use time zone `+07`.

### 6.1. Create exercise data

~~~sql
CREATE TEMP TABLE dq_orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT,
    amount_vnd NUMERIC(18,2),
    status TEXT,
    paid_at TIMESTAMPTZ
);

INSERT INTO dq_orders
    (order_id, customer_id, amount_vnd, status, paid_at)
VALUES
    ('O01','C01', 100,'PAID','2026-12-09 09:02:00+07'),
    ('O02','C02', 200,'PAID',NULL),
    ('O03','C03',  50,'PENDING',NULL),
    ('O04','',     70,NULL,NULL),
    ('O05','C05',  -5,'UNKNOWN',NULL),
    ('O06','C06',NULL,'SHIPPED','2026-12-09 09:15:00+07'),
    ('O07','C07',  80,'CANCELLED',NULL),
    ('O08',NULL, 150,'PAID','2026-12-09 09:45:00+07');
~~~

### 6.2. Separate rules and evaluation outcomes

~~~sql
WITH assessed AS (
    SELECT
        order_id,
        CASE
            WHEN customer_id IS NULL
              OR BTRIM(customer_id) = '' THEN 'FAIL'
            ELSE 'PASS'
        END AS customer_completeness,
        CASE
            WHEN amount_vnd IS NULL THEN 'UNKNOWN'
            WHEN amount_vnd >= 0 THEN 'PASS'
            ELSE 'FAIL'
        END AS amount_validity,
        CASE
            WHEN status IS NULL THEN 'UNKNOWN'
            WHEN status IN ('PENDING','PAID','SHIPPED','CANCELLED')
                THEN 'PASS'
            ELSE 'FAIL'
        END AS status_validity,
        CASE
            WHEN status IS NULL
              OR status NOT IN ('PENDING','PAID','SHIPPED','CANCELLED')
                THEN 'UNKNOWN'
            WHEN status <> 'PAID' THEN 'NOT_APPLICABLE'
            WHEN paid_at IS NULL THEN 'FAIL'
            ELSE 'PASS'
        END AS paid_at_for_paid
    FROM dq_orders
)
SELECT *
FROM assessed
ORDER BY order_id;
~~~

Here:

- `customer_completeness` uses **FAIL** for NULL/empty because this field is mandatory for **every order in the example**.
- `amount_validity` returns **UNKNOWN** when amount is missing, since non-negativity cannot be checked. If amount is mandatory, add a **dedicated completeness rule** and consider quarantining the row.
- `status_validity` returns **FAIL** for string `'UNKNOWN'` because it lies **outside the allowed domain**; NULL is reported as UNKNOWN for domain checks alongside a required-field check.
- `paid_at_for_paid` verifies the prerequisite **valid status** before determining scope. It never passes an unrecognized status.

### 6.3. Aggregating results while preserving all four states

To avoid duplicating rule definitions, keep the CTE `assessed` from Section 6.2 and replace the final SELECT with:

~~~sql
SELECT
    COUNT(*) AS rows_total,
    COUNT(*) FILTER (WHERE paid_at_for_paid = 'PASS')
        AS passed,
    COUNT(*) FILTER (WHERE paid_at_for_paid = 'FAIL')
        AS failed,
    COUNT(*) FILTER (WHERE paid_at_for_paid = 'UNKNOWN')
        AS unknown,
    COUNT(*) FILTER (WHERE paid_at_for_paid = 'NOT_APPLICABLE')
        AS not_applicable,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE paid_at_for_paid = 'PASS'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE paid_at_for_paid IN ('PASS','FAIL')
        ), 0), 2
    ) AS pass_among_evaluated_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE paid_at_for_paid IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*) FILTER (
            WHERE paid_at_for_paid <> 'NOT_APPLICABLE'
        ), 0), 2
    ) AS evaluability_among_candidates_pct
FROM assessed;
~~~

Expected output on the eight rows:

~~~text
rows_total                     = 8
passed                         = 2
failed                         = 1
unknown                        = 2
not_applicable                 = 3
pass_among_evaluated_pct       = 66.67
evaluability_among_candidates_pct = 60.00
~~~

**Why 66.67%?** Only **3 rows** are confirmed in scope and evaluable (2 PASS, 1 FAIL): `2/(2+1)`. Two UNKNOWN rows cannot confirm applicability; three NOT_APPLICABLE rows are excluded as confirmed outside the rule.

**Evaluability among candidates** uses `(PASS+FAIL)/(PASS+FAIL+UNKNOWN) = 3/5 = 60%`. Candidates here **include records whose applicability is still unknown**, so 60% is not “compliance rate of all PAID orders”—it is **evidence sufficiency to adjudicate non-excluded records**.

Publishing only 66.67% while hiding two UNKNOWNs lets a pipeline look greener by **dropping information**. Publish **all four counts**, total rows, and clearly named metrics.

### 6.4. How `COUNT`, `AVG`, and `COALESCE` can mask errors

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(amount_vnd) AS rows_with_amount,
    AVG(amount_vnd) AS average_of_present_amounts,
    AVG(COALESCE(amount_vnd, 0)) AS average_after_imputation
FROM dq_orders;
~~~

- `COUNT(*)` counts every row; `COUNT(amount_vnd)` **skips NULL**.
- `AVG(amount_vnd)` averages **non-NULL values only**; it hides missing counts and missingness bias.
- `COALESCE(amount_vnd, 0)` substitutes 0 for NULL during math; this **does not prove the true amount was 0** and skews totals/averages.
- Similarly, `COALESCE(status, 'PENDING')` turns “unknown status” into a concrete business status without evidence.

Apply **imputation** only with an approved methodology, flag imputed values, retain raw lineage, and never confuse them with real observations.

### 6.5. `IS DISTINCT FROM` in reconciliation

When comparing values across two sources, `a.amount_vnd <> b.amount_vnd` becomes UNKNOWN if either side is NULL. To classify mismatches including missingness:

~~~sql
SELECT
    a.order_id,
    CASE
        WHEN b.order_id IS NULL THEN 'UNKNOWN'
        WHEN a.amount_vnd IS NULL OR b.amount_vnd IS NULL
            THEN 'UNKNOWN'
        WHEN a.amount_vnd IS NOT DISTINCT FROM b.amount_vnd
            THEN 'PASS'
        ELSE 'FAIL'
    END AS amount_accuracy_check
FROM dq_orders AS a
LEFT JOIN verified_ledger AS b
       ON b.order_id = a.order_id;
~~~

`verified_ledger` here is a **hypothetical authoritative source table** (not created in Section 6.1). Running this requires the proper reference table and guaranteeing **one reference row per `order_id`**, matching currency, monetary scope, and period. If the ledger stores multiple payments per order, reconcile by **`payment_id`** or aggregate to the right grain before comparing.

Crucially, records **lacking a reconciliation source** must never be called “accurate”; they are **UNKNOWN / UNVERIFIED** until verification completes. If the contract mandates a reference row for every order by cutoff, add a separate completeness/consistency rule turning missing references into failures.

## 7. Measuring quality rates when UNKNOWNs exist

A pass rate is meaningful only when stating **counted unit, exclusions, denominator, and unevaluated states**.

Let:

- `P`: PASS units.
- `F`: FAIL units.
- `U`: UNKNOWN units.
- `A`: NOT_APPLICABLE units.
- `N = P + F + U + A`: total observed units in scope (each unit falls into exactly one outcome for the rule).

Common metrics:

\[
\text{Pass rate among evaluated} = \frac{P}{P+F}
\]

\[
\text{Evaluation coverage} = \frac{P+F}{P+F+U}
\]

\[
\text{Unknown rate among candidates} = \frac{U}{P+F+U}
\]

\[
\text{Conservative pass rate among candidates} = \frac{P}{P+F+U}
\]

**Denominator note:** for conditional rules, `P+F+U` contains only units **not yet confirmed NOT_APPLICABLE**. Part of U may actually be inapplicable; therefore “conservative pass rate” is a **policy-conservative measure**, not an unbiased estimate of true compliance. State this explicitly on dashboards.

With `P=2, F=1, U=2, A=3`:

| Metric | Value | Meaning |
|---|---:|---|
| PASS among evaluated rows | **66.67%** | 2/3 adjudicated rows passed |
| Evaluation coverage among candidates | **60%** | 3/5 non-excluded rows reached a conclusion |
| Unknown among candidates | **40%** | 2/5 rows need applicability verification |
| Conservative PASS among candidates | **40%** | 2/5, treating UNKNOWN as unpassed for control |

Never replace `P+F+U = 0` with 100%. When only NOT_APPLICABLE or zero rows exist, report **NO_APPLICABLE_DATA** or **NO_DATA** per metric contract.

### 7.1. SLOs must track both “passing” and “evaluated”

For instance, a data product sets two targets:

1. **Control SLO:** at least 99.5% of verified PAID records must have `paid_at` once convergence finishes.
2. **Evidence SLO:** UNKNOWN rate on the status/`paid_at` rule among candidates must not exceed 0.1% at end-of-period snapshot.

Both targets reinforce each other: SLO 1 blocks clear violations, while SLO 2 blocks “green PASS rates” achieved by leaving too many rows in UNKNOWN. If critical financial data enforces a **no publishing while UNKNOWNs remain** policy, make that a dedicated **hard gate**.

### 7.2. One UNKNOWN policy does not fit all dimensions

- **Completeness:** when a field is unconditionally mandatory, NULL is typically FAIL; when mandatory only conditionally and the condition is unknown, the conditional rule can be UNKNOWN.
- **Validity:** a present value outside the domain is FAIL; NULL can be UNKNOWN on domain checks and FAIL on required checks.
- **Accuracy:** missing authoritative source leaves accuracy indeterminate; track reconciliation coverage separately.
- **Consistency:** when a rule depends on an unverified status, outcome can be UNKNOWN; when both sides exist and contradict, outcome is FAIL.
- **Uniqueness:** duplicates cannot be judged from a single record; full dataset/key history is needed. A NULL key is a completeness defect, not proof of passing uniqueness.
- **Timeliness:** unarrived events must be tracked against **expected sources and deadlines**; before deadline they are pending, after deadline they can FAIL SLOs and must never drop from the denominator.

## 8. Sync grace windows, cutoffs, and updating outcomes

An UNKNOWN value can be a **transient lifecycle state**. Agree on when it is allowed to exist.

Suppose an order is created at 09:00, emits PAID status at 09:02, and the event carrying `paid_at` can arrive up to 5 minutes later by contract.

| Observation time | Data | Evidence outcome | Operational action |
|---|---|---|---|
| 09:03 | PAID, paid_at NULL | Condition unmet, yet inside convergence window | **DEFER / PENDING**; monitor for arrival |
| 09:07 | PAID, paid_at NULL | Convergence deadline expired | **FAIL**; alert, quarantine per severity |
| 09:09 | PAID, valid paid_at | Currently satisfies rule | **PASS** at 09:09 snapshot; keep record of past SLA breach |
| 09:12 | PAID, paid_at wiped by buggy fix | Fails again at 09:12 snapshot | **FAIL** and investigate mutation history |

09:07 is illustrative only. In practice, define **what starts the clock**, its relationship to watermarks, source timestamps, batches, and time zones. Never use check-execution wall clock if that makes deadlines drift with job schedules.

Distinguish:

- **Evaluation state:** PASS / FAIL / UNKNOWN / NOT_APPLICABLE — data conclusion at a specific snapshot and policy time.
- **Operational disposition:** ACCEPT / DEFER / QUARANTINE / ALERT / HOLD_PUBLISH — handling action.
- **Lifecycle:** PROVISIONAL / FINAL / CORRECTED — release state and result version.

A record with incomplete evidence can be **DEFER**red until deadline, then marked **FAIL** if still missing. After remediation, a new snapshot check can PASS, yet the earlier timeliness or SLA breach must remain in historical logs.

### 8.1. Do not let late data “disappear”

If a pipeline measures quality only over **received rows**, unarrived events vanish from every target validity or completeness metric. For critical datasets, reconcile against **source manifests** by event ID, partition, time window, or authoritative feeds.

For example, source expects 1,000 transactions while target has received 980:

- **Source-to-target coverage** = 980/1,000 = **98%** assuming complete manifest and distinct IDs.
- **Target `customer_id` completeness** may read 980/980 = **100%**, yet fails to prove all 1,000 events arrived.
- The 20 unarrived events must hold an explicit status at cutoff rather than being dropped by an `INNER JOIN`.

## 9. Java 17: modeling semantic rule outcomes

In application code, avoid methods returning `boolean` when outcomes can be **unknown** or **not applicable**. Coercing `null` to `false` or `true` discards vital information.

Java 17 example:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class QualityRuleEvaluator {
    enum Result {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    private static final Set<String> VALID_STATUSES =
            Set.of("PENDING", "PAID", "SHIPPED", "CANCELLED");

    record Order(
            String orderId,
            String customerId,
            BigDecimal amountVnd,
            String status,
            Instant paidAt
    ) {}

    static Result customerCompleteness(Order order) {
        return order.customerId() == null
                || order.customerId().isBlank()
                ? Result.FAIL : Result.PASS;
    }

    static Result amountValidity(Order order) {
        if (order.amountVnd() == null) return Result.UNKNOWN;
        return order.amountVnd().signum() >= 0
                ? Result.PASS : Result.FAIL;
    }

    static Result statusValidity(Order order) {
        if (order.status() == null) return Result.UNKNOWN;
        return VALID_STATUSES.contains(order.status())
                ? Result.PASS : Result.FAIL;
    }

    static Result paidAtForPaid(Order order) {
        if (statusValidity(order) != Result.PASS) {
            return Result.UNKNOWN; // prerequisite not verified
        }
        if (!"PAID".equals(order.status())) {
            return Result.NOT_APPLICABLE;
        }
        return order.paidAt() != null
                ? Result.PASS : Result.FAIL;
    }

    static Map<Result, Long> countPaidAtOutcomes(List<Order> orders) {
        Map<Result, Long> counts = new EnumMap<>(Result.class);
        for (Result result : Result.values()) {
            counts.put(result, 0L);
        }
        for (Order order : orders) {
            Result result = paidAtForPaid(order);
            counts.put(result, counts.get(result) + 1);
        }
        return counts;
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("O01", "C01", new BigDecimal("100"),
                    "PAID", Instant.parse("2026-12-09T02:02:00Z")),
            new Order("O02", "C02", new BigDecimal("200"),
                    "PAID", null),
            new Order("O03", "C03", new BigDecimal("50"),
                    "PENDING", null),
            new Order("O04", "", new BigDecimal("70"),
                    null, null),
            new Order("O05", "C05", new BigDecimal("-5"),
                    "UNKNOWN", null)
        );
        System.out.println(countPaidAtOutcomes(orders));
    }
}
~~~

Counts on the five sample rows:

~~~text
{PASS=1, FAIL=1, UNKNOWN=2, NOT_APPLICABLE=1}
~~~

**Limitations of the Java example:**

- Checks **a single record** and its dependency, not dataset-wide uniqueness or ledger accuracy.
- Does not manage convergence windows itself. Supporting DEFER requires passing **event time, deadline, `as_of`**, and policy; avoid `Instant.now()` per run as it breaks reproducibility.
- Production results should include `rule_id`, `dimension`, `result`, `reason_code`, `field`, `entity_id`, `observed_at`, `rule_version`, `severity`, and `evidence_reference`.
- Never log raw sensitive data in error logs; use traceability keys and access controls.

Every outcome should carry a **structured reason code**, such as `MISSING_CUSTOMER_ID`, `UNKNOWN_STATUS_DOMAIN`, `PAID_AT_REQUIRED`, `REFERENCE_UNAVAILABLE`. Structured codes enable grouping by root cause and routing to the right team instead of generic `"invalid"` labels.

## 10. Integrating rules into pipelines and monitoring

A quality workflow can follow:

~~~mermaid
flowchart LR
    A["Source / events"] --> B["Traceable value normalization"]
    B --> C["Determine applicability"]
    C --> D["Evaluate PASS / FAIL / UNKNOWN / N/A"]
    D --> E["Persist result, evidence, rule version"]
    E --> F{"Handling decision"}
    F -->|"PASS"| G["Accept"]
    F -->|"UNKNOWN, within deadline"| H["Await enrichment / re-check"]
    F -->|"FAIL or past deadline"| I["Quarantine / alert / block per severity"]
    H --> D
    I --> J["Fix source / backfill / reconcile"]
    J --> D
~~~

### 10.1. Metrics to monitor

| Metric | Meaning | Watchpoints |
|---|---|---|
| `pass_count`, `fail_count` | Confirmed compliant/violating units | Must disclose grain and applicable set |
| `unknown_count` | Insufficient data to verify | Break down by reason and wait deadline |
| `not_applicable_count` | Verified outside rule scope | Never label as PASS |
| `evaluation_coverage_pct` | Share of candidates adjudicated | Track alongside `pass_rate` to catch greenwashing |
| `missing_source_events` | Expected IDs not yet received | Requires source manifest; cannot query target alone |
| `unknown_age_p95` | Time waiting on verification for UNKNOWNs | Reveals stuck backlogs and source lag |
| `reclassified_count` | Records transitioning UNKNOWN → PASS/FAIL | Keep update history and reason |
| `unknown_after_deadline` | Records still lacking evidence past deadline | Triggers alerts and disposition |
| `no_data_windows` | Windows with zero eligible data | Never default to 100% PASS; verify source heartbeats |

### 10.2. Impact-driven response workflow

1. **Detect:** record all PASS/FAIL/UNKNOWN/NOT_APPLICABLE outcomes, even for quarantined data.
2. **Classify cause:** missing required field, placeholder, unready reference, invalid status value, incomplete sync.
3. **Set deadlines:** for enrichable cases, specify wait deadlines and accountable owners.
4. **Decide disposition:** critical data may require HOLD/QUARANTINE; secondary data may be provisionally flagged. Never silently drop UNKNOWN from denominators.
5. **Reconcile or fix:** repair only from trusted source evidence; never replace NULL with default values to inflate metrics.
6. **Re-evaluate:** run the same rule version or bump versions cleanly, retaining before/after outcomes and SLO impact.
7. **Check other dimensions:** blocking invalid records can reduce target completeness or timeliness; monitor both.

### 10.3. Versioned rule results table

Minimum result schema:

~~~text
rule_id, rule_version, dimension, dataset, grain,
entity_id, snapshot_id, observed_at,
applicability, result, reason_code, severity,
expected_deadline, evidence_ref, owner,
action, resolution_status, resolved_at
~~~

Storing `applicability` alongside `result` separates “confirmed inapplicable” from “applicability unknown.” When source schemas or business rules change, assess historical impact rather than comparing before/after rates without noting definition shifts.

## 11. Common design mistakes

| Mistake | Dangerous outcome | Fix |
|---|---|---|
| `COALESCE(amount_vnd, 0)` everywhere | Masks missingness; corrupts monetary totals | Keep NULL and missing flags; impute only when approved |
| `COALESCE(status, 'PENDING')` | Turns unknown status into fake PENDING | Return UNKNOWN; obtain confirming source |
| `WHERE status <> 'PAID'` to count all unpaid orders | Drops NULL status rows | Count NULLs separately and check domain |
| Reporting only `pass / (pass + fail)` | Artificially high rate when UNKNOWNs abound | Publish UNKNOWNs and evaluation coverage |
| Counting `NOT_APPLICABLE` as PASS | Dilutes error rate on truly applicable data | Exclude from check denominator; report counts separately |
| Treating every NULL as FAIL | Flags optional/inapplicable fields falsely | Check applicability first |
| Treating UNKNOWN as harmless | Risk publishing wrong data lacking references | Define risk-based hold/wait policies |
| Running `CHECK (x >= 0)` and assuming x is non-NULL | SQL CHECK accepts UNKNOWN | Pair with NOT NULL when x is mandatory |
| Using `NOT IN (subquery)` when subquery can yield NULL | Silently drops unmatched keys | Use `NOT EXISTS` with explicit NULL policy |
| Deleting failing rows and re-measuring remaining rows | PASS rate rises while completeness drops | Retain bad rows; report pre/post-filter and expected source counts |
| Reconciling against incomplete reference table and marking PASS | Claims “accuracy” without evidence | Return UNKNOWN/UNVERIFIED; track reconciliation coverage |
| Omitting deadlines and rule versions | Cannot explain why outcomes changed | Store cutoffs, snapshots, deadlines, and `rule_version` |

## 12. Practice exercises

### Scenario A: classifying rules

Given the eight-row table in Section 5, apply four rules:

- `R1`: `customer_id` non-NULL and non-empty for all orders.
- `R2`: non-negative amount, with NULL returning UNKNOWN for validity; amount completeness measured separately.
- `R3`: `status` in `PENDING, PAID, SHIPPED, CANCELLED`.
- `R4`: if `status` is valid and equals PAID, `paid_at` is required; invalid/missing status yields UNKNOWN, valid non-PAID yields NOT_APPLICABLE.

**Questions:**

1. Why is O05 FAIL on R3 yet UNKNOWN on R4?
2. Why does O06 return UNKNOWN on R2, yet could FAIL an amount-completeness rule?
3. For R4, compute PASS, FAIL, UNKNOWN, NOT_APPLICABLE, and pass rate among evaluated cases.
4. If a dashboard shows only PASS/(PASS+FAIL), what risk factor is hidden?
5. Can **distinct defective orders** be computed by summing FAIL counts of R1, R2, R3, and R4?

**Answers:**

1. O05 has `status = 'UNKNOWN'`, an out-of-domain string → R3 **FAIL**. Since R4 requires a valid status to determine applicability, R4 is **UNKNOWN**.
2. NULL cannot determine non-negativity → R2 **UNKNOWN**; if amount is mandatory on SHIPPED orders per contract, a separate completeness check **FAILs**.
3. R4: **PASS 2 (O01, O08), FAIL 1 (O02), UNKNOWN 2 (O04, O05), NOT_APPLICABLE 3 (O03, O06, O07)**. Pass among evaluated = **2/3 ≈ 66.67%**.
4. The dashboard hides 2 unevaluatable records; adjudication coverage among candidates is only **3/5 = 60%**.
5. **No.** One record can fail multiple rules and carry UNKNOWNs; distinct defective orders require `COUNT(DISTINCT order_id)` across violated rules per defined policy.

### Scenario B: computing rates and wait deadlines

A pipeline ingests 10,000 orders in a snapshot. A reconciliation-info rule yields:

~~~text
PASS = 9,500
FAIL = 100
UNKNOWN = 300
NOT_APPLICABLE = 100
~~~

1. Compute PASS among evaluated records, UNKNOWN rate among candidates, and conservative PASS among candidates.
2. Some UNKNOWNs are waiting on a 10-minute reference sync, while the rest are past deadline. Should all be reported as PASS, FAIL, or managed by state and deadline?
3. If the SLO requires **at least 99.5% evaluable** among candidates, does this snapshot pass?

**Answers:**

- Evaluated set = 9,500 + 100 = **9,600**. Pass among evaluated = **9,500/9,600 ≈ 98.96%**.
- Candidate set = 9,500 + 100 + 300 = **9,900**. UNKNOWN = **300/9,900 ≈ 3.03%**; conservative PASS = **9,500/9,900 ≈ 95.96%**.
- Evaluation coverage = **9,600/9,900 ≈ 96.97%**, so it **fails** the 99.5% target.
- For in-window UNKNOWNs, mark **DEFER** and re-evaluate. For overdue UNKNOWNs, apply alerting/blocking or deadline-breach FAIL per contract while preserving missing/unverified evidence in history.

### Scenario C: spotting an SQL trap

Consider two queries:

~~~sql
SELECT COUNT(*) FROM orders WHERE amount_vnd >= 0;
SELECT COUNT(*) FROM orders WHERE amount_vnd < 0;
~~~

Given 100 rows, if outputs are 90 and 5 respectively, can you conclude the remaining 5 rows have no defects?

**No.** Those 5 rows may have `amount_vnd IS NULL`, making both comparisons UNKNOWN and excluded from both counts. Measure `COUNT(*) FILTER (WHERE amount_vnd IS NULL)` and verify completeness requirements before concluding.

## 13. Project implementation checklist

- [ ] Every rule has **business purpose, dimension, grain, and owner**.
- [ ] Explicit definitions for **NULL, blank, placeholder, not applicable, and unknown** per field.
- [ ] Applicability verified **before** pass condition; UNKNOWN returned when prerequisites are missing.
- [ ] No SQL `= NULL`/`<> NULL`; full awareness of TRUE/FALSE/UNKNOWN, `WHERE`, and `CHECK`.
- [ ] Never replace missing values with fake 0/PENDING/UNKNOWN to inflate metrics.
- [ ] Outcomes distinguish **PASS, FAIL, UNKNOWN, NOT_APPLICABLE** with dedicated handling actions.
- [ ] Explicit **observation timestamps, wait deadlines, watermarks, final/corrected states**.
- [ ] Publish **PASS rate, UNKNOWN rate, evaluation coverage, NO_DATA** with transparent denominators.
- [ ] Accuracy checks use **independent authoritative sources** and unverified states.
- [ ] Completeness checks reconcile **source manifests** to catch unarrived events.
- [ ] When blocking/quarantining records, still monitor impact on **completeness and timeliness**.
- [ ] Rules, results, evidence, and fix histories carry **versions and traceability**.

## Key takeaways

- **`NULL` in SQL does not mean FALSE**: comparisons yield UNKNOWN, directly impacting filters, aggregates, and constraints.
- **Missing values are not automatically errors**. Determine mandatory status, due time, and rule applicability first.
- **PASS / FAIL / UNKNOWN / NOT_APPLICABLE** separate evidence levels, preventing both false greens and false errors on inapplicable fields.
- Quality metrics must disclose **numerators, denominators, UNKNOWN counts, NOT_APPLICABLE counts, and observation times**; reporting solely on evaluated subsets can conceal missing evidence.
- In SQL/Java, preserve raw data, define risk-based handling, enforce deadlines, and reconcile authoritative sources; every backfill or fix must be re-evaluated traceably.
