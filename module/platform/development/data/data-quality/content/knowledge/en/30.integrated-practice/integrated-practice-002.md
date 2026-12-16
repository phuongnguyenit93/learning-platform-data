# Defining Business Keys, Critical Data Elements, and Quality Objectives

## 1. Integrated Practice Context

In an e-commerce system, a data team often faces three deceptively simple questions:

1. **Which orders represent the same order?** A resent record, an amount update, two orders from two tenants sharing the same code, and two independent orders mistakenly assigned the same code must all be treated differently.
2. **Which fields are truly critical to business outcomes?** Some columns are merely for display, whereas others determine whether revenue is recognized, goods are shipped, refunds are processed, or the right customer is contacted.
3. **By which metric, on which population, and within what time limit is "good data" measured?** A dashboard showing "99% completeness" is insufficient if you do not know whether it counts physical receipts, logical orders, customers, or table cells.

This lesson belongs to the **Integrated Practice** chapter of **DATA_QUALITY**. Learners combine **data profiling**, *business key* identification, scoping **Critical Data Elements (CDE)**, setting **quality rules and objectives**, anomaly detection, monitoring, and hands-on practice with **SQL/Java**. The quality dimensions applied throughout are **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. None of these dimensions can be replaced by mere format checking.

### 1.1. Simulated Business Scenario

Suppose a platform named **ShopBridge (simulated)** receives data from:

- **Order API / CDC:** order headers from two tenants `A` and `B`; containing an immutable source order UID, business order number, customer, amount, status, and timestamp.
- **Payment gateway:** capture records for `PAID` orders; containing payment UID, merchant account, provider payment ID, link back to source order UID, and captured amount.
- **Customer master:** customer directory partitioned by tenant; used to verify that an order points to an existing customer in the appropriate reference snapshot.
- **Producer manifest:** list of expected order UIDs in a window, generated independently of the messages that actually arrived.
- **DATA_QUALITY evaluator:** SQL/Java checking source completeness, identity, business keys, CDEs, payment reconciliation, and freshness; recording evidence, classifying results, and making release decisions.

All IDs, customers, amounts, and timestamps in this lesson are **synthetic data**. Business rules and thresholds are likewise **assumptions for practice**, not universal regulations for every enterprise.

### 1.2. Required Learner Deliverables

After this lesson, learners must produce a verifiable set of documents and results:

1. **Business grain & key contract:** definition of each entity, source key, business key, uniqueness scope, version, and allowed mutation conditions.
2. **Data lineage & dependency map:** which source owns each field, who consumes it, and which snapshots must be final before evaluation.
3. **CDE register:** critical fields, business impact, risk level, owner, security classification, and priority.
4. **Rule catalog:** each predicate, dimension, grain, numerator, denominator, scope, `as_of`, threshold, severity, action, and evidence.
5. **Golden dataset & oracle:** hand-calculated figures independent of the implementation, including specific defective records.
6. **SQL and Java 17 checks:** reproducible code on synthetic data, checking exact identities and reconciling results.
7. **Quality gate & runbook:** HOLD/quarantine/review/backfill procedures, owner assignment, recovery verification, and publication.
8. **Exercises and answer key:** explaining why a ratio or a key is correct, rather than merely returning query outputs.

### 1.3. Logical Architecture

```mermaid
flowchart LR
    M["Producer manifest<br/>expected order UIDs"]
    O["Orders API / CDC<br/>versioned receipts"]
    C["Customer master<br/>reference snapshot"]
    P["Payment gateway<br/>capture receipts"]
    X["Canonicalization<br/>retry / revision / identities"]
    D["DQ rule engine<br/>SQL + Java 17"]
    G["Evidence + metrics<br/>snapshot / as-of / rule version"]
    R{"Release gate"}
    H["HOLD / quarantine<br/>incident + replay"]
    Y["Consumer orders<br/>finance / CRM / BI"]
    M --> D
    O --> X --> D
    C --> D
    P --> D
    D --> G --> R
    R -->|"Verified PASS"| Y
    R -->|"FAIL / unknown"| H
```

**Important:** the arrow from the manifest to the rule engine represents an **independent source of expectation**. If you only look at received events and set `expected=observed`, the system will never detect a message that failed to arrive at all.

### 1.4. Working Rules

- Never call `physical_receipt_id` the business key of an order.
- Never use `SELECT DISTINCT order_no` to "fix" duplicates before measuring.
- Never drop `NULL`/invalid rows from the denominator without disclosing them separately.
- Never use `MAX(ingested_at)` in place of freshness by event time.
- Never use tenant A's data as a reference for tenant B.
- Never treat an incomplete source or a failed evaluator as an implicit PASS.
- Never automatically pick one of two duplicate-key orders without resolution authority.
- If real data differs from the simulated contract, **adjust the business contract and rule version first**, never tweak SQL secretly to chase a "green" number.

## 2. Domain Analysis: Define Grain Before Setting Keys

### 2.1. Entities and Boundaries

| Data Product / Logical Table | Expected Grain | Authoritative Source | Primary Purpose |
|---|---|---|---|
| `order_header_current` | **One active source order UID** at the snapshot. | Order API / CDC. | Order status, customer, amount, fulfillment processing. |
| `order_header_versions` | One `(tenant,source_order_uid,source_revision)`. | Order event log/CDC. | Replay, audit, correction. |
| `order_receipts` | One physical delivery attempt. | Broker/ingest gateway. | At-least-once, retry/duplicate delivery metrics. |
| `order_line` | One `(tenant,source_order_uid,line_uid)`. | Order details. | SKU, quantity, line-level amount. |
| `payment_capture_current` | One capture verified by provider ID. | Payment gateway. | Reconciling collected cash, not inferred from order status. |
| `customer_master` | One customer within tenant and reference snapshot. | Customer domain. | Referential integrity, owner/customer enrichment. |
| `expected_order_manifest` | One expected source order UID per tenant/window. | Producer control plane. | Proving source completeness. |
| `dq_evaluation_result` | One rule×scope×input snapshots×rule version×as-of. | DQ control plane. | Quality evaluation evidence and publication gate. |

An **order header** is not an **order line**: if an order has three item lines, three rows in the line table are not three duplicate orders. A **payment capture** is not an **order**: an order may have multiple captures/refunds in real systems; this simulated lesson assumes a single capture per `PAID` order to illustrate reconciliation, then explains how to generalize.

### 2.2. Source Keys, Business Keys, and Surrogate Keys

| Key Type | Example | What Does It Prove? |
|---|---|---|
| Physical receipt | `receipt_id=r-A02-retry` | One message delivery attempt; a retry gets a new receipt ID. |
| Source order identity | `(tenant=A,source_order_uid=A02)` | One order object at the source. |
| Source revision | `(A,A05,revision=2)` | Newer version of the same source order. |
| **Business key** | `(tenant=A,canonical_order_no=ORD-002)` | Order number identifier per business contract. |
| Order-line key | `(tenant,source_order_uid,line_uid)` | One line item of an order, not the order header. |
| Payment business key | `(provider,merchant_account,provider_payment_id)` | One capture within the provider's identifier namespace. |
| Source-independent entity key | `approved_global_order_id`, if any | Can link the same entity across systems after reconciliation. |
| Database surrogate | Auto-increment `order_row_id` | Protects only row identity inside the DB; does not prove business uniqueness. |

In this lesson, the **business-key rule for an order header** is:

\[
K_{\mathrm{order}}
=\left(\mathrm{tenant\_id},
\mathrm{canonical\_order\_no}\right).
\]

Conditions: `order_no` is unique only **within each tenant**, has the form `ORD-[0-9]{3}`, and **must not change when amount/status/customer changes**. `source_order_uid` is also immutable within a tenant; a new revision keeps the same UID and business key.

Two current rows with **different source order UIDs** sharing the same `K_order` constitute a **business-key collision**. They must be investigated; you must not assume both represent the same real entity and delete either record.

### 2.3. Do Not Include Volatile Fields in a Business Key

Suppose `A05` has amount 80 in revision 1 and amount 90 in revision 2, while order number stays `ORD-005`. If you use `(tenant,order_no,amount)`:

- A valid revision looks like a brand-new entity.
- Two independent orders sharing `order_no` with different amounts slip past the uniqueness rule.
- A business value correction changes the join key downstream.

**Amount, status, `customer_name`, `shipping_address`, and ingestion time** are not identity components in this contract. If another domain uses a complex immutable composite key, document the business authority and version the key policy before implementation.

### 2.4. Tenant Scope and Cross-Source Mapping

`A/ORD-001` and `B/ORD-001` are two **distinct** keys under the contract. A SQL query doing `GROUP BY order_no` alone will report false duplicates. If the company later integrates ERP+CRM, adding or dropping `source_system` must not be arbitrary either: two sources might mirror the same order or operate separate namespaces.

When cross-source uniqueness is needed, build a mapping:

```text
(source_system,source_entity_id)
      → approved_global_order_id
authority,confidence/evidence,valid_from,version
```

Never merge two source IDs merely because their strings look alike. A fuzzy match requires a reviewed threshold and provenance; it does not automatically become a deterministic business key.

### 2.5. Order Number Normalization Rule

To avoid SQL/Java discrepancies, this lesson uses **simulated policy KEY_V1**:

```text
Input       Canonical   Validation
"ORD-002"   ORD-002     VALID
" ord-002 " ORD-002     VALID after strip + uppercase ROOT
"ORD 002"   —           INVALID_FORMAT
""          —           INVALID_BLANK
NULL        —           INVALID_MISSING
```

Requiring `ORD-[0-9]{3}` is a **format rule**, not a general definition of business identity. NFKC, Unicode whitespace, locale-specific case folding, and stripping hyphens can collapse two distinct codes; extending beyond ASCII requires a shared normalization contract and golden Unicode tests across SQL and Java.

### 2.6. Rules for Payment and Joining to Order

A payment capture is identified by:

\[
K_{\mathrm{payment}}
=\left(\mathrm{provider},
\mathrm{merchant\_account},
\mathrm{provider\_payment\_id}\right).
\]

`provider_payment_id` is not necessarily unique across all providers/merchants. Payment references order via:

```text
(tenant_id,source_order_uid)
```

**Do not join payment solely by `order_no` when source order numbers are duplicated.** If both `A02` and `A04` have `ORD-002`, joining on the business key will multiply or misattribute captures. Payment needs a stable source-order link verified by the source.

In real data involving partial captures, multi-currency, refunds, and chargebacks, reconciliation must track **net authorized/captured/refunded state** and cutoffs. This lesson deliberately simplifies to **one full capture per PAID order**, all in VND with no refunds; never apply `paid_order_amount=single_payment_amount` outside those assumptions.

## 3. Identifying Critical Data: The CDE Register

### 3.1. What Is a CDE and Why Not Select Every Column?

A **Critical Data Element** is a field or group of fields with high enough impact on operations, finance, compliance, privacy, or key decisions to require a dedicated owner, control level, and evidence. A field being **schema-required** does not automatically make it a CDE; conversely, a field optional in some flows may still be critical in payment workflows.

Examples:

- Missing `customer_id` can prevent contacting the right person or mislink a customer.
- Wrong `order_amount` can distort receivable amounts, revenue reporting, reconciliation, and refunds.
- Duplicate or mutated `source_order_uid` breaks lineage and can multiply orders across systems.
- Wrong `event_ts` makes freshness and reporting period cutoffs unreliable.
- `ui_card_color` or an optional display label typically does **not** carry the same impact level.

### 3.2. Impact-Driven CDE Selection Method

Hold a workshop with **product owner, source owner, data steward, BI/finance, operations, security, and DQ engineer**. For each candidate field:

1. Record the **business decision or transaction** relying on the field.
2. Record the **consequences** if NULL, wrong, stale, duplicated, or inconsistent across systems.
3. Identify the **authoritative source**, downstream consumers, and business definition.
4. Record the **check denominator** and its grain; e.g., customer ID at header grain, payment amount at capture grain.
5. Score **impact severity, consumer exposure, and expected failure likelihood** on an internal scale.
6. Review regulatory/privacy/security controls if applicable, without guessing laws from column names alone.
7. Prioritize initial rollout, confirm owner, and set release-blocking severity.

An **illustrative prioritization formula**, not a mandatory industry standard:

\[
\mathrm{PriorityScore}=I\times E\times L,
\]

where `I` is impact (1–5), `E` is affected consumer exposure (1–5), and `L` is expected likelihood of occurrence (1–5). The result **only ranks investigation and resource allocation**, never replacing a DQ quality score or release threshold.

### 3.3. Candidate CDE Table and Illustrative Scores

| Field / Combination | Business Impact When Wrong | I | E | L | Score | Priority |
|---|---|---:|---:|---:|---:|---|
| `(tenant_id,source_order_uid)` | Cannot properly link revisions/payments. | 5 | 5 | 3 | **75** | P0 |
| `(tenant_id,order_no)` | Duplicate order numbers, wrong fulfillment, miscounted orders. | 5 | 5 | 3 | **75** | P0 |
| `(tenant_id,customer_id)` | Missing/wrong buyer, misattributed customer. | 5 | 4 | 3 | **60** | P0 |
| `payment→source_order_uid` | Money booked to wrong order, broken reconciliation. | 5 | 5 | 3 | **75** | P0 |
| `order_amount,currency` | Wrong revenue/reconciliation/collection. | 5 | 5 | 2 | **50** | P0 |
| `captured_amount,currency` | Collected amount wrong or mismatches order. | 5 | 5 | 2 | **50** | P0 |
| `order_status` | Mis-shipped orders, wrong PAID reconciliation. | 4 | 4 | 3 | **48** | P1 |
| `event_ts` | Wrong reporting period/freshness. | 4 | 4 | 3 | **48** | P1 |
| `source_revision/source_commit` | Stale version picked, broken CDC replay. | 5 | 4 | 2 | **40** | P1 |
| `optional_display_label` | Suboptimal UI display, minimal financial impact. | 1 | 2 | 2 | **4** | P3 |

These scores are **workshop assumptions to practice the methodology**; when an enterprise has incident data, failure costs, applicable regulations, and real consumer counts, calibrate accordingly. Do not blindly apply P0/P1 defaults across all products in every organization.

### 3.4. Binding CDEs to Specific Rules

| CDE | Dimension(s) to Check | Example Rule | Decision Owner | Evidence |
|---|---|---|---|---|
| Source order UID | Completeness, uniqueness, consistency | Expected IDs all present; UID/version stable. | Order producer | Manifest, source UID, CDC LSN. |
| Business order number | Validity, uniqueness | Regex, canonical key, zero duplicate groups per tenant. | Order domain owner | Member IDs of collision groups. |
| Customer ID | Completeness, validity, accuracy/reference | NOT NULL and exists in tenant customer master. | Customer/order steward | A03, B03, reference snapshot. |
| Amount, currency | Validity, accuracy/consistency | Amount >0; valid currency domain; reconcile PAID capture. | Finance/payments | A06, B03, amount diff. |
| Status | Validity, consistency | Status follows transition contract; PAID has matching capture. | Order operations | Order state and payment links. |
| Event time | Timeliness, validity | No unreasonable future skew; latest valid event age≤SLA. | Source SRE/ingest | Last event time by tenant. |
| Payment ID | Uniqueness, validity | Unique per provider+merchant scope, exact retry dedupe. | Payments owner | Payment UID/digest. |
| Source manifest | Completeness, timeliness | Final expected IDs/counts by cutoff; all partitions complete. | Producer control plane | Manifest ID, signed/final state. |

**Defining "accuracy" requires an authoritative reference source.** You cannot conclude an amount is "accurate in reality" merely because it is greater than 0; `amount>0` is only a validity rule. When payment capture is verified and matches the payment contract, reconciliation verifies **consistency and supports accuracy evaluation**, though real-world generalization still requires handling fees, refunds, timing, and authority.

### 3.5. Privacy, Sensitive Data, and Access Control

`customer_id`, payment details, and identifiers can link to individuals. A CDE register needs:

- **Classification** determined by privacy/security owners; never assume every hashed key is non-sensitive.
- Access permissions scoped by tenant, service principal, and purpose.
- Restricted evidence refs instead of logging raw PII and payment payloads to every dashboard.
- Retention, encryption, and deletion/erasure workflows aligned with applicable regulations.
- Audit trail of who edits rules, approves exceptions, or decides duplicate merges.

An instructional document may use synthetic customer IDs like `C01/C99` for illustration, whereas production should use masked/opaque IDs and reconcile inside secured enclaves.

## 4. Golden Fixture: Synthetic Data for Exact Verification

### 4.1. Scope, Window, and Snapshots

```text
dataset                     = ShopBridge synthetic order headers
tenants                     = A, B
business window             = [2026-12-09T09:00:00Z,10:00:00Z)
evaluation as_of            = 2026-12-09T10:15:00Z
manifest                    = MAN-S1, FINAL
order snapshot              = ORD-S1, FINAL
payment snapshot            = PAY-S1, FINAL
customer reference snapshot = REF-S1, FINAL
expected logical order IDs  = A01..A06 + B01..B06 (12)
canonical observed orders   = A01..A06 + B01..B05 (11)
missing expected ID         = B06
raw order receipts          = 14
source event/version tuples = 12
superseded revision         = A05/v1
verified exact retries      = 2
payment capture logical IDs = 5
payment physical receipts   = 6 (one verified retry)
currency                    = VND, synthetic integer units
```

Manifest `MAN-S1` is **assumed independently verified** by the producer, confirming 12 source order UIDs must exist in scope. If a real manifest is unavailable, never generate 12 from the observed table and declare source PASS; use `UNKNOWN_EXPECTED/NOT_EVALUATED`.

As-of `10:15Z` restricts only which receipts/snapshots are considered visible. It **does not** retroactively edit a late row to make historical results "already present earlier." In production, commit visibility or source snapshot IDs are needed, not just checking payload `ingested_at<=as_of` when backfills can write past timestamps.

### 4.2. Current Order Headers

| Tenant | Source order UID | Order no | Customer | Synthetic VND Amount | Status | Event time UTC | DQ Observation |
|---|---|---|---|---:|---|---|---|
| A | A01 | ORD-001 | C01 | 100 | PAID | 09:05 | Passes single-record rules. |
| A | A02 | ORD-002 | C02 | 200 | PAID | 09:10 | Shares business key with A04. |
| A | A03 | ORD-003 | **NULL** | 300 | NEW | 09:15 | **Required customer missing**. |
| A | A04 | ORD-002 | C04 | 250 | PAID | 09:20 | **Business-key duplicate A/ORD-002**. |
| A | A05/v2 | ORD-005 | C05 | 90 | NEW | 09:25 | v2 supersedes v1 amount 80, same key. |
| A | A06 | ORD-006 | C06 | **−10** | NEW | 09:55 | **Amount invalid (≤0)**; latest A. |
| B | B01 | ORD-001 | C01 | 150 | PAID | 09:07 | Different tenant, not duplicate of A/ORD-001. |
| B | B02 | ORD-002 | C02 | 220 | NEW | 09:12 | Passes single-record rules. |
| B | B03 | ORD-003 | **C99** | 330 | PAID | 09:18 | **Customer reference missing**. |
| B | B04 | ORD-004 | C04 | 400 | NEW | 09:30 | Passes single-record rules. |
| B | B05 | ORD-005 | C05 | 500 | NEW | 09:35 | Latest B, **stale** at 10:15. |
| B | **B06** | — | — | — | — | — | **Expected but not received**. |

Note: this table is the **current logical view**: A05 is shown at revision 2; raw receipts also contain A05/v1. Do not treat A05/v1 and v2 as two orders. B06 has **no payload** in the source snapshot: do not claim its customer, amount, or status is invalid; what is known is **an expected source order UID is missing**.

### 4.3. Details of the 14 Raw Order Receipts

| Receipt | Logical order / version | Amount | Type |
|---|---|---:|---|
| r01 | A01/v1 | 100 | Original. |
| r02 | A02/v1 | 200 | Original. |
| r03 | A03/v1 | 300 | Original. |
| r04 | A04/v1 | 250 | Original, business collision with A02. |
| r05 | A05/v1 | 80 | Historical source revision. |
| r06 | A05/v2 | 90 | New authoritative revision, same key. |
| r07 | A06/v1 | −10 | Original, amount invalid. |
| r08 | B01/v1 | 150 | Original. |
| r09 | B02/v1 | 220 | Original. |
| r10 | B03/v1 | 330 | Original. |
| r11 | B04/v1 | 400 | Original. |
| r12 | B05/v1 | 500 | Original. |
| r13 | A02/v1 | 200 | Verified exact retry of r02. |
| r14 | B03/v1 | 330 | Verified exact retry of r10. |

Thus **14 physical receipts → 12 event/version tuples** after collapsing two exact retries → **11 authoritative current logical orders** after superseding A05/v1. Never use `14/12` as source presence coverage.

Conservation:

\[
14=12+2,\qquad12=11+1,\qquad12=11+1.
\]

The three equations correspond to **raw vs versions**, **versions vs current**, and **expected source IDs vs observed current+missing**. Having `11+1` on the right-hand side of two equations does not mean "the old revision is a missing source order": one is version history, the other is B06 not yet arrived.

### 4.4. Customer Reference Snapshot

In `REF-S1`, each tenant has **C01,C02,C03,C04,C05,C06**. `C99` **does not exist** in tenant B. The reference is assumed **FINAL** and valid at business-effective time; if the reference were not final, you must not assign `INVALID_CUSTOMER_REFERENCE` to B03.

```text
Tenant A reference keys: C01 C02 C03 C04 C05 C06
Tenant B reference keys: C01 C02 C03 C04 C05 C06

A03 customer=NULL          → FAIL required customer.
B03 customer=C99           → FAIL referential integrity.
All other non-null customers → MATCH under tenant scope.
```

Here `A03` does not belong to the denominator of **reference match rate among non-null customer IDs**; it belongs to the denominator of **required customer completeness**. If you want a metric for "has a valid customer and matching reference" across all current orders, define a **new composite metric** with denominator 11 and the union of invalid IDs, without conflating the previous rates.

### 4.5. Payment Capture Snapshot

Assume at the current state there are **5 PAID orders**, each with exactly one capture, no partial captures/refunds/fees, all in VND.

| Payment UID | Tenant | Source order UID | Provider payment ID | Captured amount | Order amount | Comparison |
|---|---|---|---|---:|---:|---|
| P-A01 | A | A01 | G-A101 | 100 | 100 | MATCH. |
| P-A02 | A | A02 | G-A102 | 200 | 200 | MATCH. |
| P-A04 | A | A04 | G-A104 | 250 | 250 | MATCH (despite duplicate business order no). |
| P-B01 | B | B01 | G-B101 | 150 | 150 | MATCH. |
| P-B03 | B | B03 | G-B103 | **320** | **330** | **MISMATCH +10**. |

Raw payments have **6 physical receipts** because `P-B03` was delivered twice identically. After canonicalization there remain **5 logical captures**. Do not add the repeated 320 into collected revenue. Payment joins via **(tenant,source_order_uid)**, not via order number.

\[
\begin{aligned}
\mathrm{PaidOrderAmount}&=100+200+250+150+330=\boxed{1030},\\
\mathrm{CapturedAmount}&=100+200+250+150+320=\boxed{1020},\\
\mathrm{Difference}&=1030-1020=\boxed{10}.
\end{aligned}
\]

Order amount across all **11 current orders** (including NEW and negative A06) is:

\[
\begin{aligned}
\mathrm{CurrentA}&=100+200+300+250+90-10=930,\\
\mathrm{CurrentB}&=150+220+330+400+500=1600,\\
\mathrm{CurrentAll}&=\boxed{2530}.
\end{aligned}
\]

Raw order receipts contain A05/v1 amount 80, plus A05/v2 amount 90, retry A02 amount 200, and retry B03 amount 330:

\[
\mathrm{RawOrderAmount}
=2530+80+200+330=\boxed{3140}.
\]

**Do not take `3140−2530=610` as business order amount duplication**: 610 consists of historical revision 80 and two transport retries 530, and excludes the A02/A04 business collision story. Each category needs its own metric and handling.

### 4.6. Hand Checks Before Writing SQL

| Check Item | Verified Result |
|---|---|
| Expected source order UIDs | **12** = 6 A + 6 B. |
| Current observed order UIDs | **11** = 6 A + 5 B. |
| Missing expected | **B06** (1). |
| Raw order receipts | **14**; 2 verified retries, 1 superseded revision. |
| Source presence coverage | **11/12 ≈ 91.67%**. |
| Customer required | **10/11 ≈ 90.91%**, A03 NULL. |
| Positive amount | **10/11 ≈ 90.91%**, A06 = −10. |
| Customer reference among non-NULL | **9/10 = 90%**, B03/C99 unmatched. |
| Scoped business key distinct count | **10 distinct** across 11 current orders. |
| Duplicate groups / affected / extra | **1 / 2 / 1** = A/ORD-002 → A02,A04. |
| PAID capture presence | **5/5 = 100%**, but amount match only **4/5 = 80%**. |
| Paid order amount vs captured | **1030 vs 1020**, delta **10**. |
| Event freshness A | Last 09:55, as-of 10:15 → **20 minutes**, PASS if limit 30. |
| Event freshness B | Last 09:35, as-of 10:15 → **40 minutes**, FAIL if limit 30. |

This is the **independent golden oracle** separate from the code below. When an implementation outputs something different, investigate the source/logic rather than arbitrarily altering golden numbers to make tests "green."

## 5. Setting Quality Objectives From CDEs and Business Decisions

### 5.1. Distinguishing Objectives, Measurements, and Release Thresholds

Every quality requirement should answer seven questions:

1. **Who needs the data and for what decision?** E.g., accounting needs to reconcile captured amounts of `PAID` orders.
2. **What is the observation unit (grain)?** Header, current source order, capture, or batch/window?
3. **What are the time scope and cutoff?** `[09:00,10:00)`, `as_of=10:15Z`, is manifest final?
4. **What are the numerator and denominator?** Records, expected IDs, key groups, captured payments, or elapsed minutes?
5. **Is the source of truth verified?** Are customer reference `REF-S1` and payments `PAY-S1` final?
6. **What are the target and severity?** `>=99.9%`, `0 duplicate groups`, `<=30m`; P0/P1/WARN.
7. **What happens if missed or unevaluable?** HOLD, quarantine, alert, risk exception, retry, or reference readiness.

Separate:

- **SLI/metric:** actual measurement (e.g., `11/12 ≈ 91.67%`).
- **Objective/target:** business-approved quality target (e.g., `>=99.5%`).
- **Release gate:** decision rule blocking release if P0 fails.
- **SLO monitoring period:** evaluation cadence/window, typically longer than one snapshot.
- **Exception policy:** who is authorized to accept risk within a scope, for how long, and for which consumers.

For example, `>=99.5%` on **12 expected orders** effectively requires **12/12** when only integer counts exist; one missing record yields 91.67%. Never lower a threshold because the population is small without a domain owner's decision. You can pair **absolute guardrails** (zero missing for settlement) alongside relative ratios.

### 5.2. Proposed Rule Catalog for the Lesson

The thresholds below are **illustrative thresholds assumed approved for this case**, not automatically representative of enterprise policy:

| Rule | Dimension / CDE | Population and Measurement | Target | Golden | Conclusion |
|---|---|---|---|---|---|
| **R01 SOURCE_PRESENCE** | Completeness / source UID | Canonical expected IDs observed / expected manifest IDs. | **≥99.5%**, P0 | **11/12 = 91.67%** | FAIL, B06 missing. |
| **R02 CUSTOMER_REQUIRED** | Completeness / customer ID | Observed current headers with customer ID / observed current headers; report expected coverage separately. | **≥99.9%**, P0 | **10/11 = 90.91%** | FAIL, A03 NULL. |
| **R03 AMOUNT_POSITIVE** | Validity / amount | Current observed headers with amount>0 / current observed headers. | **≥99.9%**, P0 | **10/11 = 90.91%** | FAIL, A06 = −10. |
| **R04 CUSTOMER_REFERENCE** | Consistency/reference / customer ID | Non-null IDs matching tenant customer master / all non-null IDs; final reference. | **≥99.5%**, P0 | **9/10 = 90%** | FAIL, B03/C99. |
| **R05 ORDER_KEY_UNIQUE** | Uniqueness / (tenant,order_no) | Duplicate key group count = 0; report extra/affected separately. | **0 groups**, P0 | **1 group** | FAIL, A02/A04. |
| **R06 PAID_CAPTURE_PRESENT** | Completeness / paid-order payments | PAID source order UIDs with canonical capture / PAID source order UIDs. | **100%**, P0 | **5/5 = 100%** | PASS on observed paid scope. |
| **R07 PAID_AMOUNT_MATCH** | Consistency/accuracy support / paid amount | PAID source order UIDs with captured amount=order amount / PAID source order UIDs. | **100%**, P0 | **4/5 = 80%** | FAIL, B03 delta 10. |
| **R08 EVENT_FRESHNESS** | Timeliness / event time | `as_of−MAX(valid event_ts)` by tenant. | **≤30m**, P1 | A **20m** / B **40m** | A PASS, B FAIL. |
| **R09 IDENTITY_INTEGRITY** | Validity/consistency / event UID, revision | Same event/version payload conflicts = 0; authorized current revision and key invariant valid. | **0 conflicts**, P0 | **0** | PASS on verified input. |
| **R10 PAYMENT_ID_UNIQUE** | Uniqueness / provider payment key | Distinct payment business keys per canonical capture, retries excluded. | **0 duplicate groups**, P0 | **0** | PASS for `PAY-S1`. |

**Two points about R06 and R07:** they are computed on **5 observed PAID orders** in the verified snapshot, so R06 can PASS **within the observed PAID scope**. However, because the source manifest is still missing B06, the overall run **must not** advertise "all PAID orders at the source collected full payment": B06's status is unknown. If the gate requires **full source completeness** before declaring R06 across the entire population, record `PASS_OBSERVED_SUBSET/NOT_FULLY_PROVEN` and HOLD global release. R07 already has B03 violating, so FAIL is proven immediately.

### 5.3. Core Metrics and Exact Formulas

\[
\begin{aligned}
\mathrm{SourceCoverage}
&=\frac{\#\mathrm{expected\ source\ IDs\ present}}
{\#\mathrm{expected\ source\ IDs}}
=11/12;\\
\mathrm{CustomerRequiredCoverage}
&=\frac{\#\mathrm{current\ observed\ with\ customer}}
{\#\mathrm{current\ observed}}
=10/11;\\
\mathrm{PositiveAmountRate}
&=\frac{\#\mathrm{current\ observed\ with\ amount>0}}
{\#\mathrm{current\ observed}}
=10/11;\\
\mathrm{ReferenceMatchRate}
&=\frac{\#\mathrm{nonNULL\ customers\ matched}}
{\#\mathrm{nonNULL\ customers}}
=9/10;\\
\mathrm{PaidAmountMatchRate}
&=\frac{\#\mathrm{observed\ PAID\ with\ equal\ capture}}
{\#\mathrm{observed\ PAID}}
=4/5.
\end{aligned}
\]

**Do not replace `R02=10/11` with `10/12` without renaming the metric.** `10/12` would be current observed records with a customer divided by expected source IDs; it mixes **source absence** and **field completeness**, suitable for a composite coverage metric yet **different** from "customer-required among received records." If reporting both, state each purpose explicitly.

### 5.4. One Violation Can Relate to Multiple Quality Dimensions

- `A03.customer_id=NULL`: violates **completeness** of the customer CDE; lacks information to score referential match for A03.
- `B03.customer_id=C99`: field **has a value**, so it PASSES required-field, yet FAILS **referential integrity** when `REF-S1` is final; may also reflect an accuracy defect requiring source investigation.
- `A06.amount=-10`: violates **validity** (`amount>0`); no evidence yet on whether it is the true payable amount.
- `A02/A04.order_no=ORD-002`: violates **uniqueness** at order-header grain; both current source UIDs must be retained as evidence.
- `B03.order amount 330, capture 320`: violates **consistency/reconciliation**; do not assert which of order source or gateway is right without checking authority.
- `B05.event_ts=09:35` and as-of 10:15: **freshness FAIL** per 30m event-time source liveness SLA; do not infer every order in tenant B is defective.
- `B06 missing`: **source presence incomplete**; do not assign invalid amount/customer/status to B06 when its payload has not arrived.

A data product can PASS R10 payment ID uniqueness yet FAIL R07 payment amount reconciliation. **Dimensions do not substitute for one another.**

### 5.5. "Accuracy" Is Not Proven by Regex or Self-Inferred Ratios

In this case, B03's amount is 330 on the order and 320 on the capture. They are **inconsistent**. Determining **which side is accurate** requires:

1. Authoritative payment gateway settlement/source commit record.
2. Order pricing/discount/refund/business state at capture time.
3. Currency, fees, tax, rounding, and capture count per contract.
4. Revision and effective time of each side.

If you only know the two sources differ by 10, the safe conclusion is `RECONCILIATION_MISMATCH`, never silently changing order 330→320 or payment 320→330. Accuracy rules require an **authoritative reference** and an approved comparison method.

### 5.6. Priority, Severity, and Escalation Levels

A practical policy:

| Severity | Example Conditions | Action |
|---|---|---|
| **P0/CRITICAL** | Expected source IDs missing; business key collision; negative money; required customer missing; capture mismatch in settlement systems. | HOLD critical release; quarantine/triage; contact owner; replay after correction. |
| **P1/HIGH** | Source freshness exceeds 30m while downstream windows still have buffering mechanisms. | Alert on-call, triage producer/ingest, HOLD if SLA release is mandatory. |
| **P2/WARN** | Optional display attribute missing, no impact on core decisions. | Alert or backlog item; do not auto-quarantine entire product. |
| **UNKNOWN/NOT_EVALUATED** | Reference not final, evaluator timeout, source manifest unavailable. | HOLD per dependency policy; do not fabricate DATA_FAIL. |

A P0 target on an **observed subset** can conclude FAIL as soon as a witness exists, whereas **whole-scope PASS requires a complete source manifest** and finished evaluation. In the golden set, R01–R05 and R07 already have proven violations; the global run is therefore **HOLD**, even though other rules PASS.

### 5.7. Define Acceptance Criteria Before Running

An **acceptance contract** for learners to verify against:

```yaml
context:
  business_window_start_utc: "2026-12-09T09:00:00Z"
  business_window_end_exclusive_utc: "2026-12-09T10:00:00Z"
  evaluation_as_of_utc: "2026-12-09T10:15:00Z"
  tenant_scope: ["A", "B"]
  order_snapshot: "ORD-S1"
  payment_snapshot: "PAY-S1"
  customer_reference_snapshot: "REF-S1"
  source_manifest: "MAN-S1"
  all_snapshots_final: true
  normalization_rule: "KEY_V1"
rules:
  source_presence_min_ratio: 0.995
  required_customer_min_ratio_on_observed: 0.999
  positive_amount_min_ratio_on_observed: 0.999
  customer_reference_min_ratio_on_nonnull: 0.995
  duplicate_scoped_order_key_groups_max: 0
  paid_capture_presence_min_ratio_on_observed_paid: 1.0
  paid_capture_amount_match_min_ratio_on_observed_paid: 1.0
  visible_event_freshness_max_minutes: 30
  source_event_payload_conflicts_max: 0
  payment_key_duplicate_groups_max: 0
publication:
  required_critical_rules: "all"
  failed_or_unverified_critical_result: "HOLD"
  exception_requires_signed_scope_and_expiry: true
```

This is **illustrative YAML content**, not a configuration file created in the workspace or a production config. Modifying thresholds requires a dedicated rule registry/version and access controls.

### 5.8. On Small Samples, Rates Are Easily Misread

`R02=10/11=90.91%` on 11 orders does not reflect quality across an entire quarter. A single defective record drops the rate by 9.09 percentage points. For real data with millions of records:

- Track both **absolute counts and rates**.
- Segment by tenant/source/business criticality to avoid averages hiding small tenants.
- Track across multiple windows and check denominator confidence if sampling.
- For P0 uniqueness or payment mismatches, enforce **zero-tolerance** regardless of tiny percentage rates.
- If using CI/sampling, disclose the sampling design; never treat "0 errors in sample" as exact proof.

In this lesson, the oracle is exact over the **entire observed fixture**, with no sampling error. However, **missing expected source B06** still renders a whole-source PASS verdict unsubstantiated.

## 6. Deliverable Package: Data Contract, Ownership, and Control Cycle

### 6.1. Signable Business-Key Contract

| Field | Specification |
|---|---|
| Entity | Order header. |
| Grain | One active current source order UID per tenant at the authoritative source snapshot. |
| Source identity | `(tenant_id,source_order_uid)`. |
| Version identity | `(tenant_id,source_order_uid,source_revision)`. |
| Business key | `(tenant_id,canonical_order_no)`. |
| Immutable | `source_order_uid` and canonical order number do not change across normal revisions. |
| Normalization | `KEY_V1`: strip, uppercase ROOT, pattern `ORD-[0-9]{3}`. |
| Uniqueness scope | One current order per tenant + canonical order number. |
| Corrections | Amount/status may be updated via source revision; rekeying requires an authorized alias/history workflow. |
| Tombstone/reuse | Per business lifecycle policy; never auto-release keys on delete unless permitted by contract. |
| Evidence | Source commit/LSN, raw receipt IDs, payload digest, canonical UID/revision, source snapshot. |
| Owner | Jointly approved by Order domain owner and source platform owner. |

**Do not let `Map.put(businessKey,order)` overwrite A02 when encountering A04.** The DQ detector must preserve both source identities to report a collision; a business resolver needs source-of-truth evidence and approval before deciding to merge, reissue, or cancel.

### 6.2. Abbreviated CDE Register

```text
cde_id,entity,field_or_composite_key,business_definition
data_type,nullable,allowed_values_or_format,unit
business_grain,uniqueness_scope,immutability_contract
source_of_truth,consumer_criticality,privacy_class
dimension,rule_id,target,severity,owner
source_snapshot_or_reference_dependency
evaluation_cadence,release_gate,exception_policy
```

In practice, every CDE needs a **testable business description**. "Valid order" is not specific enough; `amount>0 on canonical current order headers` is testable, though it checks only validity. "Customer exists" must specify **tenant scope and reference as-of**.

### 6.3. Simple RACI

| Activity | Accountable | Responsible | Consulted |
|---|---|---|---|
| Defining business order identity and reuse/rekey | Order domain owner | Order steward | API/CDC engineer, finance. |
| Customer reference finality | Customer domain owner | Customer master team | Security, order steward. |
| Amount capture reconciliation | Finance/payments owner | Payments engineering | Order owner, data platform. |
| Source manifest completeness | Producer/service owner | Producer + ingestion engineers | DQ engineer. |
| Rule SQL/Java and result evidence | DQ platform owner | DQ engineer | Domain owners, SRE. |
| Incident triage, HOLD/release exception | Data product owner | On-call/data operations | Finance/security/consumer owners. |

**"Who writes SQL?" is not the same as "who has authority over truth?"** Data engineers may implement rules, but business owners must sign off on key definitions, CDEs, and tolerances. A P0 monetary exception requires clear authority rather than arbitrary decisions in code.

### 6.4. Evaluation Schedule and Evidence

Example for hourly windows:

```text
09:00–10:00  producer creates source orders
10:00       business window closes
10:10       expected manifest and reference/payment snapshots due
10:15       DQ evaluation fixed as_of
10:20       preliminary gate decision and incidents
10:30       business consumer publication deadline
afterwards  authorized late/backfill corrections → new evaluations
```

The `10:10/10:20/10:30` milestones are **practice assumptions**; do not infer from the fixture that real systems follow this exact schedule. If manifests/refs are not final at 10:15, dependent quality rules must return `NOT_EVALUATED_DEPENDENCY` or HOLD; never turn a missing reference into data-invalid.

### 6.5. Minimum Artifacts of an Evaluation Run

1. `evaluation_run_id` pinned to exact source snapshots/manifests and rule version.
2. `expected_source_ids_ref` or signed count + partition manifest.
3. `physical_receipts_n,canonical_version_rows_n,current_order_n` and identity exceptions.
4. `per-CDE rule result` with numerator/denominator, units, and witness IDs.
5. Separate `source_presence_coverage` and `rule_evaluation_coverage`.
6. `business-key collision members`, not just group count.
7. `payment reconciliation differences` by source order UID and currency.
8. `freshness ages` by tenant, source event time, and deadline.
9. `publication_decision` with reason codes, owner, and incident IDs.
10. `replay/correction audit` whenever sources or rules change.

Never mix `R01 FAIL` from an old source snapshot with `R07 PASS` from a newer payment snapshot and report one coherent run; cross-source alignment and consistent as-of are prerequisites.

## 7. Hands-On PostgreSQL: Normalizing Orders and Building a CDE Report

### 7.1. Implementation Principle

A quality-check query should follow the **exact logical order**:

```text
independent manifest → expected source IDs
raw order receipts → verify same-event/version payload
→ collapse exact retries → select latest authoritative revision
→ verify immutable business key across revisions
→ current logical orders
→ validate CDEs and customer references
→ group by scoped business keys
→ compare expected/observed, compute metrics and witnesses
```

If you run `SELECT COUNT(*) FROM raw_receipts` and compare against `expected=12`, the fixture yields **14 receipts**, misleading the check. If you run `SELECT DISTINCT tenant,order_no` before counting, A02/A04 may be collapsed and the collision lost. SQL is only right when **grain** is preserved end to end.

### 7.2. Self-Contained SQL Query for Orders, Customers, and Freshness

The PostgreSQL query below uses `VALUES` and CTEs without creating tables or reading real data. It models source inputs under the same `as_of`, final customer master `REF-S1`, one source revision, and two exact retries. `identity_conflicts` and `key_revisions` act as technical check gates: **if any conflict exists, do not publish metrics as trustworthy**, even though the aggregate SQL still returns rows.

```sql
WITH
params AS (
    SELECT
      TIMESTAMPTZ '2026-12-09 10:15:00+00' AS as_of,
      INTERVAL '30 minutes' AS freshness_sla
),
tenants(tenant_id,expected_n) AS (
    VALUES ('A'::text,6),('B'::text,6)
),
expected AS (
    SELECT
      t.tenant_id,
      t.tenant_id||LPAD(n::text,2,'0') AS source_order_uid
    FROM tenants AS t
    CROSS JOIN LATERAL
      generate_series(1,t.expected_n) AS g(n)
),
originals(
    tenant_id,source_order_uid,revision,
    order_no,customer_id,amount,currency,status,event_ts
) AS (
    VALUES
    ('A'::text,'A01'::text,1,'ORD-001'::text,
     'C01'::text,100::numeric,'VND'::text,'PAID'::text,
     TIMESTAMPTZ '2026-12-09 09:05:00+00'),
    ('A','A02',1,'ORD-002','C02',200,'VND','PAID',
     TIMESTAMPTZ '2026-12-09 09:10:00+00'),
    ('A','A03',1,'ORD-003',NULL::text,300,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:15:00+00'),
    ('A','A04',1,'ORD-002','C04',250,'VND','PAID',
     TIMESTAMPTZ '2026-12-09 09:20:00+00'),
    ('A','A05',1,'ORD-005','C05',80,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:25:00+00'),
    ('A','A06',1,'ORD-006','C06',-10,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:55:00+00'),
    ('B','B01',1,'ORD-001','C01',150,'VND','PAID',
     TIMESTAMPTZ '2026-12-09 09:07:00+00'),
    ('B','B02',1,'ORD-002','C02',220,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:12:00+00'),
    ('B','B03',1,'ORD-003','C99',330,'VND','PAID',
     TIMESTAMPTZ '2026-12-09 09:18:00+00'),
    ('B','B04',1,'ORD-004','C04',400,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:30:00+00'),
    ('B','B05',1,'ORD-005','C05',500,'VND','NEW',
     TIMESTAMPTZ '2026-12-09 09:35:00+00')
),
versioned_source AS (
    SELECT * FROM originals
    UNION ALL
    SELECT
      tenant_id,source_order_uid,
      2 AS revision,order_no,customer_id,
      90::numeric AS amount,
      currency,status,event_ts
    FROM originals
    WHERE tenant_id='A'
      AND source_order_uid='A05'
),
original_receipts AS (
    SELECT
      'orig|'||source_order_uid||'/v'||revision
        AS receipt_id,
      versioned_source.*,
      event_ts+INTERVAL '2 minutes' AS ingested_at
    FROM versioned_source
),
raw_receipts AS (
    SELECT * FROM original_receipts
    UNION ALL
    SELECT
      'retry|'||source_order_uid||'/v'||revision,
      tenant_id,source_order_uid,revision,
      order_no,customer_id,amount,currency,status,event_ts,
      ingested_at+INTERVAL '1 minute'
    FROM original_receipts
    WHERE source_order_uid IN ('A02','B03')
),
visible AS (
    SELECT r.*
    FROM raw_receipts AS r
    CROSS JOIN params AS p
    WHERE r.ingested_at<=p.as_of
),
identity_profiles AS (
    SELECT
      tenant_id,source_order_uid,revision,
      COUNT(*) AS receipts_n,
      COUNT(DISTINCT ROW(
        order_no,customer_id,amount,currency,status,event_ts
      )) AS payload_variants
    FROM visible
    GROUP BY tenant_id,source_order_uid,revision
),
verified_version_rows AS (
    SELECT DISTINCT ON (
      r.tenant_id,r.source_order_uid,r.revision
    )
      r.*
    FROM visible AS r
    JOIN identity_profiles AS p
      ON p.tenant_id=r.tenant_id
     AND p.source_order_uid=r.source_order_uid
     AND p.revision=r.revision
    WHERE p.payload_variants=1
    ORDER BY
      r.tenant_id,r.source_order_uid,r.revision,
      r.ingested_at,r.receipt_id
),
key_revisions AS (
    SELECT
      tenant_id,source_order_uid,
      COUNT(DISTINCT UPPER(BTRIM(order_no)))
        AS distinct_keys_across_revisions
    FROM verified_version_rows
    GROUP BY tenant_id,source_order_uid
),
current_ranked AS (
    SELECT
      v.*,
      ROW_NUMBER() OVER (
        PARTITION BY tenant_id,source_order_uid
        ORDER BY revision DESC
      ) AS revision_rank
    FROM verified_version_rows AS v
),
current_orders AS (
    SELECT *
    FROM current_ranked
    WHERE revision_rank=1
),
customer_ref AS (
    SELECT
      t.tenant_id,
      'C'||LPAD(n::text,2,'0') AS customer_id
    FROM tenants AS t
    CROSS JOIN generate_series(1,6) AS g(n)
),
validated AS (
    SELECT
      o.*,
      UPPER(BTRIM(o.order_no)) AS canonical_order_no,
      c.customer_id IS NOT NULL AS customer_ref_matches
    FROM current_orders AS o
    LEFT JOIN customer_ref AS c
      ON c.tenant_id=o.tenant_id
     AND c.customer_id=o.customer_id
),
source_presence AS (
    SELECT
      e.tenant_id,e.source_order_uid,
      o.source_order_uid IS NOT NULL AS observed
    FROM expected AS e
    LEFT JOIN current_orders AS o
      ON o.tenant_id=e.tenant_id
     AND o.source_order_uid=e.source_order_uid
),
business_key_groups AS (
    SELECT
      tenant_id,canonical_order_no,
      COUNT(*)::bigint AS member_n,
      STRING_AGG(
        source_order_uid,','
        ORDER BY source_order_uid
      ) AS member_uids
    FROM validated
    GROUP BY tenant_id,canonical_order_no
),
metrics AS (
    SELECT
      (SELECT COUNT(*) FROM expected) AS expected_n,
      (SELECT COUNT(*) FROM current_orders) AS current_n,
      (SELECT COUNT(*) FROM source_presence
       WHERE NOT observed) AS missing_n,
      (SELECT STRING_AGG(
            source_order_uid,',' ORDER BY source_order_uid)
       FROM source_presence WHERE NOT observed)
        AS missing_ids,
      (SELECT COUNT(*) FROM visible) AS physical_receipts_n,
      (SELECT COUNT(*) FROM verified_version_rows)
        AS version_rows_n,
      (SELECT COUNT(*) FROM identity_profiles
       WHERE payload_variants>1) AS identity_conflicts_n,
      (SELECT COUNT(*) FROM key_revisions
       WHERE distinct_keys_across_revisions>1)
        AS key_mutation_conflicts_n,
      (SELECT COUNT(*) FROM validated
       WHERE customer_id IS NOT NULL)
        AS customer_required_valid_n,
      (SELECT COUNT(*) FROM validated
       WHERE amount>0) AS positive_amount_n,
      (SELECT COUNT(*) FROM validated
       WHERE customer_id IS NOT NULL
         AND customer_ref_matches)
        AS customer_ref_match_n,
      (SELECT COUNT(*) FROM business_key_groups)
        AS distinct_business_key_n,
      (SELECT COUNT(*) FROM business_key_groups
       WHERE member_n>1) AS duplicate_key_groups_n,
      (SELECT COALESCE(SUM(member_n-1),0)
       FROM business_key_groups
       WHERE member_n>1) AS extra_occurrences_n,
      (SELECT COALESCE(SUM(member_n),0)
       FROM business_key_groups
       WHERE member_n>1) AS affected_current_n,
      (SELECT SUM(amount) FROM visible) AS raw_amount_sum,
      (SELECT SUM(amount) FROM current_orders)
        AS current_amount_sum,
      (SELECT COUNT(*) FROM current_orders
       WHERE status='PAID') AS paid_order_n,
      (SELECT SUM(amount) FROM current_orders
       WHERE status='PAID') AS paid_order_amount_sum,
      (SELECT EXTRACT(EPOCH FROM (
         p.as_of-(SELECT MAX(event_ts)
                  FROM current_orders WHERE tenant_id='A')
       ))/60 FROM params AS p) AS freshness_age_a_minutes,
      (SELECT EXTRACT(EPOCH FROM (
         p.as_of-(SELECT MAX(event_ts)
                  FROM current_orders WHERE tenant_id='B')
       ))/60 FROM params AS p) AS freshness_age_b_minutes
)
SELECT *,
    physical_receipts_n-version_rows_n
      AS verified_retry_surplus_if_no_conflicts,
    version_rows_n-current_n AS superseded_revisions_n,
    ROUND(
      current_n::numeric/
      NULLIF(expected_n::numeric,0),4
    ) AS source_presence_ratio,
    ROUND(
      customer_required_valid_n::numeric/
      NULLIF(current_n::numeric,0),4
    ) AS customer_required_ratio,
    ROUND(
      positive_amount_n::numeric/
      NULLIF(current_n::numeric,0),4
    ) AS positive_amount_ratio
FROM metrics;
```

### 7.3. Expected Output of the SQL Order Query

| Field | Expected | Meaning |
|---|---:|---|
| `expected_n` | **12** | A01–A06, B01–B06. |
| `current_n` | **11** | A6 + B5. |
| `missing_n` | **1** | `missing_ids=B06`. |
| `physical_receipts_n` | **14** | Includes retries and old revision. |
| `version_rows_n` | **12** | 11 originals + A05/v2. |
| `identity_conflicts_n` | **0** | Verified same-version payload. |
| `key_mutation_conflicts_n` | **0** | A05/v1,v2 stayed `ORD-005`. |
| `customer_required_valid_n` | **10** | A03 NULL. |
| `positive_amount_n` | **10** | A06 −10. |
| `customer_ref_match_n` | **9** | Denominator 10 non-null customers. |
| `distinct_business_key_n` | **10** | 11 events have one duplicate-key extra. |
| `duplicate_key_groups_n` | **1** | A/ORD-002. |
| `extra_occurrences_n` | **1** | One extra occurrence beyond one per key. |
| `affected_current_n` | **2** | A02, A04. |
| `raw_amount_sum` | **3140** | Raw order receipts, not revenue. |
| `current_amount_sum` | **2530** | Includes NEW and invalid amount. |
| `paid_order_n` | **5** | A01, A02, A04, B01, B03. |
| `paid_order_amount_sum` | **1030** | Not yet reconciled with capture. |
| `freshness_age_a_minutes` | **20** | PASS limit 30. |
| `freshness_age_b_minutes` | **40** | FAIL limit 30. |
| `verified_retry_surplus_if_no_conflicts` | **2** | r13, r14. |
| `superseded_revisions_n` | **1** | A05/v1. |

SQL ratios have 4 decimal places: source `0.9167`; required customer `0.9091`; positive amount `0.9091`. **Do not** use `ROUND(… ,4)` to clear thresholds when the exact ratio is near a boundary; preserve exact numerators/denominators in gates.

**Warning:** This educational query selects the current revision by revision number after checking per-version payloads; in production, source `revision` must truly be authoritative. With CDC tombstones or rekeys, revision selection and contribution removal logic must be added. If `identity_conflicts_n>0` or `key_mutation_conflicts_n>0`, remaining aggregates **must not be treated as complete/passing**, even though the query still returns numbers.

### 7.4. Independent SQL Query: Reconciling Five PAID Orders and Payment Captures

This query uses only **five confirmed current PAID orders** and **six physical payment receipts** from the fixture; never join by raw order numbers.

```sql
WITH
paid_orders(
    tenant_id,source_order_uid,order_amount,currency
) AS (
    VALUES
      ('A'::text,'A01'::text,100::numeric,'VND'::text),
      ('A','A02',200,'VND'),
      ('A','A04',250,'VND'),
      ('B','B01',150,'VND'),
      ('B','B03',330,'VND')
),
payment_receipts(
    receipt_id,tenant_id,source_order_uid,
    provider,merchant_account,provider_payment_id,
    payment_amount,currency
) AS (
    VALUES
      ('p-r01'::text,'A'::text,'A01'::text,
       'GATE'::text,'M-A'::text,'G-A101'::text,
       100::numeric,'VND'::text),
      ('p-r02','A','A02','GATE','M-A','G-A102',200,'VND'),
      ('p-r03','A','A04','GATE','M-A','G-A104',250,'VND'),
      ('p-r04','B','B01','GATE','M-B','G-B101',150,'VND'),
      ('p-r05','B','B03','GATE','M-B','G-B103',320,'VND'),
      ('p-r06','B','B03','GATE','M-B','G-B103',320,'VND')
),
payment_profiles AS (
    SELECT
      provider,merchant_account,provider_payment_id,
      COUNT(*) AS physical_n,
      COUNT(DISTINCT ROW(
        tenant_id,source_order_uid,payment_amount,currency
      )) AS payload_variants
    FROM payment_receipts
    GROUP BY provider,merchant_account,provider_payment_id
),
canonical_capture AS (
    SELECT DISTINCT ON (
      r.provider,r.merchant_account,r.provider_payment_id
    ) r.*
    FROM payment_receipts AS r
    JOIN payment_profiles AS p
      ON p.provider=r.provider
     AND p.merchant_account=r.merchant_account
     AND p.provider_payment_id=r.provider_payment_id
    WHERE p.payload_variants=1
    ORDER BY
      r.provider,r.merchant_account,
      r.provider_payment_id,r.receipt_id
),
paid_reconciled AS (
    SELECT
      o.tenant_id,o.source_order_uid,
      o.order_amount,c.payment_amount,
      c.provider_payment_id,
      c.receipt_id IS NOT NULL AS capture_present,
      c.currency=o.currency AS currency_matches,
      c.payment_amount=o.order_amount
        AS amount_matches
    FROM paid_orders AS o
    LEFT JOIN canonical_capture AS c
      ON c.tenant_id=o.tenant_id
     AND c.source_order_uid=o.source_order_uid
)
SELECT
    COUNT(*) AS observed_paid_order_n,
    COUNT(*) FILTER (WHERE capture_present)
      AS matched_capture_presence_n,
    COUNT(*) FILTER (
      WHERE capture_present
        AND currency_matches AND amount_matches
    ) AS paid_amount_match_n,
    STRING_AGG(
      source_order_uid,',' ORDER BY source_order_uid
    ) FILTER (
      WHERE NOT capture_present
         OR NOT COALESCE(currency_matches,false)
         OR NOT COALESCE(amount_matches,false)
    ) AS mismatched_source_uids,
    SUM(order_amount) AS paid_order_amount_sum,
    SUM(payment_amount) AS captured_amount_sum,
    SUM(order_amount)-SUM(payment_amount)
      AS paid_minus_captured
FROM paid_reconciled;
```

**Expected result:**

```text
observed_paid_order_n    = 5
matched_capture_presence_n = 5
paid_amount_match_n      = 4
mismatched_source_uids   = B03
paid_order_amount_sum    = 1030
captured_amount_sum      = 1020
paid_minus_captured      = 10
```

A duplicated physical payment receipt **does not** turn capture count into 6 because `canonical_capture` groups properly by business identity. If a payment provider allows **multiple valid captures per order**, group/net sum by source order UID and transaction status; never arbitrarily keep one capture with `DISTINCT ON order_uid`. Here each PAID order has one capture per lesson assumption.

### 7.5. SQL Listing Exact Business-Key Duplicate Members

To verify groups independently of long CTEs, use a separate **current** dataset:

```sql
WITH current_headers(tenant_id,uid,raw_order_no) AS (
    VALUES
      ('A'::text,'A01'::text,'ORD-001'::text),
      ('A','A02','ORD-002'),
      ('A','A03','ORD-003'),
      ('A','A04','ORD-002'),
      ('A','A05','ORD-005'),
      ('A','A06','ORD-006'),
      ('B','B01','ORD-001'),
      ('B','B02','ORD-002'),
      ('B','B03','ORD-003'),
      ('B','B04','ORD-004'),
      ('B','B05','ORD-005')
)
SELECT
  tenant_id,UPPER(BTRIM(raw_order_no)) AS order_key,
  COUNT(*) AS member_n,
  STRING_AGG(uid,',' ORDER BY uid) AS member_uids
FROM current_headers
GROUP BY tenant_id,UPPER(BTRIM(raw_order_no))
HAVING COUNT(*)>1
ORDER BY tenant_id,order_key;
```

Expected **exactly one row**:

```text
tenant_id=A,order_key=ORD-002,member_n=2,member_uids=A02,A04
```

The two current rows `A/ORD-002` may have differing amounts/statuses yet still violate uniqueness under the rule. `A/ORD-001` and `B/ORD-001` are not in the same group because they belong to different tenants.

### 7.6. What Must Be Added for Production?

The SQL above is a standalone exercise. A real pipeline needs:

- Source snapshot/transaction commit visibility, CDC source LSN, and tombstones.
- Manifest partitions/IDs confirming **expectations**, finalization timestamp, and signature.
- Versioned domain/key normalization; SQL `BTRIM/UPPER` on an ASCII fixture does not guarantee Unicode parity with Java `strip/ROOT`.
- Payload digest/schema semantic equality for exact retries, hash collision defense, and conflict quarantine.
- Reference effective-time, key uniqueness, and access scope; no `JOIN` fan-out across reference snapshots.
- Payment settlement/partial capture/refund/fee/multi-currency contracts.
- Quality execution failure categories, evaluated/partial/unassessed states, and per-rule source coverage.
- Row-level event evidence, owner, alert dedupe, and transactional outbox for publication.

**A query returning nice numbers is not proof that production is cleared for release** if source manifests/snapshots are untrusted, rules are disabled, or references are unavailable.

## 8. Java 17: Implementing the CDE Check Package With Value Objects

### 8.1. Purpose and Assumptions

The Java example below uses **JDK 17**, `record`, and immutable keys. The program:

- Builds orders/receipts, payments, and references matching the fixture.
- Distinguishes **transport retries**, **source revisions**, and **business-key collisions**.
- Compares **expected source IDs** against current canonical order IDs.
- Evaluates completeness, validity, reference integrity, scoped uniqueness, and freshness.
- Reconciles captures by **(tenant,source_order_uid)**.
- Executes **exact assertions** for numerators/denominators and witness IDs.
- Rejects same-source/version payload conflicts and business key mutations across revisions.

The code is **a single class `IntegratedCdePracticeDemo` split into three consecutive blocks** in Sections 8.2, 8.3, and 8.4 for readability; when running, concatenate the three blocks **in order inside one `IntegratedCdePracticeDemo.java` file**, without adding closing class braces between them. It uses no network, database, external files, or third-party libraries; `source snapshots` are simulated via fixed lists. Expected output is presented separately; **the authoring step does not claim to have run the compiler**.

### 8.2. Java Part 1: Typed Domain Model, Manifests, and Fixture

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class IntegratedCdePracticeDemo {
    static final String SOURCE="SYN_SHOPBRIDGE";
    static final Instant AS_OF=
        Instant.parse("2026-12-09T10:15:00Z");
    static final Pattern ORDER_PATTERN=
        Pattern.compile("ORD-[0-9]{3}");
    static final Duration FRESHNESS_MAX=
        Duration.ofMinutes(30);

    enum OrderState { NEW, PAID }

    record SourceIdentity(
        String tenant,String sourceOrderUid
    ) {}

    record SourceVersionKey(
        SourceIdentity identity,int revision
    ) {}

    record BusinessKey(
        String tenant,String canonicalOrderNo
    ) {}

    record Order(
        String tenant,String sourceOrderUid,
        int revision,String rawOrderNo,String customerId,
        long amount,String currency,OrderState state,
        Instant eventTs
    ) {
        SourceIdentity identity() {
            return new SourceIdentity(tenant,sourceOrderUid);
        }
        SourceVersionKey versionKey() {
            return new SourceVersionKey(identity(),revision);
        }
    }

    record OrderReceipt(
        String receiptId,Order order,Instant ingestedAt
    ) {}

    record CustomerKey(String tenant,String customerId) {}

    record PaymentKey(
        String provider,String merchantAccount,
        String providerPaymentId
    ) {}

    record Payment(
        String tenant,String paymentUid,
        String sourceOrderUid,PaymentKey key,
        long capturedAmount,String currency
    ) {}

    record PaymentReceipt(
        String receiptId,Payment payment
    ) {}

    record ExpectedManifest(
        String manifestId,boolean finalised,
        Set<SourceIdentity> expectedOrders
    ) {}

    record CanonicalOrders(
        Map<SourceIdentity,Order> current,
        int physicalReceipts,int versionRows,
        int verifiedRetries,int supersededVersions,
        long rawAmountSum
    ) {}

    record CanonicalPayments(
        Map<PaymentKey,Payment> captures,
        int physicalReceipts,int verifiedRetries
    ) {}

    record SourceStats(
        int expectedN,int observedN,
        int physicalN,int versionRowsN,
        int retryN,int supersededN,
        List<String> missingUids
    ) {}

    record QualityStats(
        int customersPresent,int positiveAmounts,
        int customerReferenceMatches,
        int scopedBusinessKeys,
        int duplicateGroups,int extraOccurrences,
        int affectedOrders,
        List<String> missingCustomerUids,
        List<String> invalidAmountUids,
        List<String> unmatchedReferenceUids,
        List<String> duplicateMemberEvidence
    ) {}

    record SettlementStats(
        int paidOrders,int capturesPresent,
        int amountMatches,int paymentPhysicalN,
        int canonicalCapturesN,int paymentRetryN,
        long rawOrderAmount,long currentOrderAmount,
        long paidOrderAmount,long capturedAmount,
        List<String> mismatchedOrderUids
    ) {}

    record FreshnessStats(
        long ageAminutes,long ageBminutes
    ) {}

    record Report(
        SourceStats source,QualityStats quality,
        SettlementStats settlement,FreshnessStats freshness
    ) {}

    private IntegratedCdePracticeDemo() {}

    static void require(boolean ok,String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    static String uid(String tenant,int sequence) {
        return tenant+
            String.format(Locale.ROOT,"%02d",sequence);
    }

    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-12-09T"+hhmm+":00Z");
    }

    static Order order(
        String tenant,String id,int revision,
        String orderNo,String customerId,long amount,
        OrderState state,String hhmm
    ) {
        return new Order(
            tenant,id,revision,orderNo,customerId,amount,
            "VND",state,at(hhmm));
    }

    static OrderReceipt receipt(
        String physicalId,Order o,long afterSeconds
    ) {
        return new OrderReceipt(
            physicalId,o,
            o.eventTs().plusSeconds(afterSeconds));
    }

    static ExpectedManifest manifest() {
        Set<SourceIdentity> expected=new HashSet<>();
        for (String tenant : List.of("A","B")) {
            for (int i=1;i<=6;i++) {
                expected.add(new SourceIdentity(
                    tenant,uid(tenant,i)));
            }
        }
        return new ExpectedManifest(
            "MAN-S1",true,Set.copyOf(expected));
    }

    static List<OrderReceipt> orderReceipts() {
        Order a01=order("A","A01",1,
            "ORD-001","C01",100,OrderState.PAID,"09:05");
        Order a02=order("A","A02",1,
            "ORD-002","C02",200,OrderState.PAID,"09:10");
        Order a03=order("A","A03",1,
            "ORD-003",null,300,OrderState.NEW,"09:15");
        Order a04=order("A","A04",1,
            "ORD-002","C04",250,OrderState.PAID,"09:20");
        Order a05v1=order("A","A05",1,
            "ORD-005","C05",80,OrderState.NEW,"09:25");
        Order a05v2=order("A","A05",2,
            "ORD-005","C05",90,OrderState.NEW,"09:25");
        Order a06=order("A","A06",1,
            "ORD-006","C06",-10,OrderState.NEW,"09:55");
        Order b01=order("B","B01",1,
            "ORD-001","C01",150,OrderState.PAID,"09:07");
        Order b02=order("B","B02",1,
            "ORD-002","C02",220,OrderState.NEW,"09:12");
        Order b03=order("B","B03",1,
            "ORD-003","C99",330,OrderState.PAID,"09:18");
        Order b04=order("B","B04",1,
            "ORD-004","C04",400,OrderState.NEW,"09:30");
        Order b05=order("B","B05",1,
            "ORD-005","C05",500,OrderState.NEW,"09:35");

        return List.of(
            receipt("r01",a01,120),
            receipt("r02",a02,120),
            receipt("r03",a03,120),
            receipt("r04",a04,120),
            receipt("r05",a05v1,120),
            receipt("r06",a05v2,120),
            receipt("r07",a06,120),
            receipt("r08",b01,120),
            receipt("r09",b02,120),
            receipt("r10",b03,120),
            receipt("r11",b04,120),
            receipt("r12",b05,120),
            receipt("r13",a02,180), // verified retry
            receipt("r14",b03,180)  // verified retry
        );
    }

    static Set<CustomerKey> customerReference() {
        Set<CustomerKey> keys=new HashSet<>();
        for (String tenant : List.of("A","B")) {
            for (int n=1;n<=6;n++) {
                keys.add(new CustomerKey(
                    tenant,"C"+
                    String.format(Locale.ROOT,"%02d",n)));
            }
        }
        return Set.copyOf(keys);
    }

    static Payment payment(
        String tenant,String orderUid,
        String providerPaymentId,long amount
    ) {
        return new Payment(
            tenant,"P-"+orderUid,orderUid,
            new PaymentKey(
                "GATE","M-"+tenant,providerPaymentId),
            amount,"VND");
    }

    static List<PaymentReceipt> paymentReceipts() {
        Payment a01=payment("A","A01","G-A101",100);
        Payment a02=payment("A","A02","G-A102",200);
        Payment a04=payment("A","A04","G-A104",250);
        Payment b01=payment("B","B01","G-B101",150);
        Payment b03=payment("B","B03","G-B103",320);
        return List.of(
            new PaymentReceipt("p-r01",a01),
            new PaymentReceipt("p-r02",a02),
            new PaymentReceipt("p-r03",a04),
            new PaymentReceipt("p-r04",b01),
            new PaymentReceipt("p-r05",b03),
            new PaymentReceipt("p-r06",b03) // exact retry
        );
    }

    // Append remaining methods in Sections 8.3 and 8.4.
```

**Design note:** `OrderReceipt` and `PaymentReceipt` represent **deliveries**. `Order` represents a **source version**. `SourceIdentity` represents the **current source object**. `BusinessKey` represents the **normalized business key**, distinct from source UID. `PaymentKey` is scoped by provider + merchant, never using order number as a payment identifier.

### 8.3. Java Part 2: Canonicalization, Immutable Key Check, and Reconciliation

```java
    static BusinessKey businessKey(Order o) {
        String raw=o.rawOrderNo();
        require(raw!=null,"MISSING_ORDER_NUMBER");
        String canonical=raw.strip()
            .toUpperCase(Locale.ROOT);
        require(ORDER_PATTERN.matcher(canonical).matches(),
            "INVALID_ORDER_NUMBER_FORMAT");
        return new BusinessKey(o.tenant(),canonical);
    }

    static CanonicalOrders canonicalizeOrders(
        List<OrderReceipt> receipts
    ) {
        Map<SourceVersionKey,OrderReceipt> versionRows=
            new HashMap<>();
        Set<String> seenReceipts=new HashSet<>();
        long rawAmount=0;
        int physical=0;

        for (OrderReceipt r : receipts) {
            Objects.requireNonNull(r);
            Objects.requireNonNull(r.order());
            Objects.requireNonNull(r.ingestedAt());
            if (r.ingestedAt().isAfter(AS_OF)) continue;
            require(seenReceipts.add(r.receiptId()),
                "RECEIPT_ID_REUSED");
            Order o=r.order();
            require(o.tenant()!=null
                && o.sourceOrderUid()!=null
                && o.revision()>0
                && o.eventTs()!=null,
                "INVALID_ORDER_ENVELOPE");
            require(!o.eventTs().isAfter(AS_OF),
                "FUTURE_ORDER_EVENT");
            require("VND".equals(o.currency()),
                "UNSUPPORTED_CURRENCY");
            physical++;
            rawAmount+=o.amount();

            OrderReceipt previous=versionRows.putIfAbsent(
                o.versionKey(),r);
            if (previous!=null) {
                // Compare full typed source payload; receipt time
                // is NOT part of source-event payload.
                require(previous.order().equals(o),
                    "SAME_VERSION_PAYLOAD_CONFLICT");
                if (r.ingestedAt().isBefore(
                    previous.ingestedAt())) {
                    versionRows.put(o.versionKey(),r);
                }
            }
        }

        Map<SourceIdentity,Order> current=new HashMap<>();
        Map<SourceIdentity,BusinessKey> immutableKeys=
            new HashMap<>();
        for (OrderReceipt r : versionRows.values()) {
            Order o=r.order();
            BusinessKey key=businessKey(o);
            BusinessKey previous=immutableKeys.putIfAbsent(
                o.identity(),key);
            require(previous==null || previous.equals(key),
                "IMMUTABLE_BUSINESS_KEY_CHANGED");
            Order old=current.get(o.identity());
            if (old==null || o.revision()>old.revision()) {
                current.put(o.identity(),o);
            }
        }
        return new CanonicalOrders(
            Map.copyOf(current),
            physical,versionRows.size(),
            physical-versionRows.size(),
            versionRows.size()-current.size(),
            rawAmount);
    }

    static CanonicalPayments canonicalizePayments(
        List<PaymentReceipt> raw
    ) {
        Map<PaymentKey,Payment> captures=new HashMap<>();
        Set<String> receipts=new HashSet<>();
        for (PaymentReceipt r : raw) {
            require(receipts.add(r.receiptId()),
                "PAYMENT_RECEIPT_ID_REUSED");
            Payment p=Objects.requireNonNull(r.payment());
            Payment previous=captures.putIfAbsent(
                p.key(),p);
            require(previous==null || previous.equals(p),
                "PAYMENT_SAME_KEY_PAYLOAD_CONFLICT");
        }
        return new CanonicalPayments(
            Map.copyOf(captures),raw.size(),
            raw.size()-captures.size());
    }

    static Report evaluate(
        ExpectedManifest manifest,
        List<OrderReceipt> orderRaw,
        Set<CustomerKey> reference,
        List<PaymentReceipt> paymentRaw
    ) {
        require(manifest.finalised(),
            "EXPECTED_MANIFEST_NOT_FINAL");
        require("MAN-S1".equals(manifest.manifestId()),
            "WRONG_MANIFEST_FOR_DEMO");
        CanonicalOrders orders=canonicalizeOrders(orderRaw);
        CanonicalPayments payments=
            canonicalizePayments(paymentRaw);

        // Expected IDs are independent of the observed map.
        Set<SourceIdentity> expected=manifest.expectedOrders();
        List<String> missing=new ArrayList<>();
        for (SourceIdentity e : expected) {
            if (!orders.current().containsKey(e)) {
                missing.add(e.sourceOrderUid());
            }
        }
        missing.sort(Comparator.naturalOrder());
        for (SourceIdentity actual :
                orders.current().keySet()) {
            require(expected.contains(actual),
                "UNEXPECTED_ORDER_ID");
        }

        int customerPresent=0,positive=0,refMatched=0;
        List<String> missingCustomer=new ArrayList<>();
        List<String> invalidAmount=new ArrayList<>();
        List<String> unmatchedReference=new ArrayList<>();
        Map<BusinessKey,List<String>> businessGroups=
            new HashMap<>();
        Map<SourceIdentity,Order> current=orders.current();
        long currentAmount=0,paidAmount=0;
        int paidN=0;
        Instant latestA=null,latestB=null;

        for (Order o : current.values()) {
            currentAmount+=o.amount();
            String uid=o.sourceOrderUid();
            if (o.customerId()==null) {
                missingCustomer.add(uid);
            } else {
                customerPresent++;
                if (reference.contains(
                    new CustomerKey(o.tenant(),o.customerId()))) {
                    refMatched++;
                } else {
                    unmatchedReference.add(uid);
                }
            }
            if (o.amount()>0) {
                positive++;
            } else {
                invalidAmount.add(uid);
            }
            BusinessKey key=businessKey(o);
            businessGroups.computeIfAbsent(
                key,ignored -> new ArrayList<>()).add(uid);
            if (o.state()==OrderState.PAID) {
                paidN++;
                paidAmount+=o.amount();
            }
            if (o.tenant().equals("A")) {
                if (latestA==null
                    || o.eventTs().isAfter(latestA)) {
                    latestA=o.eventTs();
                }
            } else if (o.tenant().equals("B")) {
                if (latestB==null
                    || o.eventTs().isAfter(latestB)) {
                    latestB=o.eventTs();
                }
            } else {
                throw new IllegalStateException(
                    "UNEXPECTED_TENANT");
            }
        }

        int duplicateGroups=0,extra=0,affected=0;
        List<String> duplicateEvidence=new ArrayList<>();
        for (Map.Entry<BusinessKey,List<String>> e
                : businessGroups.entrySet()) {
            List<String> members=e.getValue();
            if (members.size()>1) {
                duplicateGroups++;
                extra+=members.size()-1;
                affected+=members.size();
                members.sort(Comparator.naturalOrder());
                duplicateEvidence.add(
                    e.getKey().tenant()+"/"+
                    e.getKey().canonicalOrderNo()+
                    "["+String.join(",",members)+"]");
            }
        }

        // The fixture contract says exactly ONE capture per
        // observed PAID order. Production may allow multi-capture.
        Map<SourceIdentity,Payment> byOrder=new HashMap<>();
        for (Payment p : payments.captures().values()) {
            SourceIdentity orderId=new SourceIdentity(
                p.tenant(),p.sourceOrderUid());
            require(byOrder.putIfAbsent(orderId,p)==null,
                "MULTIPLE_CAPTURE_UNDER_SINGLE_CAPTURE_CONTRACT");
            require(current.containsKey(orderId),
                "PAYMENT_ORPHAN_ORDER_UID");
            require(current.get(orderId).state()==OrderState.PAID,
                "CAPTURE_FOR_NON_PAID_ORDER");
        }
        int capturesPresent=0,amountMatches=0;
        long capturedAmount=0;
        List<String> mismatches=new ArrayList<>();
        for (Order o : current.values()) {
            if (o.state()!=OrderState.PAID) continue;
            Payment payment=byOrder.get(o.identity());
            if (payment!=null) {
                capturesPresent++;
                capturedAmount+=payment.capturedAmount();
                if (o.amount()==payment.capturedAmount()
                    && o.currency().equals(payment.currency())) {
                    amountMatches++;
                } else {
                    mismatches.add(o.sourceOrderUid());
                }
            } else {
                mismatches.add(o.sourceOrderUid());
            }
        }
        missingCustomer.sort(Comparator.naturalOrder());
        invalidAmount.sort(Comparator.naturalOrder());
        unmatchedReference.sort(Comparator.naturalOrder());
        duplicateEvidence.sort(Comparator.naturalOrder());
        mismatches.sort(Comparator.naturalOrder());
        require(latestA!=null && latestB!=null,
            "MISSING_FRESHNESS_SOURCE");

        SourceStats source=new SourceStats(
            expected.size(),current.size(),
            orders.physicalReceipts(),
            orders.versionRows(),orders.verifiedRetries(),
            orders.supersededVersions(),List.copyOf(missing));
        QualityStats quality=new QualityStats(
            customerPresent,positive,refMatched,
            businessGroups.size(),duplicateGroups,extra,affected,
            List.copyOf(missingCustomer),
            List.copyOf(invalidAmount),
            List.copyOf(unmatchedReference),
            List.copyOf(duplicateEvidence));
        SettlementStats settlement=new SettlementStats(
            paidN,capturesPresent,amountMatches,
            payments.physicalReceipts(),
            payments.captures().size(),
            payments.verifiedRetries(),
            orders.rawAmountSum(),currentAmount,
            paidAmount,capturedAmount,List.copyOf(mismatches));
        FreshnessStats freshness=new FreshnessStats(
            Duration.between(latestA,AS_OF).toMinutes(),
            Duration.between(latestB,AS_OF).toMinutes());

        require(
            source.physicalN()==source.versionRowsN()
                  +source.retryN(),
            "SOURCE_RETRY_CONSERVATION");
        require(
            source.versionRowsN()==source.observedN()
                  +source.supersededN(),
            "SOURCE_REVISION_CONSERVATION");
        require(
            source.expectedN()==source.observedN()
                  +source.missingUids().size(),
            "SOURCE_EXPECTED_CONSERVATION");
        require(
            source.observedN()==quality.scopedBusinessKeys()
                  +quality.extraOccurrences(),
            "BUSINESS_KEY_CONSERVATION");
        require(
            settlement.paymentPhysicalN()
                  ==settlement.canonicalCapturesN()
                     +settlement.paymentRetryN(),
            "PAYMENT_RETRY_CONSERVATION");
        return new Report(source,quality,settlement,freshness);
    }
```

The records/objects in the fixture are **field-immutable**. However, immutable Java objects **do not** guarantee immutable source business keys in the real world: you must check across revisions and maintain source-authoritative identity/LSN. Furthermore, ensuring concurrency across multiple JVMs requires shared state, unique constraints, and transactional claims, not just an in-process `HashMap`.

### 8.4. Java Part 3: Independent Oracle, Negative Tests, and Main

```java
    static void goldenOracle(Report report) {
        SourceStats s=report.source();
        QualityStats q=report.quality();
        SettlementStats p=report.settlement();
        FreshnessStats f=report.freshness();

        require(s.expectedN()==12,"EXPECTED_12");
        require(s.observedN()==11,"OBSERVED_11");
        require(s.physicalN()==14,"RAW_RECEIPTS_14");
        require(s.versionRowsN()==12,"VERSION_ROWS_12");
        require(s.retryN()==2,"ORDER_RETRIES_2");
        require(s.supersededN()==1,"A05_OLD_REVISION");
        require(s.missingUids().equals(List.of("B06")),
            "MISSING_B06");

        require(q.customersPresent()==10,
            "CUSTOMER_REQUIRED_10");
        require(q.positiveAmounts()==10,
            "AMOUNT_POSITIVE_10");
        require(q.customerReferenceMatches()==9,
            "REFERENCE_MATCHES_9");
        require(q.scopedBusinessKeys()==10,
            "DISTINCT_BUSINESS_KEYS_10");
        require(q.duplicateGroups()==1,
            "ONE_DUPLICATE_GROUP");
        require(q.extraOccurrences()==1,
            "ONE_EXTRA_BUSINESS_OCCURRENCE");
        require(q.affectedOrders()==2,
            "TWO_AFFECTED_ORDERS");
        require(q.missingCustomerUids()
                  .equals(List.of("A03")),
            "CUSTOMER_NULL_A03");
        require(q.invalidAmountUids()
                  .equals(List.of("A06")),
            "NEGATIVE_AMOUNT_A06");
        require(q.unmatchedReferenceUids()
                  .equals(List.of("B03")),
            "ORPHAN_CUSTOMER_B03");
        require(q.duplicateMemberEvidence()
                  .equals(List.of("A/ORD-002[A02,A04]")),
            "EXACT_DUPLICATE_MEMBER_ORACLE");

        require(p.paidOrders()==5,"PAID_ORDERS_5");
        require(p.capturesPresent()==5,
            "PAID_CAPTURE_PRESENT_5");
        require(p.amountMatches()==4,
            "PAID_AMOUNT_MATCH_4");
        require(p.paymentPhysicalN()==6,
            "PAYMENT_RECEIPTS_6");
        require(p.canonicalCapturesN()==5,
            "CANONICAL_PAYMENTS_5");
        require(p.paymentRetryN()==1,
            "PAYMENT_RETRIES_1");
        require(p.rawOrderAmount()==3140L,
            "ORDER_RAW_SUM_3140");
        require(p.currentOrderAmount()==2530L,
            "ORDER_CURRENT_SUM_2530");
        require(p.paidOrderAmount()==1030L,
            "PAID_AMOUNT_1030");
        require(p.capturedAmount()==1020L,
            "CAPTURED_AMOUNT_1020");
        require(p.paidOrderAmount()-p.capturedAmount()==10,
            "MISMATCH_DELTA_10");
        require(p.mismatchedOrderUids()
                  .equals(List.of("B03")),
            "B03_CAPTURE_AMOUNT_DIFFERENCE");

        require(f.ageAminutes()==20,"FRESHNESS_A_20");
        require(f.ageBminutes()==40,"FRESHNESS_B_40");
        require(
            f.ageAminutes()<=FRESHNESS_MAX.toMinutes(),
            "A_FRESHNESS_PASS");
        require(
            f.ageBminutes()>FRESHNESS_MAX.toMinutes(),
            "B_FRESHNESS_FAIL");
    }

    static void rejectPayloadConflict(
        List<OrderReceipt> originals
    ) {
        List<OrderReceipt> corrupted=
            new ArrayList<>(originals);
        Order changed=order(
            "A","A02",1,"ORD-002","C02",
            999L,OrderState.PAID,"09:10");
        corrupted.add(receipt("r-payload-conflict",
            changed,240));
        boolean caught=false;
        try {
            canonicalizeOrders(corrupted);
        } catch (IllegalStateException ex) {
            caught="SAME_VERSION_PAYLOAD_CONFLICT"
                .equals(ex.getMessage());
        }
        require(caught,
            "MUST_REJECT_SAME_VERSION_CONTENT_CONFLICT");
    }

    static void rejectImmutableKeyChange(
        List<OrderReceipt> originals
    ) {
        List<OrderReceipt> corrupted=
            new ArrayList<>(originals);
        Order badRevision=order(
            "A","A05",3,"ORD-999","C05",
            90L,OrderState.NEW,"09:25");
        corrupted.add(receipt(
            "r-unauthorized-rekey",badRevision,300));
        boolean caught=false;
        try {
            canonicalizeOrders(corrupted);
        } catch (IllegalStateException ex) {
            caught="IMMUTABLE_BUSINESS_KEY_CHANGED"
                .equals(ex.getMessage());
        }
        require(caught,
            "MUST_REJECT_UNAUTHORIZED_REKEY");
    }

    static void rejectPaymentPayloadConflict(
        List<PaymentReceipt> paymentOriginals
    ) {
        List<PaymentReceipt> corrupted=
            new ArrayList<>(paymentOriginals);
        Payment changed=payment(
            "B","B03","G-B103",999);
        corrupted.add(new PaymentReceipt(
            "p-payload-conflict",changed));
        boolean caught=false;
        try {
            canonicalizePayments(corrupted);
        } catch (IllegalStateException ex) {
            caught="PAYMENT_SAME_KEY_PAYLOAD_CONFLICT"
                .equals(ex.getMessage());
        }
        require(caught,
            "MUST_REJECT_PAYMENT_SAME_KEY_CONFLICT");
    }

    static void rejectMissingManifest(
        List<OrderReceipt> orders,
        Set<CustomerKey> reference,
        List<PaymentReceipt> payments
    ) {
        ExpectedManifest invalid=new ExpectedManifest(
            "MAN-S1",false,manifest().expectedOrders());
        boolean caught=false;
        try {
            evaluate(invalid,orders,reference,payments);
        } catch (IllegalStateException ex) {
            caught="EXPECTED_MANIFEST_NOT_FINAL"
                .equals(ex.getMessage());
        }
        require(caught,"NO_MANIFEST_NO_FULL_PASS");
    }

    public static void main(String[] args) {
        List<OrderReceipt> orders=orderReceipts();
        List<PaymentReceipt> payments=paymentReceipts();
        Set<CustomerKey> customers=customerReference();

        Report report=evaluate(
            manifest(),orders,customers,payments);
        goldenOracle(report);
        rejectPayloadConflict(orders);
        rejectImmutableKeyChange(orders);
        rejectPaymentPayloadConflict(payments);
        rejectMissingManifest(orders,customers,payments);

        SourceStats s=report.source();
        QualityStats q=report.quality();
        SettlementStats p=report.settlement();
        FreshnessStats f=report.freshness();
        System.out.println(
            "SOURCE expected=12 current=11 missing=B06"
            +" raw_receipts=14 version_rows=12"
            +" retries=2 superseded=1");
        System.out.println(
            "CDE customer_required=10/11"
            +" amount_positive=10/11"
            +" reference_match=9/10"
            +" scoped_keys=10 duplicate_groups=1"
            +" affected=2 extra=1");
        System.out.println(
            "VIOLATIONS customer=A03 amount=A06"
            +" reference=B03 duplicate="+
            String.join(",",q.duplicateMemberEvidence()));
        System.out.println(
            "PAYMENT captures=5/5 amount_match=4/5"
            +" raw_payment_receipts=6"
            +" amount_order=1030 captured=1020 diff=10");
        System.out.println(
            "TOTAL raw_order=3140 current_order=2530"
            +" freshness_A=20m freshness_B=40m");
        System.out.println("PUBLICATION=HOLD");
        System.out.println(
            "PASS: exact fixture, witness members,"
            +" payment/identity/manifest negative tests");
    }
}
```

### 8.5. How to Run and Expected Output

Save **the Java blocks in `8.2→8.4`** into one file `IntegratedCdePracticeDemo.java` and run with JDK 17:

```text
javac IntegratedCdePracticeDemo.java
java IntegratedCdePracticeDemo
```

Output **expected by inspection of the code and golden fixture**; this **is not confirmation of compiling or executing** during lesson authoring:

```text
SOURCE expected=12 current=11 missing=B06 raw_receipts=14 version_rows=12 retries=2 superseded=1
CDE customer_required=10/11 amount_positive=10/11 reference_match=9/10 scoped_keys=10 duplicate_groups=1 affected=2 extra=1
VIOLATIONS customer=A03 amount=A06 reference=B03 duplicate=A/ORD-002[A02,A04]
PAYMENT captures=5/5 amount_match=4/5 raw_payment_receipts=6 amount_order=1030 captured=1020 diff=10
TOTAL raw_order=3140 current_order=2530 freshness_A=20m freshness_B=40m
PUBLICATION=HOLD
PASS: exact fixture, witness members, payment/identity/manifest negative tests
```

### 8.6. Why Test Group Membership Instead of Counts Alone?

A buggy algorithm could:

- Drop tenant from the key, falsely flagging **A/ORD-001 and B/ORD-001** as duplicates.
- Simultaneously include amount in the key, missing the real duplicate **A02/A04** because amounts are 200/250.
- Still output **one** duplicate group.

Checking only `duplicate_groups=1` **fails to catch two canceling bugs**. The oracle must therefore verify **exact key `A/ORD-002` and exact member IDs `A02,A04`**.

Similarly, `currentN=11` alone does not guarantee the right current revision: an implementation could select A05/v1 amount 80 and drop v2 amount 90 while keeping count 11. Hence separate assertions exist for **current amount 2530**, `versionRows=12`, `superseded=1`, and key mutation checks.

### 8.7. Limitations of the Java Demo vs Production

| Demo Limitation | What Production Needs |
|---|---|
| Fixed lists, single JVM | Durable source log, checkpoints, snapshot pinning, multi-worker coordination. |
| Integer revision, no deletes | Source commit LSN/offset, authoritative version ordering, tombstones, retractions. |
| Order key `strip/ROOT` on ASCII | Domain canonicalization contract, Unicode/collation parity tests. |
| Single capture per PAID payment | Partial captures/refunds/fees/currency/timezone net settlement logic. |
| Long integer VND amount | Currency minor-unit conventions, precision/overflow policy, `BigDecimal` when needed. |
| Final customer master set | Snapshot effective-time, uniqueness, authorization, and reference dependency states. |
| Hardcoded full source manifest | Signed/authoritative expected manifest, tenant/source partition inventory, source commit cutoff. |
| HashMap grouping | Shared transactional key claims, uniqueness constraints, partition-by-key, global reconciliation. |
| Throws on identity conflicts | Durable quarantine, incident evidence, idempotent retries, and operator recovery. |
| No network or SQL execution | Real exception taxonomy, watchdog, independent attempt ledger, and DQ result commits. |

**A PASS in the Java demo proves only that synthetic data satisfies the program's oracle under assumed conditions**, not that a production system meets its targets.

### 8.8. Additional Java Tests for Edge Cases

| Independent Test Variant | Expected Behavior |
|---|---|
| Add a third retry of A02 with identical payload. | Raw receipts +1, retries +1; current/orders/key groups **unchanged**. |
| Add A02/v1 amount 999 under same identity. | **SAME_VERSION_PAYLOAD_CONFLICT**, not collapsed as exact retry. |
| Add A05/v3 `orderNo=ORD-999`. | **IMMUTABLE_BUSINESS_KEY_CHANGED**, HOLD/rekey review. |
| Add B06 original into a new source snapshot. | Source coverage becomes 12/12, yet CDEs must recompute from **B06's payload** rather than assuming validity. |
| Drop tenant from `BusinessKey`. | Cross-tenant false duplicates; exact member oracle FAILS. |
| Use `(tenant,orderNo,amount)`. | False negative on A02/A04; oracle FAILS. |
| Pick A05/v1 as current. | Current amount becomes 2520 instead of 2530; revision oracle FAILS. |
| Count payment retry P-B03 as a new capture. | Capture count 6 instead of 5, wrong raw captured sums; payment oracle FAILS. |
| Fix B03 customer C99→C03 via approved correction. | Reference match rises 9→10 on new snapshot; historical R1 stays FAIL. |
| Replace `AS_OF` with `Instant.now()`. | Freshness oracle loses reproducibility; test must FAIL or redefine snapshot/time policy. |
| Source manifest not final. | **NOT_EVALUATED/REJECT**, no full-source PASS declared. |
| Customer reference service timeout. | Appropriate **NOT_EVALUATED_DEPENDENCY/INFRA**; never mark all customer IDs invalid. |

Variants must carry **separate fixture versions and expected oracles**; never edit golden values while testing code to "match" a logic bug.

## 9. From CDE Metrics to Quality and Publication Decisions

### 9.1. Distinguishing Quality Outcome, Evidence Coverage, and Publication

A result should not merely store `passed=true/false`. Use three axes:

```text
execution:
  SUCCEEDED | FAILED | NOT_STARTED | CANCELLED

quality_outcome:
  PASS | DATA_FAIL | PARTIAL_UNPROVEN |
  NOT_EVALUATED | NOT_APPLICABLE

publication:
  RELEASE | HOLD | QUARANTINE | APPROVED_EXCEPTION
```

Accompanied by:

```text
source_presence_expected_n
source_presence_observed_n
rule_assessed_n
rule_eligible_n
rule_violation_n
rule_violation_unit
rule_evidence_ref
source_snapshot_id / reference_snapshot_id
as_of / rule_version / rule_owner
```

**Fail-closed** means refusing to publish when required evidence is missing. It does **not** mean blaming data as bad when Java times out or a reference is not final. A check that ran cleanly and found amount −10 has `execution=SUCCEEDED,quality=DATA_FAIL`; a check that could not run due to a dependency has `NOT_EVALUATED_DEPENDENCY` and an **unknown** violation count, never defaulted to 0.

### 9.2. Per-Rule Results on the Fixture

| Rule | Result in Snapshot | Evidence Coverage | Gate / Triage |
|---|---|---|---|
| R01 Source presence | **DATA_FAIL** (11/12) | Verified expected manifest 12. | HOLD, locate B06. |
| R02 Customer required | **DATA_FAIL** (A03 NULL) | 11/11 current observed assessed; 1 expected B06 unknown. | HOLD, fix A03 and backfill B06. |
| R03 Amount positive | **DATA_FAIL** (A06 −10) | 11/11 current observed assessed; B06 unknown. | HOLD, source amount correction. |
| R04 Customer reference | **DATA_FAIL** (B03/C99) | 10/10 non-null observed references tested; B06 unknown. | HOLD, customer mapping investigation. |
| R05 Order business key | **DATA_FAIL** (A02, A04) | 11 current observed source identities; manifest missing B06. | HOLD, preserve both collision members. |
| R06 Paid capture present | **PASS on observed PAID subset** (5/5) | Observed PAID scope complete; full source B06 unknown. | Do not grant global release on R06 alone. |
| R07 Paid amount match | **DATA_FAIL** (B03 diff 10) | 5/5 observed PAID captured, 4 match. | HOLD, finance reconciliation. |
| R08 Freshness A | **PASS** (20m) | Source event timestamps visible at as-of. | Monitor independently of gaps. |
| R08 Freshness B | **DATA_FAIL** (40m) | B latest visible event B05; manifest still missing B06. | HOLD/alert source liveness. |
| R09 Source identity integrity | **PASS** (zero conflicts) | 14 raw receipts / 12 versions verified. | Continue, monitor retries. |
| R10 Payment identity integrity | **PASS** (zero conflicts) | 6 payment receipts / 5 canonical captures verified. | Continue, monitor retries. |

R08 is a **per-tenant** rule so it produces two outputs; do not casually call this "11 rules" without specifying grain. One metric can PASS payment key uniqueness while FAILING payment amount reconciliation.

### 9.3. Publication Gate Decision Tree

```mermaid
flowchart TD
    A["Manifest + source / payment / reference snapshots final?"]
    B["NOT_EVALUATED / HOLD"]
    C{"Identity, version and payload trusted?"}
    D["QUARANTINE + HOLD"]
    E{"Any verified P0 DATA_FAIL?"}
    F["HOLD + business incident"]
    G{"Required scope fully evaluated?"}
    H["PARTIAL_UNPROVEN / HOLD"]
    I{"All required rules PASS or approved N/A?"}
    J["RELEASE with evidence manifest"]
    K["HOLD / review exception"]
    A -->|"No"| B
    A -->|"Yes"| C
    C -->|"No"| D
    C -->|"Yes"| E
    E -->|"Yes"| F
    E -->|"No"| G
    G -->|"No"| H
    G -->|"Yes"| I
    I -->|"Yes"| J
    I -->|"No"| K
```

In the fixture, **R01, R02, R03, R04, R05, and R07 have P0 violations**; additionally R08/B fails. Hence **HOLD**, even though R06/R09/R10 PASS. Preserve **all reason codes** rather than picking only the "first failure," as each group has distinct owners and recovery paths.

### 9.4. At Which Scope Can Release Happen?

A business might want to release tenant A ahead of tenant B. Yet in the fixture:

- **A** has complete source 6/6, but has missing customer A03, negative amount A06, and duplicate A02/A04.
- **B** is missing B06, unmatched customer C99, payment diff 10, and stale freshness.

Under the P0 policy in Section 5, **neither tenant is eligible to publish the full order product**. If the business accepts partial publishing by partition, it needs a **signed exception** naming tenant/order IDs/consumers/expiry, never disguised as a full PASS.

### 9.5. When One Error Is Confirmed and Source Remains Incomplete

Suppose after checking the 11 observed orders, R03 sees `A06.amount=-10`. That is a **proven DATA_FAIL** even though B06 has not arrived. However, the **invalid amount rate across all 12 expected orders** is not known exactly:

- At least **1** invalid current order has been observed.
- B06 has no payload yet and could be valid or invalid.
- If every expected UID corresponds to one order requiring validation, the full-population invalid count lies in **[1,2]**.
- The full invalid rate lies in **[1/12, 2/12] ≈ [8.33%, 16.67%]**; this is a **deterministic interval due to missing data**, not a statistical confidence interval.
- The observed-subset invalid rate is **1/11 ≈ 9.09%**.

For R02, missing customer A03 alongside missing B06 likewise puts the **full missing-customer count in [1,2]**. For R05, one duplicate group is proven, yet B06 could form a **new duplicate group** or join an existing one; never report that the entire source has exactly 1 group before all expected events arrive.

### 9.6. Distinguishing Exception, Suppression, and Remediation

| Concept | Meaning | Example |
|---|---|---|
| **Exception** | Business accepts risk with explicit expiry, approval authority, and scope. | Allowing test reporting on records that do not affect settlement. |
| **Suppression** | Deduplicating repeated alerts/pages while the same incident is open. | A B06 gap reported every 5 minutes triggers only one parent incident. |
| **Remediation** | Source fixes data and emits an authoritative correction; re-evaluate. | B03 corrected customer/capture values, A06 fixed amount. |
| **Quarantine** | Isolating suspect records/scope while preserving raw evidence. | Two independent source orders A02/A04 sharing an order number. |
| **Replay/backfill** | Recovering data or re-running controls on a new snapshot. | B06 is resent with the right UID, then R01/R02/R05 recompute. |

Never convert a historical snapshot's `DATA_FAIL` to `PASS` simply because an alert was ACKed or an exception approved. Quality facts and publication decisions have separate lifecycles.

### 9.7. Sample JSON Result

```json
{
  "evaluation_run_id": "SYN-CDE-R1",
  "rule_id": "R05_ORDER_KEY_UNIQUE",
  "rule_version": "KEY_V1",
  "entity_grain": "current_order_header",
  "source_snapshot_id": "ORD-S1",
  "expected_manifest_id": "MAN-S1",
  "as_of": "2026-12-09T10:15:00Z",
  "business_key_components": [
    "tenant_id",
    "canonical_order_no"
  ],
  "source_expected_n": 12,
  "source_observed_n": 11,
  "assessed_current_order_n": 11,
  "distinct_business_keys_n": 10,
  "duplicate_groups_n": 1,
  "extra_occurrences_n": 1,
  "affected_current_orders_n": 2,
  "duplicate_members": [
    {
      "tenant": "A",
      "canonical_order_no": "ORD-002",
      "source_order_uids": ["A02", "A04"]
    }
  ],
  "quality_outcome": "DATA_FAIL",
  "source_population_fully_present": false,
  "publication_decision": "HOLD",
  "reason_codes": [
    "DUPLICATE_SCOPED_BUSINESS_KEY",
    "SOURCE_PRESENCE_INCOMPLETE"
  ],
  "evidence_ref": "restricted://synthetic/SYN-CDE-R1/R05"
}
```

This is an **illustrative contract**, not a live response or generated artifact. `DATA_FAIL` holds because the collision exists, while `source_population_fully_present=false` prevents claiming all business keys across the full source were verified.

## 10. Integrating Data Profiling, Anomaly Detection, and Quality Over Time

### 10.1. Start With Profiling Before Enforcing Thresholds

After listing CDEs, the goal is to **understand each field's and source's baseline**, rather than assuming every daily rate is noise. A minimal profile:

| Group | Profiling Question | SQL Concept |
|---|---|---|
| Population | How many expected / current source / physical receipts? | Grain-accurate `COUNT(*)`, manifest anti-join. |
| Null/blank | How many NULL `customer_id` or blank order numbers? | `FILTER`, invalid reason codes. |
| Domain | Are status/currency values in the approved set? | NULL-safe `NOT IN`, domain table join. |
| Numeric | Amount min/max, zero/negative, percentiles, drift? | `MIN/MAX,percentile_cont`, histogram. |
| Identity | How many source revisions, raw retries, business duplicate groups? | Group separately by event version and business key. |
| Reference | Any source customers unmatched in ref snapshot? | Tenant/as-of `LEFT JOIN`/`NOT EXISTS`. |
| Time | Latest event time, ingest lag, missing intervals, late updates? | `MAX(valid_event_ts)` + expected timeline. |
| Money | Paid amount vs captured amount, payment ID conflicts? | Source order UID join, currency-aware reconciliation. |
| Coverage | Which jobs/rules failed to run; are dependencies ready? | Expected evaluations vs result ledger. |

Profiles must **retain raw invalid evidence** and present aggregates without leaking PII. On real data, starting with profiling catches contract drift before CDE thresholds block operations.

### 10.2. Add Baselines and Anomaly Detection Without Masking P0 Rules

An anomaly detector can monitor:

```text
daily missing-source-id rate
duplicate-key group rate by tenant
customer reference mismatch rate
amount negative/zero rate
paid-capture reconciliation diff
event freshness p95 / worst-case per source
schema drift and new enum values
```

However, anomaly detection **does not replace deterministic rules**. `A06.amount=-10` violates an approved predicate even if yesterday also had many negative amounts; you do not wait for "≥3 sigma deviation" to call it a violation. Conversely, an unusual spike in a valid metric may warrant investigation even before crossing a P0 threshold.

### 10.3. Multi-Period Comparisons Must Keep the Same Contract

Comparing `R05 uniqueness` across days is meaningful only if:

- Key scope/normalization `KEY_V1` did not change, or a bridge/migration exists.
- Current order/CDC tombstone semantics are compatible.
- Tenant membership/coverage is documented.
- Source manifests and as-of cutoffs are compatible.
- Population counts/denominators share the same grain.

If on Tuesday the key switched from `(tenant,order_no)` to `order_no`, a surge in duplicate groups may stem purely from **a semantic rule change**, not source degradation.

### 10.4. Monitoring Drift and Distributions

A `tenant×day` profile can track:

- Distribution of paid vs new statuses (business mix).
- Distribution of amount ranges (without treating negative values as valid current business truth).
- New customer IDs or customer-reference miss rates.
- New order number prefixes or normalization issues.
- Time between successive valid source events and freshness SLO.
- Number of `NOT_EVALUATED` rule outcomes versus `DATA_FAIL`.

Separate **data drift** from **data corruption**: legitimate business volume growth shifts distributions, whereas a parser bug can cause 100% NULLs and clearly violate a CDE. Drift metrics are signals for review, never automatic grounds to drop records.

### 10.5. Error Budgets Do Not Permit P0 Data Corruption

A product may have a 99.5% monthly average source coverage SLO; that does not permit releasing an incorrect payment or duplicate source key because "there is error budget left." Distinguish:

- **Platform availability/error budget:** did the evaluator run and return verified results by deadline?
- **Data latency/error budget:** share of windows/records arriving on time.
- **Business integrity guardrails:** zero P0 key collisions in critical current orders, zero unauthorized payment mismatches for settlement.

Risk acceptance must be decided by domain owners, never inferred from platform availability SLOs.

### 10.6. Multi-Dimensional KPI Dashboard

```text
SOURCE / COVERAGE
  expected order UIDs: 12
  canonical current orders: 11
  missing source UID: B06
  source presence: 91.67%

IDENTITY / VALIDITY
  order raw: 14; version rows: 12; retries: 2
  current: 11; superseded revisions: 1
  unique scoped keys: 10; duplicate group: A/ORD-002
  customer null: A03; amount invalid: A06

REFERENCE / PAYMENT
  customer ref matches: 9/10 (B03/C99 missing)
  paid capture present: 5/5
  paid amount matches: 4/5 (B03 delta 10)
  paid orders 1030; captured 1020

FRESHNESS / RELEASE
  A: 20 minutes (PASS)
  B: 40 minutes (FAIL)
  overall publication: HOLD
```

Never collapse these numbers into **a single green/red score** and discard the breakdown. An arbitrary KPI averaging completeness and uniqueness can mask a severe payment incident.

## 11. From Small Example to Production DATA_QUALITY Architecture

### 11.1. Components and Input/Output Contracts

```mermaid
flowchart TD
    E["Expected source manifests<br/>signed scope / cutoff"]
    I["Immutable raw receipts<br/>source offsets / ingest commit"]
    V["Event identity + revisions<br/>canonical current view"]
    K["CDE / key registry<br/>owner and rule versions"]
    X["Reference snapshots<br/>customer + payment"]
    Q["Rules + metrics<br/>SQL/Java exact evidence"]
    A["Attempt ledger + watchdog<br/>no job / timeout / blocked"]
    Z["Quality result history<br/>run/snapshot/as-of"]
    P["Versioned release gate"]
    R["Incident + remediation<br/>backfill/replay"]
    E --> Q
    I --> V --> Q
    K --> Q
    X --> Q
    A --> Q
    Q --> Z --> P
    P -->|"HOLD"| R
    R -->|"new authoritative snapshot"| V
```

**Never keep everything in a single Java HashMap or a single SQL view** when sources span multiple workers, retries, or distributed partitions. Protect replay, current views, snapshot consistency, and evaluation outputs with durable storage.

### 11.2. Durable Uniqueness in the Database

For a **current authoritative order headers** table under a one-order-per-tenant-and-order-number contract, you can define:

```sql
CREATE TABLE current_order_claim (
    tenant_id text NOT NULL,
    canonical_order_no text NOT NULL,
    source_order_uid text NOT NULL,
    source_revision bigint NOT NULL,
    source_snapshot_id text NOT NULL,
    PRIMARY KEY (tenant_id,canonical_order_no),
    UNIQUE (tenant_id,source_order_uid),
    CHECK (canonical_order_no <> '')
);
```

This is **illustrative DDL, not executed in this lesson**. If A02 and A04 share `A/ORD-002`, `PRIMARY KEY` blocks two claims in the current table, yet **does not decide which one is right**. Staging/quarantine and a durable collision-case ledger are needed; `ON CONFLICT DO NOTHING` alone silently drops events and hides duplicates if the existing owner is not checked.

### 11.3. Transactional Claims and Concurrency

Two consumers W1/W2 might both observe `A/ORD-002` absent from local maps:

```text
W1 receives A02 → tries claim A/ORD-002
W2 receives A04 → tries claim A/ORD-002
W1 succeeds claim
W2 gets durable conflict
W2 must record A02/A04 collision + quarantine
```

A database unique index protects atomic key claims at the DB boundary, while source data must still be preserved when a write is rejected. Required controls:

1. Idempotency key for physical receipt/source event version.
2. Unique claim matching the exact business scope.
3. Transaction/revision fencing so a late A05/v1 never overwrites v2.
4. Collision event + outbox inside a durable transaction.
5. Broker ACK **after** commit and idempotent replay.
6. Batch full-snapshot reconciliation to catch records bypassing write paths.

`ConcurrentHashMap` protects only threads inside one JVM; it does not protect uniqueness across service instances or cross-partition ingestion.

### 11.4. CDC Revisions, Deletes, and Corrections

A payment adjustment or order correction may arrive late:

- `A05/v2` keeps key `ORD-005`, amount 80→90. Current amount +10 without **increasing order count**.
- If A05/v3 changes key `ORD-005→ORD-999`, that is an **immutable-key violation** unless the source has an approved rekey contract.
- If an order is tombstoned, freeing its business key depends on the reuse policy; never delete current and immediately reissue keys by default.
- If B06 arrives after 10:15, current source coverage may rise; historical R1 at 10:15 still records B06 missing.
- If B03's customer is fixed C99→C03, reference match may reach 10/10 in the new snapshot, while payment diff 10 persists until another correction arrives.
- If a source event shifts business windows, reconcile old/new windows, retract old contributions, and retain lineage.

For published metrics, **current views may upsert/retract**, yet **historical as-of evidence must never be blindly erased**.

### 11.5. Schedule, Watermarks, and Data Finality

A source may emit late or out-of-order data. DQ evaluation `as_of` differs from streaming runtime event-time watermarks. You need:

- Source manifest finality (which UIDs were expected?).
- Source commit offset/LSN and transaction visibility.
- Event-time window and permitted lateness policy.
- Reference/payment snapshots with compatible effective/commit times.
- Idleness handling if source partitions stop emitting.
- Deadlines for the quality evaluator and consumer publication.

**A source having a fresh latest event does not prove prior IDs are complete.** Nor does an advancing watermark prove all source/customer/payment references are valid; expected manifests and DQ controls remain mandatory.

### 11.6. When a System Lacks Expected Source IDs

Many sources publish only `expected_count` or control totals without listing event IDs. In that case:

- Compare observed count against signed expected count to detect mismatches, though you cannot pinpoint **exactly UID B06** if the producer omits identities/partitions.
- Add source offsets, partition counts, reconciliation manifests, or heartbeat checkpoints to investigate gaps.
- Avoid deriving expected counts from observed `COUNT(*)`.
- When real business event volume is legitimately 0, require an authoritative **empty manifest** so zero is not mislabeled missing.

In this lesson we have an expected UID set to illustrate detailed anti-joins; production may require building new control-plane metadata before finalizing completeness targets.

### 11.7. Performance at Scale

| Risk | Solution | Correctness Guard |
|---|---|---|
| Millions of receipts and retries | Partition/prune by source, tenant, window, source snapshot; incremental canonicalization. | Never filter out valid late/backfill records. |
| Cross-shard duplicate keys | Repartition by canonical business key or durable shared key registry. | Exact group member parity, never sum faulty local distinct counts. |
| Heavy reference joins | Keyed/snapshot-indexed reference joins, version-scoped caching. | No one-to-many fan-out, no stale customer master. |
| Multiple captures/refunds | Payment event ledger + source-authoritative net settlement aggregation. | Currency, status, source order UID join. |
| Frequent DQ evaluations | Versioned materialized rule states, idempotent increments/retractions. | Re-run full golden oracle, source coverage parity. |
| SQL plan regressions | `EXPLAIN (ANALYZE,BUFFERS)` with load budgets, index/partition tests. | Faster execution that drops B06 **FAILS** correctness. |
| Memory pressure in Java workers | Bounded batches/state stores, streaming iterators, backpressure. | Identity/member evidence stays intact; no approximate PASS. |

**Never keep a `HashSet/order_no` per worker and sum `COUNT(DISTINCT)` across workers** if the same business key can land on two partitions. Global uniqueness must be checked at the right scope.

### 11.8. Operational Result Storage

A quality evidence record should contain:

```text
evaluation_id,run_id,rule_id,rule_version
tenant_id,data_product,entity_grain
source_snapshot_id,reference_snapshot_id,payment_snapshot_id
manifest_id,manifest_finalized_at,as_of,window_start,end
expected_n,observed_n,assessed_n,invalid_n
violation_unit,violation_member_refs
business_key_components,normalization_version
raw_receipt_n,event_version_n,verified_retry_n
current_entity_n,source_missing_uids_ref
quality_outcome,execution_state,root_cause
publication_state,decision_owner,exception_ref
attempt_id,attempt_status,committed_at,evidence_ref
```

Sensitive source/tenant values can be shielded via restricted refs; never expose payment identifiers or customer PII on pager dashboards. Decision history must explain to consumers why a dataset was held and when it was backfilled/released.

## 12. Integrated Incident Runbook: Find Root Causes Before Fixing

### 12.1. Triage Principles When Multiple Rules Turn Red

In the fixture there are at least six issue groups:

1. **B06 missing** per expected manifest.
2. **A03 NULL customer ID**.
3. **A06 negative amount**.
4. **B03 customer C99 unmatched in reference**.
5. **A02/A04 duplicate business order number in tenant A**.
6. **B03 paid capture off by 10**; plus tenant B **stale by 40 minutes**.

All of these can trigger **HOLD**, yet they do not share a single root cause. Do not open one generic "low quality" ticket and ask one team to fix everything. Use a **run-level parent incident** linking each typed finding; each finding has an owner, evidence, consumer impact, and recovery procedure.

### 12.2. B06 Missing: Source Completeness

**Evidence:**

```text
manifest MAN-S1,final=true
expected B01..B06
current source snapshot ORD-S1 observed B01..B05
missing=B06,coverage_B=5/6=83.33%
overall source presence=11/12=91.67%
```

**Runbook:**

1. Verify manifest version, producer commit cutoff, source tenants, and business window.
2. Trace source event/CDC offsets or API request logs for B06. The record may never have been emitted, may sit in the broker, or may have been rejected by a parser or quarantined.
3. Distinguish **producer not emitted** from **ingestion lost** before assigning ownership.
4. Do not count physical retries of A02/B03 to make source count look complete.
5. HOLD release; if appropriate, quarantine tenant B or affected consumer scope.
6. When B06 is backfilled, preserve actual commit/ingest timestamps and create a **new snapshot R2**.
7. Re-evaluate required customer, amount, business key, payment status, and freshness for B06; never mark PASS merely because a row appeared.
8. Reconcile downstream published data, preserving historical R1 missing evidence.

If the manifest is untrusted, the proper status is `UNKNOWN_EXPECTED/NOT_EVALUATED` rather than hunting for B06 in received data.

### 12.3. A03 Customer NULL: Required CDE Missing

`A03.customer_id=NULL` is a **proven field completeness failure**:

- Inspect source payload, serializer, schema transformation, and CDC change event.
- Check whether business allows anonymous guest orders. **In this case the contract forbids them**, so it is an error.
- If guest checkout were valid in a real domain, establish a new business rule rather than "filling a default customer" to pass tests.
- Source owner produces an authorized correction/revision, keeping original evidence and expected UID.
- Re-evaluate `R02`; `R04` evaluates references only after a non-null customer ID exists.

Never replace `NULL` with 0 or a generic `"UNKNOWN"` customer record and call it complete. Filling an inaccurate value converts a completeness issue into an accuracy issue.

### 12.4. A06 Negative Amount: Validity and Business Handling

`A06.amount=-10` is a **proven rule violation** of the `amount>0` contract for order headers.

1. Check whether this is an **order amount** or a **refund/credit note** misclassified by schema.
2. Check currency, discounts, taxes, rounding, and sign conventions.
3. If it is a valid refund, it belongs to the **refund entity/grain**, without arbitrarily altering the order header contract.
4. If the source order is wrong, fix via an authoritative revision without overwriting current DQ history.
5. After correction, verify positive amount, payment status, current totals, and consumer reconciliation.

Key point: `amount>0` is **validity**; amount 100 instead of 110 still passes validity yet fails **accuracy**. Thus R03 does not replace R07/payment reconciliation or a pricing source-of-truth check.

### 12.5. A02/A04 Duplicate Business Order Number

```text
BusinessKey(A,ORD-002)
  A02 (source UID A02,amount 200,PAID)
  A04 (source UID A04,amount 250,PAID)
```

The two orders have **independent source UIDs**; they are **not** retries or revisions.

1. Retain both A02/A04 and payment links P-A02/P-A04.
2. Check whether the order domain issued duplicate numbers, two entities shared a code, or a source migration created aliases.
3. Never join payments by `ORD-002` as that cross-matches captures.
4. Never pick `MAX(amount)` or `MAX(ingested_at)` to drop an order.
5. Obtain source-of-truth, approvals, and downstream references; if rekeying/merging is required, version the correction.
6. Replay the exact affected keys, verify current uniqueness, and check consumer FKs/aggregates.

Issuing unauthorized repairs may turn dashboards green while corrupting **true monetary totals and order counts**.

### 12.6. B03 Customer Reference C99 Missing

`B03.customer_id=C99` is **non-null**, so it does not violate R02. Yet `C99` is absent from **tenant B/REF-S1**, so **R04 FAILS**:

1. Verify source key, tenant scope, reference snapshot effective/commit time, and authority.
2. Check for missing CDC rows, authorization filters, alias mappings, or merged/deleted customer records.
3. If the reference is final per policy and C99 truly does not exist, open a source customer-ID integrity issue.
4. If the reference is not final or lookup returns HTTP 503, mark **NOT_EVALUATED_REFERENCE** rather than a false invalid customer.
5. Upon repair, record an approved correction/mapping and re-evaluate against the matched reference snapshot.

Never use tenant A's reference to "rescue" B03 without enterprise-confirmed tenant mapping.

### 12.7. B03 Payment Mismatch

```text
Order B03   amount=330 VND
Capture     amount=320 VND
Difference  =10 VND (synthetic units)
```

1. Check payment capture ID, merchant, source order UID, status, and settlement snapshot `PAY-S1`.
2. Verify the **one full capture per PAID order** assumption, with no refunds/fees/partial captures.
3. Check authorized order revisions and the payment gateway settlement log.
4. Preserve the exact mismatch 10; do not attribute it to currency mismatch when both are VND.
5. Distinguish **wrong order pricing** from **capture shortfall** using source truth.
6. Once a signed correction arrives, re-evaluate R07 and affected aggregates.

R06 capture presence `5/5 PASS` **does not** turn R07 amount match `4/5 FAIL` into PASS. Presence and reconciliation are separate dimensions.

### 12.8. Tenant B Freshness and Source Completeness

At 10:15, B's latest visible event is B05 at 09:35, age 40 minutes. Threshold 30 minutes ⇒ FAIL. A's latest is 09:55, age 20 ⇒ PASS.

However:

- B freshness FAIL **does not prove** what B06's `event_ts` is, since B06 has not arrived.
- A freshness PASS **does not prove** A has valid customer/amount/business-key values.
- A replay of old B05 at 10:14 can make `MAX(ingested_at)` look recent while `MAX(event_ts)` stays 09:35.
- A source event clock skewed into the future requires `INVALID_FUTURE_EVENT_TS` and clock-skew policy, never turning negative age into PASS.

Monitor **event age, canonical ingestion age, expected-source coverage, and watermark/heartbeat** separately. If B06 arrives late, record the historical deadline breach and re-evaluate.

### 12.9. When Reference/Payment Snapshots Are Not Ready

The golden set assumes `REF-S1` and `PAY-S1` are final. If production lacks them:

```text
customer ref unavailable
  → R04 NOT_EVALUATED_DEPENDENCY / HOLD

payment service times out
  → R06/R07 NOT_EVALUATED_INFRA or dependency

source manifest missing
  → R01 UNKNOWN_EXPECTED / NOT_EVALUATED
  → R02/R03/R05 cannot claim full-source PASS
```

**Never substitute an empty table for a missing reference** and flag every customer ID invalid. Never `COALESCE(payment_amount,0)` when the target is not final and declare all money mismatched. Use bounded retries for transient errors; wait for readiness signals on unfinalized snapshots.

### 12.10. When One Fix Improves Metrics While Other Errors Remain

Suppose:

1. B06 is backfilled properly, raising source coverage to 12/12.
2. B03 customer ID is fixed to C03, improving reference match.
3. Payment B03 remains 320 vs order 330.
4. A02/A04 remain duplicate keys, A03 stays NULL, and A06 stays −10.

**Publication remains HOLD.** Improvement in one rule does not alter verdicts of still-failing rules. Keep compatible snapshots/cutoffs and retain historical evaluations to track remediation progress.

### 12.11. Evidence for Postmortem

```text
incident_id,parent_run_id,first_detected_at
source_system,tenant_id,data_product,affected_consumer
manifest_id,expected_ids_ref,source_snapshot_id
reference_snapshot_id,payment_snapshot_id,as_of
rule_id,rule_version,normalization_version
actual numerator,denominator,threshold,metric_unit
source_event_id,source_revision,physical_receipt_ref
business_key,duplicate_member_refs
violation_reason,payload_digest,reference_lookup_ref
payment_capture_uid,amount_diff,currency
owner_team,triage_category,root_cause_evidence
repair_source_commit,replay_run_id,approved_exception_ref
historical_outcome,current_outcome,consumer_ack
```

**Never close an incident merely because a final query returned 0 violations.** You must verify source presence, proper CDE rules, evidence of authoritative corrections, and consumer reconciliation.

## 13. Typical Mistakes When Defining Keys, CDEs, and Objectives

### 13.1. Using a Database Primary Key as a Business Key

Two rows with different `row_id` values can still share `(tenant,order_no)`. A surrogate ID protects storage rather than proving business uniqueness. Define grain and uniqueness according to the business contract.

### 13.2. Omitting Tenant From the Business Key

`A/ORD-001` and `B/ORD-001` are two valid orders. Grouping solely by `order_no` creates false positives. A business key must include namespace/legal entity/fiscal period as required by the domain.

### 13.3. Adding Amount or Status to the Immutable Key

A02/A04 have amounts 200/250; using `(tenant,order_no,amount)` lets the duplicate slip through. A revision of A05 changing amount 80→90 also creates a bogus "new entity." Immutable identity is not the entire payload.

### 13.4. Treating Receipt Retries as Extra Orders

`r13` and `r14` are exact repeats of A02/B03 source versions. Counting 14 physical rows as 14 current orders corrupts all numerators/denominators, especially revenue and uniqueness.

### 13.5. Treating A05/v1 and v2 as Two Current Orders

Only A05/v2 amount 90 is the authoritative current version under the source revision contract; v1 amount 80 belongs to history. Counting both creates false duplicate/key counts or wrong totals.

### 13.6. Deleting Duplicates Before Measuring

`Map.put(businessKey,order)` or `DISTINCT ON (tenant,order_no)` can silently drop A02/A04, reducing group count to 0. Record collision evidence before resolution.

### 13.7. Joining Payments by Order Number

A02/A04 share ORD-002 yet are two distinct source orders. Joining payments on order number multiplies rows or mislinks captures; use the stable `(tenant,source_order_uid)` in the fixture.

### 13.8. Failing to Verify Customer Reference Snapshot Finality

B03/C99 unmatched is only a reliable data finding if `REF-S1` is final, matches tenant/as-of, and has no faulty access filters. An unavailable reference service does not prove C99 does not exist.

### 13.9. Using One Denominator for All CDEs

Customer-required `10/11`, reference `9/10`, paid amount match `4/5`, and source presence `11/12` have **different populations**. Combining them into `(10+9+4+11)/(11+10+5+12)` produces no meaningful quality score without an approved composite policy.

### 13.10. Using `COUNT(*)=0` Without a Manifest to Report 100%

If the producer sent nothing and the expected manifest is not final either, `0/0` is not PASS. Emit `UNKNOWN_EXPECTED/NOT_EVALUATED` and inspect orchestrator/producer readiness.

### 13.11. Treating Valid Format as Accuracy

`ORD-002` matches regex yet is duplicated. Amount 330 is positive yet mismatches capture 320. C99 fits the customer ID shape yet is absent from the master. Validity checks syntax/allowed values; it never replaces uniqueness, accuracy, or consistency.

### 13.12. Treating Latest Event as Proof of Data Completeness

A's latest event 09:55 is fresh at 10:15, yet A03 is null, A06 is invalid, and A02/A04 are duplicates. `MAX(event_ts)` reflects only recency of partial source content; it does not replace expected UID completeness or CDE rules.

### 13.13. Using `MAX(ingested_at)` to Measure Business Event Age

An old retry ingested recently makes ingestion age appear small even when event age is large. Distinguish `last_raw_receipt_at`, `last_new_canonical_event_at`, and `last_valid_event_ts`.

### 13.14. Treating Payment Capture Presence as Amount Match

R06 PASSES 5/5 while R07 FAILS 4/5. A capture can be present yet have the wrong amount. Separate controls are needed for identity, presence, amount, currency, and approved settlement rules.

### 13.15. Taking Current Sum as Valid Revenue

`current orders total=2530` includes NEW orders and negative A06. That is not PAID revenue. `paid order amount=1030` is not settled revenue either because capture sum is 1020. Report financial revenue only as defined by business accounting recognition/settlement policy.

### 13.16. Over-Aggressive Normalization

Stripping hyphens or unapproved Unicode compatibility folding can merge two valid distinct codes. Use versioned normalization with tests; SQL `UPPER(BTRIM)` and Java `strip/ROOT` agree only within this ASCII fixture.

### 13.17. Conflating Subset Evaluation With Whole-Source Evaluation

R06 PASSES on 5/5 observed paid orders while B06 is unknown. Declaring "all expected PAID orders have captures" risks a false green. One **verified DATA_FAIL** in a subset suffices to block a zero-tolerance gate, whereas **whole-population PASS** demands full source evidence.

### 13.18. Average Quality Scores Masking P0 Risk

A product with 9 passing rules and 1 payment mismatch may still require HOLD. Never set a "90% score" threshold to release on average when settlement mismatches are P0 zero-tolerance.

### 13.19. Setting Targets Without Business Impact

A CDE may require a 100% target even when current data is 90%; conversely, an optional label may tolerate missingness. Choose thresholds based on consequences, consumer SLAs, source capability, and explicit acceptance—never blindly copying common numbers from dashboards.

### 13.20. Job Did Not Run Yet Findings Are Empty

If the SQL/Java evaluator times out or the scheduler never launches, the failures table may stay empty. That does not prove clean data. Expected evaluations, attempt ledgers, and watchdogs must operate independently, classifying `NOT_EVALUATED_INFRA` and gating HOLD.

### 13.21. Dropping Evidence Lineage During Data Repairs

Backfilling B06 and overwriting history erases R1's state and the period when consumers saw missing sources. Retain revisioned results, true ingest/commit timestamps, approvals, and replay links.

### 13.22. Ignoring Access and Privacy in CDE Design

Customer keys and payment references can be sensitive. Dumping raw payloads into logs for evidence inspection introduces risk. Use restricted audit stores, masking, tenant isolation, and role-based approvals.

## 14. Integrated Practice Exercises

Exercises 1–9 use the exact **MAN-S1 / ORD-S1 / PAY-S1 / REF-S1 snapshots** at `as_of=2026-12-09T10:15:00Z`. Changes within one exercise are **independent variants**, not cumulative across exercises. Exercise 10 is a production design scenario. When answering, distinguish *physical receipt, event version, current logical order, business key, payment capture, and expected source identity*.

### Exercise 1 — Setting Proper Grain and Keys

1. Define the grain of order headers, order versions, raw receipts, order lines, payments, and customer references.
2. Write the composite source identity of A02 and A05/v2.
3. Write the order-header business key per case; why must it include tenant?
4. Are A/ORD-001 and B/ORD-001 business duplicates under the current contract?
5. Why are A02 and A04 considered a business-key collision?
6. Do A05/v1 and A05/v2 create a new duplicate group?
7. Why is `(tenant,order_no,amount)` the wrong key for the case's order header?
8. If an order has 3 lines, what should a line-level uniqueness key add?
9. Which key does a payment capture need, and which field joins it to an order?
10. If ERP and API both describe an order, what evidence is needed before merging entities?

### Exercise 2 — Ranking CDEs and Assigning Owners

1. Under rubric `I×E×L`, compute the score of the order business key when I=5, E=5, L=3.
2. Compute the customer ID score when I=5, E=4, L=3.
3. Compute the amount/currency score when I=5, E=5, L=2.
4. Why does a high score not imply that the field's current quality is low?
5. Can `optional_display_label` with score 4 still have a required schema check?
6. If a payment amount is formatted as a positive number, can we conclude business accuracy?
7. Who should sign off on business-key scope and order number reuse?
8. Who is responsible for confirming `REF-S1` finality/authority?
9. Who decides whether to fix order 330→320 or capture 320→330?
10. For customer ID, list three types of privacy/audit metadata to record.

### Exercise 3 — Layering Receipts, Revisions, Current State, and Source Presence

1. How many expected source IDs exist per tenant and overall?
2. Identify the exact single expected UID that has not arrived.
3. Count raw order receipts, verified retries, and versioned source rows.
4. How many superseded revisions exist? Name the version.
5. How many current logical orders exist? How many per tenant A/B?
6. Compute global source coverage and tenant B source coverage.
7. Why is `raw receipts=14` not source coverage `14/12`?
8. Compute current order amount totals for A, B, and overall.
9. Compute raw order amount total and its difference from current.
10. Why must the entire `raw−current` difference not be treated as business duplicates?

### Exercise 4 — CDE Metrics and Exact Denominators

1. Compute `CustomerRequiredCoverage` and its witness ID.
2. Compute `PositiveAmountRate` and its witness ID.
3. Compute `ReferenceMatchRate` with the right denominator; why is A03 excluded from that division?
4. Compute distinct scoped business keys, duplicate groups, affected orders, and extra occurrences.
5. Compute `ExtraOccurrenceRate` over current eligible orders.
6. R02 is 10/11, R01 is 11/12. Can both be called "completeness" with the same denominator?
7. With B06 not yet arrived, compute the possible range of full missing-customer count out of 12 expected.
8. Compute the possible range of full amount-invalid count out of 12 expected.
9. For `customer_id=C99`, does required-field PASS or FAIL? Does the reference rule PASS or FAIL?
10. If the business contract allows guest checkout, what must change before treating A03 as valid?

### Exercise 5 — SQL Practice and Canonicalization

1. Why must the `expected` CTE originate from the manifest, not from `originals`?
2. Which error does an `INNER JOIN expected→current` drop?
3. Distinguish `SourceVersionKey` and `BusinessKey` in SQL grouping.
4. Why does `COUNT(*)` on raw easily inflate amount and event counts?
5. What risk does `DISTINCT ON (tenant,order_no)` pose before measuring R05?
6. What is the role of `ROW_NUMBER ORDER BY revision DESC` for A05?
7. If the same UID/revision has differing payloads, can we pick the earliest receipt and continue PASS?
8. If source revision A05/v3 changes `orderNo` to ORD-999, which quality outcome applies?
9. Why does `COUNT(DISTINCT ROW(...))` in SQL require understanding equality/NULL/canonicalization?
10. Name three improvements needed when applying the example SQL to large production CDC.

### Exercise 6 — Payment Reconciliation

1. List the exact five observed PAID source order UIDs.
2. How many physical payment receipts and canonical captures exist? Why?
3. Compute total paid order amount.
4. Compute total captured amount.
5. Which item has a discrepancy, and what is the amount diff?
6. Compute `PaidCapturePresence` and `PaidAmountMatchRate`.
7. Why can R06 PASS while R07 FAILS?
8. If payments are joined by `order_no` instead of `source_order_uid`, what error do A02/A04 cause?
9. If an order has two valid partial captures, how must rules R06/R07 change?
10. If the payment snapshot is not final, can missing captures be replaced with 0 and reconciliation marked FAIL?

### Exercise 7 — Freshness, Source Manifest, and Timing

1. Compute tenant A's latest event time and age at 10:15.
2. Compute tenant B's latest event time and age at 10:15.
3. With target ≤30 minutes, which source passes and which fails?
4. Why does source A passing freshness still have failing CDEs?
5. With B06 missing, can we deduce what B06's `event_ts` is?
6. How does a physical retry of B05 at 10:14 affect `MAX(ingested_at)` and `MAX(event_ts)`?
7. If a source `event_ts` lies significantly in the future, should negative freshness age count as PASS?
8. If manifest MAN-S1 is not final, can 11/12 source coverage be published as final proof?
9. If a source window has not reached its deadline, should a missing expected event be `MISSING_DUE` or `PENDING`?
10. When B06 is backfilled after `as_of` 10:15, how should historical R1 and current R2 differ?

### Exercise 8 — Java 17 and Exact Oracle

1. Why must the `SourceIdentity`, `SourceVersionKey`, and `BusinessKey` records be separate?
2. How does `canonicalizeOrders` collapse r13 and r14?
3. Why must current A05 be revision 2 amount 90?
4. Why must `businessKey` in Java use `Locale.ROOT`?
5. Which oracle catches an algorithm picking A05/v1 while still yielding count 11?
6. Which oracle catches dropping tenant scope while duplicate group count stays 1?
7. If r15 has A02/v1 amount 999, which exception is expected?
8. If A05/v3 changes the order number, which exception is expected?
9. If the same provider payment ID has payload captured amount 999 instead of 320, what is expected?
10. Why does the program fix `AS_OF` instead of using `Instant.now()`?

### Exercise 9 — Quality Gates, Incident Handling, and Remediation

1. Which P0 rules are FAILING on the golden snapshot?
2. Is R06 PASS on observed PAID 5/5 enough to release the entire source? Why or why not?
3. If both a proven DATA_FAIL and missing source B06 exist, how many issue dimensions must be reported?
4. Who should investigate the A02/A04 collision, and why not pick `MAX(amount)`?
5. B03 customer reference C99 is unmatched and payment differs by 10: can we declare for certain the payment is wrong?
6. If the customer service times out, what should R04's quality status be?
7. If the DQ evaluator did not run, is an empty findings table a quality PASS?
8. A fix restores only B06, while A03/A06/B03 remain unfixed: what is the release decision?
9. What metadata and authority does a P0 exception require?
10. Name at least five regression gates before rolling out a new SQL/Java detector.

### Exercise 10 — Designing a Production DATA_QUALITY Program

An enterprise operates order APIs, ERP CDC, a customer master, and a payment gateway. Data includes multiple tenants, partial refunds, multiple captures, idempotent retries, order revisions, and delayed source manifests. Design:

1. Order/payment/customer **grains and identities** with cross-source mapping.
2. A proposed schema for expected manifests and commit/snapshot cutoffs.
3. At least **8 CDEs** with impact, owner, privacy classification, and downstream consumers.
4. **10 rule contracts** with numerator/denominator, threshold, scope, frequency, and criticality.
5. An outline of SQL canonicalization, source coverage anti-joins, and global business-key grouping.
6. An outline of Java value objects and negative tests for same-version payloads/rekeying.
7. Payment reconciliation for captures/refunds/fees and multi-currency.
8. A quality gate distinguishing DATA_FAIL, PARTIAL, NOT_EVALUATED_INFRA, and dependencies.
9. At least **20 audit/lineage fields** and production SLIs/SLOs.
10. A runbook, canary, shadow rollout, and stop/rollback triggers if an optimizer drops data or alters metric semantics.

### 14.11. Suggested 100-Point Grading Rubric

| Category | Weight | Full Marks When |
|---|---:|---|
| Grain and business keys | **20** | Never confuses source UID, version, receipt, order no, tenant, and payment identity; covers immutability/rekeying. |
| CDE selection & ownership | **15** | Clear business impact, owners/references, privacy, and justified prioritization. |
| Quality metrics & thresholds | **20** | Six dimensions have exact numerators/denominators, scopes, as-of, severities, and gates. |
| Golden calculations/evidence | **20** | All counts/amounts/IDs exact; never hides B06 or A02/A04. |
| SQL/Java implementation | **15** | Canonicalization, joins, negative tests, source snapshots, correct group membership. |
| Operations, remediation, audit | **10** | Proper HOLDs, owner routing, backfill, historical evidence, and consumer reconciliation. |
| **Total** | **100** | Correctness and business semantics come before code speed. |

Learners may solve the exercises independently before checking Section 15. Whenever a code path returns the right total count yet wrong **member IDs, scope, or denominator**, correctness should not be marked passing.

## 15. Verified Answer Key and Solutions

### 15.1. Exercise 1 — Grain and Keys

1. **Current order header:** one active order source UID per tenant; **order version:** `(tenant,source_order_uid,revision)`; **raw receipt:** one delivery attempt; **order line:** `(tenant,source_order_uid,line_uid)`; **payment capture:** one provider capture business key; **customer reference:** one `(tenant,customer_id,reference_snapshot)`.
2. A02 source identity is `(A,A02)`; A05/v2 version identity is `((A,A05),revision=2)`. Source revision is not part of the logical identity used to count current orders.
3. Business key is `(tenant_id,canonical_order_no)`, e.g., `(A,ORD-002)`; tenant separates namespaces and prevents false duplicates between A/ORD-001 and B/ORD-001.
4. **No** under the case contract: A and B have independent order number namespaces.
5. A02 and A04 are **two independent source order UIDs** sharing `(A,ORD-002)`, creating a **business-key collision group** of size 2.
6. **No.** A05/v1 and v2 are two revisions of one source order; current retains only v2 amount 90 with the same business key.
7. Amount is mutable, changing identity on edits; meanwhile A02/A04 with amounts 200/250 split into distinct keys and the collision disappears. Status behaves similarly.
8. A line-level key includes `line_uid` or `line_number` per domain, e.g., `(tenant,source_order_uid,line_uid)`. Three lines on one order are not three duplicate headers.
9. Payment business key is `(provider,merchant_account,provider_payment_id)`; join order via `(tenant,source_order_uid)`. Payment UID may act as source identity per contract, yet never use `order_no` as the provider transaction identity.
10. Requires system-of-record/global identity mapping, source LSN/revisions, tenant/legal entity scope, effective time, and approved reconciliation evidence; matching ID strings alone do not justify auto-merging.

### 15.2. Exercise 2 — CDE Scores, Ownership, and Accuracy

\[
\begin{aligned}
\mathrm{OrderKeyScore}&=5\times5\times3=\boxed{75},\\
\mathrm{CustomerIDScore}&=5\times4\times3=\boxed{60},\\
\mathrm{AmountCurrencyScore}&=5\times5\times2=\boxed{50}.
\end{aligned}
\]

**This score measures expected risk priority**, not current cleanliness. A field scoring 75 may still be 100% clean in production; an optional field scoring 4 may still need a required/schema validity check if UI contracts mandate it.

A positive, properly typed payment amount **does not** prove the amount collected is accurate; payment settlement/source authority, currency, fees, refunds, and order pricing context are needed. The `amount>0` rule is **validity**, not accuracy.

- **Order domain owner/data steward** signs off on identity scope, immutability, and number reuse/rekeying.
- **Customer domain owner** owns reference truth, `REF-S1` finality, and effective validity times.
- **Finance/payments + order owners** decide which amount correction is authoritative with approvals, never letting a Java worker fix it unilaterally.
- Minimum privacy metadata: **data classification**, **access/tenant scope**, and **retention/audit provenance**; plus masking/encryption and legal processing basis where applicable by policy.

### 15.3. Exercise 3 — Raw → Versions → Current and Monetary Totals

| Metric | Expected | Explanation |
|---|---:|---|
| Expected source IDs | **12** | A01–A06 (6) + B01–B06 (6). |
| Missing source UID | **B06** | No receipt arrived by 10:15 cutoff. |
| Raw order receipts | **14** | 12 version records + 2 retries. |
| Verified retries | **2** | r13 of A02/v1 and r14 of B03/v1. |
| Distinct source/version tuples | **12** | 11 first versions + A05/v2. |
| Superseded revisions | **1** | A05/v1 amount 80. |
| Authoritative current orders | **11** | Tenant A 6, tenant B 5. |
| Global source coverage | **11/12 ≈ 91.67%** | Counts current source identities, not raw. |
| Tenant B source coverage | **5/6 ≈ 83.33%** | B06 missing. |

Raw 14 includes two retries and one superseded revision, so `14/12` cannot serve as completeness. Having `raw 14 > expected 12` does not prove the source is complete.

Totals by grain:

\[
\begin{aligned}
\mathrm{CurrentA}&=100+200+300+250+90-10=\boxed{930},\\
\mathrm{CurrentB}&=150+220+330+400+500=\boxed{1600},\\
\mathrm{CurrentAll}&=\boxed{2530},\\
\mathrm{RawAll}&=2530+80+200+330=\boxed{3140},\\
\mathrm{Raw-Current}&=\boxed{610}.
\end{aligned}
\]

The 610 difference consists of **historical A05/v1 amount 80** plus **transport retry A02 amount 200** and **retry B03 amount 330**. It **does not** measure business duplicates A02/A04; both those source orders remain in the current snapshot and carry separate impacts.

### 15.4. Exercise 4 — Exact CDE Metrics

1. `CustomerRequiredCoverage = 10/11 ≈ 90.91%`. Only A03 has `customer_id=NULL`; B03's C99 is non-null so it passes the required-field rule.
2. `PositiveAmountRate = 10/11 ≈ 90.91%`. A06 amount −10 is the sole record failing `amount>0` among 11 current orders.
3. Among **10 non-null customer IDs**, 9 match `REF-S1`, so `ReferenceMatchRate = 9/10 = 90%`. A03 has no ID to look up; a missing ID is reported under R02, not counted as an invalid foreign key inside the non-null denominator.
4. There are **10 distinct scoped business keys** across 11 current orders; exactly **1 duplicate group A/ORD-002**, members A02/A04, **2 affected, 1 extra occurrence**.
5. `ExtraOccurrenceRate = 1/11 ≈ 9.09%` over current orders with valid business keys; `AffectedRecordRate = 2/11 ≈ 18.18%`; `DuplicateGroupShare = 1/10 = 10%`. These are three distinct rates.
6. R02 is **field completeness on observed source orders** `10/11`. R01 is **source presence against the producer expected manifest** `11/12`. Both fall under the completeness dimension, yet have **different grains and numerators/denominators** and cannot replace each other.
7. Full missing-customer count with B06 unseen may be **1 or 2**; the rate over 12 expected lies in `[1/12, 2/12] ≈ [8.33%, 16.67%]` assuming B06 requires a customer.
8. Full invalid-amount count is likewise **[1,2]**, rate `[8.33%, 16.67%]`. Observed-subset invalid count 1/11 is a separate metric.
9. `C99` is non-null ⇒ **PASS required-field presence**. However, tenant B's final customer reference lacks C99 ⇒ **FAIL referential integrity**.
10. If guest checkout is recognized by the business, **update the data contract**, defining customer applicability/guest identity, exception semantics, source owner approval, and rule version; never silently impute default C01 or drop A03 from the denominator.

### 15.5. Exercise 5 — SQL and Source-Version Canonicalization

1. `expected` must come independently from `MAN-S1`. Building expected from received rows makes B06 vanish from the target population so missing sources can never be detected.
2. `INNER JOIN` drops every expected row lacking a current observation, notably **B06**. `LEFT JOIN expected→current` preserves B06 with observed NULL.
3. `SourceVersionKey=(tenant,source_uid,revision)` collapses **same-version retries**. `BusinessKey=(tenant,normalized_order_no)` detects **two independent current source UIDs sharing a business identity**.
4. Raw data contains A05/v1/v2 and A02/B03 retries; `COUNT(*)` gives 14 instead of current 11, and raw amount 3140 instead of current 2530. Collapse exact retries and pick the authoritative revision before grouping CDEs.
5. `DISTINCT ON(tenant,order_no)` drops one member of A02/A04 without saving a collision case, causing the uniqueness rule to turn falsely green.
6. `ROW_NUMBER...ORDER BY revision DESC` selects **A05/v2 amount 90** as current for UID A05 while keeping v1 in history. Never pick the latest arrival by ingestion timestamp when authoritative source revisions exist.
7. **No.** Same UID/version with differing payloads is `SAME_VERSION_PAYLOAD_CONFLICT`, requiring HOLD/quarantine and source-authority investigation; earliest arrival is not automatically right.
8. A05/v3 changing `ORD-005→ORD-999` violates the immutable-key contract ⇒ `IMMUTABLE_BUSINESS_KEY_CHANGED`, requiring an authorized rekey/alias workflow if permitted by the domain.
9. `COUNT(DISTINCT ROW(...))` compares typed composite payloads using SQL NULL semantics; it does not guarantee raw JSON/schema/semantic equality, normalization, or source lineage. A digest/schema contract and parity tests are required.
10. Three improvement groups: **(a)** durable source snapshots/manifests/CDC LSN + tombstone handling; **(b)** partitioning/indexing/pruning with late-lookback and global business-key grouping; **(c)** protected evidence/identity-conflict quarantine and transactional/inbox-outbox result writes.

### 15.6. Exercise 6 — Payment Reconciliation

1. Five observed PAID source UIDs: **A01, A02, A04, B01, B03**. Order UID is the join key, not order number.
2. Payments have **6 physical receipts** yet **5 canonical captures**; `p-r06` is an exact retry of P-B03, not a second charge.
3. Paid order amount: `100+200+250+150+330=\boxed{1030}` synthetic VND units.
4. Captured amount: `100+200+250+150+320=\boxed{1020}`.
5. B03 mismatches: order 330, capture 320 ⇒ **order−capture = +10**.
6. `PaidCapturePresence = 5/5 = 100%`; `PaidAmountMatchRate = 4/5 = 80%`.
7. Presence and amount equality differ. B03 has a capture so payment is not missing, yet the captured amount disagrees so it fails match.
8. `A02` and `A04` both have order no `ORD-002`. Joining payments by order no cross-matches/multiplies rows, corrupting sums and statuses. Use `(tenant,source_order_uid)`.
9. With multiple valid partial captures, `capture_presence` becomes the count of PAID orders with at least one capture, while amount match requires `SUM(eligible captured amounts)−refunds` per authoritative settlement contract, currency, cutoff, and status. Never pick an arbitrary capture with `DISTINCT ON order_uid`.
10. **No.** Non-final snapshot ⇒ `NOT_EVALUATED_DEPENDENCY`/HOLD. Unknown target amount is not 0; `COALESCE(missing_target,0)` fabricates reconciliation mismatches.

### 15.7. Exercise 7 — Event Time, Timeliness, and Expected Manifest

1. Latest source event in A is A06 at 09:55; from 09:55 to 10:15 is **20 minutes**, meeting `<=30m`. A06's invalid amount **does not erase its event envelope/timestamp**; if freshness policy restricts to business-valid records, define a separate metric.
2. Latest in B is B05 at 09:35; from 09:35 to 10:15 is **40 minutes**, exceeding 30.
3. A **PASSES freshness**, B **FAILS freshness** under the visible event-time rule.
4. Freshness measures only the age of the newest event; A still has A03 missing customer, A06 negative amount, and A02/A04 duplicate business keys.
5. **No.** B06 has no payload; the manifest tells us only the expected UID B06. Never infer event timestamp, customer, amount, or status for an unarrived record.
6. A retry of B05 at 10:14 makes `MAX(raw ingested_at)` look very recent, yet latest canonical source event time remains `09:35`; freshness age stays 40 minutes.
7. No. Future event timestamps beyond clock-skew policy require `INVALID_FUTURE_EVENT_TIME`/quarantine; never take `max(age,0)` and mark automatic PASS.
8. No. If MAN-S1 is not final, `11/12` is only **preliminary/unknown expected** or based on a signed provisional manifest; do not publish definitive full-source completeness.
9. Before due time, the status is `PENDING_NOT_DUE`, not `MISSING_DUE`. Clear schedule/grace and `as_of` are required; in the golden set MAN-S1 is assumed final at 10:15 so B06 is genuinely missing.
10. Historical R1 at 10:15 continues recording **B06 missing**. R2 after backfill records B06 observed and updated metrics while preserving actual commit/ingestion times, source revision, and consumer correction history. Never overwrite R1 to PASS.

### 15.8. Exercise 8 — Java Oracle and Negative Tests

1. `SourceIdentity` identifies one logical source order, `SourceVersionKey` identifies each revision to detect exact retries, and `BusinessKey` identifies the order number under the tenant contract. Mixing them introduces distinct counting/replacement bugs.
2. r13 (A02) and r14 (B03) match the source identity/version/payload of the originals; the code checks equality, increments `verifiedRetries`, and stores each event version once in the map. Raw receipt count remains 14.
3. Source revision 2 of A05 is authoritative over v1 and retains the business key; current amount is 90. Relying on arrival order breaks when events arrive out-of-order.
4. `Locale.ROOT` avoids default-locale dependence when applying case-insensitive normalization approved in the fixture. For Unicode and SQL collations, parity tests are still required.
5. Oracles on `currentOrderAmount()==2530`, `versionRows=12`, and `superseded=1` catch picking v1 amount 80; picking v1 drops current total by 10 to 2520 even though current count stays 11.
6. Oracles checking **exact duplicate member evidence** `A/ORD-002[A02,A04]` and 10 distinct scoped keys—not just duplicate group count 1—catch cross-tenant merges of A/ORD-001 + B/ORD-001 where group count happens to remain 1.
7. Same A02/v1 with payload amount 999 ⇒ **SAME_VERSION_PAYLOAD_CONFLICT**, not a verified retry.
8. A05/v3 changing `ORD-005→ORD-999` ⇒ **IMMUTABLE_BUSINESS_KEY_CHANGED**.
9. Same provider/merchant/payment ID G-B103 with differing amount 999 instead of 320 ⇒ **PAYMENT_SAME_KEY_PAYLOAD_CONFLICT**; never silently pick one capture.
10. Fixing `AS_OF` makes expected visibility and freshness ages (20m/40m) reproducible under snapshot semantics. Using `Instant.now()` causes state to drift with execution time, breaking the stable golden oracle.

### 15.9. Exercise 9 — Quality Gates and Recovery

1. Under the case policy, **R01 Source presence, R02 Customer required, R03 Amount positive, R04 Customer reference, R05 Order key uniqueness, and R07 Paid amount match** all P0 FAIL. R08/B freshness also FAILS at P1. R06 PASS on observed PAID and R09/R10 PASS on integrity do not mask those failures.
2. **No.** R06 proves only that the five **observed** PAID orders have captures. B06 has not arrived and could be PAID with unknown payment obligations; full source coverage is unmet. Global gates also have multiple P0 violations.
3. Report **both proven DATA_FAIL** and **SOURCE_INCOMPLETE/PARTIAL evidence coverage**, not a single state. A FAILing rule can still have `fully_assessed_expected_population=false`.
4. The Order domain owner / data steward must investigate A02/A04 and source-of-truth; `MAX(amount)` does not prove which order is valid and risks losing source order/payment references.
5. Never assert for certain that the **payment gateway is wrong**. We only know order 330 differs from capture 320. Finance/payments + order owners need authoritative sources and pricing/settlement context. Missing C99 reference is an independent issue that may or may not share a root cause.
6. Reference lookup timeout or unfinalized reference snapshot ⇒ appropriate `NOT_EVALUATED_INFRA/DEPENDENCY`, violation count unknown; never declare B03 invalid from an untrusted lookup.
7. No. Zero findings when the evaluator did not run is **absence of evidence**, not PASS. Watchdogs must reconcile expected rule invocations against committed results/attempts.
8. **HOLD**. Partial source completeness recovery fixes only R01; A03/A06/B03 and A02/A04 still carry P0 issues.
9. An exception requires **source/tenant/ID scope, rule and policy version, reason/risk, approver authority, consumer notification, expiry, fallback, evidence, and audit**. Never rewrite historical DATA_FAIL.
10. At least ten regression gates: exact expected/current source counts, source identity/retry/revision oracle, exact duplicate members, field/ref witness IDs, payment sums/differences, as-of freshness, full source manifest coverage, no NOT_EVALUATED→PASS, cross-tenant isolation, and tenant privacy/permissions.

### 15.10. Exercise 10 — Sample Production Design

**(1) Grains and identities:** current order grain by authoritative source UID, order-version grain by source UID + revision, physical receipt grain by delivery attempt; cross-source canonical order identity via approved global mapping. Order business key includes tenant/legal entity/fiscal scope per domain. Order-line key adds line UID; payment key uses provider + merchant + providerPaymentID, joining order via stable source/global UID; customer key uses tenant + customer ID and effective reference snapshot.

**(2) Expected manifest:**

```text
manifest_id,producer,tenant_id,data_product
window_start,window_end_exclusive,as_of
expected_source_identity_set_ref,expected_count
partition_offsets_or_control_totals
source_commit_cutoff,manifest_version,finalized_at
schedule_version,calendar_timezone,owner
signature_or_integrity_digest
```

Never derive expected source population from observed records. If only counts exist, add partition/event ID evidence to pinpoint missing IDs accurately.

**(3) At least eight CDEs:**

| CDE | Owner | Risk / Control |
|---|---|---|
| Order stable UID | Order platform | Identity consistency, version replay. |
| Tenant/legal entity | Domain/security | Isolation, business key scope, ACL. |
| Order business number | Order steward | Uniqueness, validity/immutability. |
| Customer ID | Customer/order owner | Completeness, referential match, privacy. |
| Amount | Finance/order owner | Validity and reconciliation. |
| Currency | Finance/payments owner | Domain/money-unit consistency. |
| Order status | Order operations | Transition constraints and paid obligations. |
| Event time | Producer/SRE | Freshness, valid-time handling. |
| Payment provider ID | Payments owner | Provider+merchant uniqueness. |
| Captured amount | Finance/payments owner | Net settlement/accuracy controls. |

Each CDE register entry also needs I/E/L prioritization, privacy classification, downstream consumers, and authoritative references/sources.

**(4) Ten rule contracts:** R01–R10 in Section 5 serve as the framework. Production needs:

```text
rule_id,dimension,entity_grain,source_scope
numerator,denominator,threshold,absolute_guardrail
business_window,as_of,manifest/reference dependencies
run_frequency,rule_version,severity,owner
evidence_unit,release_behavior,exception_policy
```

For instance, R05 targets **0 duplicate groups** on a global current source snapshot with full source coverage, excluding raw retries. R07 uses **currency-aware net capture reconciliation** instead of simple single-capture equality when production has partials/refunds.

**(5) SQL outline:** build expected UID set from manifest, canonicalize source receipts by source identity/version + payload equivalence, select authoritative current revision (CDC LSN/tombstones), anti-join expected↔observed, normalize scoped `BusinessKey`, group exact current members and emit collision evidence. Evaluate customer references with matching tenant/as-of and payments via approved stable order UID.

**(6) Java:** immutable value objects for receipt, `eventVersion`, current source identity, business key, payment identity, and typed DQ result; negative tests for same-version payload conflicts, business-key mutations, payment conflicts, missing manifests, future timestamps, cross-tenant collisions, and out-of-order source revisions.

**(7) Finance reconciliation:** an order may have multiple captures, refunds, fees, and FX; compute **net captured/settled in reporting currency** using provider event statuses, settlement cutoffs, currency minor-unit policies, idempotent payment IDs, and authorized adjustments. Never add raw retries into actual captured amounts.

**(8) Gate:** distinguish `DATA_FAIL` with witnesses, `PARTIAL_UNPROVEN` from missing sources, `NOT_EVALUATED_INFRA` from SQL/Java timeouts, and `NOT_EVALUATED_DEPENDENCY` when reference/payment snapshots are not final. Any critical FAIL/unverified ⇒ HOLD by default; signed/limited-scope exceptions never rewrite outcomes.

**(9) Audit fields and SLIs — over 20 fields:**

```text
evaluation_id,run_id,attempt_id,rule_id,rule_version
tenant_id,data_product,entity_grain,source_system
business_key_schema,normalization_version
source_snapshot_id,payment_snapshot_id,reference_snapshot_id
expected_manifest_id,source_commit_cutoff,as_of
business_window_start,window_end_exclusive
expected_n,observed_n,assessed_n,invalid_n
physical_receipts_n,event_versions_n,verified_retries_n
current_source_entities_n,duplicate_groups_n
duplicate_members_ref,reference_mismatch_ref
payment_diff,currency,source_event_time,ingested_at
execution_state,quality_outcome,publication_state
reason_codes,owner,evidence_ref,incident_id
approved_exception_ref,correction_run_id
```

SLIs should cover source presence, rule execution coverage, source freshness, duplicate affected rate, reference integrity, payment reconciliation, time-to-detect/restore, and consumer publication lag; SLOs derive from business/ops policy.

**(10) Canary/shadow/rollback:** run the golden dataset and negative cases in parallel across old/new implementations on **the exact same manifest/source/reference/payment snapshots**; compare exact member IDs, ratios, monetary totals, timestamps, error classifications, and publication. **STOP/rollback** if observed source records are dropped, business-key scope is wrong, retries inflate counts, unavailable references turn into invalid, evaluator timeouts count as PASS, tenant/PII leaks occur, or CDE thresholds change without approval. Triage remediation engages source/finance/security owners while preserving historical evidence.

## 16. Lesson Closure Checklist and Summary

### 16.1. Checklist Before Signing Off a Business-Key Contract

1. **Entity grain defined:** current order header differs from order version, receipt, line, and capture.
2. **Tenant/legal entity scope:** all components of the business key match the domain.
3. **Stable source identity:** source order UID does not change when amount/status changes.
4. **Authoritative revision contract:** reliable CDC commit sequence/LSN or version number.
5. **Immutable business key:** changing keys goes through an approved rekey/alias workflow.
6. **Versioned normalization:** `KEY_V1` enforces format, case/whitespace, and SQL/Java parity.
7. **No mutable fields in key:** amount/status/customer name are not part of identity here.
8. **Payment key separate from order key:** provider + merchant + provider payment ID.
9. **Join targets via stable source order UID:** never join money by duplicated order numbers.
10. **Historical/reuse/tombstone policy:** defines current vs historical uniqueness.

### 16.2. Checklist Before Confirming CDEs

11. **Justified business impact:** finance, fulfillment, customer communication, privacy.
12. **Data owner signs definitions:** DQ engineers do not unilaterally invent truth semantics.
13. **I×E×L only for prioritization:** never confuse risk priority score with quality score.
14. **Complete CDE register metadata:** type, nullability, domain, units, owner, references.
15. **Six dimensions distinguished:** completeness/validity/accuracy/consistency/uniqueness/timeliness.
16. **Key fields and amount/currency are distinct CDEs:** each field has distinct failure modes.
17. **Valid customer reference:** tenant/as-of, effective time, finality, and access controls.
18. **Clear payment settlement authority:** refunds/partials/fees/currencies handled as required.
19. **Privacy classification & ACL:** restrict raw customer/payment IDs in logs.
20. **Versioned CDE changes:** rule scope/targets do not silently drift with source data.

### 16.3. Checklist for Evaluation, Denominators, and Targets

21. **Independent expected manifest:** `MAN-S1` specifies 12 IDs, not raw receipt count.
22. **Exact canonical identity:** 14 raw → 12 version rows → 11 current orders.
23. **Verified retries and revisions separated:** 2 retries, 1 superseded A05/v1.
24. **Missing source UID pinpointed:** B06, coverage 11/12.
25. **Customer-required accurate:** 10/11, A03 missing.
26. **Amount validity accurate:** 10/11, A06 negative.
27. **Reference integrity accurate:** 9/10 non-null, B03 C99 missing.
28. **Business key duplicates identify members:** A/ORD-002 contains A02, A04.
29. **Payment amount match accurate:** 4/5, mismatch B03 delta 10.
30. **Freshness uses event time:** A 20m PASS, B 40m FAIL against 30m.

### 16.4. Checklist for Safe Implementation and Remediation

31. **Numerators/denominators preserved:** not just a rounded percentage.
32. **Small populations do not hide absolute errors:** P0 can be zero-tolerance.
33. **Incomplete source differs from evaluator failure:** partial/unknown are explicit outcomes.
34. **Source/ref/payment snapshot cutoffs aligned:** never mix R1 with R2.
35. **Global uniqueness backed by durable authority:** do not rely on local Maps across JVMs.
36. **Exact SQL/Java oracle parity:** verify source UIDs, business member IDs, and cash totals.
37. **Negative tests catch conflicts:** same-version payload, illegal rekey, payment conflict, no manifest.
38. **Fail-closed gate:** proven P0 FAIL or required unknown ⇒ HOLD with reason/owner.
39. **Incident evidence protected:** immutable history, approvals, tenant isolation, restricted refs.
40. **Verified backfill/replay:** source recovered, full CDE checks, settlement, and consumers reconciled before release.

### 16.5. Golden Fixture Summary Table

| Check Item | Exact Answer |
|---|---|
| Evaluation timestamp | **2026-12-09 10:15 UTC**. |
| Source expected identities | **12** = A6 + B6. |
| Canonical current orders | **11** = A6 + B5. |
| Missing source UID | **B06**. |
| Physical order receipts | **14**. |
| Distinct source-version tuples | **12**. |
| Verified exact source retries | **2** = A02, B03. |
| Superseded revision | **A05/v1**; current A05/v2 amount 90. |
| Source presence coverage | **11/12 ≈ 91.67%**, FAIL R01. |
| Customer required coverage | **10/11 ≈ 90.91%**, A03 NULL. |
| Amount positive coverage | **10/11 ≈ 90.91%**, A06 −10. |
| Customer reference match | **9/10 = 90%**, B03 C99 missing. |
| Scoped distinct order keys | **10** across 11 current orders. |
| Duplicate key groups | **1**, A/ORD-002. |
| Duplicate members | **A02, A04**. |
| Extra/affected occurrences | **1 extra / 2 affected**. |
| Observed PAID orders | **5**, A01, A02, A04, B01, B03. |
| Physical payment receipts/captures | **6 receipts / 5 canonical**. |
| Paid capture presence | **5/5 = 100%**, PASS on observed PAID. |
| Paid amount match | **4/5 = 80%**, FAIL B03. |
| Paid order amount / capture amount | **1030 / 1020**, difference **10**. |
| Current all-order amount | **2530** (A 930 + B 1600). |
| Raw all-order receipt amount | **3140** (includes retries/revisions). |
| Source freshness A/B | **20m PASS / 40m FAIL**. |
| Global publication | **HOLD**, multiple P0 failures and incomplete source. |

### 16.6. Five Short Self-Check Questions

**Question 1.** A table has a unique primary key `row_id`, so is the business order number also unique?

**Answer:** **No.** The row ID primary key enforces uniqueness on rows only. Two source orders A02/A04 have different UIDs yet share `BusinessKey(A,ORD-002)`, requiring a dedicated rule.

**Question 2.** Why are `source_order_uid` and `order_no` not the same key in this lesson?

**Answer:** Source UID identifies the producer object and its revisions; business order number is governed by tenant-level uniqueness contracts. Two independent source UIDs can share a business number—a collision to detect rather than a revision.

**Question 3.** R06 PAID capture presence is 5/5. Can we say payments are accurate?

**Answer:** **Not yet.** R07 shows B03 has order amount 330 yet capture 320, so only 4/5 amounts match. Payment presence differs from consistency/accuracy; and source B06 is still missing.

**Question 4.** Since B06 has not arrived, can we say B06 has a valid amount and a matching customer reference?

**Answer:** **No.** We know only that an expected source identity is missing. B06's CDEs cannot be evaluated from a nonexistent payload; hold `SOURCE_INCOMPLETE/PARTIAL_UNPROVEN` for whole-source claims while reporting confirmed failures seen in other orders.

**Question 5.** A05/v2 increases amount 80→90; does it create an extra order or a duplicate group?

**Answer:** **No.** The new revision preserves source UID and business key. The current view replaces amount 80 with 90 while historical v1 stays in audit; current order count stays unchanged.

### 16.7. Ten-Step Memory Workflow

```text
1. Identify business decision and data product consumers.
2. Define entity grain, source identity, revision and BusinessKey.
3. Validate tenant/legal entity scope and key immutability.
4. Inventory and prioritize Critical Data Elements (CDEs).
5. Assign authoritative source, owner, privacy and references.
6. Define six-dimension rules with exact denominators/targets.
7. Lock expected manifests, source/ref/payment snapshots and as_of.
8. Canonicalize receipts, check witnesses, compare SQL/Java oracle.
9. Apply risk-based gate; HOLD on critical FAIL or unknown.
10. Remediate with authority, replay idempotently, retain audit.
```

### 16.8. Conclusion

The lesson **"Defining Business Keys, Critical Data Elements, and Quality Objectives"** demonstrates that a sound DATA_QUALITY plan starts with **business semantics and population reliability**, never an arbitrary `COUNT(DISTINCT)` or dashboard threshold. Once **order header grain**, **source order identity**, **source revision**, and **scoped immutable business keys** are established, retries and revisions can be separated from business-key duplicates and metrics can be explained accurately.

In the fixture, **12 expected source identities** yield only **11 current orders**, despite receiving **14 physical order receipts**. There is **A03 missing customer**, **A06 negative amount**, **B03 unmatched customer reference and payment delta 10**, plus **A02/A04 duplicate business key**. **Tenant A freshness passes** yet that does not mean other CDEs are clean; **payment capture presence 5/5** likewise does not mean amounts match 5/5. Every result must state **grain, numerator, denominator, reference/snapshot, threshold, and owner**, while the production release gate remains **HOLD** when required controls fail.

**Takeaway:** **Business keys define "the same entity" by contract; CDEs define "what matters"; quality objectives define "how good, over whom, as of when, and who is accountable."** Combining these three steps with **data profiling, SQL/Java verification, expected source manifests, payment reconciliation, event-time monitoring, and audit/replay** produces a **DATA_QUALITY** system that is both business-meaningful and operationally reliable at scale.
