# Designing Applicability Conditions and Justified Exceptions

**Chapter:** Quality Rules  
**Module:** `DATA_QUALITY`

A rule stating “every order must have a customer ID” sounds reasonable, yet it will falsely flag **guest orders** if the business allows checkout without an account. Conversely, excluding all guest orders from checks can hide other defects, such as missing `order_id`. Certain registered-customer orders might receive a **temporary waiver** during a system migration, but waivers must have evidence, an owner, and an expiration date—they must never become a way to ignore errors permanently.

When designing data quality controls, three questions must be answered before writing a `PASS`/`FAIL` condition:

1. **Does the rule apply to this record?** (*applicability*)
2. **If applicable, does the value meet the requirement?** (*quality condition*)
3. **If it fails, is there a verified and active exception?** (*justified exception*)

This lesson explains how to construct these conditions transparently in the `DATA_QUALITY` module, combining data profiling, metric definitions, SQL/Java implementations, pipeline monitoring, and failed-record handling.

## Learning objectives

After this lesson, learners can:

1. Distinguish **applicability condition**, **quality pass condition**, **not applicable**, **business-rule branches**, and **approved waivers**.
2. Design a rule with explicit scope, grain, keys, applicability condition, pass condition, missing-context handling, and exception policy.
3. Compute quality rates with **consistent numerators and denominators**, without artificially inflating pass rates by dropping hard-to-process records.
4. Implement and test `PASS`, `FAIL`, `NOT_APPLICABLE`, `EXEMPTED`, and `UNKNOWN_CONTEXT` classification logic in SQL/Java.
5. Design justified exception records with validity periods, approvers, evidence, alerts, and expiration workflows.

## 1. Distinguishing applicability conditions from pass conditions

A **data quality rule** can be expressed through:

- **Data scope**: table, source, tenant, timestamp, version, and evaluated subject.
- **Applicability predicate**: when the rule is meaningful for a record.
- **Validation predicate**: what the data must satisfy when the rule applies.
- **Exception policy**: when a record routes to another rule or receives a controlled waiver.
- **Result handling policy**: how each outcome is recorded, measured, and acted upon.

For example, on an orders table, business users require:

> Orders from **registered customers** must have `customer_id`, whereas **guest** orders are allowed to omit this field.

Assume the data contract specifies `customer_type` takes two values: `REGISTERED` and `GUEST`.

| Record | `customer_type` | `customer_id` | Outcome for this specific rule |
| --- | --- | --- | --- |
| A | `REGISTERED` | `C-102` | **PASS**: rule applies and value is present. |
| B | `REGISTERED` | `NULL` | **FAIL** if no valid waiver exists. |
| C | `GUEST` | `NULL` | **NOT_APPLICABLE**: customer ID is not required for guests. |
| D | `VIP_UNKNOWN` | `NULL` | **UNKNOWN_CONTEXT**: unclear which policy applies. |
| E | `REGISTERED` | `NULL` | **EXEMPTED** if an exact waiver exists for this order, is approved, and is active. |

This rule **does not** prove the accuracy of `customer_id`: `C-102` might not exist in the customer system or might belong to someone else. Checking **completeness, validity, accuracy, consistency, uniqueness, and timeliness** typically requires separate rules with their own reference sources, denominators, or measurement methods.

### 1.1. Evaluation outcomes to distinguish

| Outcome | Meaning | Recommended handling |
| --- | --- | --- |
| **PASS** | Rule applies and pass condition is met. | Record as success in rule metrics. |
| **FAIL** | Rule applies and is violated; no valid waiver exists. | Record error code, verify impact, quarantine/block/warn per severity. |
| **NOT_APPLICABLE** | Rule has **no obligation to apply** to the record under confirmed policy. | Track count and reason; do not count as PASS. |
| **EXEMPTED** | Rule applies and fails, but is waived under specific, time-bound approval. | Report separately; track risk, expiration, and remediation plan. |
| **UNKNOWN_CONTEXT** | Attribute governing scope/rule is missing or untrusted. | Quarantine or route to verification queue; do not silently drop from reports. |

**NOT_APPLICABLE is not PASS.** **EXEMPTED does not prove data is correct**: it only records a governed decision to tolerate a deviation. **UNKNOWN_CONTEXT is not synonymous with NOT_APPLICABLE** because missing information does not prove a rule may be skipped.

If an evaluation system returns only a Boolean, information is lost. For instance, `false` could mean “not applicable,” “invalid,” or “insufficient context”; collapsing these three breaks metrics and downstream workflows.

## 2. Three types of “exceptions” that are often conflated

In practice, the word **exception** carries different meanings. Name and handle them separately:

| Type | Definition | Example | Metric implication |
| --- | --- | --- | --- |
| **Not applicable** | Record lies outside the rule's obligation scope. | `customer_id` is not required for `GUEST`. | Excluded from the denominator of **records obligated to meet** this rule; exclusion count must still be reported. |
| **Alternative business condition** | Data belongs to a transaction type with its own rule. | `REFUND` may have negative amounts by contract; `SALE` must be non-negative. | Evaluated under the **appropriate rule**, not converted into a waiver. |
| **Approved waiver** | Record **violates** an applicable rule, yet is temporarily accepted under a justified record. | Migration records for an approved list of IDs allowed to lack `customer_id` briefly. | Reported separately as **EXEMPTED**; must not be added to genuine PASS records. |

### 2.1. Difference between valid business branches and waivers

Suppose the `amount` field on a transaction event:

- For `event_type = SALE`, policy specifies `amount > 0`.
- For `event_type = REFUND`, policy specifies `amount < 0`.
- For an unknown or missing `event_type`, **you cannot arbitrarily pick either branch**.

A negative refund following the `REFUND` branch is **PASS** under the refund rule. There is no reason to call it `EXEMPTED`. Use waivers only when **applicability and pass conditions are clear yet the record still fails**, and an authorized owner accepts the deviation within a controlled scope.

### 2.2. Do not use exceptions to hide source problems

Sometimes a source system persistently sends late events, missing IDs, or unreconcilable amounts. A rule saying “ignore the entire POS source” can make a dashboard look greener, yet it blinds you to the exact risk segment needing remediation.

For persistent issues, you should:

1. Confirm **intended use** and the risk tolerance of affected consumers.
2. Retain **before- and after-exception** figures; report the count of records under exceptions.
3. Narrow exceptions by ID, source, transaction type, field, version, and time window.
4. Require an approver, expiration date, compensating controls, and remediation tasks.
5. Re-measure once the exception expires; never auto-renew indefinitely.

An exception must never disable mandatory transaction-integrity or regulatory controls when the owner lacks approval authority.

## 3. Clear per-record decision model

To prevent results from depending on `CASE` or `if` ordering, agree on an **evaluation order**. For example, for rule `CUST-ID-001`:

1. Identify **in-scope records** per cutoff; count data excluded from the measurement period.
2. Check attributes required to evaluate: business key, customer type, and timestamp needed for waiver matching. If missing, return **UNKNOWN_CONTEXT**, and log a separate rule for the missing attribute.
3. If `customer_type = GUEST`, return **NOT_APPLICABLE**.
4. If `customer_type = REGISTERED` and `customer_id` is non-empty per contract, return **PASS**.
5. If `customer_type = REGISTERED` and `customer_id` is missing, check **approved and active waivers**; if matched, return **EXEMPTED**.
6. If no valid waiver applies, return **FAIL**.

~~~mermaid
flowchart TD
    A[Order within evaluation scope] --> B{Keys and context complete and trusted?}
    B -->|No| C[UNKNOWN_CONTEXT: verify/quarantine]
    B -->|Yes| D{GUEST customer?}
    D -->|Yes| E[NOT_APPLICABLE: report separately]
    D -->|No| F{REGISTERED customer?}
    F -->|No| C
    F -->|Yes| G{customer_id present?}
    G -->|Yes| H[PASS]
    G -->|No| I{Scoped, active waiver exists?}
    I -->|Yes| J[EXEMPTED: track expiration]
    I -->|No| K[FAIL: alert/handle defect]
~~~

**Dedicated rule for classification data**: checking `customer_type IN ('REGISTERED', 'GUEST')` is a **validity** check on the context field. A record with an out-of-domain value should receive a validity violation even though `CUST-ID-001` returns `UNKNOWN_CONTEXT`. Each check answers a distinct question, avoiding masking root causes by forcing them into one outcome.

If a record lacks both `order_id` and `customer_id`, report **missing key** on the key rule. Never create a fake waiver match on an empty key or replace `NULL` with `UNKNOWN` and treat all such rows as the same order.

## 4. What fields belong in a rule contract?

A rule can be documented as a compact specification:

| Attribute | Example for `CUST-ID-001` | Rationale |
| --- | --- | --- |
| `rule_id`, `rule_version` | `CUST-ID-001`, `v1.0` | Multi-period results must trace back to exact execution logic. |
| Objective and quality dimension | Ensure registered orders can link to customers; **completeness**. | Ties measurement to business purpose. |
| Dataset/grain/key | `dq_orders_sample`; one row per order; `(tenant_id, source_system, order_id)`. | Prevents double-counting events, versions, or line items. |
| Time window and `as_of` | Data ingested 2026-11-01, cut off 06:00 2026-11-02 UTC+07. | Makes denominators and waiver checks reproducible. |
| Applicability condition | `customer_type = 'REGISTERED'` after context validation. | Defines who must have a customer ID. |
| Pass condition | `customer_id` is non-NULL and not whitespace-only. | Concrete pass definition consistent across SQL and Java. |
| Not applicable | `customer_type = 'GUEST'`. | Valid business exception, not an error. |
| Waiver | Only specific order IDs with `APPROVED` record, rationale, approver, and expiration. | Prevents broad or unauditable exceptions. |
| Unknown context | Missing key, invalid customer type, missing time to check waiver validity. | Prevents false PASS or N/A marks. |
| Metric, denominator | PASS rate over all **applicable** records; report EXEMPTED separately. | Avoids “greenwashing” quality with waivers. |
| Owner and actions | Data Owner approves thresholds; Data Engineering checks/quarantines; source team fixes defects. | Outcomes lead to concrete decisions. |

Production rules should also include **severity, threshold, approval status, consuming systems, contract doc links, review date, and test cases**.

### 4.1. Justified waiver records

A waiver record should contain at minimum:

| Field | Example | Control |
| --- | --- | --- |
| `exception_id` and `rule_id` | `EX-CUST-2026-014`, `CUST-ID-001` | Tied to the **exact rule**; rule version bumps may require re-approval. |
| Exempted target | Tenant A, WEB, order `O-718` | Do not exempt an entire tenant if only one order needs approval. |
| Reason and evidence | Legacy record during migration; reconciliation ticket, source log. | Reason must be verifiable and explain **why temporary allowance is granted**. |
| Approval | Approver, role, `approved_at`, status `APPROVED`. | Approver must hold authority and risk accountability. |
| Exempted data interval | `valid_from` / `valid_to`, inclusive start and exclusive end. | Only records in the agreed period qualify. |
| Decision validity window | `expires_at`; `revoked_at` if revoked. | Never apply expired or revoked waivers. |
| Compensating controls, fix plan | Reconcile order list, restore customer IDs post-migration. | Prevent deviations from becoming permanent normal state. |
| Tracker and re-verification | Issue owner, review date, closure criteria. | Alert before expiry and verify after remediation. |

**Beyond time bounds:** the waiver must match the exact tenant, source, key, deviation type, and approved rule version. When multiple records share overlapping scopes or intervals, raise a governance conflict alert. Using `EXISTS` avoids multiplying rows in SQL, yet **does not prove exception governance is clean**.

## 5. Numerators, denominators, and avoiding hidden exceptions

Suppose we check **10,000 finalized order rows**, with results:

| Status | Row count | Notes |
| --- | ---: | --- |
| **PASS** | 8,620 | Registered orders with customer ID. |
| **FAIL** | 50 | Registered orders missing ID, no valid waiver. |
| **EXEMPTED** | 30 | Registered orders missing ID, justified waiver. |
| **NOT_APPLICABLE** | 1,200 | Guest orders allowed to omit ID. |
| **UNKNOWN_CONTEXT** | 100 | Missing or invalid applicability context field. |
| **Total observed** | **10,000** | Each row falls into exactly one rule status. |

Let \(A = \text{PASS}+\text{FAIL}+\text{EXEMPTED} = 8,700\) be the **count of rows where the rule is confirmed applicable**:

\[
\text{True PASS rate on applicable set}
=\frac{8\,620}{8\,700}\times100\%
\approx99{.}08\%.
\]

\[
\text{FAIL rate on applicable set}
=\frac{50}{8\,700}\times100\%
\approx0{.}57\%, \qquad
\text{EXEMPTED rate}
=\frac{30}{8\,700}\times100\%
\approx0{.}34\%.
\]

Two coverage metrics must also be tracked:

- **Not applicable:** \(1,200/10,000=12\%\) of observed rows. A sudden spike may indicate customer-mix shifts or classification defects.
- **Unknown context:** \(100/10,000=1\%\) of observed rows. This is a **control gap**, not passing data.

If the organization needs an **“operationally accepted”** rate, it can separately define \((8,620+30)/8,700\approx99.43\%\), **but must name it differently from “data quality pass rate.”** A waiver is approved risk acceptance, not a corrected record. Never fold **NOT_APPLICABLE** or **UNKNOWN_CONTEXT** into the PASS numerator.

Additionally, the PASS rate **among non-exempted conclusive rows** is \(8,620/(8,620+50)\approx99.42\%\). That denominator can assist technical diagnostics, yet **cannot silently replace** \(8,620/8,700\) when presenting overall quality of the applicable set. Publish the definition for every metric.

### Denominator governance rules

1. Establish **grain** first: one order row, logical event, or raw ingestion?
2. Publish **observed count**, **N/A**, **UNKNOWN**, **EXEMPTED**, and applicable rows.
3. Do not drop unknown-context rows before counting; if time filters cause records to vanish from scope, measure timing errors at ingestion.
4. Do not change calculation formulas across periods without recording a version and explaining the impact.
5. For **record completeness**, you need the list or count of records **expected to arrive** from the source; a rule calculated on already observed rows cannot replace that reconciliation.

## 6. SQL practice: evaluating applicability and exceptions

Suppose the system uses **PostgreSQL**, with input table `dq_orders_sample` already deduplicated to **one row per order** at tenant/source level. If real data still contains duplicate keys, run a separate uniqueness check before trusting “one-order” grain metrics.

~~~text
dq_orders_sample(
    tenant_id TEXT,
    source_system TEXT,
    order_id TEXT,
    customer_type TEXT,
    customer_id TEXT,
    ordered_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
)

dq_rule_exceptions(
    exception_id TEXT,
    rule_id TEXT,
    rule_version TEXT,
    tenant_id TEXT,
    source_system TEXT,
    order_id TEXT,
    status TEXT,
    reason TEXT,
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ
)
~~~

**Assumptions:** `ingested_at` is non-NULL at ingestion and the input table is a consistent snapshot; data belongs to the **2026-11-01 ingestion window in UTC+07**, cut off at **06:00 on 2026-11-02**. Exception eligibility is evaluated against `ordered_at`, active when `as_of < expires_at`, approved **no later than as-of**, and not revoked as of `as_of`. Real systems may also require rule registries, approval-authority contracts, and waiver update histories for full reproducibility.

### 6.1. Classifying each row while keeping UNKNOWN and EXEMPTED separate

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of
),
scoped AS (
    SELECT o.*, p.as_of
    FROM dq_orders_sample AS o
    CROSS JOIN params AS p
    WHERE o.ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND o.ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND o.ingested_at <= p.as_of
),
evaluated AS (
    SELECT
        b.tenant_id,
        b.source_system,
        b.order_id,
        'CUST-ID-001' AS rule_id,
        'v1.0' AS rule_version,
        CASE
            WHEN NULLIF(BTRIM(b.tenant_id), '') IS NULL
              OR NULLIF(BTRIM(b.source_system), '') IS NULL
              OR NULLIF(BTRIM(b.order_id), '') IS NULL
              OR b.ordered_at IS NULL
              OR b.customer_type IS NULL
              OR b.customer_type NOT IN ('REGISTERED', 'GUEST')
                THEN 'UNKNOWN_CONTEXT'
            WHEN b.customer_type = 'GUEST'
                THEN 'NOT_APPLICABLE'
            WHEN NULLIF(BTRIM(b.customer_id), '') IS NOT NULL
                THEN 'PASS'
            WHEN EXISTS (
                SELECT 1
                FROM dq_rule_exceptions AS e
                WHERE e.rule_id = 'CUST-ID-001'
                  AND e.rule_version = 'v1.0'
                  AND e.tenant_id = b.tenant_id
                  AND e.source_system = b.source_system
                  AND e.order_id = b.order_id
                  AND e.status = 'APPROVED'
                  AND NULLIF(BTRIM(e.reason), '') IS NOT NULL
                  AND NULLIF(BTRIM(e.approved_by), '') IS NOT NULL
                  AND e.approved_at <= b.as_of
                  AND e.valid_from <= b.ordered_at
                  AND b.ordered_at < e.valid_to
                  AND b.as_of < e.expires_at
                  AND (e.revoked_at IS NULL OR e.revoked_at > b.as_of)
            )
                THEN 'EXEMPTED'
            ELSE 'FAIL'
        END AS result
    FROM scoped AS b
)
SELECT
    result,
    COUNT(*) AS rows_in_state
FROM evaluated
GROUP BY result
ORDER BY result;
~~~

**Key points when reading this query:**

- `UNKNOWN_CONTEXT` is checked **before** all other branches. Missing keys, invalid customer types, or missing timestamps needed for waiver validity must never be treated as “not applicable.”
- `GUEST` is **NOT_APPLICABLE** solely for **rule `CUST-ID-001`**; those records must still pass other rules for keys, amounts, status, and latency.
- `PASS` takes precedence over waivers. A record that already has a customer ID **is not marked EXEMPTED** merely because a waiver record exists.
- `EXISTS` prevents row multiplication if overlapping waivers exist, yet a separate check is still needed for **overlapping records and unauthorized approvals**.
- A fixed `as_of` ensures reproducibility against matching snapshots of source data and the exceptions table. If the exceptions table is overwritten without history, re-querying at `as_of` alone cannot reconstruct past approval states.
- This measurement window relies on `ingested_at`. Data that **never reached the table** or lacks `ingested_at` itself must be caught via source/ingestion logs and complementary reconciliation; it cannot be inferred from the `scoped` CTE.

### 6.2. Aggregating metrics and grouping

Keep the same **three CTEs `params`, `scoped`, `evaluated`** from the previous query, then replace the final `SELECT` with:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (WHERE result = 'PASS') AS passed_rows,
    COUNT(*) FILTER (WHERE result = 'FAIL') AS failed_rows,
    COUNT(*) FILTER (WHERE result = 'EXEMPTED') AS exempted_rows,
    COUNT(*) FILTER (WHERE result = 'NOT_APPLICABLE') AS not_applicable_rows,
    COUNT(*) FILTER (WHERE result = 'UNKNOWN_CONTEXT') AS unknown_rows,
    COUNT(*) FILTER (
        WHERE result IN ('PASS', 'FAIL', 'EXEMPTED')
    ) AS applicable_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE result = 'PASS')
        / NULLIF(COUNT(*) FILTER (
            WHERE result IN ('PASS', 'FAIL', 'EXEMPTED')
        ), 0), 2
    ) AS strict_pass_pct
FROM evaluated
GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                  '__MISSING_SOURCE__')
ORDER BY observed_rows DESC;
~~~

Counts of `UNKNOWN_CONTEXT`, `NOT_APPLICABLE`, and `EXEMPTED` must be published alongside the PASS rate. A group with `applicable_rows = 0` returns **NULL** for `strict_pass_pct`—meaning **no applicable set to measure**, not 100%.

When comparing WEB and POS sources, check whether one group has more guest checkouts, more migration orders, or more unknown customer types. Reporting only `strict_pass_pct` while ignoring differences in **applicability share** and **waivers** can make a source look better simply because most records moved into `NOT_APPLICABLE` or `EXEMPTED`.

## 7. Java: a transparent classification function

In Java pipelines, represent outcomes with an explicit type rather than a Boolean. The Java 17+ example below illustrates the same `CUST-ID-001` rule and evaluation order; waiver records are supplied by a service that has already validated approval permissions:

~~~java
import java.time.Instant;
import java.util.List;

enum RuleResult {
    PASS, FAIL, NOT_APPLICABLE, EXEMPTED, UNKNOWN_CONTEXT
}

record Order(
        String tenantId,
        String sourceSystem,
        String orderId,
        String customerType,
        String customerId,
        Instant orderedAt) {}

record Waiver(
        String ruleId,
        String ruleVersion,
        String tenantId,
        String sourceSystem,
        String orderId,
        boolean approved,
        String reason,
        String approvedBy,
        Instant approvedAt,
        Instant validFrom,
        Instant validTo,
        Instant expiresAt,
        Instant revokedAt) {}

final class CustomerIdRule {
    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    static RuleResult evaluate(
            Order order, List<Waiver> waivers, Instant asOf) {

        if (order == null || asOf == null
                || blank(order.tenantId())
                || blank(order.sourceSystem())
                || blank(order.orderId())
                || order.orderedAt() == null
                || (!"REGISTERED".equals(order.customerType())
                    && !"GUEST".equals(order.customerType()))) {
            return RuleResult.UNKNOWN_CONTEXT;
        }
        if ("GUEST".equals(order.customerType())) {
            return RuleResult.NOT_APPLICABLE;
        }
        if (!blank(order.customerId())) {
            return RuleResult.PASS;
        }

        boolean allowed = waivers != null && waivers.stream()
            .anyMatch(w ->
                w.approved()
                && "CUST-ID-001".equals(w.ruleId())
                && "v1.0".equals(w.ruleVersion())
                && order.tenantId().equals(w.tenantId())
                && order.sourceSystem().equals(w.sourceSystem())
                && order.orderId().equals(w.orderId())
                && !blank(w.reason())
                && !blank(w.approvedBy())
                && w.approvedAt() != null
                && !w.approvedAt().isAfter(asOf)
                && w.validFrom() != null
                && w.validTo() != null
                && !order.orderedAt().isBefore(w.validFrom())
                && order.orderedAt().isBefore(w.validTo())
                && w.expiresAt() != null
                && asOf.isBefore(w.expiresAt())
                && (w.revokedAt() == null
                    || asOf.isBefore(w.revokedAt())));

        return allowed ? RuleResult.EXEMPTED : RuleResult.FAIL;
    }
}
~~~

This function evaluates **one order** and assumes business-key uniqueness has been verified in a separate step. For production use, persist results with `run_id`, `rule_id`, `rule_version`, reason code, `as_of`, safe reference keys, `exception_id` when exempted, and evidence storage pointers. When multiple waivers match the same key, the exception service should alert on conflicts rather than letting `anyMatch` hide anomalous records.

### 7.1. Minimum test suite for a rule

| Test case | Data/condition | Expected outcome |
| --- | --- | --- |
| T1 | `REGISTERED` + `customer_id` present | **PASS** |
| T2 | `REGISTERED` + missing ID, no waiver | **FAIL** |
| T3 | `GUEST` + missing ID | **NOT_APPLICABLE** |
| T4 | `customer_type` blank/out of domain | **UNKNOWN_CONTEXT** |
| T5 | Missing business-key component | **UNKNOWN_CONTEXT**, with separate key-rule violation |
| T6 | `REGISTERED` + missing ID, matching waiver, approved, active | **EXEMPTED** |
| T7 | Matching waiver but expired or revoked | **FAIL** |
| T8 | Waiver for a different tenant or rule version | **FAIL** |
| T9 | `REGISTERED` with ID present and an old active waiver | **PASS** |
| T10 | Waiver has a reason but is **not yet approved** | **FAIL** |
| T11 | Overlapping waivers for a single ID | Raise governance conflict alert; do not assume process compliance. |

SQL and Java must share the **exact same definitions** for customer types, empty strings, cutoffs, rule versions, and waiver validity. Avoid SQL returning `NOT_APPLICABLE` while Java treats `GUEST` as `PASS`, causing post-pipeline metrics to diverge from profiling metrics.

## 8. Monitoring exceptions and managing failed records in pipelines

In multi-source systems, rules should not run only once at initial onboarding. Monitoring must detect both **data defects** and **anomalies in rule application**.

| Monitoring signal | Why useful | Recommended response |
| --- | --- | --- |
| `FAIL` by rule, source, tenant, and hour | Pinpoints error origins and impact. | Alert, quarantine, or restrict usage per risk. |
| Sudden spike in `UNKNOWN_CONTEXT` | Source may have stopped sending classification/key fields. | Investigate mapping/schema, log source defect, do not auto-convert to N/A. |
| Sharp rise in `NOT_APPLICABLE` | Business mix may have shifted or classification attributes may be broken. | Cross-check with source systems and deployment events. |
| Rising `EXEMPTED` by source or rule | Waivers are replacing root-cause fixes. | Require review approval, open waiver-reduction plan. |
| Waivers expiring soon, expired, or revoked | Records can flip from EXEMPTED to FAIL. | Notify owners, re-evaluate, remediate before expiry. |
| Waivers lacking reason, approver, or overlapping | Waiver decisions lack auditability. | Block invalid waivers, investigate, and fix. |
| SQL/Java discrepancy on the same sample | Implementations have drifted. | Compare test cases, logic versions, time zones, and NULL rules. |

Handling paths can follow:

1. **PASS:** proceed to the next step; record evaluated metrics.
2. **NOT_APPLICABLE:** continue evaluating other rules; log the N/A classification reason.
3. **EXEMPTED:** retain waiver flag, reason, approval ID, and expiration date; restrict downstream usage if required by risk level.
4. **FAIL:** create a violation record with rule and evidence; quarantine or block publishing when severity demands.
5. **UNKNOWN_CONTEXT:** route to verification or quarantine; if source context is missing, fix at source and perform controlled replay.

Do not **silently delete records**, overwrite bad values with defaults, or grant broad waivers just to raise PASS rates. When fixing data and replaying, guarantee idempotency and prevent duplicate keys. Store rule versions to explain why the same record received different classifications at two points in time.

## 9. Common design mistakes

| Flawed design | Consequence | Fix |
| --- | --- | --- |
| `WHERE customer_id IS NOT NULL` before computing completeness. | Every remaining row has an ID; failures vanish from denominator. | Keep full input scope; classify pass/fail after determining applicability. |
| Treating `customer_type IS NULL` as GUEST. | Missing context becomes N/A. | Use UNKNOWN_CONTEXT and validate customer type domain. |
| Calling `REFUND` transactions a “waiver” from positive-amount rules. | Mixes valid business policy with tolerating bad data. | Write explicit condition branches by transaction type. |
| Granting indefinite waivers for an entire source. | Masks chronic defects without remediation. | Narrow scope, require approval, expiry, evidence, and monitoring. |
| Adding EXEMPTED to PASS without disclosure. | Artificially inflates quality rates. | Report PASS, FAIL, EXEMPTED separately; if an operational metric is needed, give it a distinct name. |
| Creating waivers retroactively without validity history. | Past measurement conclusions cannot be reproduced. | Store `approved_at`, `valid_from/to`, `as_of`, revocation history, and versions. |
| Using `COUNT(*)` after joining a waiver table with duplicate records. | Order rows multiply, corrupting rates. | Use `EXISTS` during evaluation and check overlapping waivers separately. |
| Computing rates solely from arrived records and claiming “everything is complete.” | Misses un-ingested data. | Reconcile against authoritative sources/manifests. |
| Hiding N/A and UNKNOWN groups from dashboards. | Hard to spot shifting classifications or dropped source data. | Display counts and trends for every outcome by group. |

## 10. Practice exercise

In one measurement period, the pipeline receives **500 order rows** verified at the proper grain and within the same scope. Under rule `CUST-ID-001`:

- **60 rows** are `GUEST` checkouts permitted to lack a customer ID.
- **10 rows** lack or have invalid `customer_type`/keys needed to determine applicability.
- **410 rows** are `REGISTERED` and have `customer_id`.
- **12 rows** are `REGISTERED` missing `customer_id`, with no waiver.
- **8 rows** are `REGISTERED` missing `customer_id` with an approved, scoped, active waiver.

**Questions**

1. Calculate the number of **applicable rows**, the PASS rate on the applicable set, the FAIL rate, and the EXEMPTED rate.
2. Should the 60 GUEST rows be counted as PASS to raise the quality rate? Why or why not?
3. If **1 of the 8 waivers expires** and all else stays constant at a new evaluation timestamp, how do the outcomes change?
4. Suppose `customer_type` on the 10 unknown rows is later backfilled by the source. To compare before/after metrics fairly, what changes must be disclosed?
5. Propose three indispensable fields in a waiver record and two monitoring alerts.
6. An implementer suggests “excluding all of POS from checks because its failure rate is high.” How should this be evaluated and decided?

### Suggested answers

1. Applicable rows = \(410+12+8=430\). PASS rate = \(410/430\approx95{.}35\%\); FAIL = \(12/430\approx2{.}79\%\); EXEMPTED = \(8/430\approx1{.}86\%\). N/A = 60/500 = **12%**; UNKNOWN = 10/500 = **2%**.
2. **No.** GUEST is **NOT_APPLICABLE** per contract; it does not prove customer ID satisfies the REGISTERED requirement. Report N/A count and percentage separately.
3. Once one waiver expires while the record still lacks an ID: **7 EXEMPTED, 13 FAIL, 410 PASS**; the applicable set remains **430**, and the PASS rate is unchanged. Record the new timestamp, waiver history, and reason for the outcome shift.
4. Report **applicable denominator, N/A count, UNKNOWN count, measurement period, rule version, cutoff time, and approval status**. Reclassifying those 10 rows can shift metrics because context data was fixed, not solely because `customer_id` quality improved.
5. Minimum fields: **`rule_id` + exact target**, **rationale/evidence**, **approver and validity window**; plus version, compensating controls, and tracker. Example alerts: unusual rise in EXEMPTED counts, and waivers nearing or past expiration.
6. **Do not exclude immediately.** Determine which decisions POS supports, risk severity, required fields, root causes of defects, and whether **alternative business branches** or narrow, justified waivers apply. Keep POS figures visible, and require an authorized owner to approve decisions and remediation plans.

## Key takeaways

- **Applicability** decides which records a rule is obligated to check; **pass conditions** decide whether an applicable record complies.
- Distinguish **NOT_APPLICABLE** (outside scope), **PASS** (compliant), **FAIL** (non-compliant), **EXEMPTED** (approved waiver), and **UNKNOWN_CONTEXT** (insufficient context).
- Valid business branches are not waivers. Waivers require **exact scope, evidence, approver, validity window, remediation plan, and auditability**.
- Always publish **numerators, denominators, N/A counts, UNKNOWN counts, and EXEMPTED counts** to avoid artificially inflated quality metrics.
- SQL and Java must align on evaluation order, NULLs, key scopes, cutoffs, and waiver validity; accuracy, consistency, uniqueness, and timeliness also require corresponding rules and reference sources.
- Data quality control is only meaningful when tied to **intended use**, driving alerts, failed-record handling, source improvements, and accountable pipeline monitoring.
