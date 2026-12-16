# Building Quality Reports with Traceable Evidence

## 1. From a Quality Rate Table to an Auditable Report

In a **DATA_QUALITY** system, logging `quality_score=92%` or `checks_failed=7` to a dashboard is only the first step. Operations teams, data stewards, data owners, finance teams, and data consumers need to know **why** a rule passed or failed, **which data it was evaluated on**, **who approved the evaluation method**, **which records are involved**, and **whether the same result can be reproduced on re-evaluation**.

Suppose a report states:

> "Completeness 87.5%; data is not eligible for release."

An auditor has the right to ask:

1. Does 87.5% mean `14/16` **logical orders**, `14/17` **deliveries received from the broker**, or 14 valid cases out of 16 inputs?
2. Which **producer manifest** defines the 16 expected orders, and when was it finalized?
3. What are the **source order UIDs** of the two missing orders, or is it just an untraceable count discrepancy?
4. Which **as-of snapshot** does the result reflect; would a late-arriving record mutate the old report?
5. Which SQL/Java logic, rule/normalization version, and reference read permissions produced the result?
6. Who decided HOLD, is there a time-bound exception, or can it be released after remediation?

If the system cannot answer these questions, the ratio may be arithmetically correct, yet **it cannot be used as governance evidence or a basis for investigation**.

### 1.1. Objectives of This Practice

This lesson belongs to the **Integrated Practice** chapter of **DATA_QUALITY**. Learners connect skills in **data profiling, rules and metrics, anomaly detection, defective-record handling, pipeline monitoring, and SQL/Java** into a **fully traceable reporting suite**. The quality dimensions include **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; within each dimension, observed evidence, authoritative sources, and level of certainty must be kept separate.

After this lesson, learners can:

1. Define **business grain, source identity, business key, revision, and transport receipt** before measuring.
2. Construct an **independent expected manifest**, source snapshot, reference snapshot, and trustworthy payment snapshot.
3. Model **rule execution result**, **quality verdict**, **coverage**, and **publication decision** as separate fields.
4. Compute **numerator/denominator**, violation counts, and **PASS/DATA_FAIL/PARTIAL_UNPROVEN/NOT_EVALUATED** statuses with accurate semantics.
5. Record **record-level and source-level evidence** with paths to the field, source UID, revision, raw receipt, or expected manifest entry.
6. Link **derived metric → rule findings → canonical entities → raw event/reference/manifest → source commit** using evidence references and a lineage graph.
7. Produce **summary tables, error detail sets, snapshot/audit manifests, executive reports, and machine-readable JSON** under the same contract.
8. Build the sample report in **PostgreSQL** and **Java 17** against an independent exact oracle.
9. Protect **integrity, access control, idempotency, historical as-of state, and retention** without exposing sensitive data.
10. Practice incident triage, correction/replay, comparing two report runs, and explaining evidence changes.

### 1.2. An Evidence-Backed Report Is Not Just an Error List

A **quality reporting suite** requires at least four layers:

| Layer | Question Answered | Example |
|---|---|---|
| **Scope and lineage** | Which population and snapshot are we talking about? | `dataset=SYN_ORDERS,as_of=10:10,manifest=MAN-R1`. |
| **Rules and metrics** | Which predicate, how many passed out of how many, and what threshold? | `CUSTOMER_REQUIRED=13/14`, target 100%. |
| **Evidence and exceptions** | What proves this number? | `X06.customer_id=NULL` in source receipt `r07`. |
| **Decisions and accountability** | What are the consequence, owner, and handling status? | `DATA_FAIL→HOLD`, owner: order data steward. |

Good evidence is both **traceable back to the source** and **able to reproduce the calculation**. Having only `error=true` without a reason code is insufficient. Conversely, logging the entire raw payload without the rule version, denominator, and snapshot is also **insufficient**—and may violate security requirements.

### 1.3. Data Flow to Produce a Report

```mermaid
flowchart LR
    A["Source manifest<br/>expected identities"]
    B["Raw receipts<br/>transport attempts"]
    C["Canonical versions<br/>current logical orders"]
    D["Reference/customer<br/>payment snapshots"]
    E["DQ rules SQL/Java<br/>typed outcomes"]
    F["Witness/evidence records<br/>source & lineage refs"]
    G["Aggregated metrics<br/>numerator/denominator"]
    H["Versioned report artifact<br/>JSON + human summary"]
    I{"Publication gate"}
    J["HOLD + owner<br/>incident / correction"]
    K["RELEASE with<br/>decision & provenance"]
    A --> E
    B --> C --> E
    D --> E
    E --> F --> G --> H --> I
    I -->|"not verified"| J
    I -->|"verified"| K
```

**An incomplete-source report must not turn into PASS simply because no errors were found in the scanned portion.** Conversely, if a violation with a witness has already been found, it is a proven failure even if some source records have not yet arrived.

### 1.4. How to Read This Lesson

Sections 2–5 establish the contract and the **golden fixture** so learners can compute metrics by hand. Sections 6–8 design the evidence and generate the report using SQL/Java. Sections 9–12 cover publication, security, replay, and runbooks. Section 13 highlights anti-patterns, Section 14 provides exercises, Section 15 gives solutions, and Section 16 presents checklists and the finalized report.

**All examples and identifiers here are synthetic data.** Thresholds are for practice purposes only; in a real enterprise, they must be approved by the domain owner.

## 2. Designing the Report Contract Before Writing SQL

### 2.1. A Report Has Three Different Kinds of Keys

| Identity Type | Purpose | Example |
|---|---|---|
| **Physical receipt ID** | A single message delivery; used for retry/idempotency/transport evidence. | `r16` re-delivering X02/v1. |
| **Logical source order ID** | A current source order per tenant, independent of revision. | `(X,X02)`. |
| **Source event-version ID** | One version of a logical source order; used for change history. | `(X,X05,v2)`. |
| **Business key** | Business order number, unique within the contract scope. | `(X,ORD-003)`. |
| **Payment identity** | A capture keyed by provider+merchant+payment ID. | `(GATE,M-Y,G-Y105)`. |
| **Evaluation identity** | One rule evaluation over immutable input scope/version. | `RPT-R1/Y/AMT/ORD-S1/v1`. |
| **Evidence identity** | One finding or one proven observation. | `E-R1-AMT-Y03`. |
| **Report artifact identity** | A committed report, bound to its evidence bundle and policy. | `RPT-R1`. |

Do not use `receipt_id` as the business order key. If X02 is re-delivered and receives a new receipt, the business order count does not increase. Conversely, if X03 and X04 have **two source UIDs** but share one `BusinessKey`, that is a collision requiring **both members** to be reported—you must not silently delete one.

### 2.2. Grain of the Involved Tables

| Table/data product | Grain | Traceability Artifacts to Retain |
|---|---|---|
| `expected_order_identity` | One expected source UID per tenant/window/manifest. | Manifest ID, expected key, present/missing status. |
| `order_raw_receipt` | One physical source message. | Receipt ID, arrival/commit, payload digest, envelope. |
| `order_version` | One tenant+UID+revision. | Authoritative source version, raw receipt refs, payload equivalence. |
| `order_current` | One tenant+UID at the snapshot. | Current revision, canonical BusinessKey, and source lineage. |
| `customer_reference` | Tenant+customer ID+reference effective time. | Reference snapshot/finality and lookup result. |
| `payment_capture` | Provider+merchant+payment ID. | Capture UID, amount, currency, linked source order. |
| `dq_rule_evaluation` | One rule×scope×input snapshots×rule version. | Execution, quality, measures, outcomes. |
| `dq_evidence` | One witness/missing expected identity/source-level finding. | Source path/member IDs, values, provenance. |
| `dq_report` | One report run+scope+snapshot+rule catalog. | Quality summary, report manifest/digest, gate decision. |

**A source-level freshness violation must not be reported as "one bad record" if it is only a single threshold breach.** And a missing expected UID has no raw receipt to point a JSON path to a defective field; its evidence must point to the **manifest entry and a proven absence**.

### 2.3. Identifiers That Keep Reruns from Multiplying Results

```text
evaluation_key:
  data_product | tenant/scope | rule_id | rule_version
  source_snapshot | reference_snapshot | payment_snapshot
  as_of | window

attempt_key:
  evaluation_key | retry_ordinal | worker_attempt_uuid

finding_key:
  evaluation_key | reason_code | source_identity_or_group
  | field_path_or_scope

report_key:
  data_product | window | as_of | snapshot_bundle
  | rule_catalog_version | report_format_version
```

Identifiers should be stored **explicitly** as typed fields and/or hashed canonical serializations, rather than relying on unescaped, non-length-prefixed concatenated strings (since `a|bc` and `ab|c` can collide under poor encoding). If a report is rerun on the **same** immutable inputs/rules, artifact/result generation must be idempotent; if the source snapshot changes, a **new report revision/evaluation** must be generated instead of overwriting history.

### 2.4. Execution State Must Be Separated from Quality

```text
execution_state:
  SUCCEEDED | FAILED | NOT_STARTED | CANCELLED

quality_outcome:
  PASS | DATA_FAIL | PARTIAL_UNPROVEN |
  NOT_EVALUATED | NOT_APPLICABLE

root_cause_category:
  DATA | SOURCE_INCOMPLETE | INFRA |
  DEPENDENCY | ACCESS | RULE_CONFIG |
  SCHEDULER | NONE | UNKNOWN

publication_state:
  RELEASE | HOLD | QUARANTINE | APPROVED_EXCEPTION
```

**A SQL timeout does not prove a data violation.** When a rule job fails and has no committed evidence, `violation_n` must be **unknown/NULL**—do not use 0 to fake PASS and do not use 1 to fabricate DATA_FAIL. Conversely, a rule that runs successfully and finds Y03 with amount 0 reports **execution SUCCEEDED + quality DATA_FAIL**.

### 2.5. Conditions Under Which a Report Can Be "Frozen"

A proper report must lock down:

1. **Business window** and timezone/cutoff, including the exclusive end.
2. **Source snapshot** and producer manifest finality/authority.
3. **Reference/customer snapshot** and compatible payment settlement snapshot.
4. **Entity grain/tenant scopes** and business-key authority source.
5. **Rule catalog version**, normalization/predicate hash, severity, and threshold.
6. **As-of** timestamp used for event-time freshness and source/revision visibility.
7. **Evaluation coverage**, including expected checks, attempts, and committed results.
8. **Result/evidence manifest** with IDs, counts, digests, error states, and access controls.
9. **Publication decision** and incident/exception approvals.
10. **Provenance** for artifact generation: code/build, execution environment, generated/committed timestamps, owner.

If a final manifest or reference snapshot is missing, the report can exist as **INCOMPLETE/HOLD** with a reason; it must not claim complete evidence and release. This is the distinction between **being able to generate a report file** and **being able to trust the report's conclusions**.

## 3. Golden Fixture: A Report Verifiable Down to Every Source Event

### 3.1. Sources and Point in Time

A synthetic store `SYN_ORDERS` has two tenants `X` and `Y`:

```text
business_window     = [2026-12-09T09:00:00Z,10:00:00Z)
as_of               = 2026-12-09T10:10:00Z
source_manifest     = MAN-R1 (FINAL)
orders_snapshot     = ORD-S1 (FINAL)
reference_snapshot  = CUST-S1 (FINAL)
payment_snapshot    = PAY-S1 (FINAL)
key_policy          = ORDER_KEY_V1
report_rule_catalog = DQ-RULES-V1
expected order IDs  = X01..X08 and Y01..Y08 (16)
observed current    = X01..X08 and Y01..Y06 (14)
missing expected    = Y07,Y08 (2)
physical order deliveries  = 17
versioned event rows       = 15
verified exact retries    = 2
superseded source revisions = 1 (X05/v1)
```

The producer manifest, **independent of observed data**, confirms that each tenant should have 8 source order UIDs. Do not use `COUNT(*) FROM observed` as the expected population. In this case there are no cross-source identities and no source payload conflicts.

### 3.2. Current Source Order Headers

| Tenant | Source UID | Order no | Customer | Synthetic VND Amount | Status | Event UTC | Notable Evidence |
|---|---|---|---|---:|---|---|---|
| X | X01 | ORD-001 | C01 | 120 | PAID | 09:01 | Valid. |
| X | X02 | ORD-002 | C02 | 200 | PAID | 09:05 | Has one transport retry. |
| X | X03 | **ORD-003** | C03 | 180 | NEW | 09:08 | Duplicate business key with X04. |
| X | X04 | **ORD-003** | C04 | 210 | PAID | 09:12 | **Business-key collision** with X03. |
| X | X05/v2 | ORD-005 | C05 | **90** | NEW | 09:15 | Revision v1 amount 70 → v2 amount 90. |
| X | X06 | ORD-006 | **NULL** | 60 | NEW | 09:20 | **Required customer missing**. |
| X | X07 | ORD-007 | C07 | 250 | NEW | 09:40 | Valid. |
| X | X08 | ORD-008 | C08 | 140 | NEW | **09:58** | Latest X. |
| Y | Y01 | ORD-001 | C01 | 150 | PAID | 09:03 | Different tenant from X/ORD-001. |
| Y | Y02 | ORD-002 | C02 | 230 | PAID | 09:06 | Valid. |
| Y | Y03 | ORD-003 | C03 | **0** | NEW | 09:10 | **Non-positive amount**. |
| Y | Y04 | ORD-004 | C04 | 300 | NEW | 09:15 | Valid. |
| Y | Y05 | ORD-005 | **C99** | 330 | PAID | 09:20 | **Customer ref missing, payment diff 10**. |
| Y | Y06 | ORD-006 | C06 | 410 | NEW | **09:25** | Latest Y. |
| Y | **Y07,Y08** | — | — | — | — | — | **Manifest expected but no payload**. |

Each current row has **one source UID**; X05/v1 and X05/v2 are **one logical order across two revisions**, not two orders. Y07/Y08 exist only in the **manifest**: you must not fabricate customer, amount, event timestamp, or raw field path for IDs that have not arrived.

### 3.3. All 17 Physical Order Receipts

| Receipt ID | Source version | Amount | Nature |
|---|---|---:|---|
| r01 | X01/v1 | 120 | Original. |
| r02 | X02/v1 | 200 | Original. |
| r03 | X03/v1 | 180 | Original. |
| r04 | X04/v1 | 210 | Original. |
| r05 | X05/v1 | 70 | Historical version. |
| r06 | X05/v2 | 90 | Current authorized revision. |
| r07 | X06/v1 | 60 | Customer NULL. |
| r08 | X07/v1 | 250 | Original. |
| r09 | X08/v1 | 140 | Original. |
| r10 | Y01/v1 | 150 | Original. |
| r11 | Y02/v1 | 230 | Original. |
| r12 | Y03/v1 | 0 | Amount violation. |
| r13 | Y04/v1 | 300 | Original. |
| r14 | Y05/v1 | 330 | Reference/payment discrepancy. |
| r15 | Y06/v1 | 410 | Original. |
| r16 | X02/v1 | 200 | **Verified exact retry** of r02. |
| r17 | Y05/v1 | 330 | **Verified exact retry** of r14. |

Counts:

\[
\begin{aligned}
17\ \text{physical receipts}
&=15\ \text{distinct version rows}+2\ \text{retries},\\
15\ \text{version rows}
&=14\ \text{current logical orders}+1\ \text{superseded X05/v1},\\
16\ \text{expected source identities}
&=14\ \text{observed current}+2\ \text{missing Y07/Y08}.
\end{aligned}
\]

If a dashboard reports "17 records arrived, expected 16 so completeness is 106.25%", that is the **wrong grain**: physical receipts cannot be compared directly against logical source IDs. To find missing orders, compare the **expected identity set against the canonical current identity set**, not just two `COUNT(*)` values.

### 3.4. Customer Reference and Payment Evidence

`CUST-S1` is assumed FINAL: each tenant has customers `C01…C08`. Only **Y05 has a nonexistent C99**; **X06 customer NULL** is reported under the required-field rule rather than being forced into a customer-reference miss if the reference metric only applies to non-NULL IDs.

Payment snapshot `PAY-S1` has **six canonical captures**—exactly one capture per `PAID` current order, with no partials/refunds/fees and the same VND currency in this case:

| Payment UID | Tenant / source order | Captured | Order amount | Result |
|---|---|---:|---:|---|
| P-X01 | X/X01 | 120 | 120 | MATCH. |
| P-X02 | X/X02 | 200 | 200 | MATCH. |
| P-X04 | X/X04 | 210 | 210 | MATCH. |
| P-Y01 | Y/Y01 | 150 | 150 | MATCH. |
| P-Y02 | Y/Y02 | 230 | 230 | MATCH. |
| P-Y05 | Y/Y05 | **320** | **330** | **MISMATCH +10**. |

Payments have **seven physical receipts** because `P-Y05` was delivered twice identically; the canonical capture count remains 6.

\[
\begin{aligned}
\mathrm{PaidOrderAmount}
&=120+200+210+150+230+330=\boxed{1240},\\
\mathrm{CapturedAmount}
&=120+200+210+150+230+320=\boxed{1230},\\
\mathrm{PaidMinusCaptured}
&=\boxed{10}.
\end{aligned}
\]

Do not join captures on `order_no`: X03 and X04 share `ORD-003` but are **two independent source UIDs**. Payments must link by `(tenant,source_order_uid)` or an approved stable global order ID.

### 3.5. Amount Totals Across Grains

\[
\begin{aligned}
\mathrm{CurrentX}
&=120+200+180+210+90+60+250+140=\boxed{1250},\\
\mathrm{CurrentY}
&=150+230+0+300+330+410=\boxed{1420},\\
\mathrm{CurrentAll}
&=1250+1420=\boxed{2670},\\
\mathrm{RawOrderReceiptsAmount}
&=2670+70+200+330=\boxed{3270}.
\end{aligned}
\]

`Raw−Current=600` consists of **70 from historical revision X05/v1** and **530 from the two exact retries X02/Y05**. This difference is not a `business duplicated amount`: X03/X04 remain two current source orders despite sharing a business key.

### 3.6. Expected Source Freshness

As-of is **10:10 UTC**. X has latest visible event `X08 at 09:58`, age **12 minutes**. Y has latest `Y06 at 09:25`, age **45 minutes**. Rule `VISIBLE_EVENT_FRESHNESS<=30m`:

```text
tenant X: 12 minutes  → PASS
tenant Y: 45 minutes  → DATA_FAIL
```

Freshness by **event time** must not be replaced by `MAX(ingested_at)` of a retry. A physical retry arriving near 10:10 can make the receiver look fresh, but it **does not prove the producer emitted a new business event**.

### 3.7. Golden Numeric Oracle

| Measure | Numerator/Denominator or Calculation | Expected |
|---|---|---|
| Source presence | 14 observed current / 16 expected | **87.5%**; missing Y07,Y08. |
| Source coverage X | 8/8 | **100%**. |
| Source coverage Y | 6/8 | **75%**. |
| Customer required | 13 non-null / 14 current | **92.86%**; X06 NULL. |
| Positive amount | 13 positive / 14 current | **92.86%**; Y03 amount 0. |
| Customer reference match | 12 matched / 13 non-null | **92.31%**; Y05/C99. |
| Distinct scoped order business keys | 13 keys / 14 current orders | **13** distinct. |
| Duplicate groups | X/ORD-003: X03,X04 | **1 group; 2 affected; 1 extra**. |
| PAID capture presence | 6 captures linked / 6 observed PAID | **100% observed scope**. |
| PAID amount match | 5 exact / 6 observed PAID | **83.33%**; Y05 delta 10. |
| Payment IDs | 7 physical / 6 canonical | **1 verified payment retry**. |
| Source/event identity | 17 physical / 15 versions / 14 current | **2 retries, 1 superseded revision, 0 conflicts**. |
| Freshness X/Y | 12m / 45m | X PASS, Y FAIL. |
| Amount totals | Raw 3270 / current 2670 | **600 difference from retry+history**. |
| Paid vs captured | 1240 / 1230 | **10 difference**. |

This is the **hand-calculated oracle** for verifying SQL and Java in later sections. Never treat the output of the implementation under test as "expected" and retroactively adjust the reference table to match. A report with the right counts but **wrong witness IDs** is still untrustworthy.

## 4. Designing the Rule Catalog and Metrics with Evidence Units

### 4.1. Every Rule Must Have a Testable Contract

```text
rule_id,rule_version,dimension
data_product,entity_grain,tenant_scope
source_snapshot_id,reference_snapshot_id,payment_snapshot_id
manifest_id,as_of,window_start,window_end
predicate,normalization_version
numerator_definition,denominator_definition
violation_unit,expected_population_unit
threshold,severity,owner
evidence_fields,source_locator_strategy
not_applicable_policy,unknown_policy
release_effect,exception_policy
```

A number like `violation_n=1` is meaningful only when `violation_unit` is explicit: **one record**, **one duplicate group**, **one extra occurrence**, **one missing source identity**, or **one freshness SLA breach**.

### 4.2. Eleven Report Cards in This Case

| Card | Rule / dimension | Grain, target | Golden outcome and witness |
|---|---|---|---|
| **R01** | SOURCE_PRESENCE / completeness | Expected source IDs, **100%**. | **DATA_FAIL** 14/16; missing Y07,Y08. |
| **R02** | CUSTOMER_REQUIRED / completeness | Current observed orders, **100%**. | **DATA_FAIL** 13/14; X06. |
| **R03** | AMOUNT_POSITIVE / validity | Current observed orders, **100%**. | **DATA_FAIL** 13/14; Y03 amount 0. |
| **R04** | CUSTOMER_REFERENCE / consistency | Non-null IDs against final customer ref, **100%**. | **DATA_FAIL** 12/13; Y05/C99. |
| **R05** | BUSINESS_ORDER_UNIQUE / uniqueness | Current scoped business keys, **0 duplicate groups**. | **DATA_FAIL** group X/ORD-003 [X03,X04]. |
| **R06** | PAID_CAPTURE_PRESENT / completeness | Observed current PAID source UIDs, **100%**. | **PASS** 6/6 *within observed scope*. |
| **R07** | PAID_AMOUNT_MATCH / consistency/accuracy support | Observed current PAID orders, **100%**. | **DATA_FAIL** 5/6; Y05 delta 10. |
| **R08** | FRESHNESS_X / timeliness | Latest visible event, max age 30m. | **PASS** age 12m. |
| **R09** | FRESHNESS_Y / timeliness | Latest visible event, max age 30m. | **DATA_FAIL** age 45m. |
| **R10** | SOURCE_IDENTITY_INTEGRITY / validity | Current/versions/retries, **0 conflicts**. | **PASS**; 17 physical→15 versions→14 current. |
| **R11** | PAYMENT_IDENTITY_INTEGRITY / validity/uniqueness | Provider payment keys, **0 conflicts**. | **PASS**; 7 physical→6 canonical payments. |

In total, **11 cards = 4 PASS on their defined scope + 7 DATA_FAIL**. Note that **R06 PASS speaks only about the 6 observed PAID orders**; it does not claim that Y07/Y08 (whose payloads/statuses are missing) are definitely not PAID. Full-source release is **HOLD** due to R01 failing and multiple proven violations.

### 4.3. Why All PASS Cards Cannot Be Called a Full-Source PASS

A card can be fully evaluated **on its applicable scope** while being insufficient for a broader claim.

```text
R06:
  assessed population = 6 observed current PAID orders
  captured orders     = 6
  metric outcome      = PASS for that scope
  full source present = false (Y07,Y08 unknown)
  global release gate = HOLD
```

If the business requires R06 to PASS **across the entire expected source population**, the status of that broader claim is `PARTIAL_UNPROVEN` when Y07/Y08 are missing. Store the scope inside the result to prevent misinterpretation.

### 4.4. Two Kinds of "No Errors" That Must Be Separated

- **Zero confirmed violations after full evaluation:** can be PASS if source/reference are complete, rule execution finished, and the predicate was evaluated properly.
- **Zero finding rows when the job did not run:** this is **NOT_EVALUATED**, not PASS.

When reference `CUST-S1` is not final, whether Y05/C99 is truly an orphan has not been verified. When the payment service times out, you must not replace `captured_amount=NULL` with 0 and fabricate a mismatch of 330. The report must maintain separate dependency/runtime states.

### 4.5. Missing/Duplicate Rates Are Not Interchangeable

\[
\begin{aligned}
\mathrm{SourcePresenceRate}&=14/16=87.5\%,\\
\mathrm{CustomerRequiredRate}&=13/14\approx92.86\%,\\
\mathrm{ReferenceMatchRate}&=12/13\approx92.31\%,\\
\mathrm{ExtraOccurrenceRate}&=1/14\approx7.14\%,\\
\mathrm{AffectedCurrentRate}&=2/14\approx14.29\%,\\
\mathrm{DuplicateGroupShare}&=1/13\approx7.69\%.
\end{aligned}
\]

The last three rates **all describe uniqueness**, yet their denominators and meanings differ. `duplicate_groups=1` does not mean "only one order is affected": there are **two current source orders** X03/X04 in the group, and **one extra occurrence** if considering the minimum that would need resolution to leave one member per key (without being permitted to pick which member survives).

### 4.6. Report Card Contract

Each card needs all of the following:

```text
rule_id,version,dimension
execution_state,quality_outcome,reason_codes
scope_type,tenant_scope,entity_grain
expected_n,observed_n,assessed_n,eligible_n
passed_n,confirmed_violation_n,violation_unit
target,actual_ratio_or_metric_value
population_complete,evaluation_complete
evidence_count,evidence_manifest_ref
source_snapshot_id,reference_snapshot_id
evaluation_started_at,evaluation_committed_at
owner,severity,release_effect
```

Not all fields apply to every rule. `FRESHNESS_Y` has metric value 45 minutes and violation unit `source_sla_breach`; do not use source count 14 as a "stale records" denominator. `R05` needs group counts and member IDs, rather than just reporting `passed_n=13` and hiding the collision.

## 5. Designing the Evidence Catalog: Tracing Metrics Back to Sources

### 5.1. Evidence Classes to Distinguish

An **evidence-backed** report does not mean every check needs a raw JSON path. For the fixture, there are at least six types:

| Evidence Type | Artifact and Source Locator | Example |
|---|---|---|
| **RECORD_FIELD** | Canonical source UID/version + raw receipt + field path. | `X06/v1,r07,/customer_id`, raw value NULL. |
| **EXPECTED_NOT_OBSERVED** | Producer manifest entry + attempted presence check + snapshot. | Y07/Y08 present in `MAN-R1` but absent in `ORD-S1`. |
| **BUSINESS_KEY_GROUP** | Group key + all independent current source members. | `X/ORD-003→X03,X04`, raw r03/r04. |
| **REFERENCE_LOOKUP** | Source row/path + reference key/snapshot/effective-time + lookup decision. | `Y05.customer_id=C99` absent in `CUST-S1` tenant Y. |
| **CROSS_SOURCE_COMPARISON** | Two sources/paths, amounts/currencies/cutoffs + join identity. | Order Y05=330 vs capture P-Y05=320. |
| **SOURCE_METRIC** | Source scope, aggregate inputs, timestamp policy, threshold. | Y latest Y06=09:25, as-of 10:10, age 45m. |
| **CONTROL_PLANE** | Attempt ID, SQLSTATE/HTTP status, scheduler/dependency readiness. | A query that did not run has no business defect record. |

**Do not fabricate raw receipts for Y07/Y08.** Evidence of "absence" is a **pair of facts**: an expected identity confirmed by the source + a trustworthy canonical snapshot verified not to contain that identity—not a `raw_field=NULL` on an imaginary record.

### 5.2. Evidence ID, Witness Granularity, and Detail Records

An evidence record may contain:

```text
evidence_id                    immutable within evaluation version
evaluation_id                  exact rule×scope×input snapshot
evidence_type                  RECORD_FIELD / EXPECTED_NOT_OBSERVED / ...
reason_code                    typed, versioned
observation_unit               order / group / expected_uid / SLA breach
tenant_id,source_system
source_uid,source_revision
raw_receipt_ref,raw_payload_digest
canonical_snapshot_id,canonical_entity_ref
field_path,location_kind       existing / null / missing / derived
expected_value_or_predicate    e.g., amount>0, source ID present
observed_value_ref             raw / redacted / restricted
reference_snapshot_id,lookup_ref
payment_capture_id,secondary_locator
business_key,group_member_refs
source_commit_id,event_time,as_of
reported_at,evidence_digest,access_class
```

Avoid storing a giant schema-less `evidence_blob` string that cannot validate fault-location rules. Raw artifacts can reside in a restricted object store, but the report index needs **typed fields** for filtering, aggregation, and diffing against subsequent report revisions.

### 5.3. JSON Pointer for Locating Defective Fields

When the source payload is JSON, `field_path` can use **JSON Pointer (RFC 6901)**:

```json
{
  "source_order_uid": "X06",
  "customer_id": null,
  "amount": 60,
  "event_ts": "2026-12-09T09:20:00Z"
}
```

The path to an explicit NULL value present in the document is `/customer_id`, with `location_kind=EXPLICIT_NULL`. If the field is completely absent from the JSON, you cannot claim the pointer resolved to a value: record `location_kind=MISSING_PROPERTY`, `parent_path=""`, and `missing_property="customer_id"`. In JSON Pointer:

- `""` is the document root.
- `"/"` is a property with an empty-string name, not the root.
- Tokens escape `~` as `~0` and `/` as `~1` in that exact order.
- Array indices are **0-based**, but must be pinned to the source snapshot because array ordering may change during transformation.
- `$.customer_id` is JSONPath syntax, **not** JSON Pointer; standardize on one format in the contract.

The fixture uses pointers `/customer_id` and `/amount`. With multi-level real source data, store both the **raw path** and the **canonical path** if schemas are transformed, along with `transformation_version/path_mapping`; do not take a pointer from the canonical shape and assume it resolves directly inside a raw payload of a different structure.

### 5.4. Sample Evidence Register for the Golden Fixture

| Evidence ID | Rule | Type and witness | Source/secondary refs | Reason |
|---|---|---|---|---|
| `E01-Y07` | R01 | EXPECTED_NOT_OBSERVED Y07. | MAN-R1 expected entry 14; ORD-S1 absent. | `MISSING_EXPECTED_SOURCE_UID`. |
| `E01-Y08` | R01 | EXPECTED_NOT_OBSERVED Y08. | MAN-R1 expected entry 15; ORD-S1 absent. | `MISSING_EXPECTED_SOURCE_UID`. |
| `E02-X06` | R02 | RECORD_FIELD X06, NULL `/customer_id`. | X06/v1, r07. | `REQUIRED_CUSTOMER_NULL`. |
| `E03-Y03` | R03 | RECORD_FIELD Y03, `/amount=0`. | Y03/v1, r12. | `AMOUNT_NOT_POSITIVE`. |
| `E04-Y05` | R04 | REFERENCE_LOOKUP Y05/C99. | Y05/v1, r14; CUST-S1 tenant Y/C99 absent. | `CUSTOMER_REFERENCE_UNMATCHED`. |
| `E05-X03-X04` | R05 | BUSINESS_KEY_GROUP X/ORD-003, members X03,X04. | r03/r04 `/order_no`, current revisions v1. | `SCOPED_BUSINESS_KEY_COLLISION`. |
| `E07-Y05` | R07 | CROSS_SOURCE_COMPARISON Y05. | order r14 amount 330 vs payment p-r06 amount 320. | `PAID_CAPTURE_AMOUNT_MISMATCH`. |
| `E09-Y` | R09 | SOURCE_METRIC tenant Y latest Y06=09:25. | Y06/v1, r15 `/event_ts`, as-of 10:10. | `FRESHNESS_SLA_BREACH`. |

There are **8 violation evidence objects** in the table above when **each missing UID is one evidence object** and each duplicate group or reconciliation/freshness issue is one evidence object. Yet the report has **7 DATA_FAIL rule cards**. These two numbers differ because **R01 has two missing identities**, whereas each of the remaining failed rules has one witness/group/breach.

**Do not add the 8 evidence objects together as "8 bad source records."** Two source UIDs do not even have a raw payload yet; one source-level freshness breach is not an invalid row; one duplicate group contains two orders; and Y05 is cited by two rules yet remains a single source order.

### 5.5. PASS Evidence and Negative Claims

A **PASS** is often harder to prove than a FAIL. For `R10 SOURCE_IDENTITY_INTEGRITY PASS`, the mere absence of findings is not enough. You need:

```text
raw physical receipt inventory = 17
distinct (tenant,source_uid,revision) = 15
two repeated deliveries were verified identical
no conflicting payload for same source/version
current source identities = 14
one authoritative superseded revision X05/v1
all expected identity checks accounted for
rule query executed and committed successfully
```

For `R06 PAID_CAPTURE_PRESENT PASS`, there must be **six order→capture links** by stable source UID, a final `PAY-S1` snapshot, unique provider identities, and 6/6 observed PAID evidence coverage—not just a single row saying `violation_n=0`.

### 5.6. Evidence Completeness Differs from Data Completeness

Suppose `R03` detects Y03 with amount 0:

```text
source_expected_n         = 16
source_current_observed_n = 14
rule_assessed_n           = 14
confirmed_bad_order_n     = 1
quality_outcome           = DATA_FAIL
evaluated_observed_scope  = true
fully_assessed_expected   = false
```

The rule **has proven FAIL** even though Y07/Y08 are still missing from the source. However, you cannot report the exact full-source invalid-amount rate as `1/16`. Since each missing UID could be valid or have an invalid amount:

\[
1\le\mathrm{fullBadAmountN}\le3,\qquad
6.25\%\le\mathrm{fullBadAmountRate}\le18.75\%.
\]

This is a **deterministic bound** caused by two unobserved records, not a statistical confidence interval. `1/14≈7.14%` is the observed-subset bad-amount rate. The two rates describe two different populations.

### 5.7. Provenance Model: "From Conclusion Back to Source"

Each trace path can be represented as a DAG:

```mermaid
flowchart TD
    R["RPT-R1: overall HOLD"]
    C["R07: 5/6 amount matched"]
    F["E07-Y05 mismatch +10"]
    O["ORD-S1:Y05 current v1"]
    P["PAY-S1:P-Y05 capture"]
    OR["Raw r14 /amount=330"]
    PR["Payment p-r06 /captured_amount=320"]
    R --> C --> F
    F --> O --> OR
    F --> P --> PR
```

For a missing source:

```text
RPT-R1
  R01 SOURCE_PRESENCE 14/16 FAIL
    E01-Y07 (MAN-R1 expects Y07)
      ORD-S1 verified snapshot: Y07 not present
    E01-Y08 (MAN-R1 expects Y08)
      ORD-S1 verified snapshot: Y08 not present
```

A pointer containing only `raw_ref` without `source_snapshot_id` might lead to content overwritten by a subsequent CDC update. Therefore **the locator and the source version must travel together**.

### 5.8. Evidence Integrity Does Not Mean "Hash Equals Truth"

A SHA-256 digest over **specific bytes** detects whether an artifact was altered; it does **not** prove the producer wrote valid data or that the reference was final. Distinguish:

- **Raw payload digest:** hash of received bytes, tied to the source transport ledger.
- **Canonical entity digest:** hash of canonical serialization **by schema/version**; do not compare directly against the raw digest if bytes differ.
- **Evidence bundle digest:** hash of the manifest listing evidence IDs/digests in a **deterministic order**.
- **Report artifact digest:** hash of the final canonical bytes (JSON/Parquet/PDF per contract) and format version.
- **Signature/attestation:** proves an authorized principal approved/recorded the manifest; signing keys are managed separately.

If different serializers, JSON key orderings, or encodings produce different bytes, SHA-256 will differ even for logically equivalent data. Define **canonical encoding** before comparing digests and store `hash_algorithm,canonicalization_version`. Never circularly sign an object containing its own digest; separate the signed payload/bundle from the signature envelope.

### 5.9. Access Control for Evidence and Reports

An executive-level report may display:

```text
Rule R07 FAIL: 1/6 paid orders mismatched
Tenant Y, case ID E07-Y05
Detailed evidence: restricted link, not raw payment payload
```

Only an authorized data steward sees the source UID, customer linkage, currency, captured amount, and commit refs. Every evidence access needs `viewer_identity,purpose,scope,access_time` when required by organizational policy. Use **row-level security/tenant ACLs, masked previews, encrypted storage, and signed short-lived access links**; do not embed raw URLs with secret tokens in widely distributed reports. When deletion is required by retention/privacy policy, retain only the **minimum permitted audit metadata**, rather than keeping raw PII forever merely for "traceability."

## 6. Standardizing Report Structure and Data Tables

### 6.1. Two Presentations from One Source of Truth

A **human report** needs:

1. Objective, window, and snapshots.
2. Dimension overview + counts of passed, failed, and unevaluated checks.
3. Key findings, business impact, owners, and next actions.
4. Report coverage and caveats.
5. Links/references to the evidence manifest and correction/approval history.

A **machine-readable report** needs the same facts in typed fields:

```text
report_run
  report_id,format_version,as_of,scope,snapshot_bundle
  rule_catalog_version,created_at,committed_at
  digest,decision,decision_owner

rule_results[]
  rule_id,dimension,severity,execution,quality
  numerator,denominator,metric_value,violation_unit
  coverage,threshold,evidence_ids,owner

evidence_manifest[]
  evidence_id,evidence_type,reason_code
  source/ref/payment locators and digests

audit_events[]
  actor,action,at,source_commit,result
```

**Do not maintain two duplicated computation pipelines:** dashboards, PDFs, CSVs, and JSON should all be built from the same **versioned canonical report dataset** to avoid total mismatches between the UI and API. Even if PDF/HTML rendering rounds percentages, raw counts and denominators remain in the machine report.

### 6.2. Proposed Minimal PostgreSQL Schema

This is **reference DDL, not executed during authoring**. Depending on policy, separate partitioning, RLS, retention, immutability triggers, authorization, indexes, and migrations are required.

```sql
CREATE TABLE dq_report_run (
    report_id text PRIMARY KEY,
    data_product text NOT NULL,
    source_manifest_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    customer_reference_snapshot_id text NOT NULL,
    payment_snapshot_id text NOT NULL,
    business_window_start timestamptz NOT NULL,
    business_window_end timestamptz NOT NULL,
    evaluation_as_of timestamptz NOT NULL,
    rule_catalog_version text NOT NULL,
    report_format_version text NOT NULL,
    report_state text NOT NULL,
    publication_decision text NOT NULL,
    evidence_manifest_ref text,
    artifact_digest text,
    committed_at timestamptz,
    CHECK (business_window_end>business_window_start)
);

CREATE TABLE dq_rule_evaluation (
    evaluation_id text PRIMARY KEY,
    report_id text NOT NULL
      REFERENCES dq_report_run(report_id),
    tenant_scope text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    entity_grain text NOT NULL,
    execution_state text NOT NULL,
    quality_outcome text NOT NULL,
    source_expected_n bigint,
    source_observed_n bigint,
    assessed_n bigint,
    passed_n bigint,
    confirmed_violation_n bigint,
    violation_unit text,
    metric_value numeric,
    threshold_text text,
    population_complete boolean,
    evidence_manifest_ref text,
    CHECK (
      confirmed_violation_n IS NULL
      OR confirmed_violation_n>=0
    ),
    UNIQUE (report_id,tenant_scope,rule_id,rule_version)
);

CREATE TABLE dq_evidence (
    evidence_id text PRIMARY KEY,
    evaluation_id text NOT NULL
      REFERENCES dq_rule_evaluation(evaluation_id),
    evidence_type text NOT NULL,
    reason_code text NOT NULL,
    tenant_id text,
    source_uid text,
    source_revision bigint,
    field_path text,
    location_kind text,
    raw_receipt_ref text,
    raw_payload_digest text,
    canonical_entity_ref text,
    secondary_source_ref text,
    reference_snapshot_id text,
    evidence_digest text NOT NULL,
    restricted_detail_ref text,
    created_at timestamptz NOT NULL
);

CREATE TABLE dq_report_decision_event (
    decision_event_id text PRIMARY KEY,
    report_id text NOT NULL
      REFERENCES dq_report_run(report_id),
    decision text NOT NULL,
    reason_code text NOT NULL,
    actor_id text NOT NULL,
    recorded_at timestamptz NOT NULL,
    approval_ref text,
    previous_decision_event_id text
);
```

In production, there should be an **attempt ledger** separate from `dq_rule_evaluation`: one evaluation may have multiple attempts or timeouts, whereas one canonical committed result must bind to the right snapshot. Because these four tables are simplified, do not assume this schema alone provides full security controls, report signing, or immutable historical revisions.

### 6.3. Do Not Collapse Evidence into a Free-Text Description

```text
WRONG:
  "Rule 5 failed: X03, X04; something duplicated, fix needed."

RIGHT (typed):
  rule_id=R05
  quality_outcome=DATA_FAIL
  violation_unit=duplicate_business_key_group
  key_scope=tenant
  business_key=X/ORD-003
  members=[X03/v1,X04/v1]
  raw_receipt_refs=[r03,r04]
  reason=SCOPED_BUSINESS_KEY_COLLISION
  reference_snapshot=ORD-S1
```

A good text note helps humans, but typed evidence enables automated queries/reporting, exact testing, and auditing.

### 6.4. Data Constraint Principles and "Unknown"

A `NOT_EVALUATED_INFRA` rule **does not have** `confirmed_violation_n=0`; its value is **NULL/UNKNOWN**. A `PASS` rule must have evidence that the checker finished, the applicable population was complete, and the rule scope matched. A `PARTIAL_UNPROVEN` rule may have `confirmed_violation_n=0` on the scanned portion while not proving PASS for the full source. Valid combinations should be enforced in the service layer or via schema constraints/versioned state machines.

Do not lump every `NULL` into the same branch: `source.customer_id=NULL` is a **data value**, whereas `result.violation_count=NULL` means **count unknown** because evaluation did not occur.

### 6.5. Report Manifest Enabling Independent Verification

Example manifest contents:

```yaml
report_id: RPT-R1
report_format_version: report-v1
data_product: SYN_ORDERS
window_start_utc: "2026-12-09T09:00:00Z"
window_end_exclusive_utc: "2026-12-09T10:00:00Z"
evaluation_as_of_utc: "2026-12-09T10:10:00Z"
source_manifest_id: MAN-R1
source_snapshot_id: ORD-S1
reference_snapshot_id: CUST-S1
payment_snapshot_id: PAY-S1
rule_catalog_version: DQ-RULES-V1
normalization_version: ORDER_KEY_V1
expected_rule_cards: 11
committed_rule_cards: 11
execution_failures: 0
pass_scope_cards: 4
data_fail_cards: 7
source_expected_id_count: 16
source_current_id_count: 14
missing_expected_source_ids: [Y07, Y08]
publication_decision: HOLD
evidence_count_of_failing_rules: 8
evidence_manifest_ref: "restricted://synthetic/RPT-R1/evidence-manifest"
hash_algorithm: SHA-256
artifact_digest: "<computed-by-a-real-artifact-pipeline>"
```

Here `artifact_digest` is an **explicitly marked placeholder**, not a computed digest, and the YAML is an **illustrative example in the lesson**, not a live file or proof of a real signature. In a real implementation, a report is signed/committed only after its evidence is durably persisted, the digest is computed over the exact bytes per the canonicalization version, and all counts/refs reconcile.

### 6.6. An Evidence Bundle Can Fail Even When the Rule Verdict Is Right

For example, suppose R03 correctly reports `Y03 amount 0` but erroneously links raw receipt `r13` belonging to Y04:

- The metric `13/14` may still be right.
- Yet the evidence **cannot trace back to Y03**.
- The report must be flagged `EVIDENCE_INTEGRITY_FAILED/HOLD` even though the business rule predicate caught a real error.

Thus there is a dedicated **evidence quality gate**: consistency of `tenant,source_uid,revision,receipt_id,field_path,source_snapshot`; the link resolver must return the right raw/canonical bytes and digests. "Accurate data metrics" cannot compensate for broken provenance.

## 7. PostgreSQL: Generating Metrics and Locating Witnesses from the Same Snapshot

### 7.1. Evidence-First SQL Principles

A sound report must follow:

```text
independent manifest → expected source identity set
raw receipts → per-event/version payload conflict check
              → verified retry collapse
              → authoritative current revision
current entities + versioned references + payments
              → rule predicates + witness sets
witness sets + source expected/assessed population
              → metrics and quality verdicts
              → report/evidence manifests
```

If you run `SELECT DISTINCT order_no` before checking uniqueness, X03/X04 are hidden. If you use `COUNT(*)` over raw receipts as current orders, 17 physical rows are wrongly compared against 16 expected. If the customer reference query times out, SQL must not turn the absence of results into `0 mismatches` to report PASS.

### 7.2. Self-Contained PostgreSQL Query: Summary Row with Evidence Refs

The following query simulates all raw order receipts and payment receipts using `VALUES` over a synthetic source without creating tables. It assumes `MAN-R1,ORD-S1,CUST-S1,PAY-S1` are FINAL under the same as-of business contract. `identity_profiles` requires **0 conflicting payload variants** for downstream aggregates to be trusted; if conflicts exist, HOLD or quarantine rather than treating excluded rows as complete.

```sql
WITH
params AS (
  SELECT
    TIMESTAMPTZ '2026-12-09 10:10:00+00'
      AS as_of,
    INTERVAL '30 minutes' AS freshness_limit
),
tenant_manifest(tenant_id,expected_n) AS (
  VALUES ('X'::text,8),('Y'::text,8)
),
expected_orders AS (
  SELECT
    t.tenant_id,
    t.tenant_id||LPAD(n::text,2,'0') AS source_uid
  FROM tenant_manifest AS t
  CROSS JOIN LATERAL
    generate_series(1,t.expected_n) AS g(n)
),
original_version_receipts(
  receipt_id,tenant_id,source_uid,revision,
  order_no,customer_id,amount,status,event_ts
) AS (
  VALUES
    ('r01'::text,'X'::text,'X01'::text,1,
     'ORD-001'::text,'C01'::text,120::numeric,'PAID'::text,
     TIMESTAMPTZ '2026-12-09 09:01:00+00'),
    ('r02','X','X02',1,'ORD-002','C02',200,'PAID',
     TIMESTAMPTZ '2026-12-09 09:05:00+00'),
    ('r03','X','X03',1,'ORD-003','C03',180,'NEW',
     TIMESTAMPTZ '2026-12-09 09:08:00+00'),
    ('r04','X','X04',1,'ORD-003','C04',210,'PAID',
     TIMESTAMPTZ '2026-12-09 09:12:00+00'),
    ('r05','X','X05',1,'ORD-005','C05',70,'NEW',
     TIMESTAMPTZ '2026-12-09 09:15:00+00'),
    ('r06','X','X05',2,'ORD-005','C05',90,'NEW',
     TIMESTAMPTZ '2026-12-09 09:15:00+00'),
    ('r07','X','X06',1,'ORD-006',NULL::text,60,'NEW',
     TIMESTAMPTZ '2026-12-09 09:20:00+00'),
    ('r08','X','X07',1,'ORD-007','C07',250,'NEW',
     TIMESTAMPTZ '2026-12-09 09:40:00+00'),
    ('r09','X','X08',1,'ORD-008','C08',140,'NEW',
     TIMESTAMPTZ '2026-12-09 09:58:00+00'),
    ('r10','Y','Y01',1,'ORD-001','C01',150,'PAID',
     TIMESTAMPTZ '2026-12-09 09:03:00+00'),
    ('r11','Y','Y02',1,'ORD-002','C02',230,'PAID',
     TIMESTAMPTZ '2026-12-09 09:06:00+00'),
    ('r12','Y','Y03',1,'ORD-003','C03',0,'NEW',
     TIMESTAMPTZ '2026-12-09 09:10:00+00'),
    ('r13','Y','Y04',1,'ORD-004','C04',300,'NEW',
     TIMESTAMPTZ '2026-12-09 09:15:00+00'),
    ('r14','Y','Y05',1,'ORD-005','C99',330,'PAID',
     TIMESTAMPTZ '2026-12-09 09:20:00+00'),
    ('r15','Y','Y06',1,'ORD-006','C06',410,'NEW',
     TIMESTAMPTZ '2026-12-09 09:25:00+00')
),
order_receipts AS (
  SELECT o.*,
    o.event_ts+INTERVAL '1 minute' AS ingested_at
  FROM original_version_receipts AS o
  UNION ALL
  SELECT
    CASE WHEN o.source_uid='X02'
      THEN 'r16' ELSE 'r17' END AS receipt_id,
    o.tenant_id,o.source_uid,o.revision,
    o.order_no,o.customer_id,o.amount,
    o.status,o.event_ts,
    o.event_ts+INTERVAL '3 minutes' AS ingested_at
  FROM original_version_receipts AS o
  WHERE o.source_uid IN ('X02','Y05')
),
visible_order_receipts AS (
  SELECT o.*
  FROM order_receipts AS o
  CROSS JOIN params AS p
  WHERE o.ingested_at<=p.as_of
),
identity_profiles AS (
  SELECT
    tenant_id,source_uid,revision,
    COUNT(*) AS physical_n,
    COUNT(DISTINCT ROW(
      order_no,customer_id,amount,status,event_ts
    )) AS payload_variants
  FROM visible_order_receipts
  GROUP BY tenant_id,source_uid,revision
),
canonical_versions AS (
  SELECT DISTINCT ON (
    r.tenant_id,r.source_uid,r.revision
  ) r.*
  FROM visible_order_receipts AS r
  JOIN identity_profiles AS i
    ON i.tenant_id=r.tenant_id
   AND i.source_uid=r.source_uid
   AND i.revision=r.revision
  WHERE i.payload_variants=1
  ORDER BY r.tenant_id,r.source_uid,r.revision,
           r.ingested_at,r.receipt_id
),
immutable_key_checks AS (
  SELECT
    tenant_id,source_uid,
    COUNT(DISTINCT UPPER(BTRIM(order_no))) AS key_versions_n
  FROM canonical_versions
  GROUP BY tenant_id,source_uid
),
current_orders AS (
  SELECT DISTINCT ON (tenant_id,source_uid)
    *
  FROM canonical_versions
  ORDER BY tenant_id,source_uid,
           revision DESC,ingested_at,receipt_id
),
customer_reference AS (
  SELECT
    t.tenant_id,
    'C'||LPAD(n::text,2,'0') AS customer_id
  FROM tenant_manifest AS t
  CROSS JOIN generate_series(1,8) AS g(n)
),
validated_orders AS (
  SELECT
    o.*,
    UPPER(BTRIM(o.order_no)) AS canonical_order_no,
    c.customer_id IS NOT NULL AS customer_ref_match
  FROM current_orders AS o
  LEFT JOIN customer_reference AS c
    ON c.tenant_id=o.tenant_id
   AND c.customer_id=o.customer_id
),
expected_presence AS (
  SELECT
    e.tenant_id,e.source_uid,
    o.source_uid IS NOT NULL AS present
  FROM expected_orders AS e
  LEFT JOIN current_orders AS o
    ON o.tenant_id=e.tenant_id
   AND o.source_uid=e.source_uid
),
business_key_groups AS (
  SELECT
    tenant_id,canonical_order_no,
    COUNT(*)::bigint AS members_n,
    STRING_AGG(source_uid,',' ORDER BY source_uid)
      AS source_members
  FROM validated_orders
  GROUP BY tenant_id,canonical_order_no
),
payment_receipts(
  receipt_id,provider,merchant_account,payment_id,
  tenant_id,source_uid,captured_amount,currency
) AS (
  VALUES
    ('p-r01'::text,'GATE'::text,'M-X'::text,
     'G-X101'::text,'X'::text,'X01'::text,
     120::numeric,'VND'::text),
    ('p-r02','GATE','M-X','G-X102','X','X02',200,'VND'),
    ('p-r03','GATE','M-X','G-X104','X','X04',210,'VND'),
    ('p-r04','GATE','M-Y','G-Y101','Y','Y01',150,'VND'),
    ('p-r05','GATE','M-Y','G-Y102','Y','Y02',230,'VND'),
    ('p-r06','GATE','M-Y','G-Y105','Y','Y05',320,'VND'),
    ('p-r07','GATE','M-Y','G-Y105','Y','Y05',320,'VND')
),
payment_profiles AS (
  SELECT
    provider,merchant_account,payment_id,
    COUNT(*) AS physical_n,
    COUNT(DISTINCT ROW(
      tenant_id,source_uid,captured_amount,currency
    )) AS payload_variants
  FROM payment_receipts
  GROUP BY provider,merchant_account,payment_id
),
canonical_payments AS (
  SELECT DISTINCT ON (
    p.provider,p.merchant_account,p.payment_id
  ) p.*
  FROM payment_receipts AS p
  JOIN payment_profiles AS i
    ON i.provider=p.provider
   AND i.merchant_account=p.merchant_account
   AND i.payment_id=p.payment_id
  WHERE i.payload_variants=1
  ORDER BY p.provider,p.merchant_account,
           p.payment_id,p.receipt_id
),
paid_links AS (
  SELECT
    o.tenant_id,o.source_uid,o.amount AS order_amount,
    p.captured_amount,p.payment_id,p.currency,
    p.receipt_id AS payment_receipt,
    p.receipt_id IS NOT NULL AS capture_present,
    p.captured_amount=o.amount AND p.currency='VND'
      AS amount_matches
  FROM current_orders AS o
  LEFT JOIN canonical_payments AS p
    ON p.tenant_id=o.tenant_id
   AND p.source_uid=o.source_uid
  WHERE o.status='PAID'
),
metric_summary AS (
  SELECT
    (SELECT COUNT(*) FROM expected_orders) AS expected_n,
    (SELECT COUNT(*) FROM current_orders) AS current_n,
    (SELECT COUNT(*) FROM visible_order_receipts)
      AS order_receipts_n,
    (SELECT COUNT(*) FROM canonical_versions)
      AS version_rows_n,
    (SELECT COUNT(*) FROM identity_profiles
      WHERE payload_variants>1) AS identity_conflicts_n,
    (SELECT COUNT(*) FROM immutable_key_checks
      WHERE key_versions_n>1) AS rekey_conflicts_n,
    (SELECT COUNT(*) FROM expected_presence
      WHERE NOT present) AS missing_expected_n,
    (SELECT STRING_AGG(source_uid,','
        ORDER BY source_uid)
      FROM expected_presence WHERE NOT present)
      AS missing_expected_uids,
    (SELECT COUNT(*) FROM validated_orders
      WHERE customer_id IS NOT NULL) AS customer_present_n,
    (SELECT STRING_AGG(source_uid,','
        ORDER BY source_uid)
      FROM validated_orders WHERE customer_id IS NULL)
      AS customer_null_uids,
    (SELECT COUNT(*) FROM validated_orders
      WHERE amount>0) AS amount_positive_n,
    (SELECT STRING_AGG(source_uid,','
        ORDER BY source_uid)
      FROM validated_orders WHERE amount<=0 OR amount IS NULL)
      AS invalid_amount_uids,
    (SELECT COUNT(*) FROM validated_orders
      WHERE customer_id IS NOT NULL
        AND customer_ref_match) AS reference_match_n,
    (SELECT STRING_AGG(source_uid,','
        ORDER BY source_uid)
      FROM validated_orders
      WHERE customer_id IS NOT NULL
        AND NOT customer_ref_match) AS ref_mismatch_uids,
    (SELECT COUNT(*) FROM business_key_groups)
      AS distinct_business_keys_n,
    (SELECT COUNT(*) FROM business_key_groups
      WHERE members_n>1) AS duplicate_groups_n,
    (SELECT COALESCE(SUM(members_n-1),0)
      FROM business_key_groups
      WHERE members_n>1) AS extra_occurrences_n,
    (SELECT COALESCE(SUM(members_n),0)
      FROM business_key_groups
      WHERE members_n>1) AS affected_orders_n,
    (SELECT STRING_AGG(
        tenant_id||'/'||canonical_order_no||
        '['||source_members||']',';' ORDER BY tenant_id)
      FROM business_key_groups
      WHERE members_n>1) AS duplicate_members,
    (SELECT COUNT(*) FROM paid_links) AS paid_orders_n,
    (SELECT COUNT(*) FROM paid_links
      WHERE capture_present) AS captures_present_n,
    (SELECT COUNT(*) FROM paid_links
      WHERE amount_matches) AS paid_matches_n,
    (SELECT STRING_AGG(source_uid,','
        ORDER BY source_uid)
      FROM paid_links
      WHERE NOT COALESCE(amount_matches,false))
      AS paid_mismatch_uids,
    (SELECT COUNT(*) FROM payment_receipts)
      AS payment_receipts_n,
    (SELECT COUNT(*) FROM canonical_payments)
      AS canonical_payments_n,
    (SELECT COUNT(*) FROM payment_profiles
      WHERE payload_variants>1) AS payment_conflicts_n,
    (SELECT SUM(amount) FROM visible_order_receipts)
      AS raw_order_amount,
    (SELECT SUM(amount) FROM current_orders)
      AS current_order_amount,
    (SELECT SUM(order_amount) FROM paid_links)
      AS paid_order_amount,
    (SELECT SUM(captured_amount) FROM paid_links)
      AS captured_amount,
    (SELECT EXTRACT(EPOCH FROM (
        p.as_of-(SELECT MAX(event_ts)
          FROM current_orders WHERE tenant_id='X')
      ))/60 FROM params AS p) AS freshness_x_minutes,
    (SELECT EXTRACT(EPOCH FROM (
        p.as_of-(SELECT MAX(event_ts)
          FROM current_orders WHERE tenant_id='Y')
      ))/60 FROM params AS p) AS freshness_y_minutes
)
SELECT
  m.*,
  m.order_receipts_n-m.version_rows_n AS order_retries_n,
  m.version_rows_n-m.current_n AS superseded_versions_n,
  m.payment_receipts_n-m.canonical_payments_n
    AS payment_retries_n,
  m.paid_order_amount-m.captured_amount
    AS paid_minus_captured,
  ROUND(m.current_n::numeric/NULLIF(m.expected_n,0),4)
    AS source_presence_ratio,
  ROUND(m.customer_present_n::numeric/
        NULLIF(m.current_n,0),4) AS customer_required_ratio,
  ROUND(m.amount_positive_n::numeric/
        NULLIF(m.current_n,0),4) AS amount_positive_ratio,
  ROUND(m.reference_match_n::numeric/
        NULLIF(m.customer_present_n,0),4)
    AS reference_match_ratio,
  ROUND(m.paid_matches_n::numeric/
        NULLIF(m.paid_orders_n,0),4) AS paid_match_ratio
FROM metric_summary AS m;
```

### 7.3. Expected SQL Result

| Column | Value |
|---|---|
| `expected_n,current_n,missing_expected_n` | **16, 14, 2**. |
| `missing_expected_uids` | **Y07,Y08**. |
| `order_receipts_n,version_rows_n,order_retries_n` | **17, 15, 2**. |
| `superseded_versions_n,identity_conflicts_n,rekey_conflicts_n` | **1, 0, 0**. |
| `customer_present_n,customer_null_uids` | **13, X06**. |
| `amount_positive_n,invalid_amount_uids` | **13, Y03**. |
| `reference_match_n,ref_mismatch_uids` | **12, Y05**. |
| `distinct_business_keys_n,duplicate_groups_n` | **13, 1**. |
| `extra_occurrences_n,affected_orders_n` | **1, 2**. |
| `duplicate_members` | **X/ORD-003[X03,X04]**. |
| `paid_orders_n,captures_present_n,paid_matches_n` | **6, 6, 5**. |
| `paid_mismatch_uids` | **Y05**. |
| `payment_receipts_n,canonical_payments_n,payment_retries_n` | **7, 6, 1**. |
| `payment_conflicts_n` | **0**. |
| `raw_order_amount,current_order_amount` | **3270, 2670**. |
| `paid_order_amount,captured_amount,paid_minus_captured` | **1240, 1230, 10**. |
| `freshness_x_minutes,freshness_y_minutes` | **12, 45**. |
| `source_presence_ratio` | **0.8750**. |
| `customer_required_ratio,amount_positive_ratio` | **0.9286, 0.9286**. |
| `reference_match_ratio` | **0.9231**. |
| `paid_match_ratio` | **0.8333**. |

A correct SQL run must validate **both counts and witness strings**. If a different duplicate group is returned even though the group count is 1, it fails the oracle. If at runtime `payload_variants>1` occurs, aggregate counts may exclude conflicted source versions; the report must **HOLD and attach an identity conflict state**, rather than treating `current_n` as complete.

### 7.4. Avoid Rounding Before Gate Decisions

In the query, `ROUND(...,4)` is only for display. To evaluate a threshold such as `>=99.5%`, use exact numerator/denominator arithmetic or appropriate cross-multiplication:

```sql
-- Example check for >= 99.5% when denominator > 0:
SELECT
  14::numeric / 16 AS source_presence_exact,
  (14::numeric * 1000 >= 16::numeric * 995)
    AS meets_99_5_percent;
```

Expected: `source_presence_exact=0.875` and Boolean `false`. When the denominator is 0, the decision depends on the **manifest expected-empty policy**: never let `NULLIF(...,0)` default to PASS.

### 7.5. Prove That Payment and Source Snapshots Are Synchronized

The query above **assumes** one capture per observed PAID order and `PAY-S1` final. When production involves refunds, partial captures, or multiple currencies, joining by order UID and checking `p.captured_amount=o.amount` **is no longer the right rule**; you must use approved net settlement semantics and source commit snapshots. Never cite a SQL query that succeeded against the wrong snapshot as evidence of customer reference or payment accuracy.

### 7.6. SQL Failures and Missing Report Outputs Are Control-Plane Evidence

If the query in 7.2 itself times out, **it will not complete `metric_summary` to emit a `NOT_EVALUATED_INFRA` row**. A controller/Java wrapper must record `attempt_id,query_digest,SQLSTATE,started_at,finished_at,source_snapshot_id` in a durable channel that survives transaction rollback. The report builder then compares **expected evaluations** against **committed results**; `COUNT(*) FROM findings=0` must never become PASS when the evaluator failed to run.

### 7.7. Query Extracting Evidence Details from the CTEs in 7.2

To produce the evidence register, **keep the entire `WITH ...` block of query 7.2 from `params` through `metric_summary`**, and **replace the final `SELECT m.* ... FROM metric_summary m` statement** with the query below. These are **two output projections of the same CTE source**, not a standalone SQL snippet that can run without the CTEs. Keeping the same CTEs ensures details and metrics share identical source snapshots and rule logic.

```sql
SELECT
  'E01-'||p.source_uid AS evidence_id,
  'R01'::text AS rule_id,
  'EXPECTED_NOT_OBSERVED'::text AS evidence_type,
  p.tenant_id,
  p.source_uid,
  NULL::text AS source_receipt_id,
  NULL::text AS raw_field_path,
  'MAN-R1/expected/'||p.source_uid AS primary_ref,
  'ORD-S1/no-current-entity'::text AS secondary_ref,
  'MISSING_EXPECTED_SOURCE_UID'::text AS reason_code
FROM expected_presence AS p
WHERE NOT p.present

UNION ALL
SELECT
  'E02-'||o.source_uid,'R02','RECORD_FIELD',
  o.tenant_id,o.source_uid,o.receipt_id,
  '/customer_id','ORD-S1/'||o.source_uid||'/v'||o.revision,
  'raw/'||o.receipt_id,'REQUIRED_CUSTOMER_NULL'
FROM validated_orders AS o
WHERE o.customer_id IS NULL

UNION ALL
SELECT
  'E03-'||o.source_uid,'R03','RECORD_FIELD',
  o.tenant_id,o.source_uid,o.receipt_id,
  '/amount','ORD-S1/'||o.source_uid||'/v'||o.revision,
  'raw/'||o.receipt_id,'AMOUNT_NOT_POSITIVE'
FROM validated_orders AS o
WHERE o.amount<=0 OR o.amount IS NULL

UNION ALL
SELECT
  'E04-'||o.source_uid,'R04','REFERENCE_LOOKUP',
  o.tenant_id,o.source_uid,o.receipt_id,
  '/customer_id','ORD-S1/'||o.source_uid||'/v'||o.revision,
  'CUST-S1/'||o.tenant_id||'/'||o.customer_id,
  'CUSTOMER_REFERENCE_UNMATCHED'
FROM validated_orders AS o
WHERE o.customer_id IS NOT NULL
  AND NOT o.customer_ref_match

UNION ALL
SELECT
  'E05-'||g.tenant_id||'-'||g.canonical_order_no,
  'R05','BUSINESS_KEY_GROUP',g.tenant_id,
  g.source_members,NULL::text,'/order_no',
  'ORD-S1/group/'||g.tenant_id||'/'||g.canonical_order_no,
  'members:'||g.source_members,
  'SCOPED_BUSINESS_KEY_COLLISION'
FROM business_key_groups AS g
WHERE g.members_n>1

UNION ALL
SELECT
  'E07-'||p.source_uid,'R07','CROSS_SOURCE_COMPARISON',
  p.tenant_id,p.source_uid,NULL::text,'/amount',
  'ORD-S1/'||p.source_uid,
  'PAY-S1/'||COALESCE(p.payment_receipt,'MISSING_CAPTURE'),
  'PAID_CAPTURE_AMOUNT_MISMATCH'
FROM paid_links AS p
WHERE NOT COALESCE(p.amount_matches,false)

UNION ALL
SELECT
  'E09-'||o.tenant_id,'R09','SOURCE_METRIC',
  o.tenant_id,o.source_uid,o.receipt_id,'/event_ts',
  'ORD-S1/latest-visible/'||o.tenant_id,
  'as_of=2026-12-09T10:10:00Z',
  'FRESHNESS_SLA_BREACH'
FROM current_orders AS o
CROSS JOIN params AS p
WHERE o.tenant_id='Y'
  AND o.event_ts=(
    SELECT MAX(q.event_ts)
    FROM current_orders AS q
    WHERE q.tenant_id=o.tenant_id
  )
  AND p.as_of-o.event_ts>p.freshness_limit

ORDER BY evidence_id;
```

Expected **8 rows** with IDs:

```text
E01-Y07
E01-Y08
E02-X06
E03-Y03
E04-Y05
E05-X-ORD-003
E07-Y05
E09-Y
```

In this output, R05's `source_uid` holds the **group member list `X03,X04`**, not a single source UID. That is a **schema simplification in the demo**; production should store `group_key` and `group_member_refs[]` in dedicated typed columns/tables rather than overloading `source_uid` with CSV.

Similarly, in R07 the `source_receipt_id` column is left NULL in the example because `paid_links` carries the source UID and payment receipt without attaching the raw order receipt; the report builder must trace back to `current_orders` to attach **r14** and source revision Y05/v1 before **signing the evidence bundle**. Without that link, R07 has a **valid business evaluation but incomplete provenance**.

### 7.8. Query Reconciling Numerators Against Witness Counts

A validation job can compare summary numbers against detail rows:

```text
R01 source missing count            = 2 witness rows
R02 customer missing count          = 1 witness row
R03 amount invalid count            = 1 witness row
R04 reference mismatch count        = 1 witness row
R05 duplicate key groups count      = 1 group evidence
R07 paid amount mismatch count      = 1 comparison evidence
R09 source freshness threshold fail = 1 source metric evidence

total evidence objects = 2+1+1+1+1+1+1 = 8
```

Do not compare `R05 affected_orders=2` against `R05 evidence_objects=1` and raise a mismatch: **their violation units differ**. To verify properly, assert `R05.members_count=2` and exact list X03,X04 while `R05.duplicate_group_count=1`.

When source evidence lives in another store, reconcile against an **immutable evidence manifest** containing IDs/digests/counts rather than joining into one huge table on every run. Any unexplained discrepancy across summary/detail/manifest must trigger **EVIDENCE_INTEGRITY_FAILED/HOLD**.

### 7.9. Building the Report Overview Without Faking Missing States

If the control plane specifies **11 expected evaluations** and there are exactly **11 committed rule results** in the golden fixture:

```text
expected_rule_cards = 11
committed_rule_cards = 11
execution_successful = 11
PASS on defined scope = 4
DATA_FAIL = 7
PARTIAL_UNPROVEN = 0
NOT_EVALUATED = 0
report_decision = HOLD
```

This is a **data outcome**, not an evaluator failure. If a future run experiences a SQL timeout on `R07`, the results table may be missing that row. Running `COUNT(*) FILTER(WHERE quality_outcome='DATA_FAIL')` over the remaining rows would return a lower count—that does **not** mean data quality improved. You must anti-join expected evaluations against results and record `NOT_EVALUATED_INFRA` along with attempt evidence.

### 7.10. Ordering and Type Stability When Exporting JSON

When serializing query results to JSON:

- Sort card keys by `rule_id,tenant_scope` and evidence by `evidence_id` before hashing or checking parity.
- Keep ID counts and monetary amounts as exact integers/decimals; never convert VND amounts to floating-point before summing.
- Format UTC timestamps with an explicit offset, keeping source time and result commit time separate.
- `NULL` means unknown/absent per field contract; never substitute `0` arbitrarily.
- Display percentages may be rounded to 2 decimal places, while the machine report preserves exact integer numerator/denominator.
- Source locators are **access-controlled references**, not public URLs exposing raw customer/payment data.

In production, JSON serialization must use a versioned canonical format so artifact digests remain stable. Different array ordering or adding metadata outside signed bytes must be governed by schema/report format versions.

## 8. Java 17: Creating Report Cards, Evidence, and Pre-Export Integrity Checks

### 8.1. Implementation Philosophy

On the Java side, a report should not be an HTML/PDF string stitched together directly inside the validator. Separate it into:

1. **Input evidence:** immutable source/manifest/reference/payment snapshots.
2. **Canonicalization:** verified transport retries, source revisions, and payment IDs.
3. **Rule evaluation:** typed outcomes, measures, witness records.
4. **Evidence integrity validation:** every source locator resolves to the exact field/version, and counts match evidence.
5. **Report serialization:** stably sorted cards/evidence, machine report, and human summary.
6. **Commit/publish:** sign/register the report only after validations and access policy checks pass.

The **pure JDK 17** program below is split into **four consecutive Java blocks** (`8.2–8.5`) of a **single file `TraceableDqReportDemo.java`**. Concatenate them in exact order inside one class; do not insert extra class closing braces between blocks. There is no real data, DB connection, network, filesystem access, or external dependency beyond the JDK. Production digests/signatures are discussed separately; **do not claim these examples were compiled or executed during authoring**.

### 8.2. Part 1 — Domain Records, Manifest, and Raw Fixtures

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class TraceableDqReportDemo {
    static final Instant AS_OF =
        Instant.parse("2026-12-09T10:10:00Z");
    static final Duration FRESHNESS_MAX =
        Duration.ofMinutes(30);

    enum Quality { PASS, DATA_FAIL }
    enum State { NEW, PAID }

    record SourceKey(String tenant,String uid) {}
    record VersionKey(SourceKey source,int revision) {}
    record BusinessKey(String tenant,String canonicalOrderNo) {}
    record CustomerKey(String tenant,String customerId) {}
    record PaymentKey(
        String provider,String merchant,String paymentId
    ) {}

    record Order(
        String tenant,String uid,int revision,
        String orderNo,String customerId,long amount,
        State state,Instant eventTime
    ) {
        SourceKey sourceKey() {
            return new SourceKey(tenant,uid);
        }
        VersionKey versionKey() {
            return new VersionKey(sourceKey(),revision);
        }
    }

    record OrderReceipt(
        String receiptId,Order order,Instant arrivedAt
    ) {}

    record Payment(
        PaymentKey key,String tenant,String orderUid,
        long capturedAmount,String currency
    ) {}

    record PaymentReceipt(String receiptId,Payment payment) {}

    record Manifest(
        String id,boolean finalised,Set<SourceKey> expected
    ) {}

    record CanonicalOrders(
        Map<SourceKey,Order> current,
        Map<SourceKey,String> currentReceiptRef,
        int physicalN,int versionN,int retryN,
        int supersededN,long rawAmount
    ) {}

    record CanonicalPayments(
        Map<PaymentKey,Payment> current,
        Map<PaymentKey,String> firstReceiptRef,
        int physicalN,int retryN
    ) {}

    record Evidence(
        String evidenceId,String ruleId,String type,
        String tenant,String sourceUid,
        String rawReceiptId,String fieldPath,
        String primaryRef,String secondaryRef,
        String reasonCode,String observedValue
    ) {}

    record RuleCard(
        String ruleId,Quality quality,
        Long numerator,Long denominator,Long metricMinutes,
        long confirmedViolationN,String violationUnit,
        String scope,List<String> evidenceIds
    ) {}

    record Measures(
        int expectedN,int currentN,
        int orderPhysicalN,int versionN,
        int orderRetryN,int supersededN,
        int customerPresentN,int amountPositiveN,
        int referenceMatchN,
        int distinctBusinessKeysN,int duplicateGroupsN,
        int affectedN,int extraN,
        int paidOrderN,int paidCapturePresentN,
        int paidAmountMatchN,
        int paymentPhysicalN,int canonicalPaymentN,
        int paymentRetryN,
        long currentAmount,long rawAmount,
        long paidOrderAmount,long capturedAmount,
        long freshnessXminutes,long freshnessYminutes
    ) {}

    record Report(
        String reportId,Measures measures,
        List<RuleCard> cards,List<Evidence> evidence,
        String publicationDecision
    ) {}

    private TraceableDqReportDemo() {}

    static void require(boolean ok,String why) {
        if (!ok) throw new IllegalStateException(why);
    }

    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-12-09T"+hhmm+":00Z");
    }

    static String uid(String tenant,int n) {
        return tenant+String.format(Locale.ROOT,"%02d",n);
    }

    static String canonicalOrderNo(String raw) {
        require(raw!=null,"MISSING_ORDER_NUMBER");
        String key=raw.strip().toUpperCase(Locale.ROOT);
        require(key.matches("ORD-[0-9]{3}"),
            "INVALID_ORDER_NUMBER");
        return key;
    }

    static BusinessKey businessKey(Order order) {
        return new BusinessKey(
            order.tenant(),canonicalOrderNo(order.orderNo()));
    }

    static Manifest manifest() {
        Set<SourceKey> expected=new HashSet<>();
        for (String tenant : List.of("X","Y")) {
            for (int i=1;i<=8;i++) {
                expected.add(new SourceKey(tenant,uid(tenant,i)));
            }
        }
        return new Manifest(
            "MAN-R1",true,Set.copyOf(expected));
    }

    static Order order(
        String tenant,String sourceUid,int revision,
        String orderNo,String customer,long amount,
        State state,String hhmm
    ) {
        return new Order(
            tenant,sourceUid,revision,
            orderNo,customer,amount,state,at(hhmm));
    }

    static OrderReceipt raw(
        String receiptId,Order order,int deliverySeconds
    ) {
        return new OrderReceipt(
            receiptId,order,
            order.eventTime().plusSeconds(deliverySeconds));
    }

    static List<OrderReceipt> ordersFixture() {
        Order x01=order("X","X01",1,"ORD-001","C01",
            120,State.PAID,"09:01");
        Order x02=order("X","X02",1,"ORD-002","C02",
            200,State.PAID,"09:05");
        Order x03=order("X","X03",1,"ORD-003","C03",
            180,State.NEW,"09:08");
        Order x04=order("X","X04",1,"ORD-003","C04",
            210,State.PAID,"09:12");
        Order x05v1=order("X","X05",1,"ORD-005","C05",
            70,State.NEW,"09:15");
        Order x05v2=order("X","X05",2,"ORD-005","C05",
            90,State.NEW,"09:15");
        Order x06=order("X","X06",1,"ORD-006",null,
            60,State.NEW,"09:20");
        Order x07=order("X","X07",1,"ORD-007","C07",
            250,State.NEW,"09:40");
        Order x08=order("X","X08",1,"ORD-008","C08",
            140,State.NEW,"09:58");
        Order y01=order("Y","Y01",1,"ORD-001","C01",
            150,State.PAID,"09:03");
        Order y02=order("Y","Y02",1,"ORD-002","C02",
            230,State.PAID,"09:06");
        Order y03=order("Y","Y03",1,"ORD-003","C03",
            0,State.NEW,"09:10");
        Order y04=order("Y","Y04",1,"ORD-004","C04",
            300,State.NEW,"09:15");
        Order y05=order("Y","Y05",1,"ORD-005","C99",
            330,State.PAID,"09:20");
        Order y06=order("Y","Y06",1,"ORD-006","C06",
            410,State.NEW,"09:25");

        return List.of(
            raw("r01",x01,60),
            raw("r02",x02,60),
            raw("r03",x03,60),
            raw("r04",x04,60),
            raw("r05",x05v1,60),
            raw("r06",x05v2,60),
            raw("r07",x06,60),
            raw("r08",x07,60),
            raw("r09",x08,60),
            raw("r10",y01,60),
            raw("r11",y02,60),
            raw("r12",y03,60),
            raw("r13",y04,60),
            raw("r14",y05,60),
            raw("r15",y06,60),
            raw("r16",x02,180),
            raw("r17",y05,180)
        );
    }

    static Set<CustomerKey> customerReference() {
        Set<CustomerKey> customers=new HashSet<>();
        for (String tenant : List.of("X","Y")) {
            for (int i=1;i<=8;i++) {
                customers.add(new CustomerKey(
                    tenant,"C"+
                    String.format(Locale.ROOT,"%02d",i)));
            }
        }
        return Set.copyOf(customers);
    }

    static Payment payment(
        String tenant,String sourceUid,String paymentId,
        long amount
    ) {
        return new Payment(
            new PaymentKey(
                "GATE","M-"+tenant,paymentId),
            tenant,sourceUid,amount,"VND");
    }

    static List<PaymentReceipt> paymentsFixture() {
        Payment x01=payment("X","X01","G-X101",120);
        Payment x02=payment("X","X02","G-X102",200);
        Payment x04=payment("X","X04","G-X104",210);
        Payment y01=payment("Y","Y01","G-Y101",150);
        Payment y02=payment("Y","Y02","G-Y102",230);
        Payment y05=payment("Y","Y05","G-Y105",320);
        return List.of(
            new PaymentReceipt("p-r01",x01),
            new PaymentReceipt("p-r02",x02),
            new PaymentReceipt("p-r03",x04),
            new PaymentReceipt("p-r04",y01),
            new PaymentReceipt("p-r05",y02),
            new PaymentReceipt("p-r06",y05),
            new PaymentReceipt("p-r07",y05)
        );
    }

    // Paste Part 8.3 directly below, inside the same class.
```

### 8.3. Part 2 — Identity Validation, Canonicalization, and Reference

```java
    static CanonicalOrders canonicalizeOrders(
        List<OrderReceipt> input
    ) {
        Map<VersionKey,OrderReceipt> verified=new HashMap<>();
        Set<String> receiptIds=new HashSet<>();
        int physical=0;
        long rawAmount=0;

        for (OrderReceipt receipt : input) {
            Objects.requireNonNull(receipt);
            Order o=Objects.requireNonNull(receipt.order());
            require(receipt.arrivedAt()!=null,
                "MISSING_ARRIVAL_TIME");
            if (receipt.arrivedAt().isAfter(AS_OF)) continue;
            require(receiptIds.add(receipt.receiptId()),
                "PHYSICAL_RECEIPT_ID_REUSED");
            require(o.tenant()!=null
                && o.uid()!=null && o.revision()>0
                && o.eventTime()!=null,
                "INVALID_ORDER_ENVELOPE");
            require(!o.eventTime().isAfter(AS_OF),
                "FUTURE_SOURCE_EVENT_TIME");
            physical++;
            rawAmount+=o.amount();
            OrderReceipt prior=verified.putIfAbsent(
                o.versionKey(),receipt);
            if (prior!=null) {
                require(prior.order().equals(o),
                    "SAME_VERSION_PAYLOAD_CONFLICT");
                // Keep deterministic earliest source receipt.
                if (receipt.arrivedAt().isBefore(
                        prior.arrivedAt())) {
                    verified.put(o.versionKey(),receipt);
                }
            }
        }

        Map<SourceKey,Order> current=new HashMap<>();
        Map<SourceKey,String> receiptRef=new HashMap<>();
        Map<SourceKey,BusinessKey> immutableKeys=
            new HashMap<>();
        for (OrderReceipt version : verified.values()) {
            Order o=version.order();
            BusinessKey key=businessKey(o);
            BusinessKey priorKey=immutableKeys.putIfAbsent(
                o.sourceKey(),key);
            require(priorKey==null || priorKey.equals(key),
                "IMMUTABLE_ORDER_KEY_CHANGED");
            Order prior=current.get(o.sourceKey());
            if (prior==null || o.revision()>prior.revision()) {
                current.put(o.sourceKey(),o);
                receiptRef.put(o.sourceKey(),version.receiptId());
            }
        }
        return new CanonicalOrders(
            Map.copyOf(current),Map.copyOf(receiptRef),
            physical,verified.size(),
            physical-verified.size(),
            verified.size()-current.size(),
            rawAmount);
    }

    static CanonicalPayments canonicalizePayments(
        List<PaymentReceipt> input
    ) {
        Map<PaymentKey,Payment> current=new HashMap<>();
        Map<PaymentKey,String> refs=new HashMap<>();
        Set<String> receiptIds=new HashSet<>();
        for (PaymentReceipt r : input) {
            require(receiptIds.add(r.receiptId()),
                "PAYMENT_RECEIPT_ID_REUSED");
            Payment p=Objects.requireNonNull(r.payment());
            Payment prior=current.putIfAbsent(p.key(),p);
            require(prior==null || prior.equals(p),
                "PAYMENT_KEY_PAYLOAD_CONFLICT");
            if (prior==null) {
                refs.put(p.key(),r.receiptId());
            }
        }
        return new CanonicalPayments(
            Map.copyOf(current),Map.copyOf(refs),
            input.size(),input.size()-current.size());
    }

    static List<Order> sortedCurrent(
        Map<SourceKey,Order> current
    ) {
        List<Order> result=new ArrayList<>(current.values());
        result.sort(Comparator
            .comparing(Order::tenant)
            .thenComparing(Order::uid));
        return result;
    }

    static String receiptFor(
        CanonicalOrders c,Order o
    ) {
        String ref=c.currentReceiptRef().get(o.sourceKey());
        require(ref!=null,"MISSING_CURRENT_RECEIPT_REF");
        return ref;
    }

    static Evidence witness(
        String id,String rule,String type,
        String tenant,String uid,String receipt,
        String path,String primary,String related,
        String reason,String value
    ) {
        return new Evidence(
            id,rule,type,tenant,uid,receipt,path,
            primary,related,reason,value);
    }

    static RuleCard card(
        String rule,Quality outcome,
        Long numerator,Long denominator,Long metricMinutes,
        long failures,String unit,String scope,
        List<Evidence> allEvidence
    ) {
        List<String> refs=new ArrayList<>();
        for (Evidence e : allEvidence) {
            if (e.ruleId().equals(rule)) {
                refs.add(e.evidenceId());
            }
        }
        refs.sort(Comparator.naturalOrder());
        require(
            (outcome==Quality.PASS && failures==0)
            || (outcome==Quality.DATA_FAIL && failures>0),
            "QUALITY_AND_VIOLATION_COUNT_CONFLICT");
        return new RuleCard(
            rule,outcome,numerator,denominator,metricMinutes,
            failures,unit,scope,List.copyOf(refs));
    }

    // Part 8.4 builds evidence and report cards.
```

### 8.4. Part 3 — Building Evidence from Source Facts Before Computing Report Cards

```java
    static Report buildReport(
        Manifest manifest,
        List<OrderReceipt> rawOrders,
        Set<CustomerKey> customerRef,
        boolean referenceFinal,
        List<PaymentReceipt> rawPayments,
        boolean paymentFinal
    ) {
        require(manifest.finalised()
            && manifest.id().equals("MAN-R1"),
            "EXPECTED_MANIFEST_NOT_FINAL");
        require(referenceFinal,
            "REFERENCE_SNAPSHOT_NOT_FINAL");
        require(paymentFinal,
            "PAYMENT_SNAPSHOT_NOT_FINAL");

        CanonicalOrders canonical=
            canonicalizeOrders(rawOrders);
        CanonicalPayments payments=
            canonicalizePayments(rawPayments);
        List<Order> observed=
            sortedCurrent(canonical.current());
        Set<SourceKey> expected=manifest.expected();
        require(expected.size()==16,
            "GOLDEN_EXPECTED_SCOPE_CHANGED");

        List<SourceKey> missing=new ArrayList<>();
        for (SourceKey key : expected) {
            if (!canonical.current().containsKey(key)) {
                missing.add(key);
            }
        }
        missing.sort(Comparator
            .comparing(SourceKey::tenant)
            .thenComparing(SourceKey::uid));
        for (Order o : observed) {
            require(expected.contains(o.sourceKey()),
                "UNEXPECTED_SOURCE_ID_IN_CANONICAL");
        }

        List<Evidence> evidence=new ArrayList<>();
        for (SourceKey key : missing) {
            evidence.add(witness(
                "E01-"+key.uid(),"R01",
                "EXPECTED_NOT_OBSERVED",key.tenant(),key.uid(),
                null,null,
                "MAN-R1/expected/"+key.uid(),
                "ORD-S1/no-current-entity",
                "MISSING_EXPECTED_SOURCE_UID","ABSENT"));
        }

        int customerPresent=0,amountPositive=0;
        int referenceMatch=0;
        long currentAmount=0;
        Map<String,List<Order>> businessGroups=new TreeMap<>();
        Map<String,Order> latestByTenant=new HashMap<>();

        for (Order o : observed) {
            currentAmount+=o.amount();
            String rawRef=receiptFor(canonical,o);
            String canonicalRef="ORD-S1/"+
                o.tenant()+"/"+o.uid()+"/v"+o.revision();

            if (o.customerId()==null) {
                evidence.add(witness(
                    "E02-"+o.uid(),"R02","RECORD_FIELD",
                    o.tenant(),o.uid(),rawRef,"/customer_id",
                    canonicalRef,"raw/"+rawRef,
                    "REQUIRED_CUSTOMER_NULL","NULL"));
            } else {
                customerPresent++;
                if (customerRef.contains(new CustomerKey(
                        o.tenant(),o.customerId()))) {
                    referenceMatch++;
                } else {
                    evidence.add(witness(
                        "E04-"+o.uid(),"R04",
                        "REFERENCE_LOOKUP",
                        o.tenant(),o.uid(),rawRef,
                        "/customer_id",canonicalRef,
                        "CUST-S1/"+o.tenant()+"/"+o.customerId(),
                        "CUSTOMER_REFERENCE_UNMATCHED",
                        o.customerId()));
                }
            }

            if (o.amount()>0) {
                amountPositive++;
            } else {
                evidence.add(witness(
                    "E03-"+o.uid(),"R03","RECORD_FIELD",
                    o.tenant(),o.uid(),rawRef,"/amount",
                    canonicalRef,"raw/"+rawRef,
                    "AMOUNT_NOT_POSITIVE",
                    Long.toString(o.amount())));
            }

            BusinessKey key=businessKey(o);
            String scopedKey=key.tenant()+"/"+
                key.canonicalOrderNo();
            businessGroups.computeIfAbsent(
                scopedKey,ignored->new ArrayList<>()).add(o);

            Order latest=latestByTenant.get(o.tenant());
            if (latest==null || o.eventTime().isAfter(
                    latest.eventTime())) {
                latestByTenant.put(o.tenant(),o);
            }
        }

        int duplicateGroups=0,affected=0,extra=0;
        for (Map.Entry<String,List<Order>> group :
                businessGroups.entrySet()) {
            List<Order> members=group.getValue();
            if (members.size()<=1) continue;
            members.sort(Comparator.comparing(Order::uid));
            duplicateGroups++;
            affected+=members.size();
            extra+=members.size()-1;
            String ids=members.stream().map(Order::uid)
                .reduce((a,b)->a+","+b).orElse("");
            String receipts=members.stream()
                .map(o->receiptFor(canonical,o))
                .reduce((a,b)->a+","+b).orElse("");
            String scopedKey=group.getKey();
            evidence.add(witness(
                "E05-"+scopedKey.replace('/','-'),
                "R05","BUSINESS_KEY_GROUP",
                members.get(0).tenant(),ids,null,"/order_no",
                "ORD-S1/group/"+scopedKey,
                "raw-members:"+receipts,
                "SCOPED_BUSINESS_KEY_COLLISION",
                "members="+members.size()));
        }

        // Fixture contract: exactly one canonical capture
        // per observed PAID order. Never join by order_no.
        Map<SourceKey,Payment> paymentsByOrder=new HashMap<>();
        for (Payment p : payments.current().values()) {
            SourceKey key=new SourceKey(
                p.tenant(),p.orderUid());
            require(paymentsByOrder.putIfAbsent(key,p)==null,
                "MULTIPLE_CAPTURE_UNDER_SINGLE_CAPTURE_CONTRACT");
            Order order=canonical.current().get(key);
            require(order!=null && order.state()==State.PAID,
                "PAYMENT_ORPHAN_OR_NON_PAID_ORDER");
        }

        int paidN=0,capturePresent=0,paidMatched=0;
        long paidOrderAmount=0,capturedAmount=0;
        for (Order o : observed) {
            if (o.state()!=State.PAID) continue;
            paidN++;
            paidOrderAmount+=o.amount();
            Payment p=paymentsByOrder.get(o.sourceKey());
            if (p!=null) {
                capturePresent++;
                capturedAmount+=p.capturedAmount();
            }
            if (p!=null && o.amount()==p.capturedAmount()
                && "VND".equals(p.currency())) {
                paidMatched++;
            } else if (p!=null) {
                String paymentReceipt=
                    payments.firstReceiptRef().get(p.key());
                evidence.add(witness(
                    "E07-"+o.uid(),"R07",
                    "CROSS_SOURCE_COMPARISON",
                    o.tenant(),o.uid(),
                    receiptFor(canonical,o),"/amount",
                    "ORD-S1/"+o.tenant()+"/"+
                        o.uid()+"/v"+o.revision(),
                    "PAY-S1/"+paymentReceipt+
                        "/captured_amount",
                    "PAID_CAPTURE_AMOUNT_MISMATCH",
                    "order="+o.amount()+
                        ",capture="+p.capturedAmount()));
            } else {
                evidence.add(witness(
                    "E06-"+o.uid(),"R06",
                    "EXPECTED_PAYMENT_NOT_OBSERVED",
                    o.tenant(),o.uid(),
                    receiptFor(canonical,o),"/status",
                    "ORD-S1/"+o.uid(),
                    "PAY-S1/no-capture",
                    "PAID_CAPTURE_MISSING","ABSENT"));
            }
        }

        Order latestX=latestByTenant.get("X");
        Order latestY=latestByTenant.get("Y");
        require(latestX!=null && latestY!=null,
            "FRESHNESS_SOURCE_MISSING");
        long ageX=Duration.between(
            latestX.eventTime(),AS_OF).toMinutes();
        long ageY=Duration.between(
            latestY.eventTime(),AS_OF).toMinutes();
        if (ageX>FRESHNESS_MAX.toMinutes()) {
            evidence.add(witness(
                "E08-X","R08","SOURCE_METRIC",
                "X",latestX.uid(),
                receiptFor(canonical,latestX),"/event_ts",
                "ORD-S1/latest-visible/X",
                "as_of="+AS_OF,
                "FRESHNESS_SLA_BREACH","age_minutes="+ageX));
        }
        if (ageY>FRESHNESS_MAX.toMinutes()) {
            evidence.add(witness(
                "E09-Y","R09","SOURCE_METRIC",
                "Y",latestY.uid(),
                receiptFor(canonical,latestY),"/event_ts",
                "ORD-S1/latest-visible/Y",
                "as_of="+AS_OF,
                "FRESHNESS_SLA_BREACH","age_minutes="+ageY));
        }
        evidence.sort(Comparator.comparing(Evidence::evidenceId));

        Measures m=new Measures(
            expected.size(),observed.size(),
            canonical.physicalN(),canonical.versionN(),
            canonical.retryN(),canonical.supersededN(),
            customerPresent,amountPositive,referenceMatch,
            businessGroups.size(),duplicateGroups,affected,extra,
            paidN,capturePresent,paidMatched,
            payments.physicalN(),payments.current().size(),
            payments.retryN(),
            currentAmount,canonical.rawAmount(),
            paidOrderAmount,capturedAmount,ageX,ageY);

        List<RuleCard> cards=new ArrayList<>();
        cards.add(card("R01",
            m.expectedN()==m.currentN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.currentN(),(long)m.expectedN(),null,
            m.expectedN()-m.currentN(),"expected_source_uid",
            "FULL_EXPECTED_SOURCE",evidence));
        cards.add(card("R02",
            m.customerPresentN()==m.currentN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.customerPresentN(),(long)m.currentN(),null,
            m.currentN()-m.customerPresentN(),
            "current_order","OBSERVED_CURRENT",evidence));
        cards.add(card("R03",
            m.amountPositiveN()==m.currentN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.amountPositiveN(),(long)m.currentN(),null,
            m.currentN()-m.amountPositiveN(),
            "current_order","OBSERVED_CURRENT",evidence));
        cards.add(card("R04",
            m.referenceMatchN()==m.customerPresentN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.referenceMatchN(),
            (long)m.customerPresentN(),null,
            m.customerPresentN()-m.referenceMatchN(),
            "non_null_customer","OBSERVED_CURRENT",evidence));
        cards.add(card("R05",
            m.duplicateGroupsN()==0
                ? Quality.PASS:Quality.DATA_FAIL,
            null,null,null,m.duplicateGroupsN(),
            "duplicate_key_group",
            "SCOPED_CURRENT_BUSINESS_KEYS",evidence));
        cards.add(card("R06",
            m.paidCapturePresentN()==m.paidOrderN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.paidCapturePresentN(),
            (long)m.paidOrderN(),null,
            m.paidOrderN()-m.paidCapturePresentN(),
            "paid_order","OBSERVED_CURRENT_PAID",evidence));
        cards.add(card("R07",
            m.paidAmountMatchN()==m.paidOrderN()
                ? Quality.PASS:Quality.DATA_FAIL,
            (long)m.paidAmountMatchN(),
            (long)m.paidOrderN(),null,
            m.paidOrderN()-m.paidAmountMatchN(),
            "paid_order","OBSERVED_CURRENT_PAID",evidence));
        cards.add(card("R08",
            ageX<=FRESHNESS_MAX.toMinutes()
                ? Quality.PASS:Quality.DATA_FAIL,
            null,null,ageX,
            ageX>FRESHNESS_MAX.toMinutes()?1:0,
            "source_sla_breach","TENANT_X_VISIBLE",evidence));
        cards.add(card("R09",
            ageY<=FRESHNESS_MAX.toMinutes()
                ? Quality.PASS:Quality.DATA_FAIL,
            null,null,ageY,
            ageY>FRESHNESS_MAX.toMinutes()?1:0,
            "source_sla_breach","TENANT_Y_VISIBLE",evidence));
        cards.add(card("R10",Quality.PASS,
            (long)m.versionN(),(long)m.versionN(),null,0,
            "source_event_version",
            "VERIFIED_ORDER_RECEIPTS",evidence));
        cards.add(card("R11",Quality.PASS,
            (long)m.canonicalPaymentN(),
            (long)m.canonicalPaymentN(),null,0,
            "payment_capture",
            "VERIFIED_PAYMENT_RECEIPTS",evidence));

        boolean allPass=m.expectedN()==m.currentN()
            && cards.stream().allMatch(
                c->c.quality()==Quality.PASS);
        return new Report(
            "RPT-R1",m,List.copyOf(cards),
            List.copyOf(evidence),
            allPass?"RELEASE":"HOLD");
    }

    // Part 8.5 checks the golden result and evidence integrity.
```

### 8.5. Part 4 — Verifying Raw Locators, Golden Oracle, JSON, and Negative Tests

```java
    static void validateEvidence(
        Report report,Manifest manifest,
        List<OrderReceipt> rawOrders,
        Set<CustomerKey> customerRef,
        List<PaymentReceipt> paymentRaw
    ) {
        CanonicalOrders current=
            canonicalizeOrders(rawOrders);
        CanonicalPayments payments=
            canonicalizePayments(paymentRaw);
        Map<String,OrderReceipt> rawById=new HashMap<>();
        for (OrderReceipt r : rawOrders) {
            require(rawById.putIfAbsent(
                r.receiptId(),r)==null,
                "DUPLICATE_RAW_RECEIPT_ID");
        }
        Set<String> evidenceIds=new HashSet<>();
        for (Evidence e : report.evidence()) {
            require(evidenceIds.add(e.evidenceId()),
                "DUPLICATE_EVIDENCE_ID");
            SourceKey source=new SourceKey(
                e.tenant(),e.sourceUid());

            if (e.type().equals("EXPECTED_NOT_OBSERVED")) {
                require(manifest.expected().contains(source)
                    && !current.current().containsKey(source),
                    "EVIDENCE_MISSING_ID_NOT_PROVEN");
                require(e.rawReceiptId()==null
                    && e.fieldPath()==null,
                    "MISSING_ID_MUST_NOT_INVENT_RAW_PATH");
                continue;
            }

            if (e.type().equals("BUSINESS_KEY_GROUP")) {
                require(e.ruleId().equals("R05"),
                    "GROUP_WRONG_RULE");
                String[] memberUids=e.sourceUid().split(",");
                require(memberUids.length>=2,
                    "GROUP_MUST_HAVE_TWO_MEMBERS");
                BusinessKey common=null;
                List<String> linkedReceipts=new ArrayList<>();
                for (String uid : memberUids) {
                    SourceKey k=new SourceKey(e.tenant(),uid);
                    Order order=current.current().get(k);
                    require(order!=null,
                        "GROUP_MEMBER_UNRESOLVED");
                    BusinessKey key=businessKey(order);
                    require(common==null || common.equals(key),
                        "GROUP_MEMBERS_NOT_SAME_KEY");
                    common=key;
                    linkedReceipts.add(
                        current.currentReceiptRef().get(k));
                }
                require(
                    e.primaryRef().equals(
                        "ORD-S1/group/"+common.tenant()+"/"+
                        common.canonicalOrderNo()),
                    "GROUP_KEY_LOCATOR_MISMATCH");
                require(
                    e.secondaryRef().equals(
                        "raw-members:"+
                        String.join(",",linkedReceipts)),
                    "GROUP_RAW_MEMBER_REFS_MISMATCH");
                continue;
            }

            Order sourceOrder=current.current().get(source);
            require(sourceOrder!=null,
                "EVIDENCE_SOURCE_UID_NOT_IN_CURRENT");
            OrderReceipt raw=rawById.get(e.rawReceiptId());
            require(raw!=null,
                "EVIDENCE_RAW_RECEIPT_NOT_FOUND");
            require(raw.order().equals(sourceOrder),
                "EVIDENCE_RAW_UID_OR_REVISION_MISMATCH");
            require(current.currentReceiptRef().get(source)
                    .equals(e.rawReceiptId()),
                "EVIDENCE_NOT_CANONICAL_RECEIPT");

            switch (e.ruleId()) {
                case "R02" -> {
                    require(e.fieldPath().equals("/customer_id")
                        && sourceOrder.customerId()==null,
                        "CUSTOMER_EVIDENCE_FIELD_MISMATCH");
                }
                case "R03" -> {
                    require(e.fieldPath().equals("/amount")
                        && sourceOrder.amount()<=0
                        && e.observedValue().equals(
                            Long.toString(sourceOrder.amount())),
                        "AMOUNT_EVIDENCE_VALUE_MISMATCH");
                }
                case "R04" -> {
                    require(
                        e.fieldPath().equals("/customer_id")
                        && sourceOrder.customerId()!=null
                        && !customerRef.contains(new CustomerKey(
                            e.tenant(),sourceOrder.customerId())),
                        "REFERENCE_EVIDENCE_NOT_UNMATCHED");
                }
                case "R07" -> {
                    require(e.fieldPath().equals("/amount")
                        && sourceOrder.state()==State.PAID,
                        "PAYMENT_ORDER_LINK_WRONG");
                    Payment found=null;
                    String foundReceipt=null;
                    for (Payment p : payments.current().values()) {
                        if (p.tenant().equals(e.tenant())
                            && p.orderUid().equals(e.sourceUid())) {
                            found=p;
                            foundReceipt=
                                payments.firstReceiptRef()
                                    .get(p.key());
                        }
                    }
                    require(found!=null
                        && found.capturedAmount()
                            !=sourceOrder.amount(),
                        "PAYMENT_EVIDENCE_NO_DIFFERENCE");
                    require(e.secondaryRef().equals(
                        "PAY-S1/"+foundReceipt+
                            "/captured_amount"),
                        "PAYMENT_SECONDARY_REF_MISMATCH");
                }
                case "R08","R09" -> {
                    require(e.fieldPath().equals("/event_ts"),
                        "FRESHNESS_PATH_WRONG");
                    long age=Duration.between(
                        sourceOrder.eventTime(),AS_OF).toMinutes();
                    require(age>FRESHNESS_MAX.toMinutes(),
                        "FRESHNESS_WITNESS_NOT_STALE");
                }
                default -> throw new IllegalStateException(
                    "EVIDENCE_RULE_UNEXPECTED: "+e.ruleId());
            }
        }
        for (RuleCard card : report.cards()) {
            List<String> actual=new ArrayList<>();
            for (Evidence e : report.evidence()) {
                if (e.ruleId().equals(card.ruleId())) {
                    actual.add(e.evidenceId());
                }
            }
            actual.sort(Comparator.naturalOrder());
            require(actual.equals(card.evidenceIds()),
                "CARD_TO_EVIDENCE_MANIFEST_MISMATCH");
            if (card.quality()==Quality.DATA_FAIL) {
                require(!actual.isEmpty(),
                    "DATA_FAIL_WITHOUT_VERIFIED_EVIDENCE");
            } else {
                require(card.confirmedViolationN()==0
                        && actual.isEmpty(),
                    "PASS_WITH_VIOLATION_EVIDENCE");
            }
        }
    }

    static void goldenOracle(
        Report report,Manifest manifest,
        List<OrderReceipt> raw,
        Set<CustomerKey> customerRef,
        List<PaymentReceipt> payments
    ) {
        Measures m=report.measures();
        require(m.expectedN()==16
            && m.currentN()==14,
            "SOURCE_MANIFEST_16_CURRENT_14");
        require(m.orderPhysicalN()==17
            && m.versionN()==15
            && m.orderRetryN()==2
            && m.supersededN()==1,
            "ORDER_CANONICALIZATION_COUNTS");
        require(m.customerPresentN()==13
            && m.amountPositiveN()==13
            && m.referenceMatchN()==12,
            "CDE_NUMERATORS");
        require(m.distinctBusinessKeysN()==13
            && m.duplicateGroupsN()==1
            && m.affectedN()==2
            && m.extraN()==1,
            "BUSINESS_KEY_MEASURES");
        require(m.paidOrderN()==6
            && m.paidCapturePresentN()==6
            && m.paidAmountMatchN()==5
            && m.paymentPhysicalN()==7
            && m.canonicalPaymentN()==6
            && m.paymentRetryN()==1,
            "PAYMENT_METRICS");
        require(m.currentAmount()==2670
            && m.rawAmount()==3270
            && m.paidOrderAmount()==1240
            && m.capturedAmount()==1230,
            "MONEY_TOTALS_AND_DELTA");
        require(m.freshnessXminutes()==12
            && m.freshnessYminutes()==45,
            "SOURCE_FRESHNESS_AGES");
        require(report.cards().size()==11
            && report.evidence().size()==8,
            "REPORT_CARD_AND_EVIDENCE_TOTALS");
        require(report.publicationDecision().equals("HOLD"),
            "GATE_MUST_HOLD");

        List<String> expectedEvidence=List.of(
            "E01-Y07","E01-Y08","E02-X06","E03-Y03",
            "E04-Y05","E05-X-ORD-003","E07-Y05","E09-Y");
        List<String> actualEvidence=report.evidence().stream()
            .map(Evidence::evidenceId).toList();
        require(actualEvidence.equals(expectedEvidence),
            "EXACT_EVIDENCE_IDS_AND_ORDER");
        Map<String,Quality> expectedOutcomes=Map.ofEntries(
            Map.entry("R01",Quality.DATA_FAIL),
            Map.entry("R02",Quality.DATA_FAIL),
            Map.entry("R03",Quality.DATA_FAIL),
            Map.entry("R04",Quality.DATA_FAIL),
            Map.entry("R05",Quality.DATA_FAIL),
            Map.entry("R06",Quality.PASS),
            Map.entry("R07",Quality.DATA_FAIL),
            Map.entry("R08",Quality.PASS),
            Map.entry("R09",Quality.DATA_FAIL),
            Map.entry("R10",Quality.PASS),
            Map.entry("R11",Quality.PASS));
        int passed=0,failed=0;
        for (RuleCard c : report.cards()) {
            require(c.quality()==expectedOutcomes.get(c.ruleId()),
                "WRONG_RULE_OUTCOME: "+c.ruleId());
            if (c.quality()==Quality.PASS) passed++;
            else failed++;
        }
        require(passed==4 && failed==7,
            "FOUR_PASS_SEVEN_DATA_FAIL");
        validateEvidence(
            report,manifest,raw,customerRef,payments);
    }

    static String q(String value) {
        if (value==null) return "null";
        StringBuilder result=new StringBuilder("\"");
        for (int i=0;i<value.length();i++) {
            char c=value.charAt(i);
            switch (c) {
                case '"' -> result.append("\\\"");
                case '\\' -> result.append("\\\\");
                case '\n' -> result.append("\\n");
                case '\r' -> result.append("\\r");
                case '\t' -> result.append("\\t");
                default -> {
                    if (c<0x20) {
                        result.append(String.format(
                            Locale.ROOT,"\\u%04x",(int)c));
                    } else result.append(c);
                }
            }
        }
        return result.append('"').toString();
    }

    static String nullableLong(Long number) {
        return number==null?"null":number.toString();
    }

    static String reportJson(Report report) {
        Measures m=report.measures();
        StringBuilder json=new StringBuilder();
        json.append("{\"report_id\":")
            .append(q(report.reportId()))
            .append(",\"manifest_id\":\"MAN-R1\"")
            .append(",\"source_snapshot_id\":\"ORD-S1\"")
            .append(",\"reference_snapshot_id\":\"CUST-S1\"")
            .append(",\"payment_snapshot_id\":\"PAY-S1\"")
            .append(",\"as_of\":").append(q(AS_OF.toString()))
            .append(",\"expected_source_n\":")
            .append(m.expectedN())
            .append(",\"observed_current_n\":")
            .append(m.currentN())
            .append(",\"payment_delta\":")
            .append(m.paidOrderAmount()-m.capturedAmount())
            .append(",\"publication_decision\":")
            .append(q(report.publicationDecision()))
            .append(",\"rule_cards\":[");
        for (int i=0;i<report.cards().size();i++) {
            RuleCard c=report.cards().get(i);
            if (i>0) json.append(',');
            json.append("{\"rule_id\":")
                .append(q(c.ruleId()))
                .append(",\"quality\":")
                .append(q(c.quality().name()))
                .append(",\"numerator\":")
                .append(nullableLong(c.numerator()))
                .append(",\"denominator\":")
                .append(nullableLong(c.denominator()))
                .append(",\"metric_minutes\":")
                .append(nullableLong(c.metricMinutes()))
                .append(",\"confirmed_violation_n\":")
                .append(c.confirmedViolationN())
                .append(",\"violation_unit\":")
                .append(q(c.violationUnit()))
                .append(",\"scope\":")
                .append(q(c.scope()))
                .append(",\"evidence_ids\":[");
            for (int j=0;j<c.evidenceIds().size();j++) {
                if (j>0) json.append(',');
                json.append(q(c.evidenceIds().get(j)));
            }
            json.append("]}");
        }
        json.append("],\"evidence_manifest\":[");
        for (int i=0;i<report.evidence().size();i++) {
            Evidence e=report.evidence().get(i);
            if (i>0) json.append(',');
            json.append("{\"evidence_id\":")
                .append(q(e.evidenceId()))
                .append(",\"rule_id\":").append(q(e.ruleId()))
                .append(",\"type\":").append(q(e.type()))
                .append(",\"tenant\":").append(q(e.tenant()))
                .append(",\"source_uid\":")
                .append(q(e.sourceUid()))
                .append(",\"raw_receipt_id\":")
                .append(q(e.rawReceiptId()))
                .append(",\"field_path\":")
                .append(q(e.fieldPath()))
                .append(",\"primary_ref\":")
                .append(q(e.primaryRef()))
                .append(",\"secondary_ref\":")
                .append(q(e.secondaryRef()))
                .append(",\"reason_code\":")
                .append(q(e.reasonCode()))
                .append(",\"observed_value\":")
                .append(q(e.observedValue()))
                .append('}');
        }
        return json.append("]}").toString();
    }

    static void negativeTests(
        Report good,Manifest m,
        List<OrderReceipt> orders,
        Set<CustomerKey> reference,
        List<PaymentReceipt> payments
    ) {
        // 1) Same UID/version, different amount is NOT a retry.
        List<OrderReceipt> corrupt=new ArrayList<>(orders);
        corrupt.add(raw("r18",order(
            "X","X02",1,"ORD-002","C02",
            999,State.PAID,"09:05"),240));
        boolean caught=false;
        try {
            canonicalizeOrders(corrupt);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().equals(
                "SAME_VERSION_PAYLOAD_CONFLICT");
        }
        require(caught,"PAYLOAD_CONFLICT_NOT_REJECTED");

        // 2) A revision must not mutate the immutable key.
        corrupt=new ArrayList<>(orders);
        corrupt.add(raw("r19",order(
            "X","X05",3,"ORD-999","C05",
            90,State.NEW,"09:15"),240));
        caught=false;
        try {
            canonicalizeOrders(corrupt);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().equals(
                "IMMUTABLE_ORDER_KEY_CHANGED");
        }
        require(caught,"REKEY_WITHOUT_AUTHORITY_ACCEPTED");

        // 3) Same payment key but a different capture amount.
        List<PaymentReceipt> badPayments=
            new ArrayList<>(payments);
        badPayments.add(new PaymentReceipt(
            "p-r08",payment("Y","Y05","G-Y105",999)));
        caught=false;
        try {
            canonicalizePayments(badPayments);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().equals(
                "PAYMENT_KEY_PAYLOAD_CONFLICT");
        }
        require(caught,"PAYMENT_CONFLICT_NOT_REJECTED");

        // 4) Missing authoritative manifest cannot release.
        caught=false;
        try {
            buildReport(new Manifest(
                "MAN-R1",false,m.expected()),
                orders,reference,true,payments,true);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().equals(
                "EXPECTED_MANIFEST_NOT_FINAL");
        }
        require(caught,"UNFINAL_MANIFEST_ACCEPTED");

        // 5) A tampered raw locator must fail trace validation.
        List<Evidence> badEvidence=
            new ArrayList<>(good.evidence());
        for (int i=0;i<badEvidence.size();i++) {
            Evidence e=badEvidence.get(i);
            if (e.evidenceId().equals("E03-Y03")) {
                badEvidence.set(i,new Evidence(
                    e.evidenceId(),e.ruleId(),e.type(),
                    e.tenant(),e.sourceUid(),
                    "r13", // points to Y04, not Y03
                    e.fieldPath(),e.primaryRef(),e.secondaryRef(),
                    e.reasonCode(),e.observedValue()));
            }
        }
        Report tampered=new Report(
            good.reportId(),good.measures(),
            good.cards(),List.copyOf(badEvidence),
            good.publicationDecision());
        caught=false;
        try {
            validateEvidence(
                tampered,m,orders,reference,payments);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().equals(
                "EVIDENCE_RAW_UID_OR_REVISION_MISMATCH");
        }
        require(caught,"TAMPERED_EVIDENCE_NOT_REJECTED");
    }

    public static void main(String[] args) {
        Manifest manifest=manifest();
        List<OrderReceipt> orders=ordersFixture();
        List<PaymentReceipt> payments=paymentsFixture();
        Set<CustomerKey> reference=customerReference();
        Report report=buildReport(
            manifest,orders,reference,true,payments,true);
        goldenOracle(
            report,manifest,orders,reference,payments);
        negativeTests(
            report,manifest,orders,reference,payments);
        System.out.println(
            "REPORT=RPT-R1 expected=16 current=14"+
            " physical=17 versions=15 retries=2 superseded=1");
        System.out.println(
            "QUALITY cards=11 PASS=4 DATA_FAIL=7 evidence=8");
        System.out.println(
            "WITNESS Y07,Y08 X06 Y03 Y05 X03,X04 Y05 Y");
        System.out.println(
            "PAYMENT paid=1240 captured=1230 delta=10");
        System.out.println(
            "FRESHNESS X=12m PASS Y=45m FAIL");
        System.out.println("PUBLICATION=HOLD");
        System.out.println(
            "PASS: golden counts, witnesses, provenance,"+
            " negative conflict/tamper tests");
        System.out.println(reportJson(report));
    }
}
```

### 8.6. Running Java 17 and Reading the Output

Combine **the four Java sections `8.2–8.5`** into one single source file `TraceableDqReportDemo.java`, then execute it in a JDK 17 environment:

```text
javac TraceableDqReportDemo.java
java TraceableDqReportDemo
```

Expected summary lines (derived from the fixture and assertions, **not yet a certified execution result**):

```text
REPORT=RPT-R1 expected=16 current=14 physical=17 versions=15 retries=2 superseded=1
QUALITY cards=11 PASS=4 DATA_FAIL=7 evidence=8
WITNESS Y07,Y08 X06 Y03 Y05 X03,X04 Y05 Y
PAYMENT paid=1240 captured=1230 delta=10
FRESHNESS X=12m PASS Y=45m FAIL
PUBLICATION=HOLD
PASS: golden counts, witnesses, provenance, negative conflict/tamper tests
```

Afterwards `reportJson` prints **one JSON object** containing the report scope, cards, and evidence manifest. The demo does not write files to disk or compute real checksums; a production report must use a **canonical serializer, access controls, transactional commits, digests, and signatures** per workflow `10`.

### 8.7. Limitations to Keep in Mind for Production

| Demo | What Production Must Add |
|---|---|
| In-JVM `HashMap` | Durable event state, global key claims, and atomic source revision fences. |
| Fixed fixture data | Kafka/CDC identities, offsets, transactional commit visibility, expected source manifests. |
| Integer revision | Authoritative source LSN/version, tombstones/retractions, and time-travel snapshots. |
| Reference/payment finality as Booleans | Independent finality evidence, effective-time joins, retry/timeout error states. |
| Single capture per payment order | Partial captures, fees, refunds, FX/currency minor units, and net settlements. |
| Synthetic VND `long` integer money | Explicit unit/overflow policy, decimal arithmetic where required by the domain. |
| Hand-built JSON in JDK | Production schema validation, tested canonical JSON serializer, signing pipeline. |
| Evidence stored as synthetic IDs | Restricted immutable blob refs, payload digests, lineage, and retention policy. |
| Results without attempt logs | Expected evaluation registry, success/failure attempts, independent watchdog. |
| In-memory report | Versioned durable report transaction, outbox, approvals, access audit. |

Do not confuse a **test fixture PASS** with production proof that rules/semantics hold for all real-world cases. The goal of the demo is to make it **easy to trace a conclusion's path** from metrics to exact raw receipt/snapshot and business owner.

## 9. Building Reports for Managers, Data Stewards, and Machines

### 9.1. A Report Needs Both an Executive View and a Verifiable View

Managers typically need to know **whether we can release and what the potential loss is**; data stewards need **the exact UID/field and authority to remediate**; DQ engineers need **rule version, commit, lineage, and reproducibility**. Therefore a single report offers multiple **views** backed by one **source of truth**.

A recommended structure:

1. **Report header:** product, window, as-of, source/reference/payment snapshots, rule catalog, report format version, and status.
2. **Executive summary:** release decision, counts of passed/failed/unknown cards, P0 risks, and accountable parties.
3. **Source/assessment coverage:** expected/current/assessed counts and missing IDs, without conflating physical receipts.
4. **Dimension scorecard:** completeness, validity, uniqueness, consistency/reference, accuracy-supported reconciliation, and timeliness.
5. **Top findings:** business impacts, source IDs (masked as needed), counts, and evidence links.
6. **Technical annex:** formulas, denominators, signed manifests, source snapshots, query/run IDs, and warnings.
7. **Actions:** incident/correction owners, due dates, re-evaluation dependencies, and consumer notifications.
8. **History:** previous report revision, differences, approvals/waivers, and audit events.

**Never publish just a "92% quality" donut chart** when a capture mismatch is P0 and the source is still missing Y07/Y08. Dimensions carry vastly different impacts; arbitrarily averaging percentages into a single composite score hides what matters most.

### 9.2. Executive Summary of RPT-R1

**Report RPT-R1 — Synthetic order data, 09:00–10:00 UTC, as-of 10:10**

| Executive Field | Details |
|---|---|
| **Publication decision** | **HOLD** — do not release data product under critical policy. |
| Manifest/source | MAN-R1 final; ORD-S1 current 14 / expected 16. |
| Assessment | **11/11 report cards executed/committed**; 4 PASS in scope and 7 DATA_FAIL. |
| Critical proven data problems | Y07/Y08 missing, X06 customer NULL, Y03 amount 0, Y05 customer C99 absent, X03/X04 duplicate key, Y05 capture diff 10. |
| Timeliness | Tenant X age 12m PASS; tenant Y age 45m FAIL. |
| Evidence | **8 typed violation objects** with source/manifest/related locators. |
| Immediate action | Lock source/tenant snapshots, open data incidents, triage, HOLD finance/consumer release, track correction. |
| Why not release despite R06 PASS | R06 proves capture presence only for the 6 observed PAID orders; two missing expected source UIDs have unknown states. |

An executive report should explain that `7 DATA_FAIL cards` does **not** mean "7 corrupted records": R01 has 2 unarrived source IDs, R05 is one group containing 2 members, and R09 is one source SLA breach.

### 9.3. Dimension Scorecard Without Fabricating Accuracy

| Dimension | Metric/Coverage | Evidence | Verdict |
|---|---|---|---|
| **Completeness (source)** | 14/16=87.5%. | MAN-R1 Y07,Y08 absent in ORD-S1. | FAIL. |
| **Completeness (field)** | 13/14≈92.86%. | X06 customer_id NULL. | FAIL. |
| **Completeness (payment presence)** | 6/6 observed PAID. | Six approved source UID→capture links. | PASS within observed scope. |
| **Validity** | 13/14 positive amount. | Y03 amount 0, source r12. | FAIL. |
| **Uniqueness** | 13 scoped business keys, 1 duplicate group. | X03/X04 same X/ORD-003. | FAIL. |
| **Consistency/reference** | 12/13 customer IDs match. | Y05 C99 absent from CUST-S1. | FAIL. |
| **Consistency/payments** | 5/6 PAID amounts match. | Y05 330 vs 320. | FAIL. |
| **Accuracy** | Insufficient business truth source to decide which amount is right. | Mismatch aids investigation, does not yet prove which side is wrong. | **NOT_PROVEN_AS_SEPARATE_ACCURACY_CLAIM**. |
| **Timeliness** | X 12m, Y 45m, max 30m. | X08/Y06 event_time + as-of. | X PASS, Y FAIL. |

**Accuracy cannot be substituted with validity.** Y05 order amount 330 and captured 320 is a **proven disagreement**, but deciding whether to fix the order or the capture requires finance/source authority, settlement state, and fees/refunds/currency contracts. The report should not present "83.33% accuracy" when 5/6 is actually an **agreement rate** between two sources whose ground truth has not yet been established.

### 9.4. Drilling Down from R07 Along the Traceability Path

A detail screen for R07 should include:

```text
REPORT:    RPT-R1
EVALUATION RPT-R1/R07/PAY-S1/ORD-S1
OUTCOME:   DATA_FAIL
METRIC:    5/6 observed PAID amount matches (83.33%)
TARGET:    100%, zero tolerance
WITNESS:   E07-Y05

source_order:
  tenant:        Y
  source_uid:    Y05
  revision:      1
  raw_receipt:   r14
  field:         /amount
  value:         330
  snapshot:      ORD-S1

payment_capture:
  provider_id:   G-Y105
  payment_uid:   P-Y05
  raw_receipt:   p-r06
  field:         /captured_amount
  value:         320
  snapshot:      PAY-S1

comparison:
  currency:      VND (synthetic)
  difference:    +10
  assumption:    one full capture per PAID order
  reference:     approved order and settlement source snapshots

resolution:
  owner:         finance/payments + order domain
  action:        investigate source-of-truth and correct
  publication:   HOLD
```

**If the report only states `source_uid=Y05` and `diff 10`, you cannot tell where 320 came from.** It must identify the capture identity/source snapshot/receipt, rule version, and comparison assumptions. In production, raw values may be hidden behind a restricted evidence ref.

### 9.5. R01 Drilldown — Evidence of a "Nonexistent Record"

```text
rule_id=R01
source_expected_count=16
source_observed_current_count=14
confirmed_missing_expected_uids=[Y07,Y08]
source_manifest=MAN-R1 FINAL
observed_snapshot=ORD-S1 FINAL
evidence_ids=[E01-Y07,E01-Y08]
field_path=NULL (not applicable: there is no raw event)
raw_receipt_ref=NULL (not an observed record)
reason=MISSING_EXPECTED_SOURCE_UID
```

Do not assign `/customer_id` or `amount=NULL` to Y07/Y08. If a report synthesizes phantom records to "show full data," it turns **source completeness** into **field completeness** without evidence. When a source record is missing, the absence must be tied to the manifest entry and evidence that the current snapshot was completely scanned.

### 9.6. R05 Uniqueness Report Card: A Group Is Not a Single Record

```text
business_key = (tenant X, canonical order number ORD-003)
source_uid_members = [X03,X04]
member_receipts = [r03,r04]
member_count = 2
extra_occurrences = 1
affected_current_orders = 2
duplicate_group_count = 1
resolution_state = REVIEW_PENDING
```

Do not automatically pick X04 because amount 210 is larger than X03 amount 180. Do not delete X03 to make the group disappear: inspect source-of-truth/approvals and downstream payment links. A report with good evidence also makes clear **who holds the authority to decide the fix**.

### 9.7. All Publication Formats Must Represent One Truth

| Output | Audience | What Must Not Be Lost |
|---|---|---|
| Dashboard | Operation managers | Report ID, release decision, actual/target, scope, last updated. |
| CSV/Excel extract | Data stewards | Typed fields, exact numerator/denominator, reason codes, evidence ID, unit. |
| JSON API | Automated consumers | Stable schema, typed outcome, machine-readable evidence manifest. |
| Incident ticket | On-call/owners | Specific affected source UIDs, root-cause hypothesis, source snapshots, next action. |
| Audit package | Auditors/reviewers | Immutable manifests, source/ref/attempt provenance, digests, approvals, version history. |

Do not assume a CSV/Excel export is independent evidence: if it pulls from a rounded `quality_scores` table that drops missing IDs, the audit trail is still broken. All views must derive from the same signed/versioned report facts.

### 9.8. Decision Status Must Be Clear About Timing

Example:

```text
2026-12-09 10:10  report RPT-R1 input as_of
2026-12-09 10:12  all eleven rule evaluations committed
2026-12-09 10:13  evidence integrity gate verified
2026-12-09 10:14  publication decision HOLD
2026-12-09 10:15  incident owners notified
later                 correction/backfill on new snapshot
```

The `10:12/10:13/10:14/10:15` milestones in this example are a **synthetic timeline for illustration**, not actual timestamps measured from tool execution. In production, record actual event/attempt/commit/decision timestamps—never fabricate clean-looking times.

## 10. Preserving Evidence, Safe Publication, and Comparing Report Revisions

### 10.1. Ordered Report Commit Workflow

```mermaid
flowchart TD
    A["Expected run registry"]
    B["Check finality of inputs"]
    C["Execute + commit rule outcomes"]
    D["Write typed evidence blobs/refs"]
    E["Validate evidence locators and conservation"]
    F["Build deterministic report manifest"]
    G["Compute digests and sign approved envelope"]
    H["Commit report state + decision + outbox"]
    I["Publish dashboard/API/audit references"]
    J["HOLD, not a signed release report"]
    A --> B --> C --> D --> E
    E -->|"PASS"| F --> G --> H --> I
    B -->|"missing source/ref"| J
    C -->|"infra failure"| J
    E -->|"integrity mismatch"| J
```

**HOLD reports can still be saved and sent to the responsible owners.** The phrase "not a signed release report" means it does not qualify for a **data release certification signature**, not that an integrity seal cannot be placed on an **incident report**. Separate **artifact integrity signature** from **business release approval**.

### 10.2. Two Forms of Immutability

1. **Input immutability:** source/reference/payment snapshots are explicitly versioned and never blindly overwritten; replaying the same inputs yields the same logical result.
2. **Report/evidence immutability:** historical report R1 must not have its numbers edited after a source backfill; instead, create report revision R2 and **link supersedes/corrects**.

Traceability cannot be guaranteed by a `report_id` pointing into a current table that is continuously mutated by CDC. Auditing R1 requires an as-of/time-travel snapshot or retained raw evidence/ref digests for the required retention period.

### 10.3. Report Versioning and the "Never Overwrite History" Principle

Example after remediation:

```text
RPT-R1:
  as_of=10:10, source_snapshot=ORD-S1
  missing=[Y07,Y08]
  Y05 capture diff=10
  publication=HOLD

RPT-R2:
  as_of=11:00, source_snapshot=ORD-S2
  expected manifest=MAN-R1 (same business window)
  Y07/Y08 backfilled with verified source commits
  payment Y05 corrected through authorized settlement
  new metrics/evidence computed on ORD-S2/PAY-S2
  historical RPT-R1 remains immutable
```

Do not declare RPT-R2 **RELEASE** merely because these two issues were fixed; RPT-R2 must still check X06 NULL, Y03 amount 0, X03/X04 duplicate key, and Y source freshness under the new as-of/contract. A single change can shift other metrics, so all affected rules must be re-evaluated.

### 10.4. Three-Level Report Diff

| Diff Level | What Must Be Compared | Example |
|---|---|---|
| **Input diff** | Source/ref/payment snapshots, expected manifest, schema/normalization/rule versions. | ORD-S1→ORD-S2, PAY-S1→PAY-S2. |
| **Metric diff** | Numerator/denominator, actual measured values, unknown/coverage. | Source coverage 14/16→16/16 when Y07/Y08 genuinely arrive. |
| **Evidence diff** | Added/resolved/new witnesses, source commit/approval lineage. | E01-Y07/Y08 marked resolved without being erased from R1 history. |

If you only check `source_coverage_rate` and see it rose, you do not know whether **missing sources were backfilled** or **the manifest lowered its expected count**. Every input field and reason must be compared. Reaching "100%" by shrinking expected from 16→14 does not mean the same thing as observed growing from 14→16.

### 10.5. Hashing, Signatures, and Tamper Resistance

Recommended integrity workflow:

1. Write raw source payloads to immutable/restricted storage, recording content digests and source commit pointers.
2. Canonicalize per the approved source schema/encoding version.
3. Persist evidence objects with deterministic IDs; each object holds a digest of its canonical bytes.
4. Build an ordered evidence manifest (sorted by evidence ID) containing all evidence IDs/digests, counts, and source scope.
5. Compute the report digest from canonical report bytes **excluding the signature being created**.
6. Sign an envelope containing `report_digest,manifest_digest,scope,as_of,signer_id,algorithm_version`.
7. Store immutable signatures/key metadata and verify before publish/audit.
8. When data remediation changes content, generate new report/evidence manifests; never reuse the old signature.

Never claim SHA-256 validates business truth. It verifies **integrity of the signed bytes**, subject to key custody, canonicalization, and authority. Hashes over unfinalized sources can still be valid hashes of an **incomplete dataset**.

### 10.6. Alerts When Report and Evidence Diverge

Situations that mandate HOLD:

- Card R03 says Y03 is invalid, yet the raw link opens Y04.
- Report R05 says 1 duplicate group, yet the evidence group lists 3 source UIDs mismatching the count/members.
- R01 says 2 missing, yet the evidence manifest only contains Y07.
- Report header cites snapshot `ORD-S1`, yet evidence links to `ORD-S2`.
- Reference CUST-S1 was swapped for CUST-S2 without versioning the rule result.
- Payment Y05 diff 10 cannot resolve the capture source/receipt evidence.
- A rule card reports PASS, yet its dependent evaluator did not complete, an attempt failed, or the source manifest is not final.
- The artifact digest does not match canonical bytes or signature verification fails.

**A report with attractive metrics whose evidence cannot be verified must be treated as untrustworthy.** It may be kept as an incident draft for investigation, but consumers must not rely on it as a quality certification.

### 10.7. Privacy, Access Control, and Audit Trail

Proper traceability does not mean **exposing raw PII**. Safeguards:

- Mask/opaque identifiers in dashboards while keeping raw refs inside a restricted evidence store.
- Tenant-level row policies and domain role-based approvals.
- Only authorized data stewards/finance reviewers view the corresponding raw customer/payment details.
- Do not paste signed URLs with long-lived tokens into chats/tickets outside authorized boundaries.
- Log report/evidence accesses per policy, capturing actor/purpose/time.
- Maintain retention/classification and secure deletion workflows for raw sensitive content.
- Do not retain raw payloads indefinitely after a case is resolved if privacy policy requires deletion.

An audit record can retain `evidence_type,reason,source UID ref,metric,numerator,denominator,report_digest` as permitted by law/policy, while sensitive values remain in a time-bounded, access-controlled data vault.

### 10.8. Idempotent Retries and Infrastructure Failures

A report builder can crash after persisting evidence but before committing the report:

```text
attempt1:
  evidence objects persisted
  report manifest transaction not committed
  worker crashes

attempt2:
  same evaluation key and snapshots
  checks evidence digests/identities
  safely reuse or verify idempotent writes
  commits report + outbox exactly once per report key
```

Do not generate duplicate incidents or multiply `DATA_FAIL` counts when a worker retries on the same source snapshots. Distinguish **execution_attempt_n** from **distinct findings_n**, and **ACK the broker only after durable commit**. If the source changes between attempts, **do not** combine source R1 with payment R2 under the old report key.

### 10.9. Dual-Approval Principle for High-Risk Actions

An owner ACKing that they read an incident does **not** prove the defect is fixed. For duplicate business keys or P0 payment mismatches, you typically need:

1. Data/finance owner providing the source-of-truth and authorized remediation.
2. Operations/DQ verifying the source commit/CDC revision, lineage, and impacts.
3. Re-evaluating on the versioned snapshot and reconciling consumer data.
4. If an exception is needed, an approver with proper authority, scope, and explicit expiry.
5. Recording `who,what,why,when,which report/evidence` for post-audit.

Never let a Java process pick `MAX(amount)` between X03/X04 as the survivor or auto-patch capture 320→330 just to force a rule to 100%.

## 11. Monitoring and Dashboards Built Around Evidence Coverage, Not Just Failure Rates

### 11.1. Two Parallel Measurement Systems

**Data-quality health**:

```text
source presence: 14/16
required customer: 13/14
amount positive: 13/14
reference matched: 12/13
duplicate business key groups: 1
paid amount match: 5/6
freshness X/Y: 12/45 minutes
```

**Evaluator/reporting health**:

```text
expected evaluations: 11
executed + committed: 11
not_evaluated: 0
rule results with checked witness manifest: 11/11
report artifact integrity state: VERIFIED (hypothetical)
report publication decision: HOLD
source/evidence snapshot age and lineage availability
```

The word `VERIFIED` is the **intended state in the design**, not proof that real cryptographic validation ran in this lesson. A real implementation must verify digests/links and persist attempts.

### 11.2. SLIs with Explicit Numerators/Denominators

| SLI | Formula | Meaning |
|---|---|---|
| Source presence | 14 observed source identities / 16 expected. | Source completeness **87.5%**. |
| Rule execution completion | 11 committed / 11 expected evaluations. | **100%** of checks returned results; does not mean good data. |
| Proven quality verdict coverage | 11 PASS-or-FAIL / 11 expected. | **100%** of rule cards have scoped verdicts; R06 is observed PAID. |
| Evidence witness coverage | 8 valid typed witnesses / 8 expected violation objects. | **100%** if identity/path/digest checks truly pass. |
| Source raw lineage coverage | Confirmed error-source findings with correct receipt/source refs / applicable findings. | Prevents bugs like R03 linking r13. |
| Report freshness | `committed_at−evaluation_due_at` or `now−last_verified_report_at`. | DQ reporting SLA, not source event freshness. |
| Payment reconciliation | 5 matching paid source UIDs / 6 observed PAID. | **83.33%**, not absolute accuracy. |
| Global release readiness | All required P0 verified PASS + full source manifests? | **Not met** in the golden fixture. |

**A 11/11 execution completion score does not erase 7 DATA_FAILs.** Likewise, source data could be spotless, yet if the evaluator never ran, `0 reported violations` cannot be called quality PASS.

### 11.3. Alert Routing by Evidence Type

| Reason | First Owner | Action Required |
|---|---|---|
| MISSING_EXPECTED_SOURCE_UID | Producer/ingest owner | Locate Y07,Y08 via source commit/partition manifest. |
| REQUIRED_CUSTOMER_NULL | Order domain/data steward | Verify X06, schema mapping, and remediation. |
| AMOUNT_NOT_POSITIVE | Order finance/domain | Investigate Y03 amount 0 and pricing/transaction rules. |
| CUSTOMER_REFERENCE_UNMATCHED | Customer/order domain | Y05 C99, reference snapshot/effective time. |
| SCOPED_BUSINESS_KEY_COLLISION | Order entity-resolution owner | X03/X04, source truth, merge/reissue approvals. |
| PAID_CAPTURE_AMOUNT_MISMATCH | Finance/payments+order | Y05 330/320, settlement source authority. |
| FRESHNESS_SLA_BREACH | Producer SRE/ingest | Y latest 09:25 vs as-of 10:10; clock/queue/watermark. |
| EVIDENCE_INTEGRITY_FAILED | DQ platform/on-call | Inspect report builder, source ref/digest, and authorization. |
| NOT_EVALUATED_INFRA | DQ platform/DB operations | Retry/optimize evaluator, preserve attempts. |
| NOT_EVALUATED_DEPENDENCY | Upstream ref/payment owner | Wait for finality; do not fabricate business failures. |

A parent report incident `RPT-R1 HOLD` can link multiple child cases while keeping individual owners clear. Deduplicate alerts by `rule+source scope+business identity+snapshot` and root-cause signature; do not trigger an alert storm every minute re-evaluating the same snapshot.

### 11.4. Dashboard Drilldown Has Three Time Dimensions

A single `timestamp` column is never enough. You need:

```text
business_event_time
raw_receipt_time
source_commit_time
manifest_finalized_at
reference_snapshot_as_of
payment_settlement_as_of
evaluation_as_of
evaluation_attempt_started_at
evaluation_result_committed_at
report_artifact_committed_at
publication_decision_at
consumer_acknowledged_at
```

For instance, Y's freshness of 45m is `evaluation_as_of−last_visible_event_time`, **not** measured as of when someone opens the dashboard. Hours later, R1 must still show the result at 10:10 and its historical state—never re-run `NOW()` and overwrite R1's label with a different age.

### 11.5. Evidence Access SLO and Link Rot

A report may be accurate at creation time yet **lose traceability** later after unplanned storage lifecycle expiry or object deletion. Measure:

- Percentage of evidence refs resolving within the retention SLA.
- Percentage of digest matches on sampled/full audit checks.
- Number of missing lineage hops from rule→source.
- Number of report/evidence references pointing to the wrong tenant or snapshot.
- Age of the oldest unresolved P0 finding and pending owner approvals.
- Percentage of report revisions with complete correction lineage.

If legal/privacy rules require deleting raw blobs before report expiry, follow an **intentional policy**: transition the evidence availability state to `RETAINED_METADATA_ONLY`, explicitly documenting the remaining audit limitation. Never leave links returning 404 while the dashboard still says "evidence complete."

## 12. Practical Runbook: From Evidence to Remediation, Replay, and Report R2

### 12.1. General Triage Workflow

When `RPT-R1` is produced with decision HOLD:

1. **Pin the context:** `MAN-R1,ORD-S1,CUST-S1,PAY-S1,as_of 10:10,ORDER_KEY_V1,DQ-RULES-V1`.
2. **Verify evidence integrity:** the report manifest has 11 cards / 8 witnesses, refs resolve, and every metric matches its witnesses.
3. **Separate proven data errors from unknown/evaluation errors:** the golden fixture has seven DATA_FAIL cards and no evaluator outage.
4. **Check source coverage first:** Y07/Y08 missing; verify the original producer manifest has authority.
5. **Route tickets to owners:** data producer, order steward, customer master, finance/payments, and source SRE.
6. **Protect downstream consumers:** HOLD/quarantine affected scopes and notify consumers who already received data.
7. **Consult the source of truth:** never edit records solely based on the report.
8. **Apply approved correction/backfill/rekey** with source commit/version and actor audit.
9. **Re-evaluate all affected rules on the new snapshot**, preserving rule semantics/normalization version.
10. **Publish report R2 and diff**; close incidents only when data, evidence, gates, and consumer reconciliation all pass.

### 12.2. R01 — Y07/Y08 Present Only in the Manifest

```text
rule: SOURCE_PRESENCE
report: RPT-R1
manifest: MAN-R1 FINAL, expected Y01..Y08
observed: ORD-S1 Y01..Y06
missing: Y07,Y08
evidence: E01-Y07, E01-Y08
```

**Steps:**

1. Verify whether the producer manifest confirms the exact window, source tenant, and source commit cutoff.
2. Search transaction IDs/CDC offsets for Y07/Y08 in the source and broker; possibilities include producer never wrote, transport lag, parse reject, or source snapshot had not applied the commit.
3. Do not use `r16/r17` retries to inflate the count.
4. If upstream truly has not published a final expected manifest, reclassify as `NOT_EVALUATED_SOURCE_EXPECTED` rather than concluding missing.
5. When the data arrives with proper UIDs after 10:10, build source snapshot R2 preserving real received/committed times; never rewrite historical `ORD-S1`.
6. Evaluate customer, amount, key, payment, and event-time for Y07/Y08 freshly; **do not assume validity** once presence recovers.

**What current data proves:** Y07/Y08 are absent from the final current snapshot per the manifest; it **does not prove** those two orders have NULL customers or amount 0.

### 12.3. R02 — X06 Customer NULL

Evidence `E02-X06` shows:

```text
source order X06/v1
raw receipt r07
field path /customer_id
value NULL
expected customer_id NOT NULL under current contract
```

**Remediation:** check the source request/serializer, domain guest checkout contract, schema migrations, and order owner. If guest orders are permitted, update **rule applicability/business contract** with versioning and approvals; if the source is wrong, fix customer ID via an authoritative revision, preserve raw evidence, and rerun. Never backfill an arbitrary default customer and claim completeness/accuracy is fixed.

### 12.4. R03 — Y03 Amount 0

Evidence `E03-Y03` links `r12,/amount=0`:

- `amount>0` is a **validity rule** on order headers under our assumptions.
- Check source order status and enterprise rules for zero-price promos/gifts/refunds.
- If free orders are genuinely valid, the owner must update the contract and rule version—never secretly rewrite SQL `>0` to `>=0` just to make the dashboard green.
- If the amount is erroneous, apply a correction with a source version/commit and verify downstream payments/accounting.
- After correcting Y03 amount from 0 to an approved positive value, `current_amount_sum` also changes: a new R2 report must be issued.

A new positive source value satisfies **validity** only—it does not by itself prove **accuracy** against price lists or transactions.

### 12.5. R04 — Y05 Customer C99 Does Not Match

Evidence `E04-Y05` must contain:

```text
source Y05/v1,receipt r14,/customer_id=C99
tenant Y,customer reference CUST-S1 FINAL
lookup key (Y,C99) → NOT_FOUND
```

Check reference effective time, alias/merge, customer creation timing, and access filtering. If the customer master snapshot was not final or lookup timed out, `NOT_FOUND` evidence is invalid; classify as `NOT_EVALUATED_DEPENDENCY/INFRA`. If the source truly points to a nonexistent customer, the owner must fix the source ID or approved customer mapping, then re-evaluate `R04`. Do not borrow record C99 from another tenant to force a match.

### 12.6. R05 — X03 and X04 Share an Order Number

```text
scoped business key = (X,ORD-003)
member source UID X03,receipt r03,amount 180,state NEW
member source UID X04,receipt r04,amount 210,state PAID
```

Because **two distinct source UIDs** exist, this is a business-key collision, **not** an exact transport retry. R05 evidence must keep **both member IDs**. If the source system defines one source order as authoritative, order management documentation + approval are needed to reissue/merge/cancel/reassign payment references. Do not pick X04 simply because it is PAID or has a higher amount, and never use `DISTINCT ON order_no` to make evidence vanish.

If resolving X03/X04 changes the number of current orders or PAID obligations, report R2 must recompute **all potentially affected numerators/denominators**, not just `duplicate_groups`.

### 12.7. R07 — Y05 Payment Delta 10

Evidence `E07-Y05`:

```text
ORD-S1/Y05/v1 raw r14:
  /amount = 330 VND synthetic

PAY-S1/P-Y05 provider G-Y105 raw p-r06:
  /captured_amount = 320 VND synthetic

difference order − captured = +10
capture presence = true
```

Check provider settlement, money units, refunds, partial captures, fees, retries, and order pricing revisions. The fixture assumes **one full capture per PAID order**, confirming the mismatch; in production, a full-capture rule can be wrong without accounting for net refunds/partial settlements. Finance must determine which side is authoritative before adjusting—never automatically rewrite 320→330.

**A payment retry** `p-r07` must not add another 320 to the captured sum. Capture ID/key must retain provider+merchant scope to distinguish retries from independent captures.

### 12.8. R09 — Visible Source Freshness for Tenant Y

`E09-Y` does not represent "one bad order Y06." It is a **source SLA breach**:

```text
source tenant Y
latest visible valid source event: Y06,09:25
as_of=10:10
age=45 minutes
freshness contract max=30 minutes
```

Inspect producer heartbeats, event-time clocks, broker backlog, watermarks, and missing Y07/Y08. A retry of Y05 arriving at 09:xx does not give the source a newer event time. If a genuinely late-arriving source event was committed by the producer before cutoff but not yet seen by the consumer, the root cause may lie in ingestion while **visible-data freshness** still fails.

### 12.9. Incident Caused by Wrong Provenance Despite Correct Quality Calculation

Suppose R03 still flags Y03 amount 0 and the card correctly shows 13/14, yet `E03-Y03` recorded raw receipt link `r13`:

1. The evidence resolver returns Y04, which differs from source UID Y03.
2. `validateEvidence` in Java throws `EVIDENCE_RAW_UID_OR_REVISION_MISMATCH`.
3. The report integrity gate sets **HOLD**, alerts the DQ platform owner, and refuses to sign/publish as a verified report.
4. Inspect mapping/source-ID key/snapshot bugs in the serializer or evidence index.
5. Rebuild the evidence with the right version, record a new artifact digest/revision, and check if any consumers pulled the broken draft.

**This is a reporting-system defect**, not proof that Y03 stopped being invalid. Keep data-quality facts and evidence-integrity status on two separate axes.

### 12.10. When the Report Fails to Appear on Time

A scheduler outage might prevent `RPT-R1` from appearing or cause `R07` to be missing:

```text
expected report/run registry says 11 required evaluations
only 10 committed rule outcomes
one missing R07 result
zero R07 findings in database
```

**Do not** conclude R07 is PASS because its findings count is 0. An independent watchdog anti-joins expected evaluations→committed outcomes and inspects attempt logs and dependencies. If SQL timed out, classify as `NOT_EVALUATED_INFRA` with violation count NULL; if the payment snapshot was not final, classify as `NOT_EVALUATED_DEPENDENCY`. Global gate remains HOLD until required evidence or a valid exception exists.

### 12.11. Post-Incident Review Framework

```text
report_id / evaluation_id / rule version
source/reference/payment snapshot bundle and as_of
manifest finality / expected source IDs
which exact evidence IDs were proven?
what failed: DATA, SOURCE_INCOMPLETE, INFRA or EVIDENCE?
who owned source-of-truth and approved correction?
which consumers were impacted and when?
was an incorrect/unsigned report ever published?
did replay use same or new snapshot?
how did totals and evidence change from R1 to R2?
were tenant isolation/privacy/access controls respected?
what canary/regression rule prevents recurrence?
```

Never close an incident just because a new report file looks nice: you need **complete data, right rules, resolving evidence, authorized decisions, and downstream reconciliation**.

## 13. Anti-Patterns That Destroy a Report's Evidentiary Value

### 13.1. Reporting Only Percentages Without Numerator and Denominator

`87.5%` could be 14/16 expected source IDs, 7/8 sampled rows, or 70/80 field values. Losing the denominator makes it impossible to assess scope, impact, or compare windows. Always store integer counts and labels; round only in the UI.

### 13.2. Using Physical Receipt Count as Source Completeness

17 raw receipts versus 16 expected UIDs is not 106.25% completeness. Exact retries X02/Y05 and historical revision X05/v1 raise the raw count without adding logical current source identities.

### 13.3. Dropping Source Version and Event-Time Cutoff

A link `/orders/X05` pointing to a newer current revision instead of X05/v2 used in R1 causes evidence drift. Persist `source_snapshot_id,source_revision,commit_lsn,as_of` and enforce retention.

### 13.4. Using `NULL` for Both Missing Rows and Missing Fields

X06 has a raw record with `customer_id=NULL`. Y07/Y08 have no raw record and cannot point to `/customer_id`. Separate `RECORD_FIELD` from `EXPECTED_NOT_OBSERVED`; otherwise you assign the wrong owners and create false violations.

### 13.5. Measuring Uniqueness on a Key Missing Tenant Scope

X/ORD-001 and Y/ORD-001 are not duplicates in this domain. `GROUP BY order_no` alone is wrong. Identical key strings across separate namespaces require an explicit business contract.

### 13.6. Deduplicating Members Before Reporting

`Map.put(businessKey,order)` or `DISTINCT ON order_no` reduces X03/X04 to a single row. A DQ report must never discard evidence prior to business owner resolution.

### 13.7. Treating Retries as Uniqueness Errors

r16/r17 and p-r07 are **physical repeats** with the same identity and payload. They belong in idempotency metrics—never multiply business events/captures or raise false collision cases.

### 13.8. Counting X05/v1 and v2 as Two Orders

X05/v2 amount 90 supersedes v1 amount 70 per the authoritative source revision. Including both in current calculations corrupts sums and duplicate metrics. Keep version history in the ledger, but evaluate current state only on the effective revision.

### 13.9. Pointing JSON Pointers That Do Not Match the Payload

`/customer_id` is a root field in the raw fixture, but if ETL reshapes the schema to `customer.id`, pointers need mapping. Do not pass a canonical path as a raw pointer when transforms change structure; record `source_schema_version,canonical_schema_version,field_mapping`.

### 13.10. Inferring Accuracy from `amount>0` or Payment Agreement

Y03 amount 0 fails validity; yet a positive amount can still be wrongly priced. Y05 order 330 vs capture 320 proves inconsistency, not automatically that the payment is wrong. Accuracy requires source-of-truth context.

### 13.11. Counting Group Evidence Objects as Defective Records

R05 has **1 group evidence** representing **2 affected current orders**; R01 has 2 evidence objects for 2 expected IDs lacking source payloads; R09 is 1 source-level breach. Summing 8 evidence objects into "8 bad order records" is a grain error.

### 13.12. Failing to Verify Producer Manifest Finality

A provisional manifest saying 16 expected may still change. An anti-join still flags Y07/Y08, yet you lack authority to assert the final source is missing until the manifest is finalized. Record dependency/expected UNKNOWN and HOLD.

### 13.13. Using an Unfinalized Reference Snapshot as Orphan Proof

Customer C99 might not yet have reached master due to CDC lag. If `CUST-S1` is not final, R04 must be `NOT_EVALUATED_DEPENDENCY`; do not turn lookup timeouts or access-denied errors into "C99 does not exist."

### 13.14. Using `MAX(ingested_at)` as Producer Freshness

An old retry arriving near as-of makes ingestion age look small. The case rule uses `as_of−MAX(valid event_ts)`: X 12m PASS, Y 45m FAIL. Account for clock skew and explicit time semantics.

### 13.15. Summing Raw Payments as Settled Amount

The 7 physical payments contain a retry of P-Y05. Raw summation yields captured amount 1550 instead of 1230—off by 320. Canonical provider keys and payment settlement logic are prerequisites before reconciliation.

### 13.16. Changing SQL/Python/Java Rule Semantics While Keeping the Old Version

If Java changes `amount>0` to `amount>=0`, Y03 amount 0 passes while SQL R03 fails. Version predicates and normalizations, run shared golden tests, and record code/build hashes. Never compare metrics across versions as if business logic were unchanged.

### 13.17. Hashing the Report Without Checking Evidence Links

A file with a valid SHA digest can still point Y03 to raw receipt r13. Hashing proves bytes were not altered, not that bytes point to the **right source**. The evidence integrity validator must reconcile locators, IDs, versions, and values.

### 13.18. Storing a Digest Without Recording Canonicalization/Algorithm

JSON hashes depend on serialization. Changing key order or whitespace without versioning the encoding causes logically equivalent artifacts to produce different digests. Store `algorithm,serializer_version,canonicalization_version,signer_id`.

### 13.19. Treating `0 findings` When a Rule Failed to Run as PASS

A timed-out job emits no evidence rows. Absence of evidence does not prove the rule passed. Expected run registries, attempt ledgers, and independent watchdogs prevent false greens.

### 13.20. Overwriting Report R1 with Report R2

Backfilling Y07/Y08 after as-of does not retroactively make R1 at 10:10 PASS. Write R2 with the new source snapshot/cutoff while preserving R1 and linked corrections/diffs.

### 13.21. Checking Only Totals Instead of Group/Member Parity

A buggy detector could still report 1 duplicate group while pairing X/ORD-001 with Y/ORD-001 and missing X03/X04. An exact business-key/member oracle must assert `X/ORD-003[X03,X04]`.

### 13.22. Mixing Payment, Source, and Reference Snapshots from Different Times

Rule R07 could reconcile an old revision of order Y05 against a newer capture and report a false mismatch. The report must pin the source/ref/payment snapshot bundle and effective-time contract.

### 13.23. Exposing Raw Customer/Payment Data in Public Reports

Good traceability does not require publishing PII. Display case IDs and restricted evidence refs so only authorized users can drill down into raw payloads. Access auditing and retention must be approved.

### 13.24. Auto-Releasing Everything Based on One Overall Score

A single P0 payment mismatch may mandate HOLD even if 10 other rules pass. Gates should evaluate severity, rule coverage, proven failures, unknown states, and business authority—not an unexplainable weighted average.

### 13.25. Breaking the Link Between Reports and Post-Fix Verification

A ticket marked "fixed" without `report_id,evidence_id,source_commit,replay_run_id,new_evaluation_id` does not prove a specific defect was resolved or that impacted consumers were handled. Retain correction lineage and R1→R2 links.

## 14. Practice Exercises

Exercises 1–9 are based strictly on **golden RPT-R1** at `as_of=2026-12-09T10:10:00Z`, with final `MAN-R1/ORD-S1/CUST-S1/PAY-S1`. Changes described as "variants" in questions are **independent**; do not accumulate them across questions so as not to alter the golden fixture. Exercise 10 targets multi-source production architecture. Every answer should specify **grain, source locator, numerator/denominator, evidence type, rule outcome, and release action** where relevant.

### Exercise 1 — Reports and Traceability Contract

1. A report stating only `quality_score=92%` is missing what five pieces of information needed to be auditable?
2. Distinguish `report_id`, `evaluation_id`, `attempt_id`, and `evidence_id`.
3. Can a report have `execution=SUCCEEDED` and `quality=DATA_FAIL`? Give an example.
4. If the source manifest is not final, can R01 be reported PASS?
5. Why can `source_snapshot_id` and `as_of` never be omitted from a report?
6. Why does a new receipt ID not imply a new source order?
7. What proves a uniqueness PASS when there is no violation evidence?
8. Can monetary totals serve as evidence of absolute accuracy?
9. What is the difference between "report complete" as a file and "data ready for publication"?
10. Can a report with right metrics but a wrong raw field path be signed for release?

### Exercise 2 — Expected Identities, Receipts, and Source Revisions

1. List expected order UIDs per tenant and total population.
2. Which two expected source UIDs are absent from ORD-S1?
3. Count physical order receipts, event-version tuples, verified retries, and superseded revisions.
4. Are X05/v1 and X05/v2 one or two current source orders?
5. How many current source identities exist for X and Y?
6. Compute source presence coverage overall, for X, and for Y.
7. Why do 17 raw order receipts not yield 106.25% source coverage?
8. Compute current source order amounts for X, Y, and total.
9. Compute the raw order receipt amount and explain the difference from current.
10. Since Y07/Y08 are missing, does their evidence have a raw field path or a manifest reference?

### Exercise 3 — Rule Cards and Exact Metrics

1. How does R02 CUSTOMER_REQUIRED compute its numerator and denominator?
2. Which witness UID and raw receipt belong to R03 AMOUNT_POSITIVE?
3. On which population is R04 CUSTOMER_REFERENCE computed, and why is X06 excluded from the denominator?
4. In R05, how many distinct scoped business keys, duplicate groups, extra occurrences, and affected orders are there?
5. Compute ExtraOccurrenceRate, AffectedCurrentRate, and DuplicateGroupShare.
6. How do R06 capture present and R07 paid amount match differ?
7. Which event timestamps and thresholds govern R08/R09 freshness?
8. How many PASS cards, DATA_FAIL cards, and evidence objects does the report contain?
9. Why does `8 evidence objects` not mean eight defective source records?
10. Can we conclude "accuracy is 83.33%" from R07? Why or why not?

### Exercise 4 — Evidence Registry and Locator Correctness

1. What locators does `E02-X06` need from the report down to raw data?
2. Can `E01-Y07` link `/customer_id=NULL`? Explain.
3. Is `E05-X-ORD-003` one group evidence or two record evidences? Which member IDs?
4. What is the raw path for Y03's amount, and which raw receipt?
5. Which two source locators are needed to fully trace R07 Y05?
6. How do JSON Pointer `""` and `"/"` differ?
7. For a field key `"a/b~c"`, how must the JSON Pointer token be escaped?
8. If ETL changes the schema, is keeping only the canonical field path enough to verify raw data?
9. If the report summary says 2 missing but evidence only has E01-Y07, what is the integrity status?
10. If E03-Y03 mistakenly points to r13, how should it be handled even though the metric is still 13/14?

### Exercise 5 — PostgreSQL and Query Audit

1. Why must `expected_orders` come from the tenant manifest rather than observed rows?
2. Why does the query need `identity_profiles` before running `DISTINCT ON` on source versions?
3. If X05/v1 were picked as current, which metrics break even though the current count stays 14?
4. `LEFT JOIN expected→current` preserves which missing identities?
5. If `GROUP BY order_no` omits tenant, what false duplicates occur?
6. If `SELECT DISTINCT ON(tenant,order_no)` ran before R05, which error would be hidden?
7. Why must the payment query canonicalize the `G-Y105` retry?
8. What does `COUNT(DISTINCT ROW(...))` detect in the fixture, and what does it NOT yet prove?
9. Can a SQLSTATE 57014 timeout emit a DATA_FAIL row from the aborted statement itself?
10. Does a query returning the right group total but wrong witness member IDs pass the oracle?

### Exercise 6 — Java Report Builder and Negative Tests

1. Why separate `SourceKey`, `VersionKey`, `BusinessKey`, and `PaymentKey`?
2. How does `canonicalizeOrders` detect different payloads for the same UID/revision?
3. How does `buildReport` use the independent expected manifest to find Y07/Y08?
4. Which function prevents Java from emitting a DATA_FAIL card without a witness?
5. Why should report cards only be constructed after evidence is collected?
6. If source X05/v3 changes ORD-005 to ORD-999, which exception is expected?
7. If payment `G-Y105` has a different captured amount under the same payment ID, what is expected?
8. Where is tampered evidence E03-Y03 changing raw receipt r12→r13 caught?
9. Why does Java use a fixed `AS_OF` instead of `Instant.now()`?
10. What JSON serialization policy is needed before using digests/signatures in production?

### Exercise 7 — Control Plane, Fail-Closed, and Report Integrity

1. Does `11/11 committed rule cards` mean the data product PASSES?
2. If the R07 evaluator did not run and the findings table has 0 rows, how should it be classified?
3. Distinguish `PARTIAL_UNPROVEN` from `NOT_EVALUATED_INFRA`.
4. If the manifest lacks `PAY-S1 FINAL`, can missing captures be treated as 0 mismatches?
5. The report has `R06 PASS 6/6` in observed scope while the source misses 2 IDs: global release decision?
6. Does a report artifact with a valid SHA-256 digest suffice to prove business truth?
7. Distinguish integrity signature from business release approval.
8. If there is a traceability error with no new data-quality violation, which gate should block?
9. When report building crashes after saving evidence but before committing, how should retry behave?
10. How do you detect an expected evaluation that never created an attempt at all?

### Exercise 8 — Privacy, Retention, and Reports R1/R2

1. Why should evidence refs generally not be public raw URLs?
2. Distinguish raw payload digest, canonical entity digest, and report digest.
3. Why is canonical serialization required before comparing SHA-256 digests?
4. For what reasons might a signed report still lack customer source truth?
5. If R2 backfills Y07/Y08, what can source coverage change to?
6. If only Y07/Y08 are fixed, does RPT-R2 automatically switch to RELEASE?
7. Can R1 be rewritten from 87.5% to 100% source coverage after backfill?
8. If the expected manifest were merely shrunk from 16→14, could that be interpreted as "quality improved" like a backfill?
9. If retention deletes raw evidence per policy, how should the report state its traceability limitations?
10. Which audit events must be persisted for a time-bound P0 exception?

### Exercise 9 — Incident Response and Executive Reporting

1. For R01 missing Y07/Y08, which owner investigates first and what evidence is needed?
2. Who should X06 customer NULL be assigned to, and what "fix" must be avoided?
3. Can Y03 amount 0 simply be solved by changing the predicate to `amount>=0`?
4. Could Y05 C99 mismatch happen because the reference snapshot is not final? How should that be classified?
5. X03/X04 collision: why not pick MAX(amount) as the survivor?
6. Does Y05 payment mismatch +10 prove the gateway is wrong?
7. Should Tenant Y freshness 45m and missing Y07/Y08 be merged into a single "bad record"?
8. How should a dashboard with 4 PASS cards and 7 DATA_FAIL cards present the overall decision?
9. When an alert recurs on the same snapshot, should multiple distinct findings be created?
10. What conditions are required for incident closure beyond an on-call ACK?

### Exercise 10 — Designing a Production Evidence-Backed Quality Reporting System

A data platform has order APIs, Kafka/CDC revisions, multiple tenants, customer master, multi-currency payment gateways, refunds/partial captures, sensitive data, and hourly published data products. Design:

1. Immutable **report/evaluation/attempt/finding IDs** and scope.
2. **Expected source manifest**, snapshot finality, source offsets/LSNs.
3. Data model for **rule results + typed evidence catalog + lineage DAG**.
4. **11 rule cards** covering all six DQ dimensions with targets, numerators/denominators, and violation units.
5. SQL outline for expected-vs-observed source, canonical current events, and exact group members.
6. Java report builder with typed outcomes, evidence integrity validator, and negative tests.
7. Privacy/access/retention, signed manifests, and canonical serialization.
8. Release gates for DATA_FAIL, PARTIAL, NOT_EVALUATED, EVIDENCE_INTEGRITY_FAILED.
9. Report diff R1→R2, replay, incident/audit lineage, and consumer reconciliation.
10. SLI/SLO targets, shadow rollout, stop/rollback triggers, and 20+ audit fields.

### 14.11. Suggested 100-Point Grading Rubric

| Criterion | Weight | Full Marks When |
|---|---:|---|
| Source/report scope and right grain | **15** | Distinguishes 17 receipts, 15 versions, 14 current, 16 expected. |
| Rule/metric contracts | **20** | Exact numerator/denominator, scope, unit, target, outcome. |
| Evidence witnesses and locators | **25** | 8 exact source evidence IDs, raw/reference/payment paths, link validation. |
| SQL/Java correctness and oracle | **15** | Exact member IDs, sums, conflicts, negative tamper test. |
| Governance, privacy, and integrity | **15** | Versioned report, access, canonical digest/signature, approvals. |
| Runbook and report history | **10** | HOLD/owner/correction/R1→R2/consumer reconciliation. |
| **Total** | **100** | Report is reproducible, evidence is explainable, and release is safe. |

Learners should attempt solutions **before checking Section 15**; getting a right total count while having a wrong locator or altered denominator is considered a severe correctness failure under traceable-evidence requirements.

## 15. Answers and Verified Solutions

### 15.1. Exercise 1 — Report Contract and Auditability

1. A bare `92%` is missing at least: **population/grain**, **numerator/denominator**, **rule/threshold/version**, **input manifests/snapshots/as-of**, **witness/lineage refs**, and **owner/release decision**. Choosing any five groups covers it, though completeness makes the report fully explainable.
2. `report_id` identifies the aggregate report; `evaluation_id` identifies one rule evaluated on immutable inputs; `attempt_id` is a single execution/retry of an evaluation; `evidence_id` is one witness/derived source finding tied to an evaluation. One report has 11 evaluations, each evaluation may have multiple attempts and 0–n evidence objects.
3. **Yes.** R03 SQL/Java runs cleanly and finds Y03 amount 0; `execution=SUCCEEDED,quality=DATA_FAIL`. A genuine data failure is evidence about the rule, not a JVM/SQL malfunction.
4. **No.** An unfinalized manifest makes the expected population untrustworthy; R01 is `NOT_EVALUATED_SOURCE_EXPECTED` or `PARTIAL_UNPROVEN` per readiness policy, and the gate is HOLD. Never set observed=expected.
5. `ORD-S1` locks data contents/versions; `as_of 10:10` pins the evaluation time and source freshness. Querying mutable current tables or `NOW()` causes R1's contents to drift after backfill under the same report ID.
6. A retry creates a new physical receipt with the same source UID, version, and payload. X02 r02/r16 remains one current order; it does not increase business counts or duplicate groups.
7. A uniqueness PASS requires **complete applicable current population**, proof of canonicalization/identity and source manifest completeness, exact grouping on the scoped business key, verified zero collisions, and a committed rule result. An empty findings table from an unexecuted job is **not** proof.
8. Not **absolute accuracy**. Current total 2670 and raw 3270 match the fixture, yet raw is not revenue; paid amount 1240 vs captured 1230 has a discrepancy of 10. Source-of-truth and business accounting contracts are still required.
9. A report file may be generated even when a rule timed out or sources are missing. `REPORT_GENERATED` is just an artifact state; `RELEASE` requires complete critical rules, evidence integrity, final snapshots, and approved policy.
10. **No.** An R03 card with the right 13/14 count but a wrong raw ref fails evidence integrity; fix the locator, issue an artifact revision, and verify audits before signing as release evidence.

### 15.2. Exercise 2 — Sources, Retries, Revisions, and Sums

```text
expected X: X01..X08 (8)
expected Y: Y01..Y08 (8)
expected total: 16
current X: X01..X08 (8)
current Y: Y01..Y06 (6)
current total: 14
missing: Y07,Y08
physical order receipts: 17
distinct event/version rows: 15
verified exact retries: r16(X02),r17(Y05) = 2
superseded revision: X05/v1 = 1
current X05 revision: v2,amount 90
```

\[
\begin{aligned}
\mathrm{CoverageAll}&=14/16=\boxed{87.5\%},\\
\mathrm{CoverageX}&=8/8=\boxed{100\%},\\
\mathrm{CoverageY}&=6/8=\boxed{75\%}.
\end{aligned}
\]

Do not use 17/16 because 17 counts physical receipts (including retries and historical source revisions), whereas 16 counts expected **logical source order UIDs**. Those are two different populations.

Monetary totals:

\[
\begin{aligned}
\mathrm{CurrentX}&=\boxed{1250},\\
\mathrm{CurrentY}&=\boxed{1420},\\
\mathrm{CurrentAll}&=\boxed{2670},\\
\mathrm{RawOrderReceiptSum}&=2670+70+200+330=\boxed{3270},\\
\mathrm{Raw−Current}&=\boxed{600}.
\end{aligned}
\]

The 600 difference comprises historical X05/v1 amount 70 + retry X02 amount 200 + retry Y05 amount 330. **Do not** treat 600 as duplicated business value from X03/X04.

Y07/Y08 **have no raw JSON paths**; evidence `E01-Y07/E01-Y08` links **MAN-R1 expected UID entries** and confirms absence in `ORD-S1`. Set `raw_receipt_ref=NULL,field_path=NULL` meaning **not applicable**, not a missing `customer_id`.

### 15.3. Exercise 3 — Metrics and Individual Evidence Units

1. R02 `customer_required=13/14≈92.86%`; witness `X06/v1,r07,/customer_id=NULL`.
2. R03 `amount_positive=13/14≈92.86%`; witness `Y03/v1,r12,/amount=0`.
3. R04 has 12 matches among 13 non-null customer IDs, `reference_match=12/13≈92.31%`; Y05/C99 is absent. X06 has no customer ID to look up and is an R02 failure, so it is excluded from R04's non-null denominator.
4. R05 `distinct scoped keys=13` across 14 current orders; one duplicate group `X/ORD-003`, members X03/X04, **1 extra, 2 affected**.
5. `ExtraOccurrenceRate=1/14≈7.14%`; `AffectedCurrentRate=2/14≈14.29%`; `DuplicateGroupShare=1/13≈7.69%`. Three distinct rates, not interchangeable.
6. R06 measures **presence** of six captures for six observed PAID orders, `6/6 PASS`. R07 measures **equality of amounts under the one-full-capture contract**, `5/6≈83.33% FAIL` due to Y05 order 330 vs capture 320.
7. X latest X08 09:58 and Y latest Y06 09:25; as-of 10:10 ⇒ X **12m PASS**, Y **45m FAIL** under max 30m.
8. **11 cards: 4 PASS on scope, 7 DATA_FAIL, 8 violation evidence objects**. PASS: R06, R08, R10, R11; FAIL: R01, R02, R03, R04, R05, R07, R09.
9. R01 has **2 missing manifest identities** (no raw source rows), R05 has **one group evidence covering two members**, R09 has **one source-level SLA breach**. Do not sum 8 as "8 bad orders"; moreover, Y05 is a single source order cited in **two rules**.
10. No. `5/6` is **payment amount agreement/consistency** under the full-capture assumption; it does not establish which amount reflects business truth when the two sources disagree.

### 15.4. Exercise 4 — Raw Locators, Field Paths, and Evidence

1. `E02-X06` needs `report/evaluation RPT-R1/R02`, current source X06/v1/ORD-S1, raw receipt `r07`, JSON Pointer `/customer_id`, observed NULL, reason `REQUIRED_CUSTOMER_NULL`, rule version/as-of. A raw ref alone is just a pointer; content and snapshot must also match.
2. **No.** Y07 has no source row. Evidence must be `MAN-R1/expected/Y07` plus `ORD-S1/no-current-entity`; field path and raw receipt do not apply. Assigning `/customer_id=NULL` fabricates a field value.
3. `E05-X-ORD-003` is **one BUSINESS_KEY_GROUP evidence**, member UIDs X03,X04, source receipts r03,r04, same tenant X/ORD-003. In summaries, group count is 1 while affected is 2.
4. Y03 raw receipt **r12**, raw field path **`/amount`**, observed value 0, canonical source Y03/v1.
5. For full traceability of R07 Y05, two source locators are needed: source order `ORD-S1/Y05/v1,r14,/amount=330` and payment capture `PAY-S1/P-Y05,p-r06,/captured_amount=320`, plus provider key G-Y105, currency/cutoff/as-of so the report can recompute diff 10.
6. JSON Pointer `""` is the **document root**; `"/"` points to a property with an **empty-string name**. They are not equivalent.
7. Field key `a/b~c` escapes `/→~1`, `~→~0`; pointer **`/a~1b~0c`**.
8. No. When the raw schema differs from canonical, you need the **raw path, canonical path, and transformation/path mapping version** so pointers resolve against the raw payload.
9. **EVIDENCE_INTEGRITY_FAILED/HOLD**: R01 missing_n is 2, yet only one evidence exists, missing the Y08 link. Must reconcile before emitting a verified report.
10. `E03-Y03` pointing to r13 actually opens raw Y04, a different source UID. Even though metric 13/14 is right, the evidence validator must reject it, open a platform-reporting incident, fix/rebuild the manifest, and refuse to sign a release report with a broken locator.

### 15.5. Exercise 5 — SQL Audit and Source Lineage

1. `expected_orders` comes independently from `MAN-R1`; deriving it from observed rows drops Y07/Y08 from the target population and creates false completeness.
2. `identity_profiles` verifies that receipts sharing `tenant+source_uid+revision` have identical payloads; if conflicts exist, you must not use `DISTINCT ON` to arbitrarily pick one copy and score it as trustworthy.
3. X05/v1 amount 70 instead of v2 amount 90 lowers the current amount by 20 (`2670→2650`), while raw remains 3270. Current count 14 and source presence 14/16 remain unchanged, so you must test **revision authority + current sum**.
4. `LEFT JOIN expected_orders→current_orders` retains Y07/Y08 with NULL current columns; an `INNER JOIN` silently drops them.
5. Grouping by `order_no` alone falsely merges `X/ORD-001` with `Y/ORD-001`, along with other order numbers shared across tenants. Scoped BusinessKey requires tenant.
6. `DISTINCT ON(tenant,order_no)` discards one of X03/X04, hiding the collision from R05 or losing evidence.
7. Payment `G-Y105` was delivered via two physical receipts p-r06/p-r07 yet is **one capture**; raw summation falsely inflates captured amount by 320 and breaks reconciliation.
8. `COUNT(DISTINCT ROW(order_no,customer_id,amount,status,event_ts))` helps detect typed payload variants for the same source/version in the fixture; it does not yet prove equivalence of raw bytes, unknown fields, schemas, hashes, or source authority. Production requires content digests, source commit metadata, and policy.
9. **No.** A statement timeout commits no SQL result; the control plane catches `SQLSTATE 57014`, durably logs the failed attempt, and records `NOT_EVALUATED_INFRA` rather than fabricating a data violation.
10. **No.** The exact member ID oracle is part of correctness; an implementation could report 1 group while mistakenly pairing cross-tenant orders and missing X03/X04, breaking evidence.

### 15.6. Exercise 6 — Java Report Builder and Negative Tests

1. `SourceKey` identifies a logical source order; `VersionKey` identifies a source revision to collapse exact retries; `BusinessKey` is the tenant-scoped business key; `PaymentKey` spans provider+merchant+payment ID. Each has **distinct grain and equality semantics**.
2. `canonicalizeOrders` groups by `VersionKey` and checks `prior.order().equals(order)`; if the same UID/revision carries different amount/status/customer payload, it throws **SAME_VERSION_PAYLOAD_CONFLICT**. Only verified identical payloads count as retries.
3. `buildReport` takes `Manifest(MAN-R1,finalised=true,expected set 16)` independently of the 14-entry current Map; looping expected keys absent from current creates E01-Y07/E01-Y08. Never derive the manifest from `current.keySet()`.
4. `card(...)` blocks `PASS` when failures is nonzero, while `validateEvidence` blocks `DATA_FAIL_WITHOUT_VERIFIED_EVIDENCE` and verifies exact card→evidence manifest parity. Both contract and locator checks are needed.
5. Generating witnesses first ensures a card's `evidence_ids` come from verified facts; building counts first and attaching evidence afterward invites missing, duplicate, or mismatched members.
6. X05/v3 changing `ORD-005→ORD-999` triggers **IMMUTABLE_ORDER_KEY_CHANGED**; an authorized rekey workflow is required if the business truly allows key mutations.
7. Same payment provider+merchant+ID `G-Y105` with a different amount throws **PAYMENT_KEY_PAYLOAD_CONFLICT**, refusing to pick whichever arrived first.
8. `validateEvidence` resolves raw receipts via `rawById` and checks `raw.order().equals(sourceOrder)` and current receipt ref. `r13` contains Y04, not Y03 ⇒ **EVIDENCE_RAW_UID_OR_REVISION_MISMATCH**.
9. Fixed `AS_OF` keeps replay and fixtures deterministic (X 12m, Y 45m) independent of wall-clock run time. In production, the pinned as-of is part of the evaluation key.
10. You need deterministic card/evidence ordering, canonical JSON formatting/encoding/version, proper escaping and numeric/timestamp formatting, schema validation, stable digests, and a separate signed envelope; ad-hoc serialization is unsuitable for audit digests.

### 15.7. Exercise 7 — Control Plane and Integrity Gates

1. **No.** 11/11 committed proves only rule execution/result coverage; **7 DATA_FAIL cards** still exist. A healthy platform can report terrible data.
2. Zero R07 findings when the evaluator did not run is not PASS. The watchdog anti-joins expected evaluations against committed results/attempts and returns `NOT_EVALUATED_JOB_MISSING/INFRA` depending on cause; gate is HOLD.
3. `PARTIAL_UNPROVEN`: the evaluator ran, yet the source/applicable scope was incomplete so PASS cannot be proven (e.g., zero defects in Y01..Y06 while Y07/Y08 are missing). `NOT_EVALUATED_INFRA`: the rule failed to complete trustworthy execution due to timeout/OOM/DB outage; violation count is unknown.
4. **No.** Unfinalized payment source snapshot ⇒ `NOT_EVALUATED_DEPENDENCY/HOLD`. Unknown capture is neither 0 nor a missing authorized payment.
5. Global gate is **HOLD**. R06 only passes across six observed PAID orders; it proves nothing about missing Y07/Y08, and R01/others still fail.
6. A valid SHA digest proves only that **bytes under that hash mechanism have not changed** since writing/signing; it does not prove source business truth, manifest finality, or that evidence raw refs point to the right UID.
7. An integrity signature verifies that an authorized principal signed the artifact/envelope and that bytes/digests match. Business release approval is an **authoritative decision** that the data product is fit for use; a HOLD incident report can carry an integrity signature without being approved for RELEASE.
8. **EVIDENCE_INTEGRITY gate** blocks publication independently of rule-data failures; the report may be saved as an unverified draft/incident artifact, never proclaimed trustworthy.
9. Retrying on the same evaluation/snapshots must read already-committed evidence manifest IDs/digests, perform an idempotent upsert/verify, durably commit report+decision+outbox, and ACK after commit without multiplying findings or incidents. If snapshots change, create a new report revision.
10. An independent watchdog reads the expected evaluation registry/clock/deadlines, anti-joins committed outcomes and attempts, and checks scheduler/worker heartbeats—never waiting for a dead worker to report its own failure.

### 15.8. Exercise 8 — Privacy and R1/R2 History

1. Public raw URLs can leak customer/payment PII, secret tokens, and cross-tenant data. Use **opaque/restricted evidence refs**, masking, short-lived scoped access, and audited access logs.
2. Raw digest hashes specific source bytes; canonical digest hashes normalized entity serialization/version; report digest hashes final report artifact bytes. They protect **three distinct layers** and generally differ.
3. JSON key ordering, whitespace, and numeric/timestamp formatting alter bytes; canonicalization rules and serializer version must be pinned before comparing digests.
4. Even a signed report can lack customer source truth if the customer reference snapshot was unfinalized or a rule encoded the wrong business contract. Signing attests the artifact/actor, **not source-of-truth verification**.
5. If Y07/Y08 are cleanly backfilled as two valid source UIDs in a new snapshot, source coverage can reach **16/16=100%**—provided manifest, window, tenant, and as-of policies match.
6. **No.** X06 customer NULL, Y03 amount 0, Y05 customer mismatch/payment diff 10, X03/X04 business-key collision, and Y freshness still require re-evaluation; global release lacks basis.
7. No. R1 at 10:10 was missing Y07/Y08; R2 evaluates a different snapshot. Preserve historical R1 and correction lineage.
8. **Not equivalent.** Shrinking expected 16→14 alters the denominator/source contract and can produce a false green. Backfilling the two IDs moves observed 14→16 against an unchanged manifest of 16. The report diff must explain both input and metric changes.
9. Publish `RETAINED_METADATA_ONLY`/`RAW_EVIDENCE_UNAVAILABLE_AFTER_RETENTION` if policy permits retaining minimal audit metadata; never leave dashboard links returning 404 while claiming full witness access. Privacy policy can bound future auditability and must be stated explicitly.
10. Persist scope/product/tenant/rule, risk justification, approver authority, decision actor, approval time, expiry, consumer notification, historical outcome, evidence refs, and re-evaluation conditions. Never rewrite historical `DATA_FAIL` outcomes to `PASS`.

### 15.9. Exercise 9 — Runbook and Executive Decisions

1. Producer/ingest owner checks final manifest MAN-R1, source commits, CDC offsets, partitions, and transport for Y07/Y08. The DQ engineer preserves absence evidence and the run snapshot without blaming the producer before finding root cause.
2. Assign X06 NULL to the order data steward/source producer to verify schema and guest-checkout applicability; avoid filling in a default customer that populates the field with a bogus identity.
3. No. Y03 amount 0 violates the `amount>0` contract. Changing the predicate requires the business owner, a newly approved rule version, and regression tests—never tweak SQL casually to force PASS.
4. **Yes.** If `CUST-S1` was unfinalized or lookup failed, R04 must be `NOT_EVALUATED_DEPENDENCY/INFRA` rather than a confirmed reference mismatch; the golden fixture assumes finality, so E04-Y05 is a proven data FAIL.
5. X03 NEW amount 180 and X04 PAID amount 210 have independent source UIDs; MAX(amount) does not reveal which entity is valid and risks breaking downstream links. The domain owner must resolve/rekey via source-of-truth.
6. It does not prove the gateway is wrong. Order 330 vs capture 320 is a **proven discrepancy** needing authoritative finance/order settlement and pricing context.
7. No. Missing Y07/Y08 is source completeness, whereas 45m age is a **source-level freshness breach**. Both may stem from ingestion lag, yet they do not collapse into a single "bad record."
8. Present the report as **HOLD**, showing 11 cards, 7 failures, 4 scoped passes, 8 witness refs, source coverage, and owner actions. Never let a composite average score authorize RELEASE.
9. No. Keep stable finding IDs and evaluation scopes, update incident status, and distinguish **attempt/alert occurrences** from **distinct current data findings**.
10. Closing requires source-authoritative remediation, evidence integrity/lineage, re-evaluation on versioned snapshots, verified required gates, consumer reconciliation, and authorized approval; an alert ACK alone proves no data fix.

### 15.10. Exercise 10 — Production Architecture Pattern

**(1) Immutable identities:** report key spans product/window/as-of/snapshot bundle/rule catalog+format version; evaluation key spans tenant/rule/version/source/reference/payment snapshots; separate attempt IDs for retries; evidence IDs tied to evaluation+reason+scope/source identity/path. Use typed fields and deterministic encoding, never unescaped concatenation.

**(2) Producer manifest and source snapshot contract:** store `source_system,tenant,expected_source_identity_set_ref,expected_count,window,cutoff,source_commit_LSN,partition_offsets,manifest_version,finalized_at,signer`. Reference/payment manifests carry `effective_time,commit_visibility,finality`; never synthesize expected populations from observed-only tables.

**(3) Data model:** versioned `report_run`, `rule_evaluation`, `attempt`, `evidence`, `decision_event`, `exception/approval`. Evidence types cover raw fields, missing expected UIDs, business-key groups, reference lookups, cross-source payment comparisons, and source-level freshness; lineage edges preserve parent/child refs and hashes.

**(4) Eleven rule cards:** R01–R11 from Section 4. In production, add full-source coverage policies for PASS, multi-currency/net capture semantics, entity applicability, and accuracy source-of-truth. Every rule carries numerator/denominator or metric value, target, unit, severity, owner, source/reference snapshot IDs, and result state.

**(5) SQL:** canonicalize same-version receipts after verifying payload equality, select authoritative current revisions/tombstones, join expected manifests via `LEFT JOIN`, group exact `(tenant,canonical_order_no)` to retrieve member IDs, join customer references by tenant/effective time, and aggregate eligible captures/refunds by stable order UID.

**(6) Java:** typed `SourceKey,VersionKey,BusinessKey,PaymentKey,RuleCard,Evidence`, deterministic report builder, and evidence integrity validator. Negative tests: same-version payload conflict, unauthorized rekey, payment key conflict, missing manifest, wrong raw locator, cross-tenant grouping, and timeout → NOT_EVALUATED.

**(7) Privacy/integrity:** restricted evidence blob store, masking/RLS/ACL, retention and lawful deletion, audited access, SHA-256 or approved digests over canonical bytes with serializer version, signed report/manifest envelope, and separate business approvals.

**(8) Release:** P0 DATA_FAIL ⇒ HOLD with source witnesses; PARTIAL/UNKNOWN expected population ⇒ HOLD; NOT_EVALUATED_INFRA/DEPENDENCY ⇒ HOLD without fabricating violations; EVIDENCE_INTEGRITY_FAILED ⇒ block trustworthy report publication regardless of aggregate metrics; exceptions require scoped authority+expiry.

**(9) Historical comparison:** immutable R1, R2 against a new source/ref/payment snapshot bundle; diff **input changes + metric changes + witness changes**, approval/replay links, consumer corrections, and resolution verification. Never overwrite old evidence to make historical SLAs look green.

**(10) Monitoring and rollback:** source coverage SLI, rule execution SLI, evidence locator validity, report artifact digest validity, report freshness, time-to-detect/recover, unresolved P0 cases, ACL violations. Shadow old/new report builders on pinned data; STOP/rollback on missing source evidence, changed denominator, wrong group members, payment double counting, false PASS on exceptions, broken privacy boundaries, or failing digest/path checks.

A practical set of audit fields:

```text
report_id,report_format_version,run_id
evaluation_id,attempt_id,rule_id,rule_version
normalization_version,predicate_hash,code_build_id
source_system,data_product,tenant_scope,entity_grain
window_start,window_end_exclusive,as_of
manifest_id,manifest_finalized_at,source_commit_cutoff
source_snapshot_id,reference_snapshot_id,payment_snapshot_id
expected_n,observed_n,assessed_n,passed_n,violation_n
violation_unit,quality_outcome,execution_state
evidence_id,evidence_type,reason_code,source_uid
source_revision,raw_receipt_ref,field_path,raw_digest
group_key,group_member_refs,secondary_source_ref
evidence_digest,evidence_manifest_ref,artifact_digest
hash_algorithm,canonicalization_version,signer_id
publication_decision,decision_owner,decision_at
exception_ref,incident_id,replay_run_id
retention_class,privacy_class,access_audit_ref
```

These fields must be tailored to real data contracts and privacy policies; not every raw value may be retained indefinitely merely for audit purposes.

## 16. Checklists, Final Summary Report, and Key Takeaways

### 16.1. Scope and Authoritative Source Checklist

1. **Signed-off business grain:** physical receipt, source event/version, current order, BusinessKey, and payment capture are distinct.
2. **Independent producer manifest:** `MAN-R1` specifies 16 source UIDs, not built from observed rows.
3. **Manifest finality:** signer, window/cutoff, tenant/partition inventory, and authoritative source commit.
4. **Pinned snapshot bundle:** `ORD-S1,CUST-S1,PAY-S1` under a consistent as-of/effective-time contract.
5. **Source revision contract:** X05/v2 is current, v1 is historical; never select by arrival time.
6. **Retry verification:** r16/r17 are exact repeats; payment p-r07 is likewise one repeated capture.
7. **Identity conflicts handled:** same version with different payload triggers HOLD, never silent dedupe.
8. **Business key scope:** `(tenant,canonical_order_no)`, never drop tenant or include amount.
9. **Reference tenant/time authority:** customer C99 lookup runs against final Y/CUST-S1.
10. **Money units and payment model:** one full capture/PAID is a fixture assumption; production must version the contract.

### 16.2. Rule Cards and Metric Semantics Checklist

11. **Versioned rule catalog and owners:** R01–R11 predicates cannot mutate silently.
12. **Expected vs observed counts clear:** 16/14; 17 raw receipts never serve as the source denominator.
13. **Required field right:** 13/14, witness X06.
14. **Amount validity right:** 13/14, witness Y03 amount 0.
15. **Customer reference right denominator:** 12/13 non-null, witness Y05/C99.
16. **Duplicate business keys right members:** X/ORD-003 [X03,X04], 1 group / 2 affected / 1 extra.
17. **PAID capture presence separate:** 6/6 observed, PASS on that scope.
18. **PAID amount match separate:** 5/6, Y05 diff 10.
19. **Freshness by event time:** X 12m PASS, Y 45m FAIL, threshold 30m.
20. **Separate unknown/partial logic:** missing expected/ref/attempt never defaults to PASS or fabricates DATA_FAIL.

### 16.3. Individual Traceable Evidence Checklist

21. **R01 missing source evidence:** E01-Y07/E01-Y08 cite manifest refs, no phantom raw rows.
22. **R02 field evidence:** E02-X06→X06/v1,r07,/customer_id=NULL.
23. **R03 field evidence:** E03-Y03→Y03/v1,r12,/amount=0.
24. **R04 lookup evidence:** E04-Y05→Y05/v1,r14,CUST-S1 Y/C99 absent.
25. **R05 group evidence:** E05-X-ORD-003→X03/X04 and r03/r04.
26. **R07 cross-source evidence:** E07-Y05→order r14/payment p-r06.
27. **R09 source-metric evidence:** E09-Y→Y06/r15/event_time, age 45m / as-of 10:10.
28. **Compatible evidence counts per rule card:** 7 FAIL cards correspond to 8 witnesses.
29. **Locator/path/version integrity:** every raw receipt, JSON Pointer, and snapshot ID resolves to the right source UID/version.
30. **PASS carries coverage proof:** zero findings from an unexecuted job is never treated as PASS.

### 16.4. Storage and Publication Checklist

31. **Machine and human reports share one source of facts:** never maintain two divergent aggregate pipelines.
32. **Deterministically sorted evidence manifest:** versioned IDs, refs, counts, and per-object digests.
33. **Cryptographic checks never replace truth checks:** raw locator parity must pass before signing.
34. **Canonical serialization/digest policy:** separate encoding, hash algorithm, and signature envelope.
35. **Privacy/tenant ACL:** raw customer/payment details accessible only via restricted evidence refs with audited access.
36. **Execution attempts separate from quality outcomes:** INFRA/DEPENDENCY vs DATA_FAIL/UNKNOWN.
37. **Report immutable by as-of:** R1 is never overwritten by R2 backfills/corrections.
38. **HOLD on critical failure or broken evidence:** release effect is never masked by an average quality score.
39. **Complete incident/approval/audit trail:** owner, source-of-truth repair, replay, scoped/expiring exceptions.
40. **Consumer reconciliation before closure:** remediated data, reports, and downstream consumers must align.

### 16.5. Human-Readable Final Summary Report

**QUALITY REPORT RPT-R1 — SYN_ORDERS (SYNTHETIC)**

| Field | Value |
|---|---|
| Business window | 2026-12-09 09:00–10:00 UTC. |
| Evaluation as-of | 2026-12-09 10:10 UTC. |
| Input snapshots | MAN-R1/ORD-S1/CUST-S1/PAY-S1, assumed FINAL. |
| Source expected/current | **16/14**; missing Y07,Y08. |
| Order physical/version/current | **17/15/14**; 2 verified retries, 1 superseded X05/v1. |
| Customer required | **13/14 PASS values**, X06 NULL ⇒ DATA_FAIL. |
| Positive amount | **13/14 PASS values**, Y03=0 ⇒ DATA_FAIL. |
| Reference match | **12/13**, Y05/C99 ⇒ DATA_FAIL. |
| Business keys | **13 distinct keys, 1 collision group** X/ORD-003 [X03,X04]. |
| Paid capture presence | **6/6 PASS** within observed PAID scope. |
| Paid amount agreement | **5/6**, Y05 order 330 / capture 320 ⇒ DATA_FAIL. |
| PAID order/capture totals | **1240/1230**, delta 10. |
| Raw/current order amount | **3270/2670**, delta 600 from retries/revision history. |
| Event freshness | X **12m PASS**, Y **45m FAIL**. |
| Rule execution | **11/11** verified outcome cards per fixture assumptions. |
| Quality outcomes | **4 PASS scope, 7 DATA_FAIL**. |
| Violation evidence | **8 typed objects**, IDs listed in the table below. |
| **Publication** | **HOLD**; resolve P0s and source completeness, preserve audit. |

### 16.6. Evidence Catalog Attached to the Report

| Evidence ID | Classification | Primary Witness | Raw/Ref/Derived Locator |
|---|---|---|---|
| E01-Y07 | Missing source identity | Y07 | MAN-R1 expected entry; absent ORD-S1. |
| E01-Y08 | Missing source identity | Y08 | MAN-R1 expected entry; absent ORD-S1. |
| E02-X06 | Required field | X06 customer NULL | ORD-S1 X06/v1, raw r07 `/customer_id`. |
| E03-Y03 | Invalid amount | Y03 amount 0 | ORD-S1 Y03/v1, raw r12 `/amount`. |
| E04-Y05 | Reference mismatch | Y05 customer C99 | Raw r14, CUST-S1 Y/C99 absent. |
| E05-X-ORD-003 | Business-key group | X03,X04 | Raw r03/r04 `/order_no`, scoped key X. |
| E07-Y05 | Payment reconciliation | Y05 delta 10 | Order r14 amount 330; capture p-r06 amount 320. |
| E09-Y | Source timeliness | Y latest Y06 age 45m | Raw r15 `/event_ts`, as-of 10:10. |

All IDs and locators in this table are **synthetic data**, presented to teach how to audit a report. They are **not** live resource links in a provisioned data store. In production, each locator must be backed by a **real resolver and access policy**, source/commit version, integrity digest, and retention policy.

### 16.7. Abbreviated Machine-Readable Example

```json
{
  "report_id": "RPT-R1",
  "report_format_version": "v1",
  "data_product": "SYN_ORDERS",
  "as_of_utc": "2026-12-09T10:10:00Z",
  "source_manifest_id": "MAN-R1",
  "source_snapshot_id": "ORD-S1",
  "reference_snapshot_id": "CUST-S1",
  "payment_snapshot_id": "PAY-S1",
  "rule_catalog_version": "DQ-RULES-V1",
  "source_expected_n": 16,
  "source_current_n": 14,
  "source_coverage": {
    "numerator": 14,
    "denominator": 16,
    "missing_uids": ["Y07", "Y08"]
  },
  "execution_summary": {
    "expected_rule_cards": 11,
    "committed_rule_cards": 11,
    "pass_scope_cards": 4,
    "data_fail_cards": 7,
    "not_evaluated_cards": 0
  },
  "evidence_summary": {
    "evidence_object_count": 8,
    "evidence_ids": [
      "E01-Y07",
      "E01-Y08",
      "E02-X06",
      "E03-Y03",
      "E04-Y05",
      "E05-X-ORD-003",
      "E07-Y05",
      "E09-Y"
    ],
    "manifest_ref": "restricted://synthetic/RPT-R1/evidence"
  },
  "money_summary": {
    "unit": "synthetic VND integer",
    "paid_order_amount": 1240,
    "captured_amount": 1230,
    "difference": 10
  },
  "publication_decision": "HOLD",
  "publication_reason_codes": [
    "CRITICAL_DATA_RULE_FAILED",
    "SOURCE_PRESENCE_INCOMPLETE"
  ],
  "artifact_digest": null,
  "signature_status": "NOT_SIGNED_IN_EXAMPLE"
}
```

This is **illustrative JSON**, not a published report artifact. `artifact_digest=null` and `NOT_SIGNED_IN_EXAMPLE` are stated explicitly so nobody mistakes the example for cryptographically signed evidence. A production report requires full per-card metrics and evidence details under schema v1, not just a condensed summary.

### 16.8. Five Post-Lesson Self-Check Questions

**Question 1.** Report R01 cites missing Y07/Y08 without a raw receipt. Can that still be called evidence-backed?

**Answer:** **Yes**, provided an authoritative manifest confirms expected Y07/Y08 and snapshot ORD-S1 was verified completely not to contain them. The evidence type is **EXPECTED_NOT_OBSERVED**, not a fabricated NULL raw field.

**Question 2.** The report has seven DATA_FAIL cards but eight evidence objects. Is there a contradiction?

**Answer:** **No.** R01 has two missing source identities and therefore two witnesses; the other six failed rules each have one group/record/comparison/source-level evidence object. Evidence count and rule card count operate at different grains.

**Question 3.** R03 has the right numerator 13 and denominator 14, yet raw link E03-Y03 points to Y04. Can the report be marked verified?

**Answer:** **No.** Accurate metrics cannot compensate for broken provenance. The validator must reject the raw locator, hold status at `EVIDENCE_INTEGRITY_FAILED/HOLD`, and fix/write an appropriate report revision.

**Question 4.** After backfilling Y07/Y08, can RPT-R1 be updated from 87.5% to 100%?

**Answer:** **No.** RPT-R1 is pinned to ORD-S1 as of 10:10. Backfilling creates ORD-S2 and report RPT-R2, carrying source/metric/evidence diffs while preserving R1 history.

**Question 5.** Does a verified SHA-256 report digest suffice to prove customer Y05 and payment amounts are accurate?

**Answer:** **No.** A digest verifies the integrity of the signed bytes, whereas customer-reference, business, and settlement truth require authoritative snapshots, domain semantics, and valid evidence links. Accuracy conclusions demand their own authority and comparison rules.

### 16.9. Ten-Step Memory Checklist

```text
1. Define entity grain, business key and expected source scope.
2. Lock source/ref/payment manifests, snapshots and as_of.
3. Verify raw receipt identities, retries and revisions.
4. Evaluate rules, denominators and typed outcomes.
5. Create record/manifest/group/reference/payment/SLA witnesses.
6. Resolve and cross-check all lineage paths and counts.
7. Build deterministic report cards and evidence manifest.
8. Verify canonical bytes, digests, privacy and approvals.
9. HOLD/RELEASE according to verified policy, retain history.
10. Correct/replay with source authority; publish R2 and diff.
```

### 16.10. Conclusion

**Building quality reports with traceable evidence** is far more than rendering a dashboard from `COUNT(*)` results. In **DATA_QUALITY**, learners must know **which number measures which population**, **how source/version keys differ from business keys**, **which defects are genuinely proven**, and **which manifest, record, field, reference, or payment backs each conclusion**.

The golden fixture has **16 expected source orders yet only 14 current**, even though **17 physical receipts** arrived. A trustworthy report clearly states **the two unarrived source identities Y07/Y08** while identifying **X06's missing customer, Y03's amount 0, Y05's reference and payment discrepancies, X03/X04's business-key collision, and Y source staleness of 45 minutes**. Even getting the numbers **4 PASS cards, 7 DATA_FAIL cards, and 8 evidence objects** right is not enough if the report uses wrong source locators, omits time coordinates, or fails to govern source snapshots and replay.

**Remember:** **A ratio is a result; a witness is evidence; a lineage chain explains why the result can be trusted; and a publication decision is valid only when evidence, rules, and approval authority are all verified.** Build reports from **independent manifest → canonical entities → rule outcomes → typed evidence → integrity validation → versioned publication decision**, keep historical reports immutable, and use **SQL/Java 17** to reconcile exact IDs, right denominators, and pinned points in time. That is the foundation for a **DATA_QUALITY** system capable of long-term investigation, continuous improvement, and audit.
