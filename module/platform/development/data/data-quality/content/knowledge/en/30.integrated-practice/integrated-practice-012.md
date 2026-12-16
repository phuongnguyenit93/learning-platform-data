# Product Evaluation Against Business Requirements and Improvement Planning

> **Chapter:** Integrated Practice  
> **Module:** DATA_QUALITY  
> **Context:** Evaluating data quality across completeness, validity, accuracy, consistency, uniqueness, and timeliness rather than merely checking format rules.  
> **Practice objective:** Step into the roles of Data Product, Data Steward, Finance, operations, and SQL/Java engineers to **evaluate a data product against its business contract**, not just read a PASS ratio; gather evidence sources, separate data defects from measurement failures, reach a publication decision, prioritize root causes, and build an improvement plan with owners, acceptance criteria, stop/rollback thresholds, and post-remediation monitoring.

This is a **self-contained capstone practice** with **synthetic data and thresholds for learning**. Numbers do not describe a real production system; `verified` sources in the fixture mean *assumed to carry sufficient evidence under the learning contract*, not endorsement of any external credential or ledger. Illustrative SQL and Java commands can run in an **isolated practice environment** after learner review; this document executes no live commands and issues no production reports.

## 1. Scenario: Data Product "Order–Payment Reconciliation"

### 1.1. Business Decisions the Product Must Support

An e-commerce platform builds `ORDER_PAYMENT_DAILY` for Finance and operations leadership. Each day, the product joins orders with payment intents, sealed settlement records from the payment processor, customer states, and pipeline arrival times. The product is used to:

1. Reconcile revenue across `PAID` orders and compile internal financial statements.
2. Detect orders with missing details, invalid statuses, amounts violating contract rules, or mismatches against the payment ledger.
3. Detect a single payment intent presented as **multiple sales transactions** when business evidence confirms only one transaction occurred.
4. Reconcile order state with payment state and customer reference under the pinned **snapshot/as-of** boundary.
5. Track data arrival latency, batch completeness, and report freshness.
6. Distinguish a **releasable data product** from a **staging dataset temporarily useful for investigation**.

A query like `SELECT SUM(amount_vnd) WHERE status='PAID'` can execute with flawless syntax yet return untrustworthy numbers if source orders are missing, a payment intent is double-counted, PAID records carry negative amounts, the ledger is unsealed, or PAID orders have voided payments.

### 1.2. Consumers and Impact of Bad Data

| Consumer | Uses Data For | Consequences of Bad Data |
| --- | --- | --- |
| Finance Controller | Closing revenue reports and reconciling payments. | Under/over-stated revenue, ledger adjustments, audit failures. |
| Revenue Operations | Tracking order performance. | Mis-prioritizing channels/products, slow customer responses. |
| Data Product Owner | Quality commitments and publishing the dataset. | Wrongful release or inability to explain discrepancies. |
| Customer Support | Resolving order/payment disputes. | Reporting wrong statuses, duplicate refunds. |
| DQ Platform/SRE | Monitoring rules, scans, and streams. | Dead DQ monitors faking "0 FAIL" reports. |
| Source/Payment Owner | Fixing upstream bugs and updating references. | Patching wrong sources, introducing compensating duplicates. |

**Controls here are stricter than an informational dashboard:** figures can impact financial accounting. The fixture's business requirements mandate tight release gates; even a 98% overall pass rate with one confirmed monetary discrepancy may **fail** acceptance.

### 1.3. Product Boundaries and Accountability

```mermaid
flowchart TD
    M["Producer expected-key manifest"] --> R["Raw order delivery ledger"]
    R --> C["Canonical orders by stable source revision"]
    L["Pinned payment ledger snapshot"] --> E["Expected rule instances"]
    U["Pinned customer registry snapshot"] --> E
    C --> E
    V["Rule catalog + source/reference versions"] --> E
    E --> W["SQL/Java evaluation executor"]
    W --> T["Trusted results + attempts + evidence"]
    E --> G["Expected-vs-actual reconciliation"]
    T --> G
    M --> G
    G --> P{"Business acceptance gates"}
    P -->|FAIL/U/missing| H["HOLD publication + incident actions"]
    P -->|All required gates met| O["Versioned approved product generation"]
    O --> D["Finance mart and consumer applied receipts"]
    H --> F["Source fix / ref readiness / replay"]
    F --> C
    D --> Q["Post-release monitoring and re-evaluation"]
```

Ownership is cleanly partitioned: producers own expected source keys; payment service owns payment truth; customer registry owns customer references; the DQ engine owns running checks and storing receipts; the product owner alongside Finance/risk owns release thresholds; consumers confirm applying the right generation. Never let one group fabricate another group's evidence.

### 1.4. Four Questions This Lesson Answers

1. **Does it meet business obligations?** What metric, target, grain, and acceptance deadline govern each business requirement?
2. **Are measurements trustworthy?** Are expected sources and expected checks complete, with P/F/U/N/A and measurement gaps separated and reconciled?
3. **Can we release?** If not, which gates fail; is an approved constrained release viable or must it HOLD?
4. **What should we fix first and how do we prove impact?** Owners, root causes, remediation, criteria, deadlines, cost/impact, re-evaluation, consumer proof, and recurrence guards.

## 2. Read Business Requirements Before Writing Rules

### 2.1. Business Requirements Form the Product Contract

The requirements below are **assumed approved by Finance, the Data Product Owner, and the Risk Owner for this lab**. Never treat illustrative thresholds as universal standards for all financial systems.

| ID | Business Requirement | Metric or Evidence | Target and Handling |
| --- | --- | --- | --- |
| BR-01 | Lose zero orders from the daily manifest. | Unique canonical arrived / verified expected source keys plus set difference. | **100%** by cutoff to publish the final reconciliation release. |
| BR-02 | Every mandatory check must have a trusted result. | Trusted matching evaluations / expected evaluable checks, with version/receipt proof. | **100%**; MISSING/STALE/technical errors mandate HOLD/retry. |
| BR-03 | Orders must have customer IDs and valid domain statuses. | Customer required and status domain outcomes. | **0 HARD FAIL**; N/A does not apply to required fields. |
| BR-04 | PAID orders must have amount VND > 0. | Conditional amount rule over verified PAID orders. | **0 HARD FAIL**; U applicability keeps HOLD. |
| BR-05 | PAID amounts must match payment truth. | Amount vs pinned sealed payment ledger with aligned currency/scale/transaction. | **0 confirmed mismatches**, **0 unresolved U** at publication. |
| BR-06 | PAID orders must be proven CAPTURED. | Status consistency against authoritative payment state as-of. | **0 confirmed inconsistencies**, **0 unresolved U**. |
| BR-07 | Each payment intent represents at most one sales order within approved scope. | Verified duplicate groups, distinct business/payment keys. | **0 confirmed sales duplicates**; transport replay does not count as business duplicate. |
| BR-08 | Customer reference is valid at knowledge-as-of. | As-of customer lookup backed by registry completeness/readiness proof. | **0 confirmed orphans**, **0 unresolved U**. |
| BR-09 | Orders reach pipeline within 15 min of event time. | First trusted arrival − event timestamp. | Applicable pass share **≥98%**, and clock-U must be investigated/approved. |
| BR-10 | Consumers read the exact approved published generation. | Required consumer applied-generation receipts and reconciliation. | **100% required consumers**, not just DB write success. |
| BR-11 | Report is explainable with clear ownership. | Issue/rule/source/ledger versions, owner, evidence, waivers. | Every HARD defect has an incident/owner and remediation. |

**Decision precedence:** BR-01 through BR-08 plus BR-10 are **release gates** and must never be replaced by an average DQ score. BR-09 is an SLO target carrying alerts or approved exceptions per product policy, yet late arrivals never waive other gates. BR-11 enforces governance accountability.

### 2.2. Requirement Versioning and Interpretation

```yaml
data_product_contract:
  product_id: "ORDER_PAYMENT_DAILY"
  version: "contract-v1"
  tenant: "T1"
  source_system: "ORDER_API"
  batch_id: "B20261210"
  currency: "VND"
  source_manifest_id: "MANIFEST-20"
  source_cutoff: "2026-12-10T10:00:00+07:00"
  source_snapshot_id: "ORDERS-S1"
  payment_snapshot_id: "PAYMENT-R1"
  customer_snapshot_id: "CUSTOMER-R1"
  ruleset_version: "dq-rules-v1"
  policy_version: "product-policy-v1"
  expected_logical_order_keys: 20
  required_consumers:
    - "FINANCE_MART"
    - "REVENUE_DASHBOARD"
  publication_mode: "HOLD_UNTIL_GATES_PASS"
  assumption: "synthetic verified manifests and reference snapshots"
```

In real systems, `manifest_id` and `snapshot_id` must carry signed/checkpointed provenance and verified as-of completeness. Version strings in this YAML are **synthetic fixture values**, not proof that an external service sealed anything.

### 2.3. Distinguish Business Validity from Technical Parsing

JSON can parse cleanly with properly typed numeric fields while a negative or ledger-mismatched PAID amount still violates **validity/accuracy**. A string customer ID absent from the master registry is a **referential** defect; an order redelivered twice does not create a duplicate business transaction. Two unarrived source events cannot be caught by `WHERE customer_id IS NULL` over already-arrived rows.

### 2.4. Measurement Units and Denominators per Requirement

| Check | Grain | Appropriate Denominator |
| --- | --- | --- |
| Source coverage | Verified expected logical order ID. | 20 source keys, including unarrived ones. |
| Rule coverage | Expected evaluation keys across 18 canonical arrivals × 8 rules. | 144 expected rule instances. |
| Customer completeness | 18 canonical orders. | 18, not 19 raw deliveries. |
| Amount validity | 14 confirmed PAID; known non-PAID are N/A. | 14 confirmed applicable PAID rows. |
| Amount accuracy | PAID orders with complete payment truth evidence. | P+F=13 in fixture; U and N/A reported separately. |
| Payment consistency | PAID orders with complete state evidence. | P+F=13 in fixture; U reported separately. |
| Uniqueness | Verified payment intent / order business scope. | 14 PAID, including one confirmed later duplicate. |
| Customer referential | Orders with verified reference readiness. | P+F=16, two distinct U cases. |
| Timeliness | Canonical orders with usable event/first-arrival timestamps. | P+F=17, one clock U. |
| Consumer adoption | Required consumers × product generation. | Two consumers, though no new generation released yet. |

**There is no single 144 denominator for all quality rates.** Conditional rules emit `P/F/U/N/A` with differing applicability sets. When `P+F=0`, the pass rate is not estimable—never default to 100%.

### 2.5. Storing "Insufficient Evidence" and "Not Applicable"

A status outside the domain ⇒ status rule FAIL, while PAID-only rules return `INSUFFICIENT_DATA` because PAID vs non-PAID status is unknown. `NOT_APPLICABLE` holds only when non-PAID status is proven. Unsealed payment snapshots yield `U` for amount accuracy; a worker timing out before writing a decision yields a **technical failure/MISSING_RESULT**, not data-level `U`.

## 3. Sample Data Profile and Source-of-Truth Assumptions

### 3.1. Three Record Layers Never to Conflate

| Layer | Count | Meaning |
| --- | ---: | --- |
| Producer manifest | **20** expected source keys `O01..O20`. | Source obligation by cutoff, including unarrived O19/O20. |
| Raw transport | **19** deliveries. | At-least-once delivery; O04 was redelivered once. |
| Canonical logical orders | **18** orders `O01..O18`. | One source-authoritative revision per logical order ID. |
| Truly missing logical orders | **2** (`O19,O20`). | Source gap, not fabricated row-level FAILs. |
| Verified duplicate business payment | **1 later record** (O17 vs O08). | Two distinct logical order IDs sharing one payment intent confirmed as duplicate sales. |

`Raw delivery replay` and `business duplicate` differ: O04 was delivered twice with the **same order ID, revision, and payload**; O08 and O17 have **two order IDs** sharing a payment intent whose contract confirms only one sales transaction, making O17 a duplicate.

### 3.2. Key Fields

```text
Order:
 tenant_id, source_system, batch_id,
 order_id, source_revision,
 customer_id, order_status,
 amount_vnd, payment_intent_id,
 event_at, first_ingested_at,
 producer_partition, source_sequence

Payment truth:
 payment_intent_id, captured_amount_vnd,
 payment_state, snapshot_id, snapshot_readiness

Customer truth:
 customer_id, existed_asof, snapshot_id, readiness

Expected:
 manifest_id, expected_order_id, producer_epoch,
 cutoff, signed/verified source evidence
```

Represent synthetic VND amounts with `NUMERIC(18,0)` in PostgreSQL and `BigDecimal` in Java; production must specify decimal precision, refunds, taxes, rates, FX, partial captures, multi-currency, and transaction truth per the business contract.

### 3.3. 18 Canonical Orders

| ID | Status | Customer | Amount VND | Payment Intent | Arrival Lag | Scenario |
| --- | --- | --- | ---: | --- | ---: | --- |
| O01 | PAID | C01 | 100 | PI01 | 2 min | Passes all checks. |
| O02 | PAID | C02 | 200 | PI02 | 3 min | Passes all checks. |
| O03 | PAID | `" "` | 150 | PI03 | 4 min | Customer required FAIL; reference lacks key. |
| O04 | PAID | C04 | 80 | PI04 | 1 min | Has **one replay delivery**, not a business duplicate. |
| O05 | PAID | C05 | **−20** | PI05 | 6 min | PAID amount validity FAIL even though ledger matches −20. |
| O06 | PENDING | C06 | 60 | PI06 | 2 min | Conditional PAID checks not applicable. |
| O07 | PAID | C07 | 90 | PI07 | 4 min | Sealed registry lacks C07 ⇒ referential FAIL. |
| O08 | PAID | C08 | 110 | **PI08** | 3 min | Original business order for payment intent PI08. |
| O09 | PAID | C09 | **130** | PI09 | 2 min | Payment ledger records **120** ⇒ accuracy FAIL. |
| O10 | PAID | C10 | 140 | PI10 | **25 min** | Timeliness FAIL. |
| O11 | PAID | C11 | 75 | PI11 | 3 min | Payment truth state `VOIDED` ⇒ consistency FAIL. |
| O12 | PAID | C12 | 95 | PI12 | **−2 min** | Clock integrity U; never default to on-time PASS. |
| O13 | REFUNDED | C13 | −40 | PI13 | 6 min | PAID-only checks verified N/A. |
| O14 | PAID | C14 | 105 | PI14 | 3 min | Customer reference **unsealed** ⇒ referential U. |
| O15 | CANCELLED | C15 | 0 | PI15 | 5 min | PAID-only checks verified N/A. |
| O16 | PAID | C16 | 115 | PI16 | **18 min** | Payment ledger unsealed ⇒ accuracy/state U; timeliness FAIL. |
| O17 | PAID | C08 | 110 | **PI08** | 1 min | Verified later business duplicate ⇒ uniqueness FAIL. |
| O18 | **UNKNOWN_CODE** | C18 | 125 | PI18 | 5 min | Status domain FAIL; conditional PAID rules U. |
| O19,O20 | **No raw record** | — | — | — | — | Source missing per manifest. |

In the fixture, `PI03` exists and has payment state CAPTURED, yet a blank customer violates the required-field rule; `PI05` has amount −20 and CAPTURED, demonstrating that **cross-source reconciliation accuracy** and **amount sign validity** are independent checks. `PI11` matches amount 75 yet has state VOIDED, demonstrating that amount agreement **does not prove payment consistency**.

### 3.4. Reference Source Contracts

- **Payment snapshot `PAYMENT-R1`:** sealed/verified for ordinary payment intents; `PI09` amount is 120, `PI11` state is VOIDED, and `PI16` has no authoritative amount/state at cutoff (contract returns `U`). For O08/O17 sharing `PI08`, transaction authority confirms only **one** sale should exist, not two valid transactions.
- **Customer snapshot `CUSTOMER-R1`:** C01..C18 (except C07) are confirmed present as-of, **except C14** whose reference shard is unsealed and thus returns `U` instead of FAIL. Blank customer O03 lacks a lookup key ⇒ dependent rule returns `U`.
- **Producer manifest `MANIFEST-20`:** expected source IDs O01..O20 are treated as verified; O19/O20 lack canonical events. Never fabricate NULL-field defects for two unarrived records.
- **First arrival source:** `event_at` and `first_ingested_at` reflect post-canonicalization evidence; O04 replay never alters first trusted arrival.
- **Business uniqueness:** group `PI08={O08,O17}` is a **confirmed duplicate sale** under the fixture rule; in practice, one payment intent may back legitimate partial captures or retries, so semantics must be proven before FAILing.

### 3.5. Observed Money Totals Are Not Ready for Release

```text
SUM(amount_vnd) across 18 canonical orders: 1,625 VND
SUM(amount_vnd) across 19 raw deliveries:   1,705 VND
    O04 transport replay contributes +80

SUM(amount_vnd) for 14 PAID canonical:       1,480 VND
if merely excluding confirmed O17 duplicate:
    1,480 - 110 = 1,370 VND (still NOT approved)
```

Neither `1,480` nor `1,370 VND` is **certified revenue**: O05 is negative, O09 mismatches the ledger, O11 is VOIDED, O16 lacks payment truth, and O19/O20 are missing from the source. Dropping O17 resolves only one uniqueness defect without satisfying the other release gates. Never publish a "clean revenue" number by filtering out all FAIL rows and forgetting expected source keys.

### 3.6. ID-Based Sharding Applies Only to Independent Checks

Using `partition_id = numeric_order_id mod 4`:

| Shard | Expected | Canonical Arrived | Raw Deliveries | Missing |
| --- | ---: | ---: | ---: | --- |
| p0 | 5 | 4 | 5 | O20 |
| p1 | 5 | 5 | 5 | — |
| p2 | 5 | 5 | 5 | — |
| p3 | 5 | 4 | 4 | O19 |
| **Total** | **20** | **18** | **19** | **2** |

O04 replay in p0 pushes raw=5 while canonical=4, hiding missing O20 if you compare only **raw count vs expected count**. A sound source inventory compares **sets of logical keys**. For sequence-dependent rules, never shard arbitrarily by order ID if it breaks producer ordering; use keyed sequences or boundary state with proof.

## 4. Rule Catalog Spanning All Six Quality Dimensions

### 4.1. Eight Rules Across 18 Canonical Orders

Each arrived canonical order generates **8 expected evaluation keys**. Having a rule registered does not mean it applies everywhere: each rule emits P/F/U/N/A per business applicability.

| Rule ID @version | Dimension | Rule | Severity |
| --- | --- | --- | --- |
| `CUSTOMER_REQUIRED@1` | **Completeness** | Customer ID non-NULL/non-blank per normalization contract. | HARD |
| `STATUS_DOMAIN@1` | **Validity** | Status in PAID/PENDING/REFUNDED/CANCELLED. | HARD |
| `PAID_AMOUNT_POSITIVE@1` | **Validity** | Confirmed PAID orders require amount VND > 0; non-PAID N/A; unknown status U. | HARD |
| `PAYMENT_AMOUNT_MATCH@1` | **Accuracy** | Confirmed PAID orders match sealed authoritative payment ledger amount. | HARD |
| `PAYMENT_STATE_ALIGNED@1` | **Consistency** | Confirmed PAID orders correspond to payment state CAPTURED. | HARD |
| `PAYMENT_INTENT_UNIQUE@1` | **Uniqueness** | One payment intent yields one sale in verified scope; O17 duplicates O08. | HARD |
| `ARRIVAL_WITHIN_15M@1` | **Timeliness** | First arrival lag 0..15 min; negative lag yields U_CLOCK. | SOFT + investigation |
| `CUSTOMER_EXISTS_ASOF@1` | **Consistency/Referential** | Known Customer ID matches authoritative as-of registry. | HARD |

The six dimensions span multiple controls: completeness covers both required customer and source key presence; uniqueness covers both raw dedup and business payment intents; timeliness covers both event lag and publication deadlines; accuracy cannot be inferred from domain or sign checks. A full production system tracks per-dimension metric catalogs, owners, and independent truths; this fixture illustrates a verifiable subset.

### 4.2. Conditional Rules and U/N/A Cases

| Scenario | STATUS_DOMAIN | PAID_AMOUNT | PAYMENT_AMOUNT_MATCH | PAYMENT_STATE_ALIGNED | PAYMENT_INTENT_UNIQUE |
| --- | --- | --- | --- | --- | --- |
| PAID, ledger ready | P | P or F | P or F | P or F | P or F |
| PENDING/REFUNDED/CANCELLED | P | N/A | N/A | N/A | N/A |
| UNKNOWN_CODE | F | U | U | U | U |
| PAID, payment snapshot unsealed | P | P or F | U | U | P or F if business intent index verified |

`U` means **the rule ran cleanly yet lacks data evidence**. `MISSING_RESULT` means **no trusted evaluation result exists**, e.g. worker timeout or stale result. For `UNKNOWN_CODE` status, never classify PAID-only rules as N/A because exclusion is unproven.

### 4.3. Per-Rule Oracle (Assuming Complete Worker Receipts)

| Rule | PASS | FAIL | U | N/A | Total Expected |
| --- | ---: | ---: | ---: | ---: | ---: |
| CUSTOMER_REQUIRED | 17 | 1 | 0 | 0 | 18 |
| STATUS_DOMAIN | 17 | 1 | 0 | 0 | 18 |
| PAID_AMOUNT_POSITIVE | 13 | 1 | 1 | 3 | 18 |
| PAYMENT_AMOUNT_MATCH | 12 | 1 | 2 | 3 | 18 |
| PAYMENT_STATE_ALIGNED | 12 | 1 | 2 | 3 | 18 |
| PAYMENT_INTENT_UNIQUE | 13 | 1 | 1 | 3 | 18 |
| ARRIVAL_WITHIN_15M | 15 | 2 | 1 | 0 | 18 |
| CUSTOMER_EXISTS_ASOF | 15 | 1 | 2 | 0 | 18 |
| **Total** | **114** | **9** | **9** | **12** | **144** |

\[
114 + 9 + 9 + 12 = 144 = 18 \times 8.
\]

**This is the business-outcome oracle when all eight rule instances per arrived record evaluate successfully.** If the executor has not run, trusted result count=0 and MISSING_RESULT=144; never copy this oracle into "actual results." Release requires an actual ledger matching all expected source/rule/reference versions.

### 4.4. Violation Matrix by Logical Order

| Order | FAIL | Notable U | Classification |
| --- | --- | --- | --- |
| O03 | CUSTOMER_REQUIRED | CUSTOMER_EXISTS_ASOF | HARD invalid source. |
| O05 | PAID_AMOUNT_POSITIVE | — | HARD validity. |
| O07 | CUSTOMER_EXISTS_ASOF | — | HARD referential. |
| O09 | PAYMENT_AMOUNT_MATCH | — | HARD accuracy. |
| O10 | ARRIVAL_WITHIN_15M | — | SOFT late. |
| O11 | PAYMENT_STATE_ALIGNED | — | HARD consistency. |
| O12 | — | ARRIVAL_WITHIN_15M | Clock-U, soft investigation. |
| O14 | — | CUSTOMER_EXISTS_ASOF | HARD dependency U, HOLD. |
| O16 | ARRIVAL_WITHIN_15M | PAYMENT_AMOUNT_MATCH, PAYMENT_STATE_ALIGNED | HARD dependency U + SOFT late, HOLD. |
| O17 | PAYMENT_INTENT_UNIQUE | — | HARD business uniqueness. |
| O18 | STATUS_DOMAIN | PAID_AMOUNT, AMOUNT_MATCH, STATE_ALIGNED, INTENT_UNIQUE | HARD status fail + dependent U. |

There are **9 unique orders with at least one FAIL**: O03, O05, O07, O09, O10, O11, O16, O17, O18; having **9 FAIL rule instances** in this fixture is purely *coincidental*, not a general identity. Whenever one record fails two rules, FAIL instances exceed unique bad records. Never build dashboards relying on two accidentally equal numbers.

### 4.5. Sample Denominators and Scoped Conclusions

\[
\mathrm{SourceCoverage}=\frac{18}{20}=90\%.
\]

\[
\mathrm{EvaluatorCoverage}=\frac{144}{144}=100\%\quad
\text{if trusted receipts are complete}.
\]

\[
\mathrm{CustomerRequiredPass}=\frac{17}{18}
\approx94.44\%.
\]

\[
\mathrm{PaidAmountValidPass}=\frac{13}{13+1}
\approx92.86\%.
\]

\[
\mathrm{AmountAccuracyPass}=\frac{12}{12+1}
\approx92.31\%.
\]

\[
\mathrm{TimelinessPass}=\frac{15}{15+2}
\approx88.24\%.
\]

100% evaluator coverage **does not** turn 90% source coverage into PASS. Accuracy pass ≈92.31% covers only the 13 PAID orders with full evidence; U/N/A and missing sources must stay visible. The timeliness rate does not mean 88.24% of payments settled successfully.

### 4.6. QA Labels Must Include Incomplete Measurement States

A full result record can expose:

```text
DATA_OUTCOME: PASS | FAIL | INSUFFICIENT_DATA | NOT_APPLICABLE
EXECUTION_STATE: SUCCEEDED | RETRYABLE_FAILURE | PERMANENT_FAILURE
COLLECTION_STATE: MATCHING_TRUSTED | MISSING_RESULT |
                  STALE_RESULT | DUPLICATE_CONFLICT
PRODUCT_DECISION: ACCEPT | ACCEPT_WITH_ALERT | QUARANTINE |
                  HOLD | REJECT_PUBLICATION | APPROVED_RELEASE
```

Never flatten everything into a single `isValid` Boolean. `SUCCEEDED + FAIL` means the rule ran properly and found violating data; timeouts never emit data FAILs, and proven `NOT_APPLICABLE` is totally different from `MISSING_RESULT`.

## 5. Product Verdict Based on Business Acceptance Gates

### 5.1. Average Scores Never Replace Release Gates

A team might propose an overall score:

\[
\mathrm{NaiveScore}=\frac{114}{144}=79.17\%.
\]

This score is **not the rate of clean data**, because the denominator includes 12 N/A and 9 U, the six dimensions carry unequal risk, and two source keys are missing. Even `114/(114+9)=92.68%` measures only PASS share over **decided P/F rule instances** and cannot replace business rule-specific gates. One monetary accuracy FAIL is never offset by dozens of status/domain PASSes.

### 5.2. Requirements → Evidence → Verdict Matrix

| Requirement | Fixture Evidence | Target | Verdict |
| --- | --- | --- | --- |
| BR-01 Source completeness | 18/20=90%, O19/O20 missing. | 100% | **Failed** |
| BR-02 Measurement completeness | 144/144=100% **assuming 144 receipts persisted**. | 100% | Passes in **complete oracle**; unverified as actual if ledger empty. |
| BR-03 Required/domain | O03 blank customer, O18 invalid status. | 0 HARD FAIL | **Failed** |
| BR-04 PAID amount validity | O05 amount −20. | 0 HARD FAIL | **Failed** |
| BR-05 Payment amount accuracy | O09 130 vs sealed ledger 120; O16 U. | 0 F, 0 unresolved U | **Failed** |
| BR-06 Payment-state consistency | O11 PAID/VOIDED; O16 U. | 0 F, 0 unresolved U | **Failed** |
| BR-07 Business uniqueness | O17 confirmed duplicate of PI08 sale. | 0 duplicate sales | **Failed** |
| BR-08 Customer reference | O07 confirmed orphan, O03/O14 U. | 0 F, 0 unresolved U | **Failed** |
| BR-09 Arrival timeliness | 15 P / 2 F / 1 U; applicable 88.24%. | ≥98%, clock U investigated | **Failed** |
| BR-10 Required consumers | No approved product generation exists for consumers to apply. | Applied generation proof | **Unmet / release not reached** |
| BR-11 Ownership/evidence | Cases unresolved in fixture. | Each issue has owner, evidence | **Needs setup** |

**Verdict:** `PRODUCT_DECISION=REJECT_PUBLICATION` for the daily data product under `contract-v1`. Teams may still create an **investigative quarantine table** with watermarks/snapshots labeled `NOT_APPROVED_FOR_FINANCIAL_REPORTING` under ACLs without pushing to downstream finance. Never call filtering to "PASS rows only" a valid publication.

### 5.3. Row-Level and Product-Level Policy Rules

In this fixture:

- HARD FAIL across required/domain/amount/accuracy/state/uniqueness/reference ⇒ `QUARANTINE` the row while preserving evidence from all other rules.
- No HARD FAIL yet HARD U lacking payment/customer proof ⇒ `HOLD_FOR_EVIDENCE`.
- Only SOFT arrival FAIL/U_CLOCK with no HARD issues ⇒ `ACCEPT_WITH_ALERT` per the lesson's policy assumption, while investigating clock U.
- Zero defects or unknowns across all eight rules ⇒ `ACCEPT` for **row-level staging decision**.
- Product-level source coverage <100%, unresolved HARD issues, or missing expected trusted checks ⇒ **REJECT_PUBLICATION**, regardless of row-level ACCEPTs.

### 5.4. Counting Policy Actions by Precedence

| Row Action | Logical Orders | Count |
| --- | --- | ---: |
| QUARANTINE | O03, O05, O07, O09, O11, O17, O18 | **7** |
| HOLD_FOR_EVIDENCE | O14, O16 | **2** |
| ACCEPT_WITH_ALERT | O10, O12 | **2** |
| ACCEPT | O01, O02, O04, O06, O08, O13, O15 | **7** |
| **Total canonical arrivals** | O01..O18 | **18** |

O16 carries both lateness FAIL and accuracy/state U, so it stays **HOLD** rather than moving to `ACCEPT_WITH_ALERT` just because timeliness is SOFT. O18 status FAIL plus four conditional U stays **QUARANTINE**, while preserving U to track unproven applicability checks. O03 customer FAIL + reference U stays quarantined. **A single row action never erases other rule observations.**

### 5.5. Why Revenue Cannot Be Finalized by Filtering Errors

Taking the 14 PAID orders totaling 1,480 VND:

- Excluding O17 (duplicate) leaves 1,370 VND, yet O05 is negative, O09 differs from the ledger, O11 is VOIDED, and O16 is unsealed.
- Filtering out O05/O09/O11/O16 drops **unresolved business events** while two expected keys O19/O20 remain missing. That subset is an **under-investigation subpopulation**, not period revenue.
- Changing O09=120, O05=20, or faking O11 state CAPTURED without approved source corrections is **data fabrication**.
- Deleting every `U` row introduces a new source completeness gap and financial reconciliation error.

Approved revenue requires a complete verified source manifest, authoritative payment truth, revision-tracked corrections, rule receipts/reconciliation, policy approvals, and downstream applied-generation proof.

### 5.6. Is Partial Release Permitted?

Only when the product contract **explicitly permits it** and Finance/risk sign off:

```text
partial publication proposal:
  eligible_scope: verified unaffected partitions only
  excluded_scope: O03,O05,O07,O09,O11,O14,O16,O17,O18
  unresolved_source: O19,O20
  required disclosure: incomplete coverage and unknown amounts
  metric_version: partial-v1
  forbidden_use: final financial settlement
  expiry: explicit
  business_approver: required
  consumer_apply_scope: controlled
```

Under current `contract-v1`, **no blanket waiver** permits financial settlement; the default verdict remains `REJECT_PUBLICATION`. Any partial-release proposal must name the approver, permitted consumers, scope, residual risk, expiry, and rollback terms, never presenting partial totals as complete totals.

### 5.7. Separating "Target Ratio Met" from "Evidence Complete"

BR-09's 98% timeliness must be measured on source event time / first trusted arrival, not worker completion time. O12's negative lag must preserve clock U—never pass `-2≤15`. When a rule lacks a trusted result, it must never enter P/F/U/N/A; it emits `MISSING_RESULT`. If expected=144 with 143 matching receipts + 1 stale receipt, coverage is **143/144**, regardless of physical row count 144.

### 5.8. Re-Acceptance Criteria After Remediation

A `contract-v1` rerun qualifies for publication only when:

1. O19/O20 gain authoritative source records or a verified manifest revision proves they were not truly expected; never shrink the denominator arbitrarily.
2. Every HARD FAIL is corrected by the source owner or resolved via an approved business exception with zero unresolved conflicts.
3. O14/O16 dependent references are sealed/verified; O18 status is resolved to determine conditional applicability.
4. Expected rule catalog/instances for the **new canonical source generation** are completely rebuilt and matched 100% by trusted receipts.
5. Timeliness meets the 98% gate or carries a versioned/scoped/approved exception per policy.
6. Required consumers receive and apply the approved final generation, and Finance signs off on reconciliation against source truth.

These are **acceptance criteria**, not a promise that every defect will vanish within a short window.

## 6. Prioritizing Issues by Business Risk and Actionability

### 6.1. Severity Differs from Frequency

A single monetary mismatch can harm Finance far worse than ten 1–2 minute arrival warnings. Evaluate at least:

| Evaluation Axis | Question |
| --- | --- |
| Impact | Does it distort money, customer rights, compliance, or critical decisions? |
| Reach | How many source keys, payment intents, customers, and consumers are impacted? |
| Confidence | Is the defect confirmed by independent truth or merely suspected / U? |
| Reproducibility | Do source revision, rule version, reference snapshot, and evidence reproduce it? |
| Urgency | Proximity to Finance cutoff, data SLA, or downstream reconciliation? |
| Recurrence | Are there signs the root cause keeps generating errors across batches? |
| Fix cost/risk | Could source edits or replays multiply side effects or mix versions? |

Never use a weighted average score to **justify** releasing when hard gates fail. Priority scores guide **triage ordering**, never override release decisions.

### 6.2. Illustrative Issue Register

| Issue ID | Finding | Classification / Impact | Proposed Owner | Priority |
| --- | --- | --- | --- | --- |
| INC-01 | O19,O20 lack source data. | Source completeness; totals incomplete. | Order producer / SRE | **P0** |
| INC-02 | O09 amount 130 vs payment 120. | Confirmed monetary accuracy failure. | Payment/Order source + Finance | **P0** |
| INC-03 | O11 PAID yet VOIDED. | Confirmed consistency defect, revenue overstatement risk. | Payment service + Finance | **P0** |
| INC-04 | O08/O17 share PI08 as confirmed duplicate. | Uniqueness defect, double-counted sale risk. | Order producer + Ledger owner | **P0** |
| INC-05 | O05 PAID amount −20. | Validity / contract defect. | Order producer | **P1** |
| INC-06 | O03 blank customer. | Required-field completeness. | Order API owner | **P1** |
| INC-07 | O07 customer C07 absent from verified registry. | Referential integrity. | Customer registry + Order owner | **P1** |
| INC-08 | O18 UNKNOWN_CODE. | Domain evolution / schema contract. | Order API + Product owner | **P1** |
| INC-09 | O14 customer reference unsealed. | Dependent rule U; no truth yet. | Customer CDC / reference owner | **P1** |
| INC-10 | O16 payment reference unsealed and arrived late. | Accuracy/state U + timeliness FAIL. | Payment CDC + Ingestion SRE | **P1** |
| INC-11 | O10 late 25 min, O12 clock -2 min. | Timeliness / clock monitoring. | Ingestion SRE + Producer time owner | **P2** |

One incident can group multiple rows sharing a root cause or split differing impacts. These Issue IDs are **triage suggestions**, not a claim that 9 FAIL instances equal 11 independent root causes. Confirming root causes demands investigating producer logs, payment CDC, reference readiness, deploys, clocks/offsets, dedup, and downstream lineage.

### 6.3. P0/P1/P2 Are Response Schedules, Not "Known Solutions"

- **P0:** Block invalid financial or incomplete releases; open incidents, contain blast radius, preserve evidence, confirm authority, assess downstream impact, and plan corrective generation.
- **P1:** Restore contracts/registries/readiness and re-evaluate dependent rules; fix blockers holding back release.
- **P2:** Investigate clock/lag drift, strengthen observability, automate triage, and reduce recurrence. If a clock defect affects legal/tax timestamps, risk owners may escalate it to P0/P1.

Never assume raising issue severity alters P/F/U/N/A: **severity is business policy**, whereas outcomes reflect rule evidence.

### 6.4. Verify Root Causes Instead of Hand-Patching

| Symptom | Hypothesis to Test | Evidence to Collect |
| --- | --- | --- |
| O19/O20 missing | Producer gap, lost event, wrong cutoff, stale manifest, blocked partition. | Source sequences/checkpoints, verified expected manifest, broker offsets, replay ledger. |
| O09 mismatch | Amount transform bug, price unit, rounding/FX, asynchronous payment adjustment. | Signed payment ledger amount, source payload revision, currency/rate versions. |
| O11 VOIDED | Status sync race, reversed capture, delayed CDC, state transition bug. | Payment event sequence, valid-time, and latest sealed state at cutoff. |
| O17 duplicate | Duplicate order creation, reused payment intent, legitimate split vs bug. | Payment intent contract, order creation lineage, authoritative transaction IDs. |
| O14/O16 U | Incomplete reference snapshot, unsealed partition, dependency timeout. | Readiness/checkpoints, missing region/partition, execution attempts. |
| O12 clock U | Clock drift, timezone parsing bug, producer timestamp skew. | NTP/producer clocks, source timestamp provenance, ingestion times. |

Never repair upstream bugs by patching the final mart directly; remediation must fix the **authoritative source** and replay/reconcile all dependent data products.

### 6.5. Simple Ranking Within the Same Priority Tier

Teams can record:

```text
impact severity     : S1/S2/S3/S4
evidence confidence : CONFIRMED / INSUFFICIENT / SUSPECTED
affected source set : verified logical keys
deadline             : cutoff/customer commitment
fix feasibility      : reversible / unknown / high risk
recurrence           : repeated root cause / one-off
business gate        : HARD / SOFT
```

Within P0, prioritize containment causing the **least further damage**; never drop an issue because `confidence=INSUFFICIENT`—pivot it to gathering missing reference/measurement evidence. Unpriced costs or risks must be flagged explicitly rather than entered as 0.

## 7. 0–90 Day Improvement Plan with Owners and Acceptance Criteria

### 7.1. Required Shape of an Actionable Workstream

Each workstream specifies:

```text
workstream_id
business requirement IDs
current defect / baseline value
source of truth and evidence gap
impact/risk/severity
action and owner (source vs DQ vs consumer)
target outcome and acceptance metric
expected source/rule/consumer population
dependencies and timeline (business approved)
rollback/waiver/escalation
verification method and reviewer
cost / effort range / uncertainty
post-release monitoring and recurrence criterion
```

Saying "improve quality to 99%" is **not a plan** without specifying 99% of which denominator, hard gate rules, who executes the fix, when source/ref truth seals, and how consumers verify receipt.

### 7.2. Phase 0 — Immediate Containment During Evaluation

| Action | Responsible | Completion Evidence |
| --- | --- | --- |
| Set product `HOLD/REJECT_PUBLICATION`; block Finance FINAL generation. | Data Product Owner + Finance owner | Release gate record/version and consumer deny-list/ACL. |
| Freeze source/ledger/reference snapshots and preserve raw delivery traces. | DQ/SRE + source owners | Manifest checksum, source revision, 19 raw / 18 canonical count. |
| Log issue register, owners, severities, SLAs, and impacted scope. | Data Steward | 11 illustrative issue groups with owners and evidence requests. |
| Preserve authoritative payment facts O09/O11/O17 without hand-patching totals. | Payment owner + Finance | Ledger/payment snapshots, source event history. |
| Tag staging reports `NOT_APPROVED_FOR_FINANCIAL_REPORTING`. | Product owner | Consumer ACLs and notification receipt. |

**Containment exit criteria:** downstream never consumes 1,480/1,370 as verified revenue, retries never erase upstream evidence, and root-cause owners are assigned.

### 7.3. Phase 1 — Business Days 1–7: Restore Evidence and Source Authority

| Workstream | Scope | Responsible / Accountable | Acceptance Criteria |
| --- | --- | --- | --- |
| WS-SOURCE | O19/O20; manifest/offsets, authoritative replay if needed. | Order Producer / Product Owner | Verified expected−arrived=0 or approved manifest revision without arbitrary denominator cuts. |
| WS-PAYMENT | O09/O11/O17; payment truth and status/capture lineage. | Payment Owner / Finance | Every issue holds an approved correction/exception and exact payment reconciliation. |
| WS-CONTRACT | O03/O05/O18; required fields, domain, positive PAID amount. | Order API / Source Owner | 0 HARD FAIL in impacted cohort plus regression tests for unknown/malformed inputs. |
| WS-REFERENCE | O07/O14/O16; customer/payment snapshots/readiness. | Registry/CDC / DQ Steward | References sealed or explicit U escalation; zero fabricated orphans. |
| WS-TIME | O10/O12/O16; event/arrival clock provenance. | Ingestion SRE / Producer | Clock diagnosis, first arrival proof, bounded late alerts. |

**Never** mistake "code deployed" for remediation complete. Completion requires authoritative source fixes or verified evidence, full re-evaluation, and an accepted consumer repair plan.

### 7.4. Phase 2 — Days 8–30: Source Contracts and Measurement Automation

| Code | Improvement | Acceptance Metric |
| --- | --- | --- |
| WS-GATE | Producer CI & ingestion schema/business contracts. | Zero new blank customer, illegal status, or non-positive PAID rows in certified regression suite; missing-source alerts active. |
| WS-RULES | Versioned 8-rule catalog, documented applicability, SQL/Java parity. | Golden fixture P114/F9/U9/N12, 144 expected, zero silent missing results. |
| WS-LEDGER | Durable expected/attempt/trusted result ledgers with idempotent retries. | 1 authoritative result per check/generation; stale/conflict detection; forced timeout test passes. |
| WS-REF | Reference snapshot readiness/fencing/as-of and payment state sequences. | U emitted only when genuinely unsealed; zero false confirmed mismatches/orphans. |
| WS-UNI | Payment intent business dedup plus replay/correction protocol. | O04 transport replay not flagged duplicate; O17 duplicate surfaced once; zero double-count. |
| WS-MON | Independent source/DQ/consumer expected-run monitors, cost/incident lineage. | Health alerts fire even when evaluator emits zero rows. |

This plan does not guarantee all live errors vanish on Day 30; it marks **milestones to build controls and pass test fixtures**. Production SLAs must align with capacity, dependencies, and owner approvals.

### 7.5. Phase 3 — Days 31–60: Evidence-Backed Publication and Downstream Reconciliation

1. Rebuild authoritative canonical snapshot `ORDERS-S2` or a new generation once source corrections are approved.
2. Recreate expected checks from canonical arrivals **after** source backfill—never reuse denominator 144 once O19/O20 arrive.
3. Rerun all mandatory rules against pinned payment/customer snapshots and catalog version.
4. Review confirmed FAIL/U/MISSING/STALE per product policy; exceptions require owner, approval, scope, and expiry.
5. Obtain Finance sign-off on amount/payment ledger reconciliation and resolve confirmed business duplicates via authorized corrections rather than filters.
6. Seal the approved product generation and write decision/outbox atomically.
7. `FINANCE_MART` and `REVENUE_DASHBOARD` apply the exact approved generation, proving counts, amounts, and source keys match.
8. Reconcile old vs new versions and compensations, keeping historical FAILs/timeliness breaches intact if backfills arrived late.

### 7.6. Phase 4 — Days 61–90: Measure Fix Efficacy and Prevent Recurrence

- Track source completeness and evaluator coverage per batch/partition against cutoff contracts.
- Measure false positives/negatives via independent audit sampling—never measure recall on known FAILs alone.
- Track root-cause reopens/recurrence across adequate observation horizons, distinguishing deployed vs source-verified vs consumer-applied vs durably resolved.
- Measure time to detect, time to source correction, time to consumer apply, and backlog age including open cases.
- Track prevention, appraisal, internal failure, and external failure costs, keeping observed deltas distinct from causal attribution.
- Review rule coverage, source/reference contracts, duplicate handling, and release exceptions in recurring governance reviews.
- Convert confirmed incidents into regression tests inside producer/SQL/Java release gates.

### 7.7. Compact RACI Matrix

| Activity | Source Owner | Payment/Registry Owner | DQ Platform | Data Product Owner | Finance/Risk | Consumer Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Recover missing O19/O20 | **R** | C | C | **A** | I | I |
| Confirm amount/state truth | C | **R** | C | C | **A** | I |
| Generate rule receipts + coverage | C | C | **R** | **A** | I | I |
| Final publication decision | C | C | C | **R** | **A** | I |
| Consumer applied generation | I | I | C | **A** | C | **R** |
| Approve waivers / risk | C | C | C | **R** | **A** | C |

`R=Responsible, A=Accountable, C=Consulted, I=Informed`. Every real decision requires a single Accountable approver; this table is a learning template. Organizations with multi-team sign-offs need dedicated approval workflows rather than treating this matrix as authorization.

### 7.8. Sample Work Item Card with Quantitative Exit Criteria

```yaml
work_item:
  id: "WS-PAYMENT-09"
  requirement: "BR-05"
  business_issue: "O09 amount 130 vs payment ledger 120"
  current_state: "CONFIRMED_HARD_FAIL"
  data_grain: "T1/ORDER_API/B20261210/O09"
  source_snapshot: "ORDERS-S1"
  reference_snapshot: "PAYMENT-R1"
  priority: "P0"
  responsible: "payment-and-order-source-owner"
  accountable: "finance-product-owner"
  requested_action: "investigate authority, approve source correction"
  prohibited_shortcut: "silently overwrite amount with guessed value"
  acceptance:
    - "approved source revision and authoritative ledger evidence"
    - "rule PAYMENT_AMOUNT_MATCH returns trusted PASS on corrected generation"
    - "all dependent DQ rules re-evaluated on same pinned context"
    - "FINANCE_MART and REVENUE_DASHBOARD applied approved generation"
  rollback: "hold financial publication if evidence/version conflict"
  evidence: "synthetic-fixture; real approvals required"
```

### 7.9. Prioritization Is Not a Guaranteed Savings Forecast

To model remediation economics, rely on approved cost events, owner hours, external impacts, and severity—never assign 100,000 VND per FAIL and call it actual loss. Optimizing appraisal CPU or manual review is acceptable only after mandatory measurement and risk gates hold. This lesson **makes no concrete monetary ROI claims** because the fixture lacks finance cost truth, exposure distributions, and counterfactual data.

## 8. PostgreSQL: Building the Fixture and Enforcing Three Source Grains

These statements create a **new practice schema** `dq_capstone` in PostgreSQL; never run them against a production warehouse. Learners need schema-creation rights in an isolated sandbox. Queries in subsequent sections verify the illustrative oracle; SQL queries do not substitute for persisted worker receipts.

### 8.1. Producer Manifest Independent of Received Orders

```sql
CREATE SCHEMA IF NOT EXISTS dq_capstone;

CREATE TABLE dq_capstone.source_manifests (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    expected_count integer NOT NULL CHECK (expected_count>=0),
    cutoff_at timestamptz NOT NULL,
    sealed boolean NOT NULL,
    verified boolean NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,manifest_id
    )
);

CREATE TABLE dq_capstone.expected_order_keys (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    manifest_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,
        manifest_id,order_id
    ),
    FOREIGN KEY (
        tenant_id,source_system,batch_id,manifest_id
    ) REFERENCES dq_capstone.source_manifests (
        tenant_id,source_system,batch_id,manifest_id
    )
);

INSERT INTO dq_capstone.source_manifests (
    tenant_id,source_system,batch_id,manifest_id,
    expected_count,cutoff_at,sealed,verified,evidence_ref
)
VALUES (
    'T1','ORDER_API','B20261210','MANIFEST-20',
    20,'2026-12-10 10:00:00+07',
    true,true,'synthetic-producer-manifest'
);

INSERT INTO dq_capstone.expected_order_keys (
    tenant_id,source_system,batch_id,
    manifest_id,order_id
)
SELECT
    'T1','ORDER_API','B20261210',
    'MANIFEST-20',
    'O'||LPAD(n::text,2,'0')
FROM generate_series(1,20) AS sample(n);
```

In this lab, `sealed=true` and `verified=true` are **synthetic assumptions**; production requires producer checkpoints/signatures, expected partition keyspaces, cutoffs, and owner proof. Never treat `20` as authoritative reality unless verified.

### 8.2. Raw Deliveries Keeping Event IDs Distinct from Delivery IDs

```sql
CREATE TABLE dq_capstone.raw_order_deliveries (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    delivery_id text NOT NULL,
    order_id text NOT NULL,
    source_revision bigint NOT NULL CHECK (source_revision>0),
    customer_id text,
    order_status text,
    amount_vnd numeric(18,0) NOT NULL,
    payment_intent_id text,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    payload_fingerprint text NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,delivery_id
    )
);

CREATE INDEX raw_order_business_key_idx
ON dq_capstone.raw_order_deliveries (
    tenant_id,source_system,batch_id,
    order_id,source_revision,received_at
);
```

`delivery_id` identifies one broker/ingest delivery. `order_id` scoped by tenant/source/batch forms the fixture's logical business key. `source_revision` supports corrections; **same order ID + same revision + different payload** must trigger a conflict rather than picking the latest `received_at`.

### 8.3. Insert 18 Logical Orders

```sql
WITH fixture (
    n,customer_id,order_status,
    amount_vnd,payment_intent_id,lag_min
) AS (
    VALUES
    (1,'C01'::text,'PAID'::text,100::numeric,'PI01'::text,2),
    (2,'C02','PAID',200,'PI02',3),
    (3,' ','PAID',150,'PI03',4),
    (4,'C04','PAID',80,'PI04',1),
    (5,'C05','PAID',-20,'PI05',6),
    (6,'C06','PENDING',60,'PI06',2),
    (7,'C07','PAID',90,'PI07',4),
    (8,'C08','PAID',110,'PI08',3),
    (9,'C09','PAID',130,'PI09',2),
    (10,'C10','PAID',140,'PI10',25),
    (11,'C11','PAID',75,'PI11',3),
    (12,'C12','PAID',95,'PI12',-2),
    (13,'C13','REFUNDED',-40,'PI13',6),
    (14,'C14','PAID',105,'PI14',3),
    (15,'C15','CANCELLED',0,'PI15',5),
    (16,'C16','PAID',115,'PI16',18),
    (17,'C08','PAID',110,'PI08',1),
    (18,'C18','UNKNOWN_CODE',125,'PI18',5)
)
INSERT INTO dq_capstone.raw_order_deliveries (
    tenant_id,source_system,batch_id,
    delivery_id,order_id,source_revision,
    customer_id,order_status,amount_vnd,
    payment_intent_id,event_at,received_at,
    payload_fingerprint
)
SELECT
    'T1','ORDER_API','B20261210',
    'D-O'||LPAD(n::text,2,'0'),
    'O'||LPAD(n::text,2,'0'),
    1,
    customer_id,order_status,amount_vnd,payment_intent_id,
    '2026-12-10 08:00:00+07'::timestamptz
      + n*INTERVAL '1 minute',
    '2026-12-10 08:00:00+07'::timestamptz
      + (n+lag_min)*INTERVAL '1 minute',
    'synthetic-order-payload-O'||LPAD(n::text,2,'0')
FROM fixture;
```

### 8.4. Raw Retry of O04 (Creates No New Sale)

```sql
INSERT INTO dq_capstone.raw_order_deliveries (
    tenant_id,source_system,batch_id,
    delivery_id,order_id,source_revision,
    customer_id,order_status,amount_vnd,
    payment_intent_id,event_at,received_at,
    payload_fingerprint
)
SELECT
    tenant_id,source_system,batch_id,
    'REPLAY-O04',order_id,source_revision,
    customer_id,order_status,amount_vnd,
    payment_intent_id,event_at,
    received_at+INTERVAL '1 minute',
    payload_fingerprint
FROM dq_capstone.raw_order_deliveries
WHERE tenant_id='T1'
  AND source_system='ORDER_API'
  AND batch_id='B20261210'
  AND order_id='O04'
  AND delivery_id='D-O04';
```

Expected: **19 raw deliveries** (18 initial + 1 replay). Never generate another expected source key for O04; the replay shares the same authoritative revision and payload. Retain raw attempt records for idempotency and RCA even when canonical keeps one order O04.

### 8.5. Independent Payment Truth Source

```sql
CREATE TABLE dq_capstone.payment_truth (
    snapshot_id text NOT NULL,
    payment_intent_id text NOT NULL,
    lookup_readiness text NOT NULL CHECK (
        lookup_readiness IN ('READY','NOT_READY')
    ),
    ledger_amount_vnd numeric(18,0),
    payment_state text,
    evidence_ref text NOT NULL,
    PRIMARY KEY (snapshot_id,payment_intent_id),
    CHECK (
        lookup_readiness='NOT_READY'
        OR (
            ledger_amount_vnd IS NOT NULL
            AND payment_state IS NOT NULL
        )
    )
);

INSERT INTO dq_capstone.payment_truth (
    snapshot_id,payment_intent_id,lookup_readiness,
    ledger_amount_vnd,payment_state,evidence_ref
)
VALUES
('PAYMENT-R1','PI01','READY',100,'CAPTURED','syn-pay-01'),
('PAYMENT-R1','PI02','READY',200,'CAPTURED','syn-pay-02'),
('PAYMENT-R1','PI03','READY',150,'CAPTURED','syn-pay-03'),
('PAYMENT-R1','PI04','READY',80,'CAPTURED','syn-pay-04'),
('PAYMENT-R1','PI05','READY',-20,'CAPTURED','syn-pay-05'),
('PAYMENT-R1','PI06','READY',60,'PENDING','syn-pay-06'),
('PAYMENT-R1','PI07','READY',90,'CAPTURED','syn-pay-07'),
('PAYMENT-R1','PI08','READY',110,'CAPTURED','syn-pay-08'),
('PAYMENT-R1','PI09','READY',120,'CAPTURED','syn-pay-09'),
('PAYMENT-R1','PI10','READY',140,'CAPTURED','syn-pay-10'),
('PAYMENT-R1','PI11','READY',75,'VOIDED','syn-pay-11'),
('PAYMENT-R1','PI12','READY',95,'CAPTURED','syn-pay-12'),
('PAYMENT-R1','PI13','READY',-40,'REFUNDED','syn-pay-13'),
('PAYMENT-R1','PI14','READY',105,'CAPTURED','syn-pay-14'),
('PAYMENT-R1','PI15','READY',0,'CANCELLED','syn-pay-15'),
('PAYMENT-R1','PI16','NOT_READY',NULL,NULL,'syn-pay-cdc-gap-16'),
('PAYMENT-R1','PI18','READY',125,'CAPTURED','syn-pay-18');
```

`PI17` does not exist as a separate payment intent because O17 shares **PI08**. `PI16` is unready, so accuracy/state checks return **U** rather than confirmed FAIL. Monetary amounts are synthetic truth; production reads them from sealed ledgers and valid-time records rather than raw order payloads.

### 8.6. Customer Reference Lookup Outcomes

```sql
CREATE TABLE dq_capstone.customer_lookup_resolution (
    snapshot_id text NOT NULL,
    customer_id text NOT NULL,
    lookup_state text NOT NULL CHECK (
        lookup_state IN (
            'PRESENT','ABSENT_CONFIRMED','NOT_READY'
        )
    ),
    evidence_ref text NOT NULL,
    PRIMARY KEY (snapshot_id,customer_id)
);

INSERT INTO dq_capstone.customer_lookup_resolution (
    snapshot_id,customer_id,lookup_state,evidence_ref
)
SELECT
    'CUSTOMER-R1',
    'C'||LPAD(n::text,2,'0'),
    CASE
      WHEN n=7 THEN 'ABSENT_CONFIRMED'
      WHEN n=14 THEN 'NOT_READY'
      ELSE 'PRESENT'
    END,
    'synthetic-customer-lookup-'
      ||LPAD(n::text,2,'0')
FROM generate_series(1,18) AS x(n)
WHERE n<>3;
```

This is a **lookup resolution ledger** proving presence, confirmed absence, or readiness—not the customer master table itself. `C07 ABSENT_CONFIRMED` carries sealed snapshot proof; `C14 NOT_READY` cannot be reported as orphan; blank O03 lacks a lookup key ⇒ dependent rule returns `U`.

### 8.7. Fixture Canonical View for Source Revision 1 Only

```sql
CREATE VIEW dq_capstone.canonical_orders AS
WITH ranked AS (
    SELECT
        r.*,
        MIN(received_at) OVER (
            PARTITION BY
                tenant_id,source_system,batch_id,
                order_id,source_revision
        ) AS first_ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY
                tenant_id,source_system,batch_id,
                order_id,source_revision
            ORDER BY received_at,delivery_id
        ) AS rn
    FROM dq_capstone.raw_order_deliveries AS r
    WHERE source_revision=1
)
SELECT
    tenant_id,source_system,batch_id,
    order_id,source_revision,
    customer_id,order_status,
    amount_vnd,payment_intent_id,
    event_at,first_ingested_at,
    payload_fingerprint
FROM ranked
WHERE rn=1;
```

**Limitation:** valid only in this fixture where **revision 1 and verified identical fingerprints hold**. Production must guard against same-revision payload conflicts, support approved revision 2/3 corrections, perform authoritative revision selection, and enforce snapshot isolation before trusting the view.

### 8.8. Query Detecting Same-Revision Payload Conflicts

```sql
SELECT
    tenant_id,source_system,batch_id,
    order_id,source_revision,
    COUNT(*) AS deliveries,
    COUNT(DISTINCT payload_fingerprint)
      AS distinct_payload_fingerprints
FROM dq_capstone.raw_order_deliveries
GROUP BY
    tenant_id,source_system,batch_id,
    order_id,source_revision
HAVING COUNT(DISTINCT payload_fingerprint)>1;
```

Expected: **0 rows** in the fixture. Fingerprints without cryptographic guarantees can weaken equality checks; production should use stable canonical payload digests and source attestations. If one revision carries two differing payloads, **quarantine the source conflict** instead of taking the later arrival. O04 replay shares an identical payload fingerprint and collapses into one canonical order.

### 8.9. Reconciling Raw/Canonical Denominators and Monetary Sums

```sql
SELECT
    (SELECT COUNT(*)
     FROM dq_capstone.expected_order_keys
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210'
       AND manifest_id='MANIFEST-20') AS expected_source,
    (SELECT COUNT(*)
     FROM dq_capstone.raw_order_deliveries
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210') AS raw_deliveries,
    (SELECT COUNT(*)
     FROM dq_capstone.canonical_orders
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210') AS canonical_arrived,
    (SELECT SUM(amount_vnd)
     FROM dq_capstone.raw_order_deliveries
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210') AS raw_amount_vnd,
    (SELECT SUM(amount_vnd)
     FROM dq_capstone.canonical_orders
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210') AS canonical_amount_vnd,
    (SELECT SUM(amount_vnd)
     FROM dq_capstone.canonical_orders
     WHERE tenant_id='T1'
       AND source_system='ORDER_API'
       AND batch_id='B20261210'
       AND order_status='PAID') AS paid_observed_vnd;
```

Expected: `20 expected, 19 raw, 18 canonical, 1,705 raw, 1,625 canonical, 1,480 PAID observed VND`. Never label `1,480` as verified revenue while hard business requirements remain unmet.

### 8.10. Two-Way Source Anti-Join

```sql
WITH expected AS (
    SELECT
        tenant_id,source_system,batch_id,order_id
    FROM dq_capstone.expected_order_keys
    WHERE tenant_id='T1'
      AND source_system='ORDER_API'
      AND batch_id='B20261210'
      AND manifest_id='MANIFEST-20'
),
actual AS (
    SELECT tenant_id,source_system,batch_id,order_id
    FROM dq_capstone.canonical_orders
    WHERE tenant_id='T1'
      AND source_system='ORDER_API'
      AND batch_id='B20261210'
),
missing AS (
    SELECT e.order_id
    FROM expected e
    LEFT JOIN actual a USING (
        tenant_id,source_system,batch_id,order_id
    )
    WHERE a.order_id IS NULL
),
unexpected AS (
    SELECT a.order_id
    FROM actual a
    LEFT JOIN expected e USING (
        tenant_id,source_system,batch_id,order_id
    )
    WHERE e.order_id IS NULL
)
SELECT
    (SELECT COUNT(*) FROM missing) AS missing_count,
    (SELECT STRING_AGG(order_id,',' ORDER BY order_id)
       FROM missing) AS missing_ids,
    (SELECT COUNT(*) FROM unexpected) AS unexpected_count;
```

Expected: `missing=2, missing_ids='O19,O20', unexpected=0`. When expected and actual counts match yet one key is missing and one unexpected key arrives, count-only checks cancel out and miss the error. **Set reconciliation** catches what counts hide.

### 8.11. Sharding and Skew That Hide Missing Sources

```sql
WITH expected AS (
    SELECT
        MOD(SUBSTR(order_id,2)::integer,4)
          AS shard_id,
        COUNT(*) AS expected_count
    FROM dq_capstone.expected_order_keys
    GROUP BY 1
),
canonical AS (
    SELECT
        MOD(SUBSTR(order_id,2)::integer,4)
          AS shard_id,
        COUNT(*) AS canonical_count
    FROM dq_capstone.canonical_orders
    GROUP BY 1
),
raw AS (
    SELECT
        MOD(SUBSTR(order_id,2)::integer,4)
          AS shard_id,
        COUNT(*) AS raw_count
    FROM dq_capstone.raw_order_deliveries
    GROUP BY 1
)
SELECT
    e.shard_id,e.expected_count,
    COALESCE(c.canonical_count,0) AS canonical_count,
    COALESCE(r.raw_count,0) AS raw_count,
    e.expected_count-COALESCE(c.canonical_count,0)
      AS missing_count
FROM expected e
LEFT JOIN canonical c USING(shard_id)
LEFT JOIN raw r USING(shard_id)
ORDER BY e.shard_id;
```

Expected: p0 `5/4/5/missing 1`, p1 `5/5/5/0`, p2 `5/5/5/0`, p3 `5/4/4/missing 1`. Notice p0 shows `raw=expected=5` yet **still misses O20** because of O04's retry. This checks source completeness, not a threading flaw.

## 9. PostgreSQL: Computing Rule Outcomes to Build the Business Oracle

### 9.1. Why Separate the Oracle from Trusted Execution Results?

The SQL below generates the fixture's **business oracle**, computing the defined predicates and asserting expected counts. It **does not prove** that Java/DQ executors actually ran completely, does not prove results were persisted, and does not prove real snapshots or ledgers were sealed. In production, `evaluator_coverage` must come from comparing **expected rule inventory against persisted trusted receipts**, not from re-running an ad-hoc SQL query.

### 9.2. View Joining Source Orders with Payment/Customer Reference Snapshots

```sql
CREATE VIEW dq_capstone.oracle_results AS
WITH enriched AS (
    SELECT
        o.*,
        p.lookup_readiness AS payment_readiness,
        p.ledger_amount_vnd,
        p.payment_state,
        c.lookup_state AS customer_lookup_state,
        ROW_NUMBER() OVER (
            PARTITION BY
                o.tenant_id,o.source_system,o.batch_id,
                o.payment_intent_id
            ORDER BY o.event_at,o.order_id
        ) AS payment_intent_order
    FROM dq_capstone.canonical_orders AS o
    LEFT JOIN dq_capstone.payment_truth AS p
      ON p.snapshot_id='PAYMENT-R1'
     AND p.payment_intent_id=o.payment_intent_id
    LEFT JOIN dq_capstone.customer_lookup_resolution AS c
      ON c.snapshot_id='CUSTOMER-R1'
     AND c.customer_id=o.customer_id
    WHERE o.tenant_id='T1'
      AND o.source_system='ORDER_API'
      AND o.batch_id='B20261210'
)
SELECT
    e.order_id,
    e.source_revision,
    v.rule_id,
    v.outcome
FROM enriched AS e
CROSS JOIN LATERAL (
    VALUES
    (
      'CUSTOMER_REQUIRED',
      CASE
        WHEN e.customer_id IS NULL
          OR BTRIM(e.customer_id)=''
          THEN 'FAIL'
        ELSE 'PASS'
      END
    ),
    (
      'STATUS_DOMAIN',
      CASE
        WHEN e.order_status IS NOT NULL
         AND e.order_status IN (
            'PAID','PENDING','REFUNDED','CANCELLED'
         )
          THEN 'PASS'
        ELSE 'FAIL'
      END
    ),
    (
      'PAID_AMOUNT_POSITIVE',
      CASE
        WHEN e.order_status IS NULL
          OR e.order_status NOT IN (
            'PAID','PENDING','REFUNDED','CANCELLED'
          )
          THEN 'INSUFFICIENT_DATA'
        WHEN e.order_status<>'PAID'
          THEN 'NOT_APPLICABLE'
        WHEN e.amount_vnd>0
          THEN 'PASS'
        ELSE 'FAIL'
      END
    ),
    (
      'PAYMENT_AMOUNT_MATCH',
      CASE
        WHEN e.order_status IS NULL
          OR e.order_status NOT IN (
            'PAID','PENDING','REFUNDED','CANCELLED'
          )
          THEN 'INSUFFICIENT_DATA'
        WHEN e.order_status<>'PAID'
          THEN 'NOT_APPLICABLE'
        WHEN e.payment_readiness IS DISTINCT FROM 'READY'
          OR e.ledger_amount_vnd IS NULL
          THEN 'INSUFFICIENT_DATA'
        WHEN e.amount_vnd=e.ledger_amount_vnd
          THEN 'PASS'
        ELSE 'FAIL'
      END
    ),
    (
      'PAYMENT_STATE_ALIGNED',
      CASE
        WHEN e.order_status IS NULL
          OR e.order_status NOT IN (
            'PAID','PENDING','REFUNDED','CANCELLED'
          )
          THEN 'INSUFFICIENT_DATA'
        WHEN e.order_status<>'PAID'
          THEN 'NOT_APPLICABLE'
        WHEN e.payment_readiness IS DISTINCT FROM 'READY'
          OR e.payment_state IS NULL
          THEN 'INSUFFICIENT_DATA'
        WHEN e.payment_state='CAPTURED'
          THEN 'PASS'
        ELSE 'FAIL'
      END
    ),
    (
      'PAYMENT_INTENT_UNIQUE',
      CASE
        WHEN e.order_status IS NULL
          OR e.order_status NOT IN (
            'PAID','PENDING','REFUNDED','CANCELLED'
          )
          THEN 'INSUFFICIENT_DATA'
        WHEN e.order_status<>'PAID'
          THEN 'NOT_APPLICABLE'
        WHEN e.payment_intent_id IS NULL
          THEN 'INSUFFICIENT_DATA'
        WHEN e.payment_intent_order>1
          THEN 'FAIL'
        ELSE 'PASS'
      END
    ),
    (
      'ARRIVAL_WITHIN_15M',
      CASE
        WHEN e.first_ingested_at<e.event_at
          THEN 'INSUFFICIENT_DATA'
        WHEN e.first_ingested_at
          >e.event_at+INTERVAL '15 minutes'
          THEN 'FAIL'
        ELSE 'PASS'
      END
    ),
    (
      'CUSTOMER_EXISTS_ASOF',
      CASE
        WHEN e.customer_id IS NULL
          OR BTRIM(e.customer_id)=''
          THEN 'INSUFFICIENT_DATA'
        WHEN e.customer_lookup_state='PRESENT'
          THEN 'PASS'
        WHEN e.customer_lookup_state='ABSENT_CONFIRMED'
          THEN 'FAIL'
        ELSE 'INSUFFICIENT_DATA'
      END
    )
) AS v(rule_id,outcome);
```

**Uniqueness scope assumption:** The lesson's business contract specifies `ONE_SALE_PER_PAYMENT_INTENT` for this source/batch and flags O17 as the later duplicate of PI08. `ROW_NUMBER` alone does **not** distinguish illegal duplicates from valid split shipments, partial captures, retry events, or order revisions. Across multiple producer epochs/partitions, uniqueness scope can span beyond a single batch and requires authoritative business identity plus expected scope.

### 9.3. Aggregating Outcomes by Rule

```sql
SELECT
    rule_id,
    COUNT(*) AS expected_fixture_instances,
    COUNT(*) FILTER (
        WHERE outcome='PASS'
    ) AS p,
    COUNT(*) FILTER (
        WHERE outcome='FAIL'
    ) AS f,
    COUNT(*) FILTER (
        WHERE outcome='INSUFFICIENT_DATA'
    ) AS u,
    COUNT(*) FILTER (
        WHERE outcome='NOT_APPLICABLE'
    ) AS na
FROM dq_capstone.oracle_results
GROUP BY rule_id
ORDER BY rule_id;
```

Expected output:

```text
RULE                       P    F    U   N/A  TOTAL
ARRIVAL_WITHIN_15M         15    2    1    0    18
CUSTOMER_EXISTS_ASOF       15    1    2    0    18
CUSTOMER_REQUIRED          17    1    0    0    18
PAID_AMOUNT_POSITIVE       13    1    1    3    18
PAYMENT_AMOUNT_MATCH       12    1    2    3    18
PAYMENT_INTENT_UNIQUE      13    1    1    3    18
PAYMENT_STATE_ALIGNED      12    1    2    3    18
STATUS_DOMAIN              17    1    0    0    18

TOTAL                     114    9    9   12   144
```

### 9.4. Counting Distinct Business Records with FAIL

```sql
SELECT
    COUNT(*) AS distinct_logical_orders_with_fail,
    STRING_AGG(
        order_id,',' ORDER BY order_id
    ) AS confirmed_fail_order_ids
FROM (
    SELECT DISTINCT order_id
    FROM dq_capstone.oracle_results
    WHERE outcome='FAIL'
) AS failed;
```

Expected: **9 orders:** O03,O05,O07,O09,O10,O11,O16,O17,O18. That measures `distinct business order IDs with at least one rule FAIL`—**not the count of issues/root causes**, affected customers, or issued refunds.

### 9.5. Primary Row Actions Under Policy Precedence

```sql
WITH per_order AS (
    SELECT
      order_id,
      BOOL_OR(
        rule_id<>'ARRIVAL_WITHIN_15M'
        AND outcome='FAIL'
      ) AS hard_fail,
      BOOL_OR(
        rule_id<>'ARRIVAL_WITHIN_15M'
        AND outcome='INSUFFICIENT_DATA'
      ) AS hard_u,
      BOOL_OR(
        rule_id='ARRIVAL_WITHIN_15M'
        AND outcome IN ('FAIL','INSUFFICIENT_DATA')
      ) AS soft_issue
    FROM dq_capstone.oracle_results
    GROUP BY order_id
),
actions AS (
    SELECT
      order_id,
      CASE
        WHEN hard_fail THEN 'QUARANTINE'
        WHEN hard_u THEN 'HOLD_FOR_EVIDENCE'
        WHEN soft_issue THEN 'ACCEPT_WITH_ALERT'
        ELSE 'ACCEPT'
      END AS row_action
    FROM per_order
)
SELECT
    row_action,
    COUNT(*) AS order_count,
    STRING_AGG(order_id,',' ORDER BY order_id)
      AS order_ids
FROM actions
GROUP BY row_action
ORDER BY row_action;
```

Expected: `QUARANTINE=7`, `HOLD_FOR_EVIDENCE=2`, `ACCEPT_WITH_ALERT=2`, `ACCEPT=7` (18 total). This query operates on the **oracle** and ignores missing/stale executor states; against actual results, policy must run **expected-vs-trusted reconciliation first** before emitting ACCEPT. Never emit ACCEPT from partial results.

### 9.6. Drilling Down into Insufficient-Evidence Cases

```sql
SELECT
    order_id,rule_id,outcome
FROM dq_capstone.oracle_results
WHERE outcome IN (
    'FAIL','INSUFFICIENT_DATA'
)
ORDER BY order_id,rule_id;
```

Expected: **9 FAIL rows and 9 U rows**—never collapse them into 18 confirmed data defects. For instance, O14 has only `CUSTOMER_EXISTS` U, while O18 has one status FAIL plus four dependent U's. `U` calls for reference readiness, source clarification, or applicability classification rather than flagging quarantined records as "proven corrupt."

### 9.7. Applicable Pass Share per Rule (Excluding N/A and U Properly)

```sql
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE outcome='PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
        WHERE outcome='FAIL'
    ) AS fail_count,
    COUNT(*) FILTER (
        WHERE outcome='INSUFFICIENT_DATA'
    ) AS unknown_count,
    COUNT(*) FILTER (
        WHERE outcome='NOT_APPLICABLE'
    ) AS not_applicable_count,
    ROUND(
      COUNT(*) FILTER (
        WHERE outcome='PASS'
      )::numeric
      /NULLIF(
        COUNT(*) FILTER (
          WHERE outcome IN ('PASS','FAIL')
        ),0
      )*100,
      2
    ) AS applicable_pass_pct
FROM dq_capstone.oracle_results
GROUP BY rule_id
ORDER BY rule_id;
```

Expected: `CUSTOMER_REQUIRED=94.44%`, `PAID_AMOUNT_POSITIVE=92.86%`, `PAYMENT_AMOUNT_MATCH=92.31%`, `ARRIVAL_WITHIN_15M=88.24%`. When `P+F=0`, `NULLIF` returns NULL rather than 100%. For production receipts, add expected/actual version assertions, data evidence, and missing-receipt guards.

### 9.8. Confirming Business Duplicate PI08 Has Two Order IDs, Not a Raw Retry

```sql
SELECT
    payment_intent_id,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    STRING_AGG(order_id,',' ORDER BY order_id)
      AS order_ids
FROM dq_capstone.canonical_orders
WHERE order_status='PAID'
GROUP BY payment_intent_id
HAVING COUNT(DISTINCT order_id)>1
ORDER BY payment_intent_id;
```

Expected: `PI08, 2, 'O08,O17'`. This yields the data **candidate group**; the fixture supplies confirming business authority. Never conclude duplicate failure purely from `COUNT(DISTINCT)>1` where contracts permit shared payment intents; check legitimacy, later-order rules, and source lineage first.

### 9.9. Accuracy Differs from Validity and Payment Consistency

```sql
SELECT
    o.order_id,o.order_status,
    o.amount_vnd AS order_amount_vnd,
    p.ledger_amount_vnd,
    p.payment_state,
    p.lookup_readiness
FROM dq_capstone.canonical_orders AS o
LEFT JOIN dq_capstone.payment_truth AS p
  ON p.snapshot_id='PAYMENT-R1'
 AND p.payment_intent_id=o.payment_intent_id
WHERE o.order_id IN ('O05','O09','O11','O16')
ORDER BY o.order_id;
```

Expected:

- O05 order −20 = ledger −20, state CAPTURED ⇒ **accuracy PASS** yet **validity FAIL**.
- O09 order 130 ≠ ledger 120 ⇒ **accuracy FAIL**, despite amount >0 and state CAPTURED.
- O11 order 75 = ledger 75, state VOIDED ⇒ **consistency FAIL**.
- O16 order 115, ledger not ready ⇒ **accuracy/state U**, not mismatch FAIL.

**Without independent truth sources, accuracy cannot be verified reliably.** Regexes, ranges, and sign checks never replace an authoritative payment ledger.

## 10. Durable Measurement Ledger: Count Data Quality Only from Trusted Receipts

### 10.1. Creating Versioned Runs and Rule Catalogs

```sql
CREATE TABLE dq_capstone.dq_runs (
    run_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    payment_snapshot_id text NOT NULL,
    customer_snapshot_id text NOT NULL,
    ruleset_version text NOT NULL,
    policy_version text NOT NULL,
    generation bigint NOT NULL CHECK(generation>0),
    expected_source_count integer NOT NULL,
    expected_check_count integer NOT NULL,
    run_state text NOT NULL CHECK (
        run_state IN (
            'PLANNED','RUNNING','RECONCILING',
            'HELD','SEALED','FAILED'
        )
    )
);

CREATE TABLE dq_capstone.rule_catalog (
    ruleset_version text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    severity text NOT NULL CHECK (
        severity IN ('HARD','SOFT')
    ),
    mandatory boolean NOT NULL,
    dimension text NOT NULL,
    PRIMARY KEY (ruleset_version,rule_id,rule_version)
);

INSERT INTO dq_capstone.rule_catalog (
    ruleset_version,rule_id,rule_version,
    severity,mandatory,dimension
)
VALUES
('dq-rules-v1','CUSTOMER_REQUIRED','1',
 'HARD',true,'COMPLETENESS'),
('dq-rules-v1','STATUS_DOMAIN','1',
 'HARD',true,'VALIDITY'),
('dq-rules-v1','PAID_AMOUNT_POSITIVE','1',
 'HARD',true,'VALIDITY'),
('dq-rules-v1','PAYMENT_AMOUNT_MATCH','1',
 'HARD',true,'ACCURACY'),
('dq-rules-v1','PAYMENT_STATE_ALIGNED','1',
 'HARD',true,'CONSISTENCY'),
('dq-rules-v1','PAYMENT_INTENT_UNIQUE','1',
 'HARD',true,'UNIQUENESS'),
('dq-rules-v1','ARRIVAL_WITHIN_15M','1',
 'SOFT',true,'TIMELINESS'),
('dq-rules-v1','CUSTOMER_EXISTS_ASOF','1',
 'HARD',true,'REFERENTIAL_CONSISTENCY');

INSERT INTO dq_capstone.dq_runs (
    run_id,source_snapshot_id,
    payment_snapshot_id,customer_snapshot_id,
    ruleset_version,policy_version,generation,
    expected_source_count,expected_check_count,
    run_state
)
VALUES (
    'CAPSTONE-R1',
    'ORDERS-S1','PAYMENT-R1','CUSTOMER-R1',
    'dq-rules-v1','product-policy-v1',1,
    20,144,'PLANNED'
);
```

In production, state transitions, manifest versions, and rule catalogs require immutable approvals. Simply inserting `run_state='SEALED'` provides zero evidence; gates must seal inside transactions verifying expected checks and exact versions.

### 10.2. Registering 144 Expected Checks Before Dispatching Workers

```sql
CREATE TABLE dq_capstone.expected_checks (
    run_id text NOT NULL REFERENCES dq_capstone.dq_runs,
    order_id text NOT NULL,
    source_revision bigint NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    payment_snapshot_id text NOT NULL,
    customer_snapshot_id text NOT NULL,
    ruleset_version text NOT NULL,
    PRIMARY KEY (run_id,order_id,rule_id)
);

INSERT INTO dq_capstone.expected_checks (
    run_id,order_id,source_revision,
    rule_id,rule_version,
    source_snapshot_id,payment_snapshot_id,
    customer_snapshot_id,ruleset_version
)
SELECT
    'CAPSTONE-R1',
    o.order_id,o.source_revision,
    r.rule_id,r.rule_version,
    'ORDERS-S1','PAYMENT-R1','CUSTOMER-R1',
    'dq-rules-v1'
FROM dq_capstone.canonical_orders AS o
CROSS JOIN dq_capstone.rule_catalog AS r
WHERE o.tenant_id='T1'
  AND o.source_system='ORDER_API'
  AND o.batch_id='B20261210'
  AND r.ruleset_version='dq-rules-v1'
  AND r.mandatory;

SELECT COUNT(*) AS expected_rule_instances
FROM dq_capstone.expected_checks
WHERE run_id='CAPSTONE-R1';
```

Expected: 144. Because O19/O20 lack raw sources, **do not invent 16 fake row-level data FAILs**. If the business inventories all 20×8 potential checks, O19/O20 hold status `BLOCKED_BY_SOURCE_MISSING` at source gating rather than failing nonexistent rows.

### 10.3. Execution Attempt Ledger Distinct from Authoritative Data Results

```sql
CREATE TABLE dq_capstone.execution_attempts (
    attempt_id text PRIMARY KEY,
    run_id text NOT NULL,
    order_id text NOT NULL,
    rule_id text NOT NULL,
    worker_id text NOT NULL,
    lease_token bigint NOT NULL,
    execution_state text NOT NULL CHECK (
        execution_state IN (
            'RUNNING','SUCCEEDED',
            'RETRYABLE_FAILURE','PERMANENT_FAILURE'
        )
    ),
    error_code text,
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    FOREIGN KEY(run_id,order_id,rule_id)
      REFERENCES dq_capstone.expected_checks (
        run_id,order_id,rule_id
      )
);

CREATE TABLE dq_capstone.trusted_results (
    run_id text NOT NULL,
    order_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    source_revision bigint NOT NULL,
    source_snapshot_id text NOT NULL,
    payment_snapshot_id text NOT NULL,
    customer_snapshot_id text NOT NULL,
    ruleset_version text NOT NULL,
    outcome text NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    committed_attempt_id text NOT NULL
      REFERENCES dq_capstone.execution_attempts(attempt_id),
    decision_fingerprint text NOT NULL,
    committed_at timestamptz NOT NULL,
    PRIMARY KEY (run_id,order_id,rule_id),
    FOREIGN KEY(run_id,order_id,rule_id)
      REFERENCES dq_capstone.expected_checks (
        run_id,order_id,rule_id
      )
);
```

Each retry creates a **new attempt ID** sharing the same logical check key. The primary key on `trusted_results` prevents duplicate authoritative rows per check; production additionally requires transaction fencing, verifying attempts match **the right check and generation**, source-version CAS, evidence signatures, conflict detection, and immutable audit logs. `ON CONFLICT DO NOTHING` must **never** silence two differing fingerprints.

### 10.4. Without Trusted Receipts, Coverage Is 0/144, Not 100%

```sql
SELECT
    COUNT(*) AS expected_checks,
    COUNT(t.order_id) AS persisted_receipts,
    COUNT(*) FILTER(
      WHERE t.order_id IS NULL
    ) AS missing_results
FROM dq_capstone.expected_checks AS e
LEFT JOIN dq_capstone.trusted_results AS t
  ON t.run_id=e.run_id
 AND t.order_id=e.order_id
 AND t.rule_id=e.rule_id
WHERE e.run_id='CAPSTONE-R1';
```

Right after registering expected checks and before workers run, this returns **expected=144, persisted=0, missing=144**. `dq_capstone.oracle_results` still returns P114/F9/U9/N12 because it is **simulated** SQL logic—never mistake that for persisted `trusted_results` from live execution.

### 10.5. Matching Trusted Results Must Verify All Version Pins

```sql
WITH state AS (
    SELECT
      e.run_id,e.order_id,e.rule_id,
      t.outcome,
      CASE
        WHEN t.order_id IS NULL
          THEN 'MISSING_RESULT'
        WHEN t.rule_version<>e.rule_version
          OR t.source_revision<>e.source_revision
          OR t.source_snapshot_id<>e.source_snapshot_id
          OR t.payment_snapshot_id<>e.payment_snapshot_id
          OR t.customer_snapshot_id<>e.customer_snapshot_id
          OR t.ruleset_version<>e.ruleset_version
          THEN 'STALE_RESULT'
        ELSE 'MATCHING_TRUSTED'
      END AS receipt_state
    FROM dq_capstone.expected_checks AS e
    LEFT JOIN dq_capstone.trusted_results AS t
      ON t.run_id=e.run_id
     AND t.order_id=e.order_id
     AND t.rule_id=e.rule_id
    WHERE e.run_id='CAPSTONE-R1'
)
SELECT receipt_state,COUNT(*) AS checks
FROM state
GROUP BY receipt_state
ORDER BY receipt_state;
```

Count P/F/U/N/A strictly over `MATCHING_TRUSTED` receipts verified as `SUCCEEDED` with valid evidence/attempt provenance; this simplified query omits production transaction/fencing constraints. If 143 checks match and one is stale, coverage=`143/144≈99.31%` and the run remains incomplete even though 144 rows exist in the receipts table.

### 10.6. Injecting One Technical Failure to Understand Uncertainty

Suppose O01 `CUSTOMER_REQUIRED` (normally PASS) sees its worker time out before persisting:

```text
expected rule instances         144
trusted matching decisions      143
retryable technical failures      1
missing trusted keys              1

trusted outcomes available:
  P=113, F=9, U=9, N/A=12

DO NOT:
  invent FAIL for O01
  invent PASS to fill coverage
  drop one expected check from denominator
  publish full product because remaining 143 checks finished
```

Once retry succeeds on the exact source/rule versions, 144 matching results yield P114/F9/U9/N12; **business requirements still fail** due to source gaps and hard defects. Executor completion and business data quality are two separate questions.

### 10.7. Races and Source Corrections

If the payment owner fixes O09 source amount from 130 to 120 in source revision 2, **never overwrite the old trusted result row via last-write-wins**. Require:

1. Verifiable approved source revision 2 and payment authority.
2. New pinned source snapshot/generation and fresh expected-check inventory.
3. Rule re-evaluation and correctness proof across all dependent aggregates.
4. Retraction/compensation of old contributions per consumer/business contract.
5. Consumer applied-generation proof while keeping old FAIL/audit history intact.

Fixing O09 alone shifts canonical source sum `1,625→1,615 VND` (delta −10), observed PAID sum `1,480→1,470 VND`, and payment accuracy F1→0 **assuming no new defects arise**. Yet O19/O20 remain missing and other hard violations persist, so **you cannot publish** just by fixing one record.

### 10.8. Publication Barrier Must Verify Inputs, Measurements, and Policy

```text
INPUT_GATE:
  verified manifest expected key set
  canonical arrived same key set
  no same-revision payload conflicts
  pinned source/reference snapshots

MEASUREMENT_GATE:
  expected rule keys == matching trusted keys
  zero missing/stale/conflicting mandatory results
  rule/result evidence and versions authentic

BUSINESS_GATE:
  zero unresolved HARD FAIL/U
  timeliness SLO or approved exception
  approved financial amount and uniqueness reconciliation

CONSUMER_GATE:
  approved generation and atomic outbox
  all required consumers applied/reconciled generation
```

The `Consumer gate` completes after shipping/deploying to consumers; never use assumed consumer readiness to approve publication upfront. All stages need version/provenance for incident review and rollback if a downstream fails to apply updates.

## 11. Java 17: Evaluating Product Quality with Catalog, Policy, and Evidence

### 11.1. Goals of the Practice Program

`OrderProductAssessmentDemo` uses standard Java 17 libraries only. It builds the 20 expected / 18 canonical / 19 raw fixture, evaluates eight pure rules per arrived record, checks the expected source set, tallies P/F/U/N/A, applies row policies, checks independent references, and confirms worker-count invariance. It also injects **one technical failure before outcome persistence** to demonstrate separating missing results from data FAILs.

**Deliberate scope limits:** Source manifests, payment/customer truths, and duplicate business authority are **synthetic lab tables**. The program makes no live calls to payment services, Finance, brokers, or warehouses, and provides no digital signatures or consumer apply proofs. Its thread pool runs across 18 tasks yet does **not** replace distributed leases, fencing, or outboxes; production requires the durable ledgers from Section 10 and end-to-end fault injection tests.

### 11.2. Java 17 Program — Records, Fixture, and Source Truth

Save **all** of this single Java listing into `OrderProductAssessmentDemo.java` and compile/run with JDK 17. Place nothing before `public final class` and keep all records nested inside. Totals use `BigDecimal` for VND rather than binary `double`.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class OrderProductAssessmentDemo {

    enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    enum Rule {
        CUSTOMER_REQUIRED,
        STATUS_DOMAIN,
        PAID_AMOUNT_POSITIVE,
        PAYMENT_AMOUNT_MATCH,
        PAYMENT_STATE_ALIGNED,
        PAYMENT_INTENT_UNIQUE,
        ARRIVAL_WITHIN_15M,
        CUSTOMER_EXISTS_ASOF
    }

    enum ExecutionState {
        SUCCEEDED, RETRYABLE_FAILURE
    }

    enum Action {
        ACCEPT, ACCEPT_WITH_ALERT,
        QUARANTINE, HOLD_FOR_EVIDENCE, RETRY_EVALUATION
    }

    enum CustomerLookup {
        PRESENT, ABSENT_CONFIRMED, NOT_READY
    }

    record Order(
        int number, String customerId, String status,
        long amountVnd, String paymentIntent,
        int firstArrivalLagMinutes
    ) {
        Order {
            if (number<1 || number>20) {
                throw new IllegalArgumentException(
                    "UNEXPECTED_ORDER_NUMBER"
                );
            }
            Objects.requireNonNull(paymentIntent);
        }
        String orderId() {
            return String.format(
                Locale.ROOT,"O%02d",number
            );
        }
        String logicalKey() {
            return "T1|ORDER_API|B20261210|"+orderId();
        }
        long sourceRevision() { return 1L; }
    }

    record Delivery(
        String deliveryId,Order order
    ) {
        Delivery {
            Objects.requireNonNull(deliveryId);
            Objects.requireNonNull(order);
        }
    }

    record PaymentTruth(
        Long amountVnd,String paymentState,
        boolean ready
    ) {}

    record CheckKey(
        String orderId,Rule rule
    ) {}

    record Decision(
        Outcome outcome,String reasonCode
    ) {
        Decision {
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(reasonCode);
        }
    }

    record Receipt(
        CheckKey key,
        ExecutionState execution,
        Decision decision,
        String errorCode
    ) {
        Receipt {
            Objects.requireNonNull(key);
            Objects.requireNonNull(execution);
            if (execution==ExecutionState.SUCCEEDED
                && decision==null) {
                throw new IllegalArgumentException(
                    "SUCCESS_WITHOUT_DECISION"
                );
            }
            if (execution!=ExecutionState.SUCCEEDED
                && decision!=null) {
                throw new IllegalArgumentException(
                    "ERROR_WITH_DATA_OUTCOME"
                );
            }
        }
    }

    static final Set<String> VALID_STATUSES=
        Set.of(
            "PAID","PENDING","REFUNDED","CANCELLED"
        );

    static Order o(
        int number,String customer,String status,
        long amount,String intent,int lag
    ) {
        return new Order(
            number,customer,status,amount,intent,lag
        );
    }

    static List<Delivery> rawOrders() {
        List<Order> orders=List.of(
            o(1,"C01","PAID",100,"PI01",2),
            o(2,"C02","PAID",200,"PI02",3),
            o(3," ","PAID",150,"PI03",4),
            o(4,"C04","PAID",80,"PI04",1),
            o(5,"C05","PAID",-20,"PI05",6),
            o(6,"C06","PENDING",60,"PI06",2),
            o(7,"C07","PAID",90,"PI07",4),
            o(8,"C08","PAID",110,"PI08",3),
            o(9,"C09","PAID",130,"PI09",2),
            o(10,"C10","PAID",140,"PI10",25),
            o(11,"C11","PAID",75,"PI11",3),
            o(12,"C12","PAID",95,"PI12",-2),
            o(13,"C13","REFUNDED",-40,"PI13",6),
            o(14,"C14","PAID",105,"PI14",3),
            o(15,"C15","CANCELLED",0,"PI15",5),
            o(16,"C16","PAID",115,"PI16",18),
            o(17,"C08","PAID",110,"PI08",1),
            o(18,"C18","UNKNOWN_CODE",125,"PI18",5)
        );

        List<Delivery> deliveries=new ArrayList<>();
        for (Order e: orders) {
            deliveries.add(
                new Delivery("D-"+e.orderId(),e)
            );
        }
        deliveries.add(
            new Delivery("REPLAY-O04",orders.get(3))
        );
        return List.copyOf(deliveries);
    }

    static Set<String> expectedSourceKeys() {
        Set<String> expected=new HashSet<>();
        for (int n=1;n<=20;n++) {
            expected.add(String.format(
                Locale.ROOT,
                "T1|ORDER_API|B20261210|O%02d",n
            ));
        }
        return Set.copyOf(expected);
    }

    static List<Order> canonicalize(
        List<Delivery> raw
    ) {
        Map<String,Order> byBusinessKey=
            new LinkedHashMap<>();
        Set<String> deliveryIds=new HashSet<>();

        for (Delivery d : raw) {
            if (!deliveryIds.add(d.deliveryId())) {
                throw new IllegalStateException(
                    "DUPLICATE_DELIVERY_ID"
                );
            }
            Order previous=byBusinessKey.putIfAbsent(
                d.order().logicalKey(),d.order()
            );
            if (previous!=null
                && !previous.equals(d.order())) {
                throw new IllegalStateException(
                    "SAME_KEY_SOURCE_PAYLOAD_CONFLICT"
                );
            }
        }

        List<Order> result=new ArrayList<>(
            byBusinessKey.values()
        );
        result.sort(Comparator.comparingInt(
            Order::number
        ));
        return List.copyOf(result);
    }

    static Map<String,PaymentTruth> paymentTruth() {
        Map<String,PaymentTruth> truth=new HashMap<>();
        truth.put("PI01",new PaymentTruth(100L,"CAPTURED",true));
        truth.put("PI02",new PaymentTruth(200L,"CAPTURED",true));
        truth.put("PI03",new PaymentTruth(150L,"CAPTURED",true));
        truth.put("PI04",new PaymentTruth(80L,"CAPTURED",true));
        truth.put("PI05",new PaymentTruth(-20L,"CAPTURED",true));
        truth.put("PI06",new PaymentTruth(60L,"PENDING",true));
        truth.put("PI07",new PaymentTruth(90L,"CAPTURED",true));
        truth.put("PI08",new PaymentTruth(110L,"CAPTURED",true));
        truth.put("PI09",new PaymentTruth(120L,"CAPTURED",true));
        truth.put("PI10",new PaymentTruth(140L,"CAPTURED",true));
        truth.put("PI11",new PaymentTruth(75L,"VOIDED",true));
        truth.put("PI12",new PaymentTruth(95L,"CAPTURED",true));
        truth.put("PI13",new PaymentTruth(-40L,"REFUNDED",true));
        truth.put("PI14",new PaymentTruth(105L,"CAPTURED",true));
        truth.put("PI15",new PaymentTruth(0L,"CANCELLED",true));
        truth.put("PI16",new PaymentTruth(null,null,false));
        truth.put("PI18",new PaymentTruth(125L,"CAPTURED",true));
        return Map.copyOf(truth);
    }

    static Map<String,CustomerLookup> customers() {
        Map<String,CustomerLookup> states=new HashMap<>();
        for (int n=1;n<=18;n++) {
            if (n==3) continue;
            String id=String.format(
                Locale.ROOT,"C%02d",n
            );
            states.put(id,
                n==7 ? CustomerLookup.ABSENT_CONFIRMED
                : n==14 ? CustomerLookup.NOT_READY
                : CustomerLookup.PRESENT
            );
        }
        return Map.copyOf(states);
    }

    static boolean blankAsciiSpaces(String s) {
        if (s==null) return true;
        for (int i=0;i<s.length();i++) {
            if (s.charAt(i)!=' ') return false;
        }
        return true;
    }

    static boolean knownStatus(String status) {
        return status!=null
            && VALID_STATUSES.contains(status);
    }

    static Decision d(
        Outcome outcome,String reason
    ) {
        return new Decision(outcome,reason);
    }

    static Map<String,Integer> intentOrderIndex(
        List<Order> canonical
    ) {
        List<Order> sorted=new ArrayList<>(canonical);
        sorted.sort(Comparator.comparingInt(
            Order::number
        ));
        Map<String,Integer> seen=new HashMap<>();
        Map<String,Integer> ordinals=new HashMap<>();

        for (Order order:sorted) {
            int nth=seen.merge(
                order.paymentIntent(),1,Integer::sum
            );
            ordinals.put(order.orderId(),nth);
        }
        return Map.copyOf(ordinals);
    }

    static Decision evaluate(
        Rule rule,Order o,
        Map<String,PaymentTruth> payments,
        Map<String,CustomerLookup> customerReference,
        Map<String,Integer> intentOrdinal
    ) {
        boolean known=knownStatus(o.status());
        PaymentTruth payment=payments.get(
            o.paymentIntent()
        );
        return switch (rule) {

            case CUSTOMER_REQUIRED -> {
                boolean missing=blankAsciiSpaces(
                    o.customerId()
                );
                yield missing
                    ? d(Outcome.FAIL,"CUSTOMER_BLANK")
                    : d(Outcome.PASS,"CUSTOMER_PRESENT");
            }

            case STATUS_DOMAIN -> known
                ? d(Outcome.PASS,"STATUS_ALLOWED")
                : d(Outcome.FAIL,"STATUS_OUTSIDE_DOMAIN");

            case PAID_AMOUNT_POSITIVE -> {
                if (!known) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "UNKNOWN_PAID_APPLICABILITY"
                    );
                }
                if (!"PAID".equals(o.status())) {
                    yield d(
                        Outcome.NOT_APPLICABLE,
                        "VERIFIED_NON_PAID"
                    );
                }
                yield o.amountVnd()>0
                    ? d(Outcome.PASS,"PAID_AMOUNT_POSITIVE")
                    : d(Outcome.FAIL,"PAID_AMOUNT_NOT_POSITIVE");
            }

            case PAYMENT_AMOUNT_MATCH -> {
                if (!known) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "UNKNOWN_PAID_APPLICABILITY"
                    );
                }
                if (!"PAID".equals(o.status())) {
                    yield d(
                        Outcome.NOT_APPLICABLE,
                        "VERIFIED_NON_PAID"
                    );
                }
                if (payment==null || !payment.ready()
                    || payment.amountVnd()==null) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "PAYMENT_REFERENCE_NOT_READY"
                    );
                }
                yield payment.amountVnd()==o.amountVnd()
                    ? d(Outcome.PASS,"LEDGER_AMOUNT_MATCH")
                    : d(Outcome.FAIL,"LEDGER_AMOUNT_MISMATCH");
            }

            case PAYMENT_STATE_ALIGNED -> {
                if (!known) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "UNKNOWN_PAID_APPLICABILITY"
                    );
                }
                if (!"PAID".equals(o.status())) {
                    yield d(
                        Outcome.NOT_APPLICABLE,
                        "VERIFIED_NON_PAID"
                    );
                }
                if (payment==null || !payment.ready()
                    || payment.paymentState()==null) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "PAYMENT_STATE_REFERENCE_NOT_READY"
                    );
                }
                yield "CAPTURED".equals(
                    payment.paymentState()
                )
                    ? d(Outcome.PASS,"PAYMENT_CAPTURED")
                    : d(Outcome.FAIL,"PAID_NOT_CAPTURED");
            }

            case PAYMENT_INTENT_UNIQUE -> {
                if (!known) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "UNKNOWN_PAID_APPLICABILITY"
                    );
                }
                if (!"PAID".equals(o.status())) {
                    yield d(
                        Outcome.NOT_APPLICABLE,
                        "VERIFIED_NON_PAID"
                    );
                }
                Integer index=intentOrdinal.get(
                    o.orderId()
                );
                if (index==null) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "MISSING_INTENT_GROUP_PROOF"
                    );
                }
                yield index>1
                    ? d(Outcome.FAIL,"CONFIRMED_INTENT_DUPLICATE")
                    : d(Outcome.PASS,"FIRST_VERIFIED_INTENT_SALE");
            }

            case ARRIVAL_WITHIN_15M -> {
                int minutes=o.firstArrivalLagMinutes();
                if (minutes<0) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "CLOCK_INTEGRITY_UNKNOWN"
                    );
                }
                yield minutes<=15
                    ? d(Outcome.PASS,"ARRIVED_ON_TIME")
                    : d(Outcome.FAIL,"LATE_ABOVE_15M");
            }

            case CUSTOMER_EXISTS_ASOF -> {
                if (blankAsciiSpaces(o.customerId())) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "CUSTOMER_KEY_MISSING"
                    );
                }
                CustomerLookup lookup=
                    customerReference.get(o.customerId());
                if (lookup==null
                    || lookup==CustomerLookup.NOT_READY) {
                    yield d(
                        Outcome.INSUFFICIENT_DATA,
                        "CUSTOMER_REFERENCE_NOT_READY"
                    );
                }
                yield lookup==CustomerLookup.PRESENT
                    ? d(Outcome.PASS,"CUSTOMER_CONFIRMED")
                    : d(Outcome.FAIL,"CONFIRMED_ORPHAN");
            }
        };
    }

    static List<Receipt> evaluateOneOrder(
        Order order,
        Map<String,PaymentTruth> payments,
        Map<String,CustomerLookup> customers,
        Map<String,Integer> ordinal,
        boolean injectTechnicalFailure
    ) {
        List<Receipt> result=new ArrayList<>();
        for (Rule rule:Rule.values()) {
            CheckKey key=new CheckKey(
                order.orderId(),rule
            );
            if (injectTechnicalFailure
                && "O01".equals(order.orderId())
                && rule==Rule.CUSTOMER_REQUIRED) {
                // A technical attempt failed BEFORE
                // producing any trustworthy outcome.
                result.add(new Receipt(
                    key,
                    ExecutionState.RETRYABLE_FAILURE,
                    null,"SYNTHETIC_EXECUTOR_TIMEOUT"
                ));
            } else {
                result.add(new Receipt(
                    key,ExecutionState.SUCCEEDED,
                    evaluate(
                        rule,order,payments,
                        customers,ordinal
                    ),null
                ));
            }
        }
        return List.copyOf(result);
    }

    static List<Receipt> evaluateInParallel(
        List<Order> canonical,int workers,
        boolean injectTechnicalFailure
    ) throws InterruptedException,ExecutionException {
        if (workers<1 || workers>8) {
            throw new IllegalArgumentException(
                "WORKER_COUNT_OUTSIDE_DEMO_BOUND"
            );
        }
        Map<String,PaymentTruth> payments=paymentTruth();
        Map<String,CustomerLookup> customerRef=customers();
        Map<String,Integer> ordinal=
            intentOrderIndex(canonical);

        ThreadPoolExecutor executor=
            new ThreadPoolExecutor(
                workers,workers,
                0L,TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(32),
                new ThreadPoolExecutor.AbortPolicy()
            );
        try {
            List<Future<List<Receipt>>> futures=
                new ArrayList<>();
            for (Order order:canonical) {
                Callable<List<Receipt>> task=() ->
                    evaluateOneOrder(
                        order,payments,customerRef,
                        ordinal,injectTechnicalFailure
                    );
                futures.add(executor.submit(task));
            }
            List<Receipt> results=new ArrayList<>();
            // Collect in stable submission order.
            for (Future<List<Receipt>> f:futures) {
                results.addAll(f.get());
            }
            return List.copyOf(results);
        } finally {
            executor.shutdownNow();
        }
    }

    static Action rowAction(
        Order order,
        Map<CheckKey,Decision> trusted
    ) {
        boolean hardFail=false;
        boolean hardUnknown=false;
        boolean softIssue=false;

        for (Rule rule:Rule.values()) {
            Decision d=trusted.get(
                new CheckKey(order.orderId(),rule)
            );
            if (d==null) {
                return Action.RETRY_EVALUATION;
            }
            if (rule==Rule.ARRIVAL_WITHIN_15M) {
                if (d.outcome()==Outcome.FAIL
                    || d.outcome()
                       ==Outcome.INSUFFICIENT_DATA) {
                    softIssue=true;
                }
            } else {
                if (d.outcome()==Outcome.FAIL) {
                    hardFail=true;
                } else if (
                    d.outcome()==Outcome.INSUFFICIENT_DATA
                ) {
                    hardUnknown=true;
                }
            }
        }

        if (hardFail) return Action.QUARANTINE;
        if (hardUnknown) return Action.HOLD_FOR_EVIDENCE;
        if (softIssue) return Action.ACCEPT_WITH_ALERT;
        return Action.ACCEPT;
    }

    record Report(
        int rawDeliveries,
        int canonicalArrivals,
        int expectedSource,
        int expectedChecks,
        int technicalFailures,
        BigDecimal rawAmountVnd,
        BigDecimal canonicalAmountVnd,
        BigDecimal paidObservedVnd,
        Set<String> sourceMissing,
        Set<CheckKey> missingTrustedChecks,
        Set<String> badLogicalOrders,
        Map<CheckKey,Decision> trusted,
        Map<Outcome,Integer> outcomeCounts,
        Map<Action,Integer> rowActions,
        boolean canPublish
    ) {
        Report {
            sourceMissing=Set.copyOf(sourceMissing);
            missingTrustedChecks=
                Set.copyOf(missingTrustedChecks);
            badLogicalOrders=Set.copyOf(badLogicalOrders);
            trusted=Map.copyOf(trusted);
            outcomeCounts=Map.copyOf(outcomeCounts);
            rowActions=Map.copyOf(rowActions);
        }
    }

    static Report run(
        int workers,boolean injectTechnicalFailure
    ) throws Exception {
        List<Delivery> raw=rawOrders();
        List<Order> canonical=canonicalize(raw);
        Set<String> sourceExpected=expectedSourceKeys();
        Set<String> actualSourceKeys=new HashSet<>();
        BigDecimal rawAmount=BigDecimal.ZERO;
        BigDecimal canonicalAmount=BigDecimal.ZERO;
        BigDecimal paidObserved=BigDecimal.ZERO;

        for (Delivery d:raw) {
            rawAmount=rawAmount.add(
                BigDecimal.valueOf(d.order().amountVnd())
            );
        }
        for (Order o:canonical) {
            if (!actualSourceKeys.add(o.logicalKey())) {
                throw new IllegalStateException(
                    "DUPLICATE_CANONICAL_LOGICAL_KEY"
                );
            }
            canonicalAmount=canonicalAmount.add(
                BigDecimal.valueOf(o.amountVnd())
            );
            if ("PAID".equals(o.status())) {
                paidObserved=paidObserved.add(
                    BigDecimal.valueOf(o.amountVnd())
                );
            }
        }
        if (!sourceExpected.containsAll(
                actualSourceKeys)) {
            throw new IllegalStateException(
                "UNEXPECTED_SOURCE_ORDER_KEY"
            );
        }
        Set<String> sourceMissing=
            new HashSet<>(sourceExpected);
        sourceMissing.removeAll(actualSourceKeys);

        Set<CheckKey> expectedChecks=new HashSet<>();
        for (Order o:canonical) {
            for (Rule rule:Rule.values()) {
                if (!expectedChecks.add(
                        new CheckKey(
                            o.orderId(),rule
                        ))) {
                    throw new IllegalStateException(
                        "DUPLICATE_EXPECTED_RULE_CHECK"
                    );
                }
            }
        }
        List<Receipt> receipts=evaluateInParallel(
            canonical,workers,injectTechnicalFailure
        );

        Map<CheckKey,Receipt> allAttempts=
            new HashMap<>();
        for (Receipt r:receipts) {
            if (!expectedChecks.contains(r.key())) {
                throw new IllegalStateException(
                    "UNEXPECTED_RULE_RECEIPT"
                );
            }
            Receipt old=allAttempts.putIfAbsent(
                r.key(),r
            );
            if (old!=null) {
                throw new IllegalStateException(
                    "DUPLICATE_OR_CONFLICTING_RECEIPT"
                );
            }
        }

        Map<CheckKey,Decision> trusted=new HashMap<>();
        Set<String> badOrders=new HashSet<>();
        Map<Outcome,Integer> outcomes=
            new EnumMap<>(Outcome.class);
        for (Outcome o:Outcome.values()) {
            outcomes.put(o,0);
        }
        int technicalFailures=0;

        for (Receipt r:allAttempts.values()) {
            if (r.execution()
                !=ExecutionState.SUCCEEDED) {
                technicalFailures++;
                // No trusted data outcome for this check.
                continue;
            }
            Decision decision=r.decision();
            trusted.put(r.key(),decision);
            outcomes.merge(
                decision.outcome(),1,Integer::sum
            );
            if (decision.outcome()==Outcome.FAIL) {
                badOrders.add(r.key().orderId());
            }
        }

        Set<CheckKey> missingTrusted=
            new HashSet<>(expectedChecks);
        missingTrusted.removeAll(trusted.keySet());

        Map<Action,Integer> actions=
            new EnumMap<>(Action.class);
        for (Order o:canonical) {
            Action action=rowAction(o,trusted);
            actions.merge(action,1,Integer::sum);
        }

        int hardProblemRows=
            actions.getOrDefault(
                Action.QUARANTINE,0
            ) + actions.getOrDefault(
                Action.HOLD_FOR_EVIDENCE,0
            ) + actions.getOrDefault(
                Action.RETRY_EVALUATION,0
            );

        int timePass=0,timeFail=0,timeUnknown=0;
        for (Order o:canonical) {
            Decision time=trusted.get(new CheckKey(
                o.orderId(),Rule.ARRIVAL_WITHIN_15M
            ));
            if (time==null) continue;
            switch (time.outcome()) {
                case PASS -> timePass++;
                case FAIL -> timeFail++;
                case INSUFFICIENT_DATA -> timeUnknown++;
                case NOT_APPLICABLE -> {
                    throw new IllegalStateException(
                        "TIMELINESS_MUST_BE_CHECKED"
                    );
                }
            }
        }

        boolean timeSloAchieved=
            timePass+timeFail>0
            && 100L*timePass
                >=98L*(timePass+timeFail)
            && timeUnknown==0;

        boolean businessGatesAllowRelease=
            sourceMissing.isEmpty()
            && missingTrusted.isEmpty()
            && technicalFailures==0
            && hardProblemRows==0
            && timeSloAchieved;

        return new Report(
            raw.size(),canonical.size(),
            sourceExpected.size(),
            expectedChecks.size(),
            technicalFailures,
            rawAmount,canonicalAmount,paidObserved,
            sourceMissing,missingTrusted,
            badOrders,trusted,outcomes,actions,
            businessGatesAllowRelease
        );
    }

    static void check(boolean condition,String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static int count(Report report,Outcome outcome) {
        return report.outcomeCounts()
            .getOrDefault(outcome,0);
    }

    static int actions(Report report,Action action) {
        return report.rowActions()
            .getOrDefault(action,0);
    }

    static void checkVnd(
        BigDecimal actual,long expected,String label
    ) {
        check(actual.compareTo(
            BigDecimal.valueOf(expected)
        )==0,label);
    }

    static void assertOracle(Report r) {
        check(r.expectedSource()==20,
            "source expected must be 20");
        check(r.canonicalArrivals()==18,
            "canonical orders must be 18");
        check(r.rawDeliveries()==19,
            "raw attempts must be 19");
        check(r.sourceMissing().size()==2,
            "two expected orders missing");
        check(r.sourceMissing().contains(
            "T1|ORDER_API|B20261210|O19"),
            "O19 source missing"
        );
        check(r.sourceMissing().contains(
            "T1|ORDER_API|B20261210|O20"),
            "O20 source missing"
        );
        check(r.expectedChecks()==144,
            "144 expected mandatory checks");
        check(r.trusted().size()==144,
            "144 trusted decisions");
        check(r.missingTrustedChecks().isEmpty(),
            "zero missing trusted receipts");
        check(r.technicalFailures()==0,
            "zero technical failures");

        check(count(r,Outcome.PASS)==114,"P=114");
        check(count(r,Outcome.FAIL)==9,"F=9");
        check(count(
            r,Outcome.INSUFFICIENT_DATA
        )==9,"U=9");
        check(count(
            r,Outcome.NOT_APPLICABLE
        )==12,"N/A=12");
        check(r.badLogicalOrders().size()==9,
            "nine distinct orders with FAIL");

        checkVnd(r.rawAmountVnd(),1705,
            "raw amount 1705");
        checkVnd(r.canonicalAmountVnd(),1625,
            "canonical amount 1625");
        checkVnd(r.paidObservedVnd(),1480,
            "observed PAID amount 1480");

        check(actions(
            r,Action.QUARANTINE
        )==7,"seven quarantine");
        check(actions(
            r,Action.HOLD_FOR_EVIDENCE
        )==2,"two hold");
        check(actions(
            r,Action.ACCEPT_WITH_ALERT
        )==2,"two soft alerts");
        check(actions(
            r,Action.ACCEPT
        )==7,"seven row-level accepts");
        check(actions(
            r,Action.RETRY_EVALUATION
        )==0,"zero technical retries");
        check(!r.canPublish(),
            "failed business gates => no publication");
    }

    public static void main(String[] args)
        throws Exception {
        Report oneWorker=run(1,false);
        Report fourWorkers=run(4,false);
        assertOracle(oneWorker);
        assertOracle(fourWorkers);
        check(oneWorker.equals(fourWorkers),
            "logical report must not depend on workers");

        // Loss of one PASS due to technical failure:
        // expected inventory stays 144.
        Report injected=run(4,true);
        check(injected.expectedChecks()==144,
            "fault cannot reduce expected checks");
        check(injected.trusted().size()==143,
            "one trusted check missing");
        check(injected.missingTrustedChecks().size()==1,
            "one missing matching result");
        check(injected.technicalFailures()==1,
            "one technical failure");
        check(count(injected,Outcome.PASS)==113,
            "missing check was originally PASS");
        check(count(injected,Outcome.FAIL)==9,
            "data FAIL must not grow");
        check(count(
            injected,Outcome.INSUFFICIENT_DATA
        )==9,"data U unchanged");
        check(count(
            injected,Outcome.NOT_APPLICABLE
        )==12,"N/A unchanged");
        check(actions(
            injected,Action.RETRY_EVALUATION
        )==1,"O01 must retry");
        check(actions(
            injected,Action.ACCEPT
        )==6,"O01 was one accepted row");
        check(actions(
            injected,Action.QUARANTINE
        )==7,"hard failures unchanged");
        check(actions(
            injected,Action.HOLD_FOR_EVIDENCE
        )==2,"dependent holds unchanged");
        check(actions(
            injected,Action.ACCEPT_WITH_ALERT
        )==2,"late/clock alerts unchanged");
        check(!injected.canPublish(),
            "missing rule check blocks publication");

        System.out.println(
            "source 20 expected, 18 canonical, "
            +"19 raw, missing O19/O20"
        );
        System.out.println(
            "rules 144/144, P114 F9 U9 NA12, "
            +"nine distinct bad orders"
        );
        System.out.println(
            "raw 1705, canonical 1625, "
            +"observed PAID 1480 VND"
        );
        System.out.println(
            "actions: Q7 HOLD2 ALERT2 ACCEPT7"
        );
        System.out.println(
            "one-worker/four-worker reports equal"
        );
        System.out.println(
            "fault: expected144/trusted143/missing1, "
            +"P113 F9 U9 NA12"
        );
        System.out.println(
            "PRODUCT_DECISION=REJECT_PUBLICATION"
        );
    }
}
```

### 11.3. Expected Output from Assertions, Not Execution Logs

```text
source 20 expected, 18 canonical, 19 raw, missing O19/O20
rules 144/144, P114 F9 U9 NA12, nine distinct bad orders
raw 1705, canonical 1625, observed PAID 1480 VND
actions: Q7 HOLD2 ALERT2 ACCEPT7
one-worker/four-worker reports equal
fault: expected144/trusted143/missing1, P113 F9 U9 NA12
PRODUCT_DECISION=REJECT_PUBLICATION
```

In a lab environment with JDK 17:

```text
javac OrderProductAssessmentDemo.java
java OrderProductAssessmentDemo
```

This is **expected output assuming all assertions and execution succeed**; do not claim the code was executed or benchmarked while authoring the lesson. A production application must handle raw first-arrival timestamps, physical JDBC snapshots, leases/fencing, storage receipts, signed reference truth, streaming cutoffs, and consumer apply; this Java demo simplifies arrival lag to an integer field on the canonical record and verifies only semantic fixture invariants.

### 11.4. Invariants Enforced by the Java Practice

1. **Source population:** expected 20 independent of raw 19 / canonical 18, leaving O19/O20 missing.
2. **Transport retry:** O04 delivered twice yields 18 canonical orders.
3. **Business uniqueness:** O17 has a **different order ID** from O08 yet shares PI08, surviving transport dedup to FAIL uniqueness.
4. **Reference truth:** O09 mismatch, O11 VOIDED, O16 ref not ready, O07 orphan, O14 customer ref not ready.
5. **Outcome types:** P114/F9/U9/N/A12 across 144 expected checks; mandatory technical failure drops trusted to 143 without fabricating a data FAIL.
6. **Policy precedence:** HARD FAIL > HARD U > SOFT issue > ACCEPT; O16 HOLDs despite timeliness FAIL.
7. **Worker invariance:** pure rules and task-local receipts produce equal logical reports across one or four workers.
8. **Money arithmetic:** raw 1,705, canonical 1,625, PAID observed 1,480 VND computed via `BigDecimal`; none is approved financial revenue.
9. **Publication gate:** false even when all 144 checks completed in the baseline, due to incomplete sources and hard business defects.
10. **Evidence boundary:** without Finance consumer apply proofs, never interpret this Java Boolean as successful release.

### 11.5. Key Limitations When Moving from Java Lab to Production

| Lab | What Production Must Add |
| --- | --- |
| Immutable `record`, identical raw replay object | Signed payload digests, revision 2 corrections, and conflict event ledger. |
| Fixed integer minute lag field | Original `event_at`/`first_received_at`, timezone, producer clocks, late-event windows. |
| In-memory payment/customer truth maps | Snapshot readiness, bitemporal as-of, CDC offsets, reference completeness. |
| Fixture-scoped `ROW_NUMBER`/intent ordinal | Verified transaction business identity, partial capture / split-order rules. |
| Bounded task pool inside one JVM | Distributed queues, leases, fencing, task submission/receipt persistence. |
| In-memory decision report | Expected/source/run ledger, authoritative trusted receipts, and version keys. |
| Rules inapplicable to non-PAID | Versioned applicability contracts, schema evolution, N/A proof. |
| Single VND integer unit | Currency/FX/tax, rounding, refunds/chargebacks, authoritative settlements. |
| No consumer writer | Atomic decision/outbox, inbox dedup, applied-generation reconciliation. |
| Deterministic fixture oracle | Labeled audits, FP/FN, load/chaos tests, privacy/security, incident SLAs. |

When a worker reports `SUCCEEDED` and the rule emits FAIL, that is a **successful measurement finding defective data**. When a worker times out before emitting a decision, that is an **execution failure** demanding retries and halting measurement completeness—never defaulting to data FAIL. The two differ in both remediation owner and KPIs.

## 12. Designing Acceptance Tests and Post-Fix Verification

### 12.1. A Sound Test Plan Has Three Tiers

1. **Rule-level:** each rule tests PASS/FAIL/U/N/A, boundary, timezone, currency, reference, and applicability cases.
2. **Pipeline-level:** source/raw/canonical keys, expected rule checks, versioned receipts, retries, source corrections, parallelism, and submission failures.
3. **Product-level:** business thresholds, financial reconciliations, protected publication policies, downstream applied versions, and post-release audit operations.

Never use a unit test `assert amount>0` to claim a financial reconciliation product satisfies BR-01..BR-11.

### 12.2. Six-Dimensional Test Suite

| Test ID | Dimension | Input / Action | Expected Evidence |
| --- | --- | --- | --- |
| TC-C01 | Completeness | O03 customer spaces only. | CUSTOMER_REQUIRED FAIL; dependent reference U. |
| TC-C02 | Completeness | Manifest expects O19/O20, source lacks them. | Missing source set exact O19/O20, product HOLD. |
| TC-C03 | Completeness | No manifest yet 18 rows present. | SOURCE_EXPECTATION_UNVERIFIED, never auto-100% source coverage. |
| TC-V01 | Validity | O05 PAID amount −20. | PAID_AMOUNT_POSITIVE FAIL. |
| TC-V02 | Validity | O18 UNKNOWN_CODE. | STATUS_DOMAIN FAIL; four PAID-only checks U. |
| TC-V03 | Validity | O13 REFUNDED −40. | PAID-only checks verified N/A, not PAID amount FAIL. |
| TC-A01 | Accuracy | O09 order 130 / payment 120 sealed. | PAYMENT_AMOUNT_MATCH FAIL. |
| TC-A02 | Accuracy | O16 payment lookup unready. | Trusted U, not confirmed mismatch. |
| TC-S01 | Consistency | O11 PAID/VOIDED. | PAYMENT_STATE_ALIGNED FAIL despite equal amounts. |
| TC-S02 | Referential | O07 customer confirmed absent. | CUSTOMER_EXISTS_ASOF FAIL. |
| TC-S03 | Referential | O14 customer snapshot unsealed. | CUSTOMER_EXISTS_ASOF U, not orphan FAIL. |
| TC-U01 | Uniqueness | Add replay O04 same key/revision/payload. | Raw+1, canonical unchanged, business FAIL unchanged. |
| TC-U02 | Uniqueness | O17 shares PI08, distinct order ID, confirmed duplicate sale. | PAYMENT_INTENT_UNIQUE FAIL O17, O08 PASS. |
| TC-T01 | Timeliness | O10 first lag=25 min. | ARRIVAL_WITHIN_15M FAIL. |
| TC-T02 | Timeliness | O12 lag=−2 min. | Clock integrity U, not PASS merely because negative ≤15. |
| TC-T03 | Timeliness | Exactly 15 min. | PASS if contract includes the 15-min boundary. |

### 12.3. Checking SQL/Java Equivalence

Run both implementations on **identical pinned fixture/snapshot/catalog versions**:

```text
for every (order_id, rule_id):
    sql_outcome == java_outcome
    sql_applicability == java_applicability

global:
    20 source expected / 18 canonical / 19 raw
    144 expected checks
    P114 F9 U9 N/A12
    9 distinct orders with FAIL
    7 QUARANTINE / 2 HOLD / 2 ALERT / 7 ACCEPT
    1625 canonical amount / 1480 PAID observed
```

In this fixture, Java uses `blankAsciiSpaces` and SQL `BTRIM` strips ASCII spaces by default. Across tabs or Unicode whitespace, **the two may diverge**; before production, publish a versioned normalization contract and test negative fixtures rather than assuming Unicode equivalence.

### 12.4. FAIL Counts Need Not Stay Static When Rules Upgrade

Suppose rule `STATUS_DOMAIN@2` adds status `AUTHORIZED` per approved business changes. To evaluate the upgrade:

- Keep both `rules-v1` and `rules-v2` with version tags, effective dates, and affected row sets.
- Run shadow/canary evaluation on the same pinned source snapshot.
- When outcomes flip FAIL→PASS, verify business validity **intentionally changed** rather than claiming the source was fixed.
- Never plot pre/post ratios on one chart while hiding a rule definition change.
- Require Finance/risk approval when rule changes affect release gates.

### 12.5. Testing Missing Rule Instances Under Worker Timeout

Inject a technical failure into `O01/CUSTOMER_REQUIRED`:

```text
expected checks: 144
actual matching trusted: 143
execution failure: 1
missing trusted: 1
observed quality outcomes:
  P113 F9 U9 N/A12
O01 action: RETRY_EVALUATION
product publication: REJECT
```

A dashboard showing 143 actual receipts all marked `SUCCEEDED` is still missing 1 expected check. Never compute coverage as `143/143=100%`. Completion requires retrying O01 on the **exact source/rule/reference snapshots** or holding/escalating when budgets expire.

### 12.6. Testing Stale and Conflicting Results

| Scenario | Mandatory Outcome |
| --- | --- |
| Result from `dq-rules-v0` inside a v1 run | STALE_RESULT, excluded from P/F/U/N/A. |
| Result using payment snapshot R2 inside a run pinned to R1 | VERSION_MISMATCH, new generation/re-evaluation. |
| Two workers share evaluation key and fingerprint | Idempotent duplicate attempt, one trusted result, attempt audit preserved. |
| Two workers share key with differing outcomes/fingerprints | DUPLICATE_CONFLICT, never last-writer-wins. |
| Worker A with stale lease token commits after B | Fencing rejects A; never overwrites authoritative result. |
| Worker commits then loses ACK | Retry reads committed result without duplicating quarantine/outbox side effects. |
| Full run expected yet one partition never submits tasks | Independent manifest/run inventory catches missing partition; never PASS. |

### 12.7. Testing Source Corrections and Downstream Retraction

In an advanced check, the source owner approves O09 revision 2 with amount=120. After correction:

```text
before current source snapshot:
  O09 amount 130
  PAYMENT_AMOUNT_MATCH = FAIL
  canonical sum 1625; observed PAID sum 1480

after authoritative source revision2:
  O09 amount 120
  PAYMENT_AMOUNT_MATCH = PASS
  canonical sum 1615; observed PAID sum 1470

not automatically fixed:
  O19,O20 missing
  O11 VOIDED, O17 duplicate, O05 amount negative
  O14/O16 source or reference U
  timeliness and other business gates
```

Assert that correction does **not** raise canonical order count from 18 to 19. Data marts may need updates/retractions of old contributions via approved generations, and consumers need applied-generation or compensating effects. Audits retain historical O09 FAIL rather than overwriting without lineage.

### 12.8. Testing Completeness After Source Backfill

If O19/O20 arrive late and pass source verification, canonical arrivals rise to 20. With eight mandatory rules per arrived record, **the new generation's expected check count is 160**, no longer 144.

- Never report 144/144=100% coverage and publish a new 20-order generation without running the 16 new checks.
- Never assign O19/O20 PASS outcomes upfront; evaluate records, reference readiness, payment states, and timestamps freshly.
- Post-cutoff backfill can bring current source coverage to 20/20 while preserving the prior period's **historical timeliness breach**.
- Never silently push cutoffs later to look SLA-compliant; keep current vs as-of snapshot metrics separate.

### 12.9. Testing Consumer Reconciliation

```text
approved_product_generation = G2
required_consumers = {FINANCE_MART, REVENUE_DASHBOARD}

consumer receipts:
  FINANCE_MART        applied_generation=G2
  REVENUE_DASHBOARD   applied_generation=G1

consumer_applied_coverage = 1/2, not 2/2
product_delivery_complete = false
```

Never use `MAX(applied_generation)` to declare consumers synced. Verify **every required consumer**, logical key counts, monetary effects, deletes/corrections/retractions, and stale snapshots. A release "committed in DQ" does not mean the data product reached users.

### 12.10. Performance Tests Must Never Relax Business Completeness

Benchmarks scaling workers/shards must keep **identical source snapshots, expected keys, rule versions, and complete business truth**. Track:

```text
raw deliveries/s
canonical events/s
trusted matching rule evaluations/s
missing and stale check count
P/F/U/N/A distributions by rule and source
CPU / heap / GC / p95, p99 latency
reference QPS, warehouse I/O, queue backlog
consumer applied-generation latency
```

Never call an approach hitting 200k checks/s "faster" if it evaluates only 70% of mandatory rules while the baseline ran 100%; **correctness and full coverage come before throughput**.

### 12.11. Final Acceptance Matrix

| Acceptance Criterion | Evidence | Current Fixture Status | Post-Improvement Pass Condition |
| --- | --- | --- | --- |
| AC-01 Expected source complete | Verified expected vs canonical key set | 18/20 FAIL | Missing=0, unexpected=0, or approved manifest correction. |
| AC-02 Zero source version conflicts | Raw revision/fingerprint/authority | Zero conflicts in fixture | Same key/revision conflicts=0. |
| AC-03 Mandatory measurement complete | Expected checks vs matching trusted results | Oracle 144; live ledger absent | New generation expected=trusted, stale/missing=0. |
| AC-04 Hard validity/ref/accuracy pass | Rule receipts + sealed refs | Multiple hard FAIL/U | Zero unresolved hard FAIL/U or narrowly approved exception. |
| AC-05 Zero duplicate business payments | Intent authority, original & later orders | O17 FAIL | Zero confirmed duplicate sales in approved view; proper retractions. |
| AC-06 Timeliness meets contract | Event time and first arrival | 88.24%, one clock U | ≥98% applicable and all clock exceptions resolved/approved. |
| AC-07 Financial reconciliation | Approved payment/Finance ledger | Not approved | Exact count/amount/balance alignment per scope. |
| AC-08 Consumer generation adoption | Required consumer receipts | No final generation | All required consumers apply and reconcile approved version. |
| AC-09 Post-release recurrence | Source/consumer monitoring | Not observed | Observation window met with zero unapproved root-cause recurrence. |

These acceptance criteria turn "improvements made" into **reproducible tests**. Never substitute pretty numbers on slides for accountable sign-off.

## 13. Designing Business-Meaningful Product Scorecards

### 13.1. Four Scorecard Layers to Present Together

| Layer | Metric | Fixture Result | Interpretation |
| --- | --- | --- | --- |
| Source integrity | Expected 20 / arrived 18 / missing 2 / raw 19 | **90%** coverage | Source incomplete, release blocker. |
| Measurement integrity | Expected 144 / trusted matching ? | **Oracle** 144/144; persistence unproven | Never treat oracle as executor evidence. |
| Data quality | P114/F9/U9/N/A12 with rule breakdown | Multiple hard FAIL/U | Fails business acceptance. |
| Product effect | Row Q7/H2/Alert2/Accept7; consumer G2 pending | **REJECT_PUBLICATION** | No approved revenue / consumer apply. |

A `Quality score` may supplement trend tracking, yet must **never** mask gates. A dataset scoring 95% weighted average still fails financial closing if one amount violates truth or one payment is double-counted.

### 13.2. What Validly Changes a Score?

Three distinct kinds of shifts:

- **Source fix:** same business rule version yet cleaner source data; credible when backed by authoritative corrections.
- **Measurement fix:** higher DQ check coverage or reference readiness; FAIL counts can rise via better detection rather than worse data.
- **Rule-contract change:** applicability, thresholds, or domains updated via business approval; requires re-baselining and versioning rather than calling it a data fix.

Always display source/ref/rule/policy versions alongside figures. Lowering expected from 20 to 18 pushes source coverage to 100% **without improving data**, unless producer/business authority proves those two IDs were never truly expected.

### 13.3. Measurement Reliability and False Positives/False Negatives

On a sampled labeled audit:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}.
\]

Requires independent ground truth / labeling policy, sample design, and scope. Reviewing only flagged FAIL rows cannot estimate false negatives among PASSes. `U` and `MISSING_RESULT` never auto-classify into TP/FP/FN; without ground truth, report NOT_ESTIMABLE and plan audit sampling.

The fixture contains 9 confirmed FAIL rule instances, yet **overall precision/recall cannot be inferred** without an independent audit across the entire population (false negatives may lurk inside PASS checks). True business accuracy requires payment authority and/or invoice truth; status validity PASS does not prove revenue accuracy.

### 13.4. Defect Metrics by Source and Business Impact

| Metric | Meaning | Miscounting Risk |
| --- | --- | --- |
| `failed_rule_instances` | 9 FAIL outcomes out of 144 oracle checks. | Confusing with 9 customers. |
| `distinct_bad_orders` | 9 source orders with ≥1 FAIL. | Omitting missing O19/O20. |
| `hard_fail_orders` | 7 orders requiring QUARANTINE under policy. | Mixing O10/O16 late-only/unknowns. |
| `hard_unknown_only_orders` | O14/O16 requiring HOLD. | Turning U into false PASS or FAIL. |
| `confirmed_business_duplicate` | O17 is later duplicate of PI08. | Counting replay O04 as business duplicate. |
| `missing_source_orders` | O19/O20 unarrived. | Recording 0 because rows are absent. |
| `payment_truth_discrepancy` | O09 10 VND off ledger. | Ignoring source/ref readiness. |
| `financial_loss_vnd` | **NOT_ESTABLISHED**. | Treating arithmetic discrepancy as actual cash loss. |

O09's 10 VND delta is an **observed amount discrepancy** on one record—not automatically a refund, revenue loss, or realized cash loss. Quantifying financial impact requires invoices, postings, fees, refunds, severity, and Finance sign-off.

### 13.5. Honest Stakeholder Visual Status Without False Green

```yaml
product_assessment:
  product_id: "ORDER_PAYMENT_DAILY"
  contract: "contract-v1"
  source:
    expected: 20
    arrived: 18
    missing: ["O19","O20"]
    coverage_pct: 90
    status: "FAILED_BUSINESS_GATE"
  measurement:
    oracle_rule_instances: 144
    oracle_outcomes:
      PASS: 114
      FAIL: 9
      INSUFFICIENT_DATA: 9
      NOT_APPLICABLE: 12
    persisted_trusted_receipts: "NOT_OBSERVED_IN_FIXTURE"
    state: "NOT_VERIFIED_FOR_RELEASE"
  business:
    confirmed_hard_fail_orders: 7
    hard_unknown_only_orders: 2
    soft_alert_only_orders: 2
    acceptable_rows_in_staging: 7
    observed_paid_total_vnd: 1480
    approved_revenue_vnd: null
  decision:
    publication: "REJECT_PUBLICATION"
    finance_signoff: "PENDING"
    consumers_applied: "NOT_APPLICABLE_BEFORE_APPROVED_RELEASE"
  evidence_status: "SYNTHETIC_LEARNING_FIXTURE"
```

Keeping `oracle_rule_instances=144` separate from `persisted_trusted_receipts NOT_OBSERVED` prevents dashboards from confusing an illustrative SQL query with certified executor completion.

## 14. Pipeline Monitoring, SLAs, and Feedback Loops

### 14.1. Independent Heartbeats Must Catch What Never Arrived

```mermaid
flowchart LR
    X["Expected producer day/partition windows"] --> A["Source gap monitor"]
    X --> B["Run/check inventory monitor"]
    A --> I["Source owner incident"]
    B --> C["Expected rule receipts versus trusted"]
    C -->|missing/stale| D["Executor/SRE incident"]
    C -->|trusted FAIL/U| E["Data source/ref owner incident"]
    E --> F["Approved correction/recheck"]
    F --> G["Versioned product gate"]
    G --> H["Required consumer applied-generation monitor"]
    H --> J["Durability / recurrence and cost analysis"]
```

If DQ workers die, `count(FAIL)=0` occurs simply because **nobody is measuring**, not because data is clean. An independent expected-run monitor fed by the scheduler/manifest must raise `EXPECTED_RUN_NOT_OBSERVED` even if the evaluator stops beating. Likewise, missing cost/finance inputs never imply `EF=0`.

### 14.2. Mandatory Monitoring Metrics

```text
source_expected_keys / canonical_arrived_keys
source_missing_keys / unexpected_keys
raw_delivery_attempts / transport_replays
canonical_source_version_conflicts

expected_rule_instances
trusted_matching_results
P / F / U / N/A / MISSING / STALE / CONFLICT
evaluator_execution_errors and retry age
rule version / source snapshot / reference readiness

confirmed hard issues, soft exceptions, waivers
quarantine backlog and time to source correction
product generation and publication decision
consumer applied-generation coverage
financial reconciliation delta and evidence age
root-cause recurrence and cost of failure
```

Keep metric labels low-cardinality by source, rule, owner tier, and bounded error codes—never include customer IDs, raw payment intents, or invoice refs in labels. Store per-event evidence inside an ACL-protected, retention-bound audit vault.

### 14.3. Three Distinct SLO Classes

| SLO | Denominator / State | Never Confuse With |
| --- | --- | --- |
| Producer completeness | Verified expected keys/windows by cutoff. | Raw arrived counts or event freshness. |
| DQ evaluation completeness | Expected rule checks holding matching trusted receipts by deadline. | Submitted futures or worker SUCCEEDED without persisted receipts. |
| Product/consumer availability | Approved contract-compliant generation applied by required consumers before deadline. | Deployed source fix or completed DQ job. |

A day with strong source coverage yet unsealed payment truth still faces `HOLD`; a day with complete P/F checks whose consumers haven't updated still fails the delivery SLO.

### 14.4. Owner-Routed Alerts by Incident Type

| Alert | Trigger Event | First Owner |
| --- | --- | --- |
| SOURCE_KEYS_MISSING | O19/O20 unarrived by cutoff. | Order producer / ingestion SRE. |
| PAYMENT_LEDGER_MISMATCH | Verified O09 discrepancy. | Payment/source + Finance. |
| PAYMENT_STATE_CONFLICT | O11 PAID/VOIDED. | Payment service / source owner. |
| BUSINESS_DUPLICATE_INTENT | O17 duplicate PI08. | Order domain owner + Finance. |
| REFERENCE_NOT_READY | O14/O16 U. | Registry / payment CDC owner. |
| CHECK_RESULT_MISSING | Worker O01 technical timeout. | DQ platform / SRE. |
| TIMELINESS_CLOCK_U | O12 negative lag. | Clock / ingestion owner. |
| CONSUMER_VERSION_STALE | Required consumer stays on G1 after G2 approved. | Consumer / data product owner. |
| DQ_MONITOR_SILENT | Expected run fails to appear. | Independent scheduler / SRE. |

Never route an API timeout to the customer source owner as a "confirmed customer orphan" lacking reference proof.

### 14.5. Tracking Remediation via a Funnel

```text
DETECTED
  -> TRIAGED
    -> SOURCE_FIX_DEPLOYED
      -> SOURCE_CORRECTNESS_VERIFIED
        -> REQUIRED_CONSUMERS_APPLIED
          -> OBSERVING_FOR_RECURRENCE
            -> DURABLY_RESOLVED

possible branches:
  TECHNICAL_RETRY_PENDING
  WAITING_FOR_REFERENCE_TRUTH
  QUARANTINED_FOR_CONFLICT
  REOPENED_ROOT_CAUSE
  WAIVED_BY_APPROVED_POLICY
```

Measure stage aging, time-to-source-verify, time-to-consumer-apply, and recurrence across sufficient horizons. A ticket marked DONE is not `DURABLY_RESOLVED` while consumers remain stale or the recurrence horizon is incomplete.

### 14.6. Post-Deployment Verification Monitoring

Following source or Java-rule updates, continuously track:

1. **New** defects relative to verified source exposure, not only backfilled historical defects.
2. FP/FN over an independent labeled sample, including rows marked PASS.
3. Partition-level source and measurement completeness to catch out-of-pipeline losses.
4. `U` rates driven by reference readiness and CDC lag.
5. Confirmed duplicate business intents vs transport retries vs legitimate multi-captures.
6. Financial truth reconciliation and change approvals.
7. Consumer applied generations, retractions, and idempotency.
8. Cost per durable repair across prevention/appraisal/IF/EF with pinned accounting policies.

Declare a period "stable" only when scope/horizon, manifest/monitor readiness, and owner approvals are explicit; otherwise report `PROVISIONAL`.

## 15. Measuring Improvement Efficacy, Costs, and Business Value

### 15.1. Five Post-Intervention Evaluation Axes

| Axis | Fixture Baseline | Expected Post-Fix Target | Evidence |
| --- | --- | --- | --- |
| Completeness | 18/20=90%. | 100% expected source at cutoff; zero missing keys. | Producer manifest + canonical anti-join. |
| Measurement trust | Oracle 144, actual absent; injected 143/144. | 100% matching trusted mandatory checks on new generation. | Expected checks/attempts/results ledgers. |
| Six-dimensional defects | F9/U9 in fixture. | Zero unresolved HARD F/U per business gate; SOFT timeliness ≥98%. | Rule breakdown, signed references, sampling audit. |
| Consumer correctness | No approved generation. | Required consumers share approved generation; amounts/retractions reconcile. | Applied-generation and reconciliation receipts. |
| Repair sustainability | No root-cause history yet. | Source fixes, rule verification, consumer apply, zero recurrence over horizon. | Incident/lineage/cohort monitoring. |

**Never** set a goal like "F9→0 immediately by dropping 9 rows," because dropping defects destroys completeness. Targets must rely on authoritative source remediation and **preserving the full population**. Once O19/O20 backfill, rule instances grow from 144→160, requiring normalized metric/scope comparisons.

### 15.2. Knowing Which Metrics Can Be Computed Right Now

From the fixture, we can **definitively compute under fixture assumptions**:

- Source missing 2, coverage 90%.
- Oracle 144 rule decisions: P114/F9/U9/N/A12.
- Observed PAID sum 1,480 VND—**not** published revenue.
- Transport duplicate O04, confirmed business duplicate O17.
- Timeliness 15/(15+2)=88.24% plus one U_CLOCK.
- Row actions Q7/H2/Alert2/Accept7.

What **cannot yet be inferred**:

- Realized money lost, paid compensations, or legal exposure.
- Product-wide true defect prevalence, recall, or precision without an independent labeled audit.
- Actual engineering/compute remediation cost without timesheets or cloud billing.
- Causal business savings attributable to one fix without a counterfactual.
- 30/60/90-day durable efficacy without an observation window and recurrence data.

### 15.3. Measuring Cost of Quality Without Double Counting

An economic plan classifies costs into:

| Category | Scenario Example | Proof Required |
| --- | --- | --- |
| Prevention | Fixing producer contracts, CI gates, developer training. | Approved project tasks/invoices without double-counting recurring investments. |
| Appraisal | Running SQL/Java rules, reference lookups, independent audits, monitoring. | Billable workloads/cost centers, price books, verification coverage. |
| Internal failure | Triage, quarantine, source replay, backfill, revalidation. | Incident/job IDs, approved labor/cloud costs, consumer scope. |
| External failure | Refunds, restated reports, support SLAs, downstream incidents. | Finance/customer records—never infer directly from FAIL counts. |

\[
\mathrm{COQ}=P+A+IF+EF.
\]

This is a **classification model**, never an automated rule treating the 1,480 VND observed paid sum as a loss. One invoice may overlap O09/O11/O17 and multiple rule FAILs; track costs by unique cost-event ID, allocating shares summing to 100% (or UNALLOCATED) rather than multiplying the invoice by affected record counts.

### 15.4. Framing Falsifiable Improvement Hypotheses

Example:

> "Adding a producer source contract on `payment_intent_id` plus an approved uniqueness ledger reduces confirmed duplicate business sales per 10,000 verified expected orders **without** raising false-positive quarantine on legitimate partial captures; all affected consumers apply right-generation retractions."

To test:

1. Pin baseline/pre-period, cutoff, sources, unique-sale semantics, and rule version.
2. Curate an independent labeled set of confirmed duplicates and legitimate splits.
3. Run the candidate in shadow against identical source snapshots.
4. Measure FP/FN, remediation cost, duplicate escape rate, and consumer apply correctness.
5. Roll out/canary through risk gates while tracking recurrence and source completeness.
6. Where possible, apply control groups / DiD / interrupted time series accounting for pre-trends and seasonality—never call observed deltas causal savings without proof.

### 15.5. Cost Savings Must Never Sacrifice Mandatory Quality

Suppose someone proposes dropping `PAYMENT_AMOUNT_MATCH` to cut reference-lookup costs. Throughput rises and `U` drops simply because **those checks no longer run**—yet O09 mismatches and O16 readiness defects slip past, escalating Finance risk. If BR-05 is mandatory, dropping the rule for CPU savings is unacceptable; optimize via snapshot-pinned caching, batched lookups, indexing, bounded concurrency, or faster reference CDC **while keeping full expected rule inventories and false-negative guards**.

### 15.6. Prioritizing by Impact × Uncertainty × Fixability

Capture:

```text
issue_scope             amount discrepancies / source gaps / clock
observed impact         confirmed vs unconfirmed
business severity       HARD gate / SOFT SLO / regulatory
probability of recurrence (estimated)
worst credible consequence
estimated prevention + remediation costs
dependency / time to evidence
data-owner approval and rollback
```

Never assign `unpriced risk=0 VND`. A rare high-severity defect outranks hundreds of minor formatting errors with low economic impact; a rosy "predicted ROI" never overrides mandatory compliance gates.

### 15.7. Before/After Comparisons Must Preserve Business Semantics

After remediation:

```text
before (current fixture):
  expected source 20
  arrived 18
  expected checks 144
  source coverage 90%

after O19/O20 backfill:
  expected source 20
  arrived 20
  expected checks 160
  source coverage 100%
```

**That alone does not mean all quality PASSED.** The 16 new rule checks must execute, O09/O11/O17 still need fixes, timeliness/clock needs review, and consumer proof is pending. Always report metric changes alongside rule/catalog versions, run generation, reference as-of, and denominators.

### 15.8. Tracking Durable Resolution Instead of Ticket DONE Counts

A repair lifecycle advances through:

```text
SOURCE_FIX_DEPLOYED
    -> SOURCE_VERIFIED
        -> REQUIRED_CONSUMERS_APPLIED
            -> OBSERVED_30D_NO_RECURRENCE
                -> DURABLY_RESOLVED
```

A case under 30 days post-consumer-apply is **right-censored / OBSERVING**, never counted as "non-recurring." If upstream data was fixed while consumers still serve stale snapshots, closure fails. Measure cost per **durably resolved case** with explicit scope, horizon, and approvals rather than counting commit hashes as successful repairs.

### 15.9. Risk-Aware Budgeting Instead of Imaginary Monetary Estimates

| Workstream | Cost Inputs to Gather | Missing Data | How to Frame in Business Case |
| --- | --- | --- | --- |
| WS-SOURCE | SRE hours, message replay, source compute. | Job invoices / timesheets. | Estimated range, unrealized until verified. |
| WS-PAYMENT | Payment/Finance analysis, ledger fixes, audits. | Settlement actuals / chargebacks. | Tracked by verified transaction ID. |
| WS-RULES | Engineering, compute, reference QPS. | Price books / cost centers. | Marginal appraisal cost subject to coverage. |
| WS-REF | CDC capacity, snapshot generation, SLA delays. | Reference load/runtime telemetry. | Model readiness gains and fewer U's. |
| WS-UNI | Dedup engineering and consumer compensations. | Legitimate split labels / actual duplicate exposure. | FP/FN and net-impact scenarios. |
| WS-MON | Monitoring infra and incident response. | Baseline alert coverage/costs. | Blind-spot reduction, not raw FAIL counts alone. |

Never double-count **projected lost revenue** alongside **actual paid refunds** describing the same impact; keep realized, allocated, modeled scenario, and unpriced risk distinct.

## 16. Publication Operations: From HOLD to Approved Generation

### 16.1. Versioning State as an Explicit State Machine

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> EVALUATING: freeze expected populations
    EVALUATING --> RECONCILING: workers persisted evidence
    RECONCILING --> HELD: missing source / hard FAIL / U / stale
    HELD --> EVALUATING: approved source/ref correction generation
    RECONCILING --> APPROVED: all gates met + signoffs
    APPROVED --> PUBLISHING: atomic decision + outbox
    PUBLISHING --> CONSUMER_APPLIED: required consumer receipts
    CONSUMER_APPLIED --> OBSERVING: monitor stability
    OBSERVING --> CLOSED: no recurrence + horizon met
    OBSERVING --> HELD: confirmed regression
```

This is a **logical** model; runtime mechanics may vary. Every state transition requires durable audit records, source/reference/policy versions, owner IDs, and fencing/idempotency. `APPROVED` does not prove consumers applied the update; `CONSUMER_APPLIED` demands independent receipts.

### 16.2. Step-by-Step Closing-Day Runbook

1. **Collect:** fetch verified producer expected manifest for cutoff, check partition completeness / O19 / O20, pin raw deliveries and source versions.
2. **Canonicalize:** reject same-revision payload conflicts, dedup O04 transport replays, check O08/O17 business uniqueness against authority.
3. **Freeze references:** verify payment/customer snapshot readiness and valid-time prior to dependent checks.
4. **Plan:** populate expected rule inventory from canonical source snapshot × mandatory catalog—never derive expected from worker counts.
5. **Execute:** evaluate pure SQL/Java rules emitting P/F/U/N/A while tracking attempt states separately under bounded retries and pinned contexts.
6. **Reconcile:** diff expected vs trusted check sets and inspect version/evidence conflicts; incomplete measurement triggers HOLD rather than fake data FAILs.
7. **Assess:** apply business gates BR-01..BR-11, row policies, and batch scope; existing hard gaps force REJECT.
8. **Remediate:** source owners fix defects, references seal, new generations re-evaluate, and approvals sign off.
9. **Publish:** atomically write decision + outbox for the approved generation targeting exact consumer scopes.
10. **Verify:** all required consumers apply and reconcile orders, payments, and retractions; monitor alerts and 30/60/90-day recurrence.

### 16.3. Sample Decision Record

```yaml
publication_decision:
  decision_id: "SYN-DEC-B20261210-001"
  product_id: "ORDER_PAYMENT_DAILY"
  contract_version: "contract-v1"
  source_snapshot: "ORDERS-S1"
  payment_snapshot: "PAYMENT-R1"
  customer_snapshot: "CUSTOMER-R1"
  ruleset_version: "dq-rules-v1"
  policy_version: "product-policy-v1"
  source_expected: 20
  source_arrived: 18
  missing_source_keys: ["O19","O20"]
  quality_oracle:
    P: 114
    F: 9
    U: 9
    NA: 12
  trusted_execution_evidence: "NOT_PERSISTED_BY_THIS_EXAMPLE"
  failed_requirements: [
    "BR-01","BR-03","BR-04","BR-05",
    "BR-06","BR-07","BR-08","BR-09"
  ]
  decision: "REJECT_PUBLICATION"
  approved_revenue_vnd: null
  finance_approval: "NOT_GRANTED"
  exception_scope: null
  owner: "synthetic-product-owner"
  evidence_type: "synthetic-training-fixture"
```

`null` approved revenue means **unverified for release**, not 0 VND. Dashboards must never show "zero revenue" when data is untrustworthy—that misleads decisions just as badly as publishing wrong revenue.

### 16.4. Durable Publication and Consumer Ledger (Reference Schema)

```sql
CREATE TABLE dq_capstone.product_generations (
    product_id text NOT NULL,
    generation_id text NOT NULL,
    contract_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    ruleset_version text NOT NULL,
    policy_version text NOT NULL,
    generation_state text NOT NULL CHECK (
        generation_state IN (
            'HELD','APPROVED','PUBLISHING',
            'PUBLISHED','REVOKED'
        )
    ),
    evidence_ref text NOT NULL,
    PRIMARY KEY(product_id,generation_id)
);

CREATE TABLE dq_capstone.consumer_apply_receipts (
    product_id text NOT NULL,
    generation_id text NOT NULL,
    consumer_id text NOT NULL,
    applied_at timestamptz NOT NULL,
    consumer_checkpoint text NOT NULL,
    reconciliation_evidence_ref text NOT NULL,
    PRIMARY KEY (
        product_id,generation_id,consumer_id
    ),
    FOREIGN KEY(product_id,generation_id)
      REFERENCES dq_capstone.product_generations (
        product_id,generation_id
      )
);
```

This schema omits full ownership, expected consumer IDs, transaction integrity across source/target, outbox/inbox, signing, and ISO/SLA controls. **Never INSERT an `APPROVED` generation for a failing fixture**; the DDL simply illustrates where audit/generation receipts belong when an actual product passes acceptance.

### 16.5. Rollback and Reopen Conditions

An approved generation must be **revoked or compensated** if:

- A manifest update uncovers missing or unexpected source keys.
- New independent payment truth refutes previously confirmed amounts/states.
- A source revision or same-key payload conflict emerges post-release.
- Required consumers applied wrong generations or duplicated effects.
- Rule version drift or normalization bugs produced a false quality PASS.
- Business/risk owners revoke an exception or uncover an invalid policy approval.

During rollback, retain both old and new snapshots and reconcile consumer effects—never wipe published history or edit `event_at` to "fix" late SLA records.

### 16.6. When Partial Release Is Properly Authorized

Where another product (unlike `contract-v1` final finance) allows partial releases:

```text
partial_run:
  unique product_generation_id
  eligible_source partitions / logical order keys
  excluded_missing or quarantined keys
  denominator explicitly bound to eligible scope
  source and rule versions pinned
  label "PARTIAL / NOT FINAL SETTLEMENT"
  impacted consumers approved and isolated
  exact remaining gap and expiry
  owner + risk approval + rollback trigger
```

Never present a partial-scope sum as `SUM over complete source manifest`. If consumer isolation cannot be enforced, **do not permit partial release** even with a ticket waiver.

### 16.7. Consumer Reconciliation Checks Beyond Row Counts

A mart holding all 18 rows yet carrying O09 amount 130 after source correction to 120 fails consistency despite matching row counts. Beyond expected key-sets, verify:

- Approved generation and source revision.
- Payment intent uniqueness plus excluded/compensated keys.
- Amount/currency/state truth per key, aggregates, and reconciliation deltas.
- Timeliness and source manifest cutoff semantics.
- Applied retraction/compensation audits and idempotency.
- Every required consumer independently, not merely the fastest one.

### 16.8. Operating Costs and What Not to Do

When hard accuracy or financial mismatches arise, prioritize **containment and preserving financial/source truth** rather than looping retries endlessly to "hit KPIs." Retries must be idempotent, bounded, and cost-owned. Never let heuristics synthesize missing O19/O20 values or invent C07 in customer master to flip referential FAIL to PASS.

## 17. Anti-Patterns in Product Evaluation and Improvement Planning

### 17.1. Confusing "Syntactically Valid" with "Business Ready"

| Anti-Pattern | Consequence | Correction |
| --- | --- | --- |
| JSON parses cleanly → product PASS. | O05/O09/O11 remain wrong on sign, ledger, state. | Check all six dimensions + independent truth. |
| Only run regex / NOT NULL. | Misses missing source keys and payment duplicates. | Add manifest/ledger/reference/uniqueness rules. |
| Calling `SUM(PAID)` finalized revenue. | 1,480 VND masks hard defects and two missing keys. | Enforce release gates + Finance reconciliation. |
| Fixing O09 via `UPDATE amount=120` directly in mart. | No approved source revision; upstream stays wrong. | Source owner fix, new generation, downstream retraction. |
| Deleting all FAIL rows to boost PASS rate. | Destroys source completeness and true totals. | Separate quarantine, fix source, reconcile expected keys. |
| Using an `average quality score` to override accuracy FAIL. | Hard monetary errors masked by cheap PASSes. | Keep hard gates separate from weighted scores. |

### 17.2. Miscounting Sources, Rules, and Uniqueness

| Anti-Pattern | Consequence | Correction |
| --- | --- | --- |
| 19 raw deliveries = 19 expected orders. | O04 replay hides missing sources. | Expected=20, canonical=18, raw=19. |
| Two deliveries of O04 = confirmed duplicate sale. | False uniqueness violation. | Use stable logical key/revision; dedup transport. |
| O08/O17 sharing PI08 treated as one order via PI key. | Erases second source order and hides business duplicate. | Canonicalize by order ID; check uniqueness by intent. |
| Matching `COUNT(*)` totals ⇒ source complete. | Missing and unexpected keys cancel out. | Two-way set anti-join. |
| Shrinking manifest expected 20→18. | Fakes 100% source coverage. | Require producer-approved manifest update or backfill. |
| Backfilling O19/O20 while keeping expected checks at 144. | Skips 16 mandatory checks. | New generation requires expected 20×8=160. |
| Counting source revision 2 as a new order. | Doubles amounts and counts. | Use authoritative current revision + retraction. |
| Grouping uniqueness purely on identical string PI08. | Falsely flags legitimate splits/partial captures. | Verify transaction semantics and labeled ground truth. |

### 17.3. Conflating U / N/A / MISSING / FAIL

| Anti-Pattern | Consequence | Correction |
| --- | --- | --- |
| O18 UNKNOWN_CODE ⇒ PAID-only N/A. | Applicability unproven. | Status FAIL, conditional U. |
| O16 unsealed payment ref ⇒ amount mismatch FAIL. | False financial defect, improper quarantine. | Emit U/REFERENCE_NOT_READY and recheck later. |
| Payment API timeout ⇒ orphan/payment FAIL. | Infrastructure error labeled data defect. | Record retryable execution failure without data outcome. |
| O12 negative lag ⇒ PASS because negative ≤15. | Hides clock integrity defect. | Emit timeliness U_CLOCK and run clock RCA. |
| O03 blank customer ⇒ customer existence FAIL. | Cannot prove orphan on an empty key. | Customer required FAIL, dependent lookup U. |
| 144 SQL oracle rows ⇒ 100% evaluator coverage. | Green dashboard with zero worker receipts. | Reconcile expected vs persisted trusted results. |
| 143 actual + 1 stale ⇒ 144/144 coverage. | Stale version masks missing matching receipt. | Verify source/rule/ref/generation fingerprints. |
| Defining pass share as `P/(P+F+U+N/A)`. | U and N/A distort applicability rate. | Use `P/(P+F)` plus separate coverage/U/N/A. |

### 17.4. Misdirected Remediation

| Anti-Pattern | Why It Fails | Proper Fix |
| --- | --- | --- |
| Deploy a new rule then close all incidents. | Rule code edits do not fix upstream source facts. | Fix source, re-evaluate, and verify consumer apply. |
| Fix O09 upstream while Finance mart stays on revision 1. | Consumers keep reading stale amounts. | Verify applied generation and retract/compensate. |
| Ticket DONE = durable fix. | Lacks recurrence horizon and stability monitoring. | Follow durable closure state machine. |
| Patch a consumer workaround hiding PI08 duplicates. | Root cause still emits duplicate orders upstream. | Fix producer and enforce unique intent authority. |
| Disable PAID_AMOUNT rule to cut FAILs. | Shrinks coverage and spikes financial risk. | Fix source contracts or optimize execution; keep hard rule. |
| Log each rule FAIL as a separate cost incident. | Double-counts multi-rule defects on one record/cause. | Track cost by stable issue / root-cause / cost-event grain. |
| "Fix all within 24h" without owners or capacity. | Unfeasible promise lacking verifiable proof. | Define milestones, dependencies, owners, acceptance criteria. |

### 17.5. Performance and Concurrency Cannot Fix Bad Data Semantics

- `ConcurrentHashMap.put(latest)` fails to select the authoritative revision when worker completion order differs from producer sequence.
- `LongAdder` counts 19 deliveries precisely while expected is 20 and canonical is 18.
- `parallelStream` breaks producer-sequence ordering on stateful rules unless keyed partitions and boundary states are preserved.
- `double` summation of VND totals can vary with reduction order; `BigDecimal`/`NUMERIC` guarantees exactness.
- `CompletableFuture.allOf(submitted)` cannot detect unsubmitted windows or missing partitions.
- `ON CONFLICT DO NOTHING` hides conflicting result fingerprints unless versions/fingerprints are compared.
- Retrying after a lost ACK must never multiply quarantine or payment effects; enforce stable keys and durable outboxes/inboxes.
- Cutting latency by dropping hard reference checks corrupts revenue; quality gates precede throughput targets.

### 17.6. Improvement Plans That Only Look Good on Slides

| Vague Statement | Replace With |
| --- | --- |
| "Raise quality to 99%." | Specific rule/source metric, grain, denominator, version, cutoff, business target. |
| "Fix all bad data." | Issue register with root-cause owners, impacted keys, authoritative correction protocol. |
| "Deploy the rule." | Unit/SQL/Java parity, rollout, expected receipts, FP/FN, and source impact verification. |
| "Prevent duplicates." | Separate transport replay, business intent duplicates, and legitimate multi-capture contracts. |
| "Just rerun the batch." | Idempotent replay, new generation, expected-check inventory, consumer apply proof. |
| "All checked." | Actual matching trusted receipts—never substitute the SQL oracle. |
| "Reopen if needed." | Recurrence monitor, horizon, owner, rollback triggers, and ledger audit. |
| "Save 30% DQ cost." | Verified cost ledger, constant scope/pricing, guardrails, and counterfactual analysis. |

### 17.7. Counterexample: Boosting Metrics by Shrinking the Source

Originally expected=20, arrived=18, source coverage=90%. Computing expected via `COUNT(arrived)` displays 18/18=100% while O19/O20 remain absent. A production defect never disappears by mutating the denominator; producer manifests must stay independent of arrivals.

### 17.8. Counterexample: Two Defects of Unequal Severity

O10 arriving 25 minutes late triggers an SLO alert; O09 mismatching the sealed ledger risks distorting financial close. Even though each represents one FAIL, **you cannot average two FAILs and release** when BR-05 is a hard gate. Apply risk-aware precedence and approvals.

### 17.9. Counterexample: Checking Without Authoritative Truth

While customer snapshots remain unsealed, looking up C14 yields no trustworthy true/false. The rule emits U when unreadiness is observed; if the checker timed out, the expected result is MISSING. Inserting a fake C14 row into the reference table to pass is unauthorized fabrication.

### 17.10. Counterexample: Faster Runs Obtained by Dropping Expensive Rules

Before: 18×8=144 checks, 143 trusted after one timeout. After "optimization": drop `PAYMENT_AMOUNT_MATCH` and `PAYMENT_STATE_ALIGNED`, running 18×6=108 checks with all succeeding. Reporting 108/108=100% **breaks mandatory business scope parity**. Dropping BR-05/BR-06 constitutes an unapproved catalog change and fails acceptance regardless of lower latency.

## 18. Sample Deliverable Dossier for Product Evaluation Review

### 18.1. Minimum Deliverable Package

1. Business requirements / acceptance contract with version, owner, expected population, risk/severity.
2. Source inventory and verified manifest, plus canonical/source revision snapshots.
3. SQL profiling and business oracle with anti-join and join-cardinality/uniqueness proof.
4. Rule catalog covering 8 rule IDs, versions, applicability, thresholds, and reference dependencies.
5. Actual expected/attempt/trusted result ledger reconciliation including technical gaps.
6. Six-dimensional scorecard, issue register, and release decision explaining each gate.
7. Root-cause hypotheses, source/reference evidence requests, and owner assignments.
8. 0–90-day improvement workstreams, cost/effort assumptions, and acceptance tests.
9. Re-evaluation / consumer apply / retraction runbook and rollback/waiver procedures.
10. Post-release monitoring, recurrence/cohort design, and business/Finance sign-offs.

### 18.2. One-Page Executive Summary That Never Hides Weaknesses

```text
DATA PRODUCT: ORDER_PAYMENT_DAILY
CONTRACT: contract-v1, cutoff B20261210
DECISION: REJECT_PUBLICATION
REASON:
  - 20 source keys expected, 18 arrived, O19/O20 missing
  - 7 rows have HARD FAIL, 2 rows have HARD U without FAIL
  - payment amount mismatch O09, payment VOIDED O11
  - confirmed business duplicate O17/PI08
  - timeliness P15/F2/U1 < business target
  - execution receipts not proved by the SQL oracle
EXPOSURE:
  - observed PAID amount 1480 VND, NOT approved revenue
  - Finance final reporting prohibited on current generation
OWNERS:
  - Order producer, Payment, Customer CDC, DQ platform,
    Finance/Risk, Product and Consumer
NEXT:
  - contain / verify authoritative source and reference
  - correct source, re-evaluate new generation
  - reconcile two required consumers
  - monitor recurrence and measure improvement
```

This is a **synthetic summary**, not a live incident report. The line `execution receipts not proved` is vital: running a fixture SQL query yielding P/F/U/N/A does not prove an active pipeline persisted all 144 expected checks.

### 18.3. Recommended Dashboard Structure

| Region | Displays | Critical Alerts |
| --- | --- | --- |
| Release status | Product generation/contract/decision, approvals, last updated. | HOLD/REJECT or stale report. |
| Source coverage | Expected 20 / arrived 18 / missing 2, anti-join keys. | Missing partition, invalid manifest. |
| Measurement coverage | Expected 144 / actual matching, P/F/U/N/A/M/STALE. | Unexecuted workers, mismatched result versions. |
| Data quality by rule | P/F/U/N/A, applicable denominators, severity. | Hard F/U, timeliness below SLO. |
| Business amount | Observed vs approved financial totals, payment ledger reconciliation. | Amount mismatch, duplicate transactions. |
| Issue / repair | Root cause, owner, stage, deadline, consumer lag. | Aging unresolved or reopened cases. |
| Post-release | Consumer applied generations, accuracy sampling, recurrence. | Stale data products and drift. |
| Cost / risk | Prevention/appraisal/IF/EF, realized vs modeled impact. | High-severity unpriced risk, budget/quality tradeoffs. |

### 18.4. Two Signals Never to Hide in Reports

- **Incomplete source data:** expected 20 / arrived 18 ≠ source pass; verifying all 18 present rows cleanly never compensates for 2 missing rows.
- **Incomplete measurement receipts:** when workers have not logged matching receipts, `0 FAIL` or an illustrative SQL query outputting 114 PASS **never** replaces actual evaluator completion.

### 18.5. Recommended Go/No-Go Review Meeting

```text
Participants:
  Finance Controller, Data Product Owner,
  Order Source Owner, Payment/Customer Reference Owners,
  DQ Platform/SRE, Required Consumer Owners, Risk.

Required inputs:
  - contract version and cutoff
  - verified source/expected-check inventories
  - matched trusted receipt quality report
  - independent payment and registry evidence
  - hard issue remediation/approved waivers
  - source/consumer generation reconciliation
  - operational rollback/alert plan

Decision record:
  APPROVE | HOLD | REJECT | PARTIAL_EXCEPTION
  with actor, scope, expiry, evidence and policy version.
```

An `APPROVE` verdict is invalid if granted merely because someone saw green charts. Authoritative signers need signed/verified evidence, residual risks, and BR-01..BR-11 satisfaction. With P0 missing sources and hard financial FAILs like this fixture, the right call is REJECT/HOLD.

### 18.6. Testable Improvement Plan Template

| Deliverable | Evidence to Present | Sign-Off Owner |
| --- | --- | --- |
| Source completeness | Manifest 20 → canonical 20, empty missing set or approved exception. | Producer owner + Product owner. |
| Payment truth | O09/O11 fixes matching ledger/accounting evidence. | Payment owner + Finance. |
| Business uniqueness | O08/O17 intent history, corrections/retractions. | Domain owner + Finance. |
| Reference readiness | Authoritative O07/O14/O16 lookup resolutions and timestamps. | Reference owners + DQ Steward. |
| SQL/Java conformance | Same source/rule/ref generation, identical outcome maps. | DQ platform / test lead. |
| Mandatory evaluator coverage | Full expected-check inventory trusted; missing/stale=0. | DQ platform / SRE. |
| Publication readiness | Hard gates, timeliness SLO/exception, final Finance sign-off. | Data Product Owner + Finance/Risk. |
| Consumer delivery | `FINANCE_MART` + `REVENUE_DASHBOARD` share applied generation. | Consumer owners. |
| Operational durability | Signed incident closure/horizon and recurrence monitoring. | Product / Operations owner. |

**Never pre-fill actual post-fix targets with old oracle numbers.** When O19/O20 arrive, expected check counts and outcomes shift. The practice requires **re-deriving the right baseline**, not clinging to old figures out of convenience.

## 19. Integrated Practice Exercises with Answers

### Exercise 1 — Choosing the Right Source Denominator

Manifest confirms 20 order IDs O01..O20; by cutoff only O01..O18 hold canonical rows. The raw broker delivered 19 messages due to an O04 retry.

**Answer:** expected=20, canonical arrived=18, missing=2 (O19/O20), raw=19. Source coverage `18/20=90%`. Never report `19/20=95%` (O04 replay is not a business event) and never report `18/18=100%` (deriving expected from arrived rows).

### Exercise 2 — Reconciling Four Shards Manually

Shard via `numeric(order_id) mod 4`. O04 has a replay and O19/O20 did not arrive.

**Answer:** p0 expected 5 / canonical 4 / raw 5 / missing O20; p1 5/5/5/missing 0; p2 5/5/5/missing 0; p3 5/4/4/missing O19. Total 20/18/19/missing 2. Matching `raw=expected=5` on p0 **still misses O20** because a duplicate delivery masked the gap.

### Exercise 3 — Computing Three Observed Money Sums

Canonical orders sum to 1,625 VND, O04's 80 VND order was redelivered, and 14 PAID orders sum to 1,480 VND.

**Answer:** raw transport sum=`1,625+80=1,705 VND`; canonical all-status sum=1,625; observed PAID sum=1,480. These belong to **different grains**; 1,480 is not approved revenue due to remaining hard source/payment defects.

### Exercise 4 — Does Subtracting a Confirmed Duplicate Make the Report Releasable?

O08 and O17 share PI08, each worth 110 VND, with O17 confirmed as the later duplicate.

**Answer:** subtracting O17 alone drops observed PAID to `1,480−110=1,370 VND`, yet release stays blocked: O19/O20 are missing, O05 is negative, O09 mismatches the ledger, O11 is VOIDED, O16 lacks payment readiness, plus other hard issues. Duplicate cleanup requires authorized source revisions and consumer retractions rather than manually deleting rows.

### Exercise 5 — Summing Eight Rule Outcomes

Sum P/F/U/N/A from the catalog in Section 4.3.

**Answer:** `P114, F9, U9, N/A12`, summing `114+9+9+12=144` (`18×8`). Calling these **actual evaluated results** requires matching trusted receipts, versions, and evidence for all 144 checks; as an oracle SQL query alone, it does not prove live measurement coverage.

### Exercise 6 — Accounting for All 9 `U` Instances

Tally `U` instances by order and rule.

**Answer:** O03 customer-exists U=1; O12 timeliness clock U=1; O14 customer-exists U=1; O16 payment amount/state U=2; O18 has four PAID-conditional rules U=4. Total `1+1+1+2+4=9`. Never conflate U with N/A, PASS, execution errors, or missing sources O19/O20.

### Exercise 7 — FAIL Rule Instances vs Distinct Bad Records

The fixture fails on O03, O05, O07, O09, O10, O11, O16, O17, O18—each having exactly one FAIL here.

**Answer:** `9 FAIL rule instances` and `9 distinct bad logical orders`. That equality is **purely coincidental**; any record failing two rules pushes rule failures above distinct bad records. Furthermore, the two missing source keys sit **outside** the nine failed arrived records.

### Exercise 8 — Distinguishing HARD from SOFT

O10 has one timeliness FAIL; O09 has one payment amount mismatch FAIL. Both occur once.

**Answer:** O09 is a HARD financial accuracy breach ⇒ QUARANTINE; O10 is SOFT late-only ⇒ ACCEPT_WITH_ALERT under fixture policy. The batch still triggers REJECT_PUBLICATION due to missing sources and hard defects. Equal occurrence counts do not mean equal business severity.

### Exercise 9 — Tallying Action Counts by Precedence

HARD FAIL > HARD U > SOFT F/U > ACCEPT, with all eight rules per arrived record holding trusted oracle outcomes.

**Answer:** QUARANTINE 7 (O03/O05/O07/O09/O11/O17/O18), HOLD 2 (O14/O16), ACCEPT_WITH_ALERT 2 (O10/O12), ACCEPT 7 (O01/O02/O04/O06/O08/O13/O15); total 18. O16 cannot drop to ALERT because it holds HARD U on payment references.

### Exercise 10 — Computing Conditional Rule Pass Shares Properly

`PAID_AMOUNT_POSITIVE` has P13/F1/U1/N/A3; `PAYMENT_AMOUNT_MATCH` has P12/F1/U2/N/A3.

**Answer:** Amount-validity share `13/(13+1)=92.86%`. Amount-accuracy share `12/(12+1)=92.31%`. Never compute `13/18` or `12/18` as conditional pass shares; unknowns and verified non-applicables must be reported separately.

### Exercise 11 — Timeliness and Clock-U

`ARRIVAL_WITHIN_15M` has P15/F2/U1; SLO targets ≥98% across decided P/F cases with clock-U investigated.

**Answer:** `15/(15+2)=88.24%`, failing 98%. `U` belongs to O12 lag −2 min; never flip it to PASS merely because `−2≤15`. Timeliness KPIs demand first-trusted-arrival and timezone provenance, keeping source lag separate from worker completion time.

### Exercise 12 — Separating Validity, Accuracy, and Consistency

O05 PAID amount −20 matches ledger −20 CAPTURED. O09 PAID 130 mismatches ledger 120 CAPTURED. O11 PAID 75 matches ledger 75 yet is VOIDED.

**Answer:** O05 fails validity while passing payment amount match; O09 passes amount validity while failing accuracy; O11 passes accuracy while failing payment state consistency. Passing one dimension never guarantees passing the others.

### Exercise 13 — Verifying Referential Integrity Under Incomplete Sources

O07 customer C07 has lookup `ABSENT_CONFIRMED`; O14 C14 is `NOT_READY`; O03 customer is spaces only.

**Answer:** O07 `CUSTOMER_EXISTS_ASOF=FAIL` because the authoritative registry sealed its absence; O14 stays `U/REFERENCE_NOT_READY`, not a confirmed orphan; O03 fails `CUSTOMER_REQUIRED` and leaves reference `U` due to missing lookup key. Never conclude confirmed orphans from NULL API returns against an unsealed snapshot.

### Exercise 14 — SQL Oracle vs Worker Result Ledger

`oracle_results` holds 144 rows while `trusted_results` holds 0 rows. What are measurement coverage and permitted reports?

**Answer:** expected=144, trusted matching=0, MISSING_RESULT=144 ⇒ actual evaluator coverage **0%** if the run was planned yet unexecuted. The oracle serves as **expected test targets**, never authoritative run evidence. Product remains `REJECT_PUBLICATION` due to source/hard defects plus unproven execution completeness.

### Exercise 15 — Injecting One Technical Failure on O01

`O01/CUSTOMER_REQUIRED` is normally PASS, yet the worker times out before persisting; all other checks succeed.

**Answer:** expected 144, trusted 143, missing 1, technical failure 1, trusted outcomes P113/F9/U9/N/A12. O01 shifts ACCEPT→RETRY_EVALUATION while confirmed business FAILs stay unchanged. Never invent a new customer FAIL or shrink expected checks.

### Exercise 16 — Backfilling Two Source Keys

After verified backfill of O19/O20, canonical orders rise 18→20, each requiring eight mandatory checks.

**Answer:** new generation expected checks=`20×8=160`, no longer 144. Source coverage reaches 20/20, yet you must run and reconcile all 16 new checks, verify source timestamps and ledger truths, and keep historical SLA breaches and existing hard defects visible. Never declare "product ready" from source coverage alone.

### Exercise 17 — Approved Correction on O09

The source owner is authorized to update O09 amount 130→120 in revision 2, leaving all other records unchanged.

**Answer:** O09 `PAYMENT_AMOUNT_MATCH` can transition FAIL→PASS after re-evaluation on the right generation. Canonical sum drops `1,625→1,615 VND` and observed PAID sum drops `1,480→1,470 VND` while logical order count stays 18. Apply old-contribution retraction and consumer updates rather than adding revision 2 as order #19. Batch release remains REJECT because other gates still fail.

### Exercise 18 — Incomplete Consumer Applied Version

Generation G2 is approved post-remediation. `FINANCE_MART` applied G2 while `REVENUE_DASHBOARD` stays on G1; both are required consumers.

**Answer:** consumer applied version coverage = 1/2 = 50%; delivery is incomplete. Never use `MAX(G1,G2)=G2` to claim both synced. Verify every expected consumer, per-consumer applied generations, and reconciliation receipts before closing the incident.

### Exercise 19 — Is a "99% PASS" Improvement Plan Enough?

A team proposes: "Tweak rules to hit 99% PASS within a week" without citing sources, denominators, owners, or consumer impact.

**Answer:** insufficient. A real plan needs per-BR targets, source/measurement/financial gates, current root causes, pinned versions, remediation owners, timelines/dependencies, approved source fixes, expected/actual check reconciliation, FP/FN bounds, and consumer acceptance proof. Raising PASS rates by disabling hard rules or shrinking denominators **violates the goal** rather than improving quality.

### Exercise 20 — Product Evaluation Dossier and Improvement Roadmap

Provide a go/no-go verdict and three-stage improvement plan for dataset O01..O20.

**Sample Answer:**

1. **No-go:** `REJECT_PUBLICATION` under contract-v1 due to 18/20 source coverage, financial HARD defects O09/O11/O17, required/domain/ref FAILs, unresolved reference U's, and low timeliness. Observed PAID 1,480 VND is not approved revenue.
2. **Days 0–7:** contain final Finance outputs; owners investigate missing O19/O20 and payment/customer snapshots; apply authorized source fixes; preserve raw deliveries and issue evidence; prioritize P0 financial/source items.
3. **Days 8–30:** enforce producer contracts and SQL/Java parity, stable rule catalogs, expected-check inventories, idempotent retries, and authoritative source-revision corrections; guard clock and reference readiness.
4. **Days 31–60:** rerun approved generations, expand expected checks for backfilled sources, reach zero unresolved hard F/U/missing, earn Finance sign-off, and reconcile consumer apply/retraction.
5. **Days 61–90:** audit FP/FN, monitor source/rule/consumer SLAs, verify root-cause non-recurrence, and track cost of quality alongside improvement efficacy.
6. **Acceptance:** zero unapproved hard defects, complete source/key/measurement coverage, timeliness met or explicitly waived, reconciled revenue truth, all required consumers on the approved generation, and full audit/cutoff/owner version lineage.
7. **Never fabricate:** exact net savings or true revenue lack sufficient evidence today; never guess O19/O20 values or edit ledger O09/O11 without source-owner approval.

**Strong answers** go beyond naming SQL/Java tools—they protect business decision authority, independent expected-source reconciliation, measurement trustworthiness, and verified delivery to downstream consumers.

## 20. Project Completion Checklist and Core Principles

### 20.1. Business Requirements and Source Scope

- [ ] Data product ID, contract version, risk owner, and end consumers documented.
- [ ] Every BR-01..BR-11 defines target, grain, evidence source, and approver.
- [ ] Specific data usages (Finance close, dashboards, support) documented beyond table names.
- [ ] Permitted/prohibited uses, cutoff, scope, timezone, and currency specified.
- [ ] Raw deliveries kept distinct from canonical logical orders and payment-intent business events.
- [ ] Independent producer expected-source manifest recorded with provenance and owner.
- [ ] Expected source keyspace O01..O20 checked for both missing and unexpected keys.
- [ ] Two missing keys O19/O20 never converted into fake row-level FAILs.
- [ ] Raw replay O04 never counted as a new business order.
- [ ] Confirmed business duplicate O17/PI08 kept distinct from transport replays.
- [ ] Logical keys include tenant/source/batch/order ID and source revision policy.
- [ ] Same key + revision with differing payload flagged and routed to conflict review.
- [ ] Source edits use authoritative revisions/approvals—never direct final-mart overwrites.
- [ ] Source backfills track both current state and historical timeliness cutoff compliance.
- [ ] Defective sources never dropped from denominators to fake 100% coverage.

### 20.2. Rule Catalog and Six Data Quality Dimensions

- [ ] Rule ID/version/owner, dimension, applicability, severity, and reason codes explicit.
- [ ] Required customer and status domain implemented as independent controls.
- [ ] PAID amount positive applied strictly to verified PAID rows; non-PAID verified N/A.
- [ ] `UNKNOWN_CODE` never collapsed into N/A on PAID-only rules.
- [ ] Amount accuracy evaluated against sealed authoritative payment truth, never format/sign checks.
- [ ] `PAID/VOIDED` inconsistency detected even when amounts equal the ledger.
- [ ] Source/customer references enforce readiness and as-of snapshots—never false orphans.
- [ ] Uniqueness tracks verified business payment intents, not raw duplicate counts alone.
- [ ] First-arrival timeliness separates source event-time from worker completion time.
- [ ] Negative arrival lags caught as clock-integrity U rather than PASS.
- [ ] P/F/U/N/A are typed data outcomes carrying explicit reasons and evidence.
- [ ] `MISSING_RESULT`/`STALE_RESULT`/`EXECUTION_FAILURE` kept strictly at technical/collection layers.
- [ ] One HARD FAIL is never outweighed by multiple SOFT PASSes to authorize release.
- [ ] One HARD U never defaults to PASS simply because a source was unsealed.
- [ ] SQL and Java rules share identical normalization contracts, units, currencies, and versions.
- [ ] Generation 1 expected rule instances equal exactly 18×8=144.
- [ ] Fixture business oracle P114/F9/U9/N/A12 verified across both implementations.
- [ ] Distinct bad logical orders=9 tracked independently from FAIL instance counts.
- [ ] Conditional pass share uses `P/(P+F)`, reporting U/N/A/measurement coverage separately.
- [ ] When `P+F=0`, emit `NOT_ESTIMABLE` instead of 100%.

### 20.3. Executor, Evidence Ledger, and Publication Barrier

- [ ] Expected source/run/partition inventory constructed before worker task submission.
- [ ] Expected rule-instance catalog never derived from successful worker outputs.
- [ ] Rule execution `SUCCEEDED` never conflated with data `PASS`.
- [ ] Retryable timeouts never coerced into data FAIL.
- [ ] Attempt IDs kept separate from stable evaluation keys so retries never duplicate outcomes.
- [ ] Trusted results verified against source revision, rule, ref snapshots, and generation.
- [ ] Missing, stale, and conflicting results caught prior to sealing metrics.
- [ ] Same key with differing evidence/fingerprints triggers conflict—never last-writer-wins.
- [ ] Worker lease/fencing tokens block stale commits after failovers.
- [ ] Canonical/expected inputs immutable within each run generation.
- [ ] Published result ledgers carry audit logs, ACL/retention, and source lineage.
- [ ] Independent heartbeats catch planned runs that never started.
- [ ] Dead DQ workers never translate `count(FAIL)=0` into green status.
- [ ] Full set equality verified rather than bare `expectedCount=actualCount`.
- [ ] Source completeness 18/20=90% never masked by 144/144 oracle coverage.
- [ ] Business hard gates and Finance sign-off precede final publication.
- [ ] Staging row `ACCEPT` kept distinct from batch `APPROVED_RELEASE`.
- [ ] Approved exceptions/waivers track scope, approver, expiry, residual risk, and lineage.
- [ ] Quarantine/HOLD never deletes source records or audit history.
- [ ] Consumer outbox/inbox/effect keys enforce idempotency and generation pins.
- [ ] Consumer applied-generation proof verifies **all** required consumers.
- [ ] Rollback, reopen, and compensation paths defined for consumer version mismatches.

### 20.4. SQL/Java Verification Against the Golden Fixture

- [ ] PostgreSQL defines separate producer manifest, expected key, and raw delivery tables.
- [ ] Reference truth tables isolate authoritative sources from order payloads.
- [ ] SQL deduplication by order ID/revision preserves forensic raw attempts.
- [ ] SQL anti-join detects O19/O20 with unexpected=0.
- [ ] SQL shard view outputs 5/4/5/4 arrivals across p0/p1/p2/p3.
- [ ] SQL checks verify 18 canonical orders / 19 raw attempts / 20 expected.
- [ ] SQL verifies raw 1,705 / canonical 1,625 / PAID observed 1,480 VND.
- [ ] SQL business uniqueness groups PI08 as O08/O17 separately from O04 replay.
- [ ] SQL rule oracle yields 144 instances matching per-rule outcome counts.
- [ ] SQL policy query outputs Q7/H2/Alert2/Accept7.
- [ ] SQL registers expected checks before worker runs; empty trusted table ⇒ 144 missing.
- [ ] SQL versioned receipts count strictly `MATCHING_TRUSTED`.
- [ ] Java 17 fixture and pure rules execute zero network or source writes inside rules.
- [ ] Java evaluates identical semantic reports across 1 and 4 workers.
- [ ] Java monetary totals use `BigDecimal` or approved decimal units rather than `double`.
- [ ] Java injected O01 timeout yields trusted 143, missing 1, zero new data FAILs.
- [ ] SQL/Java normalization tests cover NULL, blank, Unicode, unknown statuses, and boundaries.
- [ ] Source revision 2 updating O09 amount 130→120 produces a −10 delta on the right generation.
- [ ] Backfilling O19/O20 expands expected checks to 160 rather than reusing denominator 144.
- [ ] Tests cover O12 negative lag, O16 unsealed payment, and O14 unready customer reference.
- [ ] Tests catch unarrived source partitions even when worker futures succeed.
- [ ] Tests verify worker crashes post-commit, lost ACKs, and duplicate redeliveries.
- [ ] Partial release scope/ACL/generation tested where authorized by business/risk owners.
- [ ] Divergent consumer generations caught as incomplete product delivery.
- [ ] FP/FN tested using independent ground truth rather than flagged rows alone.

### 20.5. Roadmap, Ownership, and Acceptance

- [ ] Issue register tracks unique ID, impacted business keys, severity, owner, and evidence.
- [ ] Root causes separated from symptoms/rule FAILs—never treat ticket counts as causal drivers.
- [ ] P0 encompasses missing sources, financial amount/state defects, and confirmed duplicate sales.
- [ ] P1 addresses required/domain/reference readiness and source contract bugs.
- [ ] P2 timeliness/clock issues investigated per SLA and escalated if business impact rises.
- [ ] Containment prevents Finance final reporting from consuming unapproved sums.
- [ ] WS-SOURCE enforces source keyspace acceptance without editing manifest denominators.
- [ ] WS-PAYMENT enforces authoritative amount/state fixes plus Finance sign-off.
- [ ] WS-REFERENCE enforces readiness/as-of proofs and recheck triggers.
- [ ] WS-UNI enforces false-positive guards for legitimate splits/partial captures.
- [ ] WS-RULES enforces SQL–Java conformance and rule/version regression suites.
- [ ] WS-MON enforces independent expected monitors across sources, checks, and consumers.
- [ ] Every workstream records R/A/C/I, timelines, dependencies, and rollback conditions.
- [ ] Plan claims zero realized cost savings without Finance/cost-ledger truth.
- [ ] Every fix re-evaluates cleanly on an authoritative new generation.
- [ ] Source corrections never inflate logical events or multiply payment effects.
- [ ] Required consumers apply approved generations with reconciliation receipts.
- [ ] Passing hard gates never implies remaining timeliness/SLOs automatically pass.
- [ ] Release acceptance carries authoritative Product/Finance/Risk sign-offs.
- [ ] Post-release recurrence measured over full horizons; immature fixes not labeled durable.
- [ ] Incident closure backed by source + measurement + consumer + recurrence proof.

### 20.6. Monitoring, Economics, and Sustainable Improvement

- [ ] Source coverage and evaluator coverage track two independent denominators.
- [ ] P/F/U/N/A/M/STALE/CONFLICT tracked per rule, source, severity, and time.
- [ ] Source/reference U aging, recheck deadlines, and owners tracked visibly.
- [ ] Alerts fire on silent DQ monitors when expected runs lack actual metrics.
- [ ] Payment/registry CDC readiness and reference snapshot mismatches monitored.
- [ ] Duplicate business intents and raw replay counts tracked separately.
- [ ] Input timeliness and product publish/consumer apply deadlines tracked separately.
- [ ] Amount/ledger discrepancies and unpriced financial risks tracked separately.
- [ ] Prevention/appraisal/internal/external failure costs categorized without double counting.
- [ ] Realized costs separated from allocated/modeled/unpriced; never inferred from FAIL counts.
- [ ] Marginal cost/benefit weighed alongside FP/FN/risk and minimum measurement gates.
- [ ] Faster canaries skipping expected checks rejected as invalid performance "gains."
- [ ] Reports record source/measurement rule versions, cost accounting rules, and cutoffs.
- [ ] Rule contract updates trigger re-baselining—never call scope cuts a source fix.
- [ ] Observed deltas kept distinct from causally attributed gains with counterfactuals where feasible.
- [ ] Historical SLA breaches and old metric generations retained across backfills/corrections.
- [ ] Role-based access controls protect evidence; PII/payment intents kept out of metric labels.
- [ ] Dashboards expose explicit unobserved/not-estimable states rather than faking green on gaps.
- [ ] Go/no-go reports include expected/actual evidence, owners, and explicit verdicts.
- [ ] Lessons learned and confirmed incidents converted into regression tests for future cycles.

### 20.7. Seven Core Principles

1. **Business requirements determine whether data is fit for use.** Valid JSON or a high PASS ratio cannot bypass hard gates on amounts, customers, payment states, duplicate sales, or missing sources.
2. **Always know independent expectations before computing rates.** 20 expected source keys differ from 18 canonical arrivals and 19 raw deliveries; after backfilling two keys, expected checks grow from 144 to 160.
3. **Measurement carries its own trustworthiness.** P114/F9/U9/N/A12 is an illustrative business oracle; real runs must prove matching trusted results, versions/evidence, and missing/STALE/attempt logs before reporting coverage.
4. **The six dimensions never substitute for one another.** O05 fails validity despite matching the ledger; O09 fails accuracy despite being positive; O11 fails consistency despite matching amounts; O17 fails business uniqueness unlike O04's transport replay.
5. **Apply decisions at the right scope and precedence.** Seven quarantined rows, two HOLDs, two alerts, and seven staging ACCEPTs never turn a source-incomplete batch into an approved financial product.
6. **Improvement is an evidence loop.** Source owner fixes, DQ re-evaluates, Finance/risk signs off, consumers apply, audits preserve retractions, and recurrence horizons mature; a ticket marked DONE or deployed code alone is never durable remediation.
7. In **DATA_QUALITY**, the ultimate goal is **evaluating products against business requirements with verifiable improvements**: complete source/measurement coverage, defect handling across accuracy, consistency, uniqueness, and timeliness, preserved financial-truth integrity, and trustworthy data driving decisions. **Never release a product merely because checks ran; release only when business gates and downstream proofs genuinely pass.**
