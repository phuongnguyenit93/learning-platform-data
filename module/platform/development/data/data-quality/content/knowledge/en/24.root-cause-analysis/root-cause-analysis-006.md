# Distinguishing Source Errors, Transmission/Ingestion Errors, and Transformation Errors

## Learning Objectives

In the **Root Cause Analysis** chapter of the **DATA_QUALITY** module, the same incorrect value in a downstream pipeline table can be caused by **an invalid value emitted at the source**, by **the transmission/ingestion layer dropping, duplicating, or altering messages**, or by **transformation logic producing incorrect data**. If operations teams only inspect the target table and immediately conclude "the source entered bad data," they may ask the wrong team to fix the data, run a backfill over the wrong scope, and continue publishing untrustworthy results.

The DATA_QUALITY module governs **completeness, validity, accuracy, consistency, uniqueness, and timeliness** through profiling, rules/metrics, anomaly detection, error-record handling, and pipeline monitoring using **SQL/Java**. This lesson uses a fixed scenario to **pinpoint the exact layer where divergence first appears**, rather than guessing the root cause from the final symptom.

After completing this lesson, learners will be able to:

1. Distinguish **source defects**, **transmission/ingestion defects**, and **transformation defects**, including cases with multiple simultaneous defects or insufficient evidence.
2. Define the **grain of each step**: source logical events, transport delivery attempts, accepted first arrivals, transformed records, and published business effects.
3. Design **verification boundaries** across source → receive/landing → transform → serving; understand the roles of an independent manifest, source snapshot, checksum, and lineage.
4. Use **before/after evidence at each boundary** to determine the earliest point where divergence occurs, rather than assuming every output discrepancy comes from the final step.
5. Investigate **12 source events** containing 2 source defects; **12 delivery attempts** containing 1 lost event, 1 duplicate delivery attempt, and 1 altered payload; and **11 post-transformation records** containing 2 mapping errors.
6. Distinguish a **duplicate delivery attempt** from a **business duplicate that has already been applied twice**, and distinguish **late** from **missing** before the source/watermark is finalized.
7. Write PostgreSQL queries to verify **expected ID set, multiplicity, null-safe payload equality, amount reconciliation, earliest-bad-stage, P/F/UNKNOWN, and the batch gate**.
8. Write Java 17 code with **BigDecimal, immutable records, ID sets, assertions, and an evidence-backed root-cause summary table**.
9. Practice **reproducing errors, grouping by stage, impact analysis, quarantine, controlled replay, corrective/preventive action**, and post-incident monitoring.
10. Present **confirmed causes, hypotheses to verify, and points that cannot yet be concluded**, without equating the stage-of-divergence with blame on a specific person or system.

> **Principle:** **The same symptom can arise at multiple layers.** Only conclude that corrupt data originated at a specific layer when you have **independent reconciliation evidence at the boundaries immediately before and immediately after that layer**.

## 1. Three Error Layers and Required Evidence Types

### 1.1. Conditional Definitions

| Investigation Layer | Observation Boundary | Typical Signs | Mandatory Evidence |
|---|---|---|---|
| **Source Error (SOURCE)** | Before the producer emits a valid event | NULL `customer_id`, negative `amount`, wrong key, unfinalized order | Raw authoritative source snapshot, source contract, business rule, owner |
| **Transmission/Ingestion Error (TRANSPORT / INGEST)** | From source outbox/export to immutable landing/inbox | Missing E07, duplicated E08, E09 payload altered on receipt, late arrival, offset gap | Source manifest/outbox, send/ack, broker offsets, delivery attempts, checksum/received copy |
| **Transformation Error (TRANSFORM)** | From accepted landing to computed/output table | `amount` multiplied by 100, wrong customer mapping, wrong parse/cast/timezone, dropped row in JOIN | Accepted input snapshot, transform version, row lineage, output, per-field comparison |

**SOURCE** means **data violating the contract already existed at the emitting source**; it does not mean the ultimate business root cause necessarily lies with human data entry. The deeper cause could be a front-end application, producer-side validation, mapping prior to the outbox, or data upstream of the source.

**TRANSPORT / INGEST** covers the scope **after the source commits the emitted record and before the data is ready for transformation**. A payload changing across this boundary does not prove **the physical network flipped bits**: it could be the serializer, connector, middleware, broker adapter, or an ingestion normalization step.

**TRANSFORM** is concluded only when **accepted input conforms to the rule being checked, the output differs from the expected contract result**, and no prior step explains that discrepancy.

### 1.2. One Wrong Row at the Target Is Not Enough to Conclude the Cause

For example, the reporting table shows `amount=900 USD`, whereas accounting confirms order E09 is `90 USD`. There are three possibilities:

- The source outbox already contained 900 → **source defect** under the contract.
- The source outbox has 90, immutable landing has 900 → divergence appeared **during transmission/ingestion**.
- The source outbox has 90, landing has 90, transformed output has 900 → divergence appeared **during transformation**.

If you only have the accounting ledger showing 90 and the final table showing 900, you only know there is an **810 USD end-to-end discrepancy**, which is **not enough information to attribute the layer**. You must gather evidence at the intermediate boundaries.

### 1.3. The Evidence-First Model

~~~mermaid
flowchart LR
    A["Authoritative business/source truth"] --> B["Source snapshot / outbox"]
    B --> C["Producer send / manifest"]
    C --> D["Broker + delivery attempts"]
    D --> E["Immutable landing / first accepted"]
    E --> F["Versioned transform"]
    F --> G["Curated candidates"]
    G --> H["Published data product"]
    X["Rule contracts + expected ID manifest"] --> B
    X --> E
    X --> F
    X --> H
~~~

At every edge, reconcile: **ID set, count, payload digest or key fields, event time, schema version, source snapshot, and FINAL/PROVISIONAL status**. Never use the output of a downstream step as the source truth for the step before it without explicit approval.

### 1.4. Three Questions When Writing an RCA

1. **Where first observable?** At which boundary does the divergence first become observable?
2. **Why?** What technical mechanism produced the discrepancy (for example, wrong USD→cent scaling, connector retry, missing source validation)?
3. **Why was it not caught?** Which gate/monitor/contract failed to detect or block publication?

For example, **E10 first bad at transform** is a technical conclusion supported by before/after data. A statement like "a developer changed the multiplier incorrectly" requires additional evidence such as a code diff, execution trace, or config/version history. Without that, record **suspected transform mapping** instead of asserting a culprit.

## 2. Common Pitfalls When Attributing Root Causes

### 2.1. Equal Row Counts Do Not Mean No Data Was Lost

The source has 12 logical events, and landing has 12 delivery attempts. Yet it is still possible to **lose E07** and **duplicate E08**:

~~~text
Source distinct event IDs: 12
Received delivery attempts: 12
Received distinct event IDs: 11

Difference:
  MISSING_ID: E07
  EXTRA_ATTEMPT: E08 (2 times)
~~~

`COUNT(*)` matches, but **ID-set and multiplicity** do not. You must verify both an **independent expected ID set** and **the number of attempts per logical key**.

### 2.2. Redelivery Does Not Automatically Mean a Business Data Duplicate

Under **at-least-once delivery**, a broker can deliver the same E08 twice if the consumer crashes before sending an ACK. If a **stable `event_id`, identical payload, and idempotent ledger** ensure only a single business effect is applied, this is an **operationally acceptable delivery anomaly**, not necessarily a data quality defect in the final table.

Only when each delivery of E08 adds `amount=80` does a **duplicated business effect** occur. The RCA must state **delivery count=2**, **accepted logical effects expected=1**, and the actual number of executed effects, rather than conflating the two metrics.

### 2.3. Late Does Not Mean Missing

If the producer is not yet FINAL, the watermark/manifest is incomplete, or an event is still within allowed lateness, an event not yet seen in landing may be **UNKNOWN_AWAITING_DELIVERY**.

Only conclude **confirmed transport missing** when the source has written/emitted the record, the expected ID is in the FINAL manifest, the SLA cutoff has passed, and **no corresponding received record exists** within the inspected scope. If the broker has retention or unprocessed partitions, monitor offset/lag before blaming a loss.

### 2.4. One Record Can Carry Errors Across Multiple Layers

Suppose E03 has a NULL `customer_id` from the source, and then transformation also corrupts its `amount`. If you only track **one primary root stage**, you will see SOURCE and overlook the second transformation error.

Solution: retain **all stage flags**, timestamps, first divergent boundary, severity, and evidence for each defect; use **primary classification** solely for triage prioritization or display.

### 2.5. Business Rules and Byte Equality Are Different

- **Byte-level checksum:** detects bytes changing between producer and receiver. Re-serialization with different JSON key ordering can change bytes while business fields remain identical.
- **Canonical payload digest:** computed over standardized fields and schema version defined by contract; useful for checking semantic equivalence.
- **Field-level null-safe comparison:** directly compares each critical field to pinpoint **which field changed**.
- **Business truth:** an independent ledger/reference can confirm that an identical field present in both source and landing is still wrong from a business standpoint.

**A matching checksum does not prove `amount` is business-correct.** It only supports that the payload remained unchanged across the measured boundary under a specific canonicalization policy.

## 3. Data Contracts and Verification Boundaries

### 3.1. Locking the Grain per Stage

| Stage | Grain | Example Primary Key | Common Mistake |
|---|---|---|---|
| Source/outbox | One emitted logical event | `(source_system, tenant_id, event_id)` | Counting delivery attempts as events |
| Transport log | One **delivery attempt** | `attempt_id` or broker `partition+offset` | Deleting duplicate attempts to make uniqueness look clean |
| Accepted landing | One logical event after dedup | `(source, tenant, event_id)` | Picking a winner non-deterministically |
| Transform output | One event-derived output per rule version | `(run_id, event_id, output_type)` | Forgetting outputs missing because source events never arrived |
| Published effects | One idempotent business effect | business effect key | Adding the same order multiple times during replay |

The fixture uses a single source/tenant and treats **`event_id`** as the logical key for clarity. In multi-tenant systems, **`event_id` must be namespaced by producer/tenant**.

### 3.2. Defining the Contract for Amount and Customer

- Each source event has a stable **`event_id`**, **non-null `customer_id`**, `amount` as a **`BigDecimal` in USD > 0**, and schema version `v1`.
- The source emits **12 expected event IDs E01–E12**, and the manifest is locked as FINAL.
- Transport must not alter **`event_id`, `customer_id`, `amount`, `currency`, or `schema_version`**; multiple delivery attempts may occur, but there is only one accepted event.
- The illustrative transform is an **identity mapping** for `amount` and `customer`, performing neither USD-to-cents conversion nor customer remapping. Any legitimate conversion must be explicitly specified in a different contract.
- Output requires all logical IDs and **must not be published** if source defects or transport/transform discrepancies remain.
- The **delivery attempt count** metric and the **business effect** metric represent two distinct populations.

### 3.3. Timestamps, Cutoffs, and Reference Maturity

~~~text
fixture_batch_id        RCA-FIXTURE-001
evaluation_run_id       RCA-20261120
source_snapshot         OUTBOX-v1
landing_snapshot        LANDING-v1
transform_snapshot      CURATED-v1
schema_version          event-v1
transform_version       identity-mapping-v1
expected_ids            E01 ... E12
source_final            true
transport_cutoff        2026-11-20T12:05:00Z
evaluation_as_of        2026-11-20T12:10:00Z
currency               USD
~~~

These timestamps are **fixed UTC** examples so tests remain reproducible. Never use wall-clock current time to claim today lost events compared to yesterday. Source FINAL is evidence provided by the manifest/outbox, not an assumption made just because a `SELECT` read the whole table.

### 3.4. Confidence Level Rules for RCA

| Level | Minimum Condition | How to Report |
|---|---|---|
| **CONFIRMED_STAGE** | Both sides of the boundary have trustworthy snapshots, matching lineage/IDs, and reproducible differences | "E10 changed amount at the transform boundary" |
| **SUSPECTED_STAGE** | Symptom observed, but trace is incomplete | "Suspected connector altered amount; source digest needed" |
| **UNKNOWN_STAGE** | Missing source snapshot, schema version, or FINAL manifest | "Insufficient evidence to attribute layer" |
| **MULTIPLE_STAGES** | One event has flags across multiple layers | Report all flags; first bad stage is the priority classification |
| **NOT_A_DATA_DEFECT** | Duplicate delivery, but business effect is idempotent and permitted by contract | Operational warning; clean event does not become FAIL |

**Do not use `CONFIRMED_STAGE` by itself to assert the root mechanism or fault owner.** Stage localization is one step of an investigation, not the entire RCA report.

## 4. Sample Dataset: 12 Events Crossing Three Boundaries

### 4.1. Source Outbox: 12 Logical Events Written and Finalized

The independent manifest expects exactly **E01..E12**. Each event appears exactly once in the source outbox. Source data is in USD; `amount` in the table is decimal USD.

| `event_id` | `customer_id` at source | Source `amount` (USD) | Source Status |
|---|---|---:|---|
| E01 | C01 | 10.00 | PASS_SOURCE |
| E02 | C02 | 20.00 | PASS_SOURCE |
| **E03** | **NULL** | 30.00 | **SOURCE_REQUIRED_CUSTOMER_MISSING** |
| **E04** | C04 | **-40.00** | **SOURCE_AMOUNT_NOT_POSITIVE** |
| E05 | C05 | 50.00 | PASS_SOURCE |
| E06 | C06 | 60.00 | PASS_SOURCE |
| E07 | C07 | 70.00 | PASS_SOURCE |
| E08 | C08 | 80.00 | PASS_SOURCE |
| E09 | C09 | 90.00 | PASS_SOURCE |
| E10 | C10 | 100.00 | PASS_SOURCE |
| E11 | C11 | 110.00 | PASS_SOURCE |
| E12 | C12 | 120.00 | PASS_SOURCE |

**The source has all 12 logical IDs**, but **2 source payloads violate the contract**: E03 is missing `customer_id`; E04 has a non-positive `amount`. Because this corrupt data already existed **before emission**, if landing and transform merely copy it, you must not blame the consumer for detecting those two values.

To illustrate stage-by-stage total discrepancies, the arithmetic sum of source amounts is:

\[
10+20+30-40+50+60+70+80+90+100+110+120=\mathbf{700.00\ USD}
\]

**700.00 is not valid business revenue**, because it includes the negative amount from E04. It is strictly a diagnostic aggregate used to detect changes across stages.

### 4.2. Transport Attempts: Matching Row Counts, Divergent Data

The receiver observes **12 delivery attempts**:

| `attempt_no` | Logical `event_id` | Received `customer_id` | Received `amount` | Notes |
|---:|---|---|---:|---|
| 1 | E01 | C01 | 10.00 | Unchanged |
| 2 | E02 | C02 | 20.00 | Unchanged |
| 3 | E03 | NULL | 30.00 | Source error preserved |
| 4 | E04 | C04 | -40.00 | Source error preserved |
| 5 | E05 | C05 | 50.00 | Unchanged |
| 6 | E06 | C06 | 60.00 | Unchanged |
| 7 | E08 | C08 | 80.00 | First delivery of E08 |
| **8** | **E08** | C08 | 80.00 | **Duplicate delivery attempt** |
| **—** | **E07** | — | — | **No delivery by cutoff** |
| **9** | **E09** | C09 | **900.00** | **Source 90, landing 900** |
| 10 | E10 | C10 | 100.00 | Unchanged |
| 11 | E11 | C11 | 110.00 | Unchanged |
| 12 | E12 | C12 | 120.00 | Unchanged |

Thus there are **three anomalies at the transport/ingest boundary**:

1. **E07 MISSING_AT_LANDING:** present in the FINAL outbox/manifest, absent at landing past cutoff.
2. **E08 DUPLICATE_DELIVERY_ATTEMPT:** two deliveries with the same logical ID and identical business payload. With proper deduplication, this does not create a duplicate business effect.
3. **E09 PAYLOAD_CHANGED_AT_INGEST:** `amount` changed from **90.00 → 900.00** at the source-to-landing boundary; further tracing into serializer/connector/broker/ingest logs is required to find the mechanism.

**Do not call E08 a duplicate source record.** Source E08 appeared exactly once; the duplicate delivery occurred downstream of the source and may be a normal retry in an at-least-once system.

Count reconciliation:

~~~text
SOURCE expected IDs       12
SOURCE outbox rows        12
TRANSPORT attempt rows    12
TRANSPORT distinct IDs    11
MISSING source ID         E07
DUPLICATE extra attempts  1 (E08)
CHANGED payload IDs       E09
~~~

Total amount **across attempts**:

\[
700.00-70.00+80.00+(900.00-90.00)=\mathbf{1520.00\ USD}
\]

If E08 is deduplicated properly using first-appearance-wins, the **accepted landing** sum over 11 logical IDs is:

\[
1520.00-80.00=\mathbf{1440.00\ USD}
\]

**Both 1520.00 and 1440.00 are diagnostic sums of defective data** and must not be added to official revenue reports.

### 4.3. Transform Output: Two New Discrepancies Introduced

Under the contract, Transform v1 simply **preserves `customer_id` and `amount`** from accepted landing. It emits **11 output rows**, omitting E07 because no input arrived.

| `event_id` | Accepted landing `amount` | Output `amount` | Customer landing → output | Transform Verdict |
|---|---:|---:|---|---|
| E01 | 10.00 | 10.00 | C01 → C01 | PASS |
| E02 | 20.00 | 20.00 | C02 → C02 | PASS |
| E03 | 30.00 | 30.00 | NULL → NULL | No new error; source defect preserved |
| E04 | -40.00 | -40.00 | C04 → C04 | No new error; source defect preserved |
| E05 | 50.00 | 50.00 | C05 → C05 | PASS |
| E06 | 60.00 | 60.00 | C06 → C06 | PASS |
| E08 | 80.00 | 80.00 | C08 → C08 | PASS after dedupe |
| E09 | 900.00 | 900.00 | C09 → C09 | Upstream discrepancy propagated; not introduced by transform |
| **E10** | **100.00** | **10000.00** | C10 → C10 | **TRANSFORM_AMOUNT_CHANGED** |
| **E11** | 110.00 | 110.00 | **C11 → C99** | **TRANSFORM_CUSTOMER_CHANGED** |
| E12 | 120.00 | 120.00 | C12 → C12 | PASS |

**E10:** suspected USD-to-cents confusion or scaling multiplier in the mapper. The data proves the 100 → 10000 discrepancy appeared at the **transform boundary**; only a code/config/version diff can confirm the specific mechanism.

**E11:** `customer_id` changed from C11 → C99 even though input was valid. Possible causes include a JOIN error, default fallback, or lookup bug, which requires a transform execution trace to prove.

Diagnostic sum at output:

\[
1440.00+(10000.00-100.00)=\mathbf{11340.00\ USD}
\]

E11 did not alter `amount`, so totals do not catch the E11 defect. **Equal monetary sums do not mean every field is right**; you must verify `customer_id`, domains, and row-level lineage.

### 4.4. Why Direct Source-to-Output Comparison Misleads

Comparing **source E09=90** directly against **output E09=900** shows **the target is off by 810**, but cannot tell where it was altered. Only with intermediate **accepted landing E09=900** can you establish that the error appeared before transformation. Conversely, E10 has **source=100, landing=100, output=10000**, clearly pointing to transformation as the first bad point.

To explain E03, examine: **source.customer_id=NULL, landing=NULL, output=NULL**. This is a **preserved source defect**, not a transformation that erased `customer_id`. Finding a null field at the destination is not enough to blame the final JOIN.

### 4.5. Two Incident Counts That Cannot Be Merged

**Anomaly count by boundary** (one case per phenomenon):

| Stage | Case IDs | Anomaly Count |
|---|---|---:|
| SOURCE | E03 missing customer, E04 negative amount | **2** |
| TRANSPORT/INGEST | E07 lost, E08 duplicate delivery, E09 payload changed | **3** |
| TRANSFORM | E10 amount changed, E11 customer changed | **2** |
| **Total** | | **7** |

**Business event IDs blocked from clean output**:

| Event Verdict | IDs | Count |
|---|---|---:|
| **PASS_CANDIDATE** | E01, E02, E05, E06, E08, E12 | **6** |
| FAIL_SOURCE | E03, E04 | **2** |
| FAIL_TRANSPORT | E07, E09 | **2** |
| FAIL_TRANSFORM | E10, E11 | **2** |
| **Total expected logical IDs** | | **12** |

E08 is counted in **duplicate delivery anomalies** yet **is not blocked**, because deduplication retained exactly one copy, payloads did not conflict, and transformation did not alter the data. If evidence shows E08's business effect was added twice, you must add **FAIL_DUPLICATE_BUSINESS_EFFECT** and update the verdict accordingly.

Thus **7 stage anomaly cases do not equal 7 failed business IDs**. One event can remain a clean candidate despite a properly handled delivery retry; conversely, one event can carry multiple anomalies.

### 4.6. Fixture Rates

\[
\text{Raw source contract failure rate}=\frac2{12}=\mathbf{16.67\%}
\]

\[
\text{Landing ID coverage}=\frac{11}{12}=\mathbf{91.67\%}
\]

\[
\text{Extra delivery attempt rate}=\frac1{12}=\mathbf{8.33\%}
\]

\[
\text{Clean candidate rate}=\frac6{12}=\mathbf{50.00\%}
\]

\[
\text{Failed logical ID rate}=\frac6{12}=\mathbf{50.00\%}
\]

Notice how **extra delivery attempt rate = extra attempts / total observed attempts** in this example. If you want to measure **duplicate logical key rate = keys with >1 attempts / distinct observed keys**, that is **1/11 ≈ 9.09%**, a different metric.

### 4.7. Clean Candidate Amount Is Not Published Revenue

The six clean candidates sum to:

\[
10.00+20.00+50.00+60.00+80.00+120.00
=\mathbf{340.00\ USD}
\]

However, **the batch must remain BLOCKED** because E03, E04, E07, E09, E10, and E11 have not passed. Never publish 340.00 as the total for all 12 orders unless the data product defines a **partial-release contract** specifying the scope, omitted IDs, reasons, and a PROVISIONAL label.

## 5. From Symptom to Root Cause: An Ordered Investigation Method

### 5.1. Define Affected Scope and Symptom

Before investigating, clearly record:

~~~text
incident_id=RCA-FIXTURE-001
product=orders_curated
source_snapshot=OUTBOX-v1
landing_snapshot=LANDING-v1
transform_version=identity-mapping-v1
expected_source_ids=E01..E12
as_of=2026-11-20T12:10:00Z
symptom=missing ids + duplicate deliveries + invalid amount/customer
publication_state=BLOCKED
~~~

**Do not open with the conclusion "source fault" just because a downstream team reported bad numbers.** Write a verifiable symptom, such as: "E10 output amount=10000; accepted input=100".

### 5.2. Step 1: Verify Source and Contract

- Reconcile the source manifest's expected IDs against the actual source outbox.
- Check `customer_id` presence and `amount` domain at the **source**.
- Preserve an **unmodified raw source snapshot** and `source_event_version`.
- If the source is not yet FINAL, classify missing records as **UNKNOWN**.
- If the source is FINAL and violates the contract, record `SOURCE_STAGE_CONFIRMED` with evidence.
- Never treat transformed data as source truth.

In the fixture: **E03/E04** already failed at the source. You cannot detect source contract defects merely by inspecting landing `COUNT(*)`.

### 5.3. Step 2: Verify Transfer/Ingestion by Logical ID and Attempts

- Collect **source outbox send evidence**, broker offsets, and immutable landing records.
- Compare the expected ID set against received distinct IDs.
- Inspect attempts sharing the same logical ID and compare business payloads across attempts.
- Perform field-level payload/digest comparison between source and received records after canonicalization.
- Reconcile `event_at`, `send_at`, `receive_at`, `ack`, and checkpoint/offset.
- Verify cutoff, allowed lateness, and source FINAL status.
- If a missing record lacks cutoff or maturity evidence, hold it as **UNKNOWN_AWAITING_DELIVERY**.

Fixture: E07 had no delivery; E08 had 2 identical attempts; E09 arrived as 900 instead of 90.

### 5.4. Step 3: Verify Accepted Input and Transform Output

- Only compare events that have an **accepted input** with outputs produced by the **same run/transform version**.
- Check expected one-to-one lineage; missing outputs require a separate reason code.
- Compare fields **against the transform contract** (do not compare raw bytes when a legitimate transformation exists).
- If E09 input was already corrupted as 900 and output stayed 900, **do not flag a transform error on E09**.
- If E10 input is 100 and output is 10000, record **TRANSFORM_AMOUNT_CHANGED**.
- If E11 input is C11 and output is C99, record **TRANSFORM_CUSTOMER_CHANGED**.
- Verify code/config changes, JOIN cardinality, timezone/locale, and run an independent replay before concluding the mechanism.

### 5.5. Step 4: Attribute Confidence Tier, Severity, and Owner

A minimal RCA table:

| Event | First Divergent Stage | Evidence | Confidence | Initial Owner |
|---|---|---|---|---|
| E03 | SOURCE | Outbox `customer_id` NULL | CONFIRMED_STAGE | Source/data owner |
| E04 | SOURCE | Outbox `amount` -40.00 | CONFIRMED_STAGE | Source/data owner |
| E07 | TRANSPORT | Final outbox ID present; absent at landing after cutoff | CONFIRMED_BOUNDARY | Ingest/broker owner |
| E08 | TRANSPORT | 2 attempts, same payload, 1 accepted | OBSERVED_REDELIVERY | Broker/consumer owner checks retry |
| E09 | TRANSPORT | 90 source → 900 landing | CONFIRMED_BOUNDARY | Ingest/connector owner |
| E10 | TRANSFORM | 100 landing → 10000 output | CONFIRMED_STAGE | Transform owner |
| E11 | TRANSFORM | C11 landing → C99 output | CONFIRMED_STAGE | Transform owner |

"Initial owner" identifies **the first team to investigate** based on the boundary where divergence appears, not a verdict of individual blame. As deeper mechanisms are uncovered, ownership may shift.

### 5.6. Step 5: Prove Fixes via Counterfactuals/Replay

A proposed RCA must include falsifiable predictions:

- If the source validator is fixed to reject E04's negative amount, **source contract failures** will drop in the new snapshot, yet this will not automatically fix E09 or E10.
- If the connector preserves E09's `amount=90`, the transport payload mismatch disappears, while E10 may still multiply by 100 if transformation has not yet been fixed.
- If an accidental x100 multiplier in transformation is disabled, E10's output must return to 100, while E03's NULL customer remains invalid.
- If customer mapping for E11 is fixed, output customer must revert to C11 for the same accepted input.
- If consumer deduplication for E08 is stable, replaying additional attempts must not increase business effects.
- If an error cannot be reproduced or lacks trustworthy before/after records, keep it at **suspected cause** instead of claiming confirmation.

**Fixing one layer while another layer's anomaly persists** helps isolate independent causes, though it does not replace inspecting actual snapshots and execution traces.

## 6. PostgreSQL: Building Four Independent Evidence Layers

The SQL snippets use **PostgreSQL** with TEMP tables/views in a **single session**, executed sequentially. This is a fixture, not a production job. The goal is to find the **first layer where divergence occurs**.

### 6.1. Independent Manifest and Source Outbox

~~~sql
CREATE TEMP TABLE dq_rca_manifest (
    batch_id text PRIMARY KEY,
    expected_events integer NOT NULL,
    source_final boolean NOT NULL,
    transport_cutoff timestamptz NOT NULL,
    evaluation_as_of timestamptz NOT NULL
);

INSERT INTO dq_rca_manifest VALUES
('RCA-FIXTURE-001',12,true,
 '2026-11-20 12:05:00+00',
 '2026-11-20 12:10:00+00');

CREATE TEMP TABLE dq_expected_event_ids (
    batch_id text NOT NULL,
    event_id text NOT NULL,
    PRIMARY KEY(batch_id,event_id)
);

INSERT INTO dq_expected_event_ids VALUES
('RCA-FIXTURE-001','E01'),
('RCA-FIXTURE-001','E02'),
('RCA-FIXTURE-001','E03'),
('RCA-FIXTURE-001','E04'),
('RCA-FIXTURE-001','E05'),
('RCA-FIXTURE-001','E06'),
('RCA-FIXTURE-001','E07'),
('RCA-FIXTURE-001','E08'),
('RCA-FIXTURE-001','E09'),
('RCA-FIXTURE-001','E10'),
('RCA-FIXTURE-001','E11'),
('RCA-FIXTURE-001','E12');

CREATE TEMP TABLE dq_source_events (
    event_id text PRIMARY KEY,
    customer_id text,
    amount numeric(14,2) NOT NULL,
    currency_code text NOT NULL,
    schema_version text NOT NULL,
    source_snapshot_id text NOT NULL
);

INSERT INTO dq_source_events VALUES
('E01','C01', 10.00,'USD','event-v1','OUTBOX-v1'),
('E02','C02', 20.00,'USD','event-v1','OUTBOX-v1'),
('E03',NULL,  30.00,'USD','event-v1','OUTBOX-v1'),
('E04','C04',-40.00,'USD','event-v1','OUTBOX-v1'),
('E05','C05', 50.00,'USD','event-v1','OUTBOX-v1'),
('E06','C06', 60.00,'USD','event-v1','OUTBOX-v1'),
('E07','C07', 70.00,'USD','event-v1','OUTBOX-v1'),
('E08','C08', 80.00,'USD','event-v1','OUTBOX-v1'),
('E09','C09', 90.00,'USD','event-v1','OUTBOX-v1'),
('E10','C10',100.00,'USD','event-v1','OUTBOX-v1'),
('E11','C11',110.00,'USD','event-v1','OUTBOX-v1'),
('E12','C12',120.00,'USD','event-v1','OUTBOX-v1');
~~~

**Do not generate expected IDs by running SELECT from `dq_source_events`**: if the source failed to emit E07, E07 would vanish from both the data and the expected set. The manifest must originate from an independent authoritative plan or ledger.

In this example, the source is FINAL and `evaluation_as_of` is past `transport_cutoff`, so event E07 failing to arrive at landing is treated as missing past cutoff. In production, you also need evidence that the producer emitted it and that all relevant partitions were scanned.

### 6.2. Transport Delivery Attempts Including Duplicates

~~~sql
CREATE TEMP TABLE dq_transport_attempts (
    attempt_no integer PRIMARY KEY,
    event_id text NOT NULL,
    customer_id text,
    amount numeric(14,2) NOT NULL,
    currency_code text NOT NULL,
    schema_version text NOT NULL,
    landing_snapshot_id text NOT NULL,
    received_at timestamptz NOT NULL
);

INSERT INTO dq_transport_attempts VALUES
( 1,'E01','C01', 10.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 2,'E02','C02', 20.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 3,'E03',NULL,  30.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 4,'E04','C04',-40.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 5,'E05','C05', 50.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 6,'E06','C06', 60.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 7,'E08','C08', 80.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
( 8,'E08','C08', 80.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:02:00+00'),
( 9,'E09','C09',900.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
(10,'E10','C10',100.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
(11,'E11','C11',110.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00'),
(12,'E12','C12',120.00,'USD','event-v1',
 'LANDING-v1','2026-11-20 12:01:00+00');
~~~

**The raw transport table does not place `UNIQUE(event_id)`** so that evidence of E08 being delivered twice is preserved. A separate idempotent ledger table must guarantee only a single business effect occurs.

### 6.3. Accepted First Arrival Using Deterministic Ordering

~~~sql
CREATE TEMP VIEW dq_accepted_landing AS
SELECT
    attempt_no, event_id, customer_id, amount,
    currency_code, schema_version, landing_snapshot_id
FROM (
    SELECT
        a.*,
        row_number() OVER (
            PARTITION BY event_id
            ORDER BY attempt_no
        ) AS occurrence_no
    FROM dq_transport_attempts AS a
) AS ranked
WHERE occurrence_no = 1;
~~~

Here **`attempt_no` represents verified intake ordering**, not an arbitrary winner selection. Real systems require source sequence/offset/inbox IDs; if the same ID arrives with differing payloads, quarantine the conflict instead of blindly applying first-wins.

### 6.4. Transformed Output by Transform Version

~~~sql
CREATE TEMP TABLE dq_transform_output (
    event_id text PRIMARY KEY,
    customer_id text,
    amount numeric(14,2) NOT NULL,
    currency_code text NOT NULL,
    schema_version text NOT NULL,
    transform_version text NOT NULL,
    output_snapshot_id text NOT NULL
);

INSERT INTO dq_transform_output VALUES
('E01','C01',   10.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E02','C02',   20.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E03',NULL,    30.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E04','C04',  -40.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E05','C05',   50.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E06','C06',   60.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E08','C08',   80.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E09','C09',  900.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E10','C10',10000.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E11','C99',  110.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1'),
('E12','C12',  120.00,'USD','event-v1',
 'identity-mapping-v1','CURATED-v1');
~~~

The table holds **11 rows**. E07 is absent because no landing input existed; you must not classify a transform "dropped E07" defect when transformation never received E07.

### 6.5. Stage-Level Data Profiling Before Attribution

~~~sql
SELECT
    (SELECT count(*) FROM dq_expected_event_ids)
        AS expected_ids,
    (SELECT count(*) FROM dq_source_events)
        AS source_rows,
    (SELECT count(*) FROM dq_transport_attempts)
        AS delivery_attempts,
    (SELECT count(DISTINCT event_id)
     FROM dq_transport_attempts)
        AS distinct_received_ids,
    (SELECT count(*) FROM dq_accepted_landing)
        AS accepted_logical_events,
    (SELECT count(*) FROM dq_transform_output)
        AS transformed_rows;
~~~

Expected output:

~~~text
expected_ids=12
source_rows=12
delivery_attempts=12
distinct_received_ids=11
accepted_logical_events=11
transformed_rows=11
~~~

Merely checking `source_rows=delivery_attempts=12` misses **loss+duplicate**. Checking accepted 11 against transformed 11 misses **payload corruption** because the row counts match.

### 6.6. Diagnosing Source Contract Failures

~~~sql
SELECT
    event_id,
    customer_id,
    amount,
    CASE
        WHEN customer_id IS NULL
          OR btrim(customer_id) = ''
            THEN 'SOURCE_REQUIRED_CUSTOMER_MISSING'
        WHEN amount <= 0
            THEN 'SOURCE_AMOUNT_NOT_POSITIVE'
        ELSE 'PASS_SOURCE_CONTRACT'
    END AS source_verdict
FROM dq_source_events
ORDER BY event_id;
~~~

Expect E03 flagged as `SOURCE_REQUIRED_CUSTOMER_MISSING` and E04 as `SOURCE_AMOUNT_NOT_POSITIVE`.

~~~sql
SELECT
    count(*) FILTER (
        WHERE customer_id IS NULL
           OR btrim(customer_id) = ''
    ) AS missing_customer,
    count(*) FILTER (
        WHERE amount <= 0
    ) AS nonpositive_amount
FROM dq_source_events;
~~~

Expect **1/1**. Retain the raw negative `amount` for investigation; do not apply `ABS(amount)` or clamp to 0 prior to profiling.

### 6.7. Checking Expected ID Set Against Source and Landing

~~~sql
SELECT
    e.event_id,
    CASE
        WHEN s.event_id IS NULL
            THEN 'SOURCE_NOT_OBSERVED'
        WHEN a.event_id IS NULL
            THEN 'MISSING_AT_LANDING'
        ELSE 'DELIVERED'
    END AS presence_status
FROM dq_expected_event_ids AS e
LEFT JOIN dq_source_events AS s
  ON s.event_id = e.event_id
LEFT JOIN dq_accepted_landing AS a
  ON a.event_id = e.event_id
ORDER BY e.event_id;
~~~

Expect **E07 MISSING_AT_LANDING**, 11 DELIVERED, and zero `SOURCE_NOT_OBSERVED`. If the source is not yet FINAL or before cutoff, an ID absent at landing must be kept as **`UNKNOWN_AWAITING_DELIVERY`**, not defaulted to FAIL.

~~~sql
SELECT DISTINCT a.event_id
FROM dq_transport_attempts AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_expected_event_ids AS e
    WHERE e.event_id = a.event_id
);
~~~

Expect **0 unexpected IDs**. Having zero unexpected IDs **does not compensate** for missing E07.

### 6.8. Counting Duplicate Attempts and Checking Same-ID Conflicts

~~~sql
SELECT
    event_id,
    count(*) AS attempts,
    count(*) - 1 AS extra_attempts,
    array_agg(attempt_no ORDER BY attempt_no)
        AS attempt_numbers
FROM dq_transport_attempts
GROUP BY event_id
HAVING count(*) > 1;
~~~

Expect **E08 `attempts=2`, `extra_attempts=1`, `attempt_numbers={7,8}`**.

~~~sql
SELECT
    a.event_id,
    count(*) AS attempts,
    bool_or(
        a.customer_id IS DISTINCT FROM f.customer_id
        OR a.amount IS DISTINCT FROM f.amount
        OR a.currency_code IS DISTINCT FROM f.currency_code
        OR a.schema_version IS DISTINCT FROM f.schema_version
    ) AS conflicting_attempt_payload
FROM dq_transport_attempts AS a
JOIN dq_accepted_landing AS f
  ON f.event_id = a.event_id
GROUP BY a.event_id
HAVING count(*) > 1;
~~~

Expect **E08 `conflicting_attempt_payload=false`**. If true, the same ID carried conflicting payloads; quarantine and investigate the producer/replay instead of treating it as a harmless duplicate.

### 6.9. Comparing Source Against Accepted Landing with NULL-Safe Equality

~~~sql
SELECT
    s.event_id,
    s.customer_id AS source_customer,
    a.customer_id AS landing_customer,
    s.amount AS source_amount,
    a.amount AS landing_amount,
    (
        s.customer_id IS DISTINCT FROM a.customer_id
        OR s.amount IS DISTINCT FROM a.amount
        OR s.currency_code IS DISTINCT FROM a.currency_code
        OR s.schema_version IS DISTINCT FROM a.schema_version
    ) AS payload_changed_in_transfer
FROM dq_source_events AS s
JOIN dq_accepted_landing AS a
  ON a.event_id = s.event_id
ORDER BY s.event_id;
~~~

Expect **E09 as the only ID with `payload_changed_in_transfer=true`** among the 11 received IDs. E03's `customer_id` is NULL on both sides, so it remains equal and is not flagged as a transfer defect.

**`IS DISTINCT FROM`** performs NULL-safe comparison. Non-NULL-safe comparisons can miss a transition from `customer_id` NULL to C99 due to SQL `UNKNOWN`.

### 6.10. Comparing Accepted Landing Against Transform Output

~~~sql
SELECT
    a.event_id,
    a.customer_id AS landing_customer,
    t.customer_id AS output_customer,
    a.amount AS landing_amount,
    t.amount AS output_amount,
    (
        a.customer_id IS DISTINCT FROM t.customer_id
        OR a.amount IS DISTINCT FROM t.amount
        OR a.currency_code IS DISTINCT FROM t.currency_code
        OR a.schema_version IS DISTINCT FROM t.schema_version
    ) AS payload_changed_in_transform
FROM dq_accepted_landing AS a
JOIN dq_transform_output AS t
  ON t.event_id = a.event_id
ORDER BY a.event_id;
~~~

Expect **E10 (`amount`) and E11 (`customer_id`)** to return true; E09 returns false because landing=900 and output=900. Do not blame transformation for E09 simply because E09 differs from the source.

**An `INNER JOIN` can hide missing outputs.** The next section uses `LEFT JOIN` starting from expected IDs to cover events that produced no output.

## 7. PostgreSQL: Stage Flags, Primary Verdict, and Root-Cause Cases

### 7.1. Attaching Per-Stage Evidence to Each Expected Logical ID

~~~sql
CREATE TEMP VIEW dq_rca_stage_flags AS
WITH attempt_counts AS (
    SELECT event_id, count(*) AS attempt_count
    FROM dq_transport_attempts
    GROUP BY event_id
)
SELECT
    e.event_id,
    s.customer_id AS source_customer,
    s.amount AS source_amount,
    a.customer_id AS landing_customer,
    a.amount AS landing_amount,
    t.customer_id AS output_customer,
    t.amount AS output_amount,
    coalesce(n.attempt_count,0) AS attempt_count,
    greatest(coalesce(n.attempt_count,0)-1,0)
        AS extra_attempts,
    s.event_id IS NULL AS source_missing,
    CASE
        WHEN s.event_id IS NULL THEN false
        ELSE (
            s.customer_id IS NULL
            OR btrim(s.customer_id) = ''
            OR s.amount <= 0
            OR s.currency_code <> 'USD'
        )
    END AS source_contract_invalid,
    (
        s.event_id IS NOT NULL
        AND a.event_id IS NULL
    ) AS transport_missing,
    CASE
        WHEN s.event_id IS NOT NULL
         AND a.event_id IS NOT NULL
        THEN (
            s.customer_id IS DISTINCT FROM a.customer_id
            OR s.amount IS DISTINCT FROM a.amount
            OR s.currency_code IS DISTINCT FROM a.currency_code
            OR s.schema_version IS DISTINCT FROM a.schema_version
        )
        ELSE false
    END AS transport_payload_changed,
    (
        a.event_id IS NOT NULL
        AND t.event_id IS NULL
    ) AS transform_missing,
    CASE
        WHEN a.event_id IS NOT NULL
         AND t.event_id IS NOT NULL
        THEN (
            a.customer_id IS DISTINCT FROM t.customer_id
            OR a.amount IS DISTINCT FROM t.amount
            OR a.currency_code IS DISTINCT FROM t.currency_code
            OR a.schema_version IS DISTINCT FROM t.schema_version
        )
        ELSE false
    END AS transform_payload_changed
FROM dq_expected_event_ids AS e
LEFT JOIN dq_source_events AS s
  ON s.event_id = e.event_id
LEFT JOIN dq_accepted_landing AS a
  ON a.event_id = e.event_id
LEFT JOIN dq_transform_output AS t
  ON t.event_id = e.event_id
LEFT JOIN attempt_counts AS n
  ON n.event_id = e.event_id;
~~~

This produces **one row per expected `event_id`**. Do not start joining from output, because doing so would **drop E07 from diagnostics**. Never substitute source `amount` into landing when landing does not exist.

### 7.2. Inspecting Stage Flags and Divergence Order in the Fixture

~~~sql
SELECT
    event_id,
    source_missing,
    source_contract_invalid,
    transport_missing,
    extra_attempts,
    transport_payload_changed,
    transform_missing,
    transform_payload_changed
FROM dq_rca_stage_flags
ORDER BY event_id;
~~~

Expected output:

~~~text
E01 E02 E05 E06 E12: no anomalies
E03: source_contract_invalid=true
E04: source_contract_invalid=true
E07: transport_missing=true
E08: extra_attempts=1; payload_changed=false
E09: transport_payload_changed=true
E10: transform_payload_changed=true
E11: transform_payload_changed=true
~~~

Stage flags **can overlap in production**. If an event is invalid at the source and then further altered by a connector, retain **both flags**; primary classification is used solely for prioritization.

### 7.3. Primary Verdict by Earliest Release-Blocking Defect Stage

~~~sql
CREATE TEMP VIEW dq_rca_event_verdicts AS
SELECT
    f.*,
    CASE
        WHEN f.source_missing
         AND m.source_final IS NOT TRUE
            THEN 'UNKNOWN_SOURCE_NOT_FINAL'
        WHEN f.source_missing
            THEN 'FAIL_SOURCE'
        WHEN f.source_contract_invalid
            THEN 'FAIL_SOURCE'
        WHEN f.transport_missing
         AND (
             m.source_final IS NOT TRUE
             OR m.evaluation_as_of < m.transport_cutoff
         )
            THEN 'UNKNOWN_AWAITING_DELIVERY'
        WHEN f.transport_missing
            THEN 'FAIL_TRANSPORT'
        WHEN f.transport_payload_changed
            THEN 'FAIL_TRANSPORT'
        WHEN f.transform_missing
            THEN 'FAIL_TRANSFORM'
        WHEN f.transform_payload_changed
            THEN 'FAIL_TRANSFORM'
        ELSE 'PASS_CANDIDATE'
    END AS event_verdict
FROM dq_rca_stage_flags AS f
CROSS JOIN dq_rca_manifest AS m
WHERE m.batch_id = 'RCA-FIXTURE-001';
~~~

Expected output:

~~~text
PASS_CANDIDATE: E01 E02 E05 E06 E08 E12
FAIL_SOURCE:    E03 E04
FAIL_TRANSPORT: E07 E09
FAIL_TRANSFORM: E10 E11
UNKNOWN:        0 rows in FINAL baseline
~~~

**E08** with `extra_attempts=1` remains `PASS_CANDIDATE` because the identical duplicate delivery was deduplicated. To prove no double posting occurred in production, you must also inspect a **business-effect ledger**.

**Retain all stage flags** alongside the primary verdict. If unexpected source/landing/output IDs appear or `transform_version` mismatches, expand the inventory/gate checks before declaring the data clean.

### 7.4. Root-Cause Anomaly Cases: One Row per Phenomenon

~~~sql
CREATE TEMP VIEW dq_rca_anomaly_cases AS
SELECT
    event_id,
    'SOURCE'::text AS stage,
    'SOURCE_REQUIRED_CUSTOMER_MISSING'::text AS reason_code
FROM dq_source_events
WHERE customer_id IS NULL
   OR btrim(customer_id) = ''

UNION ALL
SELECT event_id, 'SOURCE', 'SOURCE_AMOUNT_NOT_POSITIVE'
FROM dq_source_events
WHERE amount <= 0

UNION ALL
SELECT event_id, 'TRANSPORT', 'MISSING_AT_LANDING'
FROM dq_rca_stage_flags
WHERE transport_missing

UNION ALL
SELECT event_id, 'TRANSPORT', 'DUPLICATE_DELIVERY_ATTEMPT'
FROM dq_rca_stage_flags
WHERE extra_attempts > 0

UNION ALL
SELECT event_id, 'TRANSPORT', 'PAYLOAD_CHANGED_AT_INGEST'
FROM dq_rca_stage_flags
WHERE transport_payload_changed

UNION ALL
SELECT event_id, 'TRANSFORM', 'TRANSFORM_OUTPUT_MISSING'
FROM dq_rca_stage_flags
WHERE transform_missing

UNION ALL
SELECT event_id, 'TRANSFORM', 'TRANSFORM_AMOUNT_CHANGED'
FROM dq_rca_stage_flags
WHERE landing_amount IS DISTINCT FROM output_amount
  AND NOT transform_missing
  AND NOT transport_missing

UNION ALL
SELECT event_id, 'TRANSFORM', 'TRANSFORM_CUSTOMER_CHANGED'
FROM dq_rca_stage_flags
WHERE landing_customer IS DISTINCT FROM output_customer
  AND NOT transform_missing
  AND NOT transport_missing;
~~~

The fixture produces **7 anomaly cases**, in which E08 is a non-blocking warning. In real pipelines, one event can emit multiple cases across multiple stages; **case count does not replace the count of distinct failed event IDs**.

### 7.5. Aggregating Anomalies by Stage and Reason

~~~sql
SELECT
    stage,
    count(*) AS anomaly_cases,
    count(DISTINCT event_id) AS distinct_impacted_ids
FROM dq_rca_anomaly_cases
GROUP BY stage
ORDER BY stage;
~~~

Expected output:

~~~text
SOURCE     cases=2 IDs=2
TRANSPORT  cases=3 IDs=3
TRANSFORM  cases=2 IDs=2
~~~

~~~sql
SELECT
    count(*) AS total_anomaly_cases,
    count(DISTINCT event_id) AS distinct_affected_ids
FROM dq_rca_anomaly_cases;
~~~

Expect **7 cases / 7 event IDs**, where E08 is a transport warning rather than a clean-candidate failure. **Do not mechanically add per-stage distinct IDs together** in real systems when a single event has errors across multiple layers.

### 7.6. Quality Outcomes at the Event Grain

~~~sql
SELECT
    event_verdict,
    count(*) AS logical_event_ids
FROM dq_rca_event_verdicts
GROUP BY event_verdict
ORDER BY event_verdict;
~~~

~~~text
FAIL_SOURCE     2
FAIL_TRANSFORM  2
FAIL_TRANSPORT  2
PASS_CANDIDATE  6
~~~

That gives **6 failed logical IDs**, not 7, because E08's redelivery was handled correctly. Case counts, delivery counts, and failed ID counts have different denominators and units.

### 7.7. Amount Reconciliation Across All Four Tables

~~~sql
SELECT
    (SELECT sum(amount) FROM dq_source_events)
        AS source_diagnostic_amount,
    (SELECT sum(amount) FROM dq_transport_attempts)
        AS transport_attempt_amount,
    (SELECT sum(amount) FROM dq_accepted_landing)
        AS accepted_landing_amount,
    (SELECT sum(amount) FROM dq_transform_output)
        AS transform_output_amount,
    (SELECT sum(t.amount)
     FROM dq_rca_event_verdicts AS v
     JOIN dq_transform_output AS t
       ON t.event_id = v.event_id
     WHERE v.event_verdict = 'PASS_CANDIDATE')
        AS clean_candidate_amount;
~~~

Expected output:

~~~text
source_diagnostic_amount =   700.00
transport_attempt_amount =  1520.00
accepted_landing_amount  =  1440.00
transform_output_amount  = 11340.00
clean_candidate_amount   =   340.00
~~~

**Reconciliation bridge:**

~~~text
Source 700.00
  -70.00  E07 did not reach landing
  +80.00  E08 delivered one extra attempt
 +810.00  E09 amount 90 -> 900 at ingest
 = 1520.00 delivery attempts

Delivery attempts 1520.00
  -80.00  dedupe extra E08
 = 1440.00 accepted logical events

Accepted logical events 1440.00
 +9900.00 E10 amount 100 -> 10000 at transform
 = 11340.00 transform output
~~~

**Warning:** These diagnostic sums include the invalid negative source amount from E04 and the corruptions on E09/E10; they are not revenue. **E11 changing the customer does not change the total amount**, so always run field-level equality and referential integrity checks alongside aggregate sums.

### 7.8. Product Gate That Refuses to Publish Clean Candidates as Whole-Batch Figures

~~~sql
CREATE TEMP VIEW dq_rca_release_gate AS
WITH counts AS (
    SELECT
        count(*) AS expected_ids_seen,
        count(*) FILTER (
            WHERE event_verdict = 'PASS_CANDIDATE'
        ) AS passed,
        count(*) FILTER (
            WHERE event_verdict = 'FAIL_SOURCE'
        ) AS source_failed,
        count(*) FILTER (
            WHERE event_verdict = 'FAIL_TRANSPORT'
        ) AS transport_failed,
        count(*) FILTER (
            WHERE event_verdict = 'FAIL_TRANSFORM'
        ) AS transform_failed,
        count(*) FILTER (
            WHERE event_verdict LIKE 'UNKNOWN_%'
        ) AS unknowns
    FROM dq_rca_event_verdicts
)
SELECT
    m.batch_id,
    m.expected_events,
    c.*,
    CASE
        WHEN m.source_final IS NOT TRUE
          OR m.evaluation_as_of < m.transport_cutoff
            THEN 'HOLD_SOURCE_OR_CUTOFF'
        WHEN c.expected_ids_seen <> m.expected_events
            THEN 'FAIL_EXPECTED_ID_INVENTORY'
        WHEN c.unknowns > 0
            THEN 'HOLD_UNKNOWN_EVIDENCE'
        WHEN c.source_failed > 0
         AND c.transport_failed > 0
         AND c.transform_failed > 0
            THEN 'BLOCKED_MULTI_STAGE'
        WHEN c.source_failed > 0
          OR c.transport_failed > 0
          OR c.transform_failed > 0
            THEN 'BLOCKED_DQ'
        ELSE 'PASS_RELEASE'
    END AS product_verdict
FROM dq_rca_manifest AS m
CROSS JOIN counts AS c
WHERE m.batch_id = 'RCA-FIXTURE-001';
~~~

~~~sql
SELECT * FROM dq_rca_release_gate;
~~~

Expect **`expected=12`, `passed=6`, `source_failed=2`, `transport_failed=2`, `transform_failed=2`, `unknowns=0`, `product_verdict=BLOCKED_MULTI_STAGE`**. Never release a FINAL dataset containing the 6 clean candidates as though all 12 IDs passed.

The gate demonstrates primary verdicts. Production also needs **unexpected IDs, source snapshot completeness, conflicting duplicate payloads, output provenance, reference validity, and time-window coverage** before asserting `PASS_RELEASE`.

### 7.9. Literally Declared Regression Oracle, Not Generated from Actual

~~~sql
CREATE TEMP TABLE dq_expected_rca_results (
    event_id text PRIMARY KEY,
    expected_verdict text NOT NULL
);

INSERT INTO dq_expected_rca_results VALUES
('E01','PASS_CANDIDATE'),
('E02','PASS_CANDIDATE'),
('E03','FAIL_SOURCE'),
('E04','FAIL_SOURCE'),
('E05','PASS_CANDIDATE'),
('E06','PASS_CANDIDATE'),
('E07','FAIL_TRANSPORT'),
('E08','PASS_CANDIDATE'),
('E09','FAIL_TRANSPORT'),
('E10','FAIL_TRANSFORM'),
('E11','FAIL_TRANSFORM'),
('E12','PASS_CANDIDATE');

SELECT
    coalesce(x.event_id, a.event_id) AS event_id,
    x.expected_verdict,
    a.event_verdict AS actual_verdict
FROM dq_expected_rca_results AS x
FULL JOIN dq_rca_event_verdicts AS a
  ON a.event_id = x.event_id
WHERE x.expected_verdict
      IS DISTINCT FROM a.event_verdict;
~~~

Expect **0 mismatch rows**. The expected table is declared directly from the scenario reviewed in Section 4, not generated by querying the actual view itself.

### 7.10. Mutation Tests Proving Classifier Sensitivity

**Mutation A — fixing E10 transform output:**

~~~sql
BEGIN;

UPDATE dq_transform_output
SET amount = 100.00
WHERE event_id = 'E10';

SELECT event_id, event_verdict
FROM dq_rca_event_verdicts
WHERE event_id = 'E10';

ROLLBACK;
~~~

Inside the transaction, E10 changes from `FAIL_TRANSFORM` to **`PASS_CANDIDATE`**. The baseline oracle still expects `FAIL_TRANSFORM`, so the regression check must **report a mismatch**. After rollback, the fixture returns to baseline.

**Mutation B — fixing E09 amount at landing from 900 back to 90:**

~~~sql
BEGIN;

UPDATE dq_transport_attempts
SET amount = 90.00
WHERE event_id = 'E09';

SELECT event_id, event_verdict
FROM dq_rca_event_verdicts
WHERE event_id = 'E09';

ROLLBACK;
~~~

Inside the transaction, **E09** still has output 900 in transform, so the **first bad boundary shifts to TRANSFORM**, rather than becoming PASS. **Fixing landing without re-running transform introduces a new discrepancy at the downstream layer.** For E09 to pass, transformation must be deterministically recomputed from the corrected input.

**Mutation C — deleting the extra E08 delivery attempt:**

~~~sql
BEGIN;

DELETE FROM dq_transport_attempts
WHERE attempt_no = 8;

SELECT
    event_id, extra_attempts, event_verdict
FROM dq_rca_event_verdicts
WHERE event_id = 'E08';

ROLLBACK;
~~~

E08 must show **`extra_attempts=0` while remaining `PASS_CANDIDATE`**, proving delivery retry count is separate from business-quality verdict.

### 7.11. Limitations of the SQL Fixture

- Source/landing/output are locked **synthetic fixtures**; no real broker, connector, or transformation job executes.
- Production must verify **snapshot independence**, FINAL source manifests, timestamps/offsets, and access controls.
- The source table currently has `PK(event_id)`. If raw source data contains duplicate IDs, retain raw duplicates before constructing a deduplicated source view.
- Stage-flag logic assumes an **identity mapping** contract. Where legitimate transformations apply, the comparator must compute **expected output per `transform_version`**.
- Payload mutation from source to landing confirms **the divergence boundary**, not that the physical network or broker caused it.
- If raw source or landing has already been normalized or overwritten, downgrade the conclusion to **SUSPECTED/UNKNOWN**.
- E08 tests duplicate delivery, yet the fixture lacks an effect-ledger table. In practice, idempotency must be verified at the business-effect grain.
- One event can hold multiple flags; primary verdict is only for prioritization/gating, whereas audits require all violations.

## 8. Java 17: Stage Attribution and Independent Oracle Assertions

Java 17 provides **records, `Map`/`Set`, `BigDecimal`, and `Instant`** to implement an inspector without third-party dependencies. The program below is a **fixture harness**, calling neither a broker nor a production DB; its stage conclusions rest on the three supplied snapshots. Expected verdicts are declared as **independent literals**, completely decoupled from the verdict classifier.

### 8.1. Java 17 Program

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class RootCauseBoundaryInspector {
    record Event(
        String id,
        String customer,
        BigDecimal amount,
        String currency,
        String schemaVersion
    ) {}

    record Delivery(
        int attemptNo,
        Event payload
    ) {}

    record Anomaly(
        String eventId,
        String stage,
        String reason
    ) {}

    static Event e(
            String id,
            String customer,
            String amount) {
        return new Event(
            id, customer,
            new BigDecimal(amount),
            "USD", "event-v1");
    }

    static Delivery d(int attemptNo, Event payload) {
        return new Delivery(attemptNo, payload);
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void checkMoney(
            BigDecimal actual, String expected, String label) {
        check(
            actual.compareTo(new BigDecimal(expected)) == 0,
            label + ": got " + actual);
    }

    // Decimal compareTo and String Objects.equals support
    // null-safe business equality across boundaries.
    static boolean sameBusinessPayload(
            Event left, Event right) {
        return Objects.equals(
                   left.customer(), right.customer())
            && left.amount().compareTo(right.amount()) == 0
            && Objects.equals(
                   left.currency(), right.currency())
            && Objects.equals(
                   left.schemaVersion(), right.schemaVersion());
    }

    static Map<String, Event> indexUnique(
            List<Event> events, String label) {
        Map<String, Event> map = new LinkedHashMap<>();
        for (Event event : events) {
            check(
                map.putIfAbsent(event.id(), event) == null,
                "Duplicate " + label + " event_id "
                    + event.id());
        }
        return map;
    }

    static BigDecimal sumEvents(
            Iterable<Event> events) {
        BigDecimal total = BigDecimal.ZERO;
        for (Event event : events) {
            total = total.add(event.amount());
        }
        return total;
    }

    static Map<String, String> oracle() {
        // Independent oracle; does NOT invoke the classifier.
        return Map.ofEntries(
            Map.entry("E01", "PASS_CANDIDATE"),
            Map.entry("E02", "PASS_CANDIDATE"),
            Map.entry("E03", "FAIL_SOURCE"),
            Map.entry("E04", "FAIL_SOURCE"),
            Map.entry("E05", "PASS_CANDIDATE"),
            Map.entry("E06", "PASS_CANDIDATE"),
            Map.entry("E07", "FAIL_TRANSPORT"),
            Map.entry("E08", "PASS_CANDIDATE"),
            Map.entry("E09", "FAIL_TRANSPORT"),
            Map.entry("E10", "FAIL_TRANSFORM"),
            Map.entry("E11", "FAIL_TRANSFORM"),
            Map.entry("E12", "PASS_CANDIDATE")
        );
    }

    public static void main(String[] args) {
        String runId = "RCA-20261120";
        Instant cutoff = Instant.parse(
            "2026-11-20T12:05:00Z");
        Instant asOf = Instant.parse(
            "2026-11-20T12:10:00Z");
        boolean sourceFinal = true;

        // Manifest independent of source/landing/output.
        Set<String> expectedIds = Set.of(
            "E01","E02","E03","E04","E05","E06",
            "E07","E08","E09","E10","E11","E12"
        );

        // SOURCE OUTBOX: contains two business defects.
        List<Event> sourceRows = List.of(
            e("E01","C01","10.00"),
            e("E02","C02","20.00"),
            e("E03",null, "30.00"),
            e("E04","C04","-40.00"),
            e("E05","C05","50.00"),
            e("E06","C06","60.00"),
            e("E07","C07","70.00"),
            e("E08","C08","80.00"),
            e("E09","C09","90.00"),
            e("E10","C10","100.00"),
            e("E11","C11","110.00"),
            e("E12","C12","120.00")
        );
        Map<String, Event> source = indexUnique(
            sourceRows,"source");

        // TRANSPORT: drops E07, duplicates E08, alters E09.
        List<Delivery> deliveries = List.of(
            d( 1, e("E01","C01","10.00")),
            d( 2, e("E02","C02","20.00")),
            d( 3, e("E03",null, "30.00")),
            d( 4, e("E04","C04","-40.00")),
            d( 5, e("E05","C05","50.00")),
            d( 6, e("E06","C06","60.00")),
            d( 7, e("E08","C08","80.00")),
            d( 8, e("E08","C08","80.00")),
            d( 9, e("E09","C09","900.00")),
            d(10, e("E10","C10","100.00")),
            d(11, e("E11","C11","110.00")),
            d(12, e("E12","C12","120.00"))
        );

        // TRANSFORM identity contract, but E10/E11 are corrupted.
        List<Event> outputRows = List.of(
            e("E01","C01","10.00"),
            e("E02","C02","20.00"),
            e("E03",null, "30.00"),
            e("E04","C04","-40.00"),
            e("E05","C05","50.00"),
            e("E06","C06","60.00"),
            e("E08","C08","80.00"),
            e("E09","C09","900.00"),
            e("E10","C10","10000.00"),
            e("E11","C99","110.00"),
            e("E12","C12","120.00")
        );
        Map<String, Event> output = indexUnique(
            outputRows,"transform");

        // Dedupe by verified attemptNo;
        // retain raw deliveries to audit E08.
        List<Delivery> ordered = new ArrayList<>(deliveries);
        ordered.sort(
            Comparator.comparingInt(Delivery::attemptNo));

        Map<String, Event> accepted = new LinkedHashMap<>();
        Map<String, Integer> attemptCounts = new HashMap<>();
        Map<String, List<Event>> attemptsById = new HashMap<>();

        for (Delivery delivery : ordered) {
            Event payload = delivery.payload();
            attemptCounts.merge(payload.id(), 1, Integer::sum);
            accepted.putIfAbsent(payload.id(), payload);
            attemptsById.computeIfAbsent(
                payload.id(), key -> new ArrayList<>()
            ).add(payload);
        }

        // Check same-ID payload conflict separately.
        for (Map.Entry<String, List<Event>> item
                : attemptsById.entrySet()) {
            Event first = accepted.get(item.getKey());
            for (Event attempt : item.getValue()) {
                check(
                    sameBusinessPayload(first, attempt),
                    "Same-ID payload conflict: "
                        + item.getKey());
            }
        }

        Map<String, String> actual = new LinkedHashMap<>();
        List<Anomaly> cases = new ArrayList<>();
        Set<String> cleanIds = new HashSet<>();

        int passes = 0;
        int sourceFails = 0;
        int transportFails = 0;
        int transformFails = 0;
        int unknowns = 0;
        int duplicateExtraAttempts = 0;

        for (String id : new TreeSet<>(expectedIds)) {
            Event s = source.get(id);
            Event a = accepted.get(id);
            Event t = output.get(id);
            int attempts = attemptCounts.getOrDefault(id, 0);

            duplicateExtraAttempts += Math.max(
                attempts - 1, 0);
            if (attempts > 1) {
                cases.add(new Anomaly(
                    id, "TRANSPORT",
                    "DUPLICATE_DELIVERY_ATTEMPT"));
            }

            boolean sourceMissing = s == null;
            boolean sourceInvalid =
                s != null && (
                    s.customer() == null
                    || s.customer().isBlank()
                    || s.amount().signum() <= 0
                    || !"USD".equals(s.currency()));
            boolean transportMissing = s != null && a == null;
            boolean transportChanged =
                s != null && a != null
                && !sameBusinessPayload(s, a);
            boolean transformMissing = a != null && t == null;
            boolean transformChanged =
                a != null && t != null
                && !sameBusinessPayload(a, t);

            if (s != null) {
                if (s.customer() == null
                        || s.customer().isBlank()) {
                    cases.add(new Anomaly(
                        id,"SOURCE",
                        "SOURCE_REQUIRED_CUSTOMER_MISSING"));
                }
                if (s.amount().signum() <= 0) {
                    cases.add(new Anomaly(
                        id,"SOURCE",
                        "SOURCE_AMOUNT_NOT_POSITIVE"));
                }
            }
            if (transportMissing) {
                cases.add(new Anomaly(
                    id,"TRANSPORT",
                    "MISSING_AT_LANDING"));
            }
            if (transportChanged) {
                cases.add(new Anomaly(
                    id,"TRANSPORT",
                    "PAYLOAD_CHANGED_AT_INGEST"));
            }
            if (transformMissing) {
                cases.add(new Anomaly(
                    id,"TRANSFORM",
                    "TRANSFORM_OUTPUT_MISSING"));
            }
            if (transformChanged) {
                if (a.amount().compareTo(t.amount()) != 0) {
                    cases.add(new Anomaly(
                        id,"TRANSFORM",
                        "TRANSFORM_AMOUNT_CHANGED"));
                }
                if (!Objects.equals(
                        a.customer(),t.customer())) {
                    cases.add(new Anomaly(
                        id,"TRANSFORM",
                        "TRANSFORM_CUSTOMER_CHANGED"));
                }
            }

            String verdict;
            if (sourceMissing && !sourceFinal) {
                verdict = "UNKNOWN_SOURCE_NOT_FINAL";
            } else if (sourceMissing || sourceInvalid) {
                verdict = "FAIL_SOURCE";
            } else if (transportMissing
                    && (!sourceFinal || asOf.isBefore(cutoff))) {
                verdict = "UNKNOWN_AWAITING_DELIVERY";
            } else if (transportMissing || transportChanged) {
                verdict = "FAIL_TRANSPORT";
            } else if (transformMissing || transformChanged) {
                verdict = "FAIL_TRANSFORM";
            } else {
                verdict = "PASS_CANDIDATE";
            }
            actual.put(id, verdict);

            switch (verdict) {
                case "PASS_CANDIDATE" -> {
                    passes++;
                    cleanIds.add(id);
                }
                case "FAIL_SOURCE" -> sourceFails++;
                case "FAIL_TRANSPORT" -> transportFails++;
                case "FAIL_TRANSFORM" -> transformFails++;
                default -> unknowns++;
            }
            System.out.printf(
                "%s source=%s landing=%s output=%s"
                + " attempts=%d verdict=%s%n",
                id,
                s == null ? "MISSING" : s.amount(),
                a == null ? "MISSING" : a.amount(),
                t == null ? "MISSING" : t.amount(),
                attempts,
                verdict);
        }

        Map<String, String> expected = oracle();
        check(actual.keySet().equals(expected.keySet()),
            "Expected ID set and evaluated ID set");
        for (String id : expectedIds) {
            check(
                Objects.equals(
                    actual.get(id), expected.get(id)),
                "Wrong stage for " + id);
        }

        Map<String, Integer> stageCases = new HashMap<>();
        for (Anomaly c : cases) {
            stageCases.merge(c.stage(),1,Integer::sum);
        }

        BigDecimal deliverySum = BigDecimal.ZERO;
        for (Delivery d : deliveries) {
            deliverySum = deliverySum.add(d.payload().amount());
        }
        BigDecimal cleanSum = BigDecimal.ZERO;
        for (String id : cleanIds) {
            cleanSum = cleanSum.add(output.get(id).amount());
        }

        check(source.size() == 12, "Source 12");
        check(deliveries.size() == 12, "Attempts 12");
        check(accepted.size() == 11, "Received 11 IDs");
        check(output.size() == 11, "Output 11 IDs");
        check(expectedIds.size() == 12, "Manifest 12");

        check(!accepted.containsKey("E07"), "Missing E07");
        check(duplicateExtraAttempts == 1, "Extra E08");
        check(attemptCounts.get("E08") == 2, "E08 count");

        check(stageCases.get("SOURCE") == 2,
            "Source anomalies");
        check(stageCases.get("TRANSPORT") == 3,
            "Transport anomalies");
        check(stageCases.get("TRANSFORM") == 2,
            "Transform anomalies");
        check(cases.size() == 7, "All anomaly cases");

        check(passes == 6, "6 clean candidates");
        check(sourceFails == 2, "2 source fail IDs");
        check(transportFails == 2, "2 transport fail IDs");
        check(transformFails == 2, "2 transform fail IDs");
        check(unknowns == 0, "0 unknown in baseline");

        checkMoney(sumEvents(sourceRows),
            "700.00","Source diagnostic sum");
        checkMoney(deliverySum,
            "1520.00","Transport attempt sum");
        checkMoney(sumEvents(accepted.values()),
            "1440.00","Accepted sum");
        checkMoney(sumEvents(outputRows),
            "11340.00","Transform output sum");
        checkMoney(cleanSum,
            "340.00","Clean candidate sum");

        check(cleanIds.equals(
            Set.of("E01","E02","E05","E06","E08","E12")),
            "Clean candidate ID set");

        String productGate =
            sourceFails + transportFails + transformFails > 0
              ? "BLOCKED_MULTI_STAGE"
              : "PASS_RELEASE";
        check(productGate.equals("BLOCKED_MULTI_STAGE"),
            "Product must stay blocked");

        System.out.println("RUN=" + runId);
        System.out.println("EXPECTED=12 SOURCE=12 ATTEMPTS=12");
        System.out.println("RECEIVED_DISTINCT=11 OUTPUT=11");
        System.out.println("STAGE_CASES=SOURCE:2 TRANSPORT:3 TRANSFORM:2");
        System.out.println("BUSINESS_VERDICTS=PASS:6 S:2 T:2 X:2");
        System.out.println(
            "SOURCE_AMOUNT=700.00 ATTEMPTS_AMOUNT=1520.00");
        System.out.println(
            "ACCEPTED_AMOUNT=1440.00 OUTPUT_AMOUNT=11340.00");
        System.out.println(
            "CLEAN_CANDIDATE_AMOUNT=" + cleanSum);
        System.out.println("PRODUCT_GATE=" + productGate);
    }
}
~~~

### 8.2. Expected Final Output

~~~text
EXPECTED=12 SOURCE=12 ATTEMPTS=12
RECEIVED_DISTINCT=11 OUTPUT=11
STAGE_CASES=SOURCE:2 TRANSPORT:3 TRANSFORM:2
BUSINESS_VERDICTS=PASS:6 S:2 T:2 X:2
SOURCE_AMOUNT=700.00 ATTEMPTS_AMOUNT=1520.00
ACCEPTED_AMOUNT=1440.00 OUTPUT_AMOUNT=11340.00
CLEAN_CANDIDATE_AMOUNT=340.00
PRODUCT_GATE=BLOCKED_MULTI_STAGE
~~~

In the per-ID lines, E07 has no landing/output; E08 has `attempts=2` yet PASS; E09 is `FAIL_TRANSPORT`; E10/E11 are `FAIL_TRANSFORM`.

**Note:** Java verifies that same-ID deliveries are identical in the fixture; in production, when encountering a payload conflict, you should not merely throw an exception that loses raw records, but instead **audit, quarantine, and mark trust as insufficient**. Similarly, `BLOCKED_MULTI_STAGE` is a fixture-specific policy rather than a universal gate for every stage.

### 8.3. Why Java Uses `BigDecimal` and Null-Safe Comparison

- **`BigDecimal`** parsed from decimal strings avoids floating-point (`double`) rounding errors.
- **`compareTo`** compares monetary values (100.0 and 100.00 match under numeric equality). If formatting or scale is mandatory, enforce a separate rule.
- **`Objects.equals`** distinguishes a NULL `customer_id` from a string.
- **`TreeSet`** guarantees deterministic `event_id` iteration order; never rely on `HashMap` ordering.
- **Stable `attemptNo`** avoids picking a winner based on arbitrary thread execution order.
- **Manifest `Set`** is declared independently of source/attempts/output.
- **Source FINAL and `asOf`/`cutoff`** protect missing vs. late conclusions.
- **Clean amount** sums only `PASS_CANDIDATE` IDs and does not self-publish.
- **Transform identity contract** is an assumption of this fixture; pipelines with legitimate unit conversions require a different comparator.

### 8.4. Impact of Choosing the Accepted Input

In the fixture, both E08 attempts are identical, so first-wins does not change the payload. When **same-event ID, different payload** occurs:

~~~text
attempt 7 E08 amount=80.00
attempt 8 E08 amount=800.00
~~~

Do not arbitrarily select one copy and continue as PASS. Assign reason **`CONFLICT_SAME_ID_DIFFERENT_PAYLOAD`**, retain both raw attempts, and inspect producer version/outbox. A valid source correction should carry its own **event/version identity** or follow an explicit correction contract, rather than using redelivery to overwrite history.

## 9. Deep Investigation: From Divergence Boundary to Root Mechanism

### 9.1. Error Location Differs from Root Mechanism

An RCA report must go beyond **"error in transform"**. It should answer:

- **Symptom:** how is the output wrong, and who is affected?
- **First bad boundary:** at which stage is divergence first proven?
- **Direct mechanism:** which calculation, configuration, retry, serializer, or JOIN created the discrepancy?
- **Preconditions:** why was that configuration or behavior permitted to run?
- **Detection gap:** why did monitors or contracts fail to catch it before reaching consumers?
- **Correction:** where must the payload, algorithm, or configuration be fixed?
- **Prevention:** what constraints, tests, and alerts prevent recurrence?
- **Recovery proof:** what verification replay demonstrates the numbers are restored?

**A failing downstream pipeline step can be the consequence of an upstream defect.** E09 appears in transform output as 900, yet landing already received 900, so transformation cannot be blamed.

### 9.2. E03 and E04: Investigating Source Defects

E03 lacks `customer_id` and E04 has `amount=-40.00` **directly in the outbox**. Deep hypotheses to verify:

| Hypothesis | Verifiable Evidence | Can We Conclude Immediately? |
|---|---|---|
| Producer skipped required customer validation | Producer code, request payload, validation logs | Not yet |
| Source emitted the event before customer resolution | Domain state machine, status, contract | Not yet |
| Serializer converted missing into null | Raw producer object vs serialized outbox | Not yet |
| Amount is a valid refund tagged with the wrong event type | Business event type / refund contract | Not yet |
| Unit/scale was already wrong prior to outbox | Ledger/source before outbox, producer transform | Not yet |
| Source outbox fails the active contract | E03 NULL, E04 -40, and rule v1 | **Confirmed** |

If E04 were genuinely a refund and the contract allowed negative amounts for `REFUND` events, a **mis-scoped rule** could be the issue. Check the event type and rule version. Since the fixture specifies all transactions are positive, the source defect is confirmed within scope.

**Remediation:** the source owner checks valid states, required/domain constraints, and correction events; never silently replace NULL with a dummy `customer_id` or take `ABS(-40)`.

### 9.3. E07: Tracing Where the Lost Event Disappeared

Initial evidence:

~~~text
Expected manifest FINAL: E07 expected
Source outbox:          E07 present amount=70.00
Transport attempts:     E07 absent through cutoff
Accepted landing:       E07 absent
Transform output:       E07 absent
~~~

Checkpoints to inspect:

1. Was outbox E07 **marked emitted** or only persisted?
2. Did the producer record a **send attempt, broker ACK, and partition/offset**?
3. Does the broker retain a log of E07 within its retention window?
4. Did the consumer group commit an offset past E07?
5. Was E07 filtered, dropped, or quarantined before raw landing?
6. Is any DLQ, parking lot, or schema rejection holding E07?
7. Does the cutoff align with event time and allowed lateness?
8. Have all expected partitions finalized their watermarks?

**Confirmed boundary:** present at source, absent at landing after cutoff. **Unconfirmed mechanism:** "the broker dropped it" remains a hypothesis until send/ACK/offset/consumer logs are checked.

**Recovery:** confirm the source still holds E07, replay through an idempotent inbox, or reload via a controlled snapshot. If deduplication retention has expired, avoid replaying directly into old projections; consider an isolated rebuild and atomic swap.

### 9.4. E08: Redelivery Is Not Necessarily a Data Defect

In an at-least-once system, a consumer may execute:

~~~text
Receive E08
  -> INSERT business effect in DB
  -> COMMIT
  -> Crash before broker ACK
  -> Broker redelivers E08
  -> Inbox unique key detects prior processing
  -> Do not add amount a second time
  -> ACK
~~~

You must **track separately**:

- **`delivery_attempts(E08)=2`**;
- **`accepted_logical_event(E08)=1`**;
- **`business_effect_count(E08)`**: must inspect the real effect ledger;
- **`payload_conflict(E08)=false`** in the fixture;
- **`replay policy`** aligned with retention and offsets.

Do not automatically file a "data duplicate bug" just upon seeing `attempts=2`. Conversely, never claim idempotency solely from the accepted table if downstream effects were added twice.

### 9.5. E09: Amount Discrepancy Between Outbox and Landing

~~~text
SOURCE OUTBOX E09 amount:  90.00
LANDING E09 amount:      900.00
TRANSFORM E09 amount:    900.00
Expected mapping:          identity
Difference first observed: source-to-landing +810.00
~~~

Investigate **producer serializer, source envelope, connector, broker value serializer, deserializer, locale, scale, parsing, and raw landing writer**. If the outbox stored 90 but the producer emitted bytes containing 900, the bug may sit in **source-side serialization**; the outbox→landing boundary verdict remains valid, though ownership could move to the producer.

Having a source-signed canonical digest alongside the landing digest allows earlier localization. If only two mutable tables exist or lineage is missing, keep confidence at **SUSPECTED**.

### 9.6. E10: Suspected Unit Scaling Bug in Transform

E10 has landing `amount=100` and output `10000`. Two possibilities:

- Mapping v1 **mandates a USD→USD identity**, yet code multiplied by 100 due to unit confusion → transform defect.
- The contract actually intends **USD→minor units**, output should be named `amount_cents`, retain unit metadata, and consumers understand 10000 cents = 100 USD → valid output under a different contract.

Since the fixture locks output `amount` as USD, E10 is a defect. Production teams must check **field semantics, unit, currency, rounding, `transform_version`, and consumer contracts**.

To confirm the mechanism: re-run transform v1 on the fixed E10 input, log intermediate steps, and compare code/config/feature flags before and after deployment. Fix the bug, generate a new output revision, and reconcile on the same scale.

### 9.7. E11: Wrong Customer Mapping Despite Matching Monetary Totals

E11 has input C11, output C99, and `amount=110` on both sides. Check:

- JOIN cardinality: does one input produce strictly one output?
- Is the join key missing a `source`/`tenant` namespace?
- Does a fallback assign C99 when lookup fails to find C11?
- Were the mapping table snapshot and effective date accurate?
- How was source value C11 canonicalized?
- Does the rule version permit changing `customer_id`?

**Amount reconciliation will not catch E11.** You must compare field-level lineage and customer references.

### 9.8. Five Whys Are Helpful but Cannot Replace Evidence

~~~text
Why output 10000?   -> mapper multiplied amount by 100
Why mapper x100?    -> a USD-to-cents rule existed
Why apply to USD?   -> field name/unit was not clearly versioned
Why missed by tests? -> unit tests only checked positive/format
Why leaked to prod? -> lacked before/after reconciliation gate
~~~

This is an **illustrative hypothesis chain**, not an investigation conclusion. Each "Why" must be backed by **commits/config, test history, rule contracts, and timestamps** before being treated as a confirmed mechanism.

## 10. RCA Reports and Metrics with Explicit Numerators and Denominators

### 10.1. Counting Errors per Level Without Mixing Units

| Metric | Numerator / Denominator | Fixture Expected | Meaning |
|---|---|---|---|
| **SOURCE_CONTRACT_FAILURE_RATE** | Invalid source events / source events | 2/12 = 16.67% | Source quality |
| **EXPECTED_ID_COVERAGE** | Expected IDs in landing / expected IDs | 11/12 = 91.67% | Transmission completeness |
| **DELIVERY_EXTRA_ATTEMPT_RATE** | Extra attempts / all attempts | 1/12 = 8.33% | Retry pressure |
| **DUPLICATED_KEY_RATE** | IDs >1 attempts / distinct received IDs | 1/11 = 9.09% | Redelivered keys |
| **INGEST_PAYLOAD_MISMATCH_RATE** | IDs with changed payload / IDs in source+landing | 1/11 = 9.09% | Ingest integrity |
| **TRANSFORM_PAYLOAD_MISMATCH_RATE** | IDs with changed output / IDs in landing+output | 2/11 = 18.18% | Mapping consistency |
| **TRANSFORM_OUTPUT_COVERAGE** | Accepted IDs with output / accepted IDs | 11/11 = 100% | No additional output drop |
| **STRICT_CLEAN_EVENT_RATE** | Clean candidate IDs / expected IDs | 6/12 = 50% | End-to-end readiness |
| **FAILED_EVENT_RATE** | Failed logical IDs / expected IDs | 6/12 = 50% | Business impact |
| **STAGE_ANOMALY_CASE_COUNT** | Cases at each stage | 2+3+2 = 7 | Incident investigation |
| **CONFIRMED_BOUNDARY_COVERAGE** | Cases with before/after evidence / investigated cases | 7/7 in synthetic fixture | Boundary visibility |
| **UNKNOWN_ATTRIBUTION_RATE** | Cases with unattributed stage / investigated cases | 0/7 in FINAL fixture | Verification debt |

**7 anomaly cases / 12 events is not the failed-event rate.** E08's retry was handled properly, and in reality one event can carry multiple anomalies. Stage cases, logical IDs, and delivery attempts have **different units**.

### 10.2. Separating Confirmed Stage from Confirmed Mechanism

~~~text
event_id=E10
first_bad_stage=TRANSFORM
first_bad_boundary=LANDING-v1 -> CURATED-v1
stage_confidence=CONFIRMED_STAGE
mechanism_hypothesis="USD to cents scaling"
mechanism_confidence=SUSPECTED
root_code_commit=UNVERIFIED
owner=transform-service
publication=BLOCKED
~~~

Never use **`root_cause=TRANSFORM`** alone in place of a full investigation. Attribution metrics must specify whether they measure a **stage boundary** or a **proven root mechanism**.

### 10.3. Single-Batch RCA Report Template

~~~text
INCIDENT_ID: RCA-FIXTURE-001
STATE: Investigating / Remediating
PRODUCT: orders_curated, full-coverage release
RUN: RCA-20261120
AS_OF: 2026-11-20T12:10:00Z
SOURCE SNAPSHOT: OUTBOX-v1, manifest FINAL
LANDING SNAPSHOT: LANDING-v1
TRANSFORM VERSION: identity-mapping-v1
OUTPUT SNAPSHOT: CURATED-v1

SYMPTOMS:
  12 expected IDs; 12 attempts; 11 distinct received
  E03 source customer missing, E04 source amount negative
  E07 missing at landing; E08 delivery redelivered
  E09 amount changed 90->900 source-to-landing
  E10 amount changed 100->10000 in transform
  E11 customer C11->C99 in transform

IMPACT:
  6/12 IDs not safe as clean candidates
  6/12 clean candidates, 340.00 USD diagnostic
  Product publication BLOCKED_MULTI_STAGE

BOUNDARY EVIDENCE:
  Cases SOURCE=2, TRANSPORT=3, TRANSFORM=2
  Source manifest, attempts and transform snapshots
  Per-ID field comparisons and lineage pointers

UNKNOWN MECHANISMS:
  exact E07 loss point
  exact E09 modifier
  E10 scale code and E11 mapping root

ACTIONS:
  source correction and validation
  transport replay with idempotency
  transform reprocess with fixed version
  re-evaluate ID sets, fields, amount bridge, gate
  retain source/landing/output audit revisions
~~~

**A good RCA preserves open unknowns.** Never fabricate a specific mechanism merely to close an incident.

### 10.4. Reporting P/F/UNKNOWN by Stage and by Event

~~~text
SOURCE CONTRACT:
  PASS 10, FAIL 2, UNKNOWN 0        (12 source IDs)
TRANSPORT PRESENCE:
  DELIVERED 11, MISSING 1          (12 expected IDs)
TRANSPORT PAYLOAD INTEGRITY:
  MATCH 10, MISMATCH 1             (11 delivered IDs)
TRANSFORM PAYLOAD INTEGRITY:
  MATCH 9, MISMATCH 2              (11 accepted with output)
END-TO-END EVENT GATE:
  PASS_CANDIDATE 6, FAIL 6, UNKNOWN 0 (12 expected IDs)
~~~

**Do not sum per-stage rates** to obtain an end-to-end failure rate. Populations differ and can overlap. On production data, preserve **UNKNOWN** for any stage lacking evidence.

### 10.5. Monitoring by Version and Finalized Data

Dashboards should slice by **`producer_version`/`source_snapshot`/`schema_version`**, **broker `topic`/`partition`/`offset`, `connector_version`**, **`transform_version`/code commit/config**, **event/sent/received/processed times**, **tenant/region/product**, **`rule_id`/expected denominator**, and **`first_bad_stage`/confidence/owner**.

If E09-like mismatches spike after connector v3, that is a **signal to investigate**, not automatic proof that v3 caused the defect. If E10-like x100 spikes after deployment, inspect unit contracts and transform diffs. Retain both before and after states to avoid spurious correlations.

### 10.6. Impact Across the Six Data Quality Dimensions

| Dimension | Symptom | Stage Evidence |
|---|---|---|
| **Completeness** | E03 missing customer, E07 missing event | Source required rule, manifest vs landing |
| **Validity** | E04 negative amount | Source contract/domain |
| **Accuracy** | E09 90→900; E10 100→10000 | Source truth, before/after fields |
| **Consistency** | E11 C11→C99 | Transform lineage and customer reference |
| **Uniqueness** | E08 two deliveries | Event/delivery grain and effect ledger |
| **Timeliness** | E07 past cutoff, E08 redelivery | Send/receive/ACK, watermark |

One defect can affect multiple dimensions; do not force a defect into a single dimension when data is simultaneously incomplete and invalid.

## 11. Quarantine, Replay, and Safe Publication

### 11.1. Remediating at the Layer Requiring the Fix

| Evidence | Safe Remediation | Mistakes to Avoid |
|---|---|---|
| E03 `customer` NULL at source | Source correction by business key/version | Inventing a default customer |
| E04 negative `amount` | Verify domain/event type; fix source or contract with approval | Applying `ABS(amount)` and marking PASS |
| E07 never arrived at landing | Trace send/ACK/broker/consumer; idempotent replay | Synthesizing a fake E07 in output |
| E08 duplicate delivery | Durable dedupe, verify effect ledger, audit retry | Deleting raw logs or double-adding |
| E09 payload altered in ingest | Quarantine bad landing, verify source digest, replay | Patching output before verifying source |
| E10 transform x100 | Fix mapping/version, recompute from valid input | Dividing output by 100 without verifying units |
| E11 customer mapping | Verify lookup snapshot/key and rerun | Manually overwriting C99 without audit |

Quarantine entries require **raw pointer, stage, reason, snapshot, owner, `opened_at`, `next_retry_at`, and disposition**. An event defective at multiple layers must store **linked violations** rather than collapsing evidence.

### 11.2. Never Replay at the Wrong Layer

If you fix E09 at landing, you must **re-run transformation from the corrected landing**, rather than keeping the stale curated output. If you fix source E04, emit a correction event carrying a valid identity/version and rebuild downstream.

Merely editing E10's output back to 100 patches the current snapshot while leaving transformation broken for the next batch. **Corrective action** fixes already-corrupted data; **preventive action** fixes the underlying mechanism and controls.

### 11.3. Idempotent Replay with Full Lineage

1. Freeze affected IDs and source snapshot/version.
2. Verify authoritative references and transform contract.
3. Generate **`replay_run_id`**, preserving `original_run_id` and owner approval.
4. Check stable logical event keys, version ordering, and the idempotency ledger.
5. Apply corrections/rebuilds in isolated staging.
6. Re-verify **ID sets, duplicate attempts, payload parity, rules, amount bridge, and all violations**.
7. Compare before/after, compute consumer impact, and stamp the published snapshot revision.
8. Perform an **atomic publish/swap** only once the gate passes, retaining audit logs and notifying consumers.

If inbox/dedupe retention has expired, replaying E08 or older events could apply business effects a second time. Never replay directly into live consumers lacking idempotency guarantees; consider an **isolated projection rebuild**.

### 11.4. Finding the Root Cause Does Not Bypass the Publication Gate

Knowing "E10 failed due to scaling" **does not automatically make data safe**. The gate only reaches `PASS` when:

- E03/E04 are corrected to match the contract or reclassified under an approved event type.
- E07 is recovered and the expected ID set is complete.
- E08 is verified to have only one business effect.
- E09 achieves source-to-landing parity.
- E10/E11 transform matches mapping/version and reference rules.
- No material `UNKNOWN` remains; related reference sources are FINAL.
- Output is versioned, replay introduces no new defects, and consumers receive the right snapshot.

**Completing an investigation is not the same as authorizing data publication.**

### 11.5. Audit History and Data Protection

~~~text
incident_id / hypothesis_id / hypothesis_confidence
source_system / producer_version / tenant_id / event_id
source_snapshot_id / source_manifest_id / source_final
transport_attempt_id / topic / partition / offset
landing_snapshot_id / received_at / checksum
accepted_dedupe_key / dedupe_rule_version
transform_run_id / transform_version / code_commit
curated_snapshot_id / published_snapshot_id
expected_field_values / observed_field_values / field_path
first_divergent_stage / all_stage_flags / primary_verdict
reason_codes / evidence_links / owner / escalation_SLA
impact_ID_set / amount_bridge / consumer_impact
quarantine_pointer / correction_event_id / replay_run_id
investigation_as_of / evaluated_at / supersedes_run_id
approval / final_release_gate / incident_status
~~~

In production, `customer_id` may be a sensitive identifier. Do not print payloads containing PII into alerts or CI logs; use role-scoped IDs/hashes/pointers and enforce retention policies.

## 12. Regression and Fault-Injection Test Matrix for RCA

### 12.1. Scenarios That Must Be Detected

| Test | Deliberate Mutation | Expected Evaluation Outcome |
|---|---|---|
| **T01** | Baseline 12 source, 12 attempts, 11 unique landing | Detect missing E07 + duplicate E08 |
| **T02** | E03 source `customer=NULL`, landing/output also NULL | **`FAIL_SOURCE`**, no transform error flagged |
| **T03** | E04 source `amount=-40.00` | **`FAIL_SOURCE`** because contract requires positive |
| **T04** | E07 absent and source/manifest FINAL, past cutoff | **`FAIL_TRANSPORT`** |
| **T05** | E07 absent, before cutoff | **`UNKNOWN_AWAITING_DELIVERY`**, not yet concluded missing |
| **T06** | E08 has two identical attempts, deduped to one | Transport warning, business **`PASS_CANDIDATE`** |
| **T07** | E08 duplicate copy has `amount=800` instead of 80 | **`SAME_ID_PAYLOAD_CONFLICT`**, quarantine |
| **T08** | E09 source=90, landing=900, output=900 | **`FAIL_TRANSPORT`** |
| **T09** | E09 landing fixed to 90 while output remains 900 | **`FAIL_TRANSFORM`**, does not turn PASS |
| **T10** | E09 landing and output both restored to 90 | **`PASS_CANDIDATE`** if other checks pass |
| **T11** | E10 source/landing=100, output=10000 | **`FAIL_TRANSFORM`** |
| **T12** | E10 output restored to 100 | **`PASS_CANDIDATE`** and oracle baseline mismatch |
| **T13** | E11 customer landing C11 / output C99 | **`FAIL_TRANSFORM`** even though total amount is unchanged |
| **T14** | E11 output customer restored to C11 | **`PASS_CANDIDATE`** under identity mapping contract |
| **T15** | E03 source fixed NULL→C03, landing/output still NULL | First bad shifts to **`FAIL_TRANSPORT`** |
| **T16** | E04 source fixed -40→40, landing/output still -40 | First bad shifts to **`FAIL_TRANSPORT`** |
| **T17** | E08 receives 100 extra identical retries | Extra attempts rise; logical effects must stay **1** |
| **T18** | No FINAL source manifest | **`UNKNOWN_SOURCE_MATURITY`** for unproven portion |
| **T19** | Source lacks E07 while FINAL manifest expects E07 | **`FAIL_SOURCE_ID_MISSING`**, do not blame transport |
| **T20** | Landing receives an `event_id` outside manifest | **`UNEXPECTED_LANDING_ID`**, block and investigate |
| **T21** | Transform output drops E12 even though landing has E12 | **`FAIL_TRANSFORM_OUTPUT_MISSING`** |
| **T22** | Transform output adds E99 absent from landing | **`UNEXPECTED_OUTPUT_ID`** |
| **T23** | Accepted input E10=100, transform legitimately outputs `amount_cents=10000` | PASS only if **unit/contract/version** mandates cents |
| **T24** | Output maps E11 to wrong customer while total amount matches | Field-level comparison still **`FAIL_TRANSFORM`** |
| **T25** | Only source and output compared; landing unstored | Cannot confirm stage for E09/E10: **`UNKNOWN_STAGE`** |
| **T26** | Replay E08 after dedupe TTL expires | Requires durable idempotency/rebuild; never auto-PASS |
| **T27** | Source/landing checksums differ due to JSON key order | Compare canonical payload and version before declaring corruption |
| **T28** | E09 output coincidentally returns to 90 despite landing 900 | Flag both transport mutation and transform mutation; **do not deem pipeline clean** |
| **T29** | Transform job runs against a stale snapshot | **`STALE_EVIDENCE`**, do not compare mismatched versions as one run |
| **T30** | Manifest counts 12 rows yet only 11 distinct IDs exist | Gate must catch **ID-set mismatch**, not just `COUNT(*)` |

**A sound test suite must cover insufficient-evidence scenarios**; forcing every defect into SOURCE/TRANSPORT/TRANSFORM when snapshots are missing breeds false certainty.

### 12.2. Mutation Tests Must Prove the Oracle Detects Change

In the SQL from Section 7, mutating E10 output to 100 shifts E10 **from `FAIL_TRANSFORM` to `PASS_CANDIDATE`**, so the baseline expected table must **report a mismatch**. That is not a test bug; on the contrary, **the test successfully detected divergence from the oracle**.

Mutating E09 landing from 900 to 90 without **reprocessing transform** yields:
- Source E09=90;
- Landing E09=90;
- Output E09=900.

The right result is **`FAIL_TRANSFORM`**, not PASS. This proves that **fixing an upstream boundary requires recomputing downstream stages**, rather than patching one table locally and closing the incident.

### 12.3. Controlling Simultaneous Multi-Layer Errors

A real-world record can look like:

~~~text
SOURCE E03 customer=NULL, amount=-40
LANDING E03 customer=NULL, amount=-400
OUTPUT E03 customer=C99, amount=-40000
~~~

A robust RCA inspector must record:

~~~text
SOURCE_REQUIRED_CUSTOMER_MISSING
SOURCE_AMOUNT_NOT_POSITIVE
TRANSPORT_AMOUNT_CHANGED
TRANSFORM_CUSTOMER_CHANGED
TRANSFORM_AMOUNT_CHANGED

primary_first_bad_stage=SOURCE
all_stage_flags=[SOURCE, TRANSPORT, TRANSFORM]
publication=BLOCKED
~~~

If you keep only the primary stage SOURCE and discard downstream stages, a hotfix at the source will expose the transport/transform bugs in the next batch. Always store **multi-label reason results** and linked cases.

### 12.4. Metamorphic Tests: Harmless Changes Leave Verdicts Unchanged

- Reordering **source rows** while preserving the ID set and values → expected stage flags stay unchanged.
- Reordering output rows while keeping `event_id` and payloads → field comparisons stay unchanged.
- Sending another identical E08 delivery with proper dedupe → E08 clean-candidate verdict stays unchanged (only attempt count increases).
- Changing `trace_id` or display labels without altering business payload → canonical content equality stays unchanged.
- Re-running identical inputs/rules/snapshots under a new run ID → DQ outcomes and stage attributions remain identical.
- Changing display timezones while preserving the same UTC `Instant` → verdicts stay unchanged.

Changes that **must alter verdicts**: altering accepted `amount` on E09, output on E10, customer on E11, source-final/cutoff state, or the transform unit contract.

### 12.5. Catching Dropped Records During JOINs

An anti-pattern:

~~~sql
-- Do NOT use this INNER JOIN alone to measure coverage:
SELECT count(*)
FROM dq_accepted_landing AS a
JOIN dq_transform_output AS t
  ON t.event_id = a.event_id;
~~~

If transformation drops E12, the `INNER JOIN` still returns the count of remaining matched rows; it never flags **E12 missing**. Start from expected/accepted IDs and use **`LEFT JOIN`** or anti-joins. Similarly, if transport drops E07, any query anchored on accepted landing will completely overlook E07.

### 12.6. An Unattributable Case Due to Missing Snapshots

Suppose you only have:

~~~text
ledger expected E09 amount=90
curated output E09 amount=900
source outbox raw missing
landing raw missing
transform version unknown
~~~

The only verifiable conclusion is: **end-to-end amount mismatch of 810 USD**. Stage attribution is impossible. The dashboard must log **`UNKNOWN_STAGE / INSUFFICIENT_BOUNDARY_EVIDENCE`** with an owner and request collection of source/landing snapshots, rather than blindly assigning TRANSFORM simply because the final table is wrong.

### 12.7. Releasing a Post-Recovery Revision

An end-to-end test should verify:

1. Baseline gate = `BLOCKED_MULTI_STAGE`.
2. Source E03/E04 are remediated via an approved correction version.
3. E07 arrives in landing after replay without duplicating E08 effects.
4. E09 restores source-to-landing parity backed by signed/audited raw records.
5. Transform re-runs over the accepted IDs, correcting E10/E11.
6. Event completeness = 12/12, zero unexpected/missing IDs, and all required rules PASS.
7. Clean candidate amount **is recomputed from the corrected dataset**, **never defaulting to 340.00** since E04/E09 inputs and the event set changed.
8. A new release snapshot is created with checksum, run ID, owner approval, and atomic commit.
9. The original FAILED run is retained and linked via `supersedes` for consumer traceability.

**The goal of replay is not to force old report totals to match via manual edits.** It must generate a new data version aligned with the source of truth and contract that can be verified independently.

## 13. Practice Exercises

### Exercise 1 — Output Symptom and First Point of Divergence

The output table shows `amount=900` for E09, while the ledger confirms 90. Can you immediately conclude transformation introduced the bug? Which snapshots help pinpoint the stage?

### Exercise 2 — Distinguishing Source Errors from Downstream Errors

E03 has `customer_id` NULL across source, landing, and output. State the first bad stage and explain why the transform JOIN cannot immediately be blamed.

### Exercise 3 — Negative Value That Could Be a Refund

E04 has `amount=-40` at the source. The fixture rule mandates positive amounts. If production has a legitimate negative `REFUND` event, what must be checked before concluding a source defect?

### Exercise 4 — 12 Attempts Yet Only 11 Unique IDs

The source finalized 12 IDs E01–E12. Landing sees 12 attempts, E08 appears twice, and E07 never arrives. Compute distinct received IDs, missing expected IDs, and extra delivery attempts.

### Exercise 5 — Two Different Duplication Rates

With one extra attempt across 12 delivery attempts and one duplicated key across 11 distinct received IDs, compute the extra-attempt rate and duplicated-key rate. Why do the two rates differ?

### Exercise 6 — Redelivery vs. Business Effect

E08 was delivered twice by the broker with identical payloads. Is there enough evidence to conclude two valid orders or two ledger postings occurred? Which tables/evidence are still needed?

### Exercise 7 — Missing vs. Late

E07 exists in the source outbox but has not appeared in landing. When the source manifest is not FINAL and cutoff has not passed, should you record `FAIL_TRANSPORT_MISSING`? What verdict is more accurate?

### Exercise 8 — Source FINAL Without Emission Evidence

The manifest and source outbox hold E07, yet producer send/ACK logs are missing; E07 is absent from landing past cutoff. Which divergence boundary can be confirmed? Can you assert the broker dropped the message?

### Exercise 9 — E09 Across Source/Landing/Output

E09 has source=90, landing=900, output=900. Identify the first bad boundary. Does an 810 difference between output and source suffice to prove the root mechanism is a scaling bug in the parser?

### Exercise 10 — E10 Transform x100

E10 has source=100, landing=100, output=10000. Which stage introduced the discrepancy under the identity contract? If a real contract defined `amount_cents`, how might the conclusion change?

### Exercise 11 — E11 Unchanged Total Amount

E11 has landing customer=C11, output customer=C99, and amount=110 in both. Why does summing `amount` fail to catch the defect? Which checks are required?

### Exercise 12 — Source Amount Sum

Sum the amounts 10, 20, 30, -40, 50, 60, 70, 80, 90, 100, 110, 120. Can the result be called valid revenue?

### Exercise 13 — Total Amount Across Delivery Attempts

Starting from source sum=700, minus missing E07 (70), plus duplicate E08 (80), plus E09 arriving as 900 instead of 90: compute the sum across all attempts. Which grain does this metric belong to?

### Exercise 14 — Sum After Deduplication

E08 has two identical attempts with amount=80. Compute the accepted landing sum given attempt sum=1520 when only one business event for E08 is accepted.

### Exercise 15 — Transform Output Sum

Accepted sum=1440. E10 changes 100→10000, while E11 only changes customer. Compute the output sum and the delta between transform output and accepted input.

### Exercise 16 — Amount of Clean Candidates

The six clean events are E01, E02, E05, E06, E08, E12 with amounts 10, 20, 50, 60, 80, 120. Compute their sum. Can it be published as revenue representing all 12 expected IDs?

### Exercise 17 — 7 Anomalies Yet Only 6 Failed Events

Source has 2 anomalies, transport has 3, transform has 2. Why does the event gate block only 6 IDs? Which anomaly event did not become a failed business event?

### Exercise 18 — Null-Safe Comparison

E03 has `customer` NULL in both source and landing. Should a NULL-safe comparator flag a change? If transform changes NULL to C99, which comparison condition catches it?

### Exercise 19 — Source Fixed Without Downstream Rebuild

You correct E03 `source.customer_id` from NULL to C03, while landing/output stay NULL. What is the new first bad stage? Why is fixing the source alone insufficient for release?

### Exercise 20 — Fixing E09 Landing Without Fixing Output

Change landing E09 back to 90 while leaving output E09=900. What is the new classification and the next recovery step?

### Exercise 21 — Same-ID Different Payload

E08 attempt 7 has amount=80, attempt 8 has amount=800. A consumer picks attempt 7 and drops attempt 8. May it still report PASS and delete raw attempt 8? Outline the right handling.

### Exercise 22 — Missing Intermediate Snapshots

You only have ledger 90 and output 900 for E09; source outbox and raw landing do not exist. Can you pinpoint the exact stage? What confidence level must you report?

### Exercise 23 — First Bad Stage vs. Root Mechanism

E10 has transform input=100, output=10000, under an identity contract. The stage can be confirmed. What further evidence is needed to prove the root cause is x100 scaling code?

### Exercise 24 — When to Use Checksums

A JSON payload has identical business fields, yet producer and consumer serialize keys in different orders. Byte checksums differ. Should you immediately raise a business `PAYLOAD_CORRUPTED` error? What check should run next?

### Exercise 25 — Existing Source Error Plus New Transform Error

An event has `customer` NULL and `amount` -40 at source; landing `amount` -400; output `amount` -40000 and `customer=C99`. What must the primary stage and stage flag list show?

### Exercise 26 — Anti-Join and Missing IDs

Why is a SQL `INNER JOIN` between `accepted_landing` and `transform_output` insufficient to catch E07 lost in transport? From which source must end-to-end completeness measurement begin?

### Exercise 27 — Replay Beyond Deduplication TTL

E08 is replayed after one year when the durable inbox retains only six months. Can you send it straight into the consumer to add effects? Propose a safe alternative.

### Exercise 28 — Metrics with Different Denominators

Compute source contract failure rate, landing expected ID coverage, transport integrity mismatch rate, transform integrity mismatch rate, and strict clean event rate for the fixture. State the denominator of each.

### Exercise 29 — Two Distinct Post-Fix Objectives

Fix E10 code so amounts are not multiplied by 100, and backfill 100 into the current snapshot. How do corrective action and preventive action differ? What tests are required to close the incident?

### Exercise 30 — Designing an RCA Report

Outline an RCA for a pipeline receiving 100,000 events/day where 200 IDs are lost, 500 duplicate attempts occur, 50 payloads are corrupted, and a JOIN assigns wrong `customer_id` to 300 IDs. Detail scope, evidence, metrics, owners, publication gate, and when a mechanism qualifies as confirmed.

### Exercise 31 — Passing Metrics Measured Only on Received Rows

Landing has 11 IDs whose payloads are all well-formed, so a dashboard reports 100% pass. The manifest expects 12 and E07 is missing. Where is the dashboard wrong, and what metrics must be added?

### Exercise 32 — Upstream Error Coincidentally Corrected Downstream

E09 has source=90, landing=900, and transform output reverts to 90 via an accidental clamp/edit rule. Output matches source. Should we conclude there was no defect and skip RCA?

### Exercise 33 — Preserving Audit Sources

An engineer wants to delete transport duplicate attempts to save storage, then compute uniqueness rates from the deduplicated table. What RCA evidence would be lost? How should retention be designed?

### Exercise 34 — Timeliness Rule with Allowed Lateness

Source allowed lateness is 30 minutes. An expected event is absent from landing after 10 minutes while the source is not yet FINAL. At what severity should the alert sit? Past 60 minutes with source FINAL, what extra checks are required before declaring confirmed missing?

### Exercise 35 — Testing Multiple Quality Dimensions

An organization wants to claim its `DATA_QUALITY` pipeline satisfies all six dimensions completely. Why is verifying source→landing→transform parity, counts, and checksums still insufficient? Propose at least one missing group of rules.

### Answers and Guidance

1. **No.** Output 900 vs ledger 90 only proves an **end-to-end mismatch**. You need the source outbox, immutable landing, and transform input/output with matching ID/version to identify the first bad boundary.
2. **SOURCE**, because `customer_id` was already NULL in the authoritative source outbox. Landing and output preserved it unchanged, so there is no evidence transformation deleted the field. The deeper pre-outbox mechanism still requires investigation.
3. Check **`event_type`, business state, `amount` sign rules in the contract, and rule version**. If `REFUND` permits negatives, the positive rule does not apply; do not blame data solely from a minus sign.
4. **11 distinct received IDs**, **1 missing expected ID = E07**, **1 extra delivery attempt = second E08**. Attempt `COUNT(*)` remains 12.
5. Extra-attempt rate **1/12 ≈ 8.33%**; duplicated-key rate **1/11 ≈ 9.09%**. One divides over **delivery attempts**, the other over **distinct logical IDs**.
6. **No.** You need the **business-effect ledger/idempotency inbox** by stable key, effect count, transaction/ACK traces, and payload equality. Two deliveries can result in a single effect.
7. **Do not declare confirmed missing.** Use **`UNKNOWN_AWAITING_DELIVERY`** or PENDING based on cutoff/source maturity, and inspect watermarks and partitions.
8. You can confirm **source outbox present vs landing absent after cutoff**, but cannot pinpoint the exact drop point. **Do not assert the broker lost the message** until producer send/ACK/offset, connector, and consumer logs are checked.
9. First bad boundary is **SOURCE→LANDING**, on the TRANSPORT/INGEST edge. A +810 delta does not prove parser scaling by itself; inspect raw emitted bytes, serializer/connector configs, and replay.
10. **TRANSFORM**, under the USD→USD identity contract. If output is legitimately defined as `amount_cents`, 100→10000 could be valid; check **unit and contract version**.
11. Monetary sum does not change because `customer_id` is a dimension, not a measure. Run **NULL-safe field comparison, referential checks, JOIN key/cardinality verification, and lineage**.
12. **700.00 USD**, purely a diagnostic sum because E04's `amount=-40` violates the contract. Never present it as audited revenue.
13. **700 − 70 + 80 + 810 = 1520.00 USD**, summed over **12 delivery attempts** including one E08 retry; it represents neither logical events nor revenue.
14. **1520 − 80 = 1440.00 USD** across 11 accepted logical IDs after deduplication.
15. **1440 + (10000 − 100) = 11340.00 USD**, up **9900.00** due to E10; E11's customer mapping bug does not alter the sum.
16. **340.00 USD**. Never publish it as revenue for all 12 IDs because 6 IDs failed, requiring a full-coverage gate.
17. There are **7 anomaly cases** yet **6 failed event IDs**, because E08's extra delivery attempt was deduplicated properly so **E08 remains a clean candidate**. Never conflate case count with failed-ID count.
18. **Unchanged** when both are NULL. Use **`IS DISTINCT FROM`** in SQL or **`Objects.equals`** in Java to catch cases where one side is NULL and the other is C99.
19. Once source E03 is fixed to C03 while landing stays NULL, the first divergence moves to **TRANSPORT/INGEST**, since downstream still holds the old copy. You must **replay/correct landing and recompute transform** with lineage, not merely patch the source.
20. **`FAIL_TRANSFORM`**: source=90, landing=90, output=900. You must **reprocess downstream** from the fixed landing; this mutation proves patching one layer is insufficient.
21. **No.** This is a **same-ID conflicting payload**; retain both raw attempts, quarantine, verify producer/event version/correction semantics, and inspect the effect ledger without deleting evidence.
22. **Insufficient evidence to attribute a stage.** Log **`UNKNOWN_STAGE/INSUFFICIENT_BOUNDARY_EVIDENCE`**, report the end-to-end mismatch, and request source/landing snapshots.
23. You need **code diff, config/feature flags, transform version, execution trace, immutable source/landing snapshots, deterministic replay, and unit contracts**. A confirmed stage is not automatically a confirmed scaling mechanism.
24. **Not yet.** Byte checksum differences can stem purely from re-serialization. Run **canonical payload digest / semantic field parity** by schema version while keeping byte-level evidence separate.
25. **Primary first bad stage SOURCE**, yet retain **`SOURCE_REQUIRED_CUSTOMER_MISSING`, `SOURCE_AMOUNT_NOT_POSITIVE`, `TRANSPORT_AMOUNT_CHANGED`, `TRANSFORM_AMOUNT_CHANGED`, `TRANSFORM_CUSTOMER_CHANGED`** and their supporting evidence. Never mask downstream layers.
26. An `INNER JOIN` only sees accepted IDs and never sees E07 if it never arrived. Anchor from an **independent expected ID manifest**, `LEFT JOIN` source, landing, and output, and anti-join for missing IDs at each boundary.
27. **Do not send directly** into a projection exposed to double-effect risk. Use a **long-lived durable idempotency record** or rebuild the projection in isolation from a valid snapshot/epoch, reconcile, and atomically swap.
28. Source failure **2/12 = 16.67%**; landing coverage **11/12 = 91.67%**; transport mismatch **1/11 = 9.09%**; transform mismatch **2/11 = 18.18%**; clean event **6/12 = 50%**. Their denominators are source IDs, expected IDs, paired source/landing IDs, paired landing/output IDs, and expected IDs, respectively.
29. **Corrective:** fix/backfill the corrupted E10 data with an audit trail. **Preventive:** fix the mapper/unit contract, add a 100→100 boundary test, and alert on before/after mismatches. Close the incident only after **evidenced replay passes the gate**.
30. Require an **expected manifest of 100,000 IDs, source-outbox evidence, attempt/offset logs, accepted dedupe ledger, and transform input/output lineage**, separating the 200 missing IDs, 500 extra attempts, 50 corrupted payloads, and 300 mapping errors. Define rates per grain; assign owners, cutoffs, severities, quarantine, replay, and a publication gate. **Confirmed mechanism** requires trace/code/config/counterfactual proof, not just rising error rates.
31. The dashboard computes only over **11 received rows**, ignoring **1 expected ID (E07)**. Add **`expected_id_coverage = 11/12`**, the missing ID set, and a manifest/cutoff gate.
32. **No.** Source-to-landing still suffered a 90→900 divergence; transformation reverting it to 90 could be an **invalid rule or coincidence**. Retain all stage flags; `start == end` does not prove intermediate stages are clean.
33. Deleting attempts destroys evidence of **retry timing, same-ID conflicts, broker offsets, duplicate rate, and crash/replay timelines**. Retain immutable raw/audit logs for replay and compliance windows using compression/archival and access controls, while storing deduplicated records separately for serving.
34. Before cutoff and with source not FINAL → **PENDING / `UNKNOWN_AWAITING_DELIVERY`**, do not declare missing. Past 60 minutes with source FINAL, verify **source emitted, expected manifest, partition/consumer offset, landing snapshot, and allowed lateness** before confirming a missing boundary.
35. Parity, ID counts, and checksums prove data **did not change across a boundary**, not business truth or validity. You also need **required fields, schema/domain/range checks, ledger accuracy, cross-source consistency, business uniqueness/idempotency, event-time freshness/SLAs**, and verification of source/manifest/monitor execution coverage.

## 14. Checklist for Layer-by-Layer Investigation and Remediation

- [ ] Defined **symptom, affected scope, consumer impact, and severity** without guesswork blame.
- [ ] Separated **logical event grain**, delivery-attempt grain, transform-output grain, and business-effect grain.
- [ ] Enforced stable event keys with **`source_system`/`tenant` namespaces** where applicable.
- [ ] Established an **independent expected event ID manifest** and verified source FINAL status.
- [ ] Tracked **event time, send time, receive time, cutoff, watermark, and allowed lateness**.
- [ ] Preserved a **raw authoritative source snapshot** prior to serializer or ingest normalization.
- [ ] Maintained a **transport attempt log** with broker offsets, retry counts, ACKs, and payload traces.
- [ ] Maintained **immutable landing** separate from the accepted first-arrival snapshot.
- [ ] Recorded **transform version, code commit, config hash, and row-level lineage**.
- [ ] Maintained a **published effect ledger / idempotency key** to verify whether retries multiplied business effects.
- [ ] Compared **ID sets**, not just `COUNT(*)`, between stages.
- [ ] Checked **multiplicity** per logical key to detect extra attempts.
- [ ] Distinguished **delivery duplicates** from **duplicate business effects**.
- [ ] Checked **same-ID payload conflicts** rather than assuming all retries are identical.
- [ ] Used **NULL-safe field comparisons** or versioned canonical digests.
- [ ] Avoided confusing **byte checksum mismatches** with business corruption when representations change legitimately.
- [ ] Checked **source domain and required fields** before blaming downstream steps.
- [ ] Evaluated source→landing and landing→transform **independently**.
- [ ] Avoided blaming transform for altering a field already wrong in accepted input.
- [ ] Avoided flagging missing transform output for events that **never reached landing**.
- [ ] Recorded both **first bad boundary and all-stage flags**, not merely the primary reason.
- [ ] Applied **`CONFIRMED_STAGE`, `SUSPECTED_STAGE`, `UNKNOWN_STAGE`** tiers strictly from evidence.
- [ ] Separated **confirmed stage** from **confirmed mechanism/root owner**.
- [ ] Retained **UNKNOWN** when source or reference data is not yet FINAL rather than fabricating a cause.
- [ ] Assessed data quality across **completeness, validity, accuracy, consistency, uniqueness, timeliness**.
- [ ] Avoided substituting monetary totals for `customer_id`, reference, and row-level identity checks.
- [ ] Distinguished **diagnostic sums** from published business revenue.
- [ ] Specified **numerator/denominator, stage, grain, rule version, and source scope** for every metric.
- [ ] Avoided blindly summing **stage case counts** into distinct failed events when multi-stage overlap exists.
- [ ] Stored **source defects, transport anomalies, and transform defects** in an evidence-backed incident table.
- [ ] Documented **owner, severity, SLA, hypotheses, unknowns, and root-cause timeline**.
- [ ] Enforced **quarantine, raw pointers, retention, access controls, and immutable audit logs**.
- [ ] Avoided **`ABS`/`COALESCE`/defaults** that mask invalid source values prior to profiling.
- [ ] Ensured retries/replays have **durable idempotency, ordering, correction versions**, and post-TTL testing.
- [ ] Fixed errors at the **correct stage** and recomputed downstream stages.
- [ ] Maintained a **per-ID before/after regression oracle**, not merely aggregate counts.
- [ ] Included mutation tests proving **first bad stage shifts when one layer is fixed**.
- [ ] Verified **source manifest completeness, transport payload integrity, transform parity, and business accuracy**.
- [ ] Enforced a **reconciliation gate** blocking batch publication whenever material FAIL or UNKNOWN remains.
- [ ] Issued corrections/backfills as **lineage-tracked revisions** without overwriting incident history.
- [ ] Performed **atomic publish/swap, consumer impact reconciliation, and sign-off** prior to release.
- [ ] Never published **clean candidates** as a complete final product while expected IDs remain blocked.
- [ ] Closed incidents only once **both the mechanism is fixed and corrected data is re-verified**.

**Conclusion:** To **distinguish source errors, transmission/ingestion errors, and transformation errors**, build an **auditable chain of evidence** spanning the source manifest/outbox, every delivery attempt, accepted landing, transform output, and published business effects. Matching row counts do not rule out drops and duplicates; matching amount totals do not guarantee valid customer mappings; a redelivered event does not imply double business posting; and wrong output alone does not prove transformation caused the bug. By combining **ID-set checks, null-safe field comparisons, source/transform contracts, cutoffs, and P/F/UNKNOWN verdicts** with SQL/Java verification, stage-level monitoring, and idempotent replay, the **DATA_QUALITY** team can attribute causes rigorously, remediate at the right boundary, prevent regressions, and publish only verified data.
