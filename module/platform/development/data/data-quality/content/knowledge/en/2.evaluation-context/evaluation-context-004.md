# Identifying Critical Data Elements and Impact of Errors

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **data criticality depends on how the data is used**, not merely on field type or error rate.
2. Identify **critical data elements** (CDEs) from business decisions, data outputs, and dependency flows.
3. Analyze the impact of errors across the **six quality dimensions**: completeness, validity, accuracy, consistency, uniqueness, and timeliness.
4. Assess, quantify, and **prioritize data risks** based on severity of harm, exposure scale, detectability, and existing controls.
5. Turn assessment findings into **measurable rules, alert thresholds, handling actions, and ownership**; illustrated in SQL and Java.
6. Distinguish a field's **criticality** from its **current observed quality**, and evaluate residual risk after controls are deployed.

## 1. Why Identify Critical Data Elements Before Running Quality Checks?

In the **DATA_QUALITY** module, the goal does not stop at confirming whether a column matches a format. Learners must evaluate whether data is **complete, valid, accurate, consistent, unique, and timely** for real operational needs—and from there perform data profiling, build rules and metrics, detect anomalies, handle bad records, and monitor pipelines in SQL/Java.

A **99.9%** check pass rate sounds good, yet may still be unacceptable:

- Across 1 million transactions, a 0.1% error rate equals **1,000 transactions**.
- If the error sits in a secondary transaction note, the impact may be low.
- If the error alters the **payable amount** or **beneficiary account**, the impact can be massive.
- If a record is absent from the target system, format checks on arrived records **will fail to detect** it.

Therefore, the first question should be:

> If this value is missing, wrong, duplicated, or late, **who will make the wrong decision, which system will misbehave, and how severe will the consequences be**?

Data quality is a **fitness for use** concept. The very same data field can be critical to one process and of minor importance to another.

### Example: Same Data, Two Different Needs

Suppose a company operates two data products:

- **End-of-day payment reconciliation report:** used to determine settlement amounts and accounting balances to record; demands accurate, complete, unique amounts and payment IDs matching the ledger.
- **Minute-by-minute operational dashboard:** helps detect system slowdowns or unusual traffic spikes; prioritizes timely data and can tolerate some provisional statuses if clearly labeled.

The **paid_at** field in the end-of-day report must reflect the right accounting period. On the minute-by-minute dashboard, delayed **paid_at** updates can make alerts react too late. Applying one single rule to both purposes will either miss risks or over-block data.

## 2. What Is a Critical Data Element (CDE)?

**Critical data elements** are data elements whose absence, inaccuracy, or delay can significantly affect an identified **decision, process, obligation, report, or customer experience**.

A CDE can be:

- **A field:** `settled_amount_vnd`, `account_id`, `currency`.
- **An identifying key:** `payment_id` or a composite key identifying a transaction.
- **A relationship:** mapping from a payment to an order or beneficiary.
- **A dataset / time slice:** full transactions for a cutoff day, event watermark.
- **A derived value:** total payout owed per partner, completed orders in a period.

Do not assume every schema-required field is a CDE. Conversely, a field that is **optional in the schema** can still be critical for a specific use case.

### 2.1. Three Layers to Distinguish

| Concept | Question | Example |
|---|---|---|
| **Criticality** | How important is this field to the decision/process? | `settled_amount_vnd` determines the booked ledger amount. |
| **Observed quality** | How bad is the data currently, under which rule? | 25 out of 50,000 transactions do not match the ledger. |
| **Residual risk** | After controls are in place, how much unprevented or undetected impact remains? | Pre-payout reconciliation lowers mispayment risk, though some cases still need manual handling. |

**A CDE does not leave the critical list just because its current quality is good.** This is a common design mistake: checking only where errors happened before and forgetting data that carries high consequences if it suddenly breaks.

### 2.2. Criteria for Selecting CDEs

Evaluate data using these questions:

1. **Impacted decisions:** Does the data feed into billing, approvals, alerts, or mandatory reporting?
2. **Consequences:** Can it cause financial loss, wrong decisions, operational disruption, customer impact, or compliance risk?
3. **Propagation:** Is the field copied into multiple tables, services, or dashboards? One upstream error can generate many wrong outputs.
4. **Recoverability / substitutability:** Is there an independent source to restore the right value? Is manual remediation required?
5. **Time sensitivity:** How long can it remain wrong before becoming unacceptable?
6. **Business unit / grain:** What entity or event does each row represent? Can one order have multiple valid transactions?

Record **evidence** for selecting a CDE—such as reporting formulas, business workflows, approvers, lineage diagrams, or past incident impacts. Never pick CDEs merely because a column name sounds important.

## 3. Tracing Backward from Decisions to Source Data

A reliable approach works backward from the **purpose of use** to every data element that purpose depends on.

~~~mermaid
flowchart LR
    A["Decision / Obligation"] --> B["Report or Action"]
    B --> C["Metric / Formula"]
    C --> D["Serving Table"]
    D --> E["Transformations / Joins"]
    E --> F["Source Events & Systems"]
    F --> G["CDEs, Owners, DQ Rules"]
    G -. "Control Results & Alerts" .-> B
~~~

For example, to verify **total successful payment amount for the day**, trace backward:

1. Which report uses the total amount and who makes decisions from it?
2. What is the sum formula? Does it subtract refunds, fees, or partial payments?
3. Is one row in the table an **order**, a **payment transaction**, or a **status event**?
4. Which key distinguishes each payment? Which source provides the authoritative amount?
5. Can data arrive late, get updated, or be delivered multiple times?
6. If an error occurs, is there a check that halts before figures are published or money is disbursed?

In CDE management documentation, maintain minimal **data lineage**:

| Component | Example |
|---|---|
| Data consumer | End-of-day reconciliation accounting team |
| Critical output | Total confirmed payment amount by partner and date |
| Metric / formula | Sum of `settled_amount_vnd` for posted transactions |
| Grain | One **payment_id** represents one confirmed transaction |
| Authoritative source | Posted payment ledger |
| CDEs | `payment_id`, `merchant_id`, `settled_amount_vnd`, `currency`, `settled_at` |
| Deadline | Data complete and reconciled before the defined report cutoff |
| Owner | Team accountable for payment data; designated alert recipient |

**Grain note:** one `order_id` can have multiple valid `payment_id`s. Using `order_id` as the unique key of a payments table can cause deduplication to delete legitimate transactions.

## 4. What Impact Do Errors Cause Across Each Dimension?

Once CDEs and purposes of use are clear, build **failure scenarios** instead of labeling columns "important" in the abstract.

| Quality Dimension | Payment Data Failure Example | Potential Impact | Verification Method |
|---|---|---|---|
| **Completeness** | Ledger has transactions that the reporting table failed to receive. | Payment totals may be understated; missing reconciliation obligations. | Reconcile `payment_id` lists between source and target for the same period. |
| **Validity** | `currency` outside allowed domain; negative amount for a positive-only transaction type. | Cannot classify or compute properly; transaction enters wrong processing branch. | Check domains, data types, and rules per transaction type. |
| **Accuracy** | `settled_amount_vnd` is 10 million, while ledger confirms 100 million. | Report is off by 90 million for that transaction; risk of wrong financial action. | Reconcile against authoritative source with matching units and monetary definition. |
| **Consistency** | Status is `SETTLED` without `settled_at`; sum of components does not match total. | Accounting period assignment and aggregations become untrustworthy. | Cross-field, cross-table, and cross-system constraints with convergence windows. |
| **Uniqueness** | One `payment_id` counted twice in the payout table. | Totals may be overstated; risk of duplicate payout. | Check business key per grain and idempotency mechanisms. |
| **Timeliness** | Events arrive after the reconciliation cutoff. | Report uses incomplete data, likely requiring restatement or re-reconciliation. | Track event time, ingest time, watermark, and publication SLA. |

An impact remains a **potential risk** until backed by evidence of how the data is used and what controls exist. For example, a duplicated payment row in raw data will not necessarily cause a **duplicate payout** if the execution layer enforces a working idempotency key.

### Four Consequence Categories to Examine

- **Financial:** misrecording, mispayment, reconciliation variance, remediation or reversal costs.
- **Operational:** pipeline halts, longer handling time, reprocessing, misallocated resources.
- **Customer:** wrong notifications, delayed transactions, misdelivery, disputes, or eroded trust.
- **Decision & obligation:** wrong-period reporting, bad choices, inability to prove data or process met applicable requirements.

Distinguish **direct impact** (e.g., wrong amount in a report) from **secondary impact** (staff acting on that report). Avoid double-counting the same loss when converting to monetary terms.

## 5. Assessing Impact Severity and Prioritizing Risk

You can start with a qualitative scale before quantifying. The scale below is an **illustrative practice model**, not a mandatory standard for every organization.

### 5.1. Defining Impact Severity (S)

| Score S | Level | Meaning and Examples |
|---:|---|---|
| 1 | Negligible | Presentation defect, no impact on decisions or processes. |
| 2 | Low | Limited manual fix needed, few users affected, no impact on critical decisions. |
| 3 | Medium | One report or operational team affected, recoverable within normal processing cycles. |
| 4 | High | Critical reports require adjustment, transactions or workflows delayed significantly; risk to many users. |
| 5 | Very High | Potential for major loss, wrong payouts, critical outage, or severe obligation breach. |

These descriptions should be calibrated against the organization's actual **loss amounts, affected customer counts, downtime, and business thresholds**. Level 5 cannot be confirmed from a field name alone.

### 5.2. Distinguishing Severity, Exposure, and Detectability

To prioritize controls, add:

- **E — Exposure (1–5):** frequency or scale at which an error can strike, based on volume, entity count, dependent systems, and historical data.
- **D — Detection difficulty before harm (1–5):** 1 when reliable independent checks block issues early; 5 when typically discovered only after a decision or transaction has already executed.

A reference score:

\[
R = S \times E \times D,\qquad 1 \le R \le 125
\]

**R is only an ordinal ranking aid for discussion.** The scales are subjective; the product of three ordinal ratings is neither a probability, a monetary loss, nor a precise forecast. Cases with S = 5 may require mandatory handling even if R is not high; a special obligation may also warrant independent priority.

In this training example, provisionally group as:

- **P0:** R ≥ 60, prioritize preventing impact before publication/execution.
- **P1:** 30 ≤ R < 60, monitor closely, remediate within a defined cycle.
- **P2:** R < 30, track and remediate according to impact.

These thresholds are for exercise purposes only. Owners and data consumers must approve real thresholds based on risk appetite and operations.

### 5.3. Illustrative Assessment Matrix

Assume a company reconciles posted transactions daily:

| CDE + Failure Scenario | S | E | D | R | Priority | Why |
|---|---:|---:|---:|---:|---|---|
| `settled_amount_vnd` differs from ledger | 5 | 5 | 4 | **100** | P0 | Can corrupt settlement totals; hard to spot without reconciliation. |
| Duplicate `payment_id` in summation table | 5 | 5 | 3 | **75** | P0 | Risk of counting the same transaction multiple times. |
| `merchant_id` mapped to wrong beneficiary | 5 | 4 | 4 | **80** | P0 | Can misallocate payouts to the wrong party. |
| `settled_at` arrives late before cutoff | 4 | 4 | 3 | **48** | P1 | Can omit transactions from the period and force updates. |
| Missing optional description field in internal report | 1 | 3 | 2 | **6** | P2 | Cosmetic effect; does not affect reconciliation formulas. |

These are **illustrative assumptions**. In practice, D drops if independent pre-payout reconciliation already exists; E may be lower if only a small transaction type is affected. Each rating must cite evidence or explicitly note that it is an estimate.

### 5.4. When Real Numbers Exist, How to Quantify Impact?

Three complementary approaches:

1. **Count affected units:** number of transactions, partners, customers, reports, or hours of disruption.
2. **Measure business variance:** monetary gap against authoritative source, percentage of misstated revenue, total SLA delay time.
3. **Estimate consequences:** rework cost, support cost, reversibility of decisions, or verified loss.

For example, on one transaction, the report shows **10,000,000 VND** while the ledger shows **100,000,000 VND**: the absolute variance is **90,000,000 VND**. This is a **data variance**, not yet a confirmed 90-million loss: that depends on whether the report was already used to transfer funds or book entries.

You cannot sum all flagged suspicious transactions and call that **actual loss**. If 20 transactions are flagged as unreconciled, separate **amount at risk**, **verified variance**, and **realized loss**.

## 6. Choosing Risk-Aligned Quality Thresholds

Overall pass rates help track trends but can mask severe defects. With 50,000 transactions and 25 wrong beneficiary accounts, the pass rate is 99.95%; that figure is **insufficient** to approve disbursing funds.

Design two tiers of thresholds:

1. **Per-CDE / critical rule thresholds:** e.g., zero duplicate `payment_id`s in the settlement table; do not publish transactions with unexplained amount discrepancies.
2. **Dataset & time-window aggregate thresholds:** share of compliant records, on-time arrival rate, new errors per hour, total verified variance, p95 latency.

| Scenario | Targeted Metric | Example Response Policy |
|---|---|---|
| Duplicate transactions in settlement table | Duplicate keys and excess rows by `payment_id` | Quarantine excess/unresolved group; do not sum before resolving valid record. |
| Payment value differs from ledger | Mismatched count and total variance in matching currency | Block final settlement figures for affected scope; investigate root cause. |
| Missing transactions from source | Source-to-target `payment_id` coverage and missing count | Hold incomplete status, reconcile, and backfill by idempotent key. |
| Status without `settled_at` | Cross-field violations after sync window | Alert if not yet converged; escalate to error if past time limit. |
| Late reporting data | Ingest lag, watermark, SLA breach rate | Alert pipeline, delay publication, or mark provisional per policy. |

**Not every error should halt the entire pipeline.** Choosing to block, quarantine, warn, or temporarily accept must weigh that **blocking data** reduces completeness/timeliness, while **letting it pass** increases harm. A risk owner should approve exceptions and expiration dates.

## 7. Data Profiling and Impact Quantification in SQL

Examples use **PostgreSQL** with two tables:

- `payments_current(payment_id, order_id, merchant_id, amount_vnd, currency, status, event_at, ingested_at, business_date)`: reporting target table, which may still contain duplicates.
- `settlement_ledger(payment_id, merchant_id, settled_amount_vnd, currency, business_date, ledger_status)`: independent reference ledger, assuming **each payment_id appears at most once per business date** and verified as the authoritative source.

Assume `business_date` is aligned between both tables, `payment_id` is an immutable payment identifier, and `SETTLED` in target corresponds to `POSTED` in the ledger. All amounts represent **confirmed payment value**, excluding separately handled items like fees or refunds.

### 7.1. Checking Error Rates and Counts Within a Date Scope

~~~sql
WITH scoped AS (
    SELECT *
    FROM payments_current
    WHERE business_date = DATE '2026-12-09'
),
per_key AS (
    SELECT payment_id, COUNT(*) AS copies
    FROM scoped
    WHERE payment_id IS NOT NULL AND BTRIM(payment_id) <> ''
    GROUP BY payment_id
),
key_summary AS (
    SELECT
        COUNT(*) FILTER (WHERE copies > 1) AS duplicate_keys,
        COALESCE(SUM(copies - 1), 0) AS extra_rows
    FROM per_key
)
SELECT
    COUNT(*) AS rows_total,
    COUNT(*) FILTER (
        WHERE payment_id IS NULL OR BTRIM(payment_id) = ''
    ) AS payment_id_missing,
    COUNT(*) FILTER (WHERE amount_vnd IS NULL) AS amount_missing,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NOT NULL AND amount_vnd < 0
    ) AS negative_amount_rows,
    COUNT(*) FILTER (
        WHERE status NOT IN ('PENDING', 'SETTLED', 'FAILED')
           OR status IS NULL
    ) AS invalid_status_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NULL OR ingested_at IS NULL
    ) AS missing_time_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL AND ingested_at IS NOT NULL
          AND (
              ingested_at < event_at
              OR ingested_at > event_at + INTERVAL '15 minutes'
          )
    ) AS outside_ingest_sla_rows,
    (SELECT duplicate_keys FROM key_summary) AS duplicate_keys,
    (SELECT extra_rows FROM key_summary) AS extra_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE amount_vnd IS NOT NULL)
        / NULLIF(COUNT(*), 0), 2
    ) AS amount_complete_pct
FROM scoped;
~~~

Key takeaways:

- Both **failing row counts** and **error rates** are needed. A critical rule may tolerate zero errors.
- Blank string `payment_id = ''` counts as missing and is excluded from valid keys in `per_key`; never treat empty strings as valid business keys.
- `business_date` scopes the set before checking `event_at`, preventing rows missing event timestamps from disappearing via a filter on a NULL column.
- To detect **completely missing transactions at the target**, you still must compare ID lists from the source: the target table cannot reveal rows that never arrived.

### 7.2. Reconciling Against the Authoritative Source and Classifying Impact

The query below compares target **values** only when a `payment_id` appears exactly once. Duplicate ID groups are isolated so totals are not miscounted twice.

~~~sql
WITH destination AS (
    SELECT *
    FROM payments_current
    WHERE business_date = DATE '2026-12-09'
      AND payment_id IS NOT NULL
      AND BTRIM(payment_id) <> ''
),
key_counts AS (
    SELECT payment_id, COUNT(*) AS copies
    FROM destination
    GROUP BY payment_id
),
ledger AS (
    SELECT payment_id, merchant_id,
           settled_amount_vnd, currency
    FROM settlement_ledger
    WHERE business_date = DATE '2026-12-09'
      AND ledger_status = 'POSTED'
)
SELECT
    COUNT(*) AS posted_ledger_payments,
    COUNT(*) FILTER (
        WHERE k.payment_id IS NULL
    ) AS missing_in_destination,
    COUNT(*) FILTER (
        WHERE k.copies > 1
    ) AS ambiguous_duplicate_payments,
    COUNT(*) FILTER (
        WHERE k.copies = 1
          AND (
            d.amount_vnd IS DISTINCT FROM l.settled_amount_vnd
            OR d.currency IS DISTINCT FROM l.currency
            OR d.merchant_id IS DISTINCT FROM l.merchant_id
            OR d.status IS DISTINCT FROM 'SETTLED'
          )
    ) AS mismatched_payments,
    COALESCE(
        SUM(ABS(d.amount_vnd - l.settled_amount_vnd))
            FILTER (
                WHERE k.copies = 1
                  AND d.amount_vnd IS NOT NULL
                  AND l.settled_amount_vnd IS NOT NULL
                  AND d.currency = 'VND'
                  AND l.currency = 'VND'
            ), 0
    ) AS absolute_amount_difference_vnd
FROM ledger AS l
LEFT JOIN key_counts AS k
       ON k.payment_id = l.payment_id
LEFT JOIN destination AS d
       ON d.payment_id = l.payment_id
      AND k.copies = 1;
~~~

Check **uniqueness of `payment_id` in the reference ledger** before running, as duplicate IDs in the authoritative source will corrupt the denominator. The output `absolute_amount_difference_vnd` is the **sum of absolute variances over one-to-one matched VND pairs**, excluding duplicate groups, missing records, and missing amounts. A value of **0** therefore does not prove the entire dataset is accurate. Always publish alongside `missing_in_destination`, `ambiguous_duplicate_payments`, and the count of unreconciled transactions.

Additionally, since the query starts from **the ledger**, it does not check rows appearing in the target that are absent from the ledger. To catch those, perform a reverse check or a grain- and status-controlled `FULL OUTER JOIN`. If tables differ in business-date assignment, verify date mapping before declaring discrepancies.

### 7.3. Turning Results into a Control Table

Quality assessment outputs can be persisted as a metrics table with fields such as:

~~~text
dataset, business_date, rule_id, dimension, cde_name,
rows_evaluated, error_count, error_rate,
affected_business_keys, amount_at_risk_vnd,
watermark, measured_at, owner, action, status
~~~

For example, a rule record might look like:

~~~text
dataset: payments_current
rule_id: DQ-PAY-RECON-01
dimension: ACCURACY
cde_name: amount_vnd
business_date: 2026-12-09
owner: Payment Data Owner
action: HOLD_FINAL_REPORT_AND_RECONCILE
~~~

`amount_at_risk_vnd` needs its **own definition and calculation source**, avoiding confusion with actual realized loss. Alerts should rely on **status transitions, new error counts, impact severity, and duration**, rather than a single pass percentage.

## 8. Encoding Control Priorities in Java

Java can enforce **approved priority policies** from CDE profiles. The Java 17 example below illustrates scoring R on 1–5 ratings and adding a safeguard rule for very high-impact scenarios:

~~~java
import java.util.List;

public final class DataQualityPriority {
    public record CriticalRule(
            String ruleId,
            String dataElement,
            String dimension,
            int severity,
            int exposure,
            int detectionDifficulty,
            String owner
    ) {
        public CriticalRule {
            if (ruleId == null || ruleId.isBlank()
                    || dataElement == null || dataElement.isBlank()
                    || dimension == null || dimension.isBlank()
                    || owner == null || owner.isBlank()) {
                throw new IllegalArgumentException("Missing rule metadata");
            }
            if (!inRange(severity) || !inRange(exposure)
                    || !inRange(detectionDifficulty)) {
                throw new IllegalArgumentException("Scores must be 1..5");
            }
        }

        private static boolean inRange(int value) {
            return value >= 1 && value <= 5;
        }

        public int riskScore() {
            return severity * exposure * detectionDifficulty;
        }

        public String priority() {
            if (severity == 5 || riskScore() >= 60) return "P0";
            if (riskScore() >= 30) return "P1";
            return "P2";
        }
    }

    public static void main(String[] args) {
        List<CriticalRule> rules = List.of(
            new CriticalRule("DQ-PAY-RECON-01", "amount_vnd",
                "ACCURACY", 5, 5, 4, "Payment Data Owner"),
            new CriticalRule("DQ-PAY-LATE-01", "ingested_at",
                "TIMELINESS", 4, 4, 3, "Data Platform Owner"),
            new CriticalRule("DQ-PAY-LABEL-01", "display_note",
                "COMPLETENESS", 1, 3, 2, "Reporting Owner")
        );

        for (CriticalRule rule : rules) {
            System.out.printf("%s | %s | R=%d | %s | owner=%s%n",
                    rule.ruleId(), rule.dataElement(),
                    rule.riskScore(), rule.priority(), rule.owner());
        }
    }
}
~~~

Illustrative output:

~~~text
DQ-PAY-RECON-01 | amount_vnd | R=100 | P0 | owner=Payment Data Owner
DQ-PAY-LATE-01 | ingested_at | R=48 | P1 | owner=Data Platform Owner
DQ-PAY-LABEL-01 | display_note | R=6 | P2 | owner=Reporting Owner
~~~

This program **does not by itself prove** which data is truly critical. S/E/D scores must be analyzed and approved from the business context; the P0/P1/P2 tiers and the S = 5 override are **illustrative policies**. In production, store **rule-set version, effective date, approver, evidence, and revision history**, alongside real SQL/Java measurements and dashboards.

## 9. From Impact Analysis to Error-Handling Workflows

A useful CDE profile does more than list columns. It must close the loop from **detection → impact assessment → action → post-fix verification**.

### 9.1. Sample Profile for a CDE

| Profile Field | Example Entry |
|---|---|
| CDE | `settled_amount_vnd` |
| Purpose & consumers | End-of-day total payment value for accounting |
| Grain | One posted `payment_id` |
| Data flow | Payment source → reconciliation → reporting table |
| Verification source | Posted ledger |
| Dimensions / policy | ACCURACY: match amount in same currency; COMPLETENESS: full source coverage |
| Consequences if wrong | Wrong settlement figures, forced adjustments, or risk of mispayment |
| Priority | P0, approved from S/E/D assessment |
| Frequency & threshold | Check per batch and before end-of-day release; never publish unreconciled slices |
| Owner | Payment Data Owner |
| Action | Quarantine unresolved slice; open incident/reconciliation; fix or reload with traceability |
| Evidence | SQL outputs, affected transaction IDs, ledger reference, timestamp/rule version |

### 9.2. Responding Properly by Failure Mode

1. **Missing at target:** check source event ID, queues, batch checkpoints; backfill by key and re-reconcile.
2. **Invalid:** classify as schema, mapping, or business error; quarantine if high impact, preserving raw data for investigation.
3. **Inaccurate:** trace to authoritative source, identify true value and downstream blast radius; never overwrite with defaults.
4. **Inconsistent:** check constraints and pipeline convergence windows; declare violation only after the appropriate wait time.
5. **Duplicate:** verify grain and idempotency rules; never delete valid payments just because they share an `order_id`.
6. **Late:** check watermarks, producers, ingestion, and processing; consider provisional labeling or restating published results.

**Monitor both sides:** compliant data rate and **unresolved business impact**. Fixing a rule going forward does not automatically correct reports or decisions already produced from bad data.

### 9.3. Residual Risk and Control Effectiveness

After adding controls, re-evaluate:

- Do checks run **before** the data causes harm?
- Do they detect errors independently, or merely re-check against the same faulty source?
- On detection, does the system block the right scope, alert the right owner, and support recovery?
- Are incidents investigated for root cause and historical data re-checked?
- Are **escaped defects**, false alerts, time to detect, and time to remediate tracked?

For example, if ledger reconciliation runs **after** funds transfer, it aids detection but may not prevent loss. Moving the control **before** transfer lowers residual risk, while also requiring evaluation of whether blocking delays valid transactions beyond SLA.

## 10. Case Study Exercise

**Context:** A data team delivers two outputs: an end-of-day reconciliation report and a minute-by-minute transaction dashboard. In one day there are 50,000 posted payments per the ledger. Initial checks uncover:

- 20 posted `payment_id`s are **absent from the reporting table**.
- 3 `payment_id`s appear **twice** in the reporting table; each transaction is worth 2,000,000 VND.
- 1 single transaction has **10,000,000 VND** in the reporting table but **100,000,000 VND** on the ledger, in the same currency and definition.
- 1,000 transactions arrive more than 15 minutes late, though all arrive before the end-of-day report cutoff.
- `display_note` is NULL on 2,000 transactions; this field is internal display only and unused in reconciliation formulas.

**Tasks:**

1. Select at least **four CDEs** and state the **outputs/decisions** they serve.
2. Which quality dimension does each symptom belong to? Why does a low error rate not imply low risk?
3. If the report directly sums duplicate rows, how much could the three excess rows **overstate** the total? What is the absolute variance of the wrong-amount transaction? Can the sum of those two numbers be called **actual financial loss**?
4. Between the minute-by-minute dashboard and the end-of-day report, how does the impact of the **1,000 transactions arriving after 15 minutes** differ?
5. Propose remediation order, check points, and actions for each error group.

### Reference Answers

1. Choose `payment_id`, `merchant_id`, `settled_amount_vnd`, `currency`, `settled_at`, and transaction completeness/watermark. Stating consumers, grain, and authoritative source justifies why they are CDEs.
2. 20 missing transactions are **set-level completeness**; 3 duplicate IDs are **uniqueness**; 1 amount mismatch is **accuracy**; 1,000 late records are **timeliness**; missing `display_note` is **completeness** of a non-critical field in this context. One large transaction error can outweigh thousands of minor field errors.
3. Three excess rows, if each 2,000,000 VND row is double-summed, could **inflate the total by 6,000,000 VND**. The mismatched transaction differs by 100,000,000 − 10,000,000 = **90,000,000 VND**. Both are **potential aggregation variances**, not automatically realized losses. If the three duplicates and one mismatched transaction are different transactions, the report may be pulled in two directions; still reconcile summation logic before concluding net variance.
4. For the 15-minute dashboard, late arrivals can mislead operators about real-time volume; display watermarks and provisional indicators. For the end-of-day report, if all arrived before cutoff and reconciled, that same lag **may not corrupt** the end-of-day report. Each product's SLA must be defined separately.
5. Prioritize preventing wrong totals/payouts from duplicates and amount mismatches, reconcile the 20 missing transactions before publishing; handle lateness per dashboard needs, and monitor `display_note` later. Re-verify source-to-target, record affected IDs, and validate after fixes.

## 11. Project Application Checklist

Before deploying a critical quality rule, verify:

- [ ] Identified **business decisions** and data consumers.
- [ ] Known **grain**, business key, date/version scope, and dependent pipelines.
- [ ] Selected CDEs with **rationale and evidence**, rather than selecting every column.
- [ ] Described failure scenarios across **six dimensions** and related consequences.
- [ ] Established scales for severity, exposure, detectability, and **critical-risk overrides**.
- [ ] Clearly defined measurement, **numerator/denominator**, authoritative source, threshold, and time window.
- [ ] Separated **failing row counts, amount at risk, verified variance, and realized loss**.
- [ ] Assigned owner, failure actions, recovery flow, and publication status states.
- [ ] Can prove controls execute **before impact occurs** when required.
- [ ] Checked downstream propagation and **residual risk** after remediation.

## Key Takeaways

- Data is truly critical only when tied to a **concrete decision, process, or obligation**; criticality depends on usage context.
- **High quality pass rates do not guarantee low risk**: one payout error can outweigh thousands of minor descriptive-field errors.
- Identifying CDEs should start from **outputs and data flows**, then place rules on source and derived fields.
- Impact assessment must consider **consequences, exposure scale, detectability, and existing controls** together, while separating potential impact from verified harm.
- Every measurement must state **grain, authoritative source, scope, denominator, deadline, and accountable owner**; only then can SQL/Java results reliably support quality control decisions.
