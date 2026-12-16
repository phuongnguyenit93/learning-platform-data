# Documenting Incident Dossiers and Recurrence-Prevention Measures

**Chapter:** Root Cause Analysis  
**Module:** `DATA_QUALITY`  
**Language:** English

A payment reconciliation batch missed 20 transactions. The operations team patched the `JOIN` query, re-ran the batch, and saw all rows present. If the incident is closed with `"fixed the SQL"`, at least six critical questions go unanswered: **why were 20 keys dropped, why did quality rules fail to block it, what defective data shipped, which consumers read it, what actions prevent recurrence, and what evidence proves those actions actually work?**

**Root Cause Analysis (RCA)** in data quality goes far beyond locating a buggy line of code. A thorough incident dossier reconstructs the **timeline, data state, chain of evidence, causal mechanisms, failed control barriers, blast radius, and recovery decisions**. From that dossier, the team designs **CAPA — Corrective and Preventive Actions**: remediating immediate harm, eliminating confirmed fault mechanisms, strengthening prevention and early detection, and then **verifying effectiveness** through tests, metrics, and monitoring.

This lesson is grounded in the `DATA_QUALITY` context: evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, combining data profiling, business rules, SQL, Java 17+, batch/stream pipelines, quarantine, monitoring, and release gates. All values, asset names, timestamps, and policies below are **synthetic training fixtures**, not real production data or operational procedures.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **incident**, **symptom**, **trigger**, **proximate cause**, **systemic/root cause**, **contributing factor**, **failed control**, and **unknown**.
2. Build a structured dossier spanning alerts, timelines, snapshots, expected/observed measurements, evidence, hypotheses, and blast radius.
3. Separate **triage/containment** from **causal investigation**, **data correction**, **mechanism remediation**, and **recurrence prevention**.
4. Apply **branching 5 Whys**, Ishikawa/fishbone diagrams, fault trees, and per-hop reconciliation without mistaking temporal correlation for causation.
5. Design an **evidence ledger** capturing provenance, versions, timestamps, access controls, verification tiers, and reproducibility.
6. Distinguish `COMPLETE/FAIL`, `PENDING/UNKNOWN`, `CHECK_ERROR/UNKNOWN`, `PARTIAL_WITH_CONFIRMED_FAIL`, and `MISSING_RESULT`.
7. Use PostgreSQL to reconcile expected keysets, raw captures, normalized outputs, quarantine, accepted records, and consumer snapshots to pinpoint the **first bad hop**.
8. Use Java to enforce RCA/CAPA completeness checks, blocking `CLOSED/VERIFIED_EFFECTIVE` transitions whenever owners, evidence, or post-fix checks are missing.
9. Author **corrective, preventive, detective, and mitigating** actions with owners, due dates, acceptance criteria, evidence, and expiry/risk reviews.
10. Distinguish **verification of implementation** from **verification of effectiveness**, backed by regression, mutation/chaos tests, and observation windows.
11. Preserve historical SLAs, snapshot provenance, and consumer impact trails across backfills, rollbacks, and replays without erasing past facts.
12. Establish blameless, PII-safe incident runbooks and postmortem reports with clear accountability.

## 1. How RCA Differs from Closing a Ticket

### 1.1. Five Types of Information That Must Not Be Mixed

| Concept | Core Question | Illustrative Example |
| --- | --- | --- |
| **Symptom** | What was observed to be wrong? | Normalized bank table is missing 20/1,000 operation IDs. |
| **Trigger** | What event initiated the sequence? | Deploying transformation v2 at 07:20. |
| **Direct/proximate cause** | What mechanism directly produced the discrepancy? | `INNER JOIN` dropped 20 rows lacking merchant references. |
| **Systemic/control cause** | Why did the discrepancy bypass controls? | Missing keyset tests; adapter mapped `CHECK_ERROR` to PASS. |
| **Impact** | Who or which products suffered harm? | One report read incomplete snapshot S2; SLA slipped during restatement. |

**A trigger is not itself the cause.** Deploying v2 prior to the incident does not prove v2 broke things; you need **identical-input/source/reference comparisons across code versions** or per-hop evidence. Likewise, 20 missing operation keys do not automatically mean "20 customers were misbilled": bank operation grain may differ from payment/customer grain.

### 1.2. Immediate Patching Is Not Recurrence Prevention

| Activity | Purpose | Example |
| --- | --- | --- |
| **Containment** | Limit immediate blast radius. | Halt promotion, hold last-known-good, notify consumers. |
| **Correction** | Fix already-corrupted data/records. | Reprocess 20 operations, publish corrected snapshot S3. |
| **Corrective action** | Eliminate the active fault mechanism. | Fix join semantics; route missing references to HOLD/quarantine. |
| **Preventive action** | Stop the same class of failure elsewhere. | CI contract/keyset tests; schema/lineage reviews on critical joins. |
| **Detective control** | Catch recurrences if prevention fails. | Source→normalized keyset reconciliation; mandatory rule coverage. |
| **Mitigation/recovery** | Reduce harm if controls fail anyway. | Atomic snapshot gates, last-known-good, restatement runbook. |
| **Effectiveness verification** | Prove controls actually trigger. | Mutation test drops 1 key and proves gate blocks publication. |

One action may span categories, yet dossiers must record **target mechanism, behavior, and verification criteria** rather than slapping labels on vague promises.

### 1.3. RCA Focuses on Systems, Not Individual Blame

Unhelpful text: "A careless developer wrote a bad `JOIN`."

Verifiable statement: "Transformation v2 used an `INNER JOIN` against merchant reference where missing parents are permitted by contract; CI lacked missing-parent fixtures; release policy did not require per-hop keyset reconciliation; and the gate adapter converted `CHECK_ERROR` into `PASS`."

Individual actions may enter investigation where relevant, yet **"retrain engineers"** alone never fixes structural technical gaps. Build **tests that fail loudly, gates that block releases, clear ownership, and independent evidence**.

## 2. Incident Dossier Lifecycle

~~~mermaid
flowchart TD
    A[Alert / business report / audit finding] --> B[Register incident + scope/evidence]
    B --> C{Urgent impact or safety risk?}
    C -->|Yes| D[Contain: hold release, restrict usage, preserve evidence]
    C -->|No| E[Classify and prioritize]
    D --> E
    E --> F[Reconstruct timeline and versioned data context]
    F --> G[Competing hypotheses + per-hop tests]
    G --> H{Cause evidence sufficient?}
    H -->|No| I[UNKNOWN cause + bounded investigations]
    I --> G
    H -->|Yes| J[Confirmed mechanisms and failed controls]
    J --> K[CAPA with owners and acceptance criteria]
    K --> L[Implement + independently verify]
    L --> M[Revalidate snapshots and downstream consumers]
    M --> N{Effectiveness observed?}
    N -->|No| O[Reopen action and revise control]
    O --> K
    N -->|Yes| P[Approved closure + retained audit trail]
~~~

An incident **may** require quick containment snapshots before RCA completes; never wait for full root-cause certainty before holding suspect data. Conversely, closing an operational ticket when jobs go green **never** certifies CAPA effectiveness across an observation window.

### 2.1. Separate Decision Gates

~~~text
IMMEDIATE SAFETY:
  Is current data safe to publish/use?

CAUSE VALIDATION:
  Do independent observations support the proposed mechanism?

DATA RESTORATION:
  Are corrected keys and values verified in a new snapshot?

CONSUMER RECOVERY:
  Have exposed downstream artifacts been addressed?

CAPA EFFECTIVENESS:
  Will the same failure be prevented/detected/contained?

CLOSURE:
  Are owners, approvers, evidence and residual risks complete?
~~~

Never collapse all six gates into a single `status=DONE` field.

## 3. Incident Dossier: Mandatory Fields and Claim Limits

### 3.1. Incident Header

~~~text
incident_id / incident_schema_version
service_name = DATA_QUALITY
asset_id / business_owner / technical_owner
detected_at / first_seen_at / last_observed_at
severity / business_criticality / priority
tenant/source/field/business period
intended_usage / affected_grain
source/input/reference/output snapshot IDs
transformation_build_digest / policy_version
trigger_candidate / confirmed_cause_state
release_state / active_snapshot_at_detection
status / incident_commander / escalation_route
evidence_index_ref / retention_classification
~~~

**Versioning rule:** `asset_id` identifies a logical data product; `snapshot_id` identifies one concrete dataset state. An alert on snapshot S2 is never resolved solely because raw S3 passed checks without generating and validating the matching downstream S3 output.

### 3.2. Measurement Record

Every check measurement record requires:

~~~text
rule_id / dimension / rule_version / policy_version
measurement_state / outcome
numerator / denominator / units
expected_keyset_reference / observed_keyset_reference
business_identity_grain / eligibility predicate
sampling_coverage / full_scan_complete
evaluation_id / executed_by / checker_version
data_snapshot_id / reference_snapshot_id
verified_at / evidence_ref
~~~

If a query short-circuits after spotting one missing key, you have a **confirmed failure**, yet `missing_total` must remain **`UNKNOWN`**, not `1`. If a checker fails to connect, never log `invalid_count=0` or `completeness=100%`.

### 3.3. Multi-Clock Timelines

| Timestamp | Meaning | Misinterpretation Risk |
| --- | --- | --- |
| `event_time` | When the business transaction occurred. | Not when ingestion received it. |
| `source_published_at` | Source confirmed manifest/data issuance. | Differs from full ingestion receipt time. |
| `ingested_at` | System recorded physical receipt. | Retries arrive late. |
| `transformed_at` | Candidate snapshot computed. | Does not mean snapshot was published. |
| `published_at` | Active serving pointer promoted. | Does not mean all consumers read it. |
| `detected_at` | Monitor flagged finding. | May lag hours after error onset. |
| `notified_at/ack_at` | Alert sent/acknowledged. | Transport ACK ≠ human ACK. |
| `corrected_at` | Fix or candidate snapshot produced. | Not necessarily revalidated yet. |
| `verified_at` | Controls/quality rules evaluated. | Must bind snapshot/version metadata. |
| `consumer_restated_at` | Downstream reports, models, or caches fixed. | Never erases past SLA breaches. |

Store timestamps in UTC alongside the **business calendar/timezone** and deadline policy. Keep out-of-order events aligned by **both event time and observation time** without tampering with timestamps to make timelines look cleaner.

### 3.4. Separating Facts, Hypotheses, and Decisions

| Field | Meaning |
| --- | --- |
| `FACT_CONFIRMED` | Backed by direct, reproducible evidence, queries, or manifests. |
| `HYPOTHESIS_OPEN` | Candidate explanation matching observations, awaiting validation. |
| `HYPOTHESIS_REJECTED` | Falsified by tests meeting all required preconditions. |
| `CAUSE_SUPPORTED` | Strong aligned evidence, yet competing variables remain uneliminated. |
| `CAUSE_CONFIRMED` | Causal test/chain meets review standards and owner sign-off. |
| `UNKNOWN/NOT_MEASURED` | Insufficient data; document scope limits transparently. |
| `DECISION_APPROVED` | HOLD, rollback, or release action signed by authorized owner. |

Never write "confirmed" when evidence consists only of deploy-time correlation or lineage proximity. Conversely, never cite "unproven cause" as an excuse to skip containment when facing **critical data integrity risk**.

## 4. Running Case Study: 20 Bank Operation IDs Silently Dropped Pre-Publish

### 4.1. Context and Data Contract

A simulated data product:

~~~text
asset: settlement_daily
tenant: A
business_date: 2026-12-09
intended_usage: financial_settlement
deadline: 2026-12-10T08:00:00+07:00

source: BANK_SETTLEMENT
source_manifest: BANK-MANIFEST-09 (authoritative COMPLETE)
expected distinct (tenant,bank_operation_id): 1000
raw physical receipts: 1012
raw distinct operation IDs: 1000
exact duplicate receipts: 12

normalized_bank v2:
  distinct operation IDs: 980
  quarantine cases: 0
  missing vs raw: 20

candidate settlement snapshot: SETTLEMENT-S2
previous verified snapshot: SETTLEMENT-S1
~~~

**Contract assumption for this lesson:** across the raw → normalized boundary, every bank operation listed in a `COMPLETE` manifest must receive **exactly one decision**: accepted, quarantined, or held/rejected with reason—never silently dropped. Here, 20 IDs sit outside `normalized` while quarantine/hold counts read zero. Because cardinality between `bank_operation` and `payment`/`customer` may vary, never assume "20 customers lost money."

### 4.2. The Faulty Transformation

Code v2 changed merchant enrichment:

~~~sql
-- ANTI-PATTERN: INNER JOIN silently drops bank ops
-- lacking a merchant reference as of business_date.
SELECT b.tenant_id, b.bank_operation_id,
       b.amount_minor, b.currency, m.segment
FROM raw_bank AS b
JOIN merchant_dim AS m
  ON m.tenant_id = b.tenant_id
 AND m.merchant_id = b.merchant_id
 AND b.business_date >= m.valid_from
 AND b.business_date < m.valid_to;
~~~

If 20 bank operations lacked a matching merchant row, `INNER JOIN` vanished them. Yet this stays an **initial hypothesis** until raw captures, references, normalized outputs, source manifests, and code versions are reconciled.

Never blindly swap in `LEFT JOIN`: if merchant reference is mandatory, unmatched rows belong in **HOLD/quarantine**; if optional, keep the normalized record tagged `UNRESOLVED_REFERENCE` and gate downstream dependent rules. Ensure **complete decision coverage** rather than treating join syntax changes as business correctness.

### 4.3. Second Gap: Control Check Failed to Block Publish

In the incident, an authoritative ledger checker timed out, and the release gate adapter ran:

~~~text
checker measurement = CHECK_ERROR
checker outcome     = UNKNOWN

INCORRECT release adapter:
  if returned_violation_rows == 0: PASS

because checker never returned rows:
  reported gate state = PASS (false)
~~~

This is an **independent control defect**: regardless of transformation bugs, mandatory DQ gates must **`HOLD`/`BLOCK`** and retain the previous good snapshot whenever a checker errors out—never converting an outage into PASS.

### 4.4. Simulated Evidenced Timeline

| Time (UTC+07:00) | Event | Evidence |
| --- | --- | --- |
| 07:15 | Code v2 deployed to staging/serving pipeline. | Build digest / migration log. |
| 07:22 | Raw source manifest confirmed 1,000 distinct IDs. | Manifest + keyset digest. |
| 07:35 | v2 produced normalized output with 980 IDs; 20 keys lacked decisions. | Snapshot + anti-join evidence. |
| 07:42 | Mandatory ledger checker returned `CHECK_ERROR`. | Checker execution ID, timeout trace. |
| 07:45 | Buggy release adapter mapped empty violation set to PASS. | Policy adapter version/log. |
| 07:57 | `SETTLEMENT-S2` published. | Atomic pointer/history log. |
| 08:00 | Data-readiness SLA deadline passed. | Contract deadline. |
| 08:05 | `finance_report` read S2 and generated report. | Verified refresh/read log. |
| 08:12 | Source-to-output keyset monitor flagged 20 missing IDs. | Evaluation + expected registry. |
| 08:20 | Data owner halted promotion and flagged S2 untrusted. | Incident decision log. |
| 09:30 | Code and reference handling fixed; S3 passed full mandatory DQ. | New artifact/evaluation. |
| 10:00 | Finance report restated from S3; stale export flagged for cleanup. | Consumer recovery evidence. |

**Strictly within fixture evidence:** `finance_report` **did read** bad S2; exact financial accuracy impact still requires comparing S2/S3 reports against the authoritative ledger rather than stopping at `"read S2"`. While file generation technically beat 08:00, **usable-data readiness** slipped **90 minutes** until 09:30 under the illustrative contract.

### 4.5. Two Causal Streams Requiring Parallel Remediation

~~~mermaid
flowchart TD
    X[Merchant reference lacks 20 keys as-of] --> J[INNER JOIN drops 20 raw bank ops]
    J --> Y[Normalized output misses 20 keys]
    T[Test suite lacks missing-parent case] --> J
    Y --> Z[Candidate settlement S2 corrupted/incomplete]
    C[Ledger checker times out] --> A[CHECK_ERROR]
    P[Adapter treats zero violation rows as PASS] --> G[Gate fails to block]
    A --> G
    Z --> B{Promoted to published?}
    G --> B
    B -->|Bad policy: yes| E[S2 gets published]
    E --> R[Finance report reads S2]
    R --> I[Assess confirmed business impact]
~~~

This diagram illustrates a **testable causal hypothesis graph**, not self-proving truth. Verify each edge against SQL changesets, reference snapshots, transformation fixtures, checker outcomes, and live publish/consumer logs.

## 5. Building an Evidence Ledger and Ensuring Reproducibility

### 5.1. Evidence Goes Far Beyond Dashboard Screenshots

Dashboards frequently display aggregated, sampled, or cached numbers. Every evidence entry should identify **the underlying artifact, collector, and verification method**:

~~~text
evidence_id
incident_id / evidence_type
source_system / collector_identity
asset/snapshot/evaluation/build/policy/reference IDs
captured_at / data_as_of / business_period
evidence_integrity_digest / format_version
query_or_test_definition_digest
result_summary / units / exactness
access_classification / opaque_storage_ref
verification_status / reviewer
superseded_by / redaction_status / retention_until
~~~

**Never** dump full raw payloads inside the incident ticket. For financial, personal, or restricted records, persist **aggregate counts, keyset digests, and restricted references**, auditing raw evidence access separately.

### 5.2. Four Tiers of Evidence

| Tier | Example | Role in RCA |
| --- | --- | --- |
| **Direct/authoritative** | Signed/authorized source manifest; verified keysets; DB transaction/publish logs. | Establishes confirmed facts in scope. |
| **Reproducible measurement** | SQL anti-joins over pinned snapshots, versioned queries, independent expected fixtures. | Tests mechanisms under explicit preconditions. |
| **Corroborating** | Job logs, traces, metrics, correlated alerts. | Supports timelines/hypotheses; may lack full scope. |
| **Anecdotal/inferred** | "System felt slow since deploy"; guessing from table names. | Sparks hypotheses; never settles causation. |

Never cite clean logs ("no exceptions thrown") as proof no records dropped: silent data drops rarely raise exceptions. Conversely, a SQL query joining mismatched source/reference snapshots proves **faulty test context**, not broken data.

### 5.3. Version Traceability

Minimum version metadata:

~~~text
incident: INC-DQ-20261210-01
source_manifest: BANK-MANIFEST-09
source_snapshot: RAW-BANK-09-S1
reference_snapshot: MERCHANT-DIM-R7
code_build_before: sha256:illustrative-v1
code_build_after: sha256:illustrative-v2
output_snapshot_bad: SETTLEMENT-S2
output_snapshot_corrected: SETTLEMENT-S3
rule_registry: DQ-POLICY-v3
quality_evaluation_bad: EVAL-S2
quality_evaluation_corrected: EVAL-S3
consumer_read: FINANCE-READ-S2-0805
~~~

Recording mutable names like `manifest_id` or `snapshot_id` **is not enough** if they can be overwritten. Pin immutable cryptographic digests, commit hashes, or immutable version pointers. Here `sha256:illustrative-v2` is strictly a placeholder; real dossiers must record valid digests.

### 5.4. Immutable Evidence with Versioned Corrections

When reviewers refute an earlier hypothesis:

~~~text
E1: "20 bank operations missing in normalized" [confirmed]
E2: "Bank producer did not deliver 20" [hypothesis]
E3: "Raw has all 1000 keys" [confirmed]
E4: E2 rejected based on E3 + source manifests
E5: "Inner join removed 20 unmatched merchant IDs"
    [confirmed after controlled reproduction]
~~~

Never delete `E2` to pretend the team guessed right from minute one. Preserving hypothesis progression and approvals anchors **blameless review** and organizational learning.

### 5.5. Separating Correlation from Causal Proof

Deploying v2 shortly before keyset drops creates correlation. Causal proof requires stronger intervention:

~~~text
Source snapshot fixed: RAW-BANK-09-S1
Reference snapshot fixed: MERCHANT-DIM-R7
Business period and tenant fixed

transform_v1(input, reference) -> 1000 covered decisions
transform_v2(input, reference) -> 980 covered decisions

v2 with missing-parent fix -> 1000 covered decisions
mutation: remove one merchant reference
  expected: hold/quarantine that bank operation,
  not silently drop it
~~~

**Verify output semantics, not just `COUNT(*)`.** If v1 emitted 1,000 rows by duplicating 20 different keys, matching 1,000 fails to prove correctness. Check expected vs. observed keysets, decision partitions, and per-key amounts/currencies.

## 6. Root-Cause Methods: Using Each Tool Properly

### 6.1. Branching 5 Whys

Data-loss branch:

| Why | Testable Answer | Required Evidence |
| --- | --- | --- |
| 1. Why did settlement miss 20 operations? | Normalized bank dropped 20 keys. | Source → normalized anti-join. |
| 2. Why did normalized drop them? | `INNER JOIN` found no merchant dim matches for 20 keys. | SQL execution plan, joined vs. unmatched keysets. |
| 3. Why did the join filter them out? | v2 replaced `LEFT JOIN` / hold path with `JOIN` during refactoring. | Code diff, change ticket, tests. |
| 4. Why didn't CI catch it? | No missing-reference fixture or `input == accepted + quarantine + hold` invariant. | Test catalog/coverage, mutation tests. |
| 5. Why wasn't the invariant mandatory? | Rule contract lacked source-to-output decision coverage guarantees. | Policy review / sign-off history. |

Control-escape branch:

| Why | Testable Answer | Required Evidence |
| --- | --- | --- |
| 1. Why did corrupt S2 publish? | Release gate returned PASS. | Publish decision and evaluation logs. |
| 2. Why did gate pass despite checker error? | Adapter treated zero rows as zero violations. | Adapter code and unit tests. |
| 3. Why did the adapter allow that? | Checker contract lacked typed measurement states. | API schema / migration logs. |
| 4. Why wasn't it caught in review? | Tests omitted `CHECK_ERROR → HOLD`; CI relied only on exit code 0. | CI test logs / branch protections. |
| 5. Why wasn't fail-closed enforced? | Mandatory expected rules were never cross-checked against executions. | Rule registry and release policy. |

**Never** force every chain to exactly five steps. Stop once you reach actionable, verifiable mechanisms and controls; multiple independent branches often coexist. Asking "why was the human careless?" rarely helps unless exposing systemic control or environment gaps.

### 6.2. Ishikawa (Fishbone) as a Hypothesis Checklist

| Branch | Questions to Ask |
| --- | --- |
| **Data/source** | Is the manifest complete? How are keys normalized? Did late source revisions arrive? |
| **Method/algorithm** | Do filters, joins, dedups, and aggregations preserve grain and business semantics? |
| **Machine/infrastructure** | Checker timeouts, DB outages, resource caps, or partial migrations? |
| **Measurement/control** | Did all expected rules run? Are checker states typed? Do gates fail closed? |
| **People/ownership** | Who owns contracts, incident triage, and release sign-off? |
| **Process/governance** | Change reviews, canaries, rollbacks, mandatory CAPAs, privacy approvals? |
| **Environment/time** | Business deadlines, reference `as_of`, tenant scoping, deploy windows? |

Fishbones ensure **hypothesis completeness**, without proving which bone caused the failure. Each candidate needs an owner, verification test, and explicit state.

### 6.3. Fault Tree: Why Did Defective Data Reach Consumers?

Top event:

\[
T=\text{consumer ingests a snapshot containing bad data}.
\]

In this scenario, model via logical `AND`:

\[
T = D \land P \land R
\]

where:

- \(D\): candidate snapshot contains a confirmed data defect.
- \(P\): defective candidate **gets published** past the release gate.
- \(R\): consumer **reads/uses** that snapshot.

This is a **logical condition model** for necessary factors in this scenario, **not probabilities**. Every leaf requires independent evidence. Note that when \(D=\text{true}, P=\text{false}\), **wrong-value exposure** via serving stops, yet **consumer timeliness impact** can still arise.

For **duplicate external payment effects**, draw a separate fault tree honoring distinct transaction boundaries across Kafka delivery, DB outboxes, and third-party payment providers—never reuse the exact same \(T\) blindly across every incident class.

### 6.4. Causal Graphs and Adversarial Counterfactuals

Never stop at `"RCA: SQL JOIN bug"`. Frame explicit **counterfactual checks**:

- Holding source/reference fixed and swapping v2 for patched code, do the 20 keys stop silently vanishing?
- With complete merchant references, does v2 fail at all?
- If the checker times out while the adapter is patched, does candidate S2 get blocked?
- When gates block S2 past the finance deadline, how does consumer timeliness visibility behave?

These separate **defect creation**, **detection gaps**, **release bypasses**, and **consumer exposure**. Patching one branch does not guarantee safety on the others.

### 6.5. Falsification Tests

Give every hypothesis clear criteria that would **disprove** it:

~~~text
H1: BANK producer omitted 20 IDs.
  Falsify: source manifest + raw keyset show all 1000
  at the same authoritative snapshot, with verified intake.

H2: INNER JOIN dropped 20 IDs.
  Falsify: unmatched-merchant input IDs do not overlap
  with the exact normalized-missing keyset.

H3: Gate adapter mapped CHECK_ERROR to PASS.
  Falsify: signed release attestation proves mandatory
  checker COMPLETE/PASS on exact S2 and policy version.

H4: Finance report used S2.
  Falsify or refine: verified read/audit logs show only S1;
  require read-logging coverage before asserting no exposure.
~~~

Refuting one hypothesis never automatically confirms its rival. Track independent **evidence states** and observation coverage per claim.

## 7. Scoping Blast Radius Before Declaring "Fixed"

### 7.1. Three-Axis Impact Matrix

**Data impact:** affected rows, keys, and values per source, field, tenant, business period, and snapshot.

**Consumer exposure:** dependency lineage paths, active/read snapshots, refreshes, exports, ML artifacts, and business criticality.

**Operational & business impact:** missed deadlines, broken quality gates, delayed settlements, wrong reports, external side effects, privacy/permission issues.

Never infer "20 missing operation keys = 20 wrong refunds" without reconciling `operation → payment → report line` mapping. Likewise, never assume a consumer received wrong values purely because it appears downstream in a lineage graph.

### 7.2. Case Impact Table

| System | Dependency Basis | Current Evidence | Conclusion |
| --- | --- | --- | --- |
| `finance_report` | `settlement_daily`. | Verified read of S2 at 08:05. | **`EXPOSURE_CONFIRMED`**; reconcile S2 vs. S3 reports. |
| `risk_feature_daily` | Bank-match features from settlement. | Feature job held; zero confirmed reads. | **`POTENTIAL / BLOCKED_BEFORE_USE`** per metadata. |
| `payment_status_api` | Gateway normalized status, skips bank table. | Verified field-level lineage to a different snapshot. | May be `NOT_IMPACTED_VERIFIED` if graph/log coverage holds. |
| `exported_finance_pdf` | Offline exported report artifacts. | Export logs not yet audited. | **`UNKNOWN_EXPORT_EXPOSURE`** until verified. |
| `merchant_settlement_processor` | Possibly consumes confirmed bank ops. | Unverified business operation linkage. | **`UNKNOWN_BUSINESS_EFFECT`**; never guess. |

Even a consumer that **never read corrupt data** can suffer a **timeliness impact** waiting for a delayed clean snapshot past its deadline.

### 7.3. Four Impact Confirmation Tiers

~~~text
POTENTIAL_DEPENDENCY:
  graph path may carry affected field/scope

BLOCKED_BEFORE_USE:
  candidate is contained; no verified use via covered channels

EXPOSURE_CONFIRMED:
  consumer actually read/processed the affected snapshot

BUSINESS_EFFECT_CONFIRMED:
  wrong report/decision/external effect demonstrated
  from independent business records
~~~

When lineage graphs, read logs, or export inventories lack coverage, report **`UNKNOWN_COVERAGE`**, **never** `NOT_IMPACTED`. Even once consumption exposure is confirmed, that does not establish net financial misstatement without per-key authoritative ledger reconciliation.

### 7.4. Historical SLAs and `as_of` Semantics

Suppose the first usable post-fix snapshot S3 lands at 09:30 against an 08:00 deadline:

\[
\text{usable-data lateness}=90\ \text{minutes}.
\]

S3 may satisfy **completeness and accuracy** upon recovery, while **historical timeliness at the original deadline remains FAIL**. Never overwrite S3's `ready_at` back to source `event_time` to beautify SLA charts. Log bad release (07:57), consumer read (08:05), and report restatement (10:00) as distinct immutable events.

### 7.5. Quarantine and Rejects Are Not "Disappeared"

At each pipeline hop, enforce decision conservation:

\[
\begin{aligned}
\text{ExpectedEligibleKeys}
&=\text{AcceptedKeys}\;\dot\cup\;
\text{QuarantineKeys}\;\dot\cup\\
&\quad\text{HoldKeys}\;\dot\cup\;\text{RejectedKeys}
\end{aligned}
\]

within a **fixed snapshot, policy, and scope** whenever contracts demand one current decision per eligible key, where \(\dot\cup\) denotes disjoint union. Records violating multiple rules must **never** be counted multiple times as separate business keys. Where physical retries exist, deduplicate by logical ID and revision **prior** to measuring decision coverage.

If 20 unmatched-merchant operations route cleanly into `HOLD`, **silent loss is fixed**, yet serving tables still lack 20 valid business operations and must remain gated if settlement demands 100% resolved operations. CAPAs must track both **decision coverage** and **usable accepted coverage**.

## 8. Investigation Playbook Across the Six DQ Dimensions

Not every incident shares one failure mode. Map **dimension → failure modes → evidence → controls**:

| Dimension | Symptom Examples | First-Bad-Hop Check | Typical CAPAs |
| --- | --- | --- | --- |
| **Completeness** | Missing source files/keys/fields; join drops. | Manifest vs. raw, raw vs. normalized, decision coverage. | Expected keyset registry, anti-join gates, no silent drops. |
| **Validity** | Wrong amount types/enums; missing nested JSON fields. | Raw parse → validated state; path-level errors. | Schema-evolution tests, typed reject/hold/quarantine, coverage. |
| **Accuracy** | Amounts disagree with authoritative ledgers. | Per-key amount, currency, reference comparison. | Independent ledger oracles, explicit money units/rounding contracts. |
| **Consistency** | Orphan parents, cross-tenant joins, SCD overlaps. | Reference snapshots, temporal join cardinality. | Tenant-scoped join contracts, valid-time tests, orphan policies. |
| **Uniqueness** | Duplicate current logical rows; double business effects. | Receipt → dedup → operation ledger reconciliation. | Stable identities, unique business keys, idempotent inbox/outbox. |
| **Timeliness** | Late sources or stale consumer refreshes. | Deadline → source ready → publish → consumer read. | Source heartbeats, watermark finality, SLA alerts/owners. |

### 8.1. One Incident Can Touch Multiple Dimensions

For example, `INNER JOIN` dropping 20 bank operations hits:

- **Completeness:** normalized misses 20 expected keys (confirmed if manifest/keys verify).
- **Consistency:** 20 merchant references are unresolved—though determining whether they represent **true orphans, late data, or pending loads** depends on contract `as_of` before blaming the source.
- **Accuracy:** settlement totals understate if those 20 belong in the payout, requiring authoritative per-operation amounts rather than row counts alone.
- **Timeliness:** usable corrected snapshot arrives past deadline.
- **Uniqueness:** 12 exact physical retries do not equal 12 extra business operations; never mix them into the missing-20 math.
- **Validity:** missing merchant references may breach conditional rules depending on field eligibility contracts.

When multiple rules fail across those 20 keys, do not compute `20 × rule_count` as "bad records." Track **rule findings** and **distinct affected business identities** separately.

### 8.2. Proper Denominators and Unmeasured States

With 1,000 expected source business IDs, 1,012 raw receipts, and 1,000 distinct IDs:

\[
\operatorname{RawKeyCoverage}=1000/1000=100\%.
\]

\[
\operatorname{NormalizedKeyCoverage}=980/1000=98\%.
\]

\[
\operatorname{ExactRetryReceipts}=1012-1000=12.
\]

Label the 12 excess receipts "exact retries" **only if all 12 genuinely match key, revision, and canonical payload**; raw subtraction alone never proves zero conflicts. If corrections or hash conflicts exist, separate `source_event_versions`, `current_logical_ids`, and `physical_receipts`.

### 8.3. Measurement Errors Differ from Data Errors

| Measurement State | Outcome | RCA Interpretation |
| --- | --- | --- |
| `COMPLETE` | `PASS` | Rule measured full scope and passed; does not certify other rules. |
| `COMPLETE` | `FAIL` | Defect confirmed within full scope; investigate mechanism and impact. |
| `PENDING` | `UNKNOWN` | Awaiting manifest, window, or source finality; correctness unknown. |
| `CHECK_ERROR` | `UNKNOWN` | Checker, DB, reference, or parser errored; **control/observability incident**. |
| `MISSING_RESULT` | `UNKNOWN` | Expected rule never executed; missing coverage / control failure. |
| `PARTIAL_WITH_CONFIRMED_FAIL` | `FAIL` | Violation seen, yet full scope count stays `UNKNOWN`. |
| `NOT_APPLICABLE` | `N/A` | Valid only with proven applicability preconditions. |

An incident can involve **data failures** and **checker failures** concurrently, assigned to distinct owners and remediations. A missing rule result must never count as zero violations.

## 9. PostgreSQL Lab: Small Fixture Reproducing the JOIN Loss

These SQL scripts target **PostgreSQL 14+** using `TEMP` tables inside a single session on an **isolated test database**. Never execute them in production or mix real snapshots/references. This six-operation fixture scales down the 1,000/980 scenario to demonstrate mechanics; never cite 2/6 as a production defect rate.

### 9.1. Independent Source Manifest/Keyset Oracle

~~~sql
CREATE TEMP TABLE rca_expected_bank_keys (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    bank_operation_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    manifest_id TEXT NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system,
        bank_operation_id, business_date
    )
);

-- Golden expected keys defined by authoritative source manifest;
-- NEVER derived automatically from actual output.
INSERT INTO rca_expected_bank_keys VALUES
 ('A','BANK_SETTLEMENT','B101',DATE '2026-12-09','M09'),
 ('A','BANK_SETTLEMENT','B102',DATE '2026-12-09','M09'),
 ('A','BANK_SETTLEMENT','B103',DATE '2026-12-09','M09'),
 ('A','BANK_SETTLEMENT','B104',DATE '2026-12-09','M09'),
 ('A','BANK_SETTLEMENT','B105',DATE '2026-12-09','M09'),
 ('A','BANK_SETTLEMENT','B106',DATE '2026-12-09','M09');
~~~

**Precondition:** source manifest `M09` is `COMPLETE` and authoritative for `A / BANK_SETTLEMENT / 2026-12-09`. Never take `COUNT(*)` from outputs as expected counts, otherwise whole-batch absences vanish from both sides.

### 9.2. Raw Receipts Including One Exact Retry

~~~sql
CREATE TEMP TABLE rca_raw_bank (
    receipt_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    bank_operation_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL,
    merchant_id TEXT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency TEXT NOT NULL,
    business_date DATE NOT NULL,
    canonical_fingerprint TEXT NOT NULL
);

INSERT INTO rca_raw_bank VALUES
 ('r1','A','BANK_SETTLEMENT','B101',1,'M1',
  10000,'VND',DATE '2026-12-09','FP101'),
 ('r2','A','BANK_SETTLEMENT','B102',1,'M2',
   5000,'VND',DATE '2026-12-09','FP102'),
 ('r3','A','BANK_SETTLEMENT','B103',1,'M3',
   2000,'VND',DATE '2026-12-09','FP103'),
 ('r4','A','BANK_SETTLEMENT','B104',1,'M4',
   4000,'VND',DATE '2026-12-09','FP104'),
 ('r5','A','BANK_SETTLEMENT','B105',1,'M5',
   7000,'VND',DATE '2026-12-09','FP105'),
 ('r6','A','BANK_SETTLEMENT','B106',1,'M6',
   8000,'VND',DATE '2026-12-09','FP106'),
 ('r7','A','BANK_SETTLEMENT','B101',1,'M1',
  10000,'VND',DATE '2026-12-09','FP101');

SELECT
  COUNT(*) AS physical_receipts,
  COUNT(DISTINCT (
    tenant_id,source_system,bank_operation_id
  )) AS distinct_logical_operation_ids,
  COUNT(DISTINCT (
    tenant_id,source_system,
    bank_operation_id,source_revision
  )) AS distinct_operation_versions
FROM rca_raw_bank;
~~~

Expect **7 physical receipts, 6 distinct logical operation IDs, and 6 source versions**. `r7` is an exact retry of `B101/rev1`. Never run `SELECT DISTINCT bank_operation_id` blindly if differing canonical fingerprints signal a payload conflict.

### 9.3. Seeding Merchant References Missing Two IDs

~~~sql
CREATE TEMP TABLE rca_merchant_dim (
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    segment TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE NOT NULL,
    PRIMARY KEY (
        tenant_id, merchant_id, valid_from
    ),
    CHECK (valid_to > valid_from)
);

INSERT INTO rca_merchant_dim VALUES
 ('A','M1','RETAIL', DATE '2026-01-01',DATE '2027-01-01'),
 ('A','M2','RETAIL', DATE '2026-01-01',DATE '2027-01-01'),
 ('A','M3','FOOD',   DATE '2026-01-01',DATE '2027-01-01'),
 ('A','M4','TRAVEL', DATE '2026-01-01',DATE '2027-01-01');

-- M5 and M6 intentionally lack valid references as of
-- business date 2026-12-09.
~~~

**This models a pinned reference snapshot**, not a claim that M5/M6 are invalid merchants. In production, parent dimensions can arrive late; use `PENDING_REFERENCE`/HOLD states prior to finality before declaring permanent orphans.

### 9.4. Reproducing Broken Transformation v2

~~~sql
CREATE TEMP TABLE rca_current_raw AS
SELECT DISTINCT ON (
    tenant_id, source_system, bank_operation_id
)
    tenant_id, source_system, bank_operation_id,
    source_revision, merchant_id,
    amount_minor, currency, business_date
FROM rca_raw_bank
ORDER BY tenant_id, source_system,
         bank_operation_id, source_revision DESC,
         receipt_id ASC;

-- Illustrates current-record selection only after fingerprint check.
-- Never pick an arbitrary "winner" via receipt_id on conflicts.
ALTER TABLE rca_current_raw ADD PRIMARY KEY (
    tenant_id, source_system, bank_operation_id
);

CREATE TEMP TABLE rca_normalized_bad AS
SELECT b.tenant_id,b.source_system,b.bank_operation_id,
       b.amount_minor,b.currency,b.business_date,
       m.segment
FROM rca_current_raw AS b
JOIN rca_merchant_dim AS m
  ON m.tenant_id = b.tenant_id
 AND m.merchant_id = b.merchant_id
 AND b.business_date >= m.valid_from
 AND b.business_date < m.valid_to;

SELECT COUNT(*) AS normalized_rows
FROM rca_normalized_bad;
~~~

Expect `4 normalized rows`, because B105 and B106 had no merchant matches. **If** merchant dimensions hold overlapping validity windows, joins can also **multiply rows**; enforce cardinality checks alongside missing-key checks.

### 9.5. Per-Hop Anti-Joins: Pinpointing the First Bad Hop

~~~sql
WITH expected AS (
    SELECT tenant_id,source_system,bank_operation_id
    FROM rca_expected_bank_keys
),
raw_keys AS (
    SELECT DISTINCT tenant_id,source_system,bank_operation_id
    FROM rca_current_raw
),
normalized_keys AS (
    SELECT DISTINCT tenant_id,source_system,bank_operation_id
    FROM rca_normalized_bad
),
missing_in_raw AS (
    SELECT * FROM expected
    EXCEPT SELECT * FROM raw_keys
),
missing_in_normalized AS (
    SELECT * FROM raw_keys
    EXCEPT SELECT * FROM normalized_keys
)
SELECT 'EXPECTED_TO_RAW_MISSING' AS hop_state, *
FROM missing_in_raw
UNION ALL
SELECT 'RAW_TO_NORMALIZED_MISSING' AS hop_state, *
FROM missing_in_normalized
ORDER BY hop_state,bank_operation_id;
~~~

Expect **zero `EXPECTED_TO_RAW` drops** and **two `RAW_TO_NORMALIZED` drops: `B105, B106`**. This provides strong proof that loss occurs at transformation under pinned preconditions.

**Still insufficient alone for final root cause:** prove B105/B106 specifically vanished inside the `INNER JOIN` due to unmatched merchants rather than output overwrites or bad dedup. Run the next query.

### 9.6. Correlating Missing Keys with Merchant References

~~~sql
WITH missing AS (
    SELECT b.*
    FROM rca_current_raw AS b
    LEFT JOIN rca_normalized_bad AS o
      ON o.tenant_id = b.tenant_id
     AND o.source_system = b.source_system
     AND o.bank_operation_id = b.bank_operation_id
    WHERE o.bank_operation_id IS NULL
)
SELECT
    x.bank_operation_id,x.merchant_id,
    COUNT(m.merchant_id) AS merchant_matches
FROM missing AS x
LEFT JOIN rca_merchant_dim AS m
  ON m.tenant_id = x.tenant_id
 AND m.merchant_id = x.merchant_id
 AND x.business_date >= m.valid_from
 AND x.business_date < m.valid_to
GROUP BY x.bank_operation_id,x.merchant_id
ORDER BY x.bank_operation_id;
~~~

Expect **`B105/M5 = 0 matches`** and **`B106/M6 = 0 matches`**. To confirm causation, execute controlled v1 vs. v2 runs on matching inputs/references alongside a variant that eliminates silent drops.

### 9.7. Checking Extra Keys and Multiplicity, Not Just Drops

~~~sql
WITH raw_keys AS (
    SELECT tenant_id,source_system,bank_operation_id
    FROM rca_current_raw
),
normalized_keys AS (
    SELECT DISTINCT tenant_id,source_system,bank_operation_id
    FROM rca_normalized_bad
),
extra AS (
    SELECT * FROM normalized_keys
    EXCEPT SELECT * FROM raw_keys
)
SELECT * FROM extra;

SELECT tenant_id,source_system,bank_operation_id,
       COUNT(*) AS normalized_rows
FROM rca_normalized_bad
GROUP BY tenant_id,source_system,bank_operation_id
HAVING COUNT(*) <> 1;
~~~

Expect **0 rows** from both queries on the current fixture. Had M1 held two overlapping active ranges, normalized outputs would duplicate B101—set anti-joins would still return 0, yet the **multiplicity query would fail**.

### 9.8. SQL Assertions That Actually Fail the Test Runner

~~~sql
DO $$
DECLARE
    expected_count BIGINT;
    accounted_count BIGINT;
BEGIN
    SELECT COUNT(*) INTO expected_count
    FROM rca_expected_bank_keys;

    SELECT COUNT(DISTINCT (
        tenant_id,source_system,bank_operation_id
    )) INTO accounted_count
    FROM rca_normalized_bad;

    IF accounted_count <> expected_count THEN
        RAISE EXCEPTION
            'DQ decision/keyset coverage FAIL: % of %',
            accounted_count, expected_count;
    END IF;
END
$$;
~~~

On this fixture, the block **deliberately raises an exception** because `4 != 6`. Invoke with `psql -X -v ON_ERROR_STOP=1` to exit non-zero; merely selecting violation rows leaves CI green. Note that comparing counts alone is **insufficient as a full production gate**: verify bidirectional keysets, multiplicity, accepted/quarantine/hold routing, and snapshot matching. The snippet demonstrates assertion failure propagation.

## 10. SQL: Modeling the Proper Fix via Decision Partitions

### 10.1. Goal: Missing References Must Not Make Operations Vanish

Instead of filtering operations silently out of `normalized`, assign **exactly one decision per current logical key**:

~~~text
MATCHED_REFERENCE:
    accepted with verified merchant/segment

UNRESOLVED_REFERENCE:
    hold/quarantine with reason and evidence

REFERENCE_CHECK_ERROR:
    measurement/checker unknown; block release

KEY_PAYLOAD_CONFLICT:
    hold conflicting same-key revision records
~~~

Real workflows distinguish **pending references** (prior to finality) from **confirmed orphans** (post-finality). Here missing merchants route to `HOLD`, avoiding blaming merchant quality before verifying reference completeness.

### 10.2. Building the Decision Table with One Status per Key

~~~sql
CREATE TEMP TABLE rca_decision_fixed AS
SELECT
    b.tenant_id,b.source_system,b.bank_operation_id,
    b.amount_minor,b.currency,b.business_date,
    CASE
      WHEN COUNT(m.merchant_id) = 1
        THEN 'ACCEPT'
      WHEN COUNT(m.merchant_id) = 0
        THEN 'HOLD'
      ELSE 'HOLD'
    END AS decision,
    CASE
      WHEN COUNT(m.merchant_id) = 0
        THEN 'MISSING_MERCHANT_REFERENCE'
      WHEN COUNT(m.merchant_id) > 1
        THEN 'AMBIGUOUS_MERCHANT_REFERENCE'
      ELSE NULL
    END AS reason_code
FROM rca_current_raw AS b
LEFT JOIN rca_merchant_dim AS m
  ON m.tenant_id = b.tenant_id
 AND m.merchant_id = b.merchant_id
 AND b.business_date >= m.valid_from
 AND b.business_date < m.valid_to
GROUP BY
    b.tenant_id,b.source_system,b.bank_operation_id,
    b.amount_minor,b.currency,b.business_date;

SELECT decision,reason_code,COUNT(*) AS operations
FROM rca_decision_fixed
GROUP BY decision,reason_code
ORDER BY decision,reason_code;
~~~

Expect **4 `ACCEPT`** and **2 `HOLD / MISSING_MERCHANT_REFERENCE`**. Zero silent drops: **6/6 expected current IDs hold explicit decisions**. Yet because `settlement_daily` requires resolved usable bank operations, it **must still hold release** (`HOLD != ACCEPT`).

### 10.3. Bidirectional Keyset Verification on Decisions

~~~sql
WITH expected AS (
    SELECT tenant_id,source_system,bank_operation_id
    FROM rca_expected_bank_keys
),
actual AS (
    SELECT tenant_id,source_system,bank_operation_id
    FROM rca_decision_fixed
),
missing AS (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
),
extra AS (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
),
duplicates AS (
    SELECT tenant_id,source_system,bank_operation_id,
           COUNT(*) AS decision_count
    FROM rca_decision_fixed
    GROUP BY tenant_id,source_system,bank_operation_id
    HAVING COUNT(*) <> 1
)
SELECT 'MISSING' AS problem,*
FROM missing
UNION ALL
SELECT 'EXTRA' AS problem,*
FROM extra;

-- Run separately: duplicates has the extra decision_count column
-- and cannot UNION directly with the 3-column sets above.
SELECT * FROM duplicates;
~~~

Expect **0 missing, 0 extra, 0 duplicate decisions**. If `raw` introduces keys outside the manifest, verify whether they are genuine extra source arrivals or an outdated manifest rather than deleting them just because they fell outside `expected`.

### 10.4. Can We Publish Now That Silent Drops Are Eliminated?

Under a financial contract requiring `100% accepted bank operations` and `resolved merchant references`:

~~~text
source manifest complete    = true
decision coverage           = 6 / 6 = 100%
usable accepted coverage    = 4 / 6 = 66.67%
hold cases                  = 2
critical reference gate     = FAIL / not ready
release decision            = HOLD
~~~

**These are two separate percentages.** Never quote 100% decision coverage to mask 66.67% usable coverage. Exploratory analytics might allow labeled partial outputs under policy; **never apply that permissiveness to financial settlement**.

### 10.5. Verifying Monetary Accuracy and Units

~~~sql
WITH expected_amounts(
    tenant_id,bank_operation_id,
    expected_amount_minor,expected_currency
) AS (
    VALUES
      ('A','B101',10000::BIGINT,'VND'),
      ('A','B102', 5000::BIGINT,'VND'),
      ('A','B103', 2000::BIGINT,'VND'),
      ('A','B104', 4000::BIGINT,'VND'),
      ('A','B105', 7000::BIGINT,'VND'),
      ('A','B106', 8000::BIGINT,'VND')
)
SELECT
    e.bank_operation_id,e.expected_amount_minor,
    d.amount_minor,e.expected_currency,d.currency,
    d.decision
FROM expected_amounts AS e
LEFT JOIN rca_decision_fixed AS d
  ON d.tenant_id = e.tenant_id
 AND d.bank_operation_id = e.bank_operation_id
WHERE d.bank_operation_id IS NULL
   OR e.expected_amount_minor
      IS DISTINCT FROM d.amount_minor
   OR e.expected_currency
      IS DISTINCT FROM d.currency;
~~~

Expect zero amount/currency mismatches across **all decisions**; yet if 2 rows sit in `HOLD`, they cannot settle. Only counting the 4 `ACCEPT` rows sums to 21,000 minor units vs. 36,000 across all 6—a **15,000 minor-unit gap** in the fixture. Real financial ledgers may carry separate adjustments, so label `understated by 15,000` strictly under contracts confirming all 6 settle cleanly without offsets. Never sum amounts across mixed currencies.

## 11. Structured RCA Dossiers in PostgreSQL

A rigorous RCA store lets reviewers query: which incidents lack verified causes, which CAPAs are overdue, which implemented actions lack effectiveness evidence, and which exposed consumers remain unrestated. The tables below form a **minimal educational schema**, not a turn-key production DDL.

### 11.1. Incident and Evidence Tables

~~~sql
CREATE TEMP TABLE rca_incidents (
    incident_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    severity TEXT NOT NULL CHECK (
        severity IN ('CRITICAL','HIGH','MEDIUM','LOW')
    ),
    status TEXT NOT NULL CHECK (
        status IN (
            'OPEN','TRIAGE','CONTAINED',
            'INVESTIGATING','REMEDIATING',
            'VALIDATING','CLOSED'
        )
    ),
    data_snapshot_bad TEXT NOT NULL,
    active_snapshot_at_detection TEXT,
    policy_version TEXT NOT NULL,
    build_digest TEXT NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL,
    business_deadline TIMESTAMPTZ,
    incident_owner TEXT NOT NULL,
    decision_ref TEXT
);

CREATE TEMP TABLE rca_evidence (
    evidence_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL
        REFERENCES rca_incidents(incident_id),
    evidence_kind TEXT NOT NULL,
    evidence_state TEXT NOT NULL CHECK (
        evidence_state IN (
            'DIRECT_VERIFIED','REPRODUCIBLE',
            'CORROBORATING','INFERRED',
            'INVALIDATED'
        )
    ),
    source_snapshot_id TEXT,
    output_snapshot_id TEXT,
    evidence_ref TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    query_or_method_digest TEXT,
    validated_by TEXT,
    supersedes_evidence_id TEXT
        REFERENCES rca_evidence(evidence_id)
);

INSERT INTO rca_incidents VALUES
 ('INC-DQ-20261210-01',
  'settlement_daily','A',DATE '2026-12-09',
  'HIGH','INVESTIGATING','SETTLEMENT-S2',
  'SETTLEMENT-S1','DQ-POLICY-v3',
  'build-v2-illustrative',
  TIMESTAMPTZ '2026-12-10T08:12:00+07',
  TIMESTAMPTZ '2026-12-10T08:00:00+07',
  'settlement-data',
  'secure-ref:decision/hold-INC-01');

INSERT INTO rca_evidence VALUES
 ('E-RAW-KEYS','INC-DQ-20261210-01',
  'SOURCE_KEYSET','DIRECT_VERIFIED',
  'RAW-BANK-09-S1',NULL,
  'secure-ref:keyset/raw-bank-09',
  TIMESTAMPTZ '2026-12-10T08:14:00+07',
  'sql-sha256:illustrative', 'bank-data', NULL),
 ('E-MISSING-20','INC-DQ-20261210-01',
  'NORMALIZED_KEYSET','REPRODUCIBLE',
  'RAW-BANK-09-S1','NORMALIZED-S2',
  'secure-ref:keyset/normalized-gap-20',
  TIMESTAMPTZ '2026-12-10T08:16:00+07',
  'sql-sha256:illustrative', 'dq-steward', NULL);
~~~

**Note:** `detected_at=08:12` rightly lags `business_deadline=08:00`; creating an incident record does not imply root cause is confirmed. True audit integrity demands immutable storage, ACLs, event logs, real hashes, retention, and approvals—the `illustrative` tokens here are sample strings.

### 11.2. Evidenced Timeline Table

~~~sql
CREATE TEMP TABLE rca_events (
    event_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL
        REFERENCES rca_incidents(incident_id),
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ,
    observed_at TIMESTAMPTZ NOT NULL,
    actor_or_system TEXT NOT NULL,
    snapshot_id TEXT,
    evidence_id TEXT
        REFERENCES rca_evidence(evidence_id),
    note TEXT NOT NULL
);

INSERT INTO rca_events VALUES
 ('EV-TRANSFORM','INC-DQ-20261210-01',
  'DATA_TRANSFORM',
  TIMESTAMPTZ '2026-12-10T07:35:00+07',
  TIMESTAMPTZ '2026-12-10T08:14:00+07',
  'bank-normalization','NORMALIZED-S2',
  'E-MISSING-20',
  'Raw had 1000 distinct keys; normalized 980'),
 ('EV-ALERT','INC-DQ-20261210-01',
  'DQ_ALERT',
  TIMESTAMPTZ '2026-12-10T08:12:00+07',
  TIMESTAMPTZ '2026-12-10T08:12:00+07',
  'dq-monitor','SETTLEMENT-S2',
  NULL,
  'BANK_KEYSET_COMPLETE reported FAIL');

SELECT
    event_id,event_type,occurred_at,observed_at,
    EXTRACT(EPOCH FROM observed_at - occurred_at)
        AS observation_delay_seconds
FROM rca_events
ORDER BY occurred_at NULLS LAST,observed_at;
~~~

Keep `occurred_at` NULL when unknown; never backfill `detected_at` into `occurred_at` just to fill rows. `observed_at − occurred_at` can appear negative under clock skew or faulty source timestamps; record clock provenance rather than silently editing timestamps.

### 11.3. Separating Hypotheses and Verification Tests

~~~sql
CREATE TEMP TABLE rca_hypotheses (
    hypothesis_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL
        REFERENCES rca_incidents(incident_id),
    hypothesis_text TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'OPEN','SUPPORTED','REJECTED','CONFIRMED'
        )
    ),
    expected_disconfirming_test TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    tested_at TIMESTAMPTZ,
    supporting_evidence_id TEXT
        REFERENCES rca_evidence(evidence_id),
    independent_reviewed_by TEXT
);

INSERT INTO rca_hypotheses VALUES
 ('H-SOURCE','INC-DQ-20261210-01',
  'Bank producer did not deliver 20 IDs',
  'REJECTED',
  'Manifest + raw keyset match all expected IDs',
  'bank-source',
  TIMESTAMPTZ '2026-12-10T08:25:00+07',
  'E-RAW-KEYS','dq-steward'),
 ('H-JOIN','INC-DQ-20261210-01',
  'Inner join removed 20 unmatched merchant ops',
  'SUPPORTED',
  'Same input/reference under alternative transform should retain decisions',
  'bank-normalization',
  TIMESTAMPTZ '2026-12-10T08:30:00+07',
  'E-MISSING-20',NULL);
~~~

`H-JOIN` sits at `SUPPORTED`: missing-key evidence alone is **not yet causal confirmation** until controlled reproduction/counterfactuals run. Independent review acts as a quality gate rather than rubber-stamping self-verified claims.

### 11.4. Querying Unresolved Hypotheses

~~~sql
SELECT
    h.incident_id,h.hypothesis_id,h.status,
    h.owner_team,h.expected_disconfirming_test,
    h.supporting_evidence_id,h.independent_reviewed_by
FROM rca_hypotheses AS h
WHERE h.status IN ('OPEN','SUPPORTED')
ORDER BY h.incident_id,h.hypothesis_id;
~~~

Here `H-JOIN` remains open for verification; never close an RCA simply because the ticket carries one plausible hypothesis.

## 12. Defining Verifiable CAPAs

### 12.1. Every Action Needs Mechanisms and Success Criteria

~~~text
action_id / incident_id / cause_or_control_id
action_type (CORRECTION, CORRECTIVE,
             PREVENTIVE, DETECTIVE, MITIGATING)
specific_failure_mode_addressed
owner / approver / due_date / priority
scope / affected systems / dependencies
implementation_change_ref
acceptance_test_definition
expected_failure_injection
implementation_evidence_ref
effectiveness_metric / baseline / target
observation_window / independent_verifier
status / verified_at / residual_risk / next_review_date
~~~

**"Improve monitoring"** fails as a CAPA. A verifiable action reads:

> Add mandatory rule `RAW_TO_NORMALIZED_DECISION_KEYSET_EQUALITY` scoped by settlement tenant/source/date; anchor expected IDs on signed manifests; force release gates to HOLD/BLOCK on missing keys, duplicates, checker errors, or missing results; add a mutation test dropping one operation and verify gate blocks candidate promotion.

### 12.2. Five Typical Actions in This Case

| ID | Type | Fix Mechanism | Acceptance Criterion |
| --- | --- | --- | --- |
| **A1** | Corrective | Update join to route unmatched merchants to `HOLD` and block fan-out. | 100% expected current keys hold one explicit decision; zero silent drops. |
| **A2** | Detective | Enforce raw→normalized keyset and per-key amount/currency checks. | Mutation dropping/altering 1 key fails DQ; zero silent exemptions. |
| **A3** | Preventive | Add CI/contract fixtures for missing parent, SCD overlap, multi-tenant. | Zero CI bypasses; negative cases and required checks enforced. |
| **A4** | Corrective/control | Update adapter to use typed `COMPLETE/PASS/FAIL/PENDING/CHECK_ERROR` and expected mandatory registry. | Checker timeouts or missing results force publish HOLD. |
| **A5** | Mitigating | Atomic pointer publish, last-known-good fallback, consumer restatement runbook. | Bad candidates never expose on gate FAIL; recovery trails complete. |

`"Add a Slack alert"` **cannot substitute** for A2/A4, since alerts lag behind publication. Critical pipelines require **pre-publication blocking**.

### 12.3. Prevention vs. Detection

A CI contract test catching bugs before merge can count as **preventive or detective** depending on lifecycle framing. A runtime raw→normalized check detects live drops. A gate blocking promotion on check failures is **mitigating**; fixing the join to eliminate silent drops is **corrective**. Describe **exact behavior and mechanisms** rather than debating taxonomy labels.

### 12.4. Every CAPA Must Define Failure Signs

Example:

~~~text
Action A2:
  owner = data-quality-platform
  condition = required settlement bank source scope
  test = remove one expected key after transform
  expected = FAIL / release BLOCKED
  failure signs:
    test job skipped
    check returns 0 after connection error
    result missing from release registry
    gate uses previous snapshot's PASS
    alert routed but release already promoted
~~~

Checking that a metric merely renders on a dashboard proves nothing about **whether the barrier blocks**.

### 12.5. Prioritizing CAPAs Across Defense-in-Depth Layers

1. **Prevent creation:** proper transforms, schema constraints, typed records.
2. **Pre-release detection:** CI fixtures, snapshot reconciliation.
3. **Contain propagation:** fail-closed mandatory gates, atomic candidate promotion.
4. **Post-release detection:** monitoring, lineage audits, downstream consumer checks.
5. **Recovery/mitigation:** pointer rollbacks, restatements, authorized compensations.

No single layer stops all outages, schema changes, and external side effects. Document **which barrier failed**, which CAPAs rebuild it, and **how barrier effectiveness is observed**.

## 13. SQL: Registering CAPAs, Implementation Evidence, and Effectiveness

### 13.1. Actions Table with Owners, Verification Targets, and Lifecycle States

~~~sql
CREATE TEMP TABLE rca_actions (
    action_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL
        REFERENCES rca_incidents(incident_id),
    hypothesis_id TEXT
        REFERENCES rca_hypotheses(hypothesis_id),
    action_type TEXT NOT NULL CHECK (
        action_type IN (
            'CORRECTION','CORRECTIVE','PREVENTIVE',
            'DETECTIVE','MITIGATING'
        )
    ),
    failure_mode TEXT NOT NULL,
    description TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    approver TEXT NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    acceptance_test TEXT NOT NULL,
    expected_negative_test TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'PLANNED','IN_PROGRESS',
            'IMPLEMENTED','VERIFICATION_FAILED',
            'VERIFIED_IMPLEMENTED','OBSERVING',
            'VERIFIED_EFFECTIVE','CANCELLED'
        )
    ),
    implementation_ref TEXT,
    effectiveness_ref TEXT,
    independent_verified_by TEXT,
    verified_at TIMESTAMPTZ,
    residual_risk TEXT
);

INSERT INTO rca_actions VALUES
 ('A2-KEYSET','INC-DQ-20261210-01',
  NULL,'DETECTIVE',
  'Silent loss between raw and normalized',
  'Mandatory keyset/decision coverage before promotion',
  'dq-platform','settlement-owner',
  TIMESTAMPTZ '2026-12-12T17:00:00+07',
  'Every expected current key has exactly one decision',
  'Drop B105 from normalized; gate must BLOCK',
  'IN_PROGRESS',NULL,NULL,NULL,NULL,
  'Until gate deployed, release requires manual hold');
~~~

**SQL `CHECK` constraints only restrict allowed enum values**; they cannot enforce complete evidence or approvals. Block arbitrary client updates to `status='VERIFIED_EFFECTIVE'` via APIs, stored procedures, RBAC, or Java domain **transition guards** checking independent verification and observation windows.

### 13.2. Tracking Verification Events Without Overwriting History

~~~sql
CREATE TEMP TABLE rca_action_verifications (
    verification_id TEXT PRIMARY KEY,
    action_id TEXT NOT NULL
        REFERENCES rca_actions(action_id),
    verification_type TEXT NOT NULL CHECK (
        verification_type IN (
            'IMPLEMENTATION','EFFECTIVENESS'
        )
    ),
    test_name TEXT NOT NULL,
    test_run_id TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL','CHECK_ERROR',
            'PENDING','NOT_APPLICABLE'
        )
    ),
    tested_artifact_digest TEXT NOT NULL,
    tested_data_snapshot_id TEXT,
    tested_policy_version TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    verified_by TEXT NOT NULL,
    verified_at TIMESTAMPTZ NOT NULL
);

INSERT INTO rca_action_verifications VALUES
 ('V-A2-NEG-01','A2-KEYSET',
  'IMPLEMENTATION',
  'drop-one-operation-mutation','RUN-A2-001',
  'PASS',
  'build-v3-illustrative','QA-FIXTURE-S1',
  'DQ-POLICY-v3',
  'secure-ref:test/A2-drop-one-key',
  'dq-reviewer',
  TIMESTAMPTZ '2026-12-10T14:00:00+07');
~~~

**Meaning of `PASS` here:** the mutation test **succeeded in catching the fault**—proving the gate BLOCKs deliberately broken data. Never misread `PASS` as "mutated data was valid"! Production effectiveness further requires matching live source snapshots, policies, tenants, and observation windows.

### 13.3. Querying Overdue Actions or Missing Independent Evidence

~~~sql
WITH verification_summary AS (
    SELECT
        action_id,
        COUNT(*) FILTER (
          WHERE verification_type='IMPLEMENTATION'
            AND outcome='PASS'
        ) AS implementation_passes,
        COUNT(*) FILTER (
          WHERE verification_type='EFFECTIVENESS'
            AND outcome='PASS'
        ) AS effectiveness_passes
    FROM rca_action_verifications
    GROUP BY action_id
)
SELECT
    a.action_id,a.owner_team,a.status,a.due_at,
    COALESCE(v.implementation_passes,0)
        AS implementation_passes,
    COALESCE(v.effectiveness_passes,0)
        AS effectiveness_passes,
    CASE
      WHEN a.due_at <
           TIMESTAMPTZ '2026-12-13T00:00:00+07'
        AND a.status NOT IN (
            'VERIFIED_EFFECTIVE','CANCELLED'
        ) THEN 'OVERDUE'
      WHEN a.status = 'VERIFIED_EFFECTIVE'
       AND COALESCE(v.effectiveness_passes,0) = 0
        THEN 'INVALID_EFFECTIVENESS_CLAIM'
      WHEN a.status IN (
            'VERIFIED_IMPLEMENTED','OBSERVING'
        )
       AND COALESCE(v.implementation_passes,0) = 0
        THEN 'MISSING_IMPLEMENTATION_EVIDENCE'
      ELSE 'REVIEW'
    END AS compliance_hint
FROM rca_actions AS a
LEFT JOIN verification_summary AS v
  ON v.action_id = a.action_id
ORDER BY a.due_at,a.action_id;
~~~

A **`PASS` from an older build/version** proves nothing once deployed artifacts or policies update. Production compliance queries must join an **approved action-acceptance manifest** pinning required tests, environments, sources, and windows rather than counting any arbitrary `PASS`.

### 13.4. Other Invalid Action States to Catch

~~~text
IMPLEMENTED but no implementation change digest
VERIFIED_IMPLEMENTED but required negative test absent
OBSERVING but observation window not defined
VERIFIED_EFFECTIVE without independent reviewer
effectiveness PASS on different artifact/policy/snapshot
action CANCELLED without reason and approver
action owner no longer exists / overdue without escalation
incident CLOSED while critical CAPA still open
~~~

Whenever an action is legitimately canceled due to architecture shifts or risk pivots, require a **replacement action, approved residual risk, or formal waiver**—never count cancellation as completed remediation.

## 14. Two Stages of CAPA Verification

### 14.1. Verification of Implementation

Verify the action **deployed with exact approved artifacts, configs, and policies**:

~~~text
CAPA A2: Mandatory keyset rule

Artifact SHA changed as approved?
Rule appears in expected mandatory registry?
Rule executes on target tenant/source/snapshot?
SQL assertion fails when key intentionally dropped?
CHECK_ERROR and missing result block release?
Evidence stored with run, policy and artifact digest?
Branch protection/CD release gate uses this check?
~~~

A dashboard showing `"rule enabled"` **never** proves the release gate stops defects. Execute negative tests proving the barrier blocks broken data.

### 14.2. Verification of Effectiveness

Verify the control **operates reliably under root-cause conditions**:

~~~text
Observation window: 14 business days (illustrative)
Source scopes monitored: all approved settlement sources

Expected:
  mandatory evaluations coverage = 100%
  any confirmed missing key => release BLOCKED
  any CHECK_ERROR/MISSING_RESULT => release HOLD
  no silent-drop in raw->normalized reconciliation
  consumer corrections/restatement traceable
  no critical bypass without valid approval
~~~

**14 days is merely illustrative**; high-risk assets need longer windows or minimum batch counts covering edge cases and peaks rather than passively watching calendar days tick by. For rare failures, **"zero new incidents"** over 14 days is weak proof; pair with fault injection/mutation testing and actual check execution counts.

### 14.3. Never Confuse "No Observed Errors" with "Zero Coverage"

Suppose post-fix:

~~~text
expected production mandatory runs = 140
completed mandatory runs           = 130
checker errors                     =  10
confirmed DQ failures              =   0
~~~

Never report 100% CAPA effectiveness solely because `confirmed DQ failures == 0`. **Mandatory measurement coverage = `130 / 140 ≈ 92.86%`.** If those 10 checker errors covered checks guarding against silent drops, control reliability remains insufficient and gates must HOLD those runs.

Conversely, when a mutation test deliberately drops a key and the gate blocks it, that marks a **PASS for the control**, even though the mutated dataset FAILs. Word reports cleanly so those layers never conflate.

### 14.4. Effectiveness Metrics Require Explicit Denominators

| Metric | Denominator | Illustrative Target |
| --- | --- | --- |
| `mandatory_eval_coverage` | Expected mandatory rule instances. | 100% complete or approved `N/A`. |
| `missing_raw_to_normalized_keys` | Expected source current keyset. | 0 silent drops; valid quarantine/hold evidenced. |
| `decision_partition_coverage` | Eligible distinct current business IDs. | 100% hold exactly one final/hold decision. |
| `verified_source_manifest_coverage` | Expected source/period scopes. | 100% verified or gate HOLD. |
| `critical_gate_bypass_count` | Attempted critical candidate publishes. | 0 unauthorized bypasses. |
| `mutation_sensitivity` | Required injected faults. | 100% detected/blocked. |
| `reconciliation_latency` | Window open to verified complete. | Within business SLA. |
| `alert_to_ack` | Critical alerts dispatched on-call. | Within severity policy. |
| `consumer_restated_coverage` | Confirmed exposed consumer artifacts. | 100% addressed or approved plan. |
| `reopen_rate` | Closed CAPAs reviewed in observation period. | Within policy; never gamed blindly. |
| `last_known_good_age` | Elapsed time since active verified snapshot. | Below freshness threshold. |

**Never loosen thresholds to legalize broken data**; under critical financial gates, even one confirmed duplicate effect still triggers `BLOCK` regardless of high composite scores.

### 14.5. Regression and Mutation Suites for Effectiveness

Inject controlled failures in isolated test environments:

1. Drop one expected current key from `normalized`.
2. Insert an unexpected key outside the manifest.
3. Emit two output rows for one business key.
4. Remove a merchant reference inside SCD `as_of`.
5. Insert two overlapping SCD intervals causing `JOIN` fan-out.
6. Trigger checker timeout and verify typed `CHECK_ERROR`.
7. Omit a mandatory rule result from the report.
8. Configure a test runner that executes 0 tests.
9. Feed an attestation PASS from a different snapshot into the gate.
10. Replay the same logical operation across a post-commit/pre-ACK crash.
11. Simulate active privacy erasure/suppression prior to backfill.
12. Create a consumer export tied to S2, release S3, and test the restatement workflow.

If any mutation still lets the gate report `READY`, CAPA effectiveness fails. **Never run side-effecting mutations against live payment providers**—use mocks, stubs, or ephemeral test databases.

## 15. Versioned RCA Reports and Formal Sign-Offs

### 15.1. Separating Drafts from Final Verified Reports

Release reports progressively across milestones:

~~~text
INITIAL FACT SHEET:
  What is known, containment, owners,
  what is not yet known, next checks.

PRELIMINARY RCA:
  Hypotheses, current evidence, first bad hop,
  impact matrix, proposed CAPA.

VERIFIED RCA:
  Confirmed mechanisms, independent review,
  rejected hypotheses, control failures, residual risks.

CAPA EFFECTIVENESS ADDENDUM:
  Implementation evidence, observation window,
  negative tests, outcome, closure approval.
~~~

Never stamp a report `FINAL` pretending every mechanism is proven if logs or source snapshots expired past retention. Document **unknowns, limitations, risk owners**, and next actions clearly.

### 15.2. Approval Governance

Core roles:

- **Incident owner:** maintains consistent timelines, containment, and status.
- **Data/system owner:** certifies mechanism fixes and source contracts.
- **Business consumer owner:** verifies business impact, deadlines, and restatements.
- **Quality/reliability reviewer:** independently validates evidence and acceptance tests.
- **Security/privacy reviewer:** signs off whenever PII, access, consent, or breaches arise.
- **Release approver:** authorizes promotion per policy without modifying historical measurements.

Never allow **one individual to write code → generate evidence → self-approve effectiveness** on critical financial datasets where policy mandates independence.

### 15.3. Evidence-Proportionate Executive Summary Template

~~~text
Incident:
  INC-DQ-20261210-01

Confirmed symptom:
  20/1000 expected bank operation IDs absent
  from normalized/settlement S2.

Confirmed first bad hop:
  Raw -> normalized under pinned source/reference snapshot.

Root-cause mechanism (after controlled reproduction):
  INNER JOIN omitted operations lacking merchant reference;
  no quarantine/hold decision captured for these keys.

Escape/control failure:
  Mandatory checker CHECK_ERROR was misinterpreted
  as PASS by release adapter.

Verified exposure:
  Finance report read S2 at 08:05.

Business effect:
  Pending/confirmed only after per-key report/ledger
  comparison; do not infer monetary impact from counts.

Containment:
  S2 marked unreliable, publication halted,
  corrected S3 published after mandatory revalidation.

CAPA:
  Join route fix; raw-to-decision keyset gate;
  typed checker outcomes; negative CI tests;
  consumer restatement runbook.

Effectiveness:
  To be independently verified over approved test suite
  and observation window.
~~~

In our scenario, upgrade `root-cause mechanism` to confirmed **only after** controlled causal reproduction and independent review complete. This template shows the *post-verification* format—never jump prematurely to confirmed claims.

### 15.4. How Should the Limitations Section Read?

Valid example:

> Comparisons ran against RAW-BANK-09-S1, MERCHANT-DIM-R7, and transformation v1/v2. We confirmed 20 current bank operation keys are absent from normalized S2 and hold zero merchant matches. Read logs for one downstream export are still missing; hence consumer exposure outside `finance_report` remains classified as `UNKNOWN` rather than unaffected. Payment provider evidence is incomplete; no external monetary impact counts will be published until ledger reconciliation finishes.

The clearer a dossier states **measurement limits**, the safer leadership decisions become—never fabricate certainty merely to look "finished."

## 16. Java 17+: Blocking CAPA Closure When Evidence Is Incomplete

Ticketing systems commonly let developers click `DONE` as soon as a PR merges. Prevent premature closure with domain policy validators checking **implementation and effectiveness evidence**, rather than trusting self-reported statuses alone.

### 16.1. Closure Policy Model and Evaluator

The pure Java 17+ policy below is self-contained; booleans like `causeVerified`, `consumerRecoveryVerified`, and `independentlyVerified` must come from **authenticated permission/trusted evidence services**—never trusting raw client flags.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class RcaClosurePolicy {
    private RcaClosurePolicy() {}

    public enum ActionStatus {
        PLANNED,
        IMPLEMENTED,
        VERIFIED_IMPLEMENTED,
        OBSERVING,
        VERIFIED_EFFECTIVE,
        CANCELLED
    }

    public enum EvidenceType {
        IMPLEMENTATION,
        EFFECTIVENESS
    }

    public enum TestOutcome {
        PASS,
        FAIL,
        CHECK_ERROR,
        PENDING
    }

    public enum ClosureDecision {
        READY_FOR_APPROVAL,
        NOT_READY
    }

    public record CapaAction(
            String actionId,
            String ownerTeam,
            boolean mandatoryForClosure,
            ActionStatus status,
            String approvedArtifactDigest,
            String approvedPolicyVersion) {}

    public record VerifiedTest(
            String verificationId,
            String actionId,
            EvidenceType type,
            TestOutcome outcome,
            String testedArtifactDigest,
            String testedPolicyVersion,
            String evidenceRef,
            boolean independentlyVerified,
            Instant verifiedAt) {}

    public record IncidentContext(
            String incidentId,
            boolean containmentReviewed,
            boolean causeEvidenceVerified,
            boolean sourceAndDataRevalidated,
            boolean allMandatoryDqRulesComplete,
            boolean consumerRecoveryReviewed,
            boolean privacyAndPermissionsReviewed,
            boolean residualRiskApproved) {}

    public record ClosureReport(
            ClosureDecision decision,
            List<String> blockers,
            int mandatoryActionCount,
            int evidenceVerifiedActionCount) {}

    private static boolean filled(String value) {
        return value != null && !value.isBlank();
    }

    private static boolean matchesApprovedVersion(
            CapaAction action,
            VerifiedTest evidence) {
        return action.approvedArtifactDigest().equals(
                    evidence.testedArtifactDigest())
            && action.approvedPolicyVersion().equals(
                    evidence.testedPolicyVersion());
    }

    public static ClosureReport evaluate(
            IncidentContext incident,
            List<CapaAction> actions,
            List<VerifiedTest> tests) {

        if (incident == null || actions == null
                || tests == null
                || !filled(incident.incidentId())) {
            throw new IllegalArgumentException(
                    "Missing incident/actions/test evidence");
        }

        List<String> blockers = new ArrayList<>();
        if (!incident.containmentReviewed()) {
            blockers.add("CONTAINMENT_NOT_REVIEWED");
        }
        if (!incident.causeEvidenceVerified()) {
            blockers.add("ROOT_CAUSE_NOT_VERIFIED");
        }
        if (!incident.sourceAndDataRevalidated()) {
            blockers.add("CORRECTED_DATA_NOT_REVALIDATED");
        }
        if (!incident.allMandatoryDqRulesComplete()) {
            blockers.add("MANDATORY_DQ_RESULTS_INCOMPLETE");
        }
        if (!incident.consumerRecoveryReviewed()) {
            blockers.add("CONSUMER_RECOVERY_UNREVIEWED");
        }
        if (!incident.privacyAndPermissionsReviewed()) {
            blockers.add("PRIVACY_PERMISSION_REVIEW_MISSING");
        }
        if (!incident.residualRiskApproved()) {
            blockers.add("RESIDUAL_RISK_NOT_APPROVED");
        }

        Map<String, CapaAction> expected = new HashMap<>();
        int mandatory = 0;
        for (CapaAction action : actions) {
            if (action == null
                    || !filled(action.actionId())
                    || !filled(action.ownerTeam())
                    || action.status() == null
                    || !filled(action.approvedArtifactDigest())
                    || !filled(action.approvedPolicyVersion())
                    || expected.putIfAbsent(
                         action.actionId(), action) != null) {
                throw new IllegalArgumentException(
                    "Duplicate/invalid action registry");
            }
            if (action.mandatoryForClosure()) {
                mandatory++;
            }
        }

        if (mandatory == 0) {
            blockers.add("NO_MANDATORY_CAPA_ACTIONS");
        }

        Map<String, List<VerifiedTest>> byAction =
                new HashMap<>();
        Set<String> verificationIds = new HashSet<>();
        for (VerifiedTest evidence : tests) {
            if (evidence == null
                    || !filled(evidence.verificationId())
                    || !verificationIds.add(
                         evidence.verificationId())
                    || !expected.containsKey(
                         evidence.actionId())
                    || evidence.type() == null
                    || evidence.outcome() == null
                    || !filled(evidence.testedArtifactDigest())
                    || !filled(evidence.testedPolicyVersion())
                    || !filled(evidence.evidenceRef())
                    || evidence.verifiedAt() == null) {
                throw new IllegalArgumentException(
                    "Duplicate/invalid test evidence");
            }
            byAction.computeIfAbsent(
                evidence.actionId(),
                ignored -> new ArrayList<>()).add(evidence);
        }

        int verifiedActions = 0;
        for (CapaAction action : actions) {
            if (!action.mandatoryForClosure()) {
                continue;
            }
            if (action.status()
                    != ActionStatus.VERIFIED_EFFECTIVE) {
                blockers.add(
                    action.actionId() + ":NOT_VERIFIED_EFFECTIVE");
                continue;
            }

            List<VerifiedTest> candidates =
                byAction.getOrDefault(
                    action.actionId(), List.of());
            boolean implementationPassed = false;
            boolean effectivenessPassed = false;

            for (VerifiedTest test : candidates) {
                if (test.outcome() != TestOutcome.PASS
                        || !test.independentlyVerified()
                        || !matchesApprovedVersion(
                            action, test)) {
                    continue;
                }
                if (test.type()
                        == EvidenceType.IMPLEMENTATION) {
                    implementationPassed = true;
                }
                if (test.type()
                        == EvidenceType.EFFECTIVENESS) {
                    effectivenessPassed = true;
                }
            }

            if (!implementationPassed) {
                blockers.add(
                    action.actionId()
                    + ":IMPLEMENTATION_EVIDENCE_MISSING");
            }
            if (!effectivenessPassed) {
                blockers.add(
                    action.actionId()
                    + ":EFFECTIVENESS_EVIDENCE_MISSING");
            }
            if (implementationPassed && effectivenessPassed) {
                verifiedActions++;
            }
        }

        blockers.sort(String::compareTo);
        ClosureDecision decision = blockers.isEmpty()
            ? ClosureDecision.READY_FOR_APPROVAL
            : ClosureDecision.NOT_READY;
        return new ClosureReport(
            decision,
            List.copyOf(blockers),
            mandatory,
            verifiedActions);
    }
}
~~~

### 16.2. Why Is This Logic Fail-Closed?

- Zero mandatory CAPAs → `NOT_READY`; refuses vacuous "all actions DONE" on an empty list.
- `IMPLEMENTED`, `OBSERVING`, or `CANCELLED` never counts as verified effectiveness.
- Requires **both** `IMPLEMENTATION` and `EFFECTIVENESS` PASSes.
- Evidence must carry independent verification plus matching approved artifact and policy versions.
- `CHECK_ERROR`, `PENDING`, or `FAIL` never count as PASS.
- Root cause, source revalidation, mandatory DQ, consumer recovery, privacy, and residual risk form independent blockers.
- Duplicate action/evidence IDs throw **configuration exceptions** rather than silently using last-writer-wins.
- `READY_FOR_APPROVAL` merely clears pre-conditions prior to human `CLOSED` sign-off rather than closing automatically.

**Intentional limitations:** real CAPAs often demand multiple required tests and trial counts across observation windows, whereas this class requires at least one matching-version implementation PASS and one effectiveness PASS. Production requires an **expected verification test registry** per action tracking expirations, scopes/tenants, batch counts, observation lengths, cryptographic signatures, and ordering. Similarly, `approvedArtifactDigest` should use real trusted digests rather than sample strings.

### 16.3. Negative and Positive Case Demo

~~~java
import java.time.Instant;
import java.util.List;

public final class RcaClosurePolicyDemo {
    private RcaClosurePolicyDemo() {}

    private static void require(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        var action = new RcaClosurePolicy.CapaAction(
            "A2-KEYSET",
            "dq-platform",
            true,
            RcaClosurePolicy.ActionStatus.VERIFIED_EFFECTIVE,
            "build-v3",
            "DQ-POLICY-v3");

        var context = new RcaClosurePolicy.IncidentContext(
            "INC-DQ-20261210-01",
            true,  // containment reviewed
            true,  // cause evidence independently verified
            true,  // corrected source and output verified
            true,  // all mandatory DQ checks complete
            true,  // exposed consumers reviewed
            true,  // privacy/permissions reviewed
            true); // residual risk approved

        Instant now = Instant.parse(
            "2026-12-12T12:00:00Z");

        var implementation = new RcaClosurePolicy.VerifiedTest(
            "V-IMPLEMENT",
            "A2-KEYSET",
            RcaClosurePolicy.EvidenceType.IMPLEMENTATION,
            RcaClosurePolicy.TestOutcome.PASS,
            "build-v3","DQ-POLICY-v3",
            "secure-ref:A2/implementation",
            true,now);

        var checkerError = new RcaClosurePolicy.VerifiedTest(
            "V-EFFECTIVENESS",
            "A2-KEYSET",
            RcaClosurePolicy.EvidenceType.EFFECTIVENESS,
            RcaClosurePolicy.TestOutcome.CHECK_ERROR,
            "build-v3","DQ-POLICY-v3",
            "secure-ref:A2/validator-error",
            true,now);

        var blocked = RcaClosurePolicy.evaluate(
            context,
            List.of(action),
            List.of(implementation, checkerError));
        require(
            blocked.decision()
                == RcaClosurePolicy.ClosureDecision.NOT_READY,
            "CHECK_ERROR must not allow CAPA closure");
        require(
            blocked.blockers().contains(
                "A2-KEYSET:EFFECTIVENESS_EVIDENCE_MISSING"),
            "Missing effectiveness finding was hidden");

        var effective = new RcaClosurePolicy.VerifiedTest(
            "V-EFFECTIVENESS-2",
            "A2-KEYSET",
            RcaClosurePolicy.EvidenceType.EFFECTIVENESS,
            RcaClosurePolicy.TestOutcome.PASS,
            "build-v3","DQ-POLICY-v3",
            "secure-ref:A2/observed-control-working",
            true,now);

        var ready = RcaClosurePolicy.evaluate(
            context,
            List.of(action),
            List.of(implementation,effective));
        require(
            ready.decision()
                == RcaClosurePolicy.ClosureDecision
                   .READY_FOR_APPROVAL,
            "Verified fixture should be ready for approval");

        var noConsumerRecovery =
            new RcaClosurePolicy.IncidentContext(
                context.incidentId(),
                true,true,true,true,false,true,true);
        var stillBlocked = RcaClosurePolicy.evaluate(
            noConsumerRecovery,
            List.of(action),
            List.of(implementation,effective));
        require(
            stillBlocked.decision()
                == RcaClosurePolicy.ClosureDecision.NOT_READY,
            "Consumer recovery review cannot be skipped");

        System.out.println(
            "RCA closure policy fixture checks passed");
    }
}
~~~

Both Java classes belong in the same package; `Demo.main` holds assertions that do **not run automatically in Maven CI** unless invoked explicitly or converted to a JUnit/TestNG test class. Always verify JDK versions, dependencies, and **executed test counts** in your environment.

### 16.4. JUnit 5: Catching Fail-Closed Behavior in CI

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

public final class RcaClosurePolicyTest {
    @Test
    void missingRequiredEffectivenessMustBlock() {
        var incident = new RcaClosurePolicy.IncidentContext(
            "I1",true,true,true,true,true,true,true);
        var action = new RcaClosurePolicy.CapaAction(
            "A1","dq-platform",true,
            RcaClosurePolicy.ActionStatus.VERIFIED_EFFECTIVE,
            "build-1","policy-1");
        var implementation = new RcaClosurePolicy.VerifiedTest(
            "V1","A1",
            RcaClosurePolicy.EvidenceType.IMPLEMENTATION,
            RcaClosurePolicy.TestOutcome.PASS,
            "build-1","policy-1","secure-ref:test",
            true, Instant.parse("2026-12-12T00:00:00Z"));

        var report = RcaClosurePolicy.evaluate(
            incident,List.of(action),List.of(implementation));
        assertEquals(
            RcaClosurePolicy.ClosureDecision.NOT_READY,
            report.decision());
        assertTrue(report.blockers().contains(
            "A1:EFFECTIVENESS_EVIDENCE_MISSING"));
    }
}
~~~

Running via Maven requires compatible JUnit Jupiter and Maven Surefire versions, `failIfNoTests` configured per policy, and CI enforcement on minimum executed tests. **Zero tests executed does not mean tests PASSED.**

## 17. CI/CD and Release Gates as Systemic CAPAs

### 17.1. Three Stages: PR Checks, Runtime Checks, and Publication

| Stage | What Is Verified | On Failure |
| --- | --- | --- |
| PR/CI | Unit and golden fixtures covering joins, SCDs, missing parents, registries, checker states. | Refuse merge. |
| Build | Immutable image/artifact digest, migration compatibility, security scans. | Refuse producing trusted candidate. |
| Staging shadow | v1 vs. v2 over pinned source/reference; diff keysets, decisions, and values. | Refuse promotion. |
| Prepublish runtime | Manifest complete; all expected mandatory rules executed; zero critical FAIL/UNKNOWN. | `HOLD`/`BLOCK` snapshot. |
| Publish | Signed attestation matching artifact, output snapshot, policy, and authorization; atomic pointer. | Retain last-known-good. |
| Postpublish | Source/consumer freshness, drift, wrong effects, alert/lineage health. | Trigger incident, rollback/restatement per policy. |

**Green CI on a commit never proves today's live production inputs are complete.** Runtime keyset and manifest checks cannot be replaced by SQL golden fixtures. Similarly, a runtime checker timeout must block release **without** assuming source data itself is broken.

### 17.2. The `0 rows` Trap in SQL Tests

**Broken:**

~~~sql
-- This query returns 2 rows, yet psql can still exit=0.
SELECT b.bank_operation_id
FROM rca_current_raw AS b
LEFT JOIN rca_normalized_bad AS n
  ON n.tenant_id = b.tenant_id
 AND n.source_system = b.source_system
 AND n.bank_operation_id = b.bank_operation_id
WHERE n.bank_operation_id IS NULL;
~~~

**Mechanically sound:** assert zero discrepancy rows using `RAISE EXCEPTION` inside SQL test scripts or test frameworks mapping assertion failures to non-zero exit codes. Always invoke via `psql -X -v ON_ERROR_STOP=1` and prohibit `|| true` or `continue-on-error` on mandatory gates.

### 17.3. Preventing Stale Attestations

Never allow:

~~~text
code-v3 tests on input snapshot S1
reconciles S1 successfully
runtime candidate built from source S2
release reads old S1 PASS
~~~

Always bind attestation to:

~~~text
build_artifact_digest
input/source/reference snapshot IDs
candidate_output_snapshot_id
policy/rule registry digest
evaluation_id and expected_rule_instances
verified_at / permission_as_of
release_authorization / active_snapshot predecessor
~~~

If any field differs, **re-evaluate**—never "borrow" a PASS from an older snapshot. If compare-and-swap pointer promotion modifies 0 rows due to a concurrent release, recheck and re-run per protocol instead of reporting fake publication success.

### 17.4. Two Failures Missed When Checking Builds Only

- **Completely silent source:** CI SQL fixtures PASS while live feeds send zero files; absent an expected source registry, `GROUP BY source` emits 0 rows and dashboards stay falsely green.
- **Validator outage:** source data may be spotless while the checker fails to respond; mapping `CHECK_ERROR → PASS` still corrupts gating. CAPAs must catch missing measurement outcomes too.

### 17.5. Canaries and Rollbacks Must Mock External Effects

When transforms trigger captures, refunds, or emails:

- Run shadow workloads against **no-op/mock sinks**, never calling live payment/email providers from v1 or v2 shadows.
- Keep business operation IDs immutable across retries; timeouts occurring when providers might have executed require **`UNKNOWN_EFFECT`**.
- Kafka broker transactions do not span PostgreSQL and third-party APIs atomically; combine inbox/outbox, reconciliation, and provider idempotency keys.
- Rolling back a data pointer never undoes external side effects; execute approved compensation and ledger reconciliation instead.

An RCA may confirm code and data are clean while **consumer reports or external operations** remain open on a separate workstream.

## 18. Incident Response Runbook While Root Cause Is Unclear

### 18.1. Risk-Based Triage and Containment

When an alert fires:

1. **Validate the alert:** rule/version, expected vs. observed, measurement state, scope, denominator, and evidence. Never coerce unmeasured checks into `FAIL`.
2. **Inspect publication boundary:** staged only, published, or already read by consumers? Hold un-published data per policy; trace exposure if already live.
3. **Preserve evidence:** pin source, reference, and output snapshots, build/policy digests, logs, lineage `as_of`, and consumer read/export logs.
4. **Assess severity:** critical business impact, privacy, or data loss; page incident commander per policy.
5. **Split investigation streams:** source/intake, transform, checker/release, consumers, and governance.
6. **Ready recovery:** retain last-known-good if permitted; never delete bad candidates needed as forensic evidence.
7. **Track `UNKNOWN` honestly:** isolate unproven branches with bounded next checks and owners.

You do not always shut down ingestion wholesale: during source outages, keep staging intake running while halting promotion to serving. **Failing closed at release boundaries** need not kill safe upstream ingestion.

### 18.2. Separating "Source Insufficient" from "Source Defective"

When a source delivers zero files:

~~~text
expected_source_registry: bank required
observed_records: 0
manifest: not received
checker: no authoritative expected keyset

measurement: PENDING/UNKNOWN or CHECK_ERROR/UNKNOWN
not: COMPLETE_ZERO
release: HOLD
~~~

Only when an authoritative manifest confirms `COMPLETE` with `expected == 0` is `COMPLETE_ZERO` valid—and under `0/0`, completeness rate stays **`N/A`**, never 100%. Misreporting source readiness is an independent **monitoring root cause**.

### 18.3. Stakeholder Status Milestones

Separate every status update cleanly into:

~~~text
What is confirmed:
  bank normalized S2 missing 20 expected operation IDs.

What is uncertain:
  monetary impact and exports not fully reconciled.

What we have contained:
  further S2 publication and dependent batch refresh.

What is being investigated:
  first bad hop, checker/release bypass and consumers.

Next checkpoints:
  evidence review, business report comparison,
  corrected snapshot and independent verification.

Owner/escalation:
  settlement-data incident lead, finance-reporting owner.
~~~

Keep raw bank IDs, account numbers, PANs, auth tokens, and customer PII out of broadcast updates—reference `secure-ref` locators with RBAC instead.

### 18.4. On-Call Shift Handover

RCA continuity must never rely on memory:

~~~text
current release state
last-known-good snapshot and age
affected candidate snapshot(s)
completed and pending verification steps
open hypotheses and disconfirming tests
critical risk / customer impact
source/consumer owners + contacts
next safe operational action
what NOT to do (e.g., do not replay external capture)
rollback/restatement decision authority
~~~

Sound runbooks specify **exact authorized actions and boundaries**, never vague prompts like `"re-run the job"` without idempotency and side-effect scopes.

## 19. RCA Across Batch, Streaming, and Side Effects

### 19.1. Batch: Input Manifests and File Completeness

Suppose a daily job expects four files yet receives three:

~~~text
expected files: 4 from source registry/manifest
received files: 3
job status: SUCCESS
curated rows: 980
validator run: missing
~~~

**Never blame parser code** purely because curated rows dropped. Check:

- Source manifest and finality: which files were expected?
- Delivery receipts, checksums, and byte/record counts.
- Ingest, quarantine, reject, and hold reconciliations.
- Transform keysets and partitions.
- Business calendar and deadlines.
- Checker executions/errors, release gates, and consumer snapshots.

If a file never shipped upstream, **source/transport causation** confirms with evidence; if the file landed and ingest skipped it, that marks a **pipeline bug**. Each dictates completely different preventive controls.

### 19.2. Streaming: Watermarks Never Prove Parent Completeness

Consider:

~~~text
event_time window: [09:00,09:10)
allowed_lateness: 5 minutes
watermark_at_09:12: 09:12
source parent manifest: PENDING
required consumer feature ready: 09:18
~~~

At 09:12, an unmatched parent stays `PENDING`. Only once source finality closes while the parent stays missing does it resolve to `COMPLETE/FAIL` per contract. Consumer `lag=0` proves only that consumers caught up to broker offsets **received so far**; a silent producer yields `lag=0` while real business events stay missing.

Pin across streaming RCAs:

~~~text
topic / partition / offset / checkpoint
logical event ID and source revision
event_time / processing_time / emitted_at
watermark / grace / finality policy
parent/reference snapshot as-of
source heartbeat or manifest state
consumer feature/run ID
~~~

### 19.3. Retries and Scoped Exactly-Once Semantics

When a Kafka message retries post-crash, one business operation generates multiple physical receipts. Broker-scoped Kafka transactions never span Kafka, PostgreSQL, object storage, and third-party payment providers atomically. Implement:

- **Inbox** keyed by stable logical key with governed deduplication.
- **Outbox** committed alongside state updates, keeping stable event IDs across retries.
- **Business operation ledger** keyed on `(tenant, operation_type, operation_id)`.
- **Provider idempotency tokens** immutable per business operation.
- **`UNKNOWN_EFFECT`** whenever provider calls time out after potential execution.
- **Reconciliation** before retrying, never inventing fresh operation IDs/tokens blindly.

In duplicate-charge RCAs, a **physical duplicate message** does not establish duplicate financial impact; inspect provider and ledger proofs. Authorizing monetary compensations requires explicit business authority.

### 19.4. Replay Under Privacy Erasure Policies

If valid customer erasure/suppression requests take effect after S2, historical replays must respect **active privacy permissions**, even though pure business logic would regenerate the original row. Never mandate bitwise identical historical replay at the cost of re-emitting purged PII.

Protect sensitive forensic logs under strict retention, access controls, and opaque references—never hoard raw PII indefinitely `"for RCA"`. Privacy/legal clearance acts as a separate hard gate prior to remediation.

## 20. Monitoring CAPAs and Post-Incident Controls

### 20.1. Dashboards Must Track More Than Closed Ticket Counts

| Metric | Denominator / Unit | Pitfall to Avoid |
| --- | --- | --- |
| `open_critical_incidents` | Distinct incidents. | Splitting one event stream into duplicate tickets. |
| `incident_age_p95` | Elapsed time since `detected_at`. | Premature closure to game MTTR/age. |
| `time_to_contain` | `detected_at` → containment effective. | Logging "acknowledged" without proving real containment. |
| `first_bad_hop_verified_rate` | Incidents needing per-hop analysis. | Attributing root from lineage graphs alone. |
| `cause_hypotheses_unverified` | `OPEN`/`SUPPORTED` hypotheses. | Deleting unsupported theories to tidy dashboards. |
| `capa_owner_coverage` | Mandatory actions with owners. | Dropping unowned actions from the denominator. |
| `capa_overdue_count` | Actions past approved due dates. | Pushing back deadlines without sign-off. |
| `implementation_verified_rate` | Actions with verified build evidence. | Equating PR merge with verified implementation. |
| `effectiveness_verified_rate` | Actions passing required tests/windows. | Accepting one random `PASS` across wrong versions. |
| `mutation_detection_rate` | Injected faults in approved suite. | Excluding failing mutations from denominator. |
| `mandatory_rule_coverage` | Expected instances per live scope. | Turning checker outages into 0% invalid rates. |
| `source_manifest_coverage` | Expected source scopes. | Letting silent absent sources drop off reports. |
| `consumer_recovery_coverage` | Exposed/at-risk consumer artifacts. | Fixing base tables while stale exports/models linger. |
| `recurrence_rate_by_failure_mode` | Production periods/assets in window. | Comparing across incompatible policy versions. |
| `historical_on_time_rate` | Expected periods/events meeting calendar. | Overwriting past `ready_at` during backfill. |
| `last_known_good_age` | Age of active verified serving snapshot. | Jobs report green while serving days-old data. |

### 20.2. Never Judge CAPA Effectiveness by "Zero Incidents" Alone

If 100 pre-fix daily runs saw 5 release bypasses, seeing 0 bypasses across 2 post-fix days and calling recurrence "down from 5% to 0%" omits sample size and misleads. Track together:

~~~text
population/eligible runs
expected source + rule coverage
observed real incidents
negative mutation test results
release attempts vs blocked attempts
data and policy versions
sampling/statistical uncertainty
seasonality/source mix
~~~

Genuine control strength proves itself by **blocking controlled fault injections**, flagging measurement errors properly, and sustaining coverage across production—not merely quiet alert channels.

### 20.3. Measuring Control Effectiveness per Cohort

Guard against Simpson's paradox:

~~~text
before:
  tenant A: 90 good / 100
  tenant B: 10 good / 10

after:
  tenant A: 10 good / 10
  tenant B: 90 good / 100
~~~

Aggregate good rate stayed `100/110 ≈ 90.91%` before and after, masking that tenant A improved while tenant B degraded. Track CAPAs across exact **tenant, source, policy, and version cohorts** alongside portfolio rollups.

Because denominators shift when sources go quiet or checkers time out, log expected vs. observed scopes and statistical sample sizes.

### 20.4. Review Schedules and Expiration

CAPAs never simply run unchecked forever. Schedule reviews whenever:

- Major batch windows conclude.
- Source schemas or merchant reference semantics evolve.
- Recurrences match the same failure-mode signature.
- Team ownership or alert routing changes.
- PostgreSQL, Java, or pipeline runtimes upgrade (re-run mutation suites).
- Exceptions or waivers near expiration.
- Backfills/replays touch sensitive data (re-verify privacy/legal clearances).

Record explicit `next_review_at` and owners rather than letting monitoring expire silently right after ticket closure.

## 21. Reusable RCA Dossier Template

Every dossier benefits from an **executive business summary** paired with a **reproducible technical appendix**. Adapt these sections to fit your organization's governance workflows.

### 21.1. Main Report Outline

~~~text
1. Incident identification and classification
2. Business/data product context and intended usage
3. Detection: rule, source, metric, measurement state
4. Immediate containment, current release state
5. What happened: precise timeline with timezones
6. Expected vs observed: units/grains/snapshots
7. Impact: affected keys, data values, consumers,
   business decisions, historical SLA, unknowns
8. Investigation method and hypothesis register
9. Verified causal mechanisms and failed controls
10. Alternative hypotheses rejected or still open
11. Recovery: source, output, downstream artifacts
12. CAPA: action, owner, due, dependencies, gates
13. Verification of implementation and effectiveness
14. Residual risks, exceptions, approvals, revisit date
15. Evidence manifest, references, retention/access
~~~

### 21.2. Illustrative JSON Dossier (Free of Raw Financial Payloads)

~~~json
{
  "incidentId": "INC-DQ-20261210-01",
  "schemaVersion": "rca-v1",
  "assetId": "settlement_daily",
  "intendedUsage": "financial_settlement",
  "tenantScope": "A",
  "businessPeriod": "2026-12-09",
  "severity": "HIGH",
  "status": "INVESTIGATING",
  "detectedAt": "2026-12-10T01:12:00Z",
  "businessDeadline": "2026-12-10T01:00:00Z",
  "sourceManifestId": "BANK-MANIFEST-09",
  "sourceSnapshotId": "RAW-BANK-09-S1",
  "referenceSnapshotId": "MERCHANT-DIM-R7",
  "badOutputSnapshotId": "SETTLEMENT-S2",
  "correctedOutputSnapshotId": "SETTLEMENT-S3",
  "policyVersion": "DQ-POLICY-v3",
  "ruleId": "RAW_TO_NORMALIZED_KEYSET",
  "measurementState": "COMPLETE",
  "dataOutcome": "FAIL",
  "businessKeyGrain": "(tenant,bank_operation_id)",
  "expectedDistinctKeys": 1000,
  "observedDistinctKeys": 980,
  "missingDistinctKeys": 20,
  "dataCauseState": "SUPPORTED_PENDING_REPRODUCTION",
  "escapeControlState": "SUPPORTED_PENDING_REVIEW",
  "exposedConsumerEvidence": [
    "secure-ref:finance/read-S2-0805"
  ],
  "unknownImpact": [
    "external exports",
    "monetary delta before ledger reconciliation"
  ],
  "containmentRef": "secure-ref:incident/S2-hold",
  "capaActionIds": [
    "A1-JOIN", "A2-KEYSET", "A3-CI",
    "A4-ADAPTER", "A5-RECOVERY"
  ],
  "evidenceManifestRef": "secure-ref:incident/evidence-index",
  "ownerTeam": "settlement-data",
  "approvedForClosure": false
}
~~~

**`SUPPORTED_PENDING_REPRODUCTION` and `SUPPORTED_PENDING_REVIEW` do not equal `CAUSE_CONFIRMED`.** Final versions attach completed tests and reviewer sign-offs. (UTC equivalents here: `08:12 UTC+7 = 01:12 UTC` and `08:00 UTC+7 = 01:00 UTC`.)

### 21.3. CAPA Matrix Directly Linked to Findings

| Cause / Control Finding | Action | Owner | Verification | Date / Milestone |
| --- | --- | --- | --- | --- |
| Missing references silently dropped | A1: route `HOLD`/resolve per contract without duplicating rows. | Bank-normalization. | Inject missing M5, M6 → one decision per key. | Approved milestone. |
| Missing source-to-normalized invariant | A2: mandatory keyset/decision rule. | DQ platform. | Drop/inject key → gate BLOCKs. | Next release. |
| Fixtures lack missing-parent/SCD overlap | A3: CI regression/mutation suite. | Data engineering. | Required tests > 0; mutation sensitivity. | Before merge. |
| `CHECK_ERROR` mapped to PASS | A4: typed checker contract and fail-closed gate. | Release platform. | Checker outage → HOLD; stale PASS rejected. | Before publish. |
| Finance consumer read S2 | A5: restatement, export tracing, notification. | Finance reporting. | Verified S3 refresh, export inventory/sign-off. | By business deadline. |

Production entries require **real `due_at` timestamps, owners, and approvers**; `"Approved milestone"` here is an instructional placeholder.

### 21.4. Evidence-Calibrated Summary Statement

> Against pinned source and reference snapshots, normalized v2 omitted two current bank operation IDs in the reproduction fixture. Those two IDs lacked merchant matches as of business date and were filtered out by `INNER JOIN` with no HOLD or quarantine decisions recorded. Separately, control review showed the release adapter can treat checker `CHECK_ERROR` as PASS, requiring independent remediation. Reading of S2 by `finance_report` is verified, while monetary totals and off-platform exports remain under reconciliation. CAPA stays open until negative tests, live production coverage, and consumer recovery pass independent review.

Never infer from the `2/6` fixture that production lost strictly `20/1,000`; cite **verified production snapshots and evidence** for production counts.

## 22. Change Approval and Residual Risk

### 22.1. Multi-Gate Release Decisions

Post-RCA remediation releases require passing:

~~~text
code_build_digest VERIFIED
source_manifest COMPLETE and authorized
all expected mandatory DQ rules accounted for
no confirmed critical data integrity failure
no unresolved CHECK_ERROR/PENDING mandatory
privacy/permission governance APPROVED
consumer/contract compatibility reviewed
atomic promotion with expected predecessor
rollback/restatement strategy recorded
~~~

Whenever a control fails, gates must **`HOLD`/`BLOCK`** per policy rather than letting weighted averages mask breaches. Low-risk exploratory tables might permit labeled partial releases; financial settlement generally demands hard stops on missing bank operations.

### 22.2. Scoped, Time-Bound, Approved Waivers

For **non-critical optional rules**, formal exceptions require:

~~~text
exception_id / rule_id / tenant/source/usage scope
requested_by / reason / business impact
mitigation / data limitations disclosed
approved_by / approved_at / expires_at
evidence_ref / review schedule
~~~

Never grant waivers on **privacy/legal/security hard gates** or confirmed duplicate business effects where prohibited by policy. An RCA never serves as a blank check to bypass release safeguards.

### 22.3. Framing Residual Risk as Observable Conditions

Example:

~~~text
Residual risk:
  merchant reference may arrive late after bank source finality

Mitigation:
  HOLD unresolved operations; last-known-good active;
  no silent drop; alert steward after agreed grace.

Risk accepted by:
  named business owner under approved policy version.

Re-evaluate when:
  merchant source SLA breached,
  unresolved backlog threshold exceeded,
  schema/reference version changes.
~~~

Saying `"residual risk is low"` with no named owner, scope, trigger thresholds, or review schedule is unverifiable.

### 22.4. Rollback Is Not Always Code Rollback

Three distinct scenarios:

1. **New code broke staged data before publish:** hold promotion, fix or roll back code, preserve candidate/evidence.
2. **Corrupt data published while current code is healthy:** roll back serving pointer to last-known-good if compatible and permitted, then execute restatement.
3. **Backward-incompatible schema migration:** rolling code back may crash or corrupt writes; apply expand–migrate–contract, forward fixes, or governed restores.

For external side effects (payouts, emails, third-party APIs), pointer rollbacks undo nothing externally—reconcile via **business ledgers and compensation workflows**.

## 23. Checklist Questions Evaluating RCA Depth

Reviewers can apply this table before signing off:

| Question | Passing Dossier Signal |
| --- | --- |
| **Do rules check the right grain?** | Explicit identity, eligibility, denominator, and snapshots. |
| **Was source completeness proven?** | Verified expected registries + manifests, not row counts alone. |
| **Which hop diverged first?** | Per-hop anti-joins and value comparisons sharing identical `as_of`. |
| **Could valid transforms shrink counts?** | Quarantine/hold/exclusions fully accounted for—zero silent drops. |
| **Does root cause pass counterfactuals?** | Isolated code/config swaps replicate expected outcome changes. |
| **Were rival hypotheses tested?** | Rejected theories preserved with evidence and reasoning. |
| **Which controls failed?** | Tests, checkers, expected-rule registries, release gates, and monitors. |
| **Were checker states handled cleanly?** | `CHECK_ERROR`/`PENDING`/`MISSING_RESULT` never counted as PASS. |
| **Was consumer exposure verified?** | Verified read/publish logs, lineage, and field usage. |
| **Are financial impacts evidenced?** | Reconciled ledgers/per-key amounts rather than row-count guesses. |
| **Were historical SLAs preserved?** | Original deadlines kept separate from post-fix `ready_at`. |
| **Do CAPAs carry owners and negative tests?** | Actions specify concrete acceptance and effectiveness evidence. |
| **Does effectiveness go beyond one test PASS?** | Proven across observation windows, populations, and required test registries. |
| **Were legal/privacy risks cleared?** | Access reviews, redacted evidence, and privacy approvals logged. |
| **Is everything reproducible in six months?** | Immutable snapshots, digests, policy versions, evidence ledger, retention. |

Not every minor incident demands a hundred-page write-up. Match **detail to risk**, without cutting the minimum evidence needed for sound engineering decisions.

## 24. Common Pitfalls in Incident Documentation and CAPA

| Pitfall | Consequence | Better Practice |
| --- | --- | --- |
| Writing `"cause: bad data."` | Repeats symptom; names no mechanism. | Pinpoint first bad hop + counterfactual proof. |
| Calling prior deployment the root cause. | Mistaking correlation for causation. | Pin source/reference; run v1 vs. v2 diffs. |
| Using 5 Whys to land on human blame. | Misses systemic barrier gaps. | Branch causes cleanly; write blameless evidence. |
| Forcing one mandatory root cause. | Misses parallel control-escape or consumer bugs. | Track separate cause, control, and impact chains. |
| Using `COUNT(*)` receipts as business count. | Retries mask missing keys. | Count distinct logical/current keys against manifest. |
| Checking only `COUNT(raw) == COUNT(output)`. | Missing and extra keys offset. | Run bidirectional anti-joins, multiplicity, and value checks. |
| Counting `HOLD` records as accepted. | Inflates usable coverage. | Track decision coverage vs. accepted coverage separately. |
| Counting multiple rule findings as separate bad events. | Overstates affected entities. | Separate distinct business keys from rule instances. |
| Checker timeout → `0 invalid`. | Falsely green gates. | Enforce `CHECK_ERROR`/`UNKNOWN` and mandatory coverage. |
| Mandatory rule skipped → auto-PASS. | Zero visibility into live quality. | Check expected rule registry; emit `MISSING_RESULT`. |
| SQL query prints violations yet exits `0`. | CI fails to block broken builds. | Use SQL assertions / `RAISE EXCEPTION` + `ON_ERROR_STOP`. |
| Deriving expected oracle from system outputs. | Circular self-validation. | Use independent golden/authoritative manifests. |
| Omitting source/reference snapshot versions. | Unreproducible history and false regressions. | Pin contexts, immutable lineage, and evidence digests. |
| Treating lineage edges as causal proof. | Blames the wrong layer. | Measure every hop; test competing hypotheses. |
| Labeling every reachable downstream asset "corrupt." | Overstates blast radius. | Verify actual reads, refreshes, and field usage. |
| No read logs ⇒ `"no impact."` | Ignores untracked exports/off-platform use. | Report `UNKNOWN_COVERAGE` and consumer inventory gaps. |
| Source backfill passes ⇒ close incident. | Stale exports, models, and reports linger. | Enforce consumer recovery and restatement. |
| Fixing corrupted rows without fixing mechanisms. | Defect recurs later. | Pair data correction with systemic CAPAs + tests. |
| Fixing mechanism without adding gates. | Similar bug class slips out next time. | Build prevention, detection, and mitigation layers. |
| CAPA written simply as `"monitor more."` | Unverifiable criteria. | Define fault-injection tests blocking gates. |
| Merged PR ⇒ action marked `VERIFIED_EFFECTIVE`. | Unproven in runtime conditions. | Separate implementation vs. effectiveness gates. |
| Test runner fails to execute yet marks `PASS`. | Fake CAPA completion. | Enforce `CHECK_ERROR` and expected test registries. |
| Observation windows lack denominators. | `"0 incidents"` proves nothing. | Log eligible runs, coverage, severity, and cohorts. |
| Relying purely on composite quality scores. | Critical breaches offset by trivial checks. | Keep hard gates independent. |
| Raising thresholds to silence alerts. | Hides real degradation. | Require approved exceptions, versions, and impact review. |
| Overwriting historical incident state during backfill. | Erases timelines and SLA breaches. | Emit new evaluations/snapshots while keeping history immutable. |
| Mixing UTC and local business timezones. | Scrambles timelines and deadlines. | Enforce offset-aware timestamps and business calendars. |
| Retrying external providers with fresh tokens post-timeout. | Risks double charges/payouts. | Pin operation IDs, mark `UNKNOWN_EFFECT`, reconcile first. |
| Posting raw bank IDs/PII in public postmortems. | PII/compliance leak. | Redact summaries and link RBAC evidence refs. |
| One person signs off code, evidence, and closure. | Lacks independent verification on critical data. | Mandate separate verifiers/approvers and ACLs. |
| Actions lacking owners or deadlines. | Orphaned follow-ups. | Enforce CAPA registries and overdue escalations. |
| Closing tickets strictly to lower MTTR. | Leaves unresolved risk open. | Require explicit closure gates for recovery and CAPA. |

## 25. Boundary Test Matrix for RCA and CAPA

These test cases validate **incident dossiers, evidence chains, remediation mechanics, and recurrence controls**. Specify `test_id, preconditions, fixture/snapshot/policy, action, expected measurement/decision, evidence, owner` for every test. Never run chaos/mutations touching live money or exposing PII in production.

### 25.1. Group A: Source, Measurement, Snapshots, and Timelines (T01–T15)

| Case | Scenario | Expected Result |
| --- | --- | --- |
| **T01** | 1,012 receipts, 12 exact retries, 1,000 current bank operation IDs. | Logical raw count = 1,000, not 1,012 operations. |
| **T02** | Manifest 1,000, raw 1,000, normalized 980. | First gap raw→normalized; 20 missing confirmed after keyset check. |
| **T03** | Bank feed required yet sends neither receipts nor manifest. | `MISSING_MANIFEST` / `UNKNOWN`, never `COMPLETE_ZERO`. |
| **T04** | Authoritative manifest `COMPLETE` expects 0; actual 0. | Valid `COMPLETE_ZERO` with evidence; `0/0` rate marked `N/A`. |
| **T05** | Expected `{A,B,C}`, observed `{A,B,X}`, count=3. | Flags missing `C` and extra `X`; count-only check rejected. |
| **T06** | Scan short-circuits upon spotting first missing key. | Confirmed FAIL, yet `missing_total` remains `UNKNOWN`/partial. |
| **T07** | Checker times out returning zero violation rows. | `CHECK_ERROR` / `UNKNOWN`; publication stays HOLD. |
| **T08** | Mandatory rule omitted from execution logs. | `MISSING_RESULT`; never coerced to PASS. |
| **T09** | Identical key/revision carries conflicting canonical fingerprints. | `KEY_PAYLOAD_CONFLICT`; never pick winner arbitrarily. |
| **T10** | Older source revision replays after newer revision. | Current selects authoritative revision, not ingest arrival order. |
| **T11** | Reference snapshot changed between two test runs. | `CONTEXT_MISMATCH`; do not blame v2 code prematurely. |
| **T12** | Business deadline 08:00, fixed snapshot ready 09:30. | 90-minute usable-data lateness recorded; historical SLA retained. |
| **T13** | Manifest expects 1,000 while raw snapshot is not yet `FINAL`. | `PENDING`/`UNKNOWN` readiness; no confirmed missing count yet. |
| **T14** | SQL `SELECT violations` prints 20 rows while `psql` exits `0`. | Require explicit assertion and non-zero CI exit propagation. |
| **T15** | Incident facts belong to S2 while report compares S3. | Keep `EVAL-S2` and `EVAL-S3` distinct; never mix versions. |

### 25.2. Group B: Causal Hypotheses and First Bad Hop (T16–T30)

| Case | Scenario | Expected Result |
| --- | --- | --- |
| **T16** | Raw 1,000, normalized 980, 20 unmatched merchants. | `H-JOIN` marked `SUPPORTED`; controlled reproduction needed to confirm. |
| **T17** | Raw 1,000, normalized 980, 20 cleanly quarantined. | Decision coverage = 100%, kept distinct from usable coverage. |
| **T18** | Replace `INNER JOIN` with `LEFT JOIN` omitting SCD fan-out checks. | Overlapping-interval mutation exposes duplicated output rows. |
| **T19** | Merchant M5 arrives post-reference finality while current uses stale ref. | Verify valid-time and source finality before blaming source. |
| **T20** | Compare v1 and v2 over differing input snapshots. | Invalid causal comparison; pin matching input and reference. |
| **T21** | v1 vs. v2 match counts and keysets while per-key amounts shift. | Accuracy regression fails checks. |
| **T22** | Raw misses keys alongside gaps in transport logs. | Investigate producer, transport, and ingestor without premature blame. |
| **T23** | Source manifest + raw keysets complete; producer-missing hypothesis tested. | `H-SOURCE` rejected while preserving evidence trail. |
| **T24** | Root cause written as `"careless developer."` | RCA review rejects; demands mechanistic and control evidence. |
| **T25** | Same incident pairs a data bug with a gate bypass. | Model as two independent causal streams / corrective actions. |
| **T26** | Graph shows temporal deploy correlation without counterfactuals. | Keep hypothesis `OPEN`/`SUPPORTED`, never `CONFIRMED`. |
| **T27** | `DISTINCT` strips duplicates before checking same-revision conflicts. | Fingerprint-conflict mutation exposes masked data loss. |
| **T28** | Raw→normalized count stays 1,000 via 20 drops + 20 extras. | Caught by bidirectional anti-joins. |
| **T29** | `JOIN` omits `tenant_id`, matching cross-tenant merchant rows. | Fails referential consistency and privacy isolation checks. |
| **T30** | Overlapping SCD merchant intervals multiply output rows. | Fails cardinality checks despite zero missing keys. |

### 25.3. Group C: CAPAs, Release Controls, and Effectiveness (T31–T45)

| Case | Scenario | Expected Result |
| --- | --- | --- |
| **T31** | CAPA reads `"increase monitoring"` with no test or owner. | Action specification incomplete; rejected at review. |
| **T32** | Action marked `IMPLEMENTED` with zero verified tests. | Cannot advance to `VERIFIED_IMPLEMENTED`/`VERIFIED_EFFECTIVE`. |
| **T33** | Implementation test PASSes while effectiveness hits `CHECK_ERROR`. | CAPA cannot close; observation gap stays open. |
| **T34** | Effectiveness PASS cites an older build digest. | Stale/version-mismatched evidence rejected. |
| **T35** | Implementer self-approves under policy demanding independent review. | Lacks independent sign-off; action remains `NOT_READY`. |
| **T36** | Zero mandatory CAPA actions defined. | Closure policy invalid / `NOT_READY`, avoiding vacuous PASS. |
| **T37** | Two actions share identical IDs with conflicting owners. | Duplicate config exception raised; no last-writer-wins. |
| **T38** | CAPA A2 drops 1 key via mutation yet gate stays `READY`. | Mutation FAILS; refuses `VERIFIED_EFFECTIVE`. |
| **T39** | CAPA A4 checker times out yet adapter returns PASS. | Critical gate bypass; action fails effectiveness. |
| **T40** | Checker timeout reports raw `invalid_count = 0`. | Violation count marked `UNKNOWN`; mandatory coverage incomplete. |
| **T41** | Test runner executes 0 tests yet CI job exits `0`. | Enforce fail-on-zero-tests policy; block merge. |
| **T42** | SQL selects violations cleanly without `RAISE EXCEPTION`. | Test runner stays green; CAPA verification FAILS. |
| **T43** | Signed attestation for snapshot S1 submitted to release S2. | Gate BLOCK/HOLDs mismatched-snapshot attestation. |
| **T44** | Policy upgrades `v3 → v4` while reusing `v3` effectiveness PASS. | Requires revalidating action/test scopes under `v4`. |
| **T45** | Action goes overdue while original owner transferred teams. | Escalates overdue breach; reassigns owner under audit. |

### 25.4. Group D: Consumer Recovery, Privacy, and Closure (T46–T60)

| Case | Scenario | Expected Result |
| --- | --- | --- |
| **T46** | Corrupt S2 published and `finance_report` verified read S2. | `EXPOSURE_CONFIRMED`; assess downstream monetary impact separately. |
| **T47** | Graph connects consumer, yet verified read logs show only S1. | Do not claim S2 exposure; monitor timeliness impact. |
| **T48** | Stale S2 PDF export persists after S3 fixes base tables. | Consumer recovery stays pending restatement; block closure. |
| **T49** | ML model trained on S2 features while feature table updated to S3. | Model artifact requires review or retraining. |
| **T50** | Serving pointer rolled back yet external payment capture succeeded. | Reconcile provider/operation ledger directly. |
| **T51** | Kafka outbox commits, crashes pre-ACK, replays identical event. | Stable keys prevent duplicate business effects. |
| **T52** | Payment provider call times out leaving status unclear. | Tag `UNKNOWN_EFFECT`; never retry with new operation ID. |
| **T53** | Privacy erasure request takes effect before historical reprocess. | Governance gate suppresses erased customer data. |
| **T54** | Postmortem shares raw bank operation IDs or PII in public chat. | Privacy/security breach; redact and lock ACLs. |
| **T55** | Ticket marked `CLOSED` before consumer recovery reviewed. | `RcaClosurePolicy` returns `NOT_READY`. |
| **T56** | Root cause sits at `SUPPORTED`, not yet confirmed/tested. | Closure gate blocked unless governed unknown-risk policy approves. |
| **T57** | Backfill restores all keys long past historical deadline. | Historical timeliness FAIL stays intact. |
| **T58** | Single confirmed duplicate payment among one million events. | Critical hard gate triggers regardless of high weighted scores. |
| **T59** | Two quiet post-CAPA days, yet 10/140 checker runs errored. | Effectiveness unproven; coverage ≈ 92.86%. |
| **T60** | All DQ checks PASS yet data usage lacks privacy clearance. | Governance gate BLOCKs promotion and closure. |

### 25.5. Essential Regression and Chaos Drills

**Drill 1 — Silent drop**

~~~text
setup:
  source manifest contains B105
  normalized output is intentionally missing B105
expected:
  keyset discrepancy found
  source/decision coverage incomplete
  mandatory gate BLOCKED
  incident evidence contains exact test scope
~~~

**Drill 2 — Checker outage**

~~~text
setup:
  authoritative ledger checker returns timeout
expected:
  CHECK_ERROR/UNKNOWN
  mandatory rule counted as incomplete
  release HOLD
  no "0 invalid records" PASS
  checker owner alerted
~~~

**Drill 3 — Parallel release**

~~~text
setup:
  active data snapshot S1
  release A proposes verified S2
  release B proposes S3 based on stale predecessor S1
expected:
  only authorized compare-and-swap succeeds
  losing release rechecks candidate/predecessor
  no fake publication success
  preserve both attempts and audit
~~~

**Drill 4 — External side effect**

~~~text
setup:
  DB outbox commit succeeds
  provider API may have completed operation
  caller times out before recording acknowledgment
expected:
  stable business operation ID
  UNKNOWN_EFFECT until provider/ledger reconciliation
  retries do not create a distinct financial effect
  not resolved by data pointer rollback alone
~~~

**Drill 5 — Incident closure**

~~~text
setup:
  corrected S3 fully verified
  A2 implementation PASS
  A2 effectiveness CHECK_ERROR
  finance export S2 not yet addressed
expected:
  data restoration may be recorded COMPLETE
  CAPA effectiveness NOT_VERIFIED
  consumer recovery PENDING
  incident closure NOT_READY
~~~

Run these drills strictly via mocks/fixtures without live business side effects. Record `injected_failure, expected gate, observed gate, evidence, result/owner` on each run; if the runner fails to execute, emit **`CHECK_ERROR`**, never `PASS`.

## 26. Practice Exercises

### Exercise A — Timeline Reconstruction and Fact Extraction

An incident presents:

~~~text
source manifest COMPLETE / expected 1000 bank operation IDs
raw physical receipts           = 1012
raw distinct current IDs        = 1000
normalized current IDs          =  980
quarantine/hold current IDs     =    0

07:15 transform v2 deployed
07:35 normalized S2 computed
07:42 ledger validator CHECK_ERROR
07:57 S2 published
08:00 required usable-data deadline
08:05 finance report read S2
08:12 DQ keyset alert detected
09:30 corrected S3 verified and available
10:00 finance report S3 restated
~~~

**Tasks:**

1. Compute raw and normalized business keyset coverage.
2. Do 1,012 physical receipts mean the source is `"101.2% complete"`?
3. Compute the number of keys lacking explicit decisions between raw and normalized.
4. Name 5 RCA timestamps and explain what each represents.
5. Contrast the data defect with the ledger validator failure.
6. At 07:45, what verdict should a proper release gate emit?
7. At 08:05, what consumer fact can be verified?
8. Compute usable-data lateness relative to the deadline.
9. Can you declare the exact monetary error in the report yet?
10. Draft an incident header containing at least 12 fields and two explicit unknowns.

### Exercise B — Separating Symptoms, Triggers, and Causes

An initial investigation notes:

~~~text
Finding:
  normalized bank missing B105 and B106

Hypothesis H1:
  source did not send B105/B106

Hypothesis H2:
  INNER JOIN dropped them because reference M5/M6 missing

Hypothesis H3:
  query dedup accidentally removed them

Hypothesis H4:
  release gate treated CHECK_ERROR as PASS
~~~

**Tasks:**

1. Write the factual symptom, trigger candidate, direct cause candidate, and escape-control candidate.
2. Given the raw fixture already holds B105/B106, within what scope is H1 rejected?
3. Design tests refuting or supporting H2 and H3.
4. Explain why H4 did not directly drop normalized keys yet remains essential.
5. Sketch the logical fault tree governing when a bad snapshot hits a consumer.
6. Construct at least two distinct 5 Whys branches.
7. What preconditions upgrade `H2 = SUPPORTED` to `CONFIRMED`?
8. Name two things you **must not do** while the RCA remains incomplete.

### Exercise C — SQL Practice on the Fixture

Section 9's fixture holds 6 expected logical operations, 7 physical receipts, 4 merchant reference matches, and 4 operations in normalized bad.

**Tasks:**

1. State counts of physical receipts, distinct versions, distinct current IDs, and normalized IDs.
2. Write an `EXCEPT` query locating missing keys across both `expected → raw` and `raw → normalized`.
3. Explain why `SELECT COUNT(*)` over expected vs. actual is insufficient.
4. If merchant M1 gained an overlapping SCD interval, what new defect could occur?
5. How do you detect same-key/revision payload conflicts prior to `DISTINCT ON`?
6. Given 4 `ACCEPT` and 2 `HOLD`, compute decision coverage and usable accepted coverage.
7. Why is valid `HOLD` handling alone still insufficient to release settlement?
8. Write a SQL assertion using `RAISE EXCEPTION` failing CI whenever keys are missing.
9. Sum amounts across the 6 expected vs. 4 accepted operations in the fixture.
10. Describe how to maintain independent oracles and snapshot pinning across input/reference shifts.

### Exercise D — Designing CAPAs That Alter System Behavior

A team fixed the `INNER JOIN` and added a Slack alert. CI runs only happy-path fixtures, validator timeouts log warnings while returning `success=true`, and the owner proposes closing the incident immediately post-deploy.

**Tasks:**

1. Why does this fail to prove recurrence prevention?
2. List at least 5 CAPAs spanning corrective, preventive, detective, and mitigating controls.
3. Write a full action specification for `RAW_TO_NORMALIZED_KEYSET`.
4. Design one negative mutation test each for A1–A4.
5. Distinguish verification of implementation from effectiveness for A2.
6. If 10/140 checker runs error out, compute mandatory evaluation coverage.
7. How do you prove a CAPA works in production even with zero new incidents?
8. Who must approve exceptions or residual risks?
9. Which CAPAs should act as hard gates under financial settlement?
10. List three conditions forcing an RCA to reopen.

### Exercise E — Java Closure Policy and Evidence Ledger

An incident reports:

~~~text
source corrected + S3 DQ verified             = true
cause evidence reviewed                       = true
consumer recovery reviewed                    = false
privacy review                                = true
mandatory DQ evaluations complete             = true
residual risk approved                        = false

A1 corrective: IMPLEMENTED only
A2 detective: VERIFIED_EFFECTIVE
  implementation test PASS build-v3 policy-v3
  effectiveness test CHECK_ERROR build-v3 policy-v3
A3 CI preventive: test PASS on build-v2 policy-v2
  current approved version build-v3 policy-v3
~~~

**Tasks:**

1. Can the incident close? List every independent blocker.
2. Specify which evidence each of A1, A2, and A3 lacks.
3. Is `CHECK_ERROR` a data defect or an effectiveness/test gap?
4. If retrying A2 effectiveness on `v3` PASSes, is the incident ready to close?
5. Why does a PASS on `build-v2` fail to verify `build-v3`?
6. Name an additional registry control preventing a single lucky PASS from representing the full suite.
7. Design three distinct status fields replacing a monolithic `status = DONE`.
8. Specify tests handling duplicate evidence IDs.

### Exercise F — Consumer Impact, Streaming, and External Side Effects

Consider these events:

~~~text
bank source parent manifest PENDING at 09:12
event window [09:00,09:10), allowed lateness 5 minutes
model feature deadline 09:18
source corrects events at 09:20
finance PDF already exported from wrong S2
payment provider timeout after possible capture
Kafka outbox retries after missing ACK
privacy erasure request becomes active
~~~

**Tasks:**

1. At 09:12, can orphan FAIL be confirmed yet?
2. At 09:20, how can current completeness evolve?
3. What kind of impact hit the 09:18 model deadline?
4. Does rolling back the data snapshot automatically retract the exported PDF?
5. Why don't Kafka offset commits guarantee external payment exactly-once execution?
6. What status does a provider timeout need before any retry?
7. How does privacy erasure change replay semantics?
8. List all roles required in consumer recovery.
9. Contrast confirmed exposure against confirmed business effect.
10. How much raw evidence may live inside public postmortems? Answer by principle rather than inventing retention days.

### Exercise G — Drafting a Complete Dossier for a New Incident

A data product `orders_revenue_daily` ingests orders from two sources (`app`/`web`). Post-release, dashboard revenue drops 8%. The system holds 20,000 physical receipts, some source revisions, a `JOIN` with customer SCD, and one batch check reporting `CHECK_ERROR`. Neither an authoritative source manifest nor a complete consumer export list exists yet.

**Tasks:**

1. Can you immediately log `"8% revenue lost due to JOIN"` as the confirmed cause?
2. Formulate at least 4 competing hypotheses with falsification tests.
3. Define grain, business period, and monetary/currency units before measuring.
4. Design an expected source registry so silent `app`/`web` outages cannot vanish.
5. Specify checks covering all six DQ dimensions.
6. Describe containment and release gating under `CHECK_ERROR`.
7. Build a consumer impact matrix preserving `UNKNOWN` pending export inventories.
8. Author at least 5 CAPAs with owners and acceptance tests.
9. Propose 8 effectiveness metrics alongside risk thresholds and hard gates.
10. Write an executive summary separating facts, hypotheses, and unknowns without blame.

## 27. Sample Answers and Explanations

### Answers A — Fact Sheet, Timestamps, and Verification States

1. `RawKeyCoverage = 1000/1000 = 100%`; `NormalizedKeyCoverage = 980/1000 = 98%` under matching keyset scope and authoritative manifest.
2. No. `1,012` counts **physical receipts** including 12 exact retries. `1012/1000 = 101.2%` mixes physical and logical grains rather than measuring business completeness.
3. `1000 − 980 = 20` distinct current IDs lack normalized records and explicit decisions once exact raw→normalized keyset parity is verified. Whenever unexpected IDs also appear, use bidirectional anti-joins rather than subtracting raw totals.
4. Examples: 07:15 **deploy** (trigger candidate), 07:35 **materialization** (S2 computed), 07:42 **checker error** (control gap), 07:57 **publish** (release promoted), 08:05 **consumer read** (exposure), 08:12 **detected** (alert), 09:30 **corrected ready** (usable restoration), 10:00 **restatement** (consumer recovery). Pair each with evidence and timezone; select ≥5 as needed.
5. The data defect is 20 missing keys across raw→normalized (confirmed once manifest/keys verify). The validator `CHECK_ERROR/UNKNOWN` is a **technical measurement outage**, which proves neither valid nor invalid amounts; both coexist here.
6. **`HOLD`/`BLOCK`**; mandatory checks lacked `COMPLETE/PASS`, barring S2 promotion. Measured keyset failures add an extra block reason.
7. Verified **`EXPOSURE_CONFIRMED`** for `finance_report` reading S2, while net financial impact downstream remains pending reconciliation.
8. `09:30 − 08:00 = 90 minutes` of usable-data lateness.
9. No. You need per-operation authoritative amounts and currencies, ledger/report mappings, FX/rounding rules, and proof of zero offsetting adjustments.
10. Include `incident_id, asset_id, tenant/source, business_date, intended_usage, severity, detected_at, business_deadline, source_manifest, input/reference/output snapshots, build/policy, expected/observed, measurement/outcome, owners, active snapshot, evidence_refs, consumer impact, containment`. Example unknowns: **net monetary delta** and **external PDF exports**.

### Answers B — Competing Hypotheses

1. Symptom: normalized misses B105/B106. Trigger candidate: v2 deployment. Direct cause candidate: `INNER JOIN` filtering unmatched merchant references. Escape control: adapter coerced checker error into PASS.
2. Within the **pinned raw/source fixture** containing B105/B106 and a verified manifest, `"producer omitted both ops"` is rejected **strictly for that fixture/snapshot**. Never extrapolate straight to the 1,000/980 production batch without verifying production raw captures.
3. For H2, compare exact missing keys with unmatched parent keys, run v1 vs. v2 on **identical input/reference**, and run a no-silent-drop variant. For H3, verify current selection, source revisions, and raw→current keysets; seeing all 6 IDs in `rca_current_raw` proves deduplication did not drop them.
4. H4 is a **control-escape defect**, not the cause of dropped rows. Yet it dictated whether the bad candidate shipped, demanding its **own remediation action**.
5. Model \(T = D \land P \land R\) (bad snapshot exists, passes gate, consumer reads it); blocking at the gate eliminates wrong-value exposure via publishing even if timeliness slips.
6. Two distinct branches: **data loss** (join → missing reference → fixture/contract gap) and **escape** (checker outage → adapter zero-rows PASS → typed state / expected-registry gap).
7. Requires controlled reproduction with matching inputs/references, verified key mappings and versions, `as_of` evidence queries, independent review, refutation of rival causes, and confirmed `first_bad_hop`.
8. Never destroy or mutate raw evidence `"to clean up"`; never blame `"source team"` solely from lineage edges or timestamps. Under high severity, **contain** immediately even before root cause confirms.

### Answers C — SQL and Decision Coverage

1. `7` physical receipts, `6` distinct source versions, `6` logical current IDs, `4` rows in `normalized_bad`.
2. Query:

   ~~~sql
   WITH expected AS (
       SELECT tenant_id,source_system,bank_operation_id
       FROM rca_expected_bank_keys
   ), raw_keys AS (
       SELECT tenant_id,source_system,bank_operation_id
       FROM rca_current_raw
   ), norm_keys AS (
       SELECT DISTINCT
           tenant_id,source_system,bank_operation_id
       FROM rca_normalized_bad
   )
   SELECT 'EXPECTED_TO_RAW' AS hop, *
   FROM (
       SELECT * FROM expected EXCEPT SELECT * FROM raw_keys
   ) AS missing_raw
   UNION ALL
   SELECT 'RAW_TO_NORMALIZED' AS hop, *
   FROM (
       SELECT * FROM raw_keys EXCEPT SELECT * FROM norm_keys
   ) AS missing_norm;
   ~~~

   Fixture reveals **2 missing normalized keys: `B105, B106`**. Pair with reverse anti-joins and multiplicity checks to spot unexpected extras too.
3. Distinct sets can share equal counts; duplicates and unexpected keys cancel out missing ones; aggregate amounts also offset errors. Always reconcile exact keysets and per-key attributes.
4. **Join fan-out** duplicates output rows wherever M1 overlaps effective dates; enforce `COUNT(matched_parent) == 1` per key and SCD non-overlap checks.
5. `GROUP BY tenant, source, bank_operation_id, source_revision HAVING COUNT(DISTINCT canonical_fingerprint) > 1`, tracking canonicalization/fingerprint versions.
6. `decision_coverage = 6/6 = 100%`; `accepted_usable_coverage = 4/6 ≈ 66.67%`; two `HOLD` rows are not accepted operations.
7. Financial settlement policy requires all expected operations resolved; `HOLD` leaves two operations unresolved, demanding release `HOLD` even with zero silent drops.
8. Assertion snippet:

   ~~~sql
   DO $$
   BEGIN
     IF EXISTS (
       SELECT 1
       FROM rca_expected_bank_keys AS e
       LEFT JOIN rca_decision_fixed AS d
         ON d.tenant_id = e.tenant_id
        AND d.source_system = e.source_system
        AND d.bank_operation_id = e.bank_operation_id
       WHERE d.bank_operation_id IS NULL
     ) THEN
       RAISE EXCEPTION
         'DQ missing current bank decisions';
     END IF;
   END
   $$;
   ~~~

   Complete hard gates also validate **extras/duplicates, accepted vs. HOLD ratios, checker states, and snapshot versions** executed under `psql -v ON_ERROR_STOP=1`. Against `rca_decision_fixed` (6 decisions), this PASSes; against `rca_normalized_bad`, it FAILs.
9. Expected total across all six = `10,000 + 5,000 + 2,000 + 4,000 + 7,000 + 8,000 = 36,000` minor VND; normalized bad four = `21,000`; delta = `15,000` minor VND. Never call that net financial loss if legitimate adjustments exist.
10. Anchor expected IDs in **independently approved source manifests** (never generated from outputs); pin source/reference/output snapshots, signed manifests, and policy versions; trigger fresh evaluations whenever inputs or references change.

### Answers D — Verifiable CAPAs

1. Patching the join omits reference completeness, fan-out guards, and control-escape gates; Slack messages lag past publication; happy-path CI fixtures miss missing parents; and adapters still fail open.
2. Example set: A1 corrective (HOLD/parent routing), A2 detective (raw→decision keyset gate), A3 preventive (CI missing-parent/SCD/multi-tenant fixtures), A4 corrective (typed checker fail-closed gate), A5 mitigating (atomic publish/restatement), plus manifest ownership if gaps exist.
3. Action A2 spec: `action_id, failure_mode, scope, owner, approver, due_at, rule/policy_version, expected_manifest, input/output snapshot, mandatory=true, exactly-one decision test, timeout/missing-result block, mutation drop/extra key, implementation evidence, independent effectiveness reviewer, observation window, residual risk`.
4. A1: drop merchant M5 → B105 routes cleanly to HOLD without vanishing. A2: delete B105 decision → gate BLOCKs. A3: add overlapping SCD rows → CI FAILS. A4: ledger checker timeout or missing result → gate HOLDs, never PASSes.
5. Implementation: rule deploys on the exact artifact and blocks injected faults in CI. Effectiveness: rule executes reliably and holds live or injected faults across approved windows and scopes with full measurement coverage.
6. `130/140 ≈ 92.86%` mandatory check completeness given 10 `CHECK_ERROR`s. Zero confirmed data failures never proves 100% effectiveness.
7. Combine mutation/chaos tests, expected rule coverage, attempted publishes vs. actual blocks, sufficient production run counts across key cohorts, zero bypasses, and consumer recovery receipts.
8. Business/release owners alongside independent quality reviewers, plus security/privacy approvers where applicable. Never allow developers to self-waive critical hard gates.
9. Missing mandatory bank keysets, per-key financial accuracy, confirmed duplicate effects, and mandatory `CHECK_ERROR`/`MISSING` states must act as hard gates—never diluted by weighted scores.
10. Reopen whenever mutations bypass gates, checker bypasses recur, measurement coverage drops or snapshots mismatch, stale consumer exports resurface, or schema/reference shifts break safeguards.

### Answers E — Closure Conditions for RCA/CAPA

1. **No.** Independent blockers include: unreviewed consumer recovery, unapproved residual risk, A1 sitting only at `IMPLEMENTED`, A2 lacking an effectiveness `PASS` (`CHECK_ERROR`), and A3 tested on mismatched `build-v2`/`policy-v2`. Preserve every blocker in the closure report.
2. A1 lacks implementation and effectiveness verifications and is not `VERIFIED_EFFECTIVE`. A2 lacks **effectiveness `PASS`** due to `CHECK_ERROR`. A3 holds a `PASS` against obsolete `build-v2/policy-v2` and must re-run on `build-v3/policy-v3` with independent review.
3. `CHECK_ERROR` is a **measurement/test-infrastructure or validator failure**, neither confirming invalid data nor proving control effectiveness.
4. Not yet. Closure also waits on A1, A3, consumer recovery, residual risk sign-off, and full expected-test/observation-window completion.
5. Code, policy, inputs, and semantics evolve; `build-v2` results prove nothing about `build-v3`. CAPA attestations must match approved builds, policies, and scopes.
6. Maintain an expected verification registry keyed by `(action_id, required_test_id, tenant, source, policy, build, evaluation_window)`, independent verifiers, `N/A` conditions, and minimum trial counts—never `COUNT(PASS) > 0`.
7. Split into `data_recovery_state`, `capa_effectiveness_state`, and `consumer_recovery_state` (plus `cause_review_state` and `residual_risk_approval_state` for critical assets).
8. Reject or alert on duplicate `verification_id` entries or conflicting outcomes on the same evidence ref rather than picking last-wins; the Java validator throws a configuration exception.

### Answers F — Downstream Impact and External Boundaries

1. At 09:12, the 5-minute grace past 09:10 has not expired (closing around 09:15); unmatched parents stay `PENDING` unless earlier finality closes explicitly.
2. `Current completeness` can increase post-correction once source/reference inputs stabilize; emit a new evaluation snapshot and compare keysets while preserving historical lateness breaches.
3. `risk_model` likely suffered a **timeliness/availability impact** waiting past 09:18 even without ingesting bad feature values; verify consumer refresh logs.
4. No. Exported PDFs are independent artifacts requiring inventory tracing, restatement, and recipient notification.
5. Kafka offsets/transactions are not atomic with external payment APIs; crashing between DB/provider calls and ACK can replay events—requiring stable business IDs and idempotency ledgers.
6. Set `UNKNOWN_EFFECT` whenever provider outcome is unclear; reconcile against provider ledgers using the identical operation token before retrying or compensating—never mint fresh operation IDs blindly.
7. Active privacy erasures/suppressions override raw retention during outputs; bitwise exact replay requires `permission_as_of` alignment, gated by privacy compliance.
8. Involve source/ingestion, DQ/release owners, consumer/model/report owners, payment ops/provider owners, security/privacy, and the incident commander as scope dictates.
9. **`EXPOSURE_CONFIRMED`**: consumer actually read the bad snapshot. **`BUSINESS_EFFECT_CONFIRMED`**: independent evidence proves wrong decisions, reports, or payouts occurred; neither entails the other automatically.
10. Apply **least privilege, data minimization, and valid retention/erasure policies**: store aggregate/redacted summaries, opaque evidence refs, restricted storage, and access audits—never invent retention window numbers.

### Answers G — RCA for the 8% Revenue Drop

1. **No.** `"Revenue −8%"` can stem from seasonality, late sources, silent source outages, product mix shifts, join bugs, FX errors, query logic, or monitoring outages. Absent manifests and consumer inventories, cause and impact stay unconfirmed.
2. H1: `app` source missing ops → check manifest/heartbeats; H2: `web` source silent → check expected source grid; H3: SCD join fan-out or drops → pin reference snapshots and verify cardinality/keysets; H4: refund/FX/unit math changed → verify per-key against ledger; H5: dashboard shows stale snapshot → check refresh logs. Pair each with disconfirming checks.
3. Specify grain `(tenant, source, order_id, current_revision)`, daily period anchored on timezone/holiday calendars, minor-unit amounts per currency, eligible statuses, and contract rules for refunds/discounts/VAT—never mix currencies lacking pinned FX snapshots.
4. Maintain an expected source registry listing required `app`/`web` scopes per tenant/date, manifest states, expected counts/keysets, and deadlines; `LEFT JOIN` arrivals so silent sources surface cleanly instead of defaulting missing manifests to `COMPLETE_ZERO`.
5. Completeness (manifest→raw→curated keyset), validity (required fields/types/statuses), accuracy (per-order amount/currency vs. ledger), consistency (SCD/parent/tenant/time joins), uniqueness (logical current orders, duplicate effects), and timeliness (sources/windows/reports meeting deadlines).
6. Under `CHECK_ERROR`/`UNKNOWN`, hard policies require **`HOLD`/`BLOCK`** on publication; keep last-known-good serving if appropriate with freshness caveats and page the checker owner.
7. List candidate dashboards, exports, and models via lineage; classify `POTENTIAL_DEPENDENCY`, `VERIFIED_READ`/`EXPOSED`, and `UNKNOWN_EXPORT_INVENTORY`—neither claiming "all dashboards wrong" nor "nobody affected."
8. Assign A1 manifest completeness (source owner), A2 per-hop keyset gate (DQ), A3 SCD cardinality fixtures (engineering), A4 typed checker gate (release), A5 read/export audits (analytics), A6 restatement (product), A7 privacy gate (governance)—each with acceptance, mutation tests, and independent verification.
9. Track source coverage, keyset completeness, per-key accuracy, currency totals, SCD fan-out/orphans, mandatory checker coverage, gate bypasses, consumer exposure, last-known-good age, on-time rates, and CAPA verification coverage; set confirmed financial or privacy breaches as hard gates.
10. Sample summary:

    > Dashboard revenue fell roughly 8% following a recent release, while current-period source completeness and mandatory ledger checks remain unconfirmed. Active hypotheses span source delivery, SCD joins, currency/unit rules, and stale dashboard refreshes. Neither root cause nor net monetary impact is verified yet; the new candidate remains on `HOLD` per policy while key consumers received freshness warnings. Next steps pin snapshots, reconcile expected sources and each hop, audit read logs, and publish evidenced CAPAs once causal mechanisms confirm.

    Never cite `"8% real revenue lost"` purely from a dashboard chart; it could strictly be a **reported metric discrepancy** rather than lost cash.

## 28. Pre-Review RCA Dossier Checklist

### 28.1. Identification and Scope

- [ ] Unique incident ID, severity, intended usage, asset, tenant, source, and business period specified.
- [ ] Named incident owner, on-call/escalation paths, and release/consumer-recovery approvers.
- [ ] Separated physical receipts, logical events/revisions, current business keys, operations, and rule findings.
- [ ] Pinned source/input/reference/output snapshots, build digests, and policy/rule versions.
- [ ] Recorded timezone, business calendar, SLA deadline, and `evaluation_as_of`.
- [ ] Anchored independent expected source registries/manifests capturing silent absent sources.
- [ ] Never treated job `status=SUCCESS` as data quality proof.

### 28.2. Evidence and Causation

- [ ] Every fact links an evidence ID, source, query/test definition, `as_of`, and verifier.
- [ ] Separated confirmed facts, open hypotheses, rejected hypotheses, unknowns, and decisions.
- [ ] Timeline captures both `occurred_at` and `observed_at` without falsifying timestamps.
- [ ] Per-hop reconciliation locates first bad hop rather than guessing from lineage links.
- [ ] Verified bidirectional missing/extra keysets, multiplicity, and per-key values.
- [ ] Checked `eligible == accepted ∪ HOLD ∪ quarantine ∪ reject` yielding one decision per key.
- [ ] Used branching 5 Whys, Ishikawa, and fault trees strictly as investigative tools rather than self-proof.
- [ ] Backed causal hypotheses with counterfactual/disconfirming tests and preconditions.
- [ ] Secured at least one independent review for critical causes.
- [ ] Refused forcing single causes whenever data defects and control escapes coexisted.

### 28.3. Impact and Containment

- [ ] Separated source/key/metric impact from confirmed downstream business effects.
- [ ] Checked consumer lineage and field dependencies by exact version and scope.
- [ ] Documented verified read/export/refresh proofs or marked `UNKNOWN_COVERAGE`.
- [ ] Tracked consumer timeliness impacts whenever holding bad candidates delayed delivery.
- [ ] Documented containment approvals, active/last-known-good snapshots, and release state.
- [ ] Verified privacy/security clearance; stripped PII from public incident channels.
- [ ] Refused concluding monetary/billing harm strictly from row counts or Kafka receipts.
- [ ] Prepared both data snapshot recovery and consumer/export/model restatements.
- [ ] Preserved historical SLA breaches and proof that defective S2 once shipped.

### 28.4. CAPA and Effectiveness Verification

- [ ] Tied every action directly to a verified cause, failure mode, or control gap.
- [ ] Populated non-empty owners, approvers, due dates, priorities, dependencies, and scopes.
- [ ] Included corrective, detective/preventive, and mitigating layers matching risk.
- [ ] Defined concrete behavioral acceptance criteria rather than `"deployed code"`.
- [ ] Covered expected negative, mutation, and chaos test cases.
- [ ] Separated implementation verification from effectiveness verification.
- [ ] Verified evidence matches approved build, policy, source, tenant, and versions.
- [ ] Never counted `CHECK_ERROR`, `PENDING`, or `MISSING_RESULT` as `PASS`.
- [ ] Enforced mandatory test registries and observation windows with sufficient volume.
- [ ] Assigned independent verifiers and residual-risk owners.
- [ ] Audited overdue, canceled, or waived actions with expiry and escalations.
- [ ] Refused closing CAPAs purely on zero incidents when measurement coverage lagged.

### 28.5. Pre-Closure Review Conditions

- [ ] Causes and control gaps verified, or unknowns/limits formally approved.
- [ ] Corrected snapshot revalidated across all mandatory rules.
- [ ] Source manifests and expected keysets complete and verified.
- [ ] Fixed version promoted safely with evidenced rollback/forward-fix plans.
- [ ] Exposed consumer artifacts restated/recovered or scheduled under approved plans.
- [ ] Privacy and governance approvals secured.
- [ ] CAPA action states and required verification proofs complete.
- [ ] Historical SLA breaches left un-scrubbed.
- [ ] Residual risks, waivers, and `next_review_at` signed by approvers.
- [ ] Full incident summary traceable through a versioned evidence manifest.

## 29. SQL Review Helpers: Never Let Missing Results Disappear

### 29.1. Expected Mandatory Rules Must Be an Independent Source

A trustworthy dossier checks **which rules were supposed to execute**, rather than counting PASS rows alone:

~~~sql
WITH expected_rules(
    asset_id,rule_id,policy_version,mandatory
) AS (
    VALUES
      ('settlement_daily','SOURCE_MANIFEST',
       'DQ-POLICY-v3',TRUE),
      ('settlement_daily','RAW_TO_NORMALIZED_KEYSET',
       'DQ-POLICY-v3',TRUE),
      ('settlement_daily','PER_KEY_AMOUNT',
       'DQ-POLICY-v3',TRUE),
      ('settlement_daily','DUPLICATE_BUSINESS_EFFECT',
       'DQ-POLICY-v3',TRUE),
      ('settlement_daily','OPTIONAL_TAGS',
       'DQ-POLICY-v3',FALSE)
),
actual_rule_results(
    asset_id,rule_id,policy_version,
    measurement_state,outcome
) AS (
    VALUES
      ('settlement_daily','SOURCE_MANIFEST',
       'DQ-POLICY-v3','COMPLETE','PASS'),
      ('settlement_daily','RAW_TO_NORMALIZED_KEYSET',
       'DQ-POLICY-v3','COMPLETE','FAIL'),
      ('settlement_daily','PER_KEY_AMOUNT',
       'DQ-POLICY-v3','CHECK_ERROR','UNKNOWN'),
      ('settlement_daily','OPTIONAL_TAGS',
       'DQ-POLICY-v3','COMPLETE','PASS')
)
SELECT
    e.rule_id,
    COALESCE(r.measurement_state,'MISSING_RESULT')
        AS measurement_state,
    COALESCE(r.outcome,'UNKNOWN') AS outcome,
    CASE
      WHEN r.rule_id IS NULL
        THEN 'MISSING_RESULT'
      WHEN r.measurement_state <> 'COMPLETE'
        THEN 'INCOMPLETE_MEASUREMENT'
      WHEN r.outcome = 'PASS'
        THEN 'VERIFIED_PASS'
      ELSE 'DATA_NON_PASS'
    END AS mandatory_gate_state
FROM expected_rules AS e
LEFT JOIN actual_rule_results AS r
  ON r.asset_id = e.asset_id
 AND r.rule_id = e.rule_id
 AND r.policy_version = e.policy_version
WHERE e.mandatory
ORDER BY e.rule_id;
~~~

Expected:

~~~text
SOURCE_MANIFEST              COMPLETE PASS
RAW_TO_NORMALIZED_KEYSET      COMPLETE FAIL
PER_KEY_AMOUNT                CHECK_ERROR UNKNOWN
DUPLICATE_BUSINESS_EFFECT     MISSING_RESULT UNKNOWN
~~~

Across four mandatory rules, **two completed** (one PASS, one FAIL) while **two remain unverified**. `OPTIONAL_TAGS=PASS` adds zero mandatory coverage. **Never** report `1 FAIL + 1 CHECK_ERROR + 1 MISSING_RESULT` as `"3 bad transactions"`; those are three distinct rule-level findings.

### 29.2. `CLOSED` Status Requires Checking Business Conditions

Query the temporary tables from Sections 11–13 to surface incidents needing review:

~~~sql
WITH capa_status AS (
    SELECT
        incident_id,
        COUNT(*) FILTER (
          WHERE status <> 'CANCELLED'
        ) AS active_actions,
        COUNT(*) FILTER (
          WHERE status <> 'CANCELLED'
            AND status <> 'VERIFIED_EFFECTIVE'
        ) AS actions_not_effective
    FROM rca_actions
    GROUP BY incident_id
),
cause_status AS (
    SELECT
        incident_id,
        COUNT(*) FILTER (
          WHERE status = 'CONFIRMED'
        ) AS confirmed_causes,
        COUNT(*) FILTER (
          WHERE status IN ('OPEN','SUPPORTED')
        ) AS unresolved_hypotheses
    FROM rca_hypotheses
    GROUP BY incident_id
)
SELECT
    i.incident_id,i.status,
    COALESCE(c.active_actions,0)
        AS active_actions,
    COALESCE(c.actions_not_effective,0)
        AS actions_not_effective,
    COALESCE(h.confirmed_causes,0)
        AS confirmed_causes,
    COALESCE(h.unresolved_hypotheses,0)
        AS unresolved_hypotheses
FROM rca_incidents AS i
LEFT JOIN capa_status AS c
  ON c.incident_id = i.incident_id
LEFT JOIN cause_status AS h
  ON h.incident_id = i.incident_id
WHERE i.status = 'CLOSED'
   OR COALESCE(c.actions_not_effective,0) > 0
   OR COALESCE(h.confirmed_causes,0) = 0;
~~~

**This is solely a dashboard query**, not closure authorization: canceled actions still need replacements or approved risk; confirming one cause doesn't verify all control paths; and consumer recovery, privacy, mandatory DQ, waiver expirations, and detailed test proofs fall outside this view. Enforce **`RcaClosurePolicy` in Java** and trusted governance workflows prior to closing.

### 29.3. Enforcing "Context Consistency" on Evidence

Queries omitting `tested_build` / `tested_policy` risk picking stale version PASSes. Prior to acceptance, enforce:

~~~text
action.approved_build_digest
       == verification.tested_build_digest

action.approved_policy_version
       == verification.tested_policy_version

verification.evidence_signed_and_accessible == true
verification.independent_review == true
verification.required_test_set_complete == true
verification.observation_population_sufficient == true
~~~

In practice, apply Section 16's `RcaClosurePolicy` in Java for the illustrative boundary. In production, anchor every condition in authenticated validators and immutable audit trails—never trusting submitter-supplied booleans.

## 30. Mini-Project: Auditable RCA + CAPA Report

### 30.1. Integrated Lab Prompt

Using the PostgreSQL fixtures in Sections 9–13 and Java 17+ from Section 16 inside an **isolated lab environment**, assemble a complete evidence bundle for the silent bank-operation loss incident:

1. **Start from the expected registry:** 6 bank operation IDs in manifest M09. Never derive oracles from actual outputs.
2. **Reproduce the defect:** raw holds 7 receipts / 6 logical IDs; `normalized_bad` holds 4 current IDs.
3. **Locate the first bad hop:** query missing keys across manifest/raw/normalized; prove B105/B106 lacked M5/M6 merchant matches.
4. **Separate data cause vs. control bypass:** retain both hypothesis/causal tracks cleanly; prove `CHECK_ERROR` never flips to PASS.
5. **Design remediation:** every current ID gets an explicit `ACCEPT`/`HOLD`/`QUARANTINE`/`REJECT` decision per contract with zero silent drops.
6. **Measure usability:** report decision coverage, accepted coverage, and keyset/value correctness separately.
7. **Author 5 CAPAs:** join routing, keyset gate, CI negative suite, checker adapter, and downstream recovery.
8. **Build the evidence ledger:** pin source/reference/output snapshots, code/policy versions, test query IDs, and approval refs.
9. **Write mutation tests:** delete one normalized key, inject overlapping merchant dims, simulate checker timeouts, and omit mandatory results.
10. **Build consumer matrix:** mark `finance_report` S2 read confirmed; keep unverified models/exports as `UNKNOWN`.
11. **Construct the timeline:** occurred, observed, published, detected, corrected, and restated times alongside the SLA deadline.
12. **Exercise Java closure policy:** confirm `IMPLEMENTED` alone and `CHECK_ERROR` effectiveness return `NOT_READY`.
13. **Simulate revalidation:** emit versioned corrected S3 with simulated evidenced mandatory DQ PASSes and reviewed consumer recovery.
14. **Publish the dossier:** fact sheet, hypothesis register, timeline, evidence refs, CAPA table, observation window, and residual risks.

### 30.2. Passing Criteria

~~~text
SOURCE_EXPECTED_KEYS                 = 6
RAW_LOGICAL_KEYS                    = 6
RAW_PHYSICAL_RECEIPTS               = 7
NORMALIZED_BAD_KEYS                 = 4
MISSING_NORMALIZED_KEYS             = B105,B106

CORRECTED_DECISION_COVERAGE         = 6/6
CORRECTED_ACCEPTED_COVERAGE         = 4/6 until
                                     reference resolved
RELEASE_FOR_CRITICAL_SETTLEMENT     = HOLD until
                                     eligible keys verified

CHECKER_TIMEOUT                     = CHECK_ERROR/UNKNOWN
REQUIRED_RESULT_MISSING             = MISSING_RESULT/UNKNOWN
BAD_CANDIDATE_PUBLISHED             = should be BLOCKED
CONSUMER_S2_READ                    = EXPOSED if verified

CAPA_IMPLEMENTED_WITHOUT_EVIDENCE   = NOT_READY
CAPA_EFFECTIVENESS_CHECK_ERROR      = NOT_READY
FULLY_VERIFIED_CAPA                 = READY_FOR_APPROVAL
~~~

No need to invent real production financial payloads or transactions. **Success** means proving:

- **Why the error happened** using per-hop diffs and controlled reproduction rather than deploy-time correlation.
- **Why the error escaped controls** via fail-open checker adapter tests.
- **Which impacts are confirmed** vs. still `UNKNOWN`.
- **Why preventive controls work** via mutation/negative tests, expected-rule coverage, and independent review.
- **Incidents refuse premature closure** while consumer recovery, approvals, or effectiveness proofs remain incomplete.

### 30.3. Summary Across Three Maturity Tiers

| Tier | Minimum Evidence | Next Upgrade Step |
| --- | --- | --- |
| **Foundational** | Incident header, timeline, expected/observed keys, hypotheses, owner. | Per-hop SQL, pinned source/reference snapshots. |
| **Controlled** | Verified root causes, consumer exposure map, CAPA owners & acceptance tests. | Negative suites, typed release gates, evidence ledger. |
| **Production-ready** | Immutable evidence, independent CAPA effectiveness, versioned restatement, privacy/side-effect controls. | Cohort-based SLIs, chaos drills, periodic control audits. |

## 31. Key Takeaways

- **RCA is not naming one SQL bug.** Every data incident spans at least three dimensions: fault generation, failed barrier controls, and downstream exposure.
- **Keep facts, hypotheses, and decisions distinct.** Symptoms may be confirmed while mechanisms remain open hypotheses.
- **Anchor denominators in authoritative sources.** Completeness cannot be checked solely over arrived rows; physical retries add zero logical key coverage.
- **Reconcile per hop, snapshot, policy, and business grain.** Equal `COUNT(*)` guarantees neither matching keysets nor accurate per-key values.
- **`CHECK_ERROR`/`PENDING`/`MISSING_RESULT` is never `PASS`.** Absent measurements signify blind spots in controls, never zero defects.
- **Data repair is correction; mechanism repair is corrective action; lasting prevention demands multi-layered CAPAs.**
- **Merged code never equals an effective CAPA.** Prove controls with acceptance/negative tests, verified implementations, sufficient observation windows, and independent reviewers.
- **Consumer exposure requires actual read/refresh proof; business harm requires independent reconciliation.** Stale exports, PDFs, and ML models linger after base tables rebuild.
- **Never erase history during backfill.** Current truth may reside cleanly at S3 while preserving that corrupt S2 once shipped, consumers read it, and deadlines slipped.
- **One critical violation is never averaged away by composite scores.** Hard gates, privacy governance, and external-effect safety stand independently.
- Within `DATA_QUALITY`, an incident dossier earns trust when it proves **what broke, why it broke, who was exposed, how it was repaired, and why evidence shows it will not recur** across all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
