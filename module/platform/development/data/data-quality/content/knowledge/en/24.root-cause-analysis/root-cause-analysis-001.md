# Incident Confirmation and Business Impact Assessment

## Learning Objectives

After this lesson, learners can:

1. Distinguish between **anomalous signals**, **suspected incidents**, **confirmed data quality incidents**, **root-cause hypotheses**, and **evidence-backed root causes**.
2. Establish incident confirmation criteria based on **source contracts, data scope, rules/versions, expected population, independent evidence, timestamps, and measurement confidence**.
3. Identify the correct **grain and denominator** when measuring erroneous records, affected entities, extra duplicated rows, missing partitions, incorrect monetary values, and related sources/consumers.
4. Distinguish between **measured technical discrepancy**, **confirmed business impact**, **potential exposure**, and **unproven financial loss**.
5. Use **PostgreSQL** to reproduce a revenue row-multiplication incident caused by a one-to-many join, reconcile source orders against the published table, quantify the discrepancy, and verify the causal evidence chain.
6. Use **Java 17+** to verify cardinality, key fidelity, and amount reconciliation, and generate per-grain finding reports without masking duplicates.
7. Produce an **incident timeline, blast-radius map, hypothesis/verification table, severity level, list of consumers with confirmed access, and potentially affected consumers**.
8. Define safe actions for **publication blocking, notification, investigation, recovery, replay, and post-check** with clear owners, approvals, versioned evidence, and appropriate access controls.
9. Write an incident summary for technical and business stakeholders, clearly stating **what is known, what is unknown, confidence level, scope, and limitations**, avoiding claims beyond the evidence.
10. Design regression tests and production observability to prevent recurrence of the same class of defect.

**Scope:** This is a standalone lesson in the **Root Cause Analysis** chapter of the **DATA_QUALITY** module. The module evaluates quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than format checking alone, combining data profiling, rule/metric design, anomaly detection, erroneous-record handling, pipeline monitoring, and **SQL/Java** practice. This lesson focuses on the step of **confirming a real incident and measuring business impact scope**; investigating the root cause takes place **after** the event and evidence to be verified have been established.

> **Principle:** An alert is a **reason to investigate**, not a conclusion that the source is wrong. A discrepancy between two tables is **evidence of inconsistency**, not automatic proof of which system is correct. A USD 280 discrepancy in a report does not automatically mean **USD 280 was lost**. To confirm an incident and assess impact, you must connect **authoritative expectation → versioned observation → violated invariant → affected people/data/outputs → downstream evidence**.

## 1. Running Scenario: 6 Orders Become 8 Published Rows

The data product `daily_revenue_usd` computes the monetary amounts of finalized orders from the `orders` source. The contract states:

- Each `(batch_id,order_id)` must be counted **only once** in the **order-level revenue table**.
- Each `amount_cents` is an **integer number of USD cents**, with no currency conversion in the fixture.
- An order may have **0, 1, or multiple shipments**; the shipment count does **not** determine how many times an order's revenue is summed.
- The producer manifest expects **6 order IDs**, finalized; the raw source capture contains all 6.
- The data product is published under a specific `run_id` and `transform_build` so it can be audited.

<text color="secondary" size="xs">All numbers, table names, timestamps, and references below are synthetic learning fixtures; they do not represent transactions or incidents at any specific organization.</text>

### 1.1. Confirmed Source Orders in the Fixture

| Order | Synthetic Customer ID | Amount (USD cents) | Amount (USD) | Shipment count |
| --- | --- | ---: | ---: | ---: |
| O-100 | C-01 | 10,000 | $100.00 | 1 |
| O-101 | C-02 | 20,000 | $200.00 | **2** |
| O-102 | C-03 | 15,000 | $150.00 | 1 |
| O-103 | C-04 | 5,000 | $50.00 | 0 |
| O-104 | C-05 | 8,000 | $80.00 | **2** |
| O-105 | C-06 | 12,000 | $120.00 | 1 |
| **Total** | **6 customers in fixture** | **70,000** | **$700.00** | **7 shipment rows** |

> The actual number of shipments in the source table is \(1+2+1+0+2+1=7\). With a `LEFT JOIN` from orders to shipments, O-103 has no shipment yet still produces **one join row containing a NULL shipment value**. Therefore, the total join row count is not 7, but **8**.

### 1.2. Result After a Transform Change

A new build uses the join:

```sql
SELECT
    o.order_id,
    o.amount_cents,
    s.shipment_id
FROM source_orders AS o
LEFT JOIN shipments AS s
  ON s.order_id = o.order_id;
```

It then writes each joined row into the **`published_order_revenue`** table even though the target table must have **one row per order**.

| Metric | Correct from Source | Faulty Published Table | Discrepancy |
| --- | ---: | ---: | ---: |
| Distinct order IDs | 6 | 6 | 0 |
| Published rows | 6 | **8** | +2 |
| Order groups with > 1 row | 0 | **2** | +2 |
| Total USD cents | 70,000 | **98,000** | **+28,000** |
| Total USD | $700.00 | **$980.00** | **+$280.00** |
| Reported revenue overstatement ratio | — | **40% vs. source** | — |

Two orders are multiplied:

```text
O-101: $200.00 x 2  => $400.00 in published table
O-104:  $80.00 x 2  => $160.00 in published table

Overstatement = $200.00 + $80.00 = $280.00
Source total  = $700.00
Published total = $980.00
Relative overstatement = $280 / $700 = 40%
```

### 1.3. What Is Confirmed and What Is Not Yet Confirmed?

**Can be confirmed from the reconciled source/published tables:**

- Within the scope of one batch, there are **6 source order identities** and **8 published rows**.
- Two orders, O-101 and O-104, have more than one published row.
- With the same source/version and the same USD cents unit, the published total is overstated by **28,000 cents**.
- The invariant "each order is published once" was violated, assuming that is the authoritative contract of the data product.

**Cannot be concluded immediately without further evidence:**

- "Two customers were charged twice": the published revenue mart **is not a payment execution ledger**.
- "The business lost $280": a reporting discrepancy differs from actual cash received or disbursed loss.
- "Every dashboard displayed incorrect numbers": you must verify which dashboards queried the published table, when, and through which caches.
- "The root cause is definitely developer X": you must check the deployed transform/code, timeline, reproduction, and alternative explanations.
- "Only two customers were affected": true at the **record/customer grain of the fixture**; however, aggregate dashboards, forecasts, or decisions could be more broadly affected if they read the data.

### 1.4. Initial Actionable Conclusion

```text
Incident type:
  CONFIRMED_DATA_QUALITY_INCIDENT
  uniqueness + amount reconciliation violation

Technical scope:
  batch 2026-12-09 / transform run PUB-R1
  6 expected source orders, 8 published rows
  2 duplicate order keys, 2 extra rows
  overstated metric by USD 280.00 / 40%

Business exposure:
  published analytical data product affected
  consumers with verified reads need inspection
  actual cash/customer charge impact NOT ESTABLISHED

Root-cause hypothesis:
  one-to-many shipments join multiplied order-level amount
  verify deployed build, join evidence and fix/replay test

Immediate gate:
  BLOCK final/uncaveated publication for affected scope
```

**You do not have to wait until you know the root cause to block bad data**: once a critical invariant is confirmed violated, the data product owner can apply a **release/containment policy** before RCA is complete.

## 2. The Evidence Ladder: From Signal to Root Cause

Distinguish at least five levels:

| Level | Claim | Minimum Evidence | Action |
| --- | --- | --- | --- |
| **Signal/anomaly** | "Revenue rose 40% vs. source" | Metric/alert with time, scope, units | Open triage, check reliability |
| **Suspected incident** | "Amounts may have been multiplied after deploy" | Repeatable discrepancy, source/target version available | Escalate verification priority |
| **Confirmed data incident** | "A contract of the published data was violated" | Authoritative source + expected grain + reproducible mismatch | Contain, notify with accurate scope |
| **Root-cause candidate** | "LEFT JOIN shipments may be the mechanism" | Pattern matching shipment counts, build change | Design falsification/verification test |
| **Verified causal mechanism** | "Deployed transform in this run multiplied rows" | Deployed code/version, execution lineage, controlled reproduction, fix contrast | Fix, replay, regression test |
| **Confirmed business consequence** | "Consumer X used wrong numbers for decision Y" | Downstream access/job/output/decision evidence | Targeted correction/notification |

A conclusion may be **certain at the technical level while still unknown at the business level**. Do not let an unscoped `CONFIRMED` status mislead readers into thinking every layer has already been proven.

### 2.1. Three Types of Statements in an Incident Report

**Observation:** "Table `PUB-R1` has 8 rows for 6 source order IDs."

**Inference:** "Row multiplication by shipments is a plausible cause because only orders with 2 shipments are duplicated."

**Unverified claim:** "Customers were double-billed."

These categories should be clearly displayed in the report:

```text
CONFIRMED_FACT
SUPPORTED_HYPOTHESIS
UNKNOWN_NEEDS_EVIDENCE
REFUTED_HYPOTHESIS
APPROVED_DECISION
```

### 2.2. Verification Must Be Falsifiable

A hypothesis is valuable if it specifies how to test it:

> *If LEFT JOIN shipments caused revenue multiplication, the published row count per order must equal max(1, shipment row count) in the exact source snapshot and build; running the same source with the fixed order-grain transform must yield one row/order and a total of 70,000 cents.*

If the pattern does not match, or if duplicates already existed in raw orders before the join, the hypothesis must be revised. **A failure occurring right after a deploy does not by itself prove the deploy caused the failure**; the timeline is a clue that must be correlated with the code path.

## 3. Classifying Situations Before Calling Them Quality Incidents

### 3.1. Verified Incident vs. Valid Data Anomaly

A store running a major campaign has a genuine 40% revenue increase; if all order IDs/source receipts/amounts are accurate and reconciliation PASSES, the volume spike is simply an **explained anomaly**, not a DQ incident. Conversely, a published sum jumping 40% **while the source snapshot is fixed and the output contains duplicate order keys** is a verifiable violation.

### 3.2. Impact Categories

| Category | Example | Is the source data record wrong? |
| --- | --- | --- |
| **Confirmed source defect** | Producer sends negative amount violating contract | Yes, if contract is authoritative |
| **Confirmed transform defect** | 1:n join multiplies published amount | Not necessarily; raw source may be valid |
| **Data unavailability** | Manifest expects 100, received 60 | Unknown whether the 40 unarrived records are wrong |
| **Evaluation unready** | Reference snapshot not yet finalized | Unknown; do not turn into source FAIL |
| **Data correctness uncertainty** | Expected manifest/lineage unretrievable | Cannot declare PASS/FAIL without evidence |
| **Measurement/monitor defect** | Alert query counts attempts as records | Cannot infer source data is wrong |
| **Expected business shift** | Valid campaign increases volume | No |
| **Security/privacy incident** | Raw PII pushed into alert channel | Real issue, may require specialized process |

**Note:** An incident can span **multiple categories**: a transform bug produces bad data product output while the monitor also misses it because it only checks `COUNT(DISTINCT order_id)`.

### 3.3. Conditions for Calling a Result a Reliable PASS

A PASS rule must be evaluated within the defined scope, version, and reference/cutoff with evidence. If the job did not run, the reference is unavailable, or the source is incomplete, `NOT_EVALUATED`, `REFERENCE_NOT_READY`, or `INDETERMINATE` is more appropriate. **Never treat the absence of FAIL as proof that no incident occurred.**

## 4. Start with Source Contract and Grain

### 4.1. Every Table Has an Observation Unit

| Table / Set | Standard Grain | Appropriate Key |
| --- | --- | --- |
| Producer manifest | One expected order version in batch | `(batch_id,source_order_id,source_version)` |
| Raw orders | One order snapshot/version | `(batch_id,order_id,source_version)` |
| Shipments | One shipment belonging to an order | `(batch_id,shipment_id)` |
| Published order revenue | **One order per run** | `(run_id,order_id)` |
| Raw publishing attempts | One transform emission/attempt | `(run_id,emission_id)` |
| Incident finding | One violated rule/path/source key | `(incident_id,rule_id,source_key,scope)` |
| Consumer access | One audit event/query execution | `(access_event_id)` |
| Business decision | One downstream decision/transaction | Separate contract, do not infer solely from access |

**Wrong grain is the root of many miscalculated impacts.** There are 8 published rows, not 8 distinct orders; there are 7 shipment rows, yet revenue must not be summed 7 times. And a customer can have multiple orders: do not use order count as customer count without distincting by business identity.

### 4.2. The Source of Truth Must Be Authoritative

Before using `SUM(source.amount_cents)=70,000` as the benchmark, you must know:

1. Are source orders a **raw authoritative snapshot**, or have they already passed through a potentially faulty transform?
2. Does the manifest have **expected order IDs** independent of the published output?
3. Do the orders share the same **business status, currency, recognition period**, and scope as the target table?
4. Are there **returns, cancellations, partial captures, refunds, tax, or discounts** under the contract that change the expected sum?
5. Are the version/as-of points equivalent on both sides?

The fixture intentionally **eliminates these complexities** by choosing the same source snapshot, a single currency USD, a single amount field, and the business contract "one order once". In real life, you cannot blindly apply `SUM` when source and target revenue definitions differ.

### 4.3. Do Not Pick the Denominator from the Faulty Table

Wrong:

```sql
SELECT
    COUNT(DISTINCT order_id) AS expected_orders,
    COUNT(DISTINCT order_id) AS observed_orders
FROM published_order_revenue;
```

Both columns read from the **same table** so they always match; a source missing an entire partition might not show up anywhere. The right approach is to use the **producer manifest** and **raw authoritative capture** as the expected source, then reconcile the output by key.

## 5. Check Scope Over Time, Not Just a Single Snapshot

An incident report should minimally include:

```text
first_observed_bad_at       -> When first erroneous evidence was observed
last_known_good_as_of      -> Previously verified good snapshot/version
suspected_change_at        -> Build/config/manifest/reference change
source_event_window        -> Business period the data belongs to
raw_capture_cutoff         -> Cutoff up to which source data was used
transform_run_id           -> Processing run that produced bad output
published_at               -> When consumers could read it
first_confirmed_access_at  -> When a consumer was proven to have accessed it
incident_detected_at       -> When alert/triage opened the incident
containment_effective_at   -> When propagation channel was stopped
corrected_version_at       -> When corrected output got a new version
resolved_at                -> When impact/recovery was verified
```

### 5.1. Different Timestamps Do Not Substitute for Each Other

```text
source business day:      2026-12-09 UTC
manifest FINALIZED:       2026-12-10 00:50 UTC
transform deployed:       2026-12-10 01:00 UTC
PUB-R1 completed:         2026-12-10 01:15 UTC
consumer reads observed:  2026-12-10 01:30 and 01:42 UTC
DQ discrepancy detected:  2026-12-10 02:10 UTC
```

These timestamps are **illustrative fixtures**. A real incident needs reliable event sources and must distinguish `event_at`, `ingested_at`, `validated_at`, `published_at`, `observed_at`, timezone, and clock skew.

### 5.2. Temporal Blast Radius Is an Interval That Must Be Verified

Do not conclude "only the 09 batch was affected" simply because that was the first batch the monitor saw. Check:

- Did the **last known good run** before deploy satisfy the source rule/metric?
- Are all runs from deploy to containment completely logged and still retrievable?
- Did backfills/retries after containment run on the **faulty build**?
- Do downstream data products have slow snapshots/caches or materializations retaining the bad version?
- Did a customer order have different revisions in subsequent windows?

When the entire timeline has not yet been scanned, report **confirmed affected window** and **potential window requiring audit** separately. Never use the first/last available log timestamps as certain boundaries.

### 5.3. A Fixed Snapshot Does Not Erase the Historical Incident

If a faulty data product is replaced by a valid version at 04:00, the current discrepancy may drop to 0. However, report `PUB-R1` at 01:15 was wrong and consumers may have queried it; you must retain **exact run/version history**, never overwrite evidence and claim "the incident never happened".

## 6. Incident Confirmation: Minimum Evidence Checklist

| Step | What Must Be Proven | If Missing, Cannot Claim |
| --- | --- | --- |
| Source contract | Published grain 1 row/order and amount unit USD cents | Duplicate is a bug, not a business detail |
| Source manifest | Six expected IDs/versions finalized | Source capture is complete |
| Raw evidence | Source data has valid IDs/amount/version | Published total is wrong **compared to valid source** |
| Output evidence | Published rows and run/version for same period | Specific published scope is faulty |
| Reconciliation | Expected→actual and actual→expected, count/key/content | Missing/extra/duplicated rows |
| Numeric units | Currency/scale/tax/status have same semantics | True discrepancy is $280 |
| Rule/policy | Unique order and amount reconciliation are critical | Hard gate scope and BLOCK action |
| Timeline | Deployed build, source snapshot, publish/read events | When incident started/ended |
| Lineage | Which source/transform the data product depends on | Which downstream assets are at risk |
| Consumer evidence | Actual audit reads/exports/decisions | Who **actually used** bad data |

**Logical order:** Verify **the erroneous event** first, then find **why it went wrong**, and then prove **specific business consequences**. Triage can happen in parallel, but urgency must not collapse these propositions into an unsubstantiated conclusion.

## 7. Evidence Quality and Tiers

### 7.1. Direct, Indirect, and To-Be-Verified Evidence

| Type | Example | Conclusion Tier |
| --- | --- | --- |
| Authoritative source manifest | Finalized batch has exactly 6 order versions | Expected source in scope confirmed |
| Immutable raw capture + valid source digest | O-101 has amount 20,000 cents | Source data for this order verified |
| Published table version `PUB-R1` | O-101 appears in 2 rows | Duplicate output verified |
| Keyed & unit-matched Reconciliation SQL | Output total − source = 28,000 cents | Technical discrepancy quantified |
| Deployed SQL transform/version | Joins shipments at order grain | Plausible mechanism explaining row multiplication |
| Controlled reproduction | Same snapshot + faulty build reproduces; fixed build eliminates | Strong evidence for causal relationship |
| Query access log with run/version | Consumer A read `PUB-R1` at 01:30 | Access to faulty output confirmed |
| Ticket reporting "dashboard wrong" | User reports anomalous data | Supporting signal, does not prove numbers were used |
| No payment ledger evidence | No duplicate charge found | Payment impact **unverified**; cannot infer zero |

### 7.2. Minimum Provenance per Evidence Item

An evidence envelope should specify:

```json
{
  "incident_id": "INC-DQ-20261210-001",
  "assertion": "PUBLISHED_ORDER_GRAIN_NOT_UNIQUE",
  "data_product": "daily_revenue_usd",
  "batch_id": "ORDERS-20261209",
  "source_snapshot_ref": "restricted:raw/orders/20261209-v1",
  "source_manifest_ref": "restricted:manifest/orders/20261209-v1",
  "published_run_id": "PUB-R1",
  "published_build": "revenue-transform-v2",
  "rule_id": "DQ.REVENUE.ONE_ROW_PER_ORDER",
  "rule_version": "1.0.0",
  "evaluation_as_of": "2026-12-10T02:10:00Z",
  "metric_grain": "distinct_order_id_per_published_run",
  "expected_distinct_source_orders": 6,
  "published_row_count": 8,
  "published_distinct_orders": 6,
  "duplicated_order_groups": 2,
  "evidence_ref": "restricted:incidents/INC-DQ-20261210-001/order-grain",
  "verification_state": "DEMO_UNATTESTED"
}
```

This is a **simulated JSON** without an actual evidence file or signature. In production, you must record **owner/reviewer, collection timestamp, method, source-object versions, digest algorithms/representations, artifact integrity, retention, and access audit**. A self-generated SHA-256 proves neither authoritative source nor valid business contract.

### 7.3. "No Logs" May Mean Unmeasured, Not Unoccurred

Seeing no query audit for consumer B does not prove B did not read: caches, API proxies, or export paths might lack instrumentation. Distinguish:

```text
CONFIRMED_ACCESSED
NOT_OBSERVED_IN_AVAILABLE_LOGS
CONFIRMED_NOT_ACCESSED (requires authoritative full-coverage proof)
UNKNOWN_TELEMETRY_GAP
```

If access logging has gaps, the report must state those limits. **The number of confirmed accessed consumers is a lower bound** under reliable logs; the number of registered downstream consumers is **potential exposure**, not the number of people who made bad decisions.

### 7.4. A Reproduction Experiment Does Not Replace Checking the Deployed Build

Running a `LEFT JOIN` query and seeing 8 rows proves **this bug class can happen**, not that production actually ran that exact query. To promote `SUPPORTED_HYPOTHESIS` to `VERIFIED_CAUSE`, verify:

- Build/artifact digest of `PUB-R1`.
- Deployed SQL plan/query hash or Java transform code/config.
- Input source snapshot/version and shipment relations at runtime.
- Logs/checkpoints/attempts showing which stage caused row multiplication.
- With identical input, faulty build **reproduces** and fixed build **does not reproduce**, without changing the contract.

If artifacts are inaccessible due to expired retention, the conclusion should state **"consistent with join fan-out, root cause unverified"**, not absolute certainty.

## 8. The Six DATA_QUALITY Dimensions During Investigation

| Dimension | Incident Signal | Independent Evidence to Reconcile | Risk of Wrong Conclusion |
| --- | --- | --- | --- |
| **Completeness** | Missing source/partition/required rules | Producer manifest, durable capture, expected rule matrix | Using only received data as denominator |
| **Validity** | Wrong type, out-of-domain currency, schema violation | Parser/schema/rule versions, raw source tokens | Treating parser error as invalid business data |
| **Accuracy** | Amount differs from authoritative source, wrong mapping | Authoritative values, units, as-of/references | Comparing two non-equivalent revenue definitions |
| **Consistency** | Header total differs from detail/ledger | Reconciliation at same grain and scope | Join fan-out skews total and gets blamed on source |
| **Uniqueness** | Same order published multiple times | Business/entity/source keys, retry attempts, group count | Treating shipment rows as order duplicates |
| **Timeliness** | Late source, stale publish, missing period | Event/ingest/validate/publish timestamps, deadline | Using `NOW()` instead of cutoff, erasing historical breaches |

### 8.1. One Defect Can Cause Multiple Symptoms

In the fixture, **join fan-out** is primarily a **uniqueness breach at the published order grain**, while simultaneously creating an **accuracy/reconciliation breach** on reported revenue. It can also cause a **consistency mismatch** between mart and ledger. Do not count these three dimensions as **three independent root causes** when all stem from the same mechanism.

### 8.2. Zero Observed FAILs May Be Due to Unobserved Failures

Suppose source has 100 orders and the evaluator only receives 60. There may be 0 known FAILs, yet you cannot claim all 40 missing orders are valid. Similarly, if you only check `COUNT(DISTINCT order_id)=6`, duplicate emissions can still slip through. Track:

```text
source_identity_coverage
required_rule_pair_coverage
actual_emission_multiplicity
conclusive_verdict_coverage
business_metric_fidelity
evidence_verification_coverage
```

### 8.3. Source Incident or Pipeline Defect?

Raw orders may be completely valid while the transformation outputs wrong results. In that case, **do not alter source amounts** to match output; fix the transform and publish a correction. If the source genuinely wrote two conflicting order versions, a different snapshot/version/merge rule is needed. **Root-cause location determines the remediation owner.**

## 9. Multi-Layered Business Impact Assessment

### 9.1. Direct Data Impact

**Measured** group from the fixture:

| Level | Metric | Value | Accurate Meaning |
| --- | --- | --- | --- |
| Output rows | Extra published rows | 2 | 2 rows exceed the one-row/order contract |
| Entity | Affected distinct orders | 2 | O-101, O-104 were multiplied |
| Customer identity | Distinct customers of affected orders | 2 | C-02, C-05 in fixture |
| Numeric | Source amount | 70,000 USD cents | $700.00 |
| Numeric | Published sum | 98,000 USD cents | $980.00 |
| Numeric | Overstated report | 28,000 USD cents | $280.00 |
| Relative | Report overstatement | 40% | Relative to source total |
| Scope | Batch/run | 1 confirmed batch/run | Other runs not yet proven |

**Two customers on faulty orders** does not mean two **transactions were actually double-charged**. **Extra rows** does not equal duplicate source orders, and `+40%` is the relative deviation **of the reported sum**, not profit growth.

### 9.2. Potentially Propagating Impact

The data product may be used for:

- Financial dashboards.
- Revenue forecasting.
- Incentive/commission reporting.
- Settlement controls.
- Audit reports or downstream exports.

These are **potential impact paths** if consumers read the faulty run/version. State an **actual business consequence** only after checking traceable consumer executions and output/decision artifacts, such as a report exported and distributed with wrong figures.

### 9.3. Blast Radius Diagram

```mermaid
flowchart LR
    A["Authoritative order snapshot (6 IDs)"] --> B["Revenue transform build v2"]
    C["Shipments, 1:N to orders"] --> B
    B --> D["PUB-R1: order revenue (8 rows)"]
    D --> E["Finance dashboard: registered dependency"]
    D --> F["Forecast feature: registered dependency"]
    D --> G["Settlement reconciliation: registered dependency"]
    D --> H["Audit export: registered dependency"]
    E --> I["Business decisions: verify actual usage"]
    F --> I
    G --> I
    H --> I
```

**Static lineage** tells you E/F/G/H **have a dependency**; **runtime access logs** tell you which ones **read** within the window. Do not turn four downstream nodes into "four realized business impacts" without usage evidence.

### 9.4. Different Impact Layers

| Layer | What to Record | Concludable from SQL Fixture? |
| --- | --- | --- |
| **Data correctness** | Duplicate keys, metric delta, source/run | Yes |
| **Data availability** | Blocked/unpublished or still open? | Only if publication state exists |
| **Data exposure** | Which data products/consumers have read paths | Partially from lineage/access fixture |
| **Actual consumption** | Consumer/job/query accessed faulty version | Only if audit logs are reliable |
| **Actual decision impact** | Report approved, decision executed | No, needs downstream evidence |
| **Financial/customer harm** | Wrongly disbursed/charged, real customer affected | No, needs settlement/payment/customer records |
| **Regulatory/compliance** | Reporting duties, data subjects, deadlines | No, needs real policy and legal review |
| **Trust/reputation** | Feedback, service disruption, complaints | No, needs real evidence |

### 9.5. Percentages Can Be Mathematically True Yet Misleading

```text
28,000 / 70,000 = 40%  -> published amount overstated vs source
2 / 6         = 33.33% -> distinct orders directly duplicated
2 / 8         = 25%    -> extra rows as fraction of published rows
```

These three ratios measure **different denominators and natures**. Do not use `25% published rows extra` to say "25% of customers were harmed". If source total=0, the relative amount delta is **undefined**; do not arbitrarily display 100% or ∞ without policy.

## 10. Severity and Triage Prioritization Decisions

### 10.1. Severity Is Not Based Solely on Dollar Amount

A $280 metric discrepancy in a demo dataset may be less severe than a single record with a wrong settlement date causing regulatory breach, or more severe if the dataset directly drives automated transactions. Assess by:

- **Business criticality:** Is the table exploratory only, or an input to payment decisions?
- **Confirmed versus potential impact:** Has anyone used the bad version yet, or made decisions?
- **Scope/blast radius:** How many orders, customers, partitions, tenants, products, consumers?
- **Recency/duration:** Since when has it been wrong, how many releases, and what backups/caches?
- **Reversibility:** Are replay, rollback, retraction, and immutable source available?
- **Confidence:** How far are incident and cause proven; does monitoring have blind spots?
- **Data sensitivity:** Are there privacy, legal, contractual, or unauthorized access aspects?
- **Deadline:** Are consumer reports/settlements about to close?

### 10.2. Illustrative Priority Matrix

| Level | Example Conditions | Handling |
| --- | --- | --- |
| **Critical** | Bad data drove real money/settlement or breached critical time-bound obligations | Block propagation path, escalate per incident plan, engage business owner |
| **High** | Critical data product confirmed wrong, with downstream reads or tight deadline | Containment, rapid RCA, and affected-consumer notice |
| **Medium** | Defect isolated in unpublished snapshot, fixable with verification | Block publish, remediate per plan |
| **Low/informational** | Unconfirmed anomaly, no contract breach, or impact under observation | Triage, monitor, and tune monitor if needed |

**Do not assign Critical just because a table contains currency**; conversely, do not downgrade to Low just because the dollar figure is small when the product holds **critical legal/financial controls**. Severity is determined by an authoritative owner under actual policy.

### 10.3. Release Gate Is Separate from Severity Level

A Medium severity incident can still **BLOCK final publish** if the violation hits a mandatory gate. Conversely, a High severity anomaly from a volume spike may require investigation without the source being invalid. `Alert severity`, `confirmed DQ violation`, and `release decision` are distinct axes.

## 11. PostgreSQL: Modeling Source Evidence and Published Output

The SQL snippets below are **synthetic PostgreSQL fixtures**, executed in the presented order inside a sandbox database. Do not run directly on real production tables. References like `restricted:...` are illustrative strings; the word "finalized" in INSERT **is not a real producer signature or attestation**.

### 11.1. Manifest Locking Source Scope

```sql
CREATE TABLE dq_rca_source_manifests (
    batch_id              TEXT PRIMARY KEY,
    source_day            DATE NOT NULL,
    manifest_version      TEXT NOT NULL,
    manifest_state        TEXT NOT NULL
        CHECK (manifest_state IN (
            'DRAFT','FINALIZED','REVOKED'
        )),
    declared_order_n      INTEGER NOT NULL
        CHECK (declared_order_n >= 0),
    finalized_at          TIMESTAMPTZ,
    source_manifest_ref   TEXT NOT NULL
);

CREATE TABLE dq_rca_expected_orders (
    batch_id            TEXT NOT NULL
        REFERENCES dq_rca_source_manifests(batch_id),
    order_id            TEXT NOT NULL,
    source_version_id   TEXT NOT NULL,
    expected_ref        TEXT NOT NULL,
    PRIMARY KEY (
        batch_id, order_id, source_version_id
    )
);
```

**Why store both `declared_order_n` and the expected ID list?** A matching count alone misses the case where **order A is missing while order B is added**; you need key-set reconciliation. However, if both are generated by a faulty source, both can still be wrong simultaneously—in a real system, verify authority, snapshot version, and integrity of the producer manifest.

### 11.2. Raw Orders and Shipments at Two Different Grains

```sql
CREATE TABLE dq_rca_raw_orders (
    batch_id          TEXT NOT NULL,
    order_id          TEXT NOT NULL,
    source_version_id TEXT NOT NULL,
    customer_id       TEXT NOT NULL,
    currency          TEXT NOT NULL,
    amount_cents      BIGINT NOT NULL,
    raw_evidence_ref  TEXT NOT NULL,
    PRIMARY KEY (
        batch_id,order_id,source_version_id
    ),
    CHECK (currency = 'USD'),
    CHECK (amount_cents >= 0)
);

CREATE TABLE dq_rca_shipments (
    batch_id          TEXT NOT NULL,
    shipment_id       TEXT NOT NULL,
    order_id          TEXT NOT NULL,
    source_version_id TEXT NOT NULL,
    PRIMARY KEY (batch_id,shipment_id),
    FOREIGN KEY (
        batch_id,order_id,source_version_id
    ) REFERENCES dq_rca_raw_orders(
        batch_id,order_id,source_version_id
    )
);
```

In the fixture, shipment is a **child of order version**, yet shipment count can be 0 or many. **There is no functional dependency `order_id → shipment_id`** if an order has two shipments; a 1:n join therefore **does not preserve order grain**.

### 11.3. Published Run and Auditable Published Table

```sql
CREATE TABLE dq_rca_publish_runs (
    run_id              TEXT PRIMARY KEY,
    batch_id            TEXT NOT NULL
        REFERENCES dq_rca_source_manifests(batch_id),
    transform_build     TEXT NOT NULL,
    mapping_rule_version TEXT NOT NULL,
    source_snapshot_ref TEXT NOT NULL,
    evaluation_as_of    TIMESTAMPTZ NOT NULL,
    published_at        TIMESTAMPTZ NOT NULL,
    run_state           TEXT NOT NULL
        CHECK (run_state IN (
            'STAGED','PUBLISHED','WITHHELD','RETRACTED'
        ))
);

CREATE TABLE dq_rca_published_rows (
    published_row_id  TEXT PRIMARY KEY,
    run_id            TEXT NOT NULL
        REFERENCES dq_rca_publish_runs(run_id),
    order_id          TEXT NOT NULL,
    source_version_id TEXT NOT NULL,
    customer_id       TEXT NOT NULL,
    currency          TEXT NOT NULL,
    amount_cents      BIGINT NOT NULL,
    shipment_id       TEXT,
    source_evidence_ref TEXT NOT NULL
);
```

**We intentionally omit `UNIQUE(run_id,order_id)`** on the illustrative `dq_rca_published_rows` table so we can **observe the duplicate emissions from the faulty build**. In production, you need a staging/attempt ledger and a final sink enforcing **one-row-per-order unique key + compare-on-conflict**; faulty output should not reach consumers just to count duplicates.

### 11.4. Adding Consumer Mapping / Runtime Read Tables

```sql
CREATE TABLE dq_rca_registered_consumers (
    data_product_id TEXT NOT NULL,
    consumer_id     TEXT NOT NULL,
    dependency_type TEXT NOT NULL,
    owner_role      TEXT NOT NULL,
    PRIMARY KEY (data_product_id,consumer_id)
);

CREATE TABLE dq_rca_access_events (
    access_event_id   TEXT PRIMARY KEY,
    data_product_id   TEXT NOT NULL,
    consumer_id       TEXT NOT NULL,
    run_id            TEXT NOT NULL
        REFERENCES dq_rca_publish_runs(run_id),
    accessed_at       TIMESTAMPTZ NOT NULL,
    access_type       TEXT NOT NULL,
    audit_evidence_ref TEXT NOT NULL
);
```

In production, query access logging requires coverage review: caches, async exports, job chains, and external copies might not be logged at a single point. The tables above separate **registered dependency** from **observed access event**; do not claim records in the access log represent every downstream decision.

## 12. PostgreSQL: Seeding Source Data and a Run with Discrepancy

### 12.1. Six Expected Order IDs in the Producer Manifest

```sql
INSERT INTO dq_rca_source_manifests (
    batch_id,source_day,manifest_version,
    manifest_state,declared_order_n,
    finalized_at,source_manifest_ref
) VALUES (
    'ORDERS-20261209',DATE '2026-12-09',
    'producer-orders-v1','FINALIZED',6,
    TIMESTAMPTZ '2026-12-10 00:50:00+00',
    'restricted:manifest/orders/20261209-v1'
);

INSERT INTO dq_rca_expected_orders (
    batch_id,order_id,source_version_id,expected_ref
) VALUES
('ORDERS-20261209','O-100','V1',
 'restricted:expected/orders/O-100/V1'),
('ORDERS-20261209','O-101','V1',
 'restricted:expected/orders/O-101/V1'),
('ORDERS-20261209','O-102','V1',
 'restricted:expected/orders/O-102/V1'),
('ORDERS-20261209','O-103','V1',
 'restricted:expected/orders/O-103/V1'),
('ORDERS-20261209','O-104','V1',
 'restricted:expected/orders/O-104/V1'),
('ORDERS-20261209','O-105','V1',
 'restricted:expected/orders/O-105/V1');
```

### 12.2. Raw Orders with All Six IDs and Single Currency

```sql
INSERT INTO dq_rca_raw_orders (
    batch_id,order_id,source_version_id,
    customer_id,currency,amount_cents,
    raw_evidence_ref
) VALUES
('ORDERS-20261209','O-100','V1',
 'C-01','USD',10000,'restricted:raw/O-100/V1'),
('ORDERS-20261209','O-101','V1',
 'C-02','USD',20000,'restricted:raw/O-101/V1'),
('ORDERS-20261209','O-102','V1',
 'C-03','USD',15000,'restricted:raw/O-102/V1'),
('ORDERS-20261209','O-103','V1',
 'C-04','USD',5000,'restricted:raw/O-103/V1'),
('ORDERS-20261209','O-104','V1',
 'C-05','USD',8000,'restricted:raw/O-104/V1'),
('ORDERS-20261209','O-105','V1',
 'C-06','USD',12000,'restricted:raw/O-105/V1');
```

The source has exactly one row per `(batch,order,version)` **by the fixture's PK**. Real systems must also verify raw ingestion before deduplication—if the pipeline drops duplicate source rows before this table, a PK alone does not prove the producer never sent duplicate events.

### 12.3. Shipments: Two Orders Have Two Children

```sql
INSERT INTO dq_rca_shipments (
    batch_id,shipment_id,order_id,source_version_id
) VALUES
('ORDERS-20261209','S-100-A','O-100','V1'),
('ORDERS-20261209','S-101-A','O-101','V1'),
('ORDERS-20261209','S-101-B','O-101','V1'),
('ORDERS-20261209','S-102-A','O-102','V1'),
('ORDERS-20261209','S-104-A','O-104','V1'),
('ORDERS-20261209','S-104-B','O-104','V1'),
('ORDERS-20261209','S-105-A','O-105','V1');
```

O-103 **has no shipment**. It must still be counted as **one order** in the revenue mart; hence the sample transform uses `LEFT JOIN` instead of `INNER JOIN`, yet **`LEFT JOIN` does not prevent row multiplication** for orders with multiple shipments.

### 12.4. Run PUB-R1 with the New Build

```sql
INSERT INTO dq_rca_publish_runs (
    run_id,batch_id,transform_build,mapping_rule_version,
    source_snapshot_ref,evaluation_as_of,
    published_at,run_state
) VALUES (
    'PUB-R1','ORDERS-20261209',
    'revenue-transform-v2','revenue-map-v2',
    'restricted:raw/orders/20261209-v1',
    TIMESTAMPTZ '2026-12-10 01:10:00+00',
    TIMESTAMPTZ '2026-12-10 01:15:00+00',
    'PUBLISHED'
);
```

### 12.5. Intentionally Creating Output Multiplied by Shipments

```sql
-- Intentional ANTI-PATTERN for teaching RCA.
-- Do not use as a production publishing transform.
INSERT INTO dq_rca_published_rows (
    published_row_id,run_id,order_id,source_version_id,
    customer_id,currency,amount_cents,
    shipment_id,source_evidence_ref
)
SELECT
    'PUB-R1-' || o.order_id || '-'
        || COALESCE(s.shipment_id,'NO-SHIPMENT'),
    'PUB-R1',o.order_id,o.source_version_id,
    o.customer_id,o.currency,o.amount_cents,
    s.shipment_id,o.raw_evidence_ref
FROM dq_rca_raw_orders AS o
LEFT JOIN dq_rca_shipments AS s
  ON s.batch_id=o.batch_id
 AND s.order_id=o.order_id
 AND s.source_version_id=o.source_version_id
WHERE o.batch_id='ORDERS-20261209';
```

**Expected:** 8 rows. This simulates how the defect occurs; in a real system, you must prove the **deployed code of the faulty run** had equivalent logic, rather than picking any query that produces the same symptom and declaring a definitive root cause.

### 12.6. Consumer Dependencies and Observed Accesses

```sql
INSERT INTO dq_rca_registered_consumers (
    data_product_id,consumer_id,dependency_type,owner_role
) VALUES
('daily_revenue_usd','FINANCE_DASHBOARD',
 'DASHBOARD','finance_analytics_owner'),
('daily_revenue_usd','FORECAST_FEATURES',
 'FEATURE_PIPELINE','ml_forecast_owner'),
('daily_revenue_usd','SETTLEMENT_CONTROL',
 'CONTROL_REPORT','finance_control_owner'),
('daily_revenue_usd','AUDIT_EXPORT',
 'EXPORT_JOB','audit_data_owner');

INSERT INTO dq_rca_access_events (
    access_event_id,data_product_id,consumer_id,
    run_id,accessed_at,access_type,audit_evidence_ref
) VALUES
('AC-001','daily_revenue_usd','FINANCE_DASHBOARD',
 'PUB-R1',TIMESTAMPTZ '2026-12-10 01:30:00+00',
 'DATA_PRODUCT_READ','restricted:access/PUB-R1/AC-001'),
('AC-002','daily_revenue_usd','FORECAST_FEATURES',
 'PUB-R1',TIMESTAMPTZ '2026-12-10 01:42:00+00',
 'DATA_PRODUCT_READ','restricted:access/PUB-R1/AC-002');
```

**Conditional conclusion:** Assuming audit events are genuine and untampered, **2 consumer services are proven to have read the faulty run**; **4 registered consumers** have dependency edges. Do not conclude the **remaining 2 consumers definitely did not read**, nor is it proven yet that finance/forecast published wrong reports or made affected decisions.

## 13. PostgreSQL: Verifying Source Completeness Before Blaming Transform

### 13.1. Manifest Inventory and Raw Capture Match IDs/Versions

```sql
SELECT
    m.batch_id,
    m.manifest_state,
    m.declared_order_n,
    COUNT(e.order_id) AS listed_expected_order_n
FROM dq_rca_source_manifests AS m
LEFT JOIN dq_rca_expected_orders AS e
  ON e.batch_id=m.batch_id
WHERE m.batch_id='ORDERS-20261209'
GROUP BY
    m.batch_id,m.manifest_state,
    m.declared_order_n;
```

**Expected:** manifest `FINALIZED`, declared 6, listed 6. This is a **consistency check within the fixture**, not real producer signature/source verification.

### 13.2. Expected→Raw: Finding Missing Source Orders

```sql
SELECT
    e.order_id,e.source_version_id,
    e.expected_ref
FROM dq_rca_expected_orders AS e
LEFT JOIN dq_rca_raw_orders AS o
  ON o.batch_id=e.batch_id
 AND o.order_id=e.order_id
 AND o.source_version_id=e.source_version_id
WHERE e.batch_id='ORDERS-20261209'
  AND o.order_id IS NULL
ORDER BY e.order_id;
```

**Expected:** 0 rows, meaning all 6 expected IDs/versions exist in the raw fixture. If any are missing, you cannot conclude "the transform dropped an order" just because the output lacks it; check the source→ingest boundary first.

### 13.3. Raw→Expected: Finding Orders Outside the Manifest

```sql
SELECT
    o.order_id,o.source_version_id,
    o.raw_evidence_ref
FROM dq_rca_raw_orders AS o
LEFT JOIN dq_rca_expected_orders AS e
  ON e.batch_id=o.batch_id
 AND e.order_id=o.order_id
 AND e.source_version_id=o.source_version_id
WHERE o.batch_id='ORDERS-20261209'
  AND e.order_id IS NULL
ORDER BY o.order_id;
```

**Expected:** 0 rows. An "extra" source ID does not offset a missing expected ID; both discrepancies must be reported **by key set**, not merely count difference.

### 13.4. Distinguishing Valid Source from Sufficiently Verified Source

In the fixture, `raw_orders` has a PK, USD currency, and non-negative amount. However, **PK and CHECK constraints do not prove accuracy**: the source could still hold an incorrect non-negative amount in cents. You must reconcile against **authoritative source/evidence** and business definitions (net/gross, refunds, order status). The lesson assumes source values are accurately reviewed **only within the scope of the example**.

## 14. PostgreSQL: Confirming Discrepancy at Published Grain

### 14.1. Counting Published Rows, Distinct Orders, and Duplicate Groups

```sql
SELECT
    p.run_id,
    COUNT(*) AS published_row_n,
    COUNT(DISTINCT (
        p.order_id,p.source_version_id
    )) AS distinct_order_version_n,
    COUNT(*) - COUNT(DISTINCT (
        p.order_id,p.source_version_id
    )) AS extra_row_n,
    SUM(p.amount_cents)::numeric
        AS published_amount_cents
FROM dq_rca_published_rows AS p
WHERE p.run_id='PUB-R1'
GROUP BY p.run_id;
```

**Expected:** `published_row_n=8`, `distinct_order_version_n=6`, `extra_row_n=2`, `published_amount_cents=98000`.

**Note:** In real data, extra rows might belong to different source versions or currency scopes; subtracting total counts must be accompanied by **proper scope filtering** and a **complete uniqueness key**, avoiding `COUNT(DISTINCT order_id)` without version/tenant if required.

### 14.2. Identifying the Two Multiplied Source Order Keys

```sql
SELECT
    p.order_id,p.source_version_id,
    COUNT(*) AS published_row_n,
    SUM(p.amount_cents)::numeric
        AS summed_published_cents,
    ARRAY_AGG(
        COALESCE(p.shipment_id,'NO-SHIPMENT')
        ORDER BY p.published_row_id
    ) AS shipment_ids,
    ARRAY_AGG(
        p.published_row_id ORDER BY p.published_row_id
    ) AS published_row_ids
FROM dq_rca_published_rows AS p
WHERE p.run_id='PUB-R1'
GROUP BY p.order_id,p.source_version_id
HAVING COUNT(*) > 1
ORDER BY p.order_id;
```

**Expected:**

| Order/version | Published rows | Published amount cents | Shipment IDs |
| --- | ---: | ---: | --- |
| O-101/V1 | 2 | 40,000 | S-101-A, S-101-B |
| O-104/V1 | 2 | 16,000 | S-104-A, S-104-B |

**2 duplicate groups** equals **2 extra rows** in the fixture only because each group happens to have 2 rows. If one group had 4 rows, that would be **1 duplicate group but 3 extra rows**; metric definitions must be explicit.

### 14.3. Reconciling Monetary Totals by Matching Currency/Source

```sql
WITH expected_amount AS (
    SELECT
        currency,
        COUNT(*) AS source_order_n,
        SUM(amount_cents)::numeric AS source_cents
    FROM dq_rca_raw_orders
    WHERE batch_id='ORDERS-20261209'
    GROUP BY currency
),
published_amount AS (
    SELECT
        currency,
        COUNT(*) AS published_row_n,
        SUM(amount_cents)::numeric AS published_cents
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
    GROUP BY currency
)
SELECT
    COALESCE(s.currency,p.currency) AS currency,
    s.source_order_n,
    p.published_row_n,
    s.source_cents,
    p.published_cents,
    p.published_cents - s.source_cents
        AS overstatement_cents,
    ROUND(
        100 * (p.published_cents-s.source_cents)
        / NULLIF(s.source_cents,0),2
    ) AS relative_delta_pct
FROM expected_amount AS s
FULL OUTER JOIN published_amount AS p
  ON p.currency=s.currency;
```

**Expected:** USD, source orders 6, published rows 8, source 70,000 cents, published 98,000 cents, **+28,000 cents**, `relative_delta_pct=40.00`.

**Never add multiple currencies directly into a single number.** If source/target contain USD, EUR, VND, group by currency and matching business accounting policy; convert only with an **approved FX rate/reference version** if business genuinely needs conversion. `amount_cents` in the fixture is always USD cents, so no conversion is involved.

### 14.4. Per-Order Reconciliation, Not Just 70k vs. 98k Totals

```sql
WITH published_by_order AS (
    SELECT
        run_id,order_id,source_version_id,
        COUNT(*) AS published_row_n,
        SUM(amount_cents)::numeric AS published_cents,
        COUNT(DISTINCT currency)
            AS currency_variant_n,
        COUNT(DISTINCT customer_id)
            AS customer_variant_n,
        MIN(currency) AS actual_currency,
        MIN(customer_id) AS actual_customer_id
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
    GROUP BY run_id,order_id,source_version_id
)
SELECT
    e.order_id,e.source_version_id,
    s.amount_cents AS expected_cents,
    p.published_row_n,
    p.published_cents,
    p.published_cents-s.amount_cents
        AS excess_cents,
    CASE
        WHEN s.order_id IS NULL
            THEN 'EXPECTED_SOURCE_NOT_CAPTURED'
        WHEN p.order_id IS NULL
            THEN 'MISSING_PUBLISHED_ORDER'
        WHEN p.published_row_n > 1
            THEN 'DUPLICATE_PUBLISHED_ORDER'
        WHEN p.currency_variant_n <> 1
          OR p.actual_currency IS DISTINCT FROM
             s.currency
            THEN 'CURRENCY_MISMATCH'
        WHEN p.customer_variant_n <> 1
          OR p.actual_customer_id IS DISTINCT FROM
             s.customer_id
            THEN 'CUSTOMER_ID_MISMATCH'
        WHEN p.published_cents
             IS DISTINCT FROM s.amount_cents
            THEN 'AMOUNT_MISMATCH'
        ELSE 'MATCH_METADATA_ONLY'
    END AS audit_state
FROM dq_rca_expected_orders AS e
LEFT JOIN dq_rca_raw_orders AS s
  ON s.batch_id=e.batch_id
 AND s.order_id=e.order_id
 AND s.source_version_id=e.source_version_id
LEFT JOIN published_by_order AS p
  ON p.order_id=e.order_id
 AND p.source_version_id=e.source_version_id
 AND p.run_id='PUB-R1'
WHERE e.batch_id='ORDERS-20261209'
ORDER BY e.order_id;
```

**Expected:** `O-101`, `O-104` show `DUPLICATE_PUBLISHED_ORDER`, others show `MATCH_METADATA_ONLY`. The MATCH labels compare **simulated metadata content**, not raw byte integrity or source authority.

**Watch out for an audit pitfall:** In this `CASE`, duplicate takes priority over amount mismatch, so `audit_state` states only **one primary reason** even though an order can have **multiple findings**. In production, store **all rule violations** by separate rule code—do not drop the amount discrepancy just because uniqueness FAILED.

### 14.5. Actual→Expected: Did an Unexpected Order Appear?

```sql
SELECT
    p.published_row_id,p.order_id,
    p.source_version_id,p.amount_cents
FROM dq_rca_published_rows AS p
JOIN dq_rca_publish_runs AS r
  ON r.run_id=p.run_id
LEFT JOIN dq_rca_expected_orders AS e
  ON e.batch_id=r.batch_id
 AND e.order_id=p.order_id
 AND e.source_version_id=p.source_version_id
WHERE p.run_id='PUB-R1'
  AND e.order_id IS NULL
ORDER BY p.order_id,p.published_row_id;
```

**Expected:** 0 rows. This is the **reverse anti-join**: if target has O-999 not in the source manifest, it must not silently offset a missing O-100. Distinguish **unexpected record, duplicate record, missing record**, and **value mismatch**.

## 15. PostgreSQL: Computing Discrepancy and Entity/Customer Scope

### 15.1. How Many Cents Is Each Order Off?

```sql
WITH target_order AS (
    SELECT
        run_id,order_id,source_version_id,
        COUNT(*) AS target_rows,
        SUM(amount_cents)::numeric AS target_cents
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
    GROUP BY run_id,order_id,source_version_id
)
SELECT
    s.order_id,s.customer_id,s.currency,
    s.amount_cents AS source_cents,
    t.target_rows,t.target_cents,
    t.target_cents-s.amount_cents
        AS excess_cents
FROM dq_rca_raw_orders AS s
JOIN target_order AS t
  ON t.order_id=s.order_id
 AND t.source_version_id=s.source_version_id
WHERE s.batch_id='ORDERS-20261209'
  AND (
      t.target_rows<>1 OR
      t.target_cents IS DISTINCT FROM s.amount_cents
  )
ORDER BY s.order_id;
```

**Expected:**

| Order | Customer | Source cents | Target rows | Target cents | Excess cents |
| --- | --- | ---: | ---: | ---: | ---: |
| O-101 | C-02 | 20,000 | 2 | 40,000 | **20,000** |
| O-104 | C-05 | 8,000 | 2 | 16,000 | **8,000** |

**Total confirmed overstatement:** 28,000 cents in the **published metric**. An order count mismatch can exist even when excess amount equals 0 (e.g., `amount=0`), so do not look only for `target_cents<>source_cents`.

### 15.2. Counting Entities, Customers, and Groups Correctly

```sql
WITH duplicate_order_keys AS (
    SELECT
        p.order_id,p.source_version_id
    FROM dq_rca_published_rows AS p
    WHERE p.run_id='PUB-R1'
    GROUP BY p.order_id,p.source_version_id
    HAVING COUNT(*)>1
)
SELECT
    COUNT(*) AS affected_order_keys,
    COUNT(DISTINCT s.customer_id)
        AS distinct_customer_ids_on_affected_orders
FROM duplicate_order_keys AS d
JOIN dq_rca_raw_orders AS s
  ON s.batch_id='ORDERS-20261209'
 AND s.order_id=d.order_id
 AND s.source_version_id=d.source_version_id;
```

**Expected:** `affected_order_keys=2`, `distinct_customer_ids=2`. **This is not the number of wrongly charged customers**; it is merely the two customer IDs linked to orders with faulty published records. If one customer had two duplicated orders, `affected_order_keys` would be 2 while `distinct_customer_ids` would be 1.

### 15.3. Keeping Different-Grain Metrics Side by Side

An incident finding can record:

```text
duplicate_group_count      = 2
extra_published_row_count  = 2
affected_distinct_orders   = 2
affected_distinct_customers= 2
overstated_amount_cents    = 28000
currency                   = USD
affected_run_count         = 1 (confirmed within fixture)
```

Do not add `2+2+2+2` into "8 errors": the same two orders can generate multiple **metrics** simultaneously without implying eight independent business incidents.

### 15.4. Monetary Values Require the Correct Baseline

If a dashboard reads `SUM(amount_cents)` from published rows, it may show $980. If it uses `SUM(DISTINCT amount_cents)`, it can fail differently (two valid orders with identical amounts get collapsed). **Do not "fix" via `SUM(DISTINCT amount_cents)` or `SELECT DISTINCT order_id,amount_cents` without proving the right grain**. The proper fix is producing one valid order-level row with key/uniqueness/evidence and amount policy.

## 16. PostgreSQL: Testing the Join Fan-Out Hypothesis

### 16.1. Counting Shipments per Order and Rows Under LEFT JOIN

```sql
SELECT
    o.order_id,
    COUNT(s.shipment_id) AS actual_shipments_n,
    COUNT(*) AS left_join_rows_n,
    o.amount_cents,
    COUNT(*) * o.amount_cents
        AS amount_if_summed_after_join_cents
FROM dq_rca_raw_orders AS o
LEFT JOIN dq_rca_shipments AS s
  ON s.batch_id=o.batch_id
 AND s.order_id=o.order_id
 AND s.source_version_id=o.source_version_id
WHERE o.batch_id='ORDERS-20261209'
GROUP BY o.order_id,o.amount_cents
ORDER BY o.order_id;
```

**Expected:**

| Order | Actual shipments | LEFT JOIN rows | Amount if summed after join (cents) |
| --- | ---: | ---: | ---: |
| O-100 | 1 | 1 | 10,000 |
| O-101 | **2** | **2** | **40,000** |
| O-102 | 1 | 1 | 15,000 |
| O-103 | 0 | **1** | 5,000 |
| O-104 | **2** | **2** | **16,000** |
| O-105 | 1 | 1 | 12,000 |

Total **LEFT JOIN rows=8** and summed expression amount=**98,000 cents**. This is a **mechanism reproduction**, not by itself proof that production actually ran that exact SQL.

### 16.2. Comparing Predicted Fan-Out with Published Outcome by Order

```sql
WITH predicted AS (
    SELECT
        o.order_id,o.source_version_id,
        COUNT(*) AS predicted_join_rows_n
    FROM dq_rca_raw_orders AS o
    LEFT JOIN dq_rca_shipments AS s
      ON s.batch_id=o.batch_id
     AND s.order_id=o.order_id
     AND s.source_version_id=o.source_version_id
    WHERE o.batch_id='ORDERS-20261209'
    GROUP BY o.order_id,o.source_version_id
),
observed AS (
    SELECT
        order_id,source_version_id,
        COUNT(*) AS published_rows_n
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
    GROUP BY order_id,source_version_id
)
SELECT
    p.order_id,
    p.predicted_join_rows_n,
    o.published_rows_n,
    p.predicted_join_rows_n=o.published_rows_n
        AS counts_match
FROM predicted AS p
LEFT JOIN observed AS o
  ON o.order_id=p.order_id
 AND o.source_version_id=p.source_version_id
ORDER BY p.order_id;
```

**Expected:** six rows with `counts_match=true`. This is **evidence consistent with the hypothesis**, but you must still verify **deployed build/code lineage, run trace, and controlled comparison** before calling the root cause proven. Another mechanism could coincidentally yield the same multiplicity.

### 16.3. Fixing at the Right Grain

If the data product needs **one row per order** and shipment count is supplementary info, **aggregate shipments first before joining**:

```sql
WITH shipments_by_order AS (
    SELECT
        batch_id,order_id,source_version_id,
        COUNT(*) AS shipment_count
    FROM dq_rca_shipments
    GROUP BY batch_id,order_id,source_version_id
),
corrected_order_grain AS (
    SELECT
        o.order_id,o.source_version_id,
        o.customer_id,o.currency,o.amount_cents,
        COALESCE(s.shipment_count,0) AS shipment_count
    FROM dq_rca_raw_orders AS o
    LEFT JOIN shipments_by_order AS s
      ON s.batch_id=o.batch_id
     AND s.order_id=o.order_id
     AND s.source_version_id=o.source_version_id
    WHERE o.batch_id='ORDERS-20261209'
)
SELECT
    COUNT(*) AS order_rows_n,
    COUNT(DISTINCT (
        order_id,source_version_id
    )) AS distinct_order_keys_n,
    SUM(amount_cents)::numeric
        AS corrected_total_cents
FROM corrected_order_grain;
```

**Expected:** `order_rows_n=6`, `distinct_order_keys_n=6`, `corrected_total_cents=70000`. In production, the fix must execute on an **authorized replayable raw snapshot**, record the new build/rule version, and verify all fields, currencies, statuses/references; **never** overwrite `PUB-R1` directly and destroy history/figures that may have been accessed.

### 16.4. Post-Fix Anti-Fan-Out Test

```sql
-- Illustrative assertion at order grain:
-- Returns 0 rows if no order key is emitted multiple times.
WITH candidate AS (
    SELECT o.order_id,o.source_version_id
    FROM dq_rca_raw_orders AS o
    LEFT JOIN (
        SELECT
            batch_id,order_id,source_version_id,
            COUNT(*) AS shipment_count
        FROM dq_rca_shipments
        GROUP BY batch_id,order_id,source_version_id
    ) AS s
      ON s.batch_id=o.batch_id
     AND s.order_id=o.order_id
     AND s.source_version_id=o.source_version_id
    WHERE o.batch_id='ORDERS-20261209'
)
SELECT
    order_id,source_version_id,
    COUNT(*) AS rows_n
FROM candidate
GROUP BY order_id,source_version_id
HAVING COUNT(*) <> 1;
```

**Expected:** 0 rows. If you only run the assertion on the fixed build without retaining a **negative fixture of the faulty build**, you might not know whether the test is sensitive enough to catch a 1:n defect. You need a mutation test with two shipments on one order to ensure the query/assertion FAILS on the bad version.

### 16.5. Do Not Stop at Counts: Check Amounts and Fields

Even if the new candidate returns 6 rows/6 distinct orders, O-101 could lose 10,000 cents while O-104 gains 10,000 cents; **the total would still be 70,000**. Therefore, you must check **per-key amount fidelity, currency/customer/status/version, and source mapping**, not only batch totals.

## 17. PostgreSQL: Measuring Consumer Exposure Without Exaggeration

### 17.1. Registered Consumers vs. Confirmed Access Events

```sql
WITH registered AS (
    SELECT COUNT(*) AS registered_consumer_n
    FROM dq_rca_registered_consumers
    WHERE data_product_id='daily_revenue_usd'
),
accessed AS (
    SELECT
        COUNT(DISTINCT consumer_id)
            AS observed_consumer_n,
        COUNT(*) AS observed_access_event_n
    FROM dq_rca_access_events
    WHERE data_product_id='daily_revenue_usd'
      AND run_id='PUB-R1'
)
SELECT
    r.registered_consumer_n,
    a.observed_consumer_n,
    a.observed_access_event_n,
    r.registered_consumer_n-a.observed_consumer_n
        AS registered_not_observed_in_fixture
FROM registered AS r
CROSS JOIN accessed AS a;
```

**Expected:** 4 registered, **2 observed accessed**, 2 audit events, **2 registered not observed**. The last column **must not be named `confirmed_unaffected_n`**: missing events in the log system could stem from incomplete monitor coverage.

### 17.2. Consumer Table with Confirmation Levels

```sql
SELECT
    c.consumer_id,c.dependency_type,c.owner_role,
    MIN(a.accessed_at) AS first_observed_access_at,
    COUNT(a.access_event_id) AS access_event_n,
    CASE
        WHEN COUNT(a.access_event_id)>0
            THEN 'CONFIRMED_ACCESSED_PUB_R1'
        ELSE 'REGISTERED_DEPENDENCY_ACCESS_UNVERIFIED'
    END AS exposure_state
FROM dq_rca_registered_consumers AS c
LEFT JOIN dq_rca_access_events AS a
  ON a.data_product_id=c.data_product_id
 AND a.consumer_id=c.consumer_id
 AND a.run_id='PUB-R1'
WHERE c.data_product_id='daily_revenue_usd'
GROUP BY
    c.consumer_id,c.dependency_type,c.owner_role
ORDER BY c.consumer_id;
```

**Expected:**

| Consumer | Exposure state | Interpretation |
| --- | --- | --- |
| FINANCE_DASHBOARD | CONFIRMED_ACCESSED_PUB_R1 | Has audit event at 01:30 |
| FORECAST_FEATURES | CONFIRMED_ACCESSED_PUB_R1 | Has audit event at 01:42 |
| SETTLEMENT_CONTROL | REGISTERED_DEPENDENCY_ACCESS_UNVERIFIED | Has dependency edge, no access evidence in fixture |
| AUDIT_EXPORT | REGISTERED_DEPENDENCY_ACCESS_UNVERIFIED | Has dependency edge, no access evidence in fixture |

**The table row order above is illustrative**; the SQL query sorts by consumer ID. In a real incident, inspect query results/cache materializations, downstream logic, last refreshed version, and whether consumers **actually read/summed affected rows**, not just endpoint access.

### 17.3. Reading Bad Data Does Not Automatically Mean a Bad Decision

Escalating chain of evidence:

```text
Registered dependency:
  FINANCE_DASHBOARD can read daily_revenue_usd

Runtime access:
  FINANCE_DASHBOARD read PUB-R1 at 01:30

Output consumption:
  specific dashboard widget rendered $980

Communication:
  a PDF/export containing $980 was sent

Business decision:
  a finance action explicitly used that figure

Realized consequence:
  a ledger/payment/settlement event was affected
```

Only layers with **actual evidence** are marked `CONFIRMED`. Remaining layers stay **POTENTIAL/UNKNOWN**. Do not assume an SQL access automatically means a user saw it, acted on it, or made a payment.

### 17.4. Counting Affected People Is Not Counting Query Executions

One dashboard service account may act on behalf of 1 or 100 readers, while one consumer service may cache and serve data to multiple dashboards. `COUNT(DISTINCT consumer_id)=2` represents **two service identities with audit access**, not two end users, two overcharged customers, or two business decisions.

## 18. Verifying the Causal Chain and Examining Alternative Hypotheses

### 18.1. Hypothesis Table Requiring Falsification Tests

| Hypothesis | Supporting Signal | Falsification Test | Fixture Conclusion |
| --- | --- | --- | --- |
| H1: Raw source orders duplicated | Published has duplicates | Check manifest/raw unique source versions/attempts | No raw duplicates seen in fixture |
| H2: Shipments join multiplies rows | Only orders with 2 shipments duplicated | Compare predicted join rows against published and deployed code | Observed pattern matches; deployed code needs verification |
| H3: Sink retry wrote multiple times | Extra target rows exist | Check attempt/checkpoint and same-row fingerprints | Insufficient production attempt evidence |
| H4: Source amount is wrong | Published total differs from authoritative ledger | Compare raw source vs. producer/finance source-of-truth | Fixture assumes raw verified |
| H5: Currency conversion wrong | Amount scales by FX rate | Check currencies/scales/reference versions | Does not fit single-USD-cents fixture |
| H6: Report SQL double-counts | Physical table may be right, dashboard query wrong | Check target rows and consumer query logic | Target already has 8 physical rows |
| H7: Deployment changed mapping | Bug started after new build | Check last good/new build config and reproducibility | Timeline clue only until code is checked |
| H8: Source backfill/correction mixed versions | Multiple versions in published | Check source order version per row | Fixture uses V1 only |

### 18.2. 5 Whys Without Blaming Individuals

Example of a chain **requiring verification**, not a production conclusion:

```text
Why 1: Why published revenue is $980, not $700?
  Because two order amounts appear twice in PUB-R1.

Why 2: Why those two orders appear twice?
  Because each has two shipments in the join output.

Why 3: Why was shipment-grain output written to order-grain target?
  Because transform did not preaggregate shipment data
  or enforce one-row-per-order sink uniqueness.

Why 4: Why was the mistake not blocked?
  Hypothesis: release tests checked overall source row count
  or successful execution, but lacked cardinality invariant
  and per-key source-to-target reconciliation.

Why 5: Why was the control absent?
  Unknown until reviewing requirements, ownership,
  test coverage, change approval and monitoring decisions.
```

**5 Whys does not require exactly five linear causes.** There can be multiple causal branches: grain design, test coverage, release policy, retry idempotency, metadata lineage. "Careless developer" is never a sufficient answer without proving mechanisms and preventive conditions.

### 18.3. Cause–Symptom–Impact Diagram

```mermaid
flowchart TD
    A["Source orders: 6 unique keys, $700"] --> C["LEFT JOIN shipments (1:N)"]
    B["Shipments: O-101/O-104 have 2"] --> C
    C --> D["Join rows: 8, amount repeated"]
    D --> E["Published order-grain rows: 8, $980"]
    E --> F["Uniqueness and accuracy checks FAIL"]
    E --> G["Analytical consumers may read bad run"]
    G --> H["Actual reports/decisions? Need evidence"]
    F --> I["Containment + corrected version"]
```

A diagram with causal arrows **does not replace execution evidence**. Every node needs an attached artifact/source/version; while still a hypothesis, label the confidence tier—never use a diagram to "legitimize" unverified claims.

## 19. Java 17+: Source–Published Reconciliation and Per-Entity Impact Measurement

The following pure **JDK 17+** example constructs the same fixture independently, **without** connecting to a database or payment system. Goals:

1. Keep **producer manifest source keys** and source order table separate from published rows.
2. Detect **expected source missing/extra**.
3. Retain all published rows per **logical order key**; do not use `Map<OrderKey,PublishedRow>` which drops duplicates.
4. Compare **occurrence counts**, **amount/currency/customer fidelity** per key, **total USD cents**, and **distinct affected customer IDs**.
5. Count **registered consumers** and **consumer identities with observed access events**, without equating access to business decisions or payments.
6. Produce a **technical incident confirmation** and keep the root-cause claim at **consistent with mechanism, deployed build verification pending**, suitable for reporting.

### 19.1. Complete Java Code

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class RootCauseImpactAuditDemo {
    record OrderKey(
        String orderId,
        String sourceVersionId
    ) {}

    record SourceOrder(
        OrderKey key,
        String customerId,
        String currency,
        long amountCents,
        String rawEvidenceRef
    ) {}

    record Shipment(
        String shipmentId,
        OrderKey orderKey
    ) {}

    record PublishedRow(
        String publishedRowId,
        String runId,
        OrderKey orderKey,
        String customerId,
        String currency,
        long amountCents,
        String shipmentId,
        String sourceEvidenceRef
    ) {}

    record ConsumerAccess(
        String consumerId,
        String runId,
        Instant accessedAt,
        String accessEvidenceRef
    ) {}

    record OrderFinding(
        OrderKey key,
        String reasonCode,
        int publishedRows,
        long expectedAmountCents,
        long publishedAmountCents
    ) {}

    record ImpactSummary(
        int expectedOrderKeys,
        int capturedOrderKeys,
        int publishedRows,
        int distinctPublishedOrderKeys,
        int duplicateOrderGroups,
        int extraPublishedRows,
        int missingPublishedOrders,
        int unexpectedPublishedKeys,
        int contentMismatchOrderKeys,
        int distinctAffectedOrders,
        int distinctAffectedCustomers,
        long sourceAmountCents,
        long publishedAmountCents,
        long publishedOverstatementCents,
        int registeredConsumerServices,
        int observedConsumerServices,
        List<OrderFinding> findings,
        String technicalConclusion
    ) {
        ImpactSummary {
            findings = List.copyOf(findings);
        }
    }

    static OrderKey k(String orderId) {
        return new OrderKey(orderId, "V1");
    }

    static List<SourceOrder> rawFixture() {
        return List.of(
            new SourceOrder(
                k("O-100"),"C-01","USD",10000,
                "restricted:raw/O-100/V1"
            ),
            new SourceOrder(
                k("O-101"),"C-02","USD",20000,
                "restricted:raw/O-101/V1"
            ),
            new SourceOrder(
                k("O-102"),"C-03","USD",15000,
                "restricted:raw/O-102/V1"
            ),
            new SourceOrder(
                k("O-103"),"C-04","USD",5000,
                "restricted:raw/O-103/V1"
            ),
            new SourceOrder(
                k("O-104"),"C-05","USD",8000,
                "restricted:raw/O-104/V1"
            ),
            new SourceOrder(
                k("O-105"),"C-06","USD",12000,
                "restricted:raw/O-105/V1"
            )
        );
    }

    static List<Shipment> shipmentFixture() {
        return List.of(
            new Shipment("S-100-A",k("O-100")),
            new Shipment("S-101-A",k("O-101")),
            new Shipment("S-101-B",k("O-101")),
            new Shipment("S-102-A",k("O-102")),
            new Shipment("S-104-A",k("O-104")),
            new Shipment("S-104-B",k("O-104")),
            new Shipment("S-105-A",k("O-105"))
        );
    }

    static Set<OrderKey> approvedManifestKeys() {
        // Test fixture, not a real producer-attested manifest.
        return Set.of(
            k("O-100"),k("O-101"),k("O-102"),
            k("O-103"),k("O-104"),k("O-105")
        );
    }

    static List<PublishedRow> faultyJoinFixture(
        List<SourceOrder> sources,
        List<Shipment> shipments
    ) {
        Map<OrderKey,List<Shipment>> shipmentsByOrder =
            new HashMap<>();
        for (Shipment s : shipments) {
            shipmentsByOrder.computeIfAbsent(
                s.orderKey(), ignored -> new ArrayList<>()
            ).add(s);
        }

        List<PublishedRow> output = new ArrayList<>();
        for (SourceOrder s : sources) {
            List<Shipment> children =
                shipmentsByOrder.getOrDefault(
                    s.key(),List.of()
                );
            if (children.isEmpty()) {
                // LEFT JOIN placeholder row (no shipment).
                output.add(new PublishedRow(
                    "PUB-R1-" + s.key().orderId()
                        + "-NO-SHIPMENT",
                    "PUB-R1",s.key(),s.customerId(),
                    s.currency(),s.amountCents(),null,
                    s.rawEvidenceRef()
                ));
            } else {
                // BUG intentionally mirrors 1:N flattening.
                for (Shipment child : children) {
                    output.add(new PublishedRow(
                        "PUB-R1-" + s.key().orderId()
                            + "-" + child.shipmentId(),
                        "PUB-R1",s.key(),s.customerId(),
                        s.currency(),s.amountCents(),
                        child.shipmentId(),
                        s.rawEvidenceRef()
                    ));
                }
            }
        }
        return List.copyOf(output);
    }

    static long checkedCentsTotalSources(
        List<SourceOrder> sources
    ) {
        long total = 0;
        for (SourceOrder s : sources) {
            if (!"USD".equals(s.currency())
                    || s.amountCents() < 0) {
                throw new IllegalArgumentException(
                    "Fixture only supports USD cents >= 0"
                );
            }
            total = Math.addExact(total,s.amountCents());
        }
        return total;
    }

    static long checkedCentsTotalPublished(
        List<PublishedRow> published
    ) {
        long total = 0;
        for (PublishedRow p : published) {
            if (!"USD".equals(p.currency())
                    || p.amountCents() < 0) {
                throw new IllegalArgumentException(
                    "Incompatible amount unit/currency"
                );
            }
            total = Math.addExact(total,p.amountCents());
        }
        return total;
    }

    static ImpactSummary audit(
        Set<OrderKey> expectedManifestKeys,
        List<SourceOrder> sourceOrders,
        List<PublishedRow> publishedRows,
        Set<String> registeredConsumers,
        List<ConsumerAccess> accessEvents
    ) {
        Objects.requireNonNull(expectedManifestKeys);
        Objects.requireNonNull(sourceOrders);
        Objects.requireNonNull(publishedRows);
        Objects.requireNonNull(registeredConsumers);
        Objects.requireNonNull(accessEvents);

        Map<OrderKey,SourceOrder> sourceByKey =
            new HashMap<>();
        for (SourceOrder s : sourceOrders) {
            if (s == null || s.key() == null
                    || sourceByKey.putIfAbsent(
                        s.key(),s
                    ) != null) {
                throw new IllegalStateException(
                    "Invalid or duplicate raw source key"
                );
            }
        }

        // Source manifest check comes before business totals.
        Set<OrderKey> sourceKeys =
            sourceByKey.keySet();
        if (!expectedManifestKeys.equals(sourceKeys)) {
            throw new IllegalStateException(
                "SOURCE_MANIFEST_AND_CAPTURE_MISMATCH"
            );
        }

        Map<OrderKey,List<PublishedRow>> publishedByKey =
            new HashMap<>();
        Set<String> publishedIds = new HashSet<>();
        for (PublishedRow p : publishedRows) {
            if (p == null || p.orderKey() == null
                    || !"PUB-R1".equals(p.runId())
                    || p.publishedRowId() == null
                    || !publishedIds.add(
                        p.publishedRowId()
                    )) {
                throw new IllegalStateException(
                    "Invalid/duplicated emission identity"
                );
            }
            publishedByKey.computeIfAbsent(
                p.orderKey(), ignored -> new ArrayList<>()
            ).add(p);
        }

        int missing = 0;
        int unexpected = 0;
        int duplicatedKeys = 0;
        int extraRows = 0;
        int mismatchedContentKeys = 0;
        Set<OrderKey> affectedKeys = new HashSet<>();
        Set<String> affectedCustomers = new HashSet<>();
        List<OrderFinding> findings = new ArrayList<>();

        for (Map.Entry<OrderKey,List<PublishedRow>> entry
                : publishedByKey.entrySet()) {
            if (!expectedManifestKeys.contains(
                    entry.getKey())) {
                unexpected++;
            }
            if (entry.getValue().size() > 1) {
                duplicatedKeys++;
                extraRows += entry.getValue().size()-1;
            }
        }

        for (SourceOrder s : sourceOrders) {
            List<PublishedRow> actual =
                publishedByKey.getOrDefault(
                    s.key(),List.of()
                );
            if (actual.isEmpty()) {
                missing++;
                affectedKeys.add(s.key());
                affectedCustomers.add(s.customerId());
                findings.add(new OrderFinding(
                    s.key(),"MISSING_PUBLISHED_ORDER",
                    0,s.amountCents(),0
                ));
                continue;
            }

            long perKeyPublished = 0;
            boolean fieldMismatch = false;
            for (PublishedRow p : actual) {
                perKeyPublished = Math.addExact(
                    perKeyPublished,p.amountCents()
                );
                if (!Objects.equals(
                        p.customerId(),s.customerId()
                    )
                    || !Objects.equals(
                        p.currency(),s.currency()
                    )
                    || p.amountCents()!=s.amountCents()
                    || !Objects.equals(
                        p.sourceEvidenceRef(),
                        s.rawEvidenceRef()
                    )) {
                    fieldMismatch = true;
                }
            }
            if (fieldMismatch) {
                mismatchedContentKeys++;
                affectedKeys.add(s.key());
                affectedCustomers.add(s.customerId());
                findings.add(new OrderFinding(
                    s.key(),"CONTENT_OR_PROVENANCE_MISMATCH",
                    actual.size(),s.amountCents(),
                    perKeyPublished
                ));
            }
            if (actual.size() > 1) {
                affectedKeys.add(s.key());
                affectedCustomers.add(s.customerId());
                findings.add(new OrderFinding(
                    s.key(),"DUPLICATE_PUBLISHED_ORDER",
                    actual.size(),s.amountCents(),
                    perKeyPublished
                ));
            }
            if (perKeyPublished != s.amountCents()) {
                affectedKeys.add(s.key());
                affectedCustomers.add(s.customerId());
                findings.add(new OrderFinding(
                    s.key(),"ORDER_AMOUNT_RECONCILIATION_FAILED",
                    actual.size(),s.amountCents(),
                    perKeyPublished
                ));
            }
        }

        int observedConsumerCount;
        {
            Set<String> observed = new HashSet<>();
            for (ConsumerAccess event : accessEvents) {
                if ("PUB-R1".equals(event.runId())) {
                    observed.add(event.consumerId());
                }
            }
            observedConsumerCount = observed.size();
        }

        long sourceCents =
            checkedCentsTotalSources(sourceOrders);
        long targetCents =
            checkedCentsTotalPublished(publishedRows);
        long excess = Math.subtractExact(
            targetCents,sourceCents
        );

        findings.sort(
            Comparator.comparing(
                (OrderFinding f) -> f.key().orderId()
            ).thenComparing(OrderFinding::reasonCode)
        );
        String technicalConclusion =
            (missing > 0 || unexpected > 0
                || duplicatedKeys > 0
                || mismatchedContentKeys > 0
                || excess != 0)
                ? "CONFIRMED_TECHNICAL_DATA_QUALITY_INCIDENT"
                : "NO_DETECTED_FIXTURE_CONTRACT_VIOLATION";

        return new ImpactSummary(
            expectedManifestKeys.size(),
            sourceOrders.size(),
            publishedRows.size(),
            publishedByKey.size(),
            duplicatedKeys,extraRows,missing,unexpected,
            mismatchedContentKeys,
            affectedKeys.size(),affectedCustomers.size(),
            sourceCents,targetCents,excess,
            registeredConsumers.size(),
            observedConsumerCount,
            findings,technicalConclusion
        );
    }

    static String usd(long cents) {
        return "USD "
            + BigDecimal.valueOf(cents,2)
                .toPlainString();
    }

    public static void main(String[] args) {
        List<SourceOrder> sources = rawFixture();
        List<Shipment> shipments = shipmentFixture();
        List<PublishedRow> published =
            faultyJoinFixture(sources,shipments);

        Set<String> registered = Set.of(
            "FINANCE_DASHBOARD",
            "FORECAST_FEATURES",
            "SETTLEMENT_CONTROL",
            "AUDIT_EXPORT"
        );
        List<ConsumerAccess> accesses = List.of(
            new ConsumerAccess(
                "FINANCE_DASHBOARD","PUB-R1",
                Instant.parse("2026-12-10T01:30:00Z"),
                "restricted:access/PUB-R1/AC-001"
            ),
            new ConsumerAccess(
                "FORECAST_FEATURES","PUB-R1",
                Instant.parse("2026-12-10T01:42:00Z"),
                "restricted:access/PUB-R1/AC-002"
            )
        );

        ImpactSummary impact = audit(
            approvedManifestKeys(),
            sources,published,registered,accesses
        );

        // Lesson assertion, not a production attestation.
        if (impact.expectedOrderKeys()!=6
                || impact.capturedOrderKeys()!=6
                || impact.publishedRows()!=8
                || impact.distinctPublishedOrderKeys()!=6
                || impact.duplicateOrderGroups()!=2
                || impact.extraPublishedRows()!=2
                || impact.missingPublishedOrders()!=0
                || impact.unexpectedPublishedKeys()!=0
                || impact.contentMismatchOrderKeys()!=0
                || impact.distinctAffectedOrders()!=2
                || impact.distinctAffectedCustomers()!=2
                || impact.sourceAmountCents()!=70000
                || impact.publishedAmountCents()!=98000
                || impact.publishedOverstatementCents()!=28000
                || impact.registeredConsumerServices()!=4
                || impact.observedConsumerServices()!=2) {
            throw new AssertionError(
                "Fixture audit did not match expected metrics"
            );
        }

        System.out.println(
            impact.technicalConclusion()
        );
        System.out.printf(
            "expected=%d source=%d publishedRows=%d "
            + "distinctPublished=%d duplicateGroups=%d "
            + "extraRows=%d affectedOrders=%d customers=%d%n",
            impact.expectedOrderKeys(),
            impact.capturedOrderKeys(),
            impact.publishedRows(),
            impact.distinctPublishedOrderKeys(),
            impact.duplicateOrderGroups(),
            impact.extraPublishedRows(),
            impact.distinctAffectedOrders(),
            impact.distinctAffectedCustomers()
        );
        System.out.println(
            "source=" + usd(impact.sourceAmountCents())
                + " published="
                + usd(impact.publishedAmountCents())
                + " overstatement="
                + usd(impact.publishedOverstatementCents())
        );
        System.out.printf(
            "registeredConsumers=%d observedAccessServices=%d%n",
            impact.registeredConsumerServices(),
            impact.observedConsumerServices()
        );
        impact.findings().forEach(System.out::println);
    }
}
```

### 19.2. Expected Output

```text
CONFIRMED_TECHNICAL_DATA_QUALITY_INCIDENT
expected=6 source=6 publishedRows=8 distinctPublished=6 duplicateGroups=2 extraRows=2 affectedOrders=2 customers=2
source=USD 700.00 published=USD 980.00 overstatement=USD 280.00
registeredConsumers=4 observedAccessServices=2

OrderFinding:
  O-101/V1 DUPLICATE_PUBLISHED_ORDER
  O-101/V1 ORDER_AMOUNT_RECONCILIATION_FAILED
  O-104/V1 DUPLICATE_PUBLISHED_ORDER
  O-104/V1 ORDER_AMOUNT_RECONCILIATION_FAILED
```

One order has **two findings** (uniqueness and amount), yet only **one affected order**; four total findings do not mean four orders. The code uses `Set<OrderKey>` to count impacted distinct orders, and `Set<String>` of customer IDs for the number of associated customer identities.

### 19.3. Why Use `long` and `Math.addExact` for USD Cents?

USD cents values must be computed in **integer units**, never using binary floating point for revenue sources. `Math.addExact` and `Math.subtractExact` throw on `long` overflow; if real totals can exceed `long`, use `BigInteger` or `BigDecimal`/database NUMERIC per contract. `BigDecimal.valueOf(cents,2)` in `usd` only **formats for display**, leaving the underlying data semantics unchanged.

### 19.4. Limitations of the Example

- **Hardcoded source manifest:** Java does not verify producer signatures, raw digests, or source authority. `approvedManifestKeys` is a simulated name, without real approval.
- **Published rows generated by intentionally buggy code:** Reproduces the join fan-out mechanism, yet does not prove the production build has the bug until checking deployed artifact/trace.
- **No transaction/outbox:** Data runs in RAM, without checking durable storage state or real side effects.
- **Consumer audit is just two hand-crafted events:** Does not prove reports/decisions/transactions were impacted; real access logs need verification and may be incomplete.
- **Supports only a single batch/version/USD currency:** Production must handle multiple tenants, currencies, revisions, discounts/refunds, and authoritative cutoffs.
- **Does not validate real order schema/reference/business status:** Those checks belong to other parts of the contract/data quality suite.
- **Demo content fidelity only compares a few fields and ref text:** Needs full field-level comparison, representation/digest, and real lineage verification.
- **One source order can yield multiple findings:** Never substitute findings count for impacted order count.
- **Code does not auto-open incidents or publish corrections:** Containment/approval decisions belong to the data product owner.

## 20. SQL Precheck: From Error Detection to Data Hold Gate

### 20.1. Aggregating Hard Gates from Independent Reconciliations

```sql
WITH expected_scope AS (
    SELECT COUNT(*) AS expected_order_n
    FROM dq_rca_expected_orders
    WHERE batch_id='ORDERS-20261209'
),
missing_raw AS (
    SELECT COUNT(*) AS missing_source_n
    FROM dq_rca_expected_orders AS e
    LEFT JOIN dq_rca_raw_orders AS o
      ON o.batch_id=e.batch_id
     AND o.order_id=e.order_id
     AND o.source_version_id=e.source_version_id
    WHERE e.batch_id='ORDERS-20261209'
      AND o.order_id IS NULL
),
missing_published AS (
    SELECT COUNT(*) AS missing_published_order_n
    FROM dq_rca_expected_orders AS e
    LEFT JOIN (
        SELECT DISTINCT
            r.batch_id,p.order_id,p.source_version_id
        FROM dq_rca_publish_runs AS r
        JOIN dq_rca_published_rows AS p
          ON p.run_id=r.run_id
        WHERE p.run_id='PUB-R1'
    ) AS p
      ON p.batch_id=e.batch_id
     AND p.order_id=e.order_id
     AND p.source_version_id=e.source_version_id
    WHERE e.batch_id='ORDERS-20261209'
      AND p.order_id IS NULL
),
duplication AS (
    SELECT
        COUNT(*) AS duplicated_order_group_n,
        COALESCE(
            SUM(extra_rows),0
        ) AS extra_published_row_n
    FROM (
        SELECT
            COUNT(*)-1 AS extra_rows
        FROM dq_rca_published_rows
        WHERE run_id='PUB-R1'
        GROUP BY order_id,source_version_id
        HAVING COUNT(*)>1
    ) AS d
),
source_amount AS (
    SELECT SUM(amount_cents)::numeric AS source_cents
    FROM dq_rca_raw_orders
    WHERE batch_id='ORDERS-20261209'
),
published_amount AS (
    SELECT SUM(amount_cents)::numeric AS published_cents
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
)
SELECT
    r.run_id,m.manifest_state,
    e.expected_order_n,
    s.missing_source_n,
    x.missing_published_order_n,
    d.duplicated_order_group_n,
    d.extra_published_row_n,
    sa.source_cents,pa.published_cents,
    pa.published_cents-sa.source_cents
        AS reported_amount_delta_cents,
    CASE
        WHEN d.duplicated_order_group_n>0
            THEN 'BLOCKED_CONFIRMED_UNIQUENESS_BREACH'
        WHEN m.manifest_state<>'FINALIZED'
          OR e.expected_order_n<>m.declared_order_n
          OR s.missing_source_n>0
            THEN 'INDETERMINATE_SOURCE_CONTEXT'
        WHEN x.missing_published_order_n>0
            THEN 'BLOCKED_MISSING_PUBLISHED_ORDER'
        WHEN pa.published_cents
             IS DISTINCT FROM sa.source_cents
            THEN 'BLOCKED_AMOUNT_RECONCILIATION'
        ELSE 'PRECHECK_CLEAR_MORE_GATES_REQUIRED'
    END AS quality_precheck
FROM dq_rca_publish_runs AS r
JOIN dq_rca_source_manifests AS m
  ON m.batch_id=r.batch_id
CROSS JOIN expected_scope AS e
CROSS JOIN missing_raw AS s
CROSS JOIN missing_published AS x
CROSS JOIN duplication AS d
CROSS JOIN source_amount AS sa
CROSS JOIN published_amount AS pa
WHERE r.run_id='PUB-R1';
```

**Expected:** `expected_order_n=6`, `missing_source_n=0`, `missing_published_order_n=0`, `duplicated_order_group_n=2`, `extra_published_row_n=2`, `reported_amount_delta_cents=28000`, and `quality_precheck=BLOCKED_CONFIRMED_UNIQUENESS_BREACH`.

**Mandatory limitation:** This is **not** a complete release gate. The query does not yet check all source unexpected IDs, currency/record fidelity, evidence digests, expected rule manifests, dataset/window rules, or approvals; therefore the clean branch only returns `PRECHECK_CLEAR_MORE_GATES_REQUIRED`, **not `FINAL_PUBLISH_ALLOWED`**. In a real system, if the source manifest is untrusted, do not interpret `reported_amount_delta` as business truth even while output duplication can still be verified.

### 20.2. Hard Gate and Severity Alerts Are Different

```text
severity:
  priority for incident response (business impact and risk)

quality_gate:
  whether data product meets mandatory invariants

publication_decision:
  whether approved authority can release this version
```

A duplicate order in an exploratory analytics data product may get a different severity than in a settlement-critical mart. Yet if the contract mandates **one row/order**, both must **block uncaveated FINAL publication** once the violation is confirmed.

## 21. Response Procedure: Confirm, Contain, Recover

### Step 1 — State a Concise, Evidence-Based Incident Scope

Example:

> **Confirmed** that published batch `ORDERS-20261209` in run `PUB-R1` has 2 duplicated order keys; reported USD revenue total increased from $700 to $980 against the same raw snapshot. **Unverified** whether any payment transactions, settlement obligations, or business decisions were impacted. Recommended blocking the failing publication version and inspecting runtime consumer accesses.

Never say "$280 was lost" or "2 customers were double-charged" without corresponding evidence.

### Step 2 — Preserve Evidence Before Remediation

- Freeze/save source refs of manifest, raw snapshot, shipments, deployed build, and `PUB-R1` outputs per retention/access permissions.
- Save query text/version, run config, source/reference as-of, timestamps, query results, evidence artifact refs, and executor identity.
- Confirm data product publication state, downstream caches/exports, and consumer access logs.
- Record current check state: expected keys, duplicates, amounts, unknown windows, evidence integrity.
- **Do not directly edit the faulty table and lose evidence** or delete logs to make metrics green.

If PII/secrets are present, evidence refs must be access-restricted; broad alerts/chats must not contain raw payloads.

### Step 3 — Contain Propagation

Depending on policy/architecture:

1. **Block new publications** from transform v2 if recurrence is proven possible.
2. **Temporarily hide/flag version `PUB-R1`** in catalog/consumer interfaces per authority, without pretending the bad data never existed.
3. If a **last-known-good** version exists for the same business scope, evaluate using it while waiting for the fix and explicitly note **staleness**.
4. Identify which consumers accessed or depend on it, prioritizing notifications by risk level.
5. For data driving settlement, hold/isolate downstream jobs per approved playbook; do not arbitrarily reverse transactions or delete ledgers.

**Containment is a systemic and business decision**, not merely running `DELETE WHERE run_id='PUB-R1'` in production.

### Step 4 — Investigate the Causal Chain and Alternative Hypotheses

Inspect:

```text
manifest/raw source uniqueness
raw to staging transformation
join cardinality and SQL plan
worker emission/attempt ledger
materialized sink key constraints
deployed SQL/Java build and config change
amount/currency/reference mapping
publication snapshot lineage
consumer queries and caches
```

If duplicates appeared **before the join**, the cause differs; if staging only had 6 rows while sink had 8, investigate retry/sink. You need **evidence of the first divergent boundary** to avoid fixing the wrong layer.

### Step 5 — Controlled Remediation

For confirmed join fan-out, fixes may include:

- Preaggregating shipments by order before joining, or keeping shipments in a separate table.
- Enforcing unique keys at the **final order-grain sink** with compare-on-conflict.
- Checking source→target **record identities + amounts** and the source manifest.
- Adding regression fixtures for **0, 1, 2+ shipments**, duplicate source deliveries, and identical amounts across multiple orders.
- Testing query plans/row multiplicity and gating CI on the required rule `ONE_ROW_PER_ORDER`.

**Do not simply use `DISTINCT` to "deduplicate"** when the target might hold the same order key with different amounts/currencies/source versions; preserve conflict evidence and choose a deterministic/fidelity-correct outcome per policy.

### Step 6 — Produce a Corrected Version Without Overwriting History

Proper flow:

```text
PUB-R1 (published, confirmed bad)
  -> incident INC-DQ-20261210-001
  -> repaired transform build v3 / reviewed rules
  -> controlled replay same approved raw snapshot
  -> PUB-R2 (staged, compare-on-key and totals)
  -> approved quality/evidence gates
  -> publish corrected version with supersedes PUB-R1
  -> notify affected consumers, invalidate/recompute caches
  -> retain R1 evidence under retention policy
```

If business rules or source corrections changed between R1 and R2, **explicitly note the differences**; do not compare totals across different-period snapshots and claim "bug fixed" without distinguishing valid data changes.

### Step 7 — Verify Recovery and Post-Check

Recovery **is not merely the target SQL now returning six rows**. Verify:

1. Six expected order versions → six target logical keys, exactly one row per key.
2. Per-order currency/customer/amount/source lineage match.
3. Corrected USD cents sum=70,000, without mixing currencies/versions.
4. Critical DQ rules/gates/evidence complete.
5. Affected consumers know **R1 is invalid**, receive R2, and have clear instructions.
6. Caches, downstream materializations, and exports/decisions evaluated: which are fixed, which are pending.
7. Historical SLO/incident timeline remains intact; first/last bad windows reviewed.
8. Root cause and preventive tests have owners and due dates—never close an incident simply because a dashboard turned green.

## 22. Technical and Business Communication Templates

### 22.1. Technical Summary Upon Confirmation

```text
Incident ID: INC-DQ-20261210-001
Product: daily_revenue_usd
Affected batch/run: ORDERS-20261209 / PUB-R1
Observed contract violation:
  2 duplicate order keys, 2 extra published rows
  source total USD 700.00
  published total USD 980.00
  reported overstatement USD 280.00 (40%)
Authoritative scope:
  manifest listed six source IDs, all six captured in fixture
Root cause:
  suspected one-to-many shipment join; deployed-build
  verification pending
Containment:
  final publication of affected run should be blocked/
  marked invalid per release owner
Downstream:
  four registered dependencies, two observed access
  service identities in available fixture logs
Unknowns:
  reports/decisions using incorrect value and actual
  monetary/customer impact not verified
Next evidence:
  deployed query artifact, access/consumer outputs,
  corrected run comparison, full affected-window sweep
```

### 22.2. Business Messaging Must State Confidence Level

> An analytical revenue dataset for 2026-12-09 has been confirmed to contain two duplicated orders, inflating the reported total in that version by **$280** above source data. We are currently reviewing the scope of reports or systems that consumed this dataset version; **there is currently no evidence concluding that customers were double-charged or that cash loss occurred**. The faulty dataset version should be marked ineligible for final decision-making and will be replaced by a reconciled version upon approval.

This is an **illustrative script**, not an actual sent notice. In real products, owners must confirm scope, internal disclosure permissions, customer handling, and legal obligations per policy.

### 22.3. Avoid Two Unhelpful Communication Styles

**Over-optimistic:** "Fixed, all data is correct" when only SQL was changed without checking consumers/caches.

**Over-speculative:** "The company lost $280 and two customers were billed twice" when only analytical mart rows were multiplied.

Good communication states **facts, estimates/unknowns, current containment, next verification, and owner**; if evidence changes, issue a revised update with revision/time rather than silently editing old statements.

## 23. The Unknowns: Uncertainty and Unobserved Scope

### 23.1. Distinguishing Exact Snapshot Numbers from Out-of-Snapshot Estimates

In the fixture, **exact for the same snapshot and contract**:

```text
source amount = 70,000 USD cents
published amount = 98,000 USD cents
exact observed delta = +28,000 USD cents
affected distinct order keys = 2
```

However, there is insufficient data to compute:

```text
total monetary loss in settlement
number of human viewers of incorrect dashboard
number of actual business decisions affected
number of cache copies still containing PUB-R1
all affected runs before/after investigated window
```

These values must remain **UNKNOWN**—never fill in 0 just because the fixture table lacks rows.

### 23.2. Exact/Estimate/Bound/Unknown Require Labels

| Method | Example | How to Report |
| --- | --- | --- |
| **Exact in fixed scope** | `2 duplicated order IDs` in `PUB-R1` | Confirmed, specify run/snapshot |
| **Lower bound under log coverage** | At least 2 service identities have access events | Confirmed observed, logging scope |
| **Upper bound/potential set** | 4 registered dependent services | Potential exposure, not actual reads |
| **Statistical estimate** | Estimated bad records from sampled audit | State sampling frame, n, uncertainty |
| **Unknown/unverified** | Actual lost cash | Do not fill 0/280 without checking ledger |
| **Counterfactual** | Error could have been avoided via earlier rollback | Requires model/assumptions, not actual |

### 23.3. Do Not Extrapolate from Non-Representative Samples

Suppose a data product has 1,000,000 rows, but only 100 rows **selected due to an anomaly** were audited and 30 failed. You cannot say "30% of the entire data product is bad" without a **sampling design**. If probability/sampling is used, record:

```text
population/frame and coverage
sample selection and random seed
sample size n and strata/weights
known exclusions/nonresponse
rule version and source reference
confidence/uncertainty method
```

**30/100 audited cases** is exact within the sample; extrapolating to the population requires separate statistical assumptions. If defects cluster in one partition or version, uniform random sampling can also miss critical small groups; combine **risk-based census** of critical keys with stratified sampling.

### 23.4. Incomplete Time-Range Audits

If only batch `PUB-R1` has been scanned so far, report:

```text
Confirmed scope:
  ORDERS-20261209 / PUB-R1

Other runs after transform v2 deployment:
  NOT_YET_AUDITED

Earlier runs:
  LAST_KNOWN_GOOD pending evidence check

Confirmed number of affected batches:
  at least 1 (fixture)

Total affected batches:
  UNKNOWN until versioned inventory audit
```

Never write `only one batch affected` when other runs remain unaudited. **"At least one"** and **"only one"** are distinct assertions.

### 23.5. Do Not Invent False Precision Confidence Scores

A metric like `confidence=97.3%` is meaningful only with a calibrated model and probability definition. In operational RCA, it is usually more useful to use:

```text
VERIFIED_BY_DIRECT_EVIDENCE
SUPPORTED_BY_MULTIPLE_INDEPENDENT_CHECKS
PLAUSIBLE_NEEDS_REPRODUCTION
CONTRADICTED_BY_EVIDENCE
UNKNOWN_NO_EVIDENCE
```

Attach owner, missing evidence, and next action. Never sum heuristic points into "97.3% root cause certainty" without probabilistic justification.

## 24. Recording Consequences and Impact Duration in Proper Units

### 24.1. Data Publication Time vs. Consumer Exposure Time

```text
Published PUB-R1:             01:15 UTC
Finance dashboard access:     01:30 UTC
Forecast feature access:      01:42 UTC
Incident detected:            02:10 UTC
Containment:                  not supplied in fixture
Corrected version:            not supplied in fixture
```

By 02:10, **at least two access events** are observed in the fixture; you cannot compute **exposure end time** because containment effective time is unknown. If an email report was supposedly sent at 01:45 without email/export logs in evidence, do not assert that report exists.

### 24.2. A Data Product Can Have Multi-Layered Status

```text
PUB-R1 storage state: PUBLISHED
PUB-R1 DQ status:    CONFIRMED_INVALID
Current catalog view: unknown unless verified
Consumers warned:     unknown unless notification receipts
PUB-R2 corrected:     NOT_YET_CREATED in fixture
Business decisions:   UNKNOWN
```

An **already published** data product can still be **confirmed invalid later**. Never erase `PUBLISHED` history; add revision status, deprecation/correction references, and audit logs.

### 24.3. Monetary Error on an Analytics Table Is Not Automatically Cash Impact

In a real system, there are many layers:

```text
order source amount
    -> reporting mart amount
    -> dashboard/feature export
    -> business workflow decision
    -> payment/settlement/ledger side effect
    -> actual customer or financial consequence
```

Each arrow needs a **trace** or verified relationship. If payment ledger and settlement control show an independent reconciliation PASS, that **may refute** double-charging within the checked scope, though you must still verify ledger coverage and timestamps. **Do not infer "zero financial loss" merely because no event was found**, especially when logs or retention are incomplete.

### 24.4. Conditional Categorization of Losses

If a finance report is later confirmed to have been misused, record **reporting restatement/correction cost**; only if payment duplication is proven do you record **confirmed customer charge impact** per ledger. The RCA system should capture:

```text
impact_type
metric_name, unit, value
source/evidence reference
confirmed_or_estimated_or_potential
measurement as-of
scope/window/affected entity ids (restricted)
business owner/approver
```

Keep categories distinct to avoid **double-counting** one consequence across multiple buckets and comparing USD reporting discrepancy with USD cash loss as the same metric.

## 25. Postmortem of Contributing Causes and System Hardening

### 25.1. Root Cause Is Rarely a Single Sentence

In an incident, there may be:

- **Proximate technical mechanism:** 1:n join creates multiple rows for one order.
- **Contributing design condition:** target schema/keys do not enforce one-row-per-order.
- **Control gap:** CI tests lack orders with 2 shipments; golden data only has 0/1 shipment.
- **Detection gap:** dashboard tracks only `COUNT(DISTINCT order_id)` and process SUCCESS, ignoring row multiplicity or monetary reconciliation.
- **Release policy gap:** critical FAIL does not block publication, or evaluator did not run.
- **Recovery constraint:** published outputs are cached across multiple downstream systems without versioned invalidation.

**Do not claim all of these are confirmed** without inspecting code/test/monitor/release records. Contributing conditions require evidence equivalent to root cause, and preventive actions should carry specific owners and verification metrics.

### 25.2. Fault Tree Detectable Before Knowing the Exact Build

```mermaid
flowchart TD
    T["Reported revenue inconsistent with source"] --> A{"Wrong source amount?"}
    T --> B{"Wrong transform output?"}
    T --> C{"Wrong consumer calculation?"}
    A --> D["Check authoritative source vs raw capture"]
    B --> E["Check per-key cardinality, mapping and sink"]
    C --> F["Check query, cache and semantic metric"]
    E --> G{"Rows duplicated before or after join?"}
    G --> H["Staging/attempt evidence + deployed build"]
```

A strong investigation process does not jump straight to **developer bug** before separating source/schema/reference and downstream queries. Rely on evidence to narrow down the first faulty boundary.

### 25.3. Preventive Actions Must Be Verifiable

| Action | Concrete Control | Completion Evidence |
| --- | --- | --- |
| Fix transform grain | Preaggregate shipments before join | Result set has strictly one row/order |
| Block duplicate final output | Unique logical key/compare-on-conflict | Duplicate mutation blocked, conflict logged |
| Check source completeness | Manifest→raw anti-join | Missing expected ID causes gate FAIL |
| Check output completeness | Expected→published anti-join | No missing key offset silently |
| Check amount accuracy | Per-order amount/currency fidelity | Wrong amount on one order FAILS even if total matches |
| Check release | Required critical rules cannot be skipped | CI and production release tests FAIL if evaluator didn't run |
| Check monitoring | Row multiplicity, amount delta, source/target versions | Alert catches 6→8 fixture |
| Bound blast radius | Versioned publication/consumer lineage | Inventory of impacted consumers per run |
| Check recovery | PUB-R2 supersedes R1 and downstream sync | Consumer validation/ack receipts |
| Improve RCA | Evidence templates + owner/time | Next incident clearly separates facts/unknowns |

### 25.4. Do Not Use "Code Fixed" as Incident Closure Criteria

Incident closure may require:

```text
technical fault removed
affected scope bounded and audited
corrected output verified and published with approval
impacted consumers notified and reprocessed as needed
historical invalid versions labeled/retracted appropriately
financial/customer side effects checked or transparently unresolved
SLO and incident timeline retained
preventive tests/alerts deployed with owners
postmortem reviewed
```

If a consumer still holds bad data in cache, the **business exposure** incident may remain open even when the source mart is fixed. You can close technical remediation separately and track downstream remediation follow-ups with owners/expiries, provided status stays accurate.

## 26. Security, Privacy, and Preservation of Evidence

### 26.1. Do Not Emit Sensitive Raw Data into Incident Logs

A finding may involve customer email/phone, credit card/token, or sensitive free-text. General dashboards should display:

```json
{
  "incident_id": "INC-DQ-20261210-001",
  "source_scope": "ORDERS-20261209",
  "rule_id": "DQ.REVENUE.ONE_ROW_PER_ORDER",
  "duplicated_order_groups": 2,
  "extra_published_rows": 2,
  "metric_delta_cents": 28000,
  "currency": "USD",
  "evidence_ref": "restricted:incidents/INC-DQ-20261210-001/order-grain",
  "owner_role": "data_product_oncall"
}
```

Do not embed raw JSON, emails, or customer names in alerts. Even `Order ID` may be sensitive; record-level evidence belongs in **restricted storage**, while broad dashboards display aggregates and authorized references.

### 26.2. Reliable Evidence Requires Integrity and Chain of Custody

```text
trusted source manifest (version/authority)
  -> immutable raw object versions + digests
  -> parser/build/config artifact identities
  -> transformation staging/output run ID
  -> source-target reconciliation and findings
  -> reviewed incident facts/hypotheses
  -> consumer access/decision evidence
  -> approved correction and closure artifacts
```

A SHA-256 of raw bytes only proves bytes match a **trusted expected digest under the same representation**. A digest self-computed and self-compared by the faulty candidate **does not prove the source is correct**, nor that a query result matches business semantics. Access controls, audit logs, retention, and reviewer/signature verification are required per policy.

### 26.3. Retain Properly and Delete Properly

Never retain PII/raw source data, DLQs, backups, traces, or golden fixtures indefinitely for investigation if that violates retention/deletion obligations. When an artifact expires:

```text
EVIDENCE_EXPIRED
REPLAY_LIMITED
ROOT_CAUSE_UNVERIFIABLE_WITH_CURRENT_EVIDENCE
```

Do not "recover at all costs" data that had to be deleted; keep **minimal summary/decision metadata** within lawful retention and state the conclusion limits.

### 26.4. Separate Viewing, Editing, and Approval Permissions

| Role | Allowed | Should Not Do by Default |
| --- | --- | --- |
| Data engineer | Inspect transform, propose fix, run staging per access | Self-approve incident impact/cash loss |
| Data steward | Verify rule/source/reference, assess findings | Directly change deployed code and overwrite evidence |
| Business/product owner | Assess criticality, downstream impact, release decision | Modify raw source/SQL logs |
| SRE/on-call | Contain pipeline and coordinate response | Redefine quality contracts alone |
| Security/compliance | Manage sensitive evidence, privacy obligations | Unilaterally conclude accounting amounts |
| Audit/reviewer | Access evidence, review RCA/closure | Alter finalized history |

This is an illustrative permission model; real organizations may combine roles, yet still need **separation of duties/approval trails** proportional to risk.

## 27. Test Matrix for Incident Confirmation and Impact Assessment

The test suite must validate the **investigation methodology**, not just transformation code. These cases use the fixture and intentional variations; the expectation is reporting the right **discrepancy type, grain, scope, and confidence tier**.

| ID | Scenario | Expected Result / Criterion |
| --- | --- | --- |
| T01 | Published sum metric up 40% without source reference | SIGNAL, do not call confirmed DQ incident |
| T02 | Producer manifest finalized but source not yet captured | SOURCE_NOT_OBSERVED / correctness not yet evaluated |
| T03 | Manifest 6 expected IDs and raw has exact 6 | Source identity coverage complete in fixture |
| T04 | Manifest declares 6 but expected ID list only has 5 | Context/manifest inventory FAIL |
| T05 | Expected ID missing and one unexpected raw ID offsets count | Two-way anti-join catches both missing+extra |
| T06 | Raw has two attempts with same source key | Check attempt ledger/content conflicts; do not count two orders |
| T07 | Same raw key but different payload hash | INTEGRITY_CONFLICT, no silent dedup |
| T08 | Negative source USD cents violating contract | Source validity FAIL separate from transform bug |
| T09 | Source has USD and EUR yet query sums together | Unit contract FAIL; separate currencies |
| T10 | Source not finalized as-of yet reported "all 6 present" | INDETERMINATE_CONTEXT, do not confirm final |
| T11 | Published table has 6 order keys, 8 rows | Multiplicity check catches 2 extra rows |
| T12 | O-101 has 2 published rows | DUPLICATE_PUBLISHED_ORDER |
| T13 | O-104 has 2 published rows | DUPLICATE_PUBLISHED_ORDER |
| T14 | O-103 has 0 shipments | LEFT JOIN emits one placeholder row, order not dropped |
| T15 | O-101 has 2 shipments | 1:n join emits 2 rows, multiplies amount if summed at wrong grain |
| T16 | O-104 has 2 shipments | 1:n join emits 2 rows, multiplies amount if summed at wrong grain |
| T17 | Total shipments equals 7 | Do not infer published rows=7; LEFT JOIN gives 8 |
| T18 | Source amounts 10k+20k+15k+5k+8k+12k | Source total=70,000 cents |
| T19 | Published join amounts=10k+40k+15k+5k+16k+12k | Target total=98,000 cents |
| T20 | Source/target share USD cents and scope | Delta=+28,000 cents, +40% |
| T21 | One order has 4 published rows | 1 duplicate group, 3 extra rows |
| T22 | O-101 duplicated but amount=0 | Uniqueness FAIL even though numeric total matches |
| T23 | O-101 missing, O-999 unexpected, total count equals 6 | Set-based completeness/scope FAIL |
| T24 | Source and target have same total, one order +10k, another -10k | Per-key amount fidelity FAIL |
| T25 | Source O-101 20,000 cents, target row 20,000 but currency=EUR | Currency mismatch FAIL |
| T26 | Target has same order key but wrong customer ID | Content fidelity mismatch |
| T27 | Target same key has two different amounts | Conflict/duplicate FAIL, do not pick MIN |
| T28 | Source distinct orders 6 and target distinct orders 6 | Do not auto-declare uniqueness PASS |
| T29 | Raw source deduped before audit losing attempt trail | Capture/origin ledger must be checked |
| T30 | `SELECT DISTINCT order_id,amount` makes rows 6 | Must not erase duplicate evidence prior to checks |
| T31 | `SUM(DISTINCT amount)` used to fix total | Test with two orders sharing same amount catches real revenue loss |
| T32 | Preaggregate shipments per order then LEFT JOIN | 6 candidate rows, 70,000 cents |
| T33 | Add third shipment to O-101, orders/amounts unchanged | Corrected order revenue stays 70,000 |
| T34 | After fix, target still has duplicate logical key | Unique sink/contract check FAIL |
| T35 | Build deployed same day as incident | Correlation clue only, insufficient causal proof |
| T36 | Same raw/faulty build reproduces 8 rows | Supports H2 when source/reference context matches |
| T37 | Fixed build yields 6 rows on same snapshot | Contrast supports mechanism, add artifact verification |
| T38 | Deployed build differs from SQL used in demo | Cannot assert production root cause from demo |
| T39 | Duplicates already existed before shipments join | H2 insufficient; investigate upstream stage |
| T40 | Sink retry creates extra rows after staging had 6 rows | H3 gains weight; inspect attempts/checkpoints |
| T41 | Single issue has both source failure and transform bug | Keep both cause types/evidence separate |
| T42 | Source amount "well-formatted" yet disagrees with ledger | Accuracy needs authoritative reference, CHECK is not enough |
| T43 | Currency exchange rates differ in version | Do not compare converted sums without pinning reference/as-of |
| T44 | Source business status paid/cancelled differs from target | Do not treat the two aggregates as equivalent |
| T45 | Root cause lacks deployed code/trace | SUPPORTED_HYPOTHESIS, not VERIFIED_CAUSE |
| T46 | Four registered consumers, two access logs | 4 potential, 2 observed accessed; do not say 4 confirmed |
| T47 | Access log has two queries from same service | 1 distinct observed consumer service, 2 events |
| T48 | One service account serves 100 humans | Do not use service count as human user count |
| T49 | Consumer access shows PUB-R1 | Confirmed read event only; does not prove wrong decision |
| T50 | Consumer output widget rendered 980 with evidence | Confirmed rendered report discrepancy |
| T51 | Payment ledger has no double-charge record in subset | Do not conclude total customer impact is 0 |
| T52 | Payment ledger proves specific duplicate charge | Record actual payment consequence separately, do not conflate with reported sum |
| T53 | Consumer queries cache outside audit log | Status unknown/telemetry gap; do not confirm unaffected |
| T54 | No access event for AUDIT_EXPORT | REGISTERED_DEPENDENCY_ACCESS_UNVERIFIED |
| T55 | One customer has two affected orders | affected_order_keys=2, distinct_customer_ids=1 |
| T56 | One order has two DQ findings | 1 affected order, 2 findings |
| T57 | 2 extra rows out of 8 published | Extra row share=25% published, not 25% customers |
| T58 | Delta 28k/70k | 40% relative published overstatement vs. source |
| T59 | Source total 0, output 0 | Relative delta N/A, no division by 0 |
| T60 | Source total 0, output 100 cents | Absolute delta 100 cents, relative undefined |
| T61 | Confirmed 1 batch, 10 other runs unscanned | Total impacted batches UNKNOWN/at least 1 |
| T62 | Last-known-good run unverified | Do not take unverified timestamp as hard bound |
| T63 | Published at 01:15, observed accessed at 01:30 | Only conclude read occurred after publish in fixture |
| T64 | Incident detected 02:10, containment time unknown | Do not compute exposure end duration |
| T65 | Output corrected at 04:00 yet cache still holds R1 | Business exposure incident not yet closed |
| T66 | Backfill fixes current metrics | Preserve historical SLO/incident evidence |
| T67 | Critical contract breach yet severity Medium | Release gate can still BLOCK |
| T68 | Large anomaly alert due to valid campaign | Do not auto-conclude DQ incident |
| T69 | Rule PASSES but expected source manifest missing | Do not declare full quality PASS |
| T70 | Rule EVALUATION_ERROR/REFERENCE_NOT_READY | Do not infer raw source invalid |
| T71 | Incident severity based solely on USD amount | Business criticality/consumer effect test needed |
| T72 | "$280 reporting difference" written as "$280 lost cash" | Report validation FAIL for lacking proof |
| T73 | "2 affected customers" written as "2 charged twice" | Report validation FAIL without payment evidence |
| T74 | Same source key/order version yet wrong published version | Version fidelity gate FAIL |
| T75 | Post-deploy correlation treated as cause | RCA evidence checklist requires reproduction/deployed code |
| T76 | Recovered build fixes code without regression test | Closure/prevention not complete |
| T77 | Monitoring only checks COUNT(DISTINCT orders) | Duplicate fan-out mutation must trigger alert |
| T78 | Monitoring only checks total sum | +10k/-10k swap across orders caught via per-key |
| T79 | Evidence ref inaccessible due to retention | REPLAY_LIMITED/INCOMPLETE_EVIDENCE, do not fake VERIFIED |
| T80 | Alert prints raw customer data/PII | Privacy gate BLOCKS; sanitized refs |
| T81 | Reviewer manually overwrites historical run R1 | Audit/versioning control FAIL |
| T82 | Corrected R2 approved and supersedes R1 | Versioned remediation, not silent overwrite |
| T83 | Consumer notification lacks receipt | Status NOT_CONFIRMED_NOTIFIED, communication not closed |
| T84 | Root cause verified yet impact decision unknown | Record both distinct statuses |
| T85 | SQL source manifest generated from faulty target | Independent oracle broken; assertion invalid |
| T86 | Data product holds nested shipments while order grain fixed | One-to-many preaggregation contract test |
| T87 | CDC update/retraction on same order after R1 | Pin source version/cutoff and migration correction |
| T88 | SQL amounts computed using float for cents | Numeric precision test fails, use integer/NUMERIC |
| T89 | Server timezone changes yet incident timeline not pinned to UTC | Timeline/run consistency test FAIL |
| T90 | Incident monitor keeps last-known green when collector stale | MONITOR_UNKNOWN; not "no incident" |

### 27.1. Three Most Important Mutation Tests

**Mutation A — missing source yet matching output total:** Drop O-101, add O-999 with amount 20,000. Total revenue may remain 70,000 and row count remain 6, yet source→published **anti-joins must flag missing and unexpected**.

**Mutation B — matching total revenue yet wrong per-order amounts:** Change O-100 from 10,000 to 20,000, and O-101 from 20,000 to 10,000. Total remains 70,000; **per-order amount fidelity** must FAIL.

**Mutation C — new retries/shipments arrive:** Add shipments for O-101. Corrected order-level revenue **must not change** because shipment count is not an order revenue multiplier.

### 27.2. Testing Accuracy of Uncertainty Reporting

A test for the incident report can verify:

```text
Given: two duplicated order keys and USD 280 report delta
And: only two consumer access events
And: no payment/settlement ledger evidence

Then report may say:
  CONFIRMED_REPORT_OVERSTATEMENT_USD_280
  CONFIRMED_OBSERVED_ACCESS_SERVICE_N_2
  ACTUAL_CASH_IMPACT_UNKNOWN

And report must NOT say:
  CONFIRMED_CASH_LOSS_USD_280
  TWO_CUSTOMERS_DOUBLE_CHARGED
```

This is also a form of **RCA narrative quality test**: preventing an incident from being described beyond what the data supports.

## 28. Practice Exercises

### 28.1. Exercise A — Confirming Whether a Real Incident Occurred

1. A dashboard reports a 40% revenue jump vs. yesterday. No independent reference source is available yet. Is this a confirmed incident or just a signal? What should be done next?
2. A batch has `job_state=SUCCESS` and `invalid_record_n=0`. Is that enough evidence that all data is correct?
3. Distinguish `CONFIRMED_FACT`, `SUPPORTED_HYPOTHESIS`, and `UNKNOWN_NEEDS_EVIDENCE` using three statements from the fixture.
4. List at least six fields of the source/evaluation context that must be pinned before reconciliation.
5. Why must a producer manifest list IDs/versions instead of only `expected_order_n=6`?
6. If the manifest/source has not been verified as authoritative, can you still claim an exact $280 business loss?
7. Can you block publication of a data product before finishing root cause analysis? What evidence/policy is needed?
8. An alert fires for a 40% volume spike, yet raw/source/published sums and business contracts all reconcile accurately; is it a DQ incident?

### 28.2. Exercise B — SQL Verification of 6 Orders Becoming 8 Rows

9. List the six order IDs, amounts, total cents, and shipment counts from the fixture.
10. Why do 7 shipment rows produce 8 rows from a `LEFT JOIN`? What is O-103's role?
11. Write SQL to count published rows, distinct order/version keys, and extra rows for `PUB-R1`.
12. Write SQL to find the two multiplied order keys, along with row counts and shipment IDs.
13. Calculate source cents, published cents, excess cents, and percentage deviation.
14. Write SQL using expected manifest IDs to find missing raw source records; how many are expected?
15. Write SQL to find published order IDs absent from the expected manifest.
16. Write SQL to find overstatement per order/version, not just total.
17. Someone suggests `SUM(DISTINCT amount_cents)` to fix the report. Why is that unreliable?
18. Write SQL producing a one-row/order target even when an order has multiple shipments, while still showing the exact `shipment_count`.

### 28.3. Exercise C — Causal Inference and Root-Cause Evidence

19. Give three hypotheses that could produce duplicate published rows, and one falsification test for each.
20. If source has 6 rows, post-join staging has 8 rows, and target has 8 rows, where is the first divergent point?
21. If source has 6, staging has 6, yet target has 8, which group of hypotheses should be checked first?
22. Why does the pattern `published_rows=max(1,shipment_count)` not by itself prove the deployed build is faulty?
23. Describe a controlled experiment that can elevate the join fan-out hypothesis to a verified mechanism.
24. If a new build deployed at 01:00 and the error was detected at 02:10, can you conclude the deploy caused the error from the timeline alone?
25. Can a direct cause, contributing condition, and detection gap coexist? Give fixture examples.
26. Why must a raw publication attempt ledger be retained before deduplicating or writing final output?

### 28.4. Exercise D — Quantifying Impact and Certainty

27. How many duplicate order groups, extra published rows, affected distinct orders, affected distinct customers, and findings exist in the Java fixture?
28. Compute these ratios: `extra_rows/published_rows`, `affected_orders/source_orders`, and `amount_overstatement/source_total`. State the meaning of each ratio.
29. If two duplicated orders belong to the same customer, what is the affected customer count? Does it mean that person was double-charged?
30. There are 4 registered consumer services yet only 2 observed access events from 2 service identities. How many services can you confirm definitely **did not** access the data?
31. A consumer access log shows the dashboard service read R1. Can you assert a finance user approved a wrong report? What evidence is required?
32. Explain why a reported $280 overstatement differs from an actual $280 cash loss.
33. If 100 anomaly-selected records were audited and 30 were faulty, can you extrapolate that 30% of the population is faulty?
34. If only batch R1 has been reconciled, can you write "only one batch is affected"? What status is more accurate?

### 28.5. Exercise E — Incident Response and Regression

35. Name at least four distinct timestamps for the R1 incident and explain each.
36. Propose containment actions that preserve evidence, accounting for consumer caches.
37. After producing R2 with valid 6 orders/$700, what must be checked before declaring the incident's business impact resolved?
38. Write a golden regression/mutation test catching fan-out when an order has 2+ shipments.
39. An incident report states "two customers were double-billed" when only mart duplicates exist. Rewrite it accurately and explain why.
40. Propose a minimal incident report containing **confirmed facts, root-cause status, impact, consumer evidence, unknowns, containment, owners, and versioned artifacts**.

## 29. Guiding Answers

### 29.1. Exercise A — Questions 1–8

1. **Signal/anomaly**, not yet a confirmed incident. Check scope/cutoff/currency/unit, business events like campaigns, source manifest, raw source totals, and output contracts; only confirm after comparing two authoritative sources and finding a violated invariant.
2. No. `SUCCESS` is only an **execution status**, and `0 FAIL` only means no recorded error within the checked subset. You need **expected source coverage, required-rule pair coverage, conclusive verdicts, source/reference evidence, and a publish gate**.
3. **Fact:** `PUB-R1` has 8 published rows for 6 source order keys. **Hypothesis:** shipments join created fan-out. **Unknown:** whether payment double-charges occurred, due to missing settlement ledger evidence.
4. At least `batch_id,source_snapshot_ref,manifest_version,source_version_id,transform_run_id/build_id,rule_version,evaluation_as_of,currency/unit,timezone,publication timestamp`. If references are used, add pinned reference snapshot.
5. If expected=6 and actual=6 yet O-101 is missing and O-999 arrives unexpectedly, counts still match. Only **anti-joining identity sets** detects this.
6. **No**. When source authority/contract is unverified, `$280` is merely a **delta between two assumed-equivalent datasets**, proving neither business truth nor actual financial loss.
7. **Yes.** Once a mandatory data quality invariant is confirmed FAILED with reliable evidence, the release/data product owner can BLOCK publication per policy. Root-cause verification and downstream impact review can proceed in parallel.
8. There is no verified contract breach; this may be a **valid business shift**. Continue monitoring and reviewing without auto-classifying data as invalid when source/target values match and context is reliable.

### 29.2. Exercise B — Questions 9–18

9. O-100/$100/1 shipment; O-101/$200/2; O-102/$150/1; O-103/$50/0; O-104/$80/2; O-105/$120/1. **Total $700=70,000 cents**, **7 shipment rows**.
10. Under `LEFT JOIN`, an order with **0 shipments still produces one output row** with NULL shipment; orders with 1/2 shipments produce 1/2 rows. `1+2+1+1+2+1=8`. O-103 contributes one placeholder row rather than dropping out of the table.
11. Count at the right grain:

```sql
SELECT
    COUNT(*) AS rows_n,
    COUNT(DISTINCT (
        order_id,source_version_id
    )) AS distinct_order_keys_n,
    COUNT(*)-COUNT(DISTINCT (
        order_id,source_version_id
    )) AS extra_rows_n
FROM dq_rca_published_rows
WHERE run_id='PUB-R1';
```

**Expected:** 8/6/2.

12. `GROUP BY ... HAVING`:

```sql
SELECT
    order_id,source_version_id,
    COUNT(*) AS rows_n,
    ARRAY_AGG(
        shipment_id ORDER BY shipment_id
    ) AS shipments
FROM dq_rca_published_rows
WHERE run_id='PUB-R1'
GROUP BY order_id,source_version_id
HAVING COUNT(*)>1;
```

**Expected:** O-101 (S-101-A/B), O-104 (S-104-A/B), each key having 2 rows.

13. Source `10000+20000+15000+5000+8000+12000=70000` cents. Published `10000+40000+15000+5000+16000+12000=98000` cents. Delta `28000` cents, **USD $280**, percentage `28000/70000×100=40%` (overstatement vs. source).
14. Expected→raw anti-join:

```sql
SELECT
    e.order_id,e.source_version_id
FROM dq_rca_expected_orders AS e
LEFT JOIN dq_rca_raw_orders AS o
  ON o.batch_id=e.batch_id
 AND o.order_id=e.order_id
 AND o.source_version_id=e.source_version_id
WHERE e.batch_id='ORDERS-20261209'
  AND o.order_id IS NULL;
```

**Expected:** 0 rows.

15. Published→manifest anti-join:

```sql
SELECT DISTINCT
    p.order_id,p.source_version_id
FROM dq_rca_published_rows AS p
JOIN dq_rca_publish_runs AS r
  ON r.run_id=p.run_id
LEFT JOIN dq_rca_expected_orders AS e
  ON e.batch_id=r.batch_id
 AND e.order_id=p.order_id
 AND e.source_version_id=p.source_version_id
WHERE p.run_id='PUB-R1'
  AND e.order_id IS NULL;
```

**Expected:** 0 rows. Duplicates within the expected universe differ from unexpected IDs.

16. Aggregate target by order/version first, then compare with source:

```sql
WITH target_per_order AS (
    SELECT
        order_id,source_version_id,
        COUNT(*) AS rows_n,
        SUM(amount_cents)::numeric AS target_cents
    FROM dq_rca_published_rows
    WHERE run_id='PUB-R1'
    GROUP BY order_id,source_version_id
)
SELECT
    s.order_id,
    t.rows_n,
    s.amount_cents AS source_cents,
    t.target_cents,
    t.target_cents-s.amount_cents
        AS overstatement_cents
FROM dq_rca_raw_orders AS s
JOIN target_per_order AS t
  ON t.order_id=s.order_id
 AND t.source_version_id=s.source_version_id
WHERE s.batch_id='ORDERS-20261209'
  AND t.target_cents<>s.amount_cents
ORDER BY s.order_id;
```

**Expected:** O-101 +20,000 cents, O-104 +8,000 cents. To also catch **uniqueness when amount=0**, add predicate `t.rows_n<>1` in production; the query above focuses on amount deviation.

17. `SUM(DISTINCT amount_cents)` drops identical amounts **even across two valid distinct orders**, rather than deduplicating by source order identity. The proper fix is enforcing one-row-per-order, keeping shipments at their own grain or preaggregating.
18. Group the child table first:

```sql
WITH shipment_totals AS (
    SELECT
        batch_id,order_id,source_version_id,
        COUNT(*) AS shipment_n
    FROM dq_rca_shipments
    GROUP BY batch_id,order_id,source_version_id
)
SELECT
    o.order_id,o.source_version_id,
    o.amount_cents,
    COALESCE(s.shipment_n,0) AS shipment_n
FROM dq_rca_raw_orders AS o
LEFT JOIN shipment_totals AS s
  ON s.batch_id=o.batch_id
 AND s.order_id=o.order_id
 AND s.source_version_id=o.source_version_id
WHERE o.batch_id='ORDERS-20261209'
ORDER BY o.order_id;
```

**Expected:** 6 rows, per-order amounts unmultiplied; `SUM(amount_cents)=70000`.

### 29.3. Exercise C — Questions 19–26

19. Three example hypotheses:
    - **H1: Source duplicate**: check raw source keys/versions and producer delivery attempt ledger. If raw is unique at expected grain, H1 does not explain target duplication from source rows in the fixture.
    - **H2: Join fan-out**: compare output multiplicity against `shipment_count`, inspect deployed transform/build, reproduce on the same snapshot; if post-join staging still has one row/order, H2 is refuted at that stage.
    - **H3: Non-idempotent sink retry**: check emissions/attempt IDs, final sink transactions, and checkpoints; if there is only one emission per key and rows multiplied before sink, H3 is unlikely to be the primary cause.
20. **Post-join staging** is the first boundary observing duplicates if source has 6, staging 8, and target 8; inspect source→staging, SQL mapping, and grain. Do not rush to blame the final sink if it merely copied 8 rows from staging.
21. **Staging→sink** should be checked first: retries, at-least-once processing, missing idempotency key, commit ordering, sink merge/upsert, repeated batch writes. Still verify counts/versions and confirm the staging snapshot was complete.
22. Because other mechanisms can also yield multiplicity 2; an illustrative query with matching results does not prove the **deployed artifact** used it. You need run/build/config/trace and controlled replay.
23. Pin identical **manifest, raw orders, shipments, source/ref versions, cutoff**; run deployed build v2 and repaired v3 in an isolated environment, capture intermediate rows and outputs; demonstrate v2 yields 8/$980, v3 yields 6/$700, and per-order fidelity PASSES. Also verify build digest/SQL plan against run R1.
24. **No**. Temporal correlation is a clue, not causal proof. Source changes, reference version drift, or consumer query bugs could have happened simultaneously.
25. Yes: direct **1:n join multiplies rows**; contributing **target lacks unique order key enforcement**; detection gap **tests lack two-shipment cases and per-key cardinality monitoring**. These latter conditions must be verified via code/test/monitor histories before marking them confirmed.
26. Immediate deduplication erases traces of **dual emissions per key, payload conflicts, attempt sequences, and the stage originating duplicates**; it can yield a "clean-looking" output that hides bugs. Retain raw attempt ledgers and separate settled output grain with compare-on-conflict.

### 29.4. Exercise D — Questions 27–34

27. **2 duplicate order groups**, **2 extra published rows**, **2 distinct affected orders**, **2 distinct customer identities** in the fixture. Java outputs **4 findings** (each order has uniqueness and amount discrepancy), yet only **2 affected orders**.
28. Extra rows/published rows `2/8=25%` (share of extra target rows). Affected orders/source orders `2/6≈33.33%` (share of order IDs with duplication). Amount overstatement/source amount `28000/70000=40%` (reported sum inflation). **Never** substitute one ratio for another.
29. If two affected orders belong to one customer, **distinct customer count=1**. Does not prove that customer was double-charged: published analytics rows are not a payment ledger.
30. **You cannot confirm how many services definitely did not access** solely from missing logs. The 2 registered dependencies without events in **available logs** have status `ACCESS_UNVERIFIED`. Access logging coverage must be verified before confirming non-access.
31. **No**. The dashboard service might have fetched data without rendering it, without displaying that metric, with nobody viewing it, or without using it for decisions. You need dashboard widget/query version, render/access telemetry, export logs, approval/decision artifacts, and business owner validation.
32. `$280` is the discrepancy between **authoritative raw revenue amount** and **published analytics sum**. Claiming cash loss or duplicate charges requires checking **payment/settlement/ledger entries**, reconciling transaction IDs and direct links to the data product—never infer from a report.
33. **No**, if the 100 records were selected for anomalies. `30/100` is the rate within the inspected set; a population rate requires sampling frame, selection probabilities/weights, n, and uncertainty. Critical groups can be audited via census instead of estimation.
34. No. Write **"at least one confirmed affected batch/run; other runs not yet audited; total affected window UNKNOWN"**. Narrow this only after scanning the full inventory/deployment window and verifying last-known-good.

### 29.5. Exercise E — Questions 35–40

35. Timestamps serve different purposes: `source_day=2026-12-09` is the business period, `manifest finalized=00:50 UTC` is source commitment, `build deployed=01:00` is the suspected technical change, `published_at=01:15` is when the data product became readable, `observed reads=01:30/01:42` are logged consumer accesses, and `detected_at=02:10` is system detection. True `containment/recovery time` is also needed to calculate duration.
36. Preserve manifest/raw/published run artifacts, build/config/lineage, and access logs; mark R1 invalid per catalog/policy, block the faulty build from further publishes, notify potentially reading consumers/owners, consider a caveated last-known-good version, and audit/invalidate downstream caches post-correction. **Never** delete R1 directly or roll back financial ledgers without authorization.
37. Verify per-key identity/currency/amount, required DQ/evidence and release approval, corrected version linkage, consumer caches/exports/features, runtime access/decision evidence, communication acknowledgments, and historical SLOs. Declare corresponding business impact closure only after **affected business artifacts** are assessed and updated/notified.
38. A regression design:

```text
Given:
  one order O-X amount=10000 USD cents
  two shipment children S-A and S-B

When:
  candidate order-grain transform runs

Then:
  exactly one published order row for O-X
  amount_cents = 10000
  shipment_count = 2 (if included)
  SUM(published.amount_cents) = 10000
  any duplicate order key => test FAIL

Mutation:
  use raw LEFT JOIN shipment rows without aggregation
  => test must FAIL with 2 rows/20000 cents.
```

39. Rewrite: **"Two order IDs O-101 and O-104 in published report version `PUB-R1` were duplicated, inflating the published amount by $280 total relative to the source snapshot; there is no evidence confirming duplicate customer payment transactions."** Because mart results prove no real monetary event.
40. Minimal report:

```json
{
  "incident_id": "INC-DQ-20261210-001",
  "incident_class": "CONFIRMED_DATA_QUALITY_INCIDENT",
  "data_product": "daily_revenue_usd",
  "batch_id": "ORDERS-20261209",
  "published_run_id": "PUB-R1",
  "source_manifest_version": "producer-orders-v1",
  "source_snapshot_ref": "restricted:raw/orders/20261209-v1",
  "transform_build": "revenue-transform-v2",
  "rule_version": "1.0.0",
  "evaluation_as_of": "2026-12-10T02:10:00Z",
  "confirmed_facts": {
    "expected_order_keys": 6,
    "captured_order_keys": 6,
    "published_rows": 8,
    "distinct_published_order_keys": 6,
    "duplicate_order_groups": 2,
    "extra_published_rows": 2,
    "affected_distinct_customer_ids": 2,
    "source_amount_cents": 70000,
    "published_amount_cents": 98000,
    "reported_overstatement_cents": 28000,
    "currency": "USD",
    "reported_overstatement_pct": 40
  },
  "root_cause": {
    "status": "SUPPORTED_HYPOTHESIS",
    "candidate": "ONE_TO_MANY_SHIPMENT_JOIN_FANOUT",
    "needed_evidence": [
      "DEPLOYED_BUILD_AND_SQL_TRACE",
      "CONTROLLED_REPRODUCTION_AND_FIX_CONTRAST"
    ]
  },
  "consumer_exposure": {
    "registered_dependency_services": 4,
    "observed_access_service_identities": 2,
    "actual_business_decisions_affected": "UNKNOWN",
    "cash_or_customer_charge_impact": "UNKNOWN"
  },
  "containment_status": "RECOMMENDED_PENDING_AUTHORITY",
  "final_publication_eligible": false,
  "source_and_target_evidence_ref":
    "restricted:incidents/INC-DQ-20261210-001/order-grain",
  "consumer_access_evidence_ref":
    "restricted:incidents/INC-DQ-20261210-001/consumer-audit",
  "owner_roles": [
    "data_product_oncall",
    "data_engineering",
    "finance_data_steward"
  ],
  "evidence_integrity_state": "DEMO_UNATTESTED"
}
```

**This is a simulated report**: the refs in the JSON are unverified outside the lesson environment. A production report requires real evidence signatures/access rights, affected time window, run publication state/consumer receipts, approvals, and telemetry limitations. `final_publication_eligible=false` is an **illustrative quality gate output**, not a real operational action executed.

## 30. Checklist for Incident Confirmation and Business Impact Assessment

### 30.1. Identifying the Event and Source of Truth

- [ ] Separate **alert/signal, suspected incident, confirmed contract violation, root-cause candidate, verified cause, business consequence**.
- [ ] Write an **observed fact** statement without mixing inferences and unknowns.
- [ ] Identify **dataset/data product, source namespace, tenant, partition, window, source version, run/build, as-of**.
- [ ] Have an **approved business rule/contract**, metric grain, unit, threshold, and owner before calling output wrong.
- [ ] Know whether the result is **raw source, staging, final published, or derived consumer report**.
- [ ] Have an independent source manifest/producer commitment; verify **declared counts and actual expected identity sets**.
- [ ] Compare manifest→raw and raw→manifest; never use actual row count as expected.
- [ ] Distinguish **source business duplicates** from **delivery retry duplicates**; capture attempts/content fingerprints.
- [ ] Verify raw immutable source objects/versions and expected digests from an **authoritative source**, not merely self-hashes.
- [ ] Confirm **currency, minor units, recognition period, order status, tax/refund/net/gross semantics** match before computing deltas.
- [ ] Never mix USD/EUR/VND amounts in a single `SUM` lacking conversion policy.
- [ ] Keep raw source faithfulness and source completeness as two separate checks.
- [ ] If reference/source is not ready, mark `INDETERMINATE`; do not force a business PASS/FAIL.

### 30.2. Locating Discrepancies at the Right Grain and Boundary

- [ ] Define logical keys per grain: parent/order, child/shipment, emitted row, consumer read.
- [ ] Count **published rows** and **distinct source keys** separately, not just `COUNT(DISTINCT)`.
- [ ] Check `GROUP BY logical key HAVING COUNT(*)>1` and retain emission/attempt IDs.
- [ ] Track **duplicated groups** and **extra rows** separately; never assume both metrics are always equal.
- [ ] Check expected→output missing and output→expected unexpected so missing+extra cannot cancel out in counts.
- [ ] Compare **per-key field fidelity** (amount, currency, customer, status, source version), not just aggregate sums.
- [ ] Check one-to-many joins/cardinality per branch; preaggregate before joining back to parent.
- [ ] Check nested child arrays/shipments that can have 0, 1, or many elements; do not rely on `INNER JOIN` dropping parents.
- [ ] For amount 0, still detect duplicate rows via uniqueness checks.
- [ ] For two orders with identical amounts, never use `SUM(DISTINCT amount)` as deduplication.
- [ ] Distinguish **defects already in source**, **defects originating in transform**, and **defects created at sink/retry**.
- [ ] Require code/build/version, query plans, and stage traces before concluding a specific root cause.
- [ ] A hypothesis must specify **falsification criteria** and needed evidence, not just a guess.
- [ ] A reproduction in demo code does not replace deployed-build artifact verification.
- [ ] Flag contributing conditions (schema constraints/tests/monitors) only after inspecting the corresponding evidence.

### 30.3. Quantifying Impact and Confidence Level

- [ ] List **affected record keys, affected entities, affected customer identities, findings, extra rows** using distinct grains.
- [ ] Measure **absolute delta** and **relative delta** with denominators/units; when source=0, apply N/A/undefined policy.
- [ ] One order with multiple findings remains one **distinct affected order**.
- [ ] Measure **confirmed affected time window** and **potential uninspected window** separately.
- [ ] If all runs have not been scanned, do not write "only one batch" when only one confirmed batch is observed.
- [ ] Use business product/lineage to find **registered downstream dependencies**.
- [ ] Use runtime audit/access traces to separate **observed accessed** from **registered but unverified**.
- [ ] Access service accounts do not automatically convert into end-user counts or business decision counts.
- [ ] If access logs are incomplete, keep `UNKNOWN_TELEMETRY_GAP`; do not infer confirmed not accessed.
- [ ] Report **reported metric discrepancy** separately from **cash/customer charge impact**.
- [ ] Mark actual financial/customer harm confirmed only with independent payment/settlement/decision evidence.
- [ ] For sampled investigations, do not extrapolate affected population without sampling frame/weights/uncertainty.
- [ ] Tag every number with `scope,run_id,as_of,unit,method,evidence_ref,confidence status`.
- [ ] Never invent arbitrary RCA confidence percentages without a calibrated model.
- [ ] Base severity on **criticality, confirmed/potential downstream consequences, duration, reversibility, privacy/compliance**, not USD amount alone.
- [ ] Separate `severity`, `quality gate`, and `release approval`.

### 30.4. Handling, Notification, and Recovery

- [ ] Assign owners for producer, ingestion, transformation, DQ validation, data product, consumer impact, and business approval.
- [ ] During triage, you may BLOCK if a critical contract FAIL is confirmed even before RCA finishes.
- [ ] Preserve raw/source/output/build/run evidence within permission/retention limits before making fixes.
- [ ] Containment requires approval; do not delete faulty tables or payment ledgers uncontrollably.
- [ ] Faulty published versions are **labeled invalid/retracted/corrected per policy** while preserving history.
- [ ] Inspect caches, materialized views, exports, and consumer decisions when usage evidence exists.
- [ ] If falling back to last-known-good, disclose **freshness/version and limitations**.
- [ ] Fix transforms at the right **source grain**, enforcing unique keys and content compare-on-conflict.
- [ ] Reprocess from immutable source snapshots under matching source/reference/as-of without mixing revisions.
- [ ] New correction versions carry `supersedes_run_id`, replay/reconciliation artifacts, and approval.
- [ ] Recheck **per-key identity/fidelity, aggregate units, required rules, evidence integrity, and scope**.
- [ ] Consumer notifications include versions, facts/unknowns, instructions, owners, and acknowledgments.
- [ ] Technical fix closure and **business exposure** closure may occur at different milestones.
- [ ] Preserve historical source SLA/incident records even after current output is fixed.
- [ ] Root cause, contributing conditions, and detection gaps have preventive actions with owners/due dates/verification.
- [ ] Do not close an incident solely on `test green` or green dashboards if critical downstream states remain wrong/unknown.

### 30.5. Monitoring, QA, and Access Control

- [ ] Include regression fixtures for 0/1/2+ shipments, amount duplicates, missing/extra source keys, and retries.
- [ ] Include tests for **per-key amount swaps** where totals stay constant while mappings are wrong.
- [ ] Include tests for **equal counts caused by missing+duplicate** to prevent false PASSes.
- [ ] Monitoring tracks `duplicate_group_n,extra_row_n,amount_delta,required-rule coverage,source coverage` at exact grain.
- [ ] Do not substitute `COUNT(DISTINCT order_id)` for source→target uniqueness checks.
- [ ] Alerts include evidence refs/owner/first-seen without pushing raw PII/customer details to broad channels.
- [ ] If monitor collectors go stale, report UNKNOWN rather than holding last-known-green as current.
- [ ] Golden/regression suites require expected negative failures, not just positive inputs.
- [ ] Test build/schema/reference/monitor query changes to catch regressions and change drift.
- [ ] Evidence artifacts enforce authentication/integrity, RBAC/ABAC, access audits, and retention/deletion controls.
- [ ] Grant customer/payment record details only to authorized personnel for legitimate purposes.
- [ ] Incident reports separate **confirmed items, inferences, unknowns, contradicting evidence, and approved decisions**.
- [ ] The RCA system supports closing/retaining incidents with **undetermined root causes** without fabricating certainty.
- [ ] Maintain a feedback loop: incident→new tests/monitor controls→release gate verification.

## 31. Key Takeaways

**Incident confirmation** is proving that a **data rule/contract was violated within the exact source, scope, version, and timestamp**; **root cause analysis** is testing plausible mechanisms, falsifying wrong hypotheses, and verifying where the defect first originated. **Business impact assessment** goes beyond counting errors: you must link faulty data to **data products, consumers, reports, decisions, or transactions** via corresponding evidence.

In the **DATA_QUALITY** module example, SQL and Java 17 both confirm **6 source orders yet 8 published rows**, orders O-101/O-104 duplicated, and **$700 reported as $980** (**overstatement $280, 40%**) in a simulated run. Yet **$280 in analytical discrepancy is not $280 in confirmed cash loss**; there are four service dependencies and only two service identities with observed access events. Precisely this distinction between **fact, hypothesis, potential exposure, and confirmed business consequence** makes an RCA report useful, actionable, and honest.

A trustworthy process follows this sequence: **authoritative manifest/source → verify identity, grain, and rules → prove source–target mismatch → bound time/lineage → quantify in right units and certainty tiers → approved containment → versioned fix/replay → verify downstream recovery → regression and preventive observability**. **You do not need to guess the cause to know an incident occurred; nor may you guess business consequences merely from seeing wrong numbers.**
