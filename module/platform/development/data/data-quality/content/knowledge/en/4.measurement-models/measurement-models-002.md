# Determining the Numerator, Denominator, and Eligible Record Set

## Learning Objectives

In the **Measurement Models** chapter of the **DATA_QUALITY** module, a quality rate is meaningful only when it answers three questions:

1. **Eligible record set:** which entities must be checked?
2. **Numerator:** what does it count—passing records, violating records, or verified entities?
3. **Denominator:** what does it count—all received data, records within business scope, or only checkable records?

For example, "95% of orders have a transaction ID" cannot be used for decision-making until you know whether the system requires transaction IDs for **unpaid orders**, **test orders**, or **cancelled orders**. Changing the denominator can raise the rate without improving the underlying data at all.

After this lesson, learners will be able to:

- Precisely define **population**, **grain**, **eligibility conditions**, **exclusions**, **unknown states**, and **evaluation windows**.
- Write formulas and detailed descriptions of **numerators/denominators** for **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
- Distinguish **pass**, **fail**, **unable to evaluate**, and **not applicable**, especially when encountering NULLs, missing reconciliation sources, or latency.
- Compute metrics in **PostgreSQL** and cross-check results with a **Java 17** example.
- Set up reporting and pipeline monitoring so that filtering, duplicate records, or backfills do not distort metrics.

> **Key takeaway:** Never start with the formula "valid rows / total rows." First determine the **unit of counting** and the **exact set of entities to which the rule applies**.

## 1. Conceptual Model: From All Data to Measurement

A measurement can be described using nested sets:

~~~mermaid
flowchart TD
    A["U: Observed records<br/>in batch/window"] --> B["S: Records in product<br/>and business scope"]
    B --> C["E: Records eligible<br/>for rule application"]
    B --> X["Not applicable or undetermined<br/>must be counted separately"]
    C --> P["PASS: Passed"]
    C --> F["FAIL: Violated"]
    C --> Q["UNKNOWN: Insufficient evidence"]
    P --> R["Passing numerator / eligible denominator"]
    F --> R
    Q --> R
~~~

- **U (universe):** all observed records in the specified source, batch, or snapshot. If the pipeline drops records before writing to the target, include source counts to avoid observing only "what arrived."
- **S (in-scope population):** records within the approved business scope. Example: genuine sales orders, excluding test orders and cancelled orders for this measurement.
- **E (eligible set):** the subset of records **subject to a specific rule**. Example: only orders with status **PAID** are required to have a payment reference ID.
- **PASS:** sufficient evidence shows that a record in E satisfies the requirement.
- **FAIL:** sufficient evidence shows that a record in E violates the requirement.
- **UNKNOWN:** the record belongs to E, but lacks the evidence or information needed to determine pass/fail—such as a missing event creation timestamp when evaluating latency.
- **NOT_APPLICABLE:** the record belongs to S, but the rule does not apply; it must **not** be called PASS.
- **UNKNOWN_ELIGIBILITY:** data is missing or has an unrecognized value used to decide whether a record belongs to E. Must be tracked separately, not silently discarded.

Example: a **PENDING** order without a transaction ID belongs to **NOT_APPLICABLE** for the rule "PAID orders must have a transaction ID." An order with a **NULL** payment state belongs to **UNKNOWN_ELIGIBILITY**, because we cannot yet tell whether the rule should apply. These two cases differ in meaning and handling.

### 1.1. Fundamental Formulas

Once set E is clearly determined, let:

- **D = |E|:** number of eligible units (denominator).
- **P:** number of units in E that pass (passing numerator).
- **F:** number of units in E that fail.
- **Q:** number of units in E not yet evaluable.

If each eligible unit is classified into **exactly one** of the three states, we must have:

~~~text
D = P + F + Q

Strict pass rate = P / D
Failure rate     = F / D
Unknown rate     = Q / D

Observed pass rate = P / (P + F)    [only among classified units]
~~~

**Strict pass rate** is the useful default when answering "what percentage of required entities have been proven to pass?" UNKNOWN remains in the denominator and **is not automatically counted as passing**. Observed pass rate can be used for analysis or measuring reliability on the verified subset, but must be clearly labeled and reported alongside **Q**; this rate can look artificially good simply because many units have not been verified.

Do not lump **FAIL** and **UNKNOWN** into a single error code: their causes and remediations differ. For mandatory rules, operational policy may **block both FAIL and UNKNOWN**, even though only FAIL is called a "proven violation."

If **D = 0**, the rate is **undefined / N/A**, not 100% or 0%. In this case, distinguish "no entities subject to the check" from "the source or pipeline failed to emit/receive expected data."

### 1.2. Lock Down the Unit of Measurement (Grain) Before Counting

For example, an order has 3 line items: a JOIN from orders to line items can produce 3 rows. If the metric measures **order rate**, the denominator must count **orders**, not 3 line items. If measuring **line-item rate**, define the line-item key, such as **(order_id, line_id)**.

| Question | Appropriate Unit (Grain) | Risk If Chosen Wrongly |
|---|---|---|
| How many PAID orders have a payment ID? | **One order in the current snapshot** | Joining line items gives multi-item orders higher weight |
| How many events arrive in under 5 minutes? | **One event by event_id** | Grouping events by order_id loses latency history |
| How many customers have valid emails? | **One customer** in the finalized data version | A customer with multiple transactions is counted repeatedly |
| How many amount reconciliations match? | **One transaction/reconciliation key** | Counting many-to-one joined rows corrupts both numerator and denominator |

Clarify the **business key**, historical/snapshot records, version selection rules, and cutoff time. Merely using **COUNT(DISTINCT order_id)** does not always fix a JOIN bug: numerator and denominator can still pick different units, or duplicate records can contain conflicting results.

## 2. Designing the Eligible Set per Rule

A measurement definition can be stored like a contract:

| Component | Must Specify Clearly | Example |
|---|---|---|
| **Name/version** | Stable metric ID and logic version | **PAID_REFERENCE_COMPLETENESS / v1** |
| **Data product** | Table/view/API and data origin | **order_snapshot** |
| **Grain** | What does one row represent? | **1 order_id** at finalized snapshot |
| **Time** | Event or snapshot time, timezone, cutoff | **snapshot_date = 2026-11-05** |
| **Scope S** | Data/business filter conditions | WEB/APP only, real orders, order state ACTIVE |
| **Eligibility E** | Rule applicability condition | **payment_state = 'PAID'** |
| **Numerator P** | Proven pass condition | **payment_reference** non-NULL and non-blank after contract whitespace trimming |
| **Denominator D** | Eligible orders after filtering, before result evaluation | Number of PAID orders in S |
| **FAIL/UNKNOWN** | Classification, exception cases | Missing reference is FAIL; unknown state is UNKNOWN_ELIGIBILITY |
| **Owner / impact** | Business owner, threshold, action | Orders lacking sufficient evidence must be held for verification |

**The eligibility condition must never contain the check outcome itself.** Dangerous example:

~~~sql
-- WRONG: immediately drops records missing reference from the denominator.
WHERE payment_state = 'PAID'
  AND payment_reference IS NOT NULL
~~~

If "has reference" is put into the denominator, every counted entity has a reference and the rate usually becomes 100%. Instead, the denominator must include **all PAID orders valid under the applicability condition**, while the numerator checks the reference.

### 2.1. Exclusions Must Have Justifications

Non-applicability typically stems from business rules, for example:

- **PENDING/FAILED** orders are not yet in the set required to have a reference for PAID transactions.
- **TEST** orders are excluded from production KPI reports per approved definition.
- **CANCELLED** orders are excluded from an active-delivery KPI, though they may still belong to an audit KPI for occurred transactions.
- Events with an older schema version are measured in a separate metric version when new rules cannot yet apply.

Exclusions due to missing data or pipeline inability to process are usually **quality issues**, not a default excuse to shrink E. If exclusions are necessary so the metric can be computed, report both the **excluded count and reason**, and manage measurement versioning.

### 2.2. Cases Where Eligibility Is Unknown

If **payment_state** is NULL or carries a new unconfirmed value like **'SETTLED'**, do not arbitrarily classify it as PENDING and exclude it from E. There are at least two controlled options:

1. **Classify as UNKNOWN_ELIGIBILITY**, report its count/rate over S separately, and require source verification.
2. If the business contract specifies that unrecognized statuses **violate a separate mandatory rule**, measure **payment_state_validity** across all of S. Do not label it a violation of the reference rule when you do not yet know if the state is actually PAID.

Thus, a complete report includes both the **reference pass rate among confirmed PAID orders** and the **unrecognized status rate across all of scope S**. Reporting only the first metric masks the risk of missing PAID orders.

## 3. Defining Numerators and Denominators for the Six Data Quality Dimensions

The table below lists **example measurements**, not definitions universally applicable to every table. Every measurement must be tied to its data product, grain, and intended use.

| Dimension | Eligible Set / Denominator | Illustrative "Pass" Numerator | Notes |
|---|---|---|---|
| **Completeness** | PAID orders in S required to have a reference ID | PAID orders with non-NULL, non-blank reference ID | Do not put non-PAID orders in denominator; checking missing **rows** requires an expected count source |
| **Validity** | Orders in S required to have a status per contract | Orders with a status in the allowed set | NULL is FAIL if status is mandatory; valid regex does not prove data is accurate |
| **Accuracy** | Orders/transactions in S requiring reconciliation with authoritative source | Entities reconciled and matching per rule | Unready source is UNKNOWN, must not be silently excluded |
| **Consistency** | Orders with sufficient data to apply cross-table rule | Orders whose total matches sum of line items per rounding rule | Missing component data requires FAIL/UNKNOWN per contract |
| **Uniqueness** | Business keys of a snapshot table | Keys having exactly one record | Must specify whether measuring by **keys** or **excess rows**; two different denominators |
| **Timeliness** | Events in window with mandatory ingestion SLA | Events received on time with valid timestamps | Missing timestamp ⇒ UNKNOWN or FAIL per policy; reconcile unarrived events |

### 3.1. Field-Level and Record-Level Completeness

A field-level rate can be defined as:

~~~text
S = active production orders
E = orders in S with payment_state = PAID

D = number of orders in E
P = number of orders in E with non-NULL, non-blank payment_reference

Completeness = P / D
~~~

If a decision requires **both** customer ID and payment reference, define **record completeness**: the numerator counts records having **both required fields present**; do not average two field-level completeness rates and call that the complete-record rate.

**Record-level completeness** differs from **coverage completeness**: if the source system has 1,000 orders and the target receives only 900, the non-NULL field rate among the 900 orders could be 100% even though only 90% of expected orders arrived. A coverage metric needs a denominator representing how many entities **should exist** from a reliable source catalog or count.

### 3.2. Validity and Accuracy Do Not Share Arbitrary Denominators

Validity can rely on value domains, numeric bounds, and correlation rules. Accuracy requires an **independent verification source** or an approved reconciliation method.

For example, out of 100 transactions requiring reconciliation, source documents are found for only 80; out of those 80, 78 match:

- **Verified match rate on reconciled set**: 78 / 80 = 97.5%.
- **Strict verified accuracy coverage** on full required set: 78 / 100 = 78%.
- **Reconciliation unknown**: 20 / 100 = 20%.
- **Proven mismatch**: 2 / 100 = 2%.

Reporting only "97.5% accuracy" is misleading when 20% of the data is unverified; attach the metric name and publish all denominators.

### 3.3. Uniqueness Has Multiple Ways to Measure

Suppose a snapshot table has six rows with keys: **A, A, B, C, C, C**.

| Metric | Numerator / Denominator | Result |
|---|---|---|
| Rate of **unique keys** (each key appears exactly once) | 1 clean key (**B**) / 3 keys (**A, B, C**) | **33.33%** |
| Rate of **rows belonging to non-duplicate key groups** | 1 row of B / 6 rows | **16.67%** |
| Rate of **excess rows due to duplication** | (2−1) + (3−1) = 3 excess rows / 6 rows | **50%** |

All three are valid if clearly named and defined; do not vaguely call it a "50% duplicate rate" without explanation. For an **event history** table, the unique key might be **event_id** or **(order_id, event_sequence)**, not **order_id**.

### 3.4. Timeliness: Right Window, Right Point in Time

Depending on the goal, the denominator may include:

- **Occurred events** within a specified interval, reconciled against source logs to detect lost events.
- **Events that arrived at the pipeline** in a batch, used to analyze latency of observed records; cannot measure events that never arrived.
- **Scheduled updates** of a data product; used for batch-level freshness SLAs, not per-event SLAs.

When evaluating "events received within 5 minutes" per record:

~~~text
E = mandatory SLA events in the observation period
P = events with valid event_at and ingested_at,
    0 <= (ingested_at - event_at) <= 5 minutes
F = events with both timestamps where latency is negative or > 5 minutes
Q = events in E missing timestamps needed to conclude
~~~

Negative latency should trigger clock-skew or mapping alerts. If the source lacks occurrence counts, the rate over **received** records must be labeled accordingly and not promoted as a rate over **all expected events**.

## 4. Sample Dataset and Hand Calculation Before Writing SQL

Assume the data is an **order snapshot**, with each **order_id** having exactly one row on 2026-11-05. In this example, report consumers want to measure readiness of **active production orders** from WEB and APP channels.

Conventions:

- **S:** snapshot date 2026-11-05, channel WEB or APP, **is_test = false**, **order_state = ACTIVE**.
- **E:** within S, orders with **payment_state = PAID**.
- **R1 (Completeness):** PAID orders must have **payment_reference** non-NULL and non-blank after contract whitespace trimming.
- **R2 (Timeliness):** PAID orders must have **event_at** and **ingested_at**, with ingestion lag at most 5 minutes and non-negative.
- **PENDING/FAILED** states: R1/R2 not applicable. NULL or unknown state: **UNKNOWN_ELIGIBILITY**.

### 4.1. Simulated Dataset

| Order | Channel | Test? | Order State | Payment | Reference | Lag | Primary Conclusion |
|---|---|---|---|---|---|---|---|
| O101 | WEB | No | ACTIVE | PAID | TX101 | 2 min | Pass R1, R2 |
| O102 | APP | No | ACTIVE | PAID | NULL | 3 min | Fail R1 |
| O103 | WEB | No | ACTIVE | PENDING | NULL | 4 min | Not applicable |
| O104 | WEB | No | ACTIVE | PAID | TX104 | 9 min | Fail R2 |
| O105 | WEB | **Yes** | ACTIVE | PAID | NULL | 2 min | Out of scope: test order |
| O106 | APP | No | **CANCELLED** | PAID | NULL | 2 min | Out of scope: cancelled order |
| O107 | APP | No | ACTIVE | PAID | TX107 | 4 min | Pass R1, R2 |
| O108 | WEB | No | ACTIVE | PAID | Empty string | **5 min** | Fail R1; pass R2 at boundary |
| O109 | APP | No | ACTIVE | FAILED | NULL | 3 min | Not applicable |
| O110 | WEB | No | ACTIVE | PAID | TX110 | Cannot compute: missing event_at | R1 pass; R2 UNKNOWN |
| O111 | APP | No | ACTIVE | PAID | TX111 | 6 min | Fail R2 |
| O112 | WEB | No | ACTIVE | **NULL** | TX112 | 1 min | Unknown if in E |

From the 12 input rows:

- **Out of scope:** 2 rows O105 and O106 ⇒ **|S| = 10**.
- **R1/R2 not applicable:** O103, O109 ⇒ **2**.
- **Unknown eligibility:** O112 ⇒ **1**.
- **Eligible E (PAID):** O101, O102, O104, O107, O108, O110, O111 ⇒ **D = 7**.
- **R1:** P = 5 (O101, O104, O107, O110, O111), F = 2 (O102, O108), Q = 0 ⇒ **5/7 = 71.43%**.
- **R2:** P = 4 (O101, O102, O107, O108), F = 2 (O104, O111), Q = 1 (O110) ⇒ **4/7 = 57.14%**.
- **Pass both R1 and R2 simultaneously:** O101, O107 ⇒ **2/7 = 28.57%**. O110 cannot be counted as passing both merely because R1 passed.

Track **1/10 = 10%** of records in S with undetermined payment state separately. This measures clarity of **eligibility**, not reference error rate.

## 5. SQL Implementation with Explicit Numerators, Denominators, and States

The queries use **PostgreSQL**. The sample is small enough to verify by hand. Temporary tables are used so no real system state needs modification.

### 5.1. Prepare the Data

~~~sql
CREATE TEMP TABLE order_snapshot (
    order_id           text,
    snapshot_date      date,
    channel            text,
    is_test            boolean,
    order_state        text,
    payment_state      text,
    payment_reference  text,
    event_at           timestamptz,
    ingested_at        timestamptz
);

INSERT INTO order_snapshot VALUES
('O101', DATE '2026-11-05', 'WEB', false, 'ACTIVE', 'PAID',    'TX101',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:02:00+07'),
('O102', DATE '2026-11-05', 'APP', false, 'ACTIVE', 'PAID',    NULL,
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:03:00+07'),
('O103', DATE '2026-11-05', 'WEB', false, 'ACTIVE', 'PENDING', NULL,
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:04:00+07'),
('O104', DATE '2026-11-05', 'WEB', false, 'ACTIVE', 'PAID',    'TX104',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:09:00+07'),
('O105', DATE '2026-11-05', 'WEB', true,  'ACTIVE', 'PAID',    NULL,
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:02:00+07'),
('O106', DATE '2026-11-05', 'APP', false, 'CANCELLED', 'PAID',  NULL,
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:02:00+07'),
('O107', DATE '2026-11-05', 'APP', false, 'ACTIVE', 'PAID',    'TX107',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:04:00+07'),
('O108', DATE '2026-11-05', 'WEB', false, 'ACTIVE', 'PAID',    '',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:05:00+07'),
('O109', DATE '2026-11-05', 'APP', false, 'ACTIVE', 'FAILED',  NULL,
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:03:00+07'),
('O110', DATE '2026-11-05', 'WEB', false, 'ACTIVE', 'PAID',    'TX110',
 NULL, TIMESTAMPTZ '2026-11-05 08:02:00+07'),
('O111', DATE '2026-11-05', 'APP', false, 'ACTIVE', 'PAID',    'TX111',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:06:00+07'),
('O112', DATE '2026-11-05', 'WEB', false, 'ACTIVE', NULL,      'TX112',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:01:00+07');
~~~

### 5.2. Tag Each Record Before Aggregating

A safe implementation is to **classify statuses per rule into mutually exclusive labels**, then count:

~~~sql
WITH scope AS (
    SELECT *
    FROM order_snapshot
    WHERE snapshot_date = DATE '2026-11-05'
      AND channel IN ('WEB', 'APP')
      AND is_test IS FALSE
      AND order_state = 'ACTIVE'
),
classified AS (
    SELECT
        order_id,
        channel,
        CASE
            WHEN payment_state = 'PAID' THEN 'ELIGIBLE'
            WHEN payment_state IN ('PENDING', 'FAILED')
                THEN 'NOT_APPLICABLE'
            ELSE 'UNKNOWN_ELIGIBILITY'
        END AS applicability,
        CASE
            WHEN payment_state <> 'PAID' OR payment_state IS NULL
                THEN NULL
            WHEN payment_reference IS NOT NULL
              AND btrim(payment_reference) <> '' THEN 'PASS'
            ELSE 'FAIL'
        END AS reference_result,
        CASE
            WHEN payment_state <> 'PAID' OR payment_state IS NULL
                THEN NULL
            WHEN event_at IS NULL OR ingested_at IS NULL THEN 'UNKNOWN'
            WHEN ingested_at >= event_at
             AND ingested_at - event_at <= interval '5 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS timeliness_result
    FROM scope
)
SELECT *
FROM classified
ORDER BY order_id;
~~~

Here **NULL result** means "rule not evaluated on this record," not "rule PASSED." Rows with **payment_state** outside the allowed set are classified as **UNKNOWN_ELIGIBILITY**, even if a reference is present; do not infer payment state from the reference.

In real data, scope-filtering fields such as **is_test** or **order_state** can also be NULL. In this example, **is_test IS FALSE** and **order_state = ACTIVE** drop records with unclear scope. Before operating in production, add an **UNKNOWN_SCOPE** measurement and a handling policy for those records instead of letting them vanish from reports.

### 5.3. Compute Both Metrics Together

~~~sql
WITH scope AS (
    SELECT *
    FROM order_snapshot
    WHERE snapshot_date = DATE '2026-11-05'
      AND channel IN ('WEB', 'APP')
      AND is_test IS FALSE
      AND order_state = 'ACTIVE'
),
counts AS (
    SELECT
        count(*) AS scope_rows,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
        ) AS eligible_paid,
        count(*) FILTER (
            WHERE payment_state IN ('PENDING', 'FAILED')
        ) AS not_applicable,
        count(*) FILTER (
            WHERE payment_state IS NULL
               OR payment_state NOT IN ('PAID', 'PENDING', 'FAILED')
        ) AS unknown_eligibility,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        ) AS reference_pass,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND (payment_reference IS NULL
                   OR btrim(payment_reference) = '')
        ) AS reference_fail,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND event_at IS NOT NULL
              AND ingested_at IS NOT NULL
              AND ingested_at >= event_at
              AND ingested_at - event_at <= interval '5 minutes'
        ) AS timely_pass,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND event_at IS NOT NULL
              AND ingested_at IS NOT NULL
              AND (ingested_at < event_at
                   OR ingested_at - event_at > interval '5 minutes')
        ) AS timely_fail,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND (event_at IS NULL OR ingested_at IS NULL)
        ) AS timely_unknown
    FROM scope
)
SELECT
    *,
    round(100.0 * reference_pass / nullif(eligible_paid, 0), 2)
        AS reference_pass_pct,
    round(100.0 * timely_pass / nullif(eligible_paid, 0), 2)
        AS timely_strict_pass_pct,
    round(100.0 * timely_unknown / nullif(eligible_paid, 0), 2)
        AS timely_unknown_pct
FROM counts;
~~~

**Expected result:**

| scope_rows | eligible_paid | not_applicable | unknown_eligibility | reference_pass | reference_fail | timely_pass | timely_fail | timely_unknown |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 7 | 2 | 1 | 5 | 2 | 4 | 2 | 1 |

The corresponding rates are **71.43%** reference pass, **57.14%** strict timely pass, and **14.29%** timeliness unknown. We can verify the invariants:

~~~text
eligible_paid = reference_pass + reference_fail
7             = 5 + 2

eligible_paid = timely_pass + timely_fail + timely_unknown
7             = 4 + 2 + 1

scope_rows = eligible_paid + not_applicable + unknown_eligibility
10         = 7 + 2 + 1
~~~

If any equality fails, the classification model is dropping or double-counting entities. This is a useful check to detect bugs **in the measurement system itself**.

### 5.4. Segmentation and How to Aggregate Metrics

~~~sql
WITH scope AS (
    SELECT *
    FROM order_snapshot
    WHERE snapshot_date = DATE '2026-11-05'
      AND channel IN ('WEB', 'APP')
      AND is_test IS FALSE
      AND order_state = 'ACTIVE'
)
SELECT
    channel,
    count(*) FILTER (WHERE payment_state = 'PAID') AS denominator,
    count(*) FILTER (
        WHERE payment_state = 'PAID'
          AND payment_reference IS NOT NULL
          AND btrim(payment_reference) <> ''
    ) AS numerator,
    round(
        100.0 * count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        )
        / nullif(count(*) FILTER (WHERE payment_state = 'PAID'), 0),
        2
    ) AS pass_pct
FROM scope
GROUP BY channel
ORDER BY channel;
~~~

Result: **APP = 2/3 = 66.67%**; **WEB = 3/4 = 75%**. The correct combined rate is:

~~~text
Total numerator / total denominator = (2 + 3) / (3 + 4) = 5/7 = 71.43%
~~~

The unweighted arithmetic mean of the two raw rates **2/3** and **3/4** is about **70.83%**, which **does not equal** the rate across all orders. Store **numerators, denominators, and UNKNOWN counts**, then compute percentages at the dashboard layer. Never average percentages directly when segments have different sizes.

### 5.5. Zero-Denominator Case

~~~sql
WITH c AS (
    SELECT
        count(*) FILTER (WHERE payment_state = 'PAID') AS d,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        ) AS p
    FROM order_snapshot
    WHERE snapshot_date = DATE '2026-11-06'
)
SELECT p, d,
       round(100.0 * p / nullif(d, 0), 2) AS pass_pct,
       CASE WHEN d = 0 THEN 'N_A_ZERO_ELIGIBLE'
            ELSE 'EVALUATED' END AS metric_state
FROM c;
~~~

Because the sample only has the **2026-11-05** snapshot, querying **2026-11-06** returns **P = 0, D = 0, pass_pct = NULL**. Do not use **COALESCE(pass_pct, 100)**; verify whether that day truly had no PAID orders or whether the pipeline failed to deliver data.

## 6. Implementing the Same Definition in Java 17

If a Java system needs checks at ingestion or before delivering data to consumers, use the **exact same scope and eligibility conditions** as SQL. The example below implements both metrics R1/R2 on objects decoded from input data.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;

public final class PaymentQualityMetrics {
    public record Order(
            String orderId,
            boolean isTest,
            String orderState,
            String paymentState,
            String paymentReference,
            Instant eventAt,
            Instant ingestedAt) {}

    public record Results(
            long scope,
            long eligible,
            long notApplicable,
            long unknownEligibility,
            long refPass,
            long refFail,
            long timelyPass,
            long timelyFail,
            long timelyUnknown) {

        public boolean countsConsistent() {
            return scope == eligible + notApplicable + unknownEligibility
                && eligible == refPass + refFail
                && eligible == timelyPass + timelyFail + timelyUnknown;
        }

        public Optional<BigDecimal> refPassPercent() {
            return percent(refPass, eligible);
        }

        public Optional<BigDecimal> timelyPassPercent() {
            return percent(timelyPass, eligible);
        }
    }

    private static Optional<BigDecimal> percent(long pass, long denominator) {
        if (denominator == 0) {
            return Optional.empty(); // N/A; not 100%
        }
        return Optional.of(BigDecimal.valueOf(pass)
            .multiply(BigDecimal.valueOf(100))
            .divide(BigDecimal.valueOf(denominator), 2, RoundingMode.HALF_UP));
    }

    public static Results measure(List<Order> rows) {
        long scope = 0;
        long eligible = 0;
        long notApplicable = 0;
        long unknownEligibility = 0;
        long refPass = 0;
        long refFail = 0;
        long timelyPass = 0;
        long timelyFail = 0;
        long timelyUnknown = 0;

        // Assumes rows are already filtered for the right snapshot_date and channel like SQL.
        for (Order row : rows) {
            if (row.isTest() || !"ACTIVE".equals(row.orderState())) {
                continue;
            }

            scope++;
            if ("PENDING".equals(row.paymentState())
                    || "FAILED".equals(row.paymentState())) {
                notApplicable++;
                continue;
            }
            if (!"PAID".equals(row.paymentState())) {
                unknownEligibility++;
                continue;
            }

            eligible++;
            // Matches default btrim(text): trims ASCII spaces on both ends.
            if (row.paymentReference() != null
                    && !row.paymentReference().replaceAll("^ +| +$", "").isEmpty()) {
                refPass++;
            } else {
                refFail++;
            }

            if (row.eventAt() == null || row.ingestedAt() == null) {
                timelyUnknown++;
            } else {
                Duration lag = Duration.between(
                        row.eventAt(), row.ingestedAt());
                if (!lag.isNegative()
                        && lag.compareTo(Duration.ofMinutes(5)) <= 0) {
                    timelyPass++;
                } else {
                    timelyFail++;
                }
            }
        }

        Results result = new Results(
            scope, eligible, notApplicable, unknownEligibility,
            refPass, refFail, timelyPass, timelyFail, timelyUnknown);
        if (!result.countsConsistent()) {
            throw new IllegalStateException("Invalid metric partition");
        }
        return result;
    }
}
~~~

**Limitations of the Java example:** the function accepts a list already filtered by **snapshot date and channel**; production must apply the same criteria as SQL. The primitive **boolean isTest** cannot represent "unknown whether it is a test record"; if the source allows NULL, use **Boolean** or a three-state enum, measure **UNKNOWN_SCOPE** separately, and define a policy. Likewise, duplicate **order_id** values must be handled per the approved grain before computing metrics.

When running multi-partition streaming, do not sum states arbitrarily: avoid double-counting replayed events, define window closing times, and ensure results are tracked by **metric version**. Java also cannot prove that a payment status is accurate without reconciling against a trustworthy source.

## 7. Common Denominator Pitfalls in Real Projects

| Pitfall | Consequence | Prevention |
|---|---|---|
| **Counting only successfully parsed records** | Malformed rows vanish; pass rate is artificially inflated | Count input, parse failures, quarantine, and output |
| **Counting only non-NULL records** | Completeness defaults to 100% | NULL/blank must be evaluated within E |
| **One-to-many JOIN then counting rows** | Multi-line orders are over-weighted | Pick grain and build intermediate tables with the right key |
| **Dropping UNKNOWN from denominator without reporting** | Accuracy or timeliness looks good when data is missing | Publish **P, F, Q, D**, observed rate, and strict rate |
| **Calling NOT_APPLICABLE a PASS** | Out-of-rule orders artificially inflate pass rate | Count N/A separately under exact conditions |
| **Changing scope conditions over time** | Trend charts lose comparability | Store definition versions and annotate change points |
| **Averaging rates across groups** | Wrong overall rate; small groups get equal weight to large ones | Sum numerators/denominators before dividing |
| **Double-counting replayed records** | Rates depend on how many times the pipeline ran | Idempotency, event keys, deduplication policy |
| **Using ingestion timestamp instead of event time** | Latency is mismeasured; late events appear on time | Timestamp contracts, timezones, and clock skew handling |
| **Treating D = 0 as passing** | Stopped pipeline still reports "100% quality" | N/A status and separate volume/freshness metrics |

### 7.1. Observation Windows and Late-Arriving Data

Always declare whether a measurement uses **event time**, **ingestion time**, or **snapshot time**. For example, an event from November 5 arriving on November 6 increases the November 5 denominator if measured by **event time**. If the November 5 result has already been published, define:

- **Watermark/grace period:** how long to wait before finalizing?
- **Provisional vs. final:** does the dashboard mark incomplete periods?
- **Backfill/correction:** are numerators and denominators of past periods updated?
- **Idempotent recomputation:** is a replayed event counted multiple times?

Store **effective window**, **snapshot/build version**, **metric version**, **computed_at**, and **provisional/final** status so consumers compare numbers on the same footing.

### 7.2. Sampling-Based Rates and Uncertainty

For large datasets, profiling may use sampling. In that case, the numerator/denominator apply **only to the sample**, and cannot be assumed to equal the exact rate of the entire source. With stratified sampling using different sampling fractions, account for **weights**, scope of inference, and confidence intervals. Critical controls such as shipping dispatch or financial reconciliation may require checking every entity rather than relying on samples.

Never use a small sample size to declare a rule "100% passing." Reports should state **N**, sampling method, time range, coverage, and limitations.

## 8. Turning Measurements into Remediation and Monitoring Policies

A metric is useful only when operators know **when to act**. Each rule should have:

1. **Metric contract:** ID/version, description, consumer, owner, grain, scope S, E, P/F/Q, exceptions, and formula.
2. **Threshold and severity:** thresholds aligned with business risk. For example, an order lacking payment verification may have to be **held immediately**, even if the overall batch rate is high.
3. **Execution channels:** batch SQL checks, Java checks at ingestion or before decisions, reconciliation against source systems.
4. **Handling mechanism:** error codes, quarantine, alerts, source fixes, backfill, result verification, and stream recovery.
5. **Audit evidence:** P/F/Q/D, excluded and unknown-eligibility counts, data segments, cutoff time, rule version, anomalous changes.

Operational tables should store **numerators, denominators, and bucket counts** rather than just a single percentage:

~~~yaml
metric_id: PAID_REFERENCE_COMPLETENESS
metric_version: 1
data_product: order_snapshot
grain: one_order_per_snapshot
window: "2026-11-05"
scope: "is_test=false AND order_state=ACTIVE AND channel IN (WEB,APP)"
eligibility: "payment_state=PAID"
pass_condition: "payment_reference IS NOT NULL AND not blank"
denominator: 7
numerator_pass: 5
count_fail: 2
count_unknown: 0
count_not_applicable: 2
count_unknown_eligibility: 1
count_out_of_scope: 2
pass_percentage: 71.43
state: EVALUATED
~~~

This is a **sample report for the illustrative dataset**, not an automated configuration file. Never alter module input metadata to mimic metric definitions.

### 8.1. Alert on Both Rates and Data Volume

Suppose a pipeline normally receives 10,000 events/day. Today it receives only 10 events, and all 10 have valid formats. **Pass rate = 100% on observed rows**, yet the pipeline may have lost nearly the entire source. Monitor as well:

- **Input count** and **expected count** (if a trustworthy source exists).
- **Scope count, eligible count, excluded count**, unknown eligibility, and quarantined count.
- **Strict pass/fail/unknown rate** per rule and per segment.
- **Freshness, latency, post-window arrival rate**, and last successful run.
- **Anomalous shifts** relative to the same hour, day, and source; account for seasonality.

Setting a 2% rate alert while ignoring **volume** can miss a severe incident at small scale or create excessive noise at large scale. Collaborate with decision owners to define thresholds based on **business value and remediation capacity**, rather than hardcoding one rate across all fields.

## 9. Practice Exercises

### Exercise 1. Choosing the Right Denominator

A table receives 2,000 orders. Among them are 100 TEST orders, 200 CANCELLED orders (disjoint from TEST), and out of 1,700 real ACTIVE orders there are 600 PAID orders, 1,000 PENDING/FAILED orders, and 100 orders with unknown status. Among the 600 PAID orders, 570 have a non-empty payment reference.

Identify **scope S**, **eligible E**, numerator, denominator, and the reference completeness rate. Explain why 2,000 or 1,700 should not be used as the denominator for this measurement.

### Exercise 2. Strict vs. Observed Difference

A reconciliation stream has 100 transactions required to be checked. 72 transactions are verified as matching and 8 as mismatching; 20 transactions have not yet received evidence. Compute **strict match rate**, **failure rate**, **unknown rate**, and **observed match rate**.

### Exercise 3. Two Ways to Measure Uniqueness

A snapshot record set has keys **A, A, B, C, C, C**. Compute the rate of keys appearing exactly once and the rate of excess rows due to duplication. State the key and grain that must be clarified before applying this to an event history table.

### Exercise 4. Combined Rules

With the 12 sample orders in section 4, how many eligible orders **pass both R1 and R2**? Can an order where R1 passes and R2 is UNKNOWN be counted as passing the combined contract?

### Exercise 5. Reviewing Buggy SQL

Fix the reasoning in this query:

~~~sql
SELECT
    count(*) FILTER (WHERE payment_reference IS NOT NULL)::numeric
    / nullif(count(*), 0) AS completeness
FROM order_snapshot
WHERE payment_reference IS NOT NULL
  AND payment_state = 'PAID';
~~~

Which filter drops violating records? What elements are missing for the report to be comparable over time?

### Suggested Answers

1. **S = 1,700**, **E = 600**, **P = 570**, **D = 600**, completeness = **95%**; the 100 orders with unknown status must be measured separately as **UNKNOWN_ELIGIBILITY**. Denominator 2,000 includes out-of-scope entities; 1,700 includes orders to which the reference rule does not apply.
2. **Strict = 72/100 = 72%**; **failure = 8/100 = 8%**; **unknown = 20/100 = 20%**; **observed = 72/80 = 90%**. Reporting only 90% without noting the 20 unverified transactions is misleading.
3. Unique key rate **1/3 = 33.33%**; excess rows due to duplicates **3/6 = 50%**. An event history table needs an event key or appropriate composite key, rather than automatically treating repeated `order_id` values as errors.
4. Only **O101 and O107**, i.e., **2/7 = 28.57%**. UNKNOWN on R2 cannot be treated as proven passing.
5. The query places **payment_reference IS NOT NULL** in the WHERE clause, dropping failing records from the denominator. It must filter scope by snapshot/business rules, place **payment_state = PAID** in eligibility E, evaluate the reference check in the **numerator** (including blanks), report **D, P, F, Q**, rule version, time context, and handle **D = 0**.

## 10. Checklist for a Trustworthy Measurement

- [ ] Identified **consumer, intended use, and decisions to protect**.
- [ ] Defined **data product, grain, key, snapshot/window, and timezone**.
- [ ] Described **scope S** and how out-of-scope entities are counted.
- [ ] Described **eligibility E** independently of the check outcome.
- [ ] Explicitly specified **numerator, denominator, PASS, FAIL, UNKNOWN, NOT_APPLICABLE, UNKNOWN_ELIGIBILITY**.
- [ ] Verified the invariant **D = P + F + Q** and full partitioning of scope groups.
- [ ] Defined **D = 0 as N/A**, never defaulting to 100%.
- [ ] Distinguished **observed records** from **expected source records**.
- [ ] Accounted for **NULL, empty strings, duplicates, many-to-one JOINs, replays, and late arrivals**.
- [ ] Aggregated by **total numerator / total denominator**, never averaging percentages arbitrarily.
- [ ] Stored **metric version, owner, thresholds, impact, and remediation actions**.
- [ ] Added **volume, freshness, unknown, and quarantine** to monitoring dashboards to catch metrics that look "good" due to missing data.

**Conclusion:** A DATA_QUALITY measurement model starts from the **counting unit and eligible record set**, then defines the numerator, denominator, and formula. Only when PASS, FAIL, UNKNOWN, non-applicable cases, and out-of-scope counts are published openly can SQL/Java results be verified, compared, monitored, and safely used to guide data remediation decisions.
