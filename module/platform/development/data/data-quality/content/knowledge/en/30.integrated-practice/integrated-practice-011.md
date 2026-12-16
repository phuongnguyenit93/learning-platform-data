# Incident Simulation, Root-Cause Investigation, and Remediation Verification

One morning, the payment system's quality monitoring board fires multiple alerts simultaneously: the missing customer ID rate spikes, several amounts fail numeric conversion, multiple duplicate deliveries appear, one closed partition is missing events, another partition has not closed, and several reference checks time out. Operators must never jump straight to concluding that **all alerts share the same root cause**, nor make them disappear by loosening thresholds or dropping defective rows.

The lesson **"Incident Simulation, Root-Cause Investigation, and Remediation Verification"** belongs to the **Integrated Practice** chapter of the **DATA_QUALITY** module. It walks through a tabletop drill from **detection → scope definition → severity classification → downstream protection → evidence collection → falsifiable root-cause hypothesis testing → approved remediation → replay/re-evaluation → reconciliation → recovery verification → closure and prevention**. The workflow combines **data profiling**, all six data quality dimensions (**completeness, validity, accuracy, consistency, uniqueness, timeliness**), referential integrity, pipeline readiness state, PostgreSQL SQL, and Java 17.

> **Guiding principle of this lesson:** An incident is not over when the dashboard stops glowing red. An incident is considered recovered only when **the source is complete and at the right version, mandatory rules have evaluated, discrepancies are resolved or explicitly accepted under control, replay creates zero new side effects, downstream consumers are reconciled, and closure evidence exists**.

All events, amounts, customer IDs, timestamps, owner groups, and thresholds here are **synthetic fixtures**. There is no sensitive data or real transaction. SQL scripts create temporary tables only within a test session; Java is a standalone JDK 17 sample. Do not execute changes in production or assume code has been compiled or tested during the STEP 4 writing phase; domain Content QA belongs to a later step.

## 1. Objectives and Deliverables

After this lesson, learners can:

1. Distinguish **metric breach, finding, alert occurrence, incident, confirmed cause, remediation, and recovery evidence**.
2. Scope checks by **source snapshot, partition, manifest, tenant, logical key, policy version, and business day**.
3. Separate **confirmed missing records** on a CLOSED source from **provisional gaps** on an OPEN source.
4. Distinguish **field NULL, invalid numeric representation, Customer orphan, duplicate delivery, late event, and CHECK_TIMEOUT** without collapsing them into a single defect bucket.
5. Measure ratios with explicit **numerator, denominator, eligibility, and evaluation coverage**; never classify UNKNOWN as PASS or FAIL.
6. Recognize and handle **overlap** across multiple findings on one logical event.
7. Set severity and consumer gates by **actual business risk**, not merely error percentages.
8. Preserve **raw evidence, checkpoints, source lineage, query builds, reference health, and audit trails** throughout investigation.
9. Use **timelines, segmentation, falsifiable hypotheses, differential comparisons, and counter-evidence** to prove root causes.
10. Distinguish **mapper regressions**, **checkpoint-induced missing sources**, **idempotent transport retries**, and **validator infrastructure failures**.
11. Design safe **containment, restore, replay, source correction, re-evaluation, downstream reconciliation, and rollback** plans.
12. Write PostgreSQL to build synthetic fixtures, compute before/after metrics, check duplicates and references, and verify denominators.
13. Use Java 17 to generate the same fixtures, check logical-vs-physical grain, and verify recovery outcomes.
14. Build **golden tests**, acceptance criteria matrices, recurrence alerts, and post-incident preventive improvements.
15. Work through a second variant independently, solve 50 drill questions, and compare against verified solutions.

**Learning deliverables:** triage report, findings/evaluation-state matrix, incident timeline, root-cause evidence log, approved remediation plan, **before/after** reconciliation table with source versions, acceptance report, and recurrence-prevention backlog.

## 2. Incident Vocabulary: Never Conflate Signals with Facts

| Concept | What It Tells You | What It Does Not Automatically Tell You |
|---|---|---|
| **Metric result** | Measured value on a population/snapshot | Does not point to root cause |
| **Rule finding** | One subject violating a predicate with evidence | Not always a single broken entity |
| **Alert candidate** | Metric crossed a threshold at a checkpoint | Has not necessarily passed persistence/escalation |
| **Alert occurrence** | Alert firing at a specific checkpoint/generation | Not necessarily a brand-new incident |
| **Incident** | Tracked work item with owner, impact, containment, lifecycle | Does not inherently carry a verified cause |
| **Hypothesis** | Testable explanation | Not yet a conclusion |
| **Verified root cause** | Cause isolated by evidence + reproduction | Does not prove all alerts share the same cause |
| **Repair** | Approved fix to source, code, or policy | Does not automatically prove downstream recovered |
| **Recovery evidence** | Before/after check comparison, complete source, consumer reconciled | Does not erase incident history |
| **Prevention** | Tests, contracts, monitors, and anti-recurrence processes | Never replaced by a promise to "watch closer" |

A `CUSTOMER_REF_NOT_FOUND` alert could stem from a genuinely absent Customer, a blank child ID, a wrong namespace, an unclosed MDM snapshot, a wrong tenant filter in the query, or a validator timeout. **Runbooks must branch differently** for each case.

### 2.1. Three Parallel State Axes

**Data rule outcome:** `PASS / FAIL / UNKNOWN / NOT_EVALUATED / NOT_APPLICABLE`. **Check execution:** `COMPLETED / TIMEOUT / CANCELLED / RESOURCE_EXHAUSTED`. **Incident/publication:** `OPEN / ACKED / MITIGATING / MONITORING / RESOLVED` and `HOLD / QUARANTINED / PROVISIONAL / FINAL`.

For example: on a payment with a blank Customer ID, the required-field rule is `FAIL` while the Customer-reference rule is `NOT_EVALUATED_DEPENDENCY`; if another payment's lookup timed out, its reference rule is `UNKNOWN/CHECK_TIMEOUT`. Neither should be called "Customer does not exist."

### 2.2. Grain of an Investigation

| Grain | Illustrative Key | Meaning |
|---|---|---|
| Physical delivery | `(snapshot,delivery_id)` | Single received message; retries can duplicate |
| Logical payment event | `(tenant,event_id,source_version)` | Business event at a given version |
| Rule evaluation | `(run,event_id,rule_id,policy_version,generation)` | Single verdict of one rule |
| Finding | `(event_id,rule_id,reason_code,source_version)` | Single failure reason; one event can yield multiple findings |
| Impacted event | distinct `event_id` in FAIL set | Counts events, not findings |
| Source manifest | `(source,tenant,partition,snapshot)` | Source universe and CLOSE readiness |
| Incident correlation | `(alert_family,asset,scope,window,policy)` | Multiple alert occurrences possibly grouped into one incident |
| Correction | `(source_key,old_version,new_version,approval)` | Before/after provenance |
| Publication | `(run,source_snapshot,reference_snapshot,policy,generation)` | Output received by consumers |

**The same `event_id` delivered twice** counts as 2 physical deliveries yet 1 logical event. **The same logical event violating two rules** counts as 2 findings yet 1 affected event. Never mix grains between the numerator and denominator of a rate.

## 3. Drill Context and Four Evidence Layers

The simulated `PAYMENT_EVENTS` system for tenant `T1` has three partitions **A, B, C**, each expected per source manifest to contain **100 logical event IDs**: `A001–A100`, `B001–B100`, and `C001–C100`. Every event belongs to **2026-12-09 in Asia/Ho_Chi_Minh timezone**. When clean, all events in the fixture carry source Payment status `SUCCESS` and `amount_text="1000"` VND.

**Reference Customer** contains 100 IDs `C001–C100` confirmed by the publisher in snapshot `CUST-MASTER-CLOSED-01`. Customer IDs in Payment are tenant-scoped join keys, not PII. **`SUCCESS` is a self-reported source signal** and does not prove bank settlement.

Four distinct evidence layers exist:

1. **Source publisher manifest:** expected logical keys, partition state, source close deadline, version, and completeness proof.
2. **Raw delivery ledger:** delivery IDs, source event IDs, raw fields, arrival/event-time, payload hash, producer version.
3. **DQ rule/evaluation ledger:** rule ID, planned/check states, evidence, source/ref snapshots, and timestamps.
4. **Downstream/business ledger:** publication/consumer ACKs, idempotent side-effect keys, and independent settlement authority if applicable.

Any single layer alone is usually **insufficient** to certify full-system recovery.

### 3.1. Fixed Timeline

| Timestamp (GMT+7) | Assumption / Signal |
|---|---|
| **09/12 07:50** | Rollout of mapper `transform-v2` begins on partition B; this is an initial **root-cause hypothesis** |
| **09/12 08:00** | Nominal event-time of all 300 logical payment events in the example |
| **09/12 08:05** | Most events arrive at ingest, 5-minute latency |
| **09/12 08:30** | B31–B35 arrive late, 30-minute latency |
| **10/12 09:20** | Source-close deadline for all partitions |
| **10/12 09:25** | Checkpoint `CP-0925` detects anomaly signals |
| **10/12 09:28** | On-call ACKs; no verified root causes yet |
| **10/12 09:33** | Safety gate applied to the full-scope report per synthetic policy |
| **10/12 10:15** | Owner teams approve remediation/replay after verifying evidence |
| **10/12 10:35** | Simulated `SNAP-RECOVERED` re-evaluated |
| **10/12 10:45** | Consumers ACK hypothetical correction output |
| **10/12 11:15** | Incident eligible to close in illustration once stability criteria pass |

Never treat rollout time as confirmed incident-start time merely because timestamps sit close together. Compare source partitions, concrete records, and build/version tags before concluding.

## 4. The BEFORE Dataset: One Checkpoint, Multiple Distinct Causes

At `CP-0925`, the manifest reports:

| Partition | Expected Logical Events | Observed Logical Events | Source State | Count Gap | Interpretation |
|---|---:|---:|---|---:|---|
| **A** | 100 | 100 | CLOSED | 0 | No count gap; still needs key-set proof |
| **B** | 100 | **96** | CLOSED | **4** | Confirmed count gap in closed snapshot |
| **C** | 100 | **90** | **OPEN past deadline** | **10** | Pending gap, not yet final missing |
| **Total** | **300** | **286** | **2 CLOSED, 1 OPEN** | **14 apparent** | Only **4** have closed-source evidence |

- **A+B CLOSED:** expected=200, observed logical=196, count gap=4.
- **C OPEN:** 90/100 observed, **10 pending**; do not auto-label ten `MISSING_FINAL`.
- Source-wide there are 286 observed logical events yet **292 physical delivery rows** because B71–B76 were each redelivered once (6 extra rows).
- Using `COUNT(*)` on raw deliveries instead of logical events makes dashboards report **292/300** (gap 8 instead of apparent gap 14)—a **grain-mixing error**.
- Within the closed cohort, `raw physical=202` vs `logical=196`; never treat 202 as the true event count.

### 4.1. Planted Anomalies Across the 196 Observed Events in CLOSED Partitions

| Rule / Failure Mode | Affected IDs | Count | Semantics |
|---|---|---:|---|
| **Customer ID blank** | B001–B012 | **12** | Completeness FAIL |
| **Invalid integer text** | B009–B016 | **8** | Validity/conversion FAIL |
| **Physical Customer orphan** | B021–B023 hold `C999` | **3** | Referential FAIL when master is CLOSED |
| **Receive latency >10 min** | B031–B035 | **5** | Timeliness FAIL |
| **Extra identical deliveries** | B071–B076 | **6** | Uniqueness / transport retry issue |
| **Reference check TIMEOUT** | B081–B085 | **5 checks** | CHECK_EXECUTION, not data FAIL |
| **CLOSED source record gap** | B097–B100 absent | **4 IDs** | Completeness FAIL at source-key grain |
| **OPEN-source pending** | C091–C100 unarrived | **10 IDs** | Source readiness UNKNOWN |

**B009–B012 belong to both** blank Customer ID and invalid integer text. Thus **12 and 8** must not sum to 20 affected events; their union contains **12+8−4=16 IDs**.

Blank/invalid, orphan, late, and duplicate-delivery groups are disjoint aside from those 4 overlapping IDs. Hence there are **24 unique observed logical IDs with confirmed field/reference/timeliness FAIL**:

\[
12+8-4+3+5=\boxed{24}.
\]

Adding the **6 IDs affected by duplicate physical deliveries**, the union of affected observed identities across all **five failure groups** is **30**, not `12+8+3+5+6=34`. The five CHECK_TIMEOUT IDs are not confirmed data FAILs. The four missing B keys are **absent from the observed cohort**, and the 10 pending C IDs are excluded from confirmed failures.

### 4.2. Illustrative Raw Samples

| ID | Raw Customer | Raw Amount | Received At | Delivery Attempts | Verdict |
|---|---|---|---|---:|---|
| A001 | C001 | 1000 | 08:05 | 1 | Local checks in model PASS |
| B004 | **NULL** | 1000 | 08:05 | 1 | Customer required FAIL |
| B010 | **NULL** | **1O00** (letter O) | 08:05 | 1 | Two field findings on one event |
| B014 | C014 | **1O00** | 08:05 | 1 | Integer lexical FAIL, not auto-classified as business amount FAIL |
| B022 | **C999** | 1000 | 08:05 | 1 | Reference orphan against CLOSED master |
| B032 | C032 | 1000 | **08:30** | 1 | Timeliness FAIL, not auto-classified as amount FAIL |
| B073 | C073 | 1000 | 08:05 | **2** | Transport duplicate, single logical payment |
| B083 | C083 | 1000 | 08:05 | 1 | Reference check TIMEOUT/UNKNOWN |
| B098 | Unarrived | Unarrived | — | 0 | Confirmed missing under CLOSED B |
| C095 | Unarrived | Unarrived | — | 0 | Pending since C is OPEN |

`1O00` contains uppercase letter O, not digit 0. A parser configured for ASCII integer strings `-?[0-9]+` rejects it. Never guess O→0 to silence errors without source authority.

## 5. Evaluation Ledger: Never Turn Timeouts into Nonexistent Customers

Rule `CUSTOMER_REFERENCE` can only be scored when Customer ID is nonblank and the reference snapshot is CLOSED. Across the 196 observed events in the two CLOSED partitions:

| Rule State | Event Count | Interpretation |
|---|---:|---|
| **PASS** | **176** | Nonblank key, lookup completed, exactly one parent |
| **FAIL_ORPHAN** | **3** | B021–B023, key C999 absent from CLOSED master |
| **CHECK_TIMEOUT / UNKNOWN** | **5** | B081–B085, lookup did not finish |
| **NOT_EVALUATED_DEPENDENCY** | **12** | B001–B012 lack a Customer ID to look up |
| **Total** | **196** | Conservation across the closed observed cohort |

There are **184 events with nonblank Customer IDs** (`196−12`), of which **179 checks completed** (`176 PASS+3 FAIL`) and **5 timed out**:

\[
\mathrm{ReferenceEvaluationCoverage}
=\frac{179}{184}\approx\boxed{97.28\%}.
\]

\[
\mathrm{ReferencePassGivenCompleted}
=\frac{176}{179}\approx\boxed{98.32\%}.
\]

Across all **196 closed observed events**, only **176 proven reference PASSes** exist (`176/196≈89.80%`). Never advertise `98.32%` as the pass rate across all events; the **12 prerequisite gaps and 5 UNKNOWNs** must stay visible.

### 5.1. Separating Four Distinct Candidate Root-Cause Families

| Symptom | Testable Hypothesis | Right Owner Team |
|---|---|---|
| Blank Customer + malformed amount in B | Mapper/serializer release corrupted two fields | Producer/transform owner |
| B097–B100 missing despite B CLOSED | CDC offset, ingestion checkpoint, or publisher close bug | Source + ingestion owner |
| B071–B076 extra delivery attempts | Lost ACK, at-least-once retry | Transport/idempotency owner |
| B081–B085 lookup TIMEOUT | Connection pool/DB/reference lookup overload | DQ runner/DBA |
| C091–C100 pending, C OPEN | Producer backlog or unfinished source | Source readiness owner |
| B031–B035 late | Queue buffering lag or producer clock skew | Event-time/transport owner |

**These rows are triage hypotheses**, not proven conclusions. If the same release degraded multiple metrics, correlate them once evidence proves it; otherwise keep incidents/actions separate instead of grouping arbitrarily.

## 6. Measuring Quality at the First Checkpoint

### 6.1. Rates Over the CLOSED Observed Cohort

\[
\mathrm{MissingCustomerId}
=\frac{12}{196}\times100
=\boxed{6.12\%}.
\]

\[
\mathrm{InvalidAmountText}
=\frac{8}{196}\times100
=\boxed{4.08\%}.
\]

\[
\mathrm{LateArrival}
=\frac{5}{196}\times100
=\boxed{2.55\%}.
\]

\[
\mathrm{ClosedCountGap}
=\frac{4}{200}\times100
=\boxed{2.00\%}.
\]

\[
\mathrm{ExtraPhysicalDeliveryRate}
=\frac{6}{286}\times100
\approx\boxed{2.10\%}
\]

The last formula measures **extra delivery attempts per source-wide observed logical event** in the fixture—not the rate of double-charged transactions. If measuring relative to physical deliveries (`6/292≈2.05%`), rename the metric to reflect its grain.

### 6.2. Illustrative Alert Thresholds

| Alert Rule | Actual Candidate | Example Trigger Policy | Correct Classification |
|---|---:|---|---|
| `CUSTOMER_ID_MISSING` | 12/196=6.12% | >1% on CLOSED | DATA_BREACH |
| `AMOUNT_LEXICAL_INVALID` | 8/196=4.08% | >1% on CLOSED | DATA_BREACH |
| `CUSTOMER_REF_ORPHAN` | 3/179=1.68% completed checks | >0% on completed | DATA_BREACH + coverage note |
| `RECEIVE_LATE` | 5/196=2.55% | >1% on CLOSED | DATA_BREACH |
| `DELIVERY_DUPLICATE` | 6 extra attempts | >0 extra | TRANSPORT/IDEMPOTENCY |
| `CLOSED_SOURCE_GAP` | 4/200=2% | >0% | SOURCE_COMPLETENESS |
| `CUSTOMER_REF_CHECK_TIMEOUT` | 5 incomplete checks | >0 | CHECK_EXECUTION/UNKNOWN |
| `SOURCE_C_NOT_CLOSED` | OPEN past 09:20 | Immediate readiness | SOURCE_READINESS |

These form **8 alert candidates** under an illustrative immediate-trigger policy prior to suppression/persistence, and do not automatically mean **8 separate incidents**. Never emit **10 missing-final alerts** for C091–C100: partition C is OPEN, so their true status is **pending**.

### 6.3. Baselines and Shifting Denominators

When comparing before/after checkpoints, verify that the **baseline population** shares the same tenant, partition readiness, schema/rule version, and business window. A metric dropping from `12/196` to `0/300` is trustworthy only if (a) the new source is complete, (b) rules were not relaxed, (c) the 12 affected IDs were verified repaired, and (d) no events vanished from the denominator via bad filtering.

## 7. Severity and Containment Choices

A rule with a tiny failure rate can still be critical if the data drives financial postings or irreversible risk decisions. In this drill, **no real financial action is taken**; the gates below illustrate contract-aligned protection decisions.

| Risk | Illustrative Containment Action | Authority & Boundaries |
|---|---|---|
| Full-day report requires all 300 events yet C is OPEN and B misses 4 | **HOLD FINAL** full-scope; optional PROVISIONAL A/B with gap disclosure | Data product/business owner |
| B001–B012 missing required identity | QUARANTINE affected events for identity-critical consumers | Owner defines scope; never invent default Customers |
| B009–B016 unparseable amount | HOLD monetary side effects on affected logical IDs | Never auto-convert `1O00` to `1000` |
| B021–B023 Customer orphan | HOLD where verified Customer is required | Conclude orphan only when MDM authority is CLOSED |
| B071–B076 duplicated delivery | Enforce idempotency guard, reconcile side effects | Never delete raw attempts |
| B081–B085 reference TIMEOUT | UNKNOWN/HOLD critical reference decisions | Bounded retry; never treat timeout as orphan |
| B031–B035 genuine late arrivals | Alert SLA, review consumer window | Never rewrite `event_at` to look on-time |
| C OPEN past deadline | SOURCE_READINESS incident | Never flip `CLOSED=true` manually |

### 7.1. Why One "Fix Everything" Button Cannot Exist

- **Corrupt data:** needs source authority and correction.
- **Missing source records:** needs restore/replay of expected keys plus close verification.
- **Transport retries:** needs deduplication and idempotent side effects, not editing business amounts.
- **Checker timeout:** needs restored checker/reference capacity and re-execution, not altering inputs.
- **Historical lateness:** already happened and will not vanish on rerun; needs incident insight and monitoring of subsequent cohorts.
- **Stale publication:** needs versioned republication and consumer ACKs, not editing raw data.

### 7.2. Sample Triage Bulletin

> At checkpoint 10/12/2026 09:25 (+07), `PAYMENT_EVENTS/T1` has 2/3 partitions CLOSED with 196/200 logical events; confirmed **4 count-gap** on partition B. Partition C remains OPEN with 90/100 observed, so **10 are pending** (not classified missing-final). Within the 196 observed CLOSED events: 12 lack Customer IDs, 8 have invalid amount text (4 events overlap), 3 are Customer orphans, 5 arrived late; there are 6 extra physical deliveries and 5 Customer-reference check timeouts. Evidence is insufficient for full-scope FINAL publication. Source, transform, idempotency, and DQ runner teams are investigating independently; fixes will be reconciled via pinned source/ref snapshots and consumer ACKs.

A strong bulletin **states what is known, what is unknown, active protections, and owners**—without blaming a release as root cause before proof.

## 8. Gathering Evidence Before Remediating

**Never overwrite raw snapshot `SNAP-INITIAL`.** To compare before/after, sources must preserve exact raw payloads and delivery-level identifiers.

| Evidence Item | Minimum Contents |
|---|---|
| Source manifest | Tenant, partition, expected key IDs, close state/deadline, published version |
| Raw deliveries | Delivery ID, event ID/version, payload hash, raw fields, ingress offset, attempt number |
| Producer/transform | Deployment ID, image/build SHA, schema registry version, mapping config, feature flags |
| Data quality rules | Rule ID/version, predicate, applicability, expected population, denominator |
| Reference master | Customer keys, authority snapshot, CLOSED status, valid-time, lookup health |
| Checker execution | Run/attempt IDs, planned/completed/timeouts, DB/query ID, resource telemetry |
| CDC/transport | Topic/partition/offset, producer outbox IDs, checkpoints, retries, ACK status |
| Consumer | Publication ID, business action/idempotency key, consumer ACK, rollback/restate status |
| Incident | First seen, hypothesis log, severity, action/approvals, reason, next owner |

**Security note:** Log technical IDs, counts, hashes, and authorized evidence refs. Never put real account numbers, customer names, secret tokens, or raw PII into alerts, chats, or stack traces. Use access-controlled, encrypted, retention-governed storage when raw sensitive artifacts must be preserved.

### 8.1. Never Substitute Normalized Values for Raw Evidence

If a parser converts `"1O00"` to `1000` before storing raw data, no trace remains to distinguish source corruption from silent checker patching. Normalized values are strictly derived artifacts backed by policy/evidence and **must never overwrite immutable raw payloads**.

### 8.2. Causal Proof Differs from Temporal Correlation

A deployment at 07:50 followed by an alert at 09:25 the next morning is a correlation worth checking, not proof. Proof requires feeding **identical raw inputs** through old vs new transforms to demonstrate differing outputs and explain why; a dashboard spike alone is not proof. Likewise, 6 retries can come from dropped consumer ACKs rather than the producer creating duplicate transactions.

## 9. Root-Cause Investigation Workflow: Hypothesis → Test → Conclusion

### 9.1. Separating "Where Symptoms Appear" from "Where Cause Lives"

Before jumping into a debugger, build an **incident hypothesis table**:

| ID | Symptom | Hypothesis | Falsifiable Test | Confirming Evidence |
|---|---|---|---|---|
| H1 | B001–B012 blank Customer | Mapper `transform-v2` drops field on a subset | Replay **same raw input** through v1 vs v2; compare outputs | Producer raw has C001–C012, v2 outputs NULL, v1 intact |
| H2 | B009–B016 `1O00` | Serializer template introduced letter `O` | Compare upstream raw vs transform output, trace code path | Upstream `1000`, v2 outputs `1O00` on exact IDs |
| H3 | B097–B100 missing on CLOSED B | Consumer offset committed before durable sink write | Compare producer manifest/IDs, offsets, sink ACKs, tx logs | Publisher has B097–B100, sink lacks them, checkpoint mismatch |
| H4 | C091–C100 unarrived | C producer backlog / source unclosed | Check publisher/shard watermarks and close status | Missing source close evidence; records pending |
| H5 | B071–B076 delivered twice | Transport retry after lost ACK | Compare payment ID/version/payload hash, attempt IDs, idempotency | Two identical deliveries; exactly one accepted business effect/key |
| H6 | B081–B085 reference TIMEOUT | Pool exhaustion / overly short lookup deadline | Trace queries, pool saturation, retry on pinned snapshots | 5 requests deadline-exceeded; Customers exist in master |
| H7 | B031–B035 late arrival | Queue buffering / producer retry delay | Compare `event_at`, `produced_at`, offsets, `received_at` | Genuine 30-min delay; clocks and offsets verified reliable |

**H1 and H2 may stem from the same release** yet represent **two distinct mapping defect paths**; H3–H7 are not explained by H1. In the report, preserve `confirmed_cause_id` per cluster after verification rather than forcing one artificial root cause to simplify the postmortem.

### 9.2. Principles of Hypothesis Testing

1. **Pin the scope:** same tenant T1, shard B, source snapshot, input source version, and deployment build.
2. **Use control groups:** defective B001–B016 alongside clean A001–A016 and normal B017–B020, avoiding confirmation bias.
3. **Compare identical raw bytes through both transform versions**, holding input hashes constant.
4. **Reconcile expected keys against sink keys** via `NOT EXISTS` on the authoritative manifest, not just count gaps.
5. **Separate transport attempts from logical IDs** via source key + version and payload hashes.
6. **Verify reference service health** independently of the 3 genuine orphans.
7. **Predict post-fix outcomes upfront:** B1–12 nonblank; B9–16 parseable; B97–100 present; B81–85 lookups finish; C closes cleanly.
8. **Compare post-fix** on a new source snapshot without loosening rule thresholds.
9. **Check for regressions:** keep shards A and C fixed to verify fixes did not break healthy data.
10. **Archive falsified hypotheses** with evidence so later reviews do not repeat dead-end investigations.

### 9.3. Bounded "5 Whys" Example

Suppose H3 is confirmed by traces:

1. **Why are B097–B100 missing?** Sink lacks those four IDs even though publisher CLOSED has them.
2. **Why does the sink lack them?** A batch flush failed, yet the consumer offset still advanced.
3. **Why did the offset advance?** Transport checkpoint commit and durable sink write were outside a shared atomic/recovery boundary.
4. **Why wasn't this caught immediately?** Controls checked only physical delivery counts rather than exact expected key-sets at source CLOSE.
5. **Why was the control weak?** Expected manifest ownership and DQ sink coverage lacked a shared release gate.

The third why pinpoints an **idempotency/transaction boundary defect**, while the fourth and fifth pinpoint **detection and prevention gaps**. Saying "operator error" is never a useful RCA. Never claim these as live production facts unless traces and reproduction confirm them.

### 9.4. Branching Root-Cause Verification Map

~~~mermaid
flowchart TD
 A["8 alert candidates at CP-0925"] --> B["Data/contract family"]
 A --> C["Completeness & readiness"]
 A --> D["Transport/idempotency"]
 A --> E["Checker execution"]
 B --> F["H1/H2 transform version tests"]
 B --> G["H7 event-time/ingest trace"]
 C --> H["H3 B closed key diff"]
 C --> I["H4 C publisher state"]
 D --> J["H5 delivery ID/hash comparison"]
 E --> K["H6 ref lookup deadlines"]
 F --> L["Approved source/transform correction"]
 H --> M["Bounded backfill of four keys"]
 I --> N["Publisher closes C after ten keys"]
 J --> O["Idempotent sink & effect reconciliation"]
 K --> P["Retry missing reference checks"]
 L --> Q["Versioned full re-evaluation"]
 M --> Q
 N --> Q
 O --> Q
 P --> Q
 Q --> R["Consumer ACK + stability evidence"]
~~~

## 10. Different Root Causes Require Different Remediations

| Cluster | Hypothetical Fix Once Proven | Historical Error State |
|---|---|---|
| H1 Customer mapping | Revert/fix mapper, restore B001–B012 from raw producer authority | Original 12 blank findings stay in history |
| H2 Amount representation | Fix serializer template, producer-approved correction for B009–B016 | Original 8 invalid findings stay in history |
| H3 B source gap | Replay B097–B100 through idempotent sink, reconcile expected keys | Four old missing keys marked resolved in new generation |
| H4 C OPEN | Publisher emits C091–C100 and marks CLOSED/EXHAUSTIVE | 10 pending → evaluated; **never label as 10 data FAILs in old snapshot** |
| H5 Retries | Verify identical B071–B076 attempts and single downstream effect | 6 physical retries remain in raw history without adding logical events |
| H6 TIMEOUT | Restore capacity/circuit breaker, bounded retry B081–B085 | 5 old UNKNOWN checks → new completed evaluations |
| H7 Real late arrivals | Fix queue/lag root cause, verify SLA on new canary windows | **5 historical late events stay late**; never rewrite event times |

To verify recovery, keep **defects resolved in the corrected snapshot**, **immutable historical evidence**, and **monitoring across subsequent periods** distinct. A system that hits "0 errors" after a fix by wiping late or duplicate history has destroyed its audit trail.

### 10.1. Recovery Sequence

1. **Freeze/pin** raw, source, and reference snapshots without overwriting.
2. **Contain** critical consumers and verify idempotent side effects prior to replay.
3. **Recover publisher/ingestion** so expected keys arrive and sources reach CLOSED.
4. **Fix transforms and source data** with formal approvals—never auto-patch invalid amounts.
5. **Restore checker capacity** and re-run TIMEOUT cases.
6. **Re-evaluate the entire affected cohort** on the pinned source snapshot and policy, not merely "previously failed rows."
7. **Reconcile** source→sink→consumer and verify ACKs on the right publication version.
8. **Monitor** for enough clean windows before closing once acceptance criteria pass.

If any dependency lacks evidence, stay at **HOLD/PROVISIONAL** or `UNKNOWN` rather than jumping to `RESOLVED`.

## 11. The AFTER Scenario and Acceptance Conditions

In this drill, an authorized body is **assumed to have approved** new snapshot `SNAP-RECOVERED`. Assumed repaired data:

- **A001–A100, B001–B100, and C001–C100 are all present:** **300 logical events** total, all three partitions CLOSED.
- B001–B012 carry valid Customer IDs `C001–C012`.
- B009–B016 carry contract amount text `1000`.
- B021–B023 were verified by both reference owner and producer to be `C021–C023` instead of `C999`.
- B081–B085 reference checks re-ran successfully; master `C001–C100` is unchanged.
- B071–B076 retain **six duplicate deliveries in raw audit history**; canonicalization preserves one logical payment per ID.
- B031–B035 retain `received_at=08:30` with `event_at=08:00`: **historical lateness is never falsely scrubbed**.

| KPI | BEFORE `SNAP-INITIAL` | AFTER `SNAP-RECOVERED` | Reading |
|---|---:|---:|---|
| Expected logical IDs | 300 | 300 | Same logical manifest universe |
| Observed logical IDs | **286** | **300** | Recovered 14 expected IDs |
| Physical deliveries | **292** | **306** | Six duplicate attempts preserved for audit |
| CLOSED partitions | **2/3** | **3/3** | C finalized |
| Confirmed closed count gap | **4** | **0** | B backfilled completely |
| OPEN pending key gap | **10** | **0** | C CLOSED; never call before 10 FINAL missing |
| Customer blank (current closed cohort) | **12/196** | **0/300** | Mapping corrected |
| Invalid amount text | **8/196** | **0/300** | Conversion corrected |
| Confirmed Customer orphan | **3** | **0** | Authoritative source correction |
| Reference checker TIMEOUT | **5** | **0** | Runner capacity restored |
| Reference PASS / evaluable source | **176/196 known PASS** | **300/300 PASS** | AFTER has complete evidence |
| Extra delivery attempts | **6** | **6** | Audit history + idempotency; not double charges |
| Historical late arrivals | **5** | **5** | History preserved; monitor **new window** |
| Approved full-scope FINAL | **No** | **Possible** after consumer acceptance | Never grant prior to ACK/approval |

**The denominator shifts** from 196 closed observed to 300 all-closed observed as C closes and B backfills. Comparing raw ratios alone is insufficient: compare **matched cohort B001–B096 per-key**, event-level before/after diffs, the 14 newly arrived keys, and pinned rule versions.

### 11.1. Counting Changes Accurately

Across **B001–B096** we can compare raw source fields before/after:
- 12 Customer ID corrections;
- 8 amount corrections, with **4 overlapping events** having both;
- 3 Customer ref identity corrections;
- 5 previously timed-out reference checks completed;
- 5 late-arrival outcomes **unchanged**.

Total **events with field-level source corrections** = `12+8−4+3=19` unique B IDs. Four missing B IDs were **backfilled**, and ten new C IDs were **completed by the publisher**; never lump them into 33 "value-edited records" because those are distinct operations.

### 11.2. Recovery Verification Requires Two Layers

- **Data snapshot recovery:** all 300 expected logical keys present, three CLOSED partitions, 0 blank, 0 invalid amount, 0 confirmed Customer orphan; complete checker execution and deduplication invariant.
- **Business/operational recovery:** zero duplicate side effects, consumer ACKs on the corrected publication version, historical late events documented and impacts explained, and clean post-fix canary cohorts.

"New snapshot passes local validators" **does not prove bank settlement accuracy**, because no authoritative PSP/bank ledger exists in the fixture; label it **SOURCE_VALIDATED** or **LOCAL_DQ_PASSED**, never `BANK_SETTLEMENT_CERTIFIED`.

## 12. PostgreSQL Practice: Simulating BEFORE with TEMP Tables

The SQL snippets run **sequentially in one PostgreSQL session** against a test database. They **create temporary tables and views only** without modifying real business tables. Source snapshots, approvals, and references are synthetic. Never run fault scripts in production or emit live alerts.

### 12.1. Manifest with Three Partitions and Deadline

~~~sql
CREATE TEMP TABLE dq_ir_manifest_v1 (
    tenant_id TEXT NOT NULL,
    shard TEXT NOT NULL,
    expected_n INTEGER NOT NULL CHECK (expected_n>=0),
    observed_n INTEGER NOT NULL CHECK (observed_n>=0),
    source_state TEXT NOT NULL
      CHECK (source_state IN ('OPEN','CLOSED')),
    close_deadline TIMESTAMPTZ NOT NULL,
    snapshot_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id,shard,snapshot_id)
);

INSERT INTO dq_ir_manifest_v1 (
    tenant_id,shard,expected_n,observed_n,
    source_state,close_deadline,snapshot_id
) VALUES
('T1','A',100,100,'CLOSED',
 '2026-12-10 09:20:00+07','SNAP-INITIAL'),
('T1','B',100, 96,'CLOSED',
 '2026-12-10 09:20:00+07','SNAP-INITIAL'),
('T1','C',100, 90,'OPEN',
 '2026-12-10 09:20:00+07','SNAP-INITIAL');
~~~

**Source-close must be publisher-certified evidence.** A hand-entered `CLOSED` flag in a study table cannot prove a production manifest holds all expected keys; here the expected key-set is explicitly `A001..A100`, `B001..B100`, `C001..C100`.

### 12.2. Generating 286 Logical Events Deterministically

~~~sql
CREATE TEMP TABLE dq_ir_logical_v1 AS
WITH source_ids AS (
    SELECT 'A'::TEXT AS shard,gs AS seq
    FROM generate_series(1,100) AS gs
    UNION ALL
    SELECT 'B',gs
    FROM generate_series(1,96) AS gs
    UNION ALL
    SELECT 'C',gs
    FROM generate_series(1,90) AS gs
)
SELECT
    'T1'::TEXT AS tenant_id,
    shard,
    seq,
    shard||lpad(seq::TEXT,3,'0') AS event_id,
    CASE
      WHEN shard='B' AND seq BETWEEN 1 AND 12
        THEN NULL::TEXT
      WHEN shard='B' AND seq BETWEEN 21 AND 23
        THEN 'C999'
      ELSE 'C'||lpad(seq::TEXT,3,'0')
    END AS customer_id,
    CASE
      WHEN shard='B' AND seq BETWEEN 9 AND 16
        THEN '1O00'
      ELSE '1000'
    END AS amount_text,
    'VND'::TEXT AS currency,
    'SUCCESS'::TEXT AS payment_status,
    TIMESTAMPTZ '2026-12-09 08:00:00+07'
      AS event_at,
    CASE
      WHEN shard='B' AND seq BETWEEN 31 AND 35
        THEN TIMESTAMPTZ '2026-12-09 08:30:00+07'
      ELSE TIMESTAMPTZ '2026-12-09 08:05:00+07'
    END AS received_at,
    'SNAP-INITIAL'::TEXT AS snapshot_id
FROM source_ids;
~~~

No real data is loaded. Rows B097–B100 and C091–C100 are **intentionally absent**; do not insert NULL placeholders pretending they arrived. DQ completeness checks the **expected key set**, not merely present rows.

### 12.3. Generating 292 Physical Delivery Attempts

~~~sql
CREATE TEMP TABLE dq_ir_deliveries_v1 AS
SELECT
    'd1-'||event_id AS delivery_id,
    logical.*
FROM dq_ir_logical_v1 AS logical

UNION ALL

SELECT
    'd2-'||event_id AS delivery_id,
    logical.*
FROM dq_ir_logical_v1 AS logical
WHERE shard='B'
  AND seq BETWEEN 71 AND 76;
~~~

`d1` and `d2` for those six events share identical **payload/identity/snapshot** while carrying distinct delivery IDs. This illustrates **at-least-once delivery**, never six new charges by assumption. Real systems also need `source_event_version`, producer message ID, and canonical payload hashes to verify exact retries.

### 12.4. Customer Master Assumed CLOSED/EXHAUSTIVE

~~~sql
CREATE TEMP TABLE dq_ir_customer_master (
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    reference_snapshot TEXT NOT NULL,
    PRIMARY KEY (
      tenant_id,customer_id,reference_snapshot
    )
);

INSERT INTO dq_ir_customer_master (
    tenant_id,customer_id,reference_snapshot
)
SELECT
    'T1',
    'C'||lpad(gs::TEXT,3,'0'),
    'CUST-MASTER-CLOSED-01'
FROM generate_series(1,100) AS gs;
~~~

Reference master holds **C001–C100**; `C999` is absent. If `CUST-MASTER-CLOSED-01` were partial or lookup timed out, **`NOT EXISTS` alone must never declare FINAL orphans**. The lesson intentionally injects 5 timeouts so every key carries an execution outcome.

### 12.5. Checking Physical vs Logical Counts

~~~sql
SELECT
    (SELECT COUNT(*) FROM dq_ir_logical_v1)
      AS observed_logical,
    (SELECT COUNT(*) FROM dq_ir_deliveries_v1)
      AS physical_deliveries,
    (SELECT COUNT(DISTINCT event_id)
     FROM dq_ir_deliveries_v1)
      AS distinct_event_ids,
    (SELECT COUNT(*) FROM dq_ir_customer_master)
      AS master_customer_ids;
~~~

Expected:

~~~text
observed_logical     = 286
physical_deliveries  = 292
distinct_event_ids   = 286
master_customer_ids  = 100
~~~

In production, never rely on bare `COUNT(DISTINCT event_id)` across multiple tenants or source versions; use the contract's **composite logical event key**.

## 13. PostgreSQL: Detecting Duplicate Deliveries and Avoiding Naive Summation

### 13.1. Profiling Identity Before Canonicalizing

~~~sql
CREATE TEMP VIEW dq_ir_identity_v1 AS
SELECT
    tenant_id,event_id,snapshot_id,
    COUNT(*) AS physical_attempts,
    COUNT(DISTINCT (
      shard,seq,customer_id,amount_text,currency,
      payment_status,event_at,received_at
    )) AS payload_variants
FROM dq_ir_deliveries_v1
GROUP BY tenant_id,event_id,snapshot_id;
~~~

~~~sql
SELECT event_id,physical_attempts,payload_variants
FROM dq_ir_identity_v1
WHERE physical_attempts>1
ORDER BY event_id;
~~~

Expected: **B071–B076**, each with **2 physical attempts** and **1 payload variant**. Any `payload_variants>1` is a **conflicting duplicate**—never pick one row with `MIN/MAX` or `ORDER BY received_at LIMIT 1`.

**Limitation of this demo schema:** the composite payload omits `producer_event_version` and source hashes; in production, canonicalize only when the contract defines **all distinguishing logical fields**. Identical payloads across different source business versions could be valid corrections rather than exact retries.

### 13.2. Canonical View Only Over Verified Identities

~~~sql
CREATE TEMP VIEW dq_ir_canonical_v1 AS
SELECT DISTINCT ON (d.tenant_id,d.event_id)
    d.*
FROM dq_ir_deliveries_v1 AS d
JOIN dq_ir_identity_v1 AS i
  ON i.tenant_id=d.tenant_id
 AND i.event_id=d.event_id
 AND i.snapshot_id=d.snapshot_id
WHERE i.payload_variants=1
ORDER BY
    d.tenant_id,d.event_id,d.delivery_id;
~~~

The view keeps **286 logical events**, one row per event. While this proves the duplicate-identity invariant inside the **fixture**, production must still emit **conflict key count** and **canonicalization coverage** rather than silently dropping conflicted keys from the denominator and claiming 100% unique PASS.

### 13.3. Counting Pre/Post Canonical Differences

~~~sql
SELECT
  (SELECT COUNT(*) FROM dq_ir_deliveries_v1)
    AS raw_deliveries,
  (SELECT COUNT(*) FROM dq_ir_canonical_v1)
    AS canonical_events,
  (SELECT SUM(physical_attempts-1)
   FROM dq_ir_identity_v1)
    AS extra_attempts,
  (SELECT COUNT(*) FROM dq_ir_identity_v1
   WHERE payload_variants>1)
    AS conflicting_event_keys;
~~~

Expected: `292, 286, 6, 0`.

**Anti-fan-out check:** Running `SUM(CAST(amount_text AS BIGINT))` on raw data crashes on `1O00`; ignoring errors and summing raw rows inflates totals from duplicate deliveries. Never patch around it with `SUM(DISTINCT 1000)`: 286 distinct payments of amount 1000 must sum across IDs, not **distinct amount values**. Enforce typed conversion eligibility and logical-key dedup prior to aggregation.

## 14. PostgreSQL: Source Key-Set Reconciliation Before DQ Scoring

### 14.1. Manifest Counts Alone Are Not Enough

~~~sql
SELECT
    source_state,
    COUNT(*) AS partitions,
    SUM(expected_n) AS expected_logical_n,
    SUM(observed_n) AS observed_logical_n,
    SUM(expected_n-observed_n)
      AS count_gap
FROM dq_ir_manifest_v1
GROUP BY source_state
ORDER BY source_state;
~~~

Expected:

~~~text
CLOSED | 2 | 200 | 196 | 4
OPEN   | 1 | 100 |  90 | 10
~~~

**The OPEN row is not final missing.** In production, `observed_n` must be computed/reconciled against logical-key counts on the exact snapshot rather than trusting a sink counter blindly.

### 14.2. Anti-Join Exact Expected Keys Only on CLOSED Partitions

~~~sql
WITH expected AS (
  SELECT
      m.tenant_id,m.shard,
      m.shard||lpad(gs::TEXT,3,'0') AS event_id
  FROM dq_ir_manifest_v1 AS m
  CROSS JOIN LATERAL
    generate_series(1,m.expected_n) AS gs
  WHERE m.source_state='CLOSED'
)
SELECT
    e.shard,e.event_id
FROM expected AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_ir_canonical_v1 AS actual
    WHERE actual.tenant_id=e.tenant_id
      AND actual.shard=e.shard
      AND actual.event_id=e.event_id
)
ORDER BY e.shard,e.event_id;
~~~

Expected: **B097, B098, B099, B100**. This proves **missing logical keys** inside `CLOSED` sources in the fixture. When a manifest lacks an expected identity universe and gives only counts, check whether duplicates masked missing keys and verify source authority before declaring exactly which keys are missing.

### 14.3. C's Pending Keys Have a Different Status

~~~sql
SELECT
    shard,
    expected_n,
    observed_n,
    expected_n-observed_n AS pending_count_gap,
    CASE
      WHEN source_state='OPEN'
        THEN 'UNKNOWN_FINAL_COMPLETENESS'
      ELSE 'CLOSED_COUNT_GAP_REQUIRES_KEY_DIFF'
    END AS source_readiness_outcome
FROM dq_ir_manifest_v1
WHERE shard='C';
~~~

Returns `C,100,90,10,UNKNOWN_FINAL_COMPLETENESS`. Because checkpoint 09:25 is past deadline 09:20, emit **SOURCE_NOT_CLOSED_BY_DEADLINE**—but **do not create 10 confirmed missing-record findings** for C091–C100 in the initial snapshot.

### 14.4. Verifying Manifest Event Counts Match Canonical

~~~sql
SELECT
    m.shard,m.observed_n AS manifest_observed,
    COUNT(c.event_id) AS canonical_observed
FROM dq_ir_manifest_v1 AS m
LEFT JOIN dq_ir_canonical_v1 AS c
  ON c.tenant_id=m.tenant_id
 AND c.shard=m.shard
 AND c.snapshot_id=m.snapshot_id
GROUP BY m.shard,m.observed_n
ORDER BY m.shard;
~~~

Expected: A:100/100, B:96/96, C:90/90. If mismatched, **refuse to publish FINAL DQ metrics** over a source-vs-sink conflicted population; trace duplicates, shard/tenant mismatches, stale snapshots, or canonicalization bugs.

## 15. PostgreSQL: Field Classification and Rule Outcomes

### 15.1. Do Not Cast Before Checking Parseability

To check **integer-only ASCII** per the synthetic contract, regex works well here. Production also needs guards for **signed BIGINT overflow**, NULL/blank, locale, and schema types:

~~~sql
CREATE TEMP VIEW dq_ir_field_eval_v1 AS
SELECT
    c.*,
    CASE
      WHEN customer_id IS NULL OR btrim(customer_id)=''
        THEN 'FAIL_MISSING_CUSTOMER'
      ELSE 'PASS'
    END AS customer_presence_state,
    CASE
      WHEN amount_text IS NULL OR btrim(amount_text)=''
        THEN 'MISSING_REQUIRED_AMOUNT'
      WHEN amount_text !~ '^-?[0-9]+$'
        THEN 'INVALID_INTEGER_TEXT'
      ELSE 'PARSE_LEXICALLY_ELIGIBLE'
    END AS amount_representation_state,
    CASE
      WHEN received_at-event_at
           > INTERVAL '10 minutes'
        THEN 'FAIL_LATE'
      ELSE 'PASS_ON_TIME'
    END AS timeliness_state
FROM dq_ir_canonical_v1 AS c;
~~~

In the fixture, every valid `amount_text` is `1000`, safely within BIGINT range. **Regex suffices to illustrate lexical classification on this dataset, not as a general-purpose safe numeric parser.** With values like `999999999999999999999999999`, add range validation and an error ledger before casting.

### 15.2. Rule Coverage Over CLOSED Sources Only

~~~sql
SELECT
    COUNT(*) AS closed_observed_n,
    COUNT(*) FILTER (
      WHERE customer_presence_state='FAIL_MISSING_CUSTOMER'
    ) AS customer_missing_n,
    COUNT(*) FILTER (
      WHERE amount_representation_state='INVALID_INTEGER_TEXT'
    ) AS invalid_amount_n,
    COUNT(*) FILTER (
      WHERE timeliness_state='FAIL_LATE'
    ) AS late_n
FROM dq_ir_field_eval_v1 AS e
JOIN dq_ir_manifest_v1 AS m
  ON m.tenant_id=e.tenant_id
 AND m.shard=e.shard
 AND m.snapshot_id=e.snapshot_id
WHERE m.source_state='CLOSED';
~~~

Expected: `196,12,8,5`. C has 90 events yet is not CLOSED; displaying "all-observed provisional" requires a **distinct metric scope**, never applying the CLOSED label to all 286.

### 15.3. Checking Overlap on B009–B012

~~~sql
SELECT
    event_id,
    customer_presence_state,
    amount_representation_state
FROM dq_ir_field_eval_v1
WHERE customer_presence_state='FAIL_MISSING_CUSTOMER'
  AND amount_representation_state='INVALID_INTEGER_TEXT'
ORDER BY event_id;
~~~

Expected: **4 events** B009–B012. Never add 12+8 into 20 affected observed events when both rules flag four shared logical keys.

## 16. PostgreSQL: Customer Reference and `CHECK_TIMEOUT`

### 16.1. Dependency Precedence

In the closed cohort, Customer reference checks require:

1. Nonblank child Customer ID.
2. Publisher-finalized master `CUST-MASTER-CLOSED-01`.
3. Lookup/checker completion without timeout.
4. Exactly one eligible parent Customer matching tenant/namespace/as-of.
5. When absent, explicit classification (`ORPHAN/INACTIVE/EXPIRED/AMBIGUOUS`) per rule.

In the fixture, master holds one row per C001–C100, has no temporal dimension, and is CLOSED. We **intentionally simulate 5 checker timeouts** on B081–B085. Therefore **never apply raw `NOT EXISTS` across all 196 events** and misclassify timeouts as orphans or PASS.

### 16.2. Per-Event SQL with Explicit States

~~~sql
CREATE TEMP VIEW dq_ir_reference_eval_v1 AS
SELECT
    e.tenant_id,e.shard,e.seq,
    e.event_id,e.customer_id,
    e.amount_text,e.event_at,e.received_at,
    CASE
      WHEN e.customer_id IS NULL
        OR btrim(e.customer_id)=''
        THEN 'NOT_EVALUATED_DEPENDENCY'
      WHEN e.shard='B' AND e.seq BETWEEN 81 AND 85
        THEN 'CHECK_TIMEOUT'
      WHEN NOT EXISTS (
        SELECT 1
        FROM dq_ir_customer_master AS c
        WHERE c.tenant_id=e.tenant_id
          AND c.customer_id=e.customer_id
          AND c.reference_snapshot=
              'CUST-MASTER-CLOSED-01'
      ) THEN 'FAIL_ORPHAN'
      ELSE 'PASS'
    END AS reference_state
FROM dq_ir_canonical_v1 AS e
JOIN dq_ir_manifest_v1 AS m
  ON m.tenant_id=e.tenant_id
 AND m.shard=e.shard
 AND m.snapshot_id=e.snapshot_id
WHERE m.source_state='CLOSED';
~~~

`dq_ir_reference_eval_v1` holds **196 rows**, one outcome per logical event. When `CHECK_TIMEOUT` occurs at runtime, persist it with `rule_id,attempt_id,deadline,backend_trace`; the label in this query merely models behavior rather than intentionally inducing a real timeout.

### 16.3. Checking Coverage Numbers

~~~sql
SELECT
    reference_state,
    COUNT(*) AS logical_events
FROM dq_ir_reference_eval_v1
GROUP BY reference_state
ORDER BY reference_state;
~~~

Expected:

~~~text
PASS                       = 176
FAIL_ORPHAN                =   3
CHECK_TIMEOUT              =   5
NOT_EVALUATED_DEPENDENCY   =  12
TOTAL                      = 196
~~~

~~~sql
WITH counts AS (
  SELECT
    COUNT(*) FILTER (
      WHERE reference_state IN (
        'PASS','FAIL_ORPHAN'
      )
    ) AS completed_n,
    COUNT(*) FILTER (
      WHERE reference_state='PASS'
    ) AS pass_n,
    COUNT(*) FILTER (
      WHERE reference_state<>'NOT_EVALUATED_DEPENDENCY'
    ) AS potentially_applicable_n
  FROM dq_ir_reference_eval_v1
)
SELECT
    completed_n,
    potentially_applicable_n,
    ROUND(100.0*completed_n
      /NULLIF(potentially_applicable_n,0),2)
      AS evaluation_coverage_pct,
    ROUND(100.0*pass_n
      /NULLIF(completed_n,0),2)
      AS pass_given_completed_pct
FROM counts;
~~~

Expected: `179/184=97.28%` coverage; `176/179=98.32%` conditional reference PASS. **`NULLIF` guards against division by zero**; when denominator is zero, return N/A/NULL instead of defaulting to 100%.

### 16.4. Keep Orphans, Dependencies, and Timeouts Separate

~~~sql
SELECT event_id,customer_id,reference_state
FROM dq_ir_reference_eval_v1
WHERE reference_state<>'PASS'
ORDER BY event_id;
~~~

Returns 20 non-PASS rows: 12 dependency skips, 3 confirmed orphans, and 5 timeouts. **20 is non-PASS rule evaluations, not 20 confirmed data-quality violations**. Only **3 are confirmed orphans**, while **12 missing child keys** already hold confirmed completeness FAILs and **5 checker failures** remain unevaluated referentially.

## 17. PostgreSQL: Unioning Affected Keys Without Double Counting

### 17.1. Findings Across Five Groups

~~~sql
CREATE TEMP VIEW dq_ir_findings_v1 AS
SELECT
    event_id,
    'MISSING_CUSTOMER'::TEXT AS rule_id
FROM dq_ir_reference_eval_v1
WHERE customer_id IS NULL OR btrim(customer_id)=''

UNION ALL

SELECT
    event_id,'INVALID_AMOUNT_TEXT'
FROM dq_ir_reference_eval_v1
WHERE amount_text !~ '^-?[0-9]+$'

UNION ALL

SELECT
    event_id,'CUSTOMER_REF_ORPHAN'
FROM dq_ir_reference_eval_v1
WHERE reference_state='FAIL_ORPHAN'

UNION ALL

SELECT
    event_id,'ARRIVAL_LATE'
FROM dq_ir_reference_eval_v1
WHERE received_at-event_at
      > INTERVAL '10 minutes'

UNION ALL

SELECT
    event_id,'DUPLICATE_DELIVERY'
FROM dq_ir_identity_v1
WHERE physical_attempts>1;
~~~

**Only groups with confirmed event-level data or transport evidence** appear here; `CHECK_TIMEOUT` is never converted into a data FAIL. Although duplicate delivery grouping spans the entire raw snapshot, all six duplicated IDs lie in CLOSED partition B, so all five groups span the same pinned key set in the fixture.

### 17.2. Comparing Finding Rows vs Unique Affected IDs

~~~sql
SELECT
    COUNT(*) AS finding_rows,
    COUNT(DISTINCT event_id)
      AS unique_affected_logical_ids
FROM dq_ir_findings_v1;
~~~

Expected: **34 finding rows, 30 unique affected IDs**. The difference of four comes from B009–B012 having both missing Customer and invalid amount. Never fold `4 missing source B097–B100` into the `196 observed` denominator as if they had rows for field evaluation.

### 17.3. Report by Group Without Hiding Overlap

~~~sql
SELECT rule_id,
       COUNT(*) AS finding_events
FROM dq_ir_findings_v1
GROUP BY rule_id
ORDER BY rule_id;
~~~

Expected counts: `12,8,3,5,6` across rule names. These are **dimension-specific counts**, so their sum of 34 cannot be called a unique failed-record count. Keep both the union's `distinct keys` count and **finding count per rule** on the dashboard.

### 17.4. Negative Controls

While C is unclosed, never inject C091–C100 as confirmed data violations. When Customer lookup times out, never push B081–B085 into `CUSTOMER_REF_ORPHAN`. If a findings table is empty because a query crashed, never emit `finding_rows=0` as green health. In a sound DQ system, a **coverage gap is its own operational signal**.

## 18. PostgreSQL: Golden Checks for BEFORE

~~~sql
DO $test$
DECLARE
  logical_n INTEGER;
  physical_n INTEGER;
  affected_n INTEGER;
  finding_n INTEGER;
  ref_pass INTEGER;
  ref_orphan INTEGER;
  ref_timeout INTEGER;
  ref_dependency INTEGER;
BEGIN
  SELECT COUNT(*) INTO logical_n
  FROM dq_ir_canonical_v1;

  SELECT COUNT(*) INTO physical_n
  FROM dq_ir_deliveries_v1;

  SELECT COUNT(*),COUNT(DISTINCT event_id)
  INTO finding_n,affected_n
  FROM dq_ir_findings_v1;

  SELECT
    COUNT(*) FILTER (
      WHERE reference_state='PASS'
    ),
    COUNT(*) FILTER (
      WHERE reference_state='FAIL_ORPHAN'
    ),
    COUNT(*) FILTER (
      WHERE reference_state='CHECK_TIMEOUT'
    ),
    COUNT(*) FILTER (
      WHERE reference_state='NOT_EVALUATED_DEPENDENCY'
    )
  INTO ref_pass,ref_orphan,ref_timeout,ref_dependency
  FROM dq_ir_reference_eval_v1;

  IF logical_n<>286
     OR physical_n<>292
     OR finding_n<>34
     OR affected_n<>30
     OR ref_pass<>176
     OR ref_orphan<>3
     OR ref_timeout<>5
     OR ref_dependency<>12
  THEN
    RAISE EXCEPTION
      'BEFORE fixture/assessment mismatch';
  END IF;
END
$test$;
~~~

These are **expected assertions derived from the golden fixture**, not proof of STEP 4 live execution. If SQL raises a mismatch in a test environment, verify fixture inserts, population definitions, and query version—never relax assertions to mask bad inputs.

## 19. Remediation Plan: Approval Authority and Replay Boundaries

Before creating snapshot `SNAP-RECOVERED`, the drill team records four approved change groups:

| Change ID | Root-Cause Evidence | Approving Owner | Intervention Scope | Rollback Condition |
|---|---|---|---|---|
| `CH-MAPPER-01` | Identical raw input produced different outputs between v1 and v2 | Transform + source owner | B001–B016; two field policies | Wrong typed values or regressions on A/C |
| `CH-IDENTITY-02` | C999 bad mapping; authority verified C021–C023 | Customer/MDM + producer | B021–B023 | Insufficient source identity proof |
| `CH-SOURCE-03` | Expected keys B097–B100 present in publisher yet skipped by sink | Source + platform | Backfill 4 B keys, close C once C091–C100 arrive | Replay lacks idempotency / duplicate business effects |
| `CH-CHECKER-04` | Lookup trace shows TIMEOUT while master stayed CLOSED | DQ runner/DBA | Bounded retry of B081–B085 within capacity | Ghost queries, DB lock/overload, or stale reference |

**H5 duplicate deliveries** require separate operational verification: check hashes, ACKs, and downstream idempotency without editing `amount` on B071–B076. **H7 historical lateness** can only improve transport SLAs for future cohorts; historical timestamps stay intact.

### 19.1. Pre-Replay Flight Checklist

1. Immutable pre-fix raw snapshot retained; manifest expected key-set verified.
2. `approved_change_id`, `source_owner`, and `downstream_consumer_owner` recorded.
3. **Idempotency keys** protect side effects so no charge/payment action executes twice.
4. Clear classification of which events are **approved corrections**, **identical-payload retries**, or **late arrivals**.
5. Target sink implements verified transactional/atomic commit or recovery rather than advancing offsets before durable sink writes.
6. Explicit `abort/rollback` criteria if source/ref/policy versions mismatch.
7. Ability to reconcile raw counts, logical counts, failures, unknowns, and ACKs post-run.
8. Publication rollback plan in place, recognizing financial side effects cannot simply be "undone" without business-approved compensation.

### 19.2. Do Not Call a Direct Data Update an "RCA"

A raw `UPDATE customer_id='C021' WHERE event_id='B021'` can make a metric table look clean yet **never proves who held correction authority or where the new value came from**. In this lesson, the AFTER snapshot is built under **assumed approvals**; production demands approved source correction/event versions plus raw-before and raw-after evidence.

## 20. PostgreSQL: Building the AFTER Snapshot as a Newly Approved Source

This block **never UPDATEs or DELETEs `dq_ir_*_v1`**. We create new TEMP tables keeping all BEFORE evidence intact. It models the state **after producer/source owners remediated and the publisher certified completeness**, not an automated script mutating live sources.

### 20.1. AFTER Manifest

~~~sql
CREATE TEMP TABLE dq_ir_manifest_v2 AS
SELECT
    tenant_id,
    shard,
    expected_n,
    expected_n AS observed_n,
    'CLOSED'::TEXT AS source_state,
    close_deadline,
    'SNAP-RECOVERED'::TEXT AS snapshot_id
FROM dq_ir_manifest_v1;
~~~

Expected: A/B/C all `100/100 CLOSED`, total expected=300, observed=300. **A control row saying CLOSED is merely a fixture declaration**; production must verify against exact key-sets and publisher close evidence.

### 20.2. Building 300 Logical Events in the Repaired Snapshot

~~~sql
CREATE TEMP TABLE dq_ir_logical_v2 AS
WITH source_ids AS (
    SELECT 'A'::TEXT AS shard,gs AS seq
    FROM generate_series(1,100) AS gs
    UNION ALL
    SELECT 'B',gs
    FROM generate_series(1,100) AS gs
    UNION ALL
    SELECT 'C',gs
    FROM generate_series(1,100) AS gs
)
SELECT
    'T1'::TEXT AS tenant_id,
    shard,
    seq,
    shard||lpad(seq::TEXT,3,'0') AS event_id,
    'C'||lpad(seq::TEXT,3,'0') AS customer_id,
    '1000'::TEXT AS amount_text,
    'VND'::TEXT AS currency,
    'SUCCESS'::TEXT AS payment_status,
    TIMESTAMPTZ '2026-12-09 08:00:00+07'
      AS event_at,
    CASE
      WHEN shard='B' AND seq BETWEEN 31 AND 35
        THEN TIMESTAMPTZ '2026-12-09 08:30:00+07'
      ELSE TIMESTAMPTZ '2026-12-09 08:05:00+07'
    END AS received_at,
    'SNAP-RECOVERED'::TEXT AS snapshot_id
FROM source_ids;
~~~

In the simulation, A, B, and C hold complete IDs. Updated Customer and amount values reflect **correction authority** without erasing or mutating original source values. **Lateness on B031–B035 stays intact** rather than rewriting receipt timestamps retroactively.

### 20.3. Retaining Extra Deliveries to Verify Idempotency

~~~sql
CREATE TEMP TABLE dq_ir_deliveries_v2 AS
SELECT
    'd1-'||event_id AS delivery_id,
    logical.*
FROM dq_ir_logical_v2 AS logical

UNION ALL

SELECT
    'd2-'||event_id AS delivery_id,
    logical.*
FROM dq_ir_logical_v2 AS logical
WHERE shard='B'
  AND seq BETWEEN 71 AND 76;
~~~

AFTER physical deliveries total **306** (300 canonical logical IDs + 6 retry attempts). That **does not imply six new charges**. If the downstream effect ledger logged two accepted charges for the same idempotency key, the incident cannot close even though `COUNT(DISTINCT event_id)=300`.

### 20.4. Canonicalization with Conflict Guard

~~~sql
CREATE TEMP VIEW dq_ir_identity_v2 AS
SELECT
    tenant_id,event_id,snapshot_id,
    COUNT(*) AS physical_attempts,
    COUNT(DISTINCT (
      shard,seq,customer_id,amount_text,
      currency,payment_status,event_at,received_at
    )) AS payload_variants
FROM dq_ir_deliveries_v2
GROUP BY tenant_id,event_id,snapshot_id;

CREATE TEMP VIEW dq_ir_canonical_v2 AS
SELECT DISTINCT ON (d.tenant_id,d.event_id)
    d.*
FROM dq_ir_deliveries_v2 AS d
JOIN dq_ir_identity_v2 AS i
  ON i.tenant_id=d.tenant_id
 AND i.event_id=d.event_id
 AND i.snapshot_id=d.snapshot_id
WHERE i.payload_variants=1
ORDER BY
    d.tenant_id,d.event_id,d.delivery_id;
~~~

Expected: `300 canonical, 6 extra attempts, 0 conflicting payloads`.

### 20.5. AFTER Reference Evaluation

~~~sql
CREATE TEMP VIEW dq_ir_reference_eval_v2 AS
SELECT
    e.tenant_id,e.shard,e.seq,
    e.event_id,e.customer_id,
    e.amount_text,e.event_at,e.received_at,
    CASE
      WHEN e.customer_id IS NULL
        OR btrim(e.customer_id)=''
        THEN 'NOT_EVALUATED_DEPENDENCY'
      WHEN NOT EXISTS (
        SELECT 1
        FROM dq_ir_customer_master AS c
        WHERE c.tenant_id=e.tenant_id
          AND c.customer_id=e.customer_id
          AND c.reference_snapshot=
              'CUST-MASTER-CLOSED-01'
      ) THEN 'FAIL_ORPHAN'
      ELSE 'PASS'
    END AS reference_state
FROM dq_ir_canonical_v2 AS e
JOIN dq_ir_manifest_v2 AS m
  ON m.tenant_id=e.tenant_id
 AND m.shard=e.shard
 AND m.snapshot_id=e.snapshot_id
WHERE m.source_state='CLOSED';
~~~

Since the checker was restored and Customer IDs were corrected, **300 PASS / 300 applicable** in the synthetic fixture. The query no longer injects simulated timeouts; **this represents reality only after evidence shows B081–B085 actually completed**. Never equate deleting a timeout branch from SQL with proving a backend recovered.

## 21. PostgreSQL: Per-Event Before/After Diffs, Not Just Rate Comparisons

### 21.1. Comparing Matched Key Sets Across Both Snapshots

~~~sql
SELECT
    COUNT(*) AS matched_event_ids,
    COUNT(*) FILTER (
      WHERE a.customer_id IS DISTINCT FROM b.customer_id
    ) AS customer_field_changed,
    COUNT(*) FILTER (
      WHERE a.amount_text IS DISTINCT FROM b.amount_text
    ) AS amount_field_changed,
    COUNT(*) FILTER (
      WHERE a.customer_id IS DISTINCT FROM b.customer_id
        AND a.amount_text IS DISTINCT FROM b.amount_text
    ) AS both_fields_changed,
    COUNT(*) FILTER (
      WHERE a.customer_id IS DISTINCT FROM b.customer_id
        OR a.amount_text IS DISTINCT FROM b.amount_text
    ) AS unique_field_corrected_ids
FROM dq_ir_canonical_v1 AS a
JOIN dq_ir_canonical_v2 AS b
  ON b.tenant_id=a.tenant_id
 AND b.event_id=a.event_id;
~~~

Expected:

~~~text
matched_event_ids         = 286
customer_field_changed    =  15
amount_field_changed      =   8
both_fields_changed       =   4
unique_field_corrected_ids=  19
~~~

The 15 Customer field changes comprise 12 blank→C001..C012 and 3 C999→C021..C023. The overlap between Customer and amount changes is **four events B009–B012**. Thus unique field-corrected logical IDs = `15+8−4=19`, not 23.

### 21.2. Newly Arrived Expected Events

~~~sql
SELECT b.event_id,b.shard
FROM dq_ir_canonical_v2 AS b
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_ir_canonical_v1 AS a
    WHERE a.tenant_id=b.tenant_id
      AND a.event_id=b.event_id
)
ORDER BY b.shard,b.event_id;
~~~

Expected: **14 IDs**: B097–B100 (4) and C091–C100 (10). Never report these 14 as "14 bad-amount records fixed"—they are **source completeness / replay arrivals**.

### 21.3. AFTER Snapshot: Reconciling All Expected Keys

~~~sql
WITH expected AS (
    SELECT
        m.tenant_id,
        m.shard,
        m.shard||lpad(gs::TEXT,3,'0') AS event_id
    FROM dq_ir_manifest_v2 AS m
    CROSS JOIN LATERAL
        generate_series(1,m.expected_n) AS gs
)
SELECT
    e.shard,e.event_id
FROM expected AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_ir_canonical_v2 AS actual
    WHERE actual.tenant_id=e.tenant_id
      AND actual.shard=e.shard
      AND actual.event_id=e.event_id
)
ORDER BY e.shard,e.event_id;
~~~

Expected: **0 rows**, trustworthy only when publisher manifests, source identity universe, and canonicalization are all sound. Key-set equality beats bare `COUNT(*)=300`: 300 rows can still hide duplicates cancelling out missing keys if uniqueness is unverified.

### 21.4. Before/After Metrics with Explicit Scope

~~~sql
WITH before_metrics AS (
  SELECT
    COUNT(*) AS observed_closed,
    COUNT(*) FILTER (
      WHERE customer_id IS NULL OR btrim(customer_id)=''
    ) AS missing_customer,
    COUNT(*) FILTER (
      WHERE amount_text !~ '^-?[0-9]+$'
    ) AS invalid_amount,
    COUNT(*) FILTER (
      WHERE received_at-event_at>INTERVAL '10 minutes'
    ) AS late_events,
    COUNT(*) FILTER (
      WHERE reference_state='FAIL_ORPHAN'
    ) AS orphan_events,
    COUNT(*) FILTER (
      WHERE reference_state='CHECK_TIMEOUT'
    ) AS checker_timeouts
  FROM dq_ir_reference_eval_v1
),
after_metrics AS (
  SELECT
    COUNT(*) AS observed_closed,
    COUNT(*) FILTER (
      WHERE customer_id IS NULL OR btrim(customer_id)=''
    ) AS missing_customer,
    COUNT(*) FILTER (
      WHERE amount_text !~ '^-?[0-9]+$'
    ) AS invalid_amount,
    COUNT(*) FILTER (
      WHERE received_at-event_at>INTERVAL '10 minutes'
    ) AS late_events,
    COUNT(*) FILTER (
      WHERE reference_state='FAIL_ORPHAN'
    ) AS orphan_events,
    0::BIGINT AS checker_timeouts
  FROM dq_ir_reference_eval_v2
)
SELECT 'BEFORE' AS phase,*
FROM before_metrics
UNION ALL
SELECT 'AFTER',*
FROM after_metrics;
~~~

Expected:

| Phase | Observed Closed | Missing Customer | Invalid Amount | Late | Orphan | Checker TIMEOUT |
|---|---:|---:|---:|---:|---:|---:|
| BEFORE | **196** | **12** | **8** | **5** | **3** | **5** |
| AFTER | **300** | **0** | **0** | **5** | **0** | **0** |

**Query design warning:** `checker_timeouts=0` in AFTER is a **simulated assumption** of a successful evaluation run, not a live failure count from an independent runner ledger. In real deployments, read it from the **rule execution ledger**; if the runner never ran, never hardcode 0 to claim recovery.

### 21.5. AFTER Assertions

~~~sql
DO $check$
DECLARE
    logical_n INTEGER;
    physical_n INTEGER;
    pass_ref INTEGER;
    invalid_n INTEGER;
    missing_n INTEGER;
    late_n INTEGER;
    conflicts_n INTEGER;
BEGIN
    SELECT COUNT(*) INTO logical_n
    FROM dq_ir_canonical_v2;

    SELECT COUNT(*) INTO physical_n
    FROM dq_ir_deliveries_v2;

    SELECT COUNT(*) INTO pass_ref
    FROM dq_ir_reference_eval_v2
    WHERE reference_state='PASS';

    SELECT COUNT(*) INTO invalid_n
    FROM dq_ir_canonical_v2
    WHERE amount_text !~ '^-?[0-9]+$';

    SELECT COUNT(*) INTO missing_n
    FROM dq_ir_canonical_v2
    WHERE customer_id IS NULL OR btrim(customer_id)='';

    SELECT COUNT(*) INTO late_n
    FROM dq_ir_canonical_v2
    WHERE received_at-event_at
          >INTERVAL '10 minutes';

    SELECT COUNT(*) INTO conflicts_n
    FROM dq_ir_identity_v2
    WHERE payload_variants>1;

    IF logical_n<>300
       OR physical_n<>306
       OR pass_ref<>300
       OR invalid_n<>0
       OR missing_n<>0
       OR late_n<>5
       OR conflicts_n<>0
    THEN
       RAISE EXCEPTION
         'AFTER recovery fixture mismatch';
    END IF;
END
$check$;
~~~

The assertion is expected to finish without raising an exception against the synthetic fixture. **This is a textual example, not a STEP 4 verified execution.**

## 22. PostgreSQL: Preserving History and Recording Remediation Provenance

### 22.1. Minimal Audit Decision Ledger

~~~sql
CREATE TEMP TABLE dq_ir_change_evidence (
    change_id TEXT PRIMARY KEY,
    owner_role TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    before_snapshot TEXT NOT NULL,
    after_snapshot TEXT NOT NULL,
    expected_change TEXT NOT NULL,
    evidence_status TEXT NOT NULL
      CHECK (evidence_status IN (
        'ASSUMED_FOR_EXERCISE',
        'VERIFIED',
        'REJECTED'
      ))
);

INSERT INTO dq_ir_change_evidence (
    change_id,owner_role,approval_ref,
    before_snapshot,after_snapshot,
    expected_change,evidence_status
)
VALUES
('CH-MAPPER-01','SOURCE_TRANSFORM_OWNER',
 'APPROVAL-EXERCISE-01',
 'SNAP-INITIAL','SNAP-RECOVERED',
 'B001-B016 customer/amount mapping',
 'ASSUMED_FOR_EXERCISE'),
('CH-IDENTITY-02','MDM_STEWARD',
 'APPROVAL-EXERCISE-02',
 'SNAP-INITIAL','SNAP-RECOVERED',
 'B021-B023 customer identity correction',
 'ASSUMED_FOR_EXERCISE'),
('CH-SOURCE-03','SOURCE_PLATFORM_OWNER',
 'APPROVAL-EXERCISE-03',
 'SNAP-INITIAL','SNAP-RECOVERED',
 'B097-B100 backfill and C close',
 'ASSUMED_FOR_EXERCISE'),
('CH-CHECKER-04','DQ_RUNNER_OWNER',
 'APPROVAL-EXERCISE-04',
 'SNAP-INITIAL','SNAP-RECOVERED',
 'B081-B085 reference check rerun',
 'ASSUMED_FOR_EXERCISE');
~~~

`ASSUMED_FOR_EXERCISE` is critical: a placeholder string `APPROVAL-EXERCISE-01` is not a real approval. Production requires actor identity, signed/authorized change requests, input hashes, before/after evidence, valid-time, result generation, and downstream ACKs.

### 22.2. Outcome Supersession and Incident Closure

When re-evaluation finds B010 no longer has missing Customer or invalid amount, never overwrite the BEFORE finding row from FAIL to PASS and erase history. Instead preserve:

~~~text
before:
  source_snapshot = SNAP-INITIAL
  event_id=B010
  findings = [MISSING_CUSTOMER, INVALID_AMOUNT_TEXT]
  incident_id=INC-TRANSFORM-EXERCISE
  evaluation_generation=G1

after:
  source_snapshot = SNAP-RECOVERED
  event_id=B010
  typed fields = customer C010, amount 1000
  local rule states = PASS, PASS
  supersedes_generation=G1
  evaluation_generation=G2
  approved_correction_id=CH-MAPPER-01
  source_authority_evidence_ref=...
  consumer_ack_ref=...
~~~

An incident closes only when evidence and business impact satisfy **policy**, not merely because `SELECT ... WHERE FAIL` returns 0 on a newer snapshot. A clean corrected source may still leave an old publication in use by consumers, creating residual risk that must be reconciled.

### 22.3. Warning: Defect Counts Dropping Due to Dropped Data

If AFTER dropped to 160 events because a pipeline filtered out defective B rows, missing/invalid/orphan counts might hit 0—a **false recovery**. Acceptance requires **source key-set equality**, **rule coverage**, **logical entity conservation**, **no stale results**, **business reconciliation**, and **no new regressions** simultaneously.

### 22.4. Warning: Alerts Quieted by Raising Thresholds

If on-call raises the missing-Customer threshold from 1% to 10%, 12/196 stops triggering alerts—yet **12 Customer IDs are still missing**. Threshold updates require approvals, effective dates, and policy versioning, and are never a remediation for source defects.

## 23. Java 17: Simulating BEFORE/AFTER Over Shared Event Identities

PostgreSQL excels at set-based checks; Java 17 models **per-event evidence, parse state, canonicalization, and closure gating**. The example below uses standard JDK 17 with zero external libraries, generates **the exact same A/B/C fixture**, and verifies invariants via assertions.

There are no database or network calls; the code simulates only the training metrics, **performing no live source mutations or alerting**. Production requires persistent key/version ledgers, schema registries, source manifests, authoritative snapshots, transactions, owner approvals, idempotent outboxes, consumer ACKs, and rule runtime health checks.

### 23.1. Model and Source Generator

Place all code inside a single file `IncidentRecoveryDemo.java`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class IncidentRecoveryDemo {

    static final String TENANT="T1";

    static final Instant EVENT_TIME=
        Instant.parse("2026-12-09T01:00:00Z");

    static final Instant RECEIVED_NORMAL=
        Instant.parse("2026-12-09T01:05:00Z");

    static final Instant RECEIVED_LATE=
        Instant.parse("2026-12-09T01:30:00Z");

    record Event(
        String tenant,
        String shard,
        int seq,
        String eventId,
        String customerId,
        String amountText,
        String currency,
        String paymentStatus,
        Instant eventAt,
        Instant receivedAt,
        String snapshot
    ) {}

    record Delivery(
        String deliveryId,
        Event event
    ) {}

    record DataSet(
        String snapshot,
        List<Delivery> deliveries,
        Map<String,Integer> expected,
        Map<String,Boolean> closed
    ) {}

    static String id(String prefix,int seq) {
        return prefix+String.format(
            Locale.ROOT,"%03d",seq);
    }

    static DataSet generate(boolean recovered) {
        List<Delivery> deliveries=new ArrayList<>();

        Map<String,Integer> expected=Map.of(
            "A",100,"B",100,"C",100);

        Map<String,Boolean> closed=Map.of(
            "A",true,"B",true,"C",recovered);

        String snapshot=recovered
            ? "SNAP-RECOVERED"
            : "SNAP-INITIAL";

        for (String shard : List.of("A","B","C")) {
            int observedLimit;

            if (recovered || "A".equals(shard)) {
                observedLimit=100;
            } else if ("B".equals(shard)) {
                observedLimit=96;
            } else {
                observedLimit=90;
            }

            for (int i=1;i<=observedLimit;i++) {
                String customer=id("C",i);

                if (!recovered && "B".equals(shard)) {
                    if (i<=12) customer=null;

                    if (i>=21 && i<=23) {
                        customer="C999";
                    }
                }

                String amount=
                    (!recovered
                     && "B".equals(shard)
                     && i>=9 && i<=16)
                    ? "1O00" : "1000";

                boolean late=
                    "B".equals(shard)
                    && i>=31 && i<=35;

                Event event=new Event(
                    TENANT,shard,i,
                    id(shard,i),
                    customer,amount,
                    "VND","SUCCESS",
                    EVENT_TIME,
                    late?RECEIVED_LATE
                        :RECEIVED_NORMAL,
                    snapshot);

                deliveries.add(
                    new Delivery(
                        "d1-"+event.eventId(),event));

                // Six at-least-once retries:
                // two physical deliveries, one
                // logical event identity.
                if ("B".equals(shard)
                    && i>=71 && i<=76) {
                    deliveries.add(
                        new Delivery(
                            "d2-"+event.eventId(),event));
                }
            }
        }

        return new DataSet(
            snapshot,List.copyOf(deliveries),
            expected,closed);
    }

    static Map<String,Event> canonical(
        DataSet data
    ) {
        Map<String,Event> byId=
            new LinkedHashMap<>();

        for (Delivery delivery : data.deliveries()) {
            Event current=delivery.event();

            // In this single-tenant fixture,
            // eventId is globally unique.
            Event previous=byId.putIfAbsent(
                current.eventId(),current);

            if (previous!=null
                && !previous.equals(current)) {
                throw new IllegalStateException(
                    "CONFLICTING_DUPLICATE "+
                    current.eventId());
            }
        }

        return byId;
    }

    enum ReferenceState {
        PASS,
        FAIL_ORPHAN,
        NOT_EVALUATED_DEPENDENCY,
        CHECK_TIMEOUT
    }

    static Set<String> customerMaster() {
        Set<String> ids=new HashSet<>();

        for (int i=1;i<=100;i++) {
            ids.add(id("C",i));
        }

        return ids;
    }

    static ReferenceState checkReference(
        Event event,
        Set<String> master,
        boolean recovered
    ) {
        if (event.customerId()==null
            || event.customerId().isBlank()) {
            return ReferenceState
                .NOT_EVALUATED_DEPENDENCY;
        }

        if (!recovered
            && "B".equals(event.shard())
            && event.seq()>=81
            && event.seq()<=85) {
            return ReferenceState.CHECK_TIMEOUT;
        }

        return master.contains(event.customerId())
            ? ReferenceState.PASS
            : ReferenceState.FAIL_ORPHAN;
    }

    record Assessment(
        String snapshot,
        int physicalDeliveries,
        int logicalEvents,
        int closedExpected,
        int closedObserved,
        int confirmedClosedGap,
        int openPendingGap,
        int blankCustomer,
        int invalidAmount,
        int orphanCustomer,
        int lateArrival,
        int checkerTimeout,
        int referencePass,
        int referenceNotEvaluated,
        int extraAttempts,
        int findingRows,
        int uniqueAffectedObserved
    ) {}


    static Assessment assess(
        DataSet data,
        Set<String> customerMaster
    ) {
        Map<String,Event> events=canonical(data);

        Map<String,Integer> attempts=new HashMap<>();

        for (Delivery d : data.deliveries()) {
            attempts.merge(
                d.event().eventId(),1,
                Integer::sum);
        }

        Map<String,Integer> observedByShard=
            new HashMap<>();

        for (Event e : events.values()) {
            observedByShard.merge(
                e.shard(),1,Integer::sum);
        }

        int expectedClosed=0;
        int observedClosed=0;
        int pendingOpen=0;

        for (String shard : List.of("A","B","C")) {
            int expected=data.expected().get(shard);
            int observed=
                observedByShard.getOrDefault(shard,0);

            if (data.closed().get(shard)) {
                expectedClosed+=expected;
                observedClosed+=observed;
            } else {
                pendingOpen+=(expected-observed);
            }
        }

        int blank=0;
        int invalidAmount=0;
        int orphan=0;
        int late=0;
        int timeout=0;
        int refPass=0;
        int refDependency=0;
        int findingRows=0;

        Set<String> affected=new HashSet<>();

        boolean recovered=
            "SNAP-RECOVERED".equals(
                data.snapshot());

        for (Event e : events.values()) {
            if (!data.closed().get(e.shard())) {
                // Source OPEN: do not call
                // final per-partition DQ metrics.
                continue;
            }

            if (e.customerId()==null
                || e.customerId().isBlank()) {
                blank++;
                findingRows++;
                affected.add(e.eventId());
            }

            if (e.amountText()==null
                || !e.amountText()
                    .matches("-?[0-9]+")) {
                invalidAmount++;
                findingRows++;
                affected.add(e.eventId());
            }

            if (Duration.between(
                e.eventAt(),e.receivedAt())
                .compareTo(Duration.ofMinutes(10))>0) {
                late++;
                findingRows++;
                affected.add(e.eventId());
            }

            ReferenceState ref=checkReference(
                e,customerMaster,recovered);

            switch (ref) {
                case PASS -> refPass++;
                case FAIL_ORPHAN -> {
                    orphan++;
                    findingRows++;
                    affected.add(e.eventId());
                }
                case CHECK_TIMEOUT -> timeout++;
                case NOT_EVALUATED_DEPENDENCY ->
                    refDependency++;
            }

            if (attempts.get(e.eventId())>1) {
                // Transport finding, not a second
                // payment amount/business event.
                findingRows++;
                affected.add(e.eventId());
            }
        }

        return new Assessment(
            data.snapshot(),
            data.deliveries().size(),
            events.size(),
            expectedClosed,observedClosed,
            expectedClosed-observedClosed,
            pendingOpen,
            blank,invalidAmount,orphan,late,
            timeout,refPass,refDependency,
            data.deliveries().size()-events.size(),
            findingRows,affected.size());
    }

    static void require(
        long actual,long expected,String name
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                name+": expected="+expected+
                " actual="+actual);
        }
    }

    static void require(
        boolean result,String name
    ) {
        if (!result) {
            throw new AssertionError(name);
        }
    }

    static String percentage(
        long numerator,long denominator
    ) {
        if (denominator<=0) return "N/A";

        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }

    record Comparison(
        int matchedIds,
        int customerChanged,
        int amountChanged,
        int bothChanged,
        int anyFieldChanged,
        int newIds
    ) {}

    static Comparison compare(
        Map<String,Event> before,
        Map<String,Event> after
    ) {
        int matched=0;
        int customerChanged=0;
        int amountChanged=0;
        int both=0;
        int any=0;

        for (Map.Entry<String,Event> entry :
            before.entrySet()) {

            Event old=entry.getValue();
            Event current=after.get(entry.getKey());

            if (current==null) {
                throw new AssertionError(
                    "Old event vanished "+
                    entry.getKey());
            }

            matched++;

            boolean changedCustomer=
                !Objects.equals(
                    old.customerId(),
                    current.customerId());

            boolean changedAmount=
                !Objects.equals(
                    old.amountText(),
                    current.amountText());

            if (changedCustomer) customerChanged++;
            if (changedAmount) amountChanged++;

            if (changedCustomer && changedAmount) {
                both++;
            }

            if (changedCustomer || changedAmount) {
                any++;
            }

            // Event-time and physical receipt
            // must not be silently rewritten.
            require(
                Objects.equals(
                    old.eventAt(),
                    current.eventAt()),
                "event time unchanged "+
                old.eventId());

            require(
                Objects.equals(
                    old.receivedAt(),
                    current.receivedAt()),
                "receipt time unchanged "+
                old.eventId());
        }

        int additions=after.size()-matched;

        return new Comparison(
            matched,customerChanged,
            amountChanged,both,any,additions);
    }

    record ClosureEvidence(
        boolean sourceManifestClosed,
        boolean exactExpectedKeysPresent,
        boolean criticalRulesCompleted,
        boolean remainingCriticalFailsResolved,
        boolean sideEffectsReconciled,
        boolean consumerAcknowledged,
        boolean stableFollowupWindow,
        boolean ownerApproved
    ) {}

    static boolean canResolve(
        ClosureEvidence e
    ) {
        return e.sourceManifestClosed()
            && e.exactExpectedKeysPresent()
            && e.criticalRulesCompleted()
            && e.remainingCriticalFailsResolved()
            && e.sideEffectsReconciled()
            && e.consumerAcknowledged()
            && e.stableFollowupWindow()
            && e.ownerApproved();
    }

    public static void main(String[] args) {
        DataSet baseline=generate(false);
        DataSet repaired=generate(true);

        Set<String> master=customerMaster();

        Assessment before=assess(baseline,master);
        Assessment after=assess(repaired,master);

        require(before.logicalEvents(),286,
            "before logical events");
        require(before.physicalDeliveries(),292,
            "before delivery attempts");
        require(before.closedExpected(),200,
            "before expected CLOSED");
        require(before.closedObserved(),196,
            "before observed CLOSED");
        require(before.confirmedClosedGap(),4,
            "before closed gap");
        require(before.openPendingGap(),10,
            "before pending C");
        require(before.blankCustomer(),12,
            "before blank Customer");
        require(before.invalidAmount(),8,
            "before invalid amount");
        require(before.orphanCustomer(),3,
            "before orphan Customer");
        require(before.lateArrival(),5,
            "before historical late");
        require(before.checkerTimeout(),5,
            "before checker timeout");
        require(before.referencePass(),176,
            "before reference pass");
        require(before.referenceNotEvaluated(),12,
            "before reference dependency");
        require(before.extraAttempts(),6,
            "before extra deliveries");
        require(before.findingRows(),34,
            "before findings");
        require(before.uniqueAffectedObserved(),30,
            "before unique affected");

        require(after.logicalEvents(),300,
            "after logical events");
        require(after.physicalDeliveries(),306,
            "after delivery attempts");
        require(after.closedExpected(),300,
            "after expected CLOSED");
        require(after.closedObserved(),300,
            "after observed CLOSED");
        require(after.confirmedClosedGap(),0,
            "after no closed gap");
        require(after.openPendingGap(),0,
            "after no pending source");
        require(after.blankCustomer(),0,
            "after no missing Customer");
        require(after.invalidAmount(),0,
            "after no invalid amount");
        require(after.orphanCustomer(),0,
            "after no Customer orphan");
        require(after.lateArrival(),5,
            "after preserve historical lateness");
        require(after.checkerTimeout(),0,
            "after checker recovered");
        require(after.referencePass(),300,
            "after reference PASS");
        require(after.referenceNotEvaluated(),0,
            "after reference dependencies");
        require(after.extraAttempts(),6,
            "after raw delivery history");
        require(after.findingRows(),11,
            "after historical late+delivery findings");
        require(after.uniqueAffectedObserved(),11,
            "after 11 distinct historical issues");

        Comparison changed=compare(
            canonical(baseline),
            canonical(repaired));

        require(changed.matchedIds(),286,
            "matched before/after");
        require(changed.customerChanged(),15,
            "Customer field changes");
        require(changed.amountChanged(),8,
            "Amount field changes");
        require(changed.bothChanged(),4,
            "Both fields changed");
        require(changed.anyFieldChanged(),19,
            "Unique field-corrected IDs");
        require(changed.newIds(),14,
            "New expected event IDs");

        int refEligibleBefore=
            before.closedObserved()
            -before.referenceNotEvaluated();

        int refCompletedBefore=
            before.referencePass()
            +before.orphanCustomer();

        require(refEligibleBefore,184,
            "before eligible references");
        require(refCompletedBefore,179,
            "before completed references");

        ClosureEvidence incompleteEvidence=
            new ClosureEvidence(
                true,true,true,true,
                false,false,false,true);

        require(
            !canResolve(incompleteEvidence),
            "Incident must stay open without ACK");

        // Entirely assumed evidence for learning.
        // Never infer this from the metric table alone.
        ClosureEvidence approvedAfter=
            new ClosureEvidence(
                true,true,true,true,
                true,true,true,true);

        require(
            canResolve(approvedAfter),
            "Closure conditions satisfied in exercise");

        System.out.printf(Locale.ROOT,
            "BEFORE physical=%d logical=%d "+
            "closed=%d/%d closed_gap=%d "+
            "open_pending=%d%n",
            before.physicalDeliveries(),
            before.logicalEvents(),
            before.closedObserved(),
            before.closedExpected(),
            before.confirmedClosedGap(),
            before.openPendingGap());

        System.out.printf(Locale.ROOT,
            "BEFORE blank=%d invalid=%d orphan=%d "+
            "late=%d timeout=%d ref_pass=%d "+
            "findings=%d affected=%d%n",
            before.blankCustomer(),
            before.invalidAmount(),
            before.orphanCustomer(),
            before.lateArrival(),
            before.checkerTimeout(),
            before.referencePass(),
            before.findingRows(),
            before.uniqueAffectedObserved());

        System.out.printf(Locale.ROOT,
            "BEFORE ref_coverage=%s "+
            "ref_pass_given_completed=%s%n",
            percentage(
                refCompletedBefore,refEligibleBefore),
            percentage(
                before.referencePass(),
                refCompletedBefore));

        System.out.printf(Locale.ROOT,
            "AFTER physical=%d logical=%d "+
            "closed=%d/%d missing=%d invalid=%d "+
            "orphan=%d timeout=%d ref_pass=%d "+
            "historical_late=%d%n",
            after.physicalDeliveries(),
            after.logicalEvents(),
            after.closedObserved(),
            after.closedExpected(),
            after.blankCustomer(),
            after.invalidAmount(),
            after.orphanCustomer(),
            after.checkerTimeout(),
            after.referencePass(),
            after.lateArrival());

        System.out.printf(Locale.ROOT,
            "COMPARE matched=%d new_ids=%d "+
            "customer_changed=%d amount_changed=%d "+
            "both=%d changed_unique=%d%n",
            changed.matchedIds(),
            changed.newIds(),
            changed.customerChanged(),
            changed.amountChanged(),
            changed.bothChanged(),
            changed.anyFieldChanged());

        System.out.printf(Locale.ROOT,
            "CLOSURE before_ack=%s "+
            "after_full_approval=%s%n",
            canResolve(incompleteEvidence),
            canResolve(approvedAfter));
    }
}
~~~

### 23.2. Expected Output When Learners Execute

~~~text
BEFORE physical=292 logical=286 closed=196/200 closed_gap=4 open_pending=10
BEFORE blank=12 invalid=8 orphan=3 late=5 timeout=5 ref_pass=176 findings=34 affected=30
BEFORE ref_coverage=97.28% ref_pass_given_completed=98.32%
AFTER physical=306 logical=300 closed=300/300 missing=0 invalid=0 orphan=0 timeout=0 ref_pass=300 historical_late=5
COMPARE matched=286 new_ids=14 customer_changed=15 amount_changed=8 both=4 changed_unique=19
CLOSURE before_ack=false after_full_approval=true
~~~

**Important:** This output is **reasoned from the synthetic fixture**; Java was neither compiled nor executed during authoring. The class simulates `ClosureEvidence` with Booleans, **not proof of real ACKs**. In production, every Boolean must come from immutable evidence refs/approvals rather than being hardcoded TRUE.

### 23.3. What Changes in Production?

- `Map<String,Event>` works only in a single tenant/namespace; production requires composite tenant/source/business-version keys.
- `Event.equals` over immutable records catches conflicting retries in the demo; production needs canonical payload comparison with source versions/hashes and retention.
- `generate` produces fixture raw data, not proof that a live publisher emitted all 300 events.
- `CHECK_TIMEOUT` is simulated by ID; production reads it from the execution ledger, deadlines, and traces.
- `referencePass=300` in AFTER assumes the checker ran and master is CLOSED; it does not replace live query execution evidence.
- `matchedIds` checks events present in BOTH; you must also report the 14 new IDs and verify **zero old IDs vanished**.
- `Duration` computes over `Instant` rather than string prefixes or altering timestamps to hide historical late findings.
- `findings=11` in AFTER represents **6 transport duplicate deliveries and 5 historical late events**, not 11 new monetary defects. Incident closure rests on **idempotent side-effect proof and SLA follow-up**, not merely zeros.
- `ClosureEvidence` encodes broad prerequisites; real deployments need policy versions, evidence signatures, change approvals, consumer ACK generations, and external settlement reconciliation.
- For decimal money, use `BigDecimal` or integer minor units with currency/rounding policies—never `double` for settlement accuracy.
- This code neither opens incidents, sends notifications, nor edits DBs; operational orchestration lives outside this class.

## 24. Incident Coordination and Recovery Ownership

All eight alert candidates may roll up under one **parent source-wide quality incident** yet require **separate workstreams**, each with independent root-cause evidence and closure criteria. Never assume eight causes blindly from eight alerts.

| Workstream | Accountable Owner | Specific Recovery Evidence |
|---|---|---|
| TRANSFORM_SCHEMA H1/H2 | Producer/transform owner | Raw source vs old/new build, B001–B016 repaired, regression tests |
| SOURCE_COMPLETENESS H3/H4 | Publisher + ingestion | B097–B100 backfilled; C091–C100 complete, manifest CLOSED |
| CUSTOMER_REFERENCE | MDM steward/producer | C999 confirmed fixed on B021–B023, right tenant/snapshot |
| TRANSPORT_IDEMPOTENCY H5 | Payment platform/consumer | B071–B076 single business effect per ID; raw retries retained for audit |
| CHECKER_AVAILABILITY H6 | DQ runner/DBA | B081–B085 reach terminal evaluation, zero ghost queries |
| TIMELINESS H7 | Source/queue owner | 5 historical late flags kept, new canary cohort meets SLA |
| PUBLICATION | Data product/business owner | New result generation, consumer ACK, downstream reconciliation |

### 24.1. Lifecycle and Authority

~~~mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> ACKED: On-call acknowledges
    ACKED --> MITIGATING: Containment + investigation
    MITIGATING --> REVALIDATING: Approved correction/replay
    REVALIDATING --> MITIGATING: Acceptance failed
    REVALIDATING --> MONITORING: Source/rules/consumers evidence complete
    MONITORING --> RESOLVED: Follow-up stable + owner approval
    RESOLVED --> REOPENED: Recurrent incident per policy
    REOPENED --> MITIGATING: New generation
~~~

**ACKED** confirms acknowledgment only. **MITIGATING** may include full-scope HOLD, scoped quarantine, and bounded retries. **REVALIDATING** begins only once source/ref/policy versions and approved actions are in place. **MONITORING** requires critical checks completed; **RESOLVED** additionally requires consumer ACKs and residual-risk sign-off. Never cite alerts disappearing because a dashboard timed out as proof of closure.

### 24.2. Illustrative Operational Milestones

| Single-Incident Metric | Milestone Span | Value |
|---|---|---:|
| Source-close SLA detection delay | 09:20→09:25 | **5 minutes** |
| Time to acknowledge | 09:25→09:28 | **3 minutes** |
| Time to containment | 09:25→09:33 | **8 minutes** |
| Time to local revalidation | 09:25→10:35 | **70 minutes** |
| Revalidation→consumer ACK | 10:35→10:45 | **10 minutes** |
| Incident first-seen→closure | 09:25→11:15 | **110 minutes** |

This is a **single incident trace**, not organizational mean `MTTD/MTTA/MTTR`. Multi-incident stats require defined cohorts and explicit handling of unresolved/censored cases.

### 24.3. Shift Handover Template

~~~text
incident_id, first_seen, last_seen, severity, current_state
asset, tenant, business_window, snapshot_and_policy_versions
confirmed_source_gaps, pending_source_gaps
confirmed_field_failures, reference_unknowns, transport_retries
primary_owner, backup_owner, escalation_deadline
current_business_gate, affected_consumer_scope
source_manifest_ref, raw_evidence_ref, rule_execution_ref
hypotheses, confirmed_cause_ids, rejected_hypotheses
approved_change_ids, replay_idempotency_keys
before_after_metrics_ref, downstream_ack_ref
next_action_and_owner, next_update_due, residual_risk
~~~

A status update must explicitly separate **what is known, what is unknown, active protections, and next conditions**—never blaming the producer merely because symptoms began near a deploy.

## 25. Concise Runbooks for Each Drill Failure Family

### 25.1. SOURCE_COMPLETENESS: B Missing Four Keys Despite CLOSED

**Detect:** `B=96/100 CLOSED`. **Verify:** expected-key anti-join yields B097–B100; trace publisher outbox and sink offsets. **Contain:** HOLD full-scope FINAL. **Repair:** backfill approved source events with durable sink commits prior to checkpoint advance via idempotent replay. **Recheck:** expected key-set equality plus required checks on the four new keys. **Close:** consumers reconciled with zero missing or duplicate business effects.

Never synthesize four `amount=1000` records without publisher source evidence.

### 25.2. SOURCE_READINESS: C OPEN Past Deadline

**Detect:** 09:25 C OPEN 90/100, deadline 09:20. **Verify:** producer backlog, watermarks, manifest. **Contain:** keep the 10 pending IDs distinct from FINAL missing. **Repair:** publisher delivers C091–C100 and marks CLOSED/EXHAUSTIVE. **Recheck:** source key-set + DQ completeness rules across C. **Close:** scope eligible per consumer contract. Never alter control flags manually to silence alerts.

### 25.3. VALIDITY: Amount `1O00`

**Detect:** B009–B016 invalid integers. **Verify:** upstream raw payload, serializer/transform version, lexical parser contract, and old-vs-new build comparison on identical input. **Contain:** hold affected monetary actions. **Repair:** approved correction from source authority. **Recheck:** integer parsing, amount positivity, currency, reference, and settlement checks rerun. **Close:** zero invalid keys on new generation and regression suite green. Never guess `1O00→1000`.

### 25.4. CUSTOMER_REFERENCE: C999

**Detect:** B021–B023 nonblank C999 absent from CLOSED master. **Verify:** tenant/namespace, Customer authority, valid-time, duplicate parents. **Contain:** hold identity-critical actions. **Repair:** change to C021–C023 only after authoritative confirmation. **Recheck:** single eligible parent and downstream identity proof. **Close:** reference outcomes PASS and correction history retained; never create a "ghost C999."

### 25.5. TRANSPORT_DUPLICATE: Six Extra Deliveries

**Detect:** B071–B076 show two attempts/ID. **Verify:** source version, canonical payload hash, ACKs, and effect ledger. **Contain:** idempotency gate preventing double charge. **Repair:** fix ACK/retry protocol or unique sink upsert without deleting raw evidence. **Recheck:** one accepted financial effect per logical payment, zero double counting. **Close:** business effects reconciled.

### 25.6. TIMELINESS: Five Late Events

**Detect:** B031–B035 show 30-min latency violating 10-min SLA. **Verify:** event/produced/ingested times, clocks, offsets, queue traces. **Contain:** warn stale consumers; process late corrections per contract. **Repair:** fix real queue/buffer/clock cause for subsequent cohorts. **Recheck:** canary latency and watermarks; **preserve the 5 historical late findings**. **Close:** owner accepts historical impact and verifies stable future cohorts without modifying event time.

### 25.7. CHECK_EXECUTION: Five Lookup Timeouts

**Detect:** B081–B085 reference checks did not finish. **Verify:** runner/DB pool, query deadlines, cancellations, ref readiness. **Contain:** keep UNKNOWN; critical gate HOLD. **Repair:** bounded retry, restore capacity, confirm zero ghost backend queries. **Recheck:** five terminal PASS/FAIL outcomes with evidence and complete reference coverage. **Close:** execution ledger and backend health stable; never inject five synthetic orphans.

### 25.8. PUBLICATION: Consumer Has Not ACKed

**Detect:** source/rules finished yet old report remains FINAL, or corrected report not received. **Verify:** evaluation generation, publish/outbox ID, consumer ACK. **Contain:** mark old version stale and restrict critical decisions. **Repair:** versioned restatement and idempotent notification. **Recheck:** verify right consumer received and reconciled corrected version. **Close:** ACK or approved exception recorded, never merely "sent."

## 26. Multi-Tier Recovery Verification Criteria

| Evidence | BEFORE | Assumed AFTER | What Must Be Proven |
|---|---|---|---|
| Source complete | 2/3 CLOSED | 3/3 CLOSED | Publisher-approved manifests |
| Expected key sets | 4 confirmed missing, 10 pending | 0 missing, 0 pending | Exact expected→actual reconciliation |
| Logical uniqueness | 6 extra deliveries, 0 conflicts | 6 extra, 0 conflicts | Dedupe + effect ledger, zero double charges |
| Customer ID | 12 FAIL | 0 FAIL | Per-key source correction |
| Integer representation | 8 FAIL | 0 FAIL | Raw input, parser policy, typed values |
| Customer referential | 176 PASS, 3 FAIL, 5 TIMEOUT, 12 dependency | 300 PASS | CLOSED authority, 300 completed checks |
| Timeliness | 5 historical late | 5 historical late | History preserved; new canary meets SLA |
| External settlement accuracy | UNKNOWN | UNKNOWN in fixture | PSP/bank evidence if business-critical |
| Publication | HOLD full-scope | Eligible for FINAL | Versioned result + consumer ACK |
| Stability | Insufficient | Assumed until 11:15 | Multiple clean windows without regression |
| Owner approval | Missing | Assumed granted | Authorized decision, residual risk sign-off |

### 26.1. Four Evidence Tiers

- **E0 — Dashboard-only:** a "green" screenshot; insufficient.
- **E1 — Aggregate-level:** new metrics with numerator/denominator yet missing per-key history.
- **E2 — Entity-level:** per-key before/after, source versions, rule outcomes, and authority.
- **E3 — Operational-level:** E2 + source readiness, checker coverage, idempotency, consumer reconciliation, and approvals.
- **E4 — Durable recovery:** E3 + canary, preventive tests/actions, and monitoring stability.

This is an instructional model, not a statutory standard. Financial systems may also demand bank/PSP settlement proof and owner sign-off prior to incident closure.

### 26.2. Counter-Checks Against False Recovery

- **Dropping the 12 blank events from input** lowers missing rates yet drops source key coverage: do not close.
- **Relaxing regex to accept letter O** lowers invalid rates yet corrupts type semantics: do not close.
- **Dropping timed-out lookups from the denominator** inflates conditional pass rates while hiding coverage loss: do not close.
- **Raising thresholds to 10%** silences alerts while 12 blanks remain: do not close.
- **Deleting six delivery retries from raw audits** lowers attempt counts while failing to verify side effects: insufficient.
- **Overwriting `received_at` to equal `event_at`** erases 5 late events by falsifying history: false recovery.
- **Removing C from reporting scope without relabeling** makes A/B look green while missing full scope: insufficient evidence.
- **Skipping consumer ACK** achieves source recovery without business recovery: keep the incident open.

### 26.3. Comparing Matched vs Newly Arrived Cohorts

Across the 286 intersecting IDs, 19 IDs had field corrections (15 Customer changes, 8 amount changes, 4 overlaps), alongside 14 newly observed expected IDs post-recovery. Before rate `12/196` and after rate `0/300` cannot be compared directly while ignoring the denominator shift. Report **before/after on matched B/A cohorts**, outcomes on newly arrived keys, and pinned policy/source snapshot versions.

## 27. Recurrence Tracking and Preventive Actions

| KPI | Grain / Denominator | Purpose |
|---|---|---|
| `closed_source_key_coverage` | Expected CLOSED keys | Prevents count-only masking of missing keys |
| `open_partition_age` | Deadline and checkpoint | Readiness alerting |
| `missing_customer_rate` | Applicable closed observed logical IDs | Completeness |
| `invalid_amount_text_rate` | Applicable typed-field source rows | Representation validity |
| `reference_evaluation_coverage` | Planned nonblank keys | Keeps UNKNOWN distinct from FAIL/PASS |
| `reference_orphan_given_completed` | Completed reference checks | Conditional quality |
| `extra_delivery_attempts` | Physical vs logical event counts | Transport retry / idempotency |
| `duplicate_business_effects` | Business effect ledger | Actual double-charge risk |
| `arrival_late_rate` | Typed event/receipt timestamps | Timeliness |
| `stale_publications` | Outbox/consumer versions | Publication quality |
| `consumer_ack_latency` | Correction publish→ACK | Business reconciliation |
| `repeat_incident_rate` | Verified causes over windows | Remediation durability |
| `MTTD/MTTA/MTTR` | Defined incident cohort | Operational effectiveness |

### 27.1. Post-Fix Canary

A simulated new cohort holds **100 logical expected keys**, all 100 CLOSED, 0 blank Customers, 0 invalid amounts, 0 reference orphans, 0 checker timeouts, and 0 late events. That supports **no recurrence in the test cohort**, without proving defects can never return or that banks verified the amounts.

If 100 events incur **30 reference timeouts and 0 known FAILs**, coverage is only `70/100=70%`—never claim 100% of Customer references passed. When delivery retries exist alongside one business effect per key, report extra attempts and effect ledger counts as **two distinct numbers**.

### 27.2. Preventive Action Matrix

| Improvement | Owner | Acceptance Test |
|---|---|---|
| Contract tests for mapper/serializer | Producer/transform | B001–B016 v1/v2 same-raw parity; zero null/`1O00` |
| Side-by-side canary prior to rollout | Release owner | Per-field diffs and rule regressions reviewed |
| Exact-key check for CLOSED manifests | Source/data platform | B097–B100 gap triggers HOLD |
| Atomic checkpoint/sink recovery | Ingestion owner | Inject flush failure; replay neither drops nor doubles events |
| Idempotent delivery effect guard | Payment platform | Same payload twice → one accepted effect |
| Reference timeout/coverage alerts | DQ runner/DBA | Five timed-out checks → UNKNOWN/HOLD |
| Event-time SLA instrumentation | Source/queue | 5 delayed events stay reported; future cohorts on time |
| Versioned publication + ACK | Product/consumer owner | Block premature RESOLVED when ACKs are missing |
| Incident response / tabletop | DQ governance | Accurate triage, ownership, audit, and escalations |

Every preventive action requires an **owner, due date, acceptance test, and versioned change**—never just "will monitor." Separate the **fault origin** from **detection and prevention gaps**; e.g., a broken mapper never explains why missing sources were masked by physical counts.

## 28. Independent Exercise: `SUBSCRIPTION_EVENTS` Incident

Another team runs data product `SUBSCRIPTION_EVENTS` for tenant `SHOP_X` with three partitions **X, Y, Z**. Each shard has **40 expected logical event IDs**: `X001–X040, Y001–Y040, Z001–Z040`. Clean raw events hold Customer IDs from master `D001–D040`, amount text `"500"` VND, valid timestamps, and 5-minute latency. The reference master is **CLOSED/EXHAUSTIVE**, aside from lookups intentionally set to TIMEOUT in the checker. Observe source facts before assigning root causes; defects may be independent.

### 28.1. Manifest at Checkpoint

| Partition | Expected | Observed Logical | Source State | Notes |
|---|---:|---:|---|---|
| X | 40 | **40** | CLOSED | Key-set complete per fixture |
| Y | 40 | **38** | CLOSED | Y039–Y040 absent, confirmed missing-by-key |
| Z | 40 | **30** | **OPEN past deadline** | Z031–Z040 pending; not yet final missing |
| **Total** | **120** | **108** | 2 CLOSED, 1 OPEN | **12 apparent gap** |

Because **three events Y030–Y032 received one extra identical delivery attempt**, **physical deliveries=111** while logical observed=108. Across the two CLOSED partitions, expected=80, observed logical=78, physical=81.

### 28.2. Planted Anomalies Across Y001–Y038

| Group | Affected IDs | Count | State |
|---|---|---:|---|
| Missing Customer ID | Y001–Y005 | **5** | Field completeness FAIL |
| Amount text `"5OO"` (two letter O's) | Y004–Y007 | **4** | Conversion validity FAIL |
| Customer ref key `D999`, absent in CLOSED master | Y010–Y011 | **2** | Referential FAIL |
| Ingest delayed 30 min, SLA 10 min | Y020–Y022 | **3** | Timeliness FAIL |
| Identical delivery retries | Y030–Y032 | **3** | Transport duplicates, not new business events |
| Customer-reference CHECK_TIMEOUT | Y034–Y035 | **2** | UNKNOWN/CHECK_EXECUTION |
| Missing source keys in CLOSED Y | Y039–Y040 | **2** | Confirmed source completeness gap |
| Pending source keys in OPEN Z | Z031–Z040 | **10** | UNKNOWN final completeness |

**Two events Y004–Y005 have both missing Customer and invalid amount.** All other groups are ID-disjoint. No currency, status, or Customer valid-time errors occur here. Any extra assumptions must be explicitly stated and versioned.

### 28.3. Assumed Recovered State

After authorized owners remediate defects:

- X/Y/Z are all CLOSED, each holding **40 logical events**; total **120**.
- Y001–Y005 carry Customer IDs `D001–D005`; Y004–Y007 carry amount text `"500"`; Y010–Y011 hold confirmed corrections to `D010–D011`.
- Y039–Y040 and Z031–Z040 are delivered by the source, totaling **12 newly observed IDs**.
- Y034–Y035 reference checks complete; all **120/120** Customer references PASS.
- The three duplicate physical deliveries Y030–Y032 **remain in raw history**, leaving canonical logical count unchanged.
- The three late events Y020–Y022 **remain historically late**; future canaries must be tracked separately.
- Recovered physical deliveries total **123** (`120+3 retries`). Never infer external settlement accuracy from the fixture.

### 28.4. Available Drill Context

- Source publisher certifies Y CLOSED despite 38/40 observed; exact expected key universe is known.
- Z's deadline passed without close evidence; absent Z031–Z040 cannot be declared missing-final.
- Reference master D001–D040 is CLOSED and properly scoped to SHOP_X.
- Amount is a signed ASCII integer under a SUCCESS business contract requiring >0. `"5OO"` fails parsing; never assign positive/negative outcomes.
- TIMEOUT is explicitly injected at Y034/Y035—timeout alone proves neither existence nor absence of D034/D035; those IDs exist in master and can be verified once the runner recovers.
- No live consumer ACK exists here; when answering closure questions, either assume explicit approved evidence or keep the incident open.

## 29. 50 Lifecycle Drill Questions

### 29.1. Scope and Detection

1. How many expected logical events exist source-wide?
2. How many observed logical events and physical deliveries exist at the checkpoint?
3. How many extra physical delivery attempts occurred, and on which IDs?
4. How many CLOSED partitions, expected CLOSED events, and observed CLOSED events exist?
5. Calculate the confirmed closed-source count gap and name the exact keys.
6. Calculate Z's pending-source gap; why is it not called missing FINAL?
7. Compute the source-wide apparent gap and decompose it into confirmed vs pending.
8. If using raw delivery `COUNT(*)` instead, what wrong apparent gap gets reported?
9. When observed count equals expected yet duplicates masked missing records, what check catches it?
10. Construct the two distinct populations used for source completeness vs field quality metrics.

### 29.2. Rule Outcomes, Metrics, and Overlap

11. Calculate Customer missing rate over closed observed logical events.
12. Calculate invalid amount text rate over closed observed events.
13. Calculate late receipt rate over closed observed events.
14. Calculate confirmed closed-source gap rate over expected CLOSED events.
15. Calculate Customer-reference eligible population after excluding missing child IDs.
16. Count completed reference checks, CHECK_TIMEOUTs, and confirmed orphans.
17. Count Customer-reference PASSes in the closed cohort.
18. Calculate reference evaluation coverage over eligible nonblank IDs.
19. Calculate reference PASS given completed checks.
20. Calculate known reference PASS share over all closed observed events.
21. How many records have both missing Customer and invalid amount?
22. How many unique affected observed events have confirmed **field/reference/timeliness FAIL**?
23. Including duplicate-delivery affected keys, how many distinct impacted observed logical IDs exist?
24. How many finding rows span the five confirmed data/transport groups, and why does that differ from unique IDs?
25. Can the 2 checker timeouts be added into confirmed orphans?

### 29.3. Root-Cause Investigation and Containment

26. Could missing Customer Y001–Y005 and invalid amount Y004–Y007 share a root cause? What evidence is needed?
27. Can Y039–Y040 be blamed on the producer from count gaps alone?
28. Contrast Y039–Y040 and Z031–Z040 by source readiness.
29. Do Y030–Y032 retries prove three new customer charges?
30. If post-recovery invalid amounts hit zero while observed events dropped, can recovery be declared?
31. Why is `"5OO"` a conversion error rather than business amount≤0?
32. Under what conditions are Y010–Y011 `D999` confirmed orphans? How would an OPEN master change things?
33. When the Customer-reference runner times out, what states should publication reflect?
34. Which owners are authorized to fix Customer mapping/amounts vs CHECK_TIMEOUT?
35. Propose appropriate HOLD/QUARANTINE/PROVISIONAL gates for critical vs noncritical consumers.

### 29.4. Before/After Comparison and Implementation

36. After approved repair, how many logical events and physical deliveries exist?
37. How many new event IDs appear, split across Y and Z?
38. How many Customer-field changes occurred across previously observed IDs?
39. How many amount-field changes occurred, and how many overlap Customer changes?
40. How many unique events had at least one raw field corrected?
41. What are blank, invalid, orphan, and reference timeout counts AFTER?
42. What is reference evaluation coverage AFTER?
43. What must lateness AFTER equal, and why cannot it drop to 0?
44. Outline a PostgreSQL anti-join finding missing keys on CLOSED partitions only.
45. Outline Java 17 separating logical IDs from physical delivery attempts.

### 29.5. Closure and Prevention

46. What minimum conditions beyond `0 invalid amounts` must hold before closing an incident?
47. If corrected publications were emitted without consumer ACKs, can the incident close?
48. List 12 golden tests needed for this scenario.
49. Compute detection delay if source-close deadline is 09:20 and alert triggers at 09:27; compute ACK latency if ACK occurs at 09:32.
50. Draft an honest stakeholder bulletin stating counts, denominators, UNKNOWNs, and remediation plans.

**Tip:** Before reading the answers, create a four-column table (`rule_id, numerator, denominator, evaluation_status`) and an `expected/observed/key differences` table. Ensure TIMEOUT, OPEN, and duplicate deliveries are never miscounted as data FAILs.

## 30. Solutions to All 50 Questions: Exact Scoping and Preserving Evidence

### 30.1. Sources, Populations, and Grain

**Q1.** Source-wide expected = `40+40+40=120 logical events`. The denominator comes from the source manifest, never from raw arrival counts.

**Q2.** Observed logical = `40+38+30=108`. Because three events Y030–Y032 each had one extra delivery, physical deliveries = `108+3=111`.

**Q3.** **3 extra delivery attempts**, on Y030, Y031, Y032. Never auto-multiply revenue/effects by three; verify identity/version/hash and downstream idempotency.

**Q4.** **2 CLOSED partitions X/Y**, expected CLOSED `40+40=80`, observed CLOSED `40+38=78` logical events. Physical deliveries in the closed scope equal `78+3=81`; never substitute 81 for 78 when computing completeness.

**Q5.** Confirmed closed count gap = `80−78=2`, specifically **Y039, Y040** when publisher is CLOSED/EXHAUSTIVE and the key universe is trusted. Exact key diffs prove identities; count differences alone fail if duplicates offset missing keys.

**Q6.** OPEN Z has `40−30=10` pending keys **Z031–Z040**. They are `SOURCE_NOT_READY / UNKNOWN_FINAL_COMPLETENESS` because publisher close proof does not yet exist to confirm missing FINAL.

**Q7.** Source-wide apparent gap `120−108=12`, decomposing into **2 confirmed closed key gaps** and **10 pending open key gaps**. Never lump them into 12 confirmed defects.

**Q8.** Wrongly computing `expected−physical deliveries=120−111=9` under-reports the apparent gap as 9 instead of 12. Within CLOSED scope it would even report `80−81=−1` despite Y039/Y040 genuinely missing, because physical retries mask gaps.

**Q9.** Run an **expected key-set anti-join**, logical-key uniqueness check, and payload-version/identity audit. Equal `COUNT(*)` values do not prove `expected_ids=observed_ids`.

**Q10.** Source completeness denominator: **80 expected IDs in CLOSED** (with 40 pending Z tracked separately). Field quality denominator: **78 observed logical IDs in CLOSED**. Never use 81 physical deliveries or all 108 rows under a CLOSED label.

### 30.2. Metrics and Rule Evidence

**Q11.** Customer missing rate:

\[
5/78\times100=\boxed{6.41\%}.
\]

**Q12.** Invalid amount rate:

\[
4/78\times100=\boxed{5.13\%}.
\]

**Q13.** Receipt lateness rate:

\[
3/78\times100=\boxed{3.85\%}.
\]

**Q14.** Confirmed CLOSED count gap rate:

\[
2/80\times100=\boxed{2.50\%}.
\]

**Q15.** Reference-eligible Customer keys = closed observed minus blank = `78−5=73`. Missing child IDs must not be looked up to emit false orphans.

**Q16.** **71 completed reference checks**, **2 CHECK_TIMEOUT** (Y034–Y035), and **2 confirmed orphans** (Y010–Y011). Note `71=73−2`; orphans are inside completed checks, separate from timeouts.

**Q17.** Reference PASS = `71 completed−2 orphan=69`. Across the closed cohort: 69 known PASS, 2 FAIL, 2 UNKNOWN timeout, and 5 NOT_EVALUATED_DEPENDENCY.

**Q18.** Reference evaluation coverage:

\[
71/73\times100
=\boxed{97.26\%}.
\]

**Q19.** PASS among completed checks:

\[
69/71\times100
=\boxed{97.18\%}.
\]

**Q20.** Known reference PASS share across **78 observed closed IDs**:

\[
69/78\times100
=\boxed{88.46\%}.
\]

Never advertise 97.18% as the pass share across all 78 events; five missing keys and two timeouts remain unverified referentially.

**Q21.** **2 events** Y004 and Y005 belong to both blank Customer Y001–Y005 and invalid amount Y004–Y007.

**Q22.** Distinct events with confirmed field/reference/timeliness FAIL:

\[
5+4-2+2+3=\boxed{12}.
\]

Aside from those two overlapping events, the sets are disjoint.

**Q23.** Adding the three duplicate-delivery IDs Y030–Y032 (disjoint from earlier groups):

\[
12+3=\boxed{15\ \text{unique observed IDs}}.
\]

This is the union of data-quality-affected and transport-duplicate-affected events, not necessarily 15 invalid financial transactions.

**Q24.** The five groups hold **17 findings** (`5+4+2+3+3`) across only **15 unique IDs** because Y004/Y005 each have two field findings. `CHECK_TIMEOUT` is excluded from confirmed data findings.

**Q25.** **No.** TIMEOUT=2 is **CHECK_EXECUTION/UNKNOWN**, providing no evidence of a missing parent. Upon retry, checks can PASS or FAIL; in the recovery fixture both PASS.

### 30.3. RCA, Ownership, and Containment

**Q26.** They may share a release/mapper if they match producer version/timestamp and **identical raw inputs** run through old vs new mappers produce diverging outputs; check build SHA, payload hashes, X/Y control segmentation, and reproduction. Overlap on Y004/Y005 suggests correlation, **not causal proof**.

**Q27.** No. Y039/Y040 appearing in the expected publisher manifest while absent from the sink could be caused by producer, CDC offsets, sink writes, filters, key namespaces, or control bugs. Inspect outbox/offsets, writer ACKs, checkpoints, and exact key diffs to isolate cause.

**Q28.** Y039/Y040 live in **CLOSED/EXHAUSTIVE** Y and are confirmed gaps if the manifest is authoritative. Z031–Z040 live in **OPEN** Z and are only pending. Both show a count gap, yet actions and reporting differ.

**Q29.** No. Retries sharing ID/version/payload typically reflect at-least-once transport. Check the effect ledger, settlement/outbox ACKs, and idempotency keys for duplicate side effects. Three extra attempts do not equal three new payments.

**Q30.** No. If a pipeline drops malformed records, invalid rates fall while **source coverage drops**. Recovery must prove exact expected key-sets, completed checks, clean control cohorts, source/ref readiness, and downstream reconciliation.

**Q31.** `"5OO"` contains two letter O's failing ASCII integer regex `-?[0-9]+`; no typed amount exists to evaluate `amount≤0`. Classify conversion validity FAIL and dependent business amount positivity as `NOT_EVALUATED`.

**Q32.** When Customer master D001–D040 is **CLOSED/EXHAUSTIVE** for the exact tenant/namespace/as-of and lookup finished, Y010/Y011 `D999` are physical orphans. If master were OPEN or lookup timed out, emit `UNKNOWN_REFERENCE`/CHECK_ERROR instead of permanent parent absence.

**Q33.** Proper states are `CHECK_TIMEOUT` in execution and `UNKNOWN/NOT_EVALUATED` for dependent reference outcomes; critical publications may HOLD per policy. Never turn TIMEOUT into `FAIL_ORPHAN` or treat zero results as PASS.

**Q34.** Customer mapping/amounts: producer/source owner with data contract owner approve corrections. Reference timeouts: DQ runner/DBA owns execution; Customer master steward verifies readiness. Data product/business owner decides publication gates—never a single engineer fixing everything unilaterally.

**Q35.** For identity/payment-critical consumers: HOLD full-scope FINAL and QUARANTINE confirmed affected keys to constrain side effects. For analytics consumers permitted partial data: optional PROVISIONAL X/Y CLOSED disclosing gaps, unknowns, and expiry without calling it full-scope. Exceptions require business/risk owner sign-off.

### 30.4. Post-Fix Comparison and Technical Design

**Q36.** AFTER has **120 logical events** and **123 physical delivery attempts** (the three identical retries stay in raw history). All X/Y/Z are CLOSED.

**Q37.** **12 new expected event IDs**: Y039–Y040 (2) and Z031–Z040 (10). New arrivals are not "12 field-edited events."

**Q38.** Customer-field changes = **7**: five blank→D001–D005 and two D999→D010–D011.

**Q39.** Amount-field changes = **4**: Y004–Y007 `5OO→500`. Overlap with Customer changes = **2** (Y004/Y005).

**Q40.** Unique field-corrected IDs:

\[
7+4-2=\boxed{9}.
\]

Never add the 12 new event IDs to 9 to report 21 "field corrections"; they are distinct actions.

**Q41.** AFTER: Customer blank **0/120**, invalid amount **0/120**, confirmed orphan **0**, checker TIMEOUT **0**. The three historical late events and three extra delivery attempts remain preserved rather than falsely wiped.

**Q42.** AFTER all 120 Customer keys are nonblank, reference master is CLOSED, and 120 checks finished: coverage **120/120=100%**, `PASS given completed=120/120=100%` within the fixture's reference scope. **This does not mean 100% bank-settlement accuracy.**

**Q43.** **3 historical late events** Y020–Y022 still carry receipt times 30 minutes past event-time. Never edit timestamps to flip outcomes; verify recovery via new canary cohorts and handle incurred impacts.

**Q44.** SQL outline against `ex_expected_keys`/`ex_observed_keys` on matching snapshot:

~~~sql
SELECT
    e.tenant_id,e.shard,e.event_id
FROM ex_expected_keys AS e
JOIN ex_source_manifest AS m
  ON m.tenant_id=e.tenant_id
 AND m.shard=e.shard
 AND m.snapshot_id=e.snapshot_id
WHERE m.source_state='CLOSED'
  AND NOT EXISTS (
    SELECT 1
    FROM ex_observed_keys AS o
    WHERE o.tenant_id=e.tenant_id
      AND o.shard=e.shard
      AND o.event_id=e.event_id
      AND o.snapshot_id=e.snapshot_id
  );
~~~

BEFORE returns Y039/Y040 without returning Z031–Z040 since Z is OPEN. When AFTER is completely CLOSED, it returns 0 rows. Schema is illustrative; production needs authoritative source manifests and key uniqueness checks.

**Q45.** Java 17 outline using a composite key instead of `COUNT(deliveries)`:

~~~java
record Delivery(String tenant,String eventId,
                String sourceVersion,String payloadHash) {}

Map<String,String> canonicalHashes=new HashMap<>();

for (Delivery d : deliveries) {
    String logicalKey=d.tenant()+"|"+
        d.eventId()+"|"+d.sourceVersion();

    String old=canonicalHashes.putIfAbsent(
        logicalKey,d.payloadHash());

    if (old!=null && !old.equals(d.payloadHash())) {
        throw new IllegalStateException(
            "CONFLICTING_PAYLOAD");
    }
}

int physical=deliveries.size();
int logical=canonicalHashes.size();
int extraAttempts=physical-logical;
~~~

In the fixture `physical=111, logical=108, extra=3`. Production requires typed composite keys/tuples, explicit source version semantics, durable unique constraints, and audited collision-resistant hashes—never string concatenation with `|` if IDs might contain `|`.

### 30.5. Recovery Acceptance and Stakeholder Communications

**Q46.** Requires X/Y/Z CLOSED, all 120 expected keys present, pinned source snapshot/policy, all critical field/ref checks completed, per-key approved corrections, zero conflicting duplicate effects, historical lateness/risks managed, consumer ACK on corrected publication, canary monitoring, and authorized closure approval. `invalid=0` alone never suffices.

**Q47.** No. Source recovery differs from business/publication recovery; you need consumer ACKs or an approved exception policy, reconciliation of decisions made under the old report, and version/supersession links.

**Q48.** Minimum 12 golden tests (expanding to full suite): (1) CLOSED gap in Y; (2) OPEN pending in Z; (3) equal counts masking missing+duplicate; (4) Customer blank; (5) invalid integer `5OO`; (6) Y004/Y005 overlap; (7) orphan D999 on CLOSED master; (8) OPEN master→UNKNOWN; (9) checker TIMEOUT→UNKNOWN; (10) identical delivery retry zero double effects; (11) same key conflicting payload HOLD; (12) historical lateness preserved; (13) AFTER exact key equality; (14) field corrections count 9; (15) missing downstream ACK blocks closure; (16) source correction replayed twice idempotently; (17) parser policy changes never silent; (18) zero denominator returns N/A; (19) canary regression; (20) source/ref version mismatch blocks FINAL.

**Q49.** Detection delay `09:27−09:20=7 minutes`; acknowledgment latency `09:32−09:27=5 minutes`. These are single-incident numbers, not organizational mean MTTD/MTTA.

**Q50.** Sample bulletin:

> `SUBSCRIPTION_EVENTS/SHOP_X`, synthetic checkpoint: 2/3 partitions CLOSED holding **78/80 logical events**, confirming **2 expected keys Y039–Y040 absent** per manifest. Partition Z remains OPEN at 30/40 with **10 pending keys**, not yet classified missing-final. Total observed source stands at **108 logical events / 111 physical deliveries**, including three identical retry attempts. Across the 78 CLOSED logical events: **5 missing Customer IDs (6.41%)**, **4 invalid amount texts (5.13%)**, **2 confirmed Customer orphans**, and **3 late arrivals (3.85%)**, with two records overlapping blank and invalid. Customer reference holds **69 PASS, 2 FAIL, 2 UNKNOWN timeouts, and 5 NOT_EVALUATED_DEPENDENCY**, achieving **71/73=97.26%** coverage. There are **17 findings spanning 15 distinct affected observed IDs** including transport retries; evidence is insufficient for full-scope FINAL publication. Source, transform, Customer master, and checker owners must isolate root causes, apply approved fixes, re-evaluate on a new snapshot, and reconcile consumers prior to closure.

This bulletin avoids flipping pending Z into confirmed missing, timeouts into orphans, retries into new charges, or 100% conditional PASS into global accuracy.

## 31. Test Matrix for Drills and Quality Measurement

The cases below use **synthetic data** and fault injection is permitted in test environments only. A passing test means the engine **detected/evaluated properly as specified**, not that the underlying data always PASSes. Tag every case with `source_snapshot,rule_version,expected_outcome,actual_outcome,test_run_id`.

| # | Scenario | Expected Result |
|---:|---|---|
| 1 | A100/B96/C90 | 286 logical, 292 physical deliveries |
| 2 | CLOSED B missing B097–B100 | 4 confirmed missing keys |
| 3 | OPEN C missing C091–C100 | 10 pending, zero final missing |
| 4 | C past close deadline 09:20 | SOURCE_READINESS alert |
| 5 | Using physical count instead of logical count | Test catches wrong denominator |
| 6 | B071–B076 identical payload delivery retry | 6 extra attempts, zero extra business events |
| 7 | Same logical ID with conflicting payload | CONFLICT/HOLD, no arbitrary canonicalization |
| 8 | Two distinct logical IDs with identical amount | Never `SUM(DISTINCT amount)` |
| 9 | Equal counts yet differing key-sets | Anti-join still catches missing keys |
| 10 | B001 Customer null | MISSING_CUSTOMER FAIL |
| 11 | B009–B012 null + `1O00` | Two findings on each event |
| 12 | B013–B016 malformed amount with valid Customer | Conversion FAIL; reference check can still PASS |
| 13 | Parser coerces letter O to digit 0 | Contract violation, not a "fix" |
| 14 | Amount null/blank | MISSING_REQUIRED_AMOUNT distinct from invalid lexical |
| 15 | Signed long overflow | OUT_OF_RANGE_LONG before business amount check |
| 16 | Typed amount 0 or negative | Business positivity FAIL, not conversion error |
| 17 | B021–B023 C999 with CLOSED master | 3 confirmed Customer orphans |
| 18 | OPEN Customer master | UNKNOWN_REFERENCE, not final orphan |
| 19 | Mismatched Customer tenant/namespace | No cross-tenant/namespace join |
| 20 | Two ACTIVE parents with overlapping effective time | AMBIGUOUS, never `LIMIT 1` |
| 21 | B081–B085 checker TIMEOUT | UNKNOWN/CHECK_EXECUTION, not data FAIL |
| 22 | Retried check on same run/policy/generation | Never emit two terminal outcomes |
| 23 | Critical rule skipped | Coverage gap; never report 0 FAIL as healthy |
| 24 | 100% conditional PASS yet B/C incomplete | Not eligible for full-scope FINAL |
| 25 | B031–B035 latency 30 min | 5 historical timeliness FAILs |
| 26 | Overwriting `received_at` with `event_at` to look clean | Caught as history tampering |
| 27 | AFTER preserves original timestamps | Still 5 historical late flags |
| 28 | B backfills exact expected keys | Source B complete, zero double effects |
| 29 | C closes after receiving C091–C100 | C CLOSED/EXHAUSTIVE |
| 30 | C marked CLOSED while still missing keys | Source control FAIL |
| 31 | AFTER source reaches all 300 IDs | 300 canonical, 306 deliveries |
| 32 | AFTER Customer corrections | 0 blank, 0 orphan, 300 reference PASS |
| 33 | AFTER amount corrections | 0 lexical invalid, accurate typed values |
| 34 | Before/after per-key join | 286 matched, 14 new IDs |
| 35 | Customer field corrected | 15 field changes |
| 36 | Amount field corrected | 8 field changes |
| 37 | Both Customer + amount corrected | 4 overlapping IDs |
| 38 | Union of field-corrected keys | 19, not 23 |
| 39 | Pipeline drops errors from sink to boost rates | Rejected by source key-set proof |
| 40 | Raising threshold to 10% | Data FAILs remain; policy change audited |
| 41 | Local PASS with no bank ledger | External accuracy NOT_VERIFIED |
| 42 | Correction on same ID replayed twice | Idempotent result and effect |
| 43 | Sink write fails before checkpoint | Recovery drops/duplicates zero events |
| 44 | Checkpoint commit non-atomic with sink | Alert catches source/sink mismatch |
| 45 | Backend overload on reference retry | Bounded retry, cleanup, zero ghost queries |
| 46 | Corrected publication un-ACKed by consumer | Incident remains unresolved |
| 47 | Downstream duplicate side effects | HOLD, business-authorized compensation |
| 48 | Canary 0 FAIL yet 30 checks TIMEOUT | 70% coverage, no global PASS |
| 49 | Snapshot mutates mid-evaluation | Pin/abort generation, zero mixed results |
| 50 | Stable canary + approval + ACK | MONITORING→RESOLVED permitted |

### 31.1. Separating Test Result from Data Result

A test verifying `B010 emits two findings` scores **TEST_PASS** when the engine emits both right finding codes, even while event B010 remains **DATA_FAIL**. Output contracts should separate:

~~~text
test_execution_result = PASS
data_quality_outcome   = FAIL
rule_ids               = CUSTOMER_REQUIRED, AMOUNT_LEXICAL
source_snapshot        = SNAP-INITIAL
evaluation_generation  = G1
~~~

Never overload a single `passed=true` flag for both the test suite and business data truth.

### 31.2. Safe Fault Injection

- **Transform/schema drift:** simulate mapper dropping Customer ID or rewriting `1000` to `1O00`.
- **Transport retry:** replay an identical business event and verify single effect.
- **Conflicting duplicate:** same key/source version with differing payload mandates hold.
- **Sink failure:** simulate flush failure before/during checkpoint and verify recovery.
- **Reference timeout:** force five UNKNOWN checks and verify gates + bounded retries.
- **OPEN source:** block manifest CLOSE and verify zero final missing labels.
- **Late arrival:** keep event-time and adjust received time in test data with evidence.
- **Stale publication:** simulate un-ACKed corrected version at consumers.
- **Rollback:** preserve old source/evaluation ledgers; code rollback never alters audit history.
- **Privacy:** never emit raw PII or tokens into alert payloads.

All fault injection must have strict scope limits, cleanup, rollback, and ownership—never run in production or cause real financial side effects.

## 32. Operational Checklist for a DATA_QUALITY Drill

### 32.1. Preparation

- [ ] Objectives, scope, and test permissions approved; **zero real transactions**.
- [ ] Tenant/asset, business window/timezone, rule policy/version, and severity rubric defined.
- [ ] Expected key sets, source manifests, readiness, and reference authority documented.
- [ ] Physical deliveries, logical payments, rule findings, and incident occurrences separated.
- [ ] Immutable raw snapshot, receipt timestamps, and producer/transform versions retained.
- [ ] Source, producer, data steward, DQ runner, DBA, payment consumer, and incident coordinator teams engaged.
- [ ] Synthetic test data, golden outputs, stop/rollback triggers, and post-test cleanup prepared.
- [ ] Data privacy, access control, audit, and retention rules documented.
- [ ] HOLD/PROVISIONAL/QUARANTINE policies defined per consumer contract.
- [ ] RCA questions framed as testable hypotheses without pre-assigning blame.

### 32.2. Detection and Containment

- [ ] Source, event, receipt, evaluation, and checkpoint timestamps distinguished.
- [ ] CLOSED and OPEN sources handled separately when computing confirmed missing records.
- [ ] Expected keys checked via anti-join rather than physical `COUNT(*)`.
- [ ] Duplicate payload variants and logical-key conflicts checked before canonicalization.
- [ ] Presence, lexical, business, temporal, referential, and execution checks modeled as distinct rules.
- [ ] Explicit numerator/denominator, eligibility, and source/ref snapshots attached to every metric.
- [ ] `CHECK_TIMEOUT`/UNKNOWN/`NOT_EVALUATED` surfaced prominently alongside coverage.
- [ ] Union of affected logical IDs and per-rule finding counts tracked without double counting overlaps.
- [ ] Critical business actions protected before any replay or remediation.
- [ ] Incident owner, backup, escalation path, and transparent unknown reporting established.

### 32.3. Root-Cause Investigation

- [ ] Producer source values and downstream mapped values compared on identical events.
- [ ] Deployment build SHA, schema versions, feature flags, and regression fixtures gathered.
- [ ] Hypotheses H1–H7 logged separately from confirmed causes, evidence, and falsification checks.
- [ ] Clean shard A control used to rule out pure temporal correlation.
- [ ] B097–B100 traced across publisher outbox, CDC offsets, and sink checkpoints.
- [ ] C091–C100 never misclassified as FINAL missing while source stays OPEN.
- [ ] B071–B076 delivery retries verified for payload/version parity and idempotent effects.
- [ ] B081–B085 timeouts traced to execution/resource causes rather than false orphans.
- [ ] B031–B035 lateness verified against clocks, queues, and business SLAs.
- [ ] C999 references confirmed with source/MDM authority prior to editing.

### 32.4. Remediation and Verification

- [ ] Approved changes record ID, owner, before/after evidence, effective time, and rollback guards.
- [ ] Immutable BEFORE preserved while AFTER uses a new snapshot/version.
- [ ] Durable replay/backfill verified without advancing offsets before sink commits.
- [ ] Logical event canonicalization preserves 1 business effect per ID across transport retries.
- [ ] No ghost Customers created and no `1O00` altered without source proof.
- [ ] All affected IDs re-evaluated; required rules complete and reference master CLOSED.
- [ ] Diff shows matched IDs=286, Customer changes=15, amount changes=8, overlap=4, unique corrected=19.
- [ ] Newly observed expected IDs=14, never labeled as field edits.
- [ ] AFTER source key-set equality verified across all 300 expected keys.
- [ ] AFTER field/referential FAILs equal zero and runner TIMEOUTs equal zero.
- [ ] Six retries kept in raw history; five historical late flags preserved without erasure.
- [ ] Java–SQL compared on **per-event IDs/reason codes/snapshots** as well as aggregate totals.
- [ ] Zero unapproved threshold/baseline shifts used to beautify charts.
- [ ] Downstream business effects, publication versions, and consumer ACKs verified.

### 32.5. Closure and Prevention

- [ ] All required source partitions CLOSED/EXHAUSTIVE per publisher evidence.
- [ ] Zero missing expected logical IDs or unresolved conflicting duplicates.
- [ ] Critical rules meet coverage requirements with zero hidden UNKNOWNs.
- [ ] Corrections and re-evaluation generations carry audit/supersession links.
- [ ] Critical residual risks approved by business/risk owners, or incident stays OPEN.
- [ ] Historical late events handled per contract; future canary cohort meets expectations.
- [ ] Consumers received the right publication version and side effects reconciled.
- [ ] Stability monitoring window, recurrence detection, and reopening path active.
- [ ] RCA separates fault origin, detection gap, and preventive actions.
- [ ] Every preventive item has an owner, due date, and golden acceptance test.
- [ ] Never substitute a green dashboard for immutable evidence.
- [ ] Never confuse authoring the lesson with live compilation/execution of SQL or Java checks.

### 32.6. Six Summary Questions for On-Call

1. **Which sources are complete and which are incomplete?** Do we have publisher/manifest proof or merely a sink count?
2. **How many real logical IDs are impacted?** Have we removed finding overlaps, separated extra deliveries, and isolated pending keys?
3. **Which rules actually ran and which did not?** Is any critical UNKNOWN/TIMEOUT masquerading as PASS or false FAIL?
4. **What proves the root cause?** Same raw input, versioned build, offsets, authoritative snapshots, counterfactual checks?
5. **Did recovery introduce new harm?** Are replay, duplicate business effects, bank settlement, and consumer decisions reconciled?
6. **What evidence authorizes closure?** Complete sources, full re-evaluation, ACKs, approvals, stable canary, and zero critical unaccepted risk?

## 33. Key Takeaways: True Remediation Is Evidence-Backed and Preserves History

1. **Multiple symptoms at one checkpoint do not imply a single root cause.** Mapper bugs, source-close gaps, transport retries, reference timeouts, and timeliness delays require separate verification paths.
2. **CLOSED vs OPEN governs certainty over missing data:** BEFORE has only 4 confirmed missing B keys; 10 C keys are pending while source C is OPEN.
3. **Physical delivery ≠ logical event:** BEFORE 292/286, AFTER 306/300; never equate retries with duplicate charges.
4. **Metrics demand exact numerators, denominators, and scopes:** missing Customer 12/196, malformed amount 8/196, late 5/196, closed count gap 4/200.
5. **Overlaps must not multiply impacted entities:** 34 findings across five groups span only 30 unique observed logical IDs because B009–B012 carry two findings each.
6. **Never treat TIMEOUT as data FAIL:** 5 reference checks failed to complete, yielding conditional coverage of 179/184=97.28%.
7. **A high conditional PASS rate can mask unknowns:** 176/179≈98.32% PASS on completed checks is not the Customer-reference pass rate across the entire source.
8. **RCA requires testable hypotheses:** compare identical raw inputs across builds, anti-join exact IDs, inspect offsets, and check reference service health.
9. **Containment precedes remediation:** HOLD critical reports, quarantine affected keys, and guard idempotent business effects.
10. **Corrections require authority and history:** never invent Customers or guess O→0; emit new source versions/generations without overwriting BEFORE.
11. **Per-key recovery is measurable:** 286 matched IDs, 19 unique field-corrected IDs, and 14 newly arrived source IDs.
12. **Historical lateness does not disappear:** AFTER reaches 300 logical events and 300 reference PASSes while keeping 5 historical late events and 6 raw retry attempts.
13. **Source recovery alone does not prove external accuracy:** bank/PSP ledgers and business authority may still be absent.
14. **Closure demands E3/E4 operational evidence:** source readiness, key-set equality, checker coverage, zero double effects, consumer ACKs, approvals, and monitoring.
15. **PostgreSQL SQL** simulates manifests, canonicalization, rule outcomes, before/after anti-joins, and golden assertions; **Java 17** models logical events, evaluation, and closure guards.
16. **The SHOP_X exercise** reinforces the exact same rules: 108 logical / 111 physical, 2 confirmed missing, 10 pending, 17 findings / 15 impacted IDs, and 2 checker timeouts.
17. **Never make charts pretty by shifting filters, denominators, or thresholds:** hold policy semantics fixed across before/after comparisons.
18. **Durable improvement** comes from producer contract tests, canaries, atomic sink/checkpoint commits, idempotency, reference reliability, coverage monitoring, and publication reconciliation.

**Closing question:** *"Seeing eight alerts at once, can I pinpoint which defects are proven, which checks never ran, which sources are unclosed, which side effects must be guarded, and which per-key evidence proves recovery—without erasing history or gaming rates?"*

When learners can answer using **data profiling, SQL/Java, tested RCA hypotheses, approved corrections, coverage-backed re-evaluations, and downstream reconciliation**, they have mastered how to run **incident simulation, root-cause investigation, and remediation verification** in a **DATA_QUALITY** system that remains auditable and continuously improving.
