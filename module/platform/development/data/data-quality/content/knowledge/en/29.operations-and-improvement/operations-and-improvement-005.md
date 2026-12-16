# Designing Handling Guides for Each Alert Group

A dashboard reporting "missing customer key rate rising," "reference source unfinalized," "9 duplicate payment keys," "distribution shift PSI = 0.23," and "two checks timed out" cannot be handled with a single generic instruction: *"Check the data, fix the errors, and rerun."* Every signal differs in **evidence, risk, owner, verification step, authorized repair scope, downstream protection behavior, and closure criteria**. Crucially, **an unexecuted check or an incomplete source does not prove the source data is defective**.

The lesson **"Designing Handling Guides for Each Alert Group"** belongs to the **Operations and Improvement** chapter of the **`DATA_QUALITY`** module. Learners design an **alert taxonomy**, an **alert contract**, and dedicated **runbooks/SOPs** for alert groups spanning **completeness, validity, accuracy, consistency, uniqueness, timeliness, referential integrity, data distribution, check execution infrastructure, and publication readiness**. The lesson uses a consistent synthetic payment dataset throughout, paired with PostgreSQL, Java 17, response playbooks, metric computation examples, re-evaluation workflows, and worked exercises.

> **Core Principle:** An alert is a **signal requiring triage and verification**, not complete proof of root cause. A solid handling guide specifies **what is already known, what remains unknown, what must be protected immediately, who is authorized to act, and what evidence permits closing the alert**.

All thresholds, SLAs, record counts, and owner names in this lesson are **instructional assumptions**, not universal production defaults or directives for any live payment system. Applying any of them in production requires explicit sign-off from data/business owners, DBAs, and operations teams.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **metric, anomaly, alert, incident, finding, business impact, and remediation**, without mistaking an alert for an already root-caused incident.
2. Group alerts by **data dimension, failure mode, root-cause domain, source/consumer scope, and impact level**.
3. Design an **alert contract** capturing rule/metric IDs, numerator–denominator definitions, snapshot, eligibility, baseline, threshold, severity, owner, routing, evidence, and action.
4. Choose **absolute, relative, dynamic, and persistence thresholds**, incorporating hysteresis, deduplication, and cooldowns to avoid alert storms.
5. Author **dedicated SOPs/runbooks** for completeness, validity, accuracy, consistency, uniqueness, timeliness, referential integrity, and distribution drift.
6. Separate alerts backed by **proven bad data** from **`UNKNOWN`, `NOT_EVALUATED`, `TIMEOUT`, missing sources/references, and checker failures**.
7. Define **`triage → contain → diagnose → repair → re-evaluate → reconcile → close`** with explicit preconditions and approval roles.
8. Configure severity, routing, and escalation by **business impact, criticality, scope, confidence, and time-to-harm**, not error percentage alone.
9. Produce auditable records capturing raw/source snapshots, rule versions, time windows, affected logical keys, issue generations, changelogs, tickets, and notifications.
10. Practice PostgreSQL to generate alert candidates, deduplicate by incident key, verify thresholds, and reconcile counts.
11. Use Java 17 to simulate an alert-decision engine and idempotent incident state machine.
12. Distinguish **`HOLD`, `QUARANTINE`, `PROVISIONAL`, `DEFER`, and `CONTINUE_WITH_EXCEPTION`** along with their distinct publication consequences.
13. Investigate multi-dimensional alerts without double-counting **affected records** when findings overlap.
14. Write runbooks covering false positives, reference outages, stale snapshots, schema changes, duplicate deliveries, delayed partitions, and miscalibrated thresholds.
15. Define operational KPIs such as MTTD, MTTA, MTTR, breach rate, repeat incidents, alert precision, unknown coverage, and remediation durability.
16. Verify SOPs through tabletop scenarios, fault injection over synthetic data, worked exercises, and handover checklists.

## 2. An Alert Does Not Equal a Defective Record

| Concept | Question Answered | Example | Common Mistake |
|---|---|---|---|
| **Metric** | What quantity was measured? | `missing_customer_rate=0.60%` | Guessing root cause directly |
| **Rule evaluation** | What did one rule run observe? | 54/8,970 customer IDs `NULL` | Dropping denominator/coverage |
| **Finding** | Which subject failed and with what evidence? | Payment `P101` lacks Customer ID | Summing multiple findings into distinct records |
| **Anomaly** | Does it deviate from baseline? | `PSI=0.23 > 0.20` | Automatically declaring data invalid |
| **Alert** | Which monitoring rule triggered? | `DQ-NULL-01` exceeded `0.50%` | Paging everyone indiscriminately |
| **Incident** | What event needs coordination and decisions? | Critical feed placed on `HOLD` | Spawning a fresh ticket every 5 minutes |
| **Root cause** | What verified defect caused it? | Producer mapping became nullable | Declaring cause prior to investigation |
| **Remediation** | What changes, approved by whom? | Producer emits source correction | Silently editing raw values or thresholds |
| **Recovery evidence** | Why may the incident close? | Re-evaluation passes + consumer `ACK` | Closing merely because the alert cleared |

Consider `CHECK_TIMEOUT`: this is a **check execution failure**. If 50 payments went unchecked due to a timeout, there is zero proof all 50 lack customer IDs. A proper runbook **records data outcome `UNKNOWN`/`NOT_EVALUATED`, applies risk-based gating, and schedules bounded retries** instead of inventing 50 fake `CUSTOMER_NOT_FOUND` findings.

### 2.1. Separate Three Status Layers

**Data status:** `PASS / FAIL / UNKNOWN` per rule. **Execution status:** `COMPLETED / TIMEOUT / RESOURCE_EXHAUSTED / CANCELLED / NOT_EVALUATED_DEPENDENCY`. **Publication / incident status:** `FINAL / PROVISIONAL / HOLD / QUARANTINED` and `OPEN / ACKED / MITIGATING / MONITORING / RESOLVED`.

Never collapse all three layers into one `isValid=false` variable. Both triage and closure fail whenever a backend timeout renders as "invalid business data."

### 2.2. Alerts Must Be Actionable

A signal becomes an actionable alert only when it defines:

- **Clear risk or impact:** mandatory transaction fields, regulatory reporting, or critical data quality.
- **Known confidence and coverage:** were source and reference feeds fully read?
- **Explicit coordinating owner:** who acknowledges, acts, and approves?
- **Handling path:** verification, containment, remediation, and revalidation steps.
- **Closure criteria:** numeric targets, observation window, and downstream sign-off.

Unactionable alerts or alerts firing 100 times for one unchanged cause create **alert fatigue**, demanding rule/routing fixes rather than simply raising thresholds to reduce noise.

## 3. Grouping Axes: Quality Dimension × Root-Cause Domain × Urgency

Grouping solely by **data-quality dimension** tells you **what attribute was tested**, not which team fixes it. Completeness gaps can come from producers, ingestion, dropped partitions, unclosed source manifests, or dead checkers.

| Primary Group | Typical Sub-Types | Mandatory Evidence | Typical Owning Team |
|---|---|---|---|
| **`SOURCE_READINESS`** | Partition unclosed, manifest missing, CDC gap | Expected vs observed partitions, watermark, close state | Source / platform |
| **`COMPLETENESS`** | Missing rows, required field `NULL`/blank | Eligible population, expected count, missing-field keys | Producer / data steward |
| **`VALIDITY`** | Type, range, regex, Unicode/encoding errors | Raw/normalized values, field, schema version | Producer / contract |
| **`ACCURACY`** | Disagreement with authority, amount mismatch | Authoritative snapshot, matched pairs, confidence | Business / finance / MDM |
| **`CONSISTENCY`** | Cross-field, cross-system, invalid state transition | Rule dependencies, both sides, `as_of` | Business + pipeline |
| **`UNIQUENESS`** | Duplicate event, duplicate key, conflicting payload | Logical key, payload hash, delivery ID | Producer / idempotency owner |
| **`TIMELINESS`** | Slow ingest, event-time SLA breach, late edits | Event/ingest/processing timestamps, watermark | Source / platform |
| **`REFERENTIAL`** | Orphan key, inactive/expired parent, ambiguous SCD2 | Composite key, authority health, valid-time | Producer + reference steward |
| **`DISTRIBUTION/DRIFT`** | PSI, quantile shift, sudden null/zero spike | Baseline version, cohort, sample sizes | Analytics / model / data owner |
| **`CHECK_EXECUTION`** | Timeout, resource exhaustion, partial execution | Planned vs completed keys, error code, backend health | DQ runner / DBA |
| **`PUBLICATION`** | Stale metric, missing consumer `ACK`, policy mismatch | Snapshot/run/publication ID, recipient status | DQ publishing |
| **`SECURITY/CONTRACT`** | Breaking schema, unauthorized access, PII leak | Source/schema version, access/audit trace | Security + contract owner |

An alert may carry **multiple tags** while assigning **one primary handling group** at triage time. For example, does `CUSTOMER_REFERENCE_MISSING` route to `REFERENTIAL` or `COMPLETENESS`? If `customer_id` is absent on the child row, primary group is `COMPLETENESS`; if the child key is non-blank yet missing in a `CLOSED` authoritative parent, primary group is `REFERENTIAL`.

### 3.1. Never Confuse Alert Group With Root Cause

- **Observed failure group:** `INVALID_AMOUNT_TEXT`.
- **Hypothesis:** Producer recently changed decimal locale formatting.
- **Verified root cause:** Release `producer-v42` emitted decimal commas contrary to contract, reproduced against identical raw samples.

Store hypotheses separately; never assert `ROOT_CAUSE=PRODUCER_RELEASE` without deployment timelines, reproduction, or concrete evidence.

### 3.2. Primary Group Can Change After Triage

An alert starts as `PAYMENT_REFERENCE_NOT_FOUND`, yet inspection reveals the reference snapshot loaded only 8/10 shards. It can re-route primary handling to `SOURCE_READINESS/REFERENCE_UNAVAILABLE` while preserving a link to the initial alert—never erasing history. Once the reference finishes loading, re-evaluate every payment to isolate true orphans.

## 4. An Alert Contract Must Provide Enough Context to Act

An alert definition cannot just say `metric > threshold`. It needs:

| Field | Meaning | Illustrative Value |
|---|---|---|
| `alert_id` | Stable alert rule ID | `DQ.COMPLETENESS.FIELD_NULL.V1` |
| `rule_id` | Source DQ rule producing the metric | `CUSTOMER_ID_REQUIRED` |
| `metric_id` | Semantic metric identifier | `required_customer_null_rate` |
| `dimension/group` | Primary group and secondary tags | `COMPLETENESS` |
| `asset/source` | Data product | `PAYMENT_EVENTS` |
| `scope` | Tenant, partition, consumer, window | `T1–T2, 2026-12-09` |
| `grain` | Counting unit | Logical payment events |
| `eligibility` | Applicability preconditions | `status=PAID`, source manifest `CLOSED` |
| `numerator` | Defective count | `54` |
| `denominator` | Eligible evaluated population | `8,970` |
| `coverage` | Did all required checks finish? | `8,970/8,970` across closed shards |
| `snapshot` | Source and reference versions | `PAY-20261209-CLOSE` |
| `threshold` | Limit, units, and comparator | `> 0.005` (`0.50%`) |
| `trigger_policy` | Windowing / persistence | 2 consecutive checks; immediate if critical |
| `baseline` | Historical/seasonal reference | `baseline-v3` |
| `severity_policy` | P0/P1/P2/P3 or equivalent | `P2` default, escalates by impact |
| `confidence` | Evidence completeness status | `CONFIRMED` / `PROVISIONAL` |
| `first_seen/last_seen` | Tracks persistence and MTTD | Timezone-aware timestamps |
| `correlation_key` | Incident deduplication key | `asset+group+scope+window+policy` |
| `owner/backup` | Primary responder / backup team | Producer on-call + Data Steward |
| `business_gate` | `HOLD`/`PROVISIONAL`/quarantine | Per consumer contract |
| `runbook_url/version` | Active procedure guide | `RUNBOOK-COMP-v2` |
| `evidence_ref` | Access-controlled pointer/query | Evaluation ledger ID |
| `escalation_policy` | Escalation timer and targets | Per severity/on-call rota |
| `close_criteria` | Verification required to close | Source repaired + re-eval |
| `privacy` | Logging restrictions | No raw PII in alert payload |

Without a `denominator`, `missing=54` has completely different meaning across 500 vs 8 million rows. Without `coverage`, `0 FAIL` might mean **0 actual errors** or **the rule never executed**.

### 4.1. Configure by Outcome Contract Rather Than Text Strings

Example:

~~~yaml
alert_id: DQ.COMPLETENESS.CUSTOMER_ID.V1
asset: PAYMENT_EVENTS
rule_id: CUSTOMER_ID_REQUIRED
primary_group: COMPLETENESS
scope_keys:
  - tenant_id
  - business_date
data_grain: logical_payment_event
source_snapshot_required: CLOSED
metric:
  numerator: missing_customer_count
  denominator: eligible_closed_event_count
  comparison: ">"
  threshold_ratio: 0.005
  min_denominator: 100
trigger:
  consecutive_complete_windows: 2
  immediate_if_critical_affected: true
  dedup_key:
    - alert_id
    - asset
    - tenant_id
    - business_date
    - policy_version
severity_policy: RISK_BASED
business_gate_policy: CONSUMER_APPROVED
primary_owner: PAYMENT_PRODUCER_ONCALL
backup_owner: DATA_STEWARD
runbook_id: RUNBOOK-COMP-001
close_requires:
  - SOURCE_EVIDENCE
  - APPROVED_CORRECTION
  - RE_EVALUATION
  - CONSUMER_RECONCILIATION
policy_version: "1.0"
~~~

This is an **illustrative contract**: `primary_owner` and caps do not prescribe any real team's setup. Below `min_denominator`, never auto-treat low percentages as `PASS`; enforce an **insufficient sample / low confidence** policy or absolute count cutoffs.

### 4.2. Distinguish Alert Occurrences From Incident Versions

Each checkpoint or window runs an alert evaluation. The **exact same correlation key** can trigger across 10 polling runs—updating **`occurrence_count`/`last_seen` on one incident**, rather than opening 10 tickets. Conversely, the same rule across a **different tenant** or **different business window** warrants distinct incidents when ownership or impact differs. Avoid overly broad correlation keys that mash unrelated outages together.

## 5. Severity and Decision Authority

Priority is never computed from raw error percentage alone. Evaluate:

\[
\text{Risk context} =
(\text{business impact},\text{scope},\text{urgency},
\text{reversibility},\text{confidence},\text{consumer criticality}).
\]

| Illustrative Level | Characteristics | Typical Response |
|---|---|---|
| **P0 / Critical** | Major financial, safety, regulatory harm or irreversible loss; immediate response needed | Incident commander, containment, paging per rota and business owner |
| **P1 / High** | Critical gate lacks evidence or fails substantially with imminent downstream risk | Hold/restrict release, multi-owner coordination, priority revalidation |
| **P2 / Moderate** | Scoped violations with workarounds and scheduled fix SLA | Owned ticket with deadline, monitoring, and planned fix |
| **P3 / Informational** | Trend/diagnostic signal without immediate critical impact | Dashboard/backlog tracking, periodic review |

**Never assume 9 duplicate payments automatically mean 9 double charges**—check idempotency and settlement side effects first. Equally, **never wait for financial damage before protecting downstream consumers** when duplicates risk irreversible settlement; trigger `HOLD`/`STOP` immediately under approved risk policies.

### 5.1. Decision Authority Matrix

| Decision | Accountable Role | Notes |
|---|---|---|
| `ACK` / triage | DQ / on-call | Confirms receipt only, never resolution |
| Pause publication | Data product owner or incident delegate | Governed by policy and RBAC |
| Quarantine affected keys | Authorized pipeline operator | Never delete raw records |
| Modify source values | Producer / source owner | Versioned corrections only, no silent edits |
| Fix authority/reference | MDM / data steward | Verify valid-time and uniqueness |
| Change thresholds/rules | DQ + business approver | Change-controlled; never tune just to close alerts |
| Backfill / replay | Platform owner + downstream consumers | Idempotency and full reconciliation |
| Accept exception | Risk / business owner | Bounded scope, expiry, residual risk log |
| Close incident | Incident owner + acceptance owner | Requires proof and consumer `ACK` |

### 5.2. Separate Response SLO From Data Repair SLA

For instance, an illustrative `P1` SLO sets **15-minute `ACK`**, rapid containment, and regular updates—yet producer fixes may take 2 hours to trace root cause, and backfills longer still. Never confuse `MTTA = 15 minutes` with promising repaired data in 15 minutes. Deadlines depend on severity, on-call shifts, data contracts, and business constraints.

## 6. Common Lifecycle: From Signal to Evidence-Backed Closure

~~~mermaid
flowchart TD
 A["DQ metric & evaluation evidence"] --> B{"Source, coverage & execution complete?"}
 B -- "No" --> C["UNKNOWN / SOURCE_NOT_READY / CHECK_EXECUTION"]
 B -- "Yes" --> D{"Trigger policy breached?"}
 D -- "No" --> E["Healthy/monitor with context"]
 D -- "Yes" --> F["Dedup/correlate alert occurrence"]
 C --> F
 F --> G["ACK + triage + assign owner"]
 G --> H{"Downstream impact imminent?"}
 H -- "Yes" --> I["HOLD / quarantine / protective gate"]
 H -- "No" --> J["Observe + gather evidence"]
 I --> K["Diagnose cause with source/authority"]
 J --> K
 K --> L["Approved correction / fix / exception"]
 L --> M["Versioned re-evaluation & regression"]
 M --> N{"Criteria pass & consumers reconciled?"}
 N -- "No" --> K
 N -- "Yes" --> O["MONITORING / CLOSE + prevention action"]
~~~

Every handling flow covers at least seven stages:

1. **Detect** — evaluate metrics/candidates, capturing source snapshot, window, and rule result.
2. **Qualify** — check denominator, coverage, baseline, source/reference readiness, and false-positive risk.
3. **Route / acknowledge** — resolve primary group, severity, owner, backup, deadline, and correlation key.
4. **Contain** — protect downstream consumers per contract without causing collateral side effects.
5. **Diagnose / repair** — separate root cause from symptom, shipping versioned fixes upstream.
6. **Re-evaluate / reconcile** — rerun on compatible snapshots/policies, verifying keys and downstream balances.
7. **Close / improve** — record closure proof, run postmortems calibrated to severity, and add prevention tests.

### 6.1. Minimum Runbook Template for Any Alert Group

~~~text
Runbook ID / Version:
Purpose / Alert group / Applicability:
User-visible symptom:
Metric definition and source readiness prerequisites:
Primary owner / Backup / Escalation:
Severity / business gate:
Immediate safety & containment:
Evidence to capture:
Triage decision tree:
Root-cause hypotheses and verification queries:
Approved remediation by cause:
Re-evaluation and replay prerequisites:
Acceptance & closure criteria:
Monitoring period after fix:
Incident/logging/privacy requirements:
Known false positives and constraints:
Related policy/change IDs:
~~~

**A runbook is not an unconditional automation script.** Actions like killing queries, quarantining transactions, replaying streams, or editing MDM carry operational blast radius and require authorization, scopes, and idempotency checks. Document **"when NOT to act"** right next to every recommended step.

## 7. Running Example Dataset: 10 Payment Partitions

A synthetic data product `PAYMENT_EVENTS` covers **business date `2026-12-09` in timezone `Asia/Ho_Chi_Minh`**, where contract specifies **1,000 expected logical events per partition**. At checkpoint **`2026-12-10 10:20+07`**, `P01–P09` are **`CLOSED`/`EXHAUSTIVE`**, while `P10` stays `OPEN` past its **`10:10+07`** close deadline.

| Partition | Expected | Observed | Source status | Known missing after close |
|---|---:|---:|---|---:|
| `P01` | 1,000 | 995 | `CLOSED` | 5 |
| `P02` | 1,000 | 995 | `CLOSED` | 5 |
| `P03` | 1,000 | 1,000 | `CLOSED` | 0 |
| `P04` | 1,000 | 990 | `CLOSED` | 10 |
| `P05` | 1,000 | 1,000 | `CLOSED` | 0 |
| `P06` | 1,000 | 995 | `CLOSED` | 5 |
| `P07` | 1,000 | 1,000 | `CLOSED` | 0 |
| `P08` | 1,000 | 995 | `CLOSED` | 5 |
| `P09` | 1,000 | 1,000 | `CLOSED` | 0 |
| **`P10`** | **1,000** | **970** | **`OPEN`/late** | **30 unverified pending gap** |
| **Total** | **10,000** | **9,940** | **9/10 `CLOSED`** | **30 confirmed closed gap** |

- Across the **9 `CLOSED` partitions**, expected = **9,000**, observed = **8,970**, giving **30 confirmed count-gap logical events** in the fixture.
- `P10` has **970/1,000 observed**; the 30 difference is a **temporary `OPEN`-source gap**, lacking final proof that 30 events truly vanished. Since the deadline passed, emit **`SOURCE_READINESS_LATE`** for `P10` rather than folding it into `CLOSED_RECORD_GAP`.
- Total observed = **`8,970 + 970 = 9,940`** out of `10,000` expected. Never announce `"60 confirmed missing records"` when 30 sit inside `OPEN` `P10`.
- Detailed data-quality rates are computed strictly over the **8,970 logical events in the 9 `CLOSED` partitions** with finished rules and compatible references; `P10`'s 970 `OPEN` events do not auto-score `PASS` or `FAIL`.

### 7.1. Confirmed Finding Counts in the Closed Cohort

| Rule / Group | Numerator | Denominator | Rate or Value | Illustrative Threshold |
|---|---:|---:|---:|---:|
| `CLOSED_RECORD_GAP` / completeness | 30 | 9,000 expected | **0.333%** | > 0.20% |
| `CUSTOMER_ID_NULL` / completeness | 54 | 8,970 observed | **0.602%** | > 0.50% |
| `INVALID_AMOUNT_TEXT` / validity | 18 | 8,970 | **0.201%** | > 0.15% |
| `CUSTOMER_REF_MISSING` / referential | 27 | 8,970 | **0.301%** | > 0.20% |
| `DUPLICATE_EVENT_KEY` / uniqueness | 9 | 8,970 | **0.100%** | > 0% |
| `STATUS_CONFLICT` / consistency | 12 | 8,970 | **0.134%** | > 0.10% |
| `LATE_AFTER_SLA` / timeliness | 45 | 8,970 | **0.502%** | > 0.40% |
| `AMOUNT_MISMATCH_SAMPLE` / accuracy | 6 | **300 verified sampled** | **2.00% sample** | > 1.00% sample |
| `AMOUNT_DISTRIBUTION_PSI` / drift | — | Baseline/current bins | **0.23 PSI** | > 0.20 PSI |

These finding counts are synthetically generated independently and **may overlap on the same event**. Never sum \(54+18+27+9+12+45+6\) as distinct defective records. `AMOUNT_MISMATCH_SAMPLE` uses **denominator 300** rather than `8,970`; `2%` **cannot be extrapolated directly** to 179 bad records without probabilistic sampling design and confidence bounds. `PSI 0.23` is a **distribution distance index**, not 23% corrupted records.

### 7.2. Reading the Ratios Accurately

\[
\mathrm{ClosedRecordGap}
=\frac{30}{9000}\times100
=\boxed{0.333\%},
\]

\[
\mathrm{CustomerIdNullRate}
=\frac{54}{8970}\times100
\approx\boxed{0.602\%},
\]

\[
\mathrm{AccuracyMismatchSampleRate}
=\frac6{300}\times100
=\boxed{2.00\%}.
\]

On `P10`, `30/1000 = 3%` is only an **apparent in-flight gap**, not a final missing rate; store `SOURCE_OPEN/UNKNOWN_FINAL_MISSING` and reconcile post-close. Whenever a required checker fails to run, report that group's metrics as **`NOT_EVALUATED`/`COVERAGE_GAP`** rather than `0%`.

### 7.3. Alert Candidates Do Not Equal Distinct Root Causes

The dataset produces **9 data-metric alert candidates** plus **1 readiness alert for `P10`** (under an immediate illustrative trigger). Those are **10 heterogeneous signals**, not automatically 10 independent incidents: one broken producer release might drive nulls and invalid amounts simultaneously, or an upstream lag might spark late events and false reference gaps. Correlation demands **evidence**—deployment IDs, timelines, lineage—rather than guessing from simultaneous spikes.

**Trigger note:** threshold checks produce **single-checkpoint breach candidates**. If real policy demands two consecutive windows, never claim 9 production pages fired from one run. The SQL walkthrough intentionally uses **immediate single-checkpoint triggers for the fixture**; production requires approved persistence and hysteresis.

## 8. Runbook Group `SOURCE_READINESS`: Unclosed Partitions, Missing Manifests, CDC Gaps

**Signals:** `SOURCE_PARTITION_NOT_CLOSED`, `EXPECTED_PARTITION_MISSING`, `CDC_GAP`, `REFERENCE_NOT_EXHAUSTIVE`, `WATERMARK_STALLED`. **Objective:** verify source scope and finality before computing final DQ ratios.

| Aspect | Guidance |
|---|---|
| **Required inputs** | Publisher/source manifest, expected partitions, close timestamp, watermark, retry status |
| **Quick check** | How many partitions expected/observed/`CLOSED`? Here `P10` stays `OPEN` past `10:10` at `10:20` |
| **Pitfall to avoid** | Branding `P10`'s 30-row gap as confirmed missing while source remains `OPEN` |
| **Primary owner** | Source platform / ingestion on-call; DQ owner tracks evidence |
| **Containment** | Keep `P10` in `PENDING`/`UNKNOWN`; withhold full-period final DQ certification |
| **Investigation** | Producer backlog, CDC offset lag, failed shards, throttling, checkpoints, network, manifest version |
| **Remediation** | Recover partition/stream, reconcile expected key set, verify close/watermark via publisher attestation |
| **Recheck** | Only post-close evaluate completeness, validity, and reference checks across `P10` |
| **Closure** | `P10` manifest `CLOSED`/`EXHAUSTIVE`; 1,000 expected keys reconciled, re-eval complete, consumer updated |

### 8.1. Step-by-Step Procedure

1. Pin exact `(source, tenant, partition, business_window, manifest_version)`; never let a source-wide `"all green"` mask `P10`.
2. Check whether the producer published **expected IDs/counts** vs an unverified estimate. `count=1000` still fails if duplicates mask dropped IDs.
3. Compare `source_published_at`, `partition_closed_at`, `watermark`, and `ingested_at`. Since `10:10` already passed at `10:20`, page the source owner for late closure.
4. Record **`P10`'s 30-row delta** as `"temporary gap"` and **`completeness_final = NOT_EVALUATED_SOURCE_OPEN`**.
5. For non-critical consumers, publish only **`P01–P09` closed scope** with explicit labels and denominators. If consumers demand **all 10 partitions**, enforce `HOLD` per contract.
6. Recover the stream/backfill, reconcile manifests using **key sets** and counts, and handle duplicates/retractions.
7. Once `P10` genuinely reaches `CLOSED`, re-evaluate on the pinned snapshot and publish a fresh generation—never presenting `P01–P09` rates as full-scope final.

**Never do:** inject 30 synthetic rows, flip `is_closed=true` manually in control tables, push back deadlines to silence alerts, or cite sink `COUNT(*)` as zero-loss proof while manifests stay open.

### 8.2. Child Source Readiness vs Reference Source Readiness

`CUSTOMER_REF_MISSING` occurring while **Customer MDM is not `CLOSED`** must transition to **`UNKNOWN_REFERENCE_NOT_READY`**. When the **payment source itself is unclosed**, denominators remain fluid. Both degrade confidence yet route to different owners and recovery paths.

## 9. Runbook Group `COMPLETENESS`: Missing Records and Missing Required Fields

**Signals:** `CLOSED_RECORD_GAP`, `REQUIRED_FIELD_NULL`, `MISSING_PARTITION`, `MISSING_EVENT_INTERVAL`, `NULL_SPIKE`. Separate **missing entire logical records** from **arrived records missing mandatory fields**.

### 9.1. Missing Records Across Closed Shards

Across `P01–P09`, **9,000 expected vs 8,970 observed** leaves a `30`-event gap. Procedure:

1. **Lock denominator:** verify authoritative manifests confirm `9,000` logical keys and `CLOSED` snapshots hold no pending writes.
2. **Compute key diff:** run `expected_keys EXCEPT observed_keys` or `NOT EXISTS` per tenant/partition/event ID—never rely on `COUNT(*)` differences alone.
3. **Rule out duplicate masking:** if 10 duplicates offset 10 dropped events, `COUNT(*)` hits `9,000` falsely. Distinct key sets catch both.
4. **Localize impact:** `P01` misses 5, `P02` 5, `P04` 10, `P06` 5, `P08` 5; prioritize ingestion shard/retry logs for those partitions.
5. **Containment:** hold full-scope releases if gaps distort revenue or reconciliation; label any partial subset as incomplete.
6. **Verify root cause:** never emitted upstream? transport drop? bad filter? sink write failure? broken partition index? accidental overwrite?
7. **Repair:** have producer/ingestion replay exact missing keys idempotently—never fabricate rows.
8. **Closure:** key-set diff = 0 (or approved exception), manifest/sink reconciled, downstream counts and side effects verified.

Conceptual SQL over expected key tables:

~~~sql
-- These tables represent CONCEPTUAL pipeline schemas,
-- not the TEMP metric fixture in the hands-on section.
SELECT e.tenant_id,e.partition_id,e.event_id
FROM expected_payment_keys AS e
WHERE e.business_date=DATE '2026-12-09'
  AND NOT EXISTS (
    SELECT 1
    FROM observed_payment_keys AS o
    WHERE o.tenant_id=e.tenant_id
      AND o.partition_id=e.partition_id
      AND o.event_id=e.event_id
      AND o.source_snapshot_id=e.source_snapshot_id
  );
~~~

To handle retractions and corrections cleanly, maintain versioned key sets rather than mistaking physical retries for distinct logical events.

### 9.2. Missing Required Fields on Present Records

Among 8,970 closed records, **54 lack `customer_id`**. Handling steps:

| Step | Question / Evidence |
|---|---|
| **Verify** | Is it `NULL`, empty, whitespace, missing JSON field, or a mapper regression? |
| **Scope** | Source version, tenant, channel, partition, producer release |
| **Rule** | Required across all statuses or solely `PAID`? |
| **Impact** | Should downstream referential checks turn `NOT_EVALUATED_DEPENDENCY` on those rows? |
| **Owner** | Can the producer supply true upstream values? |
| **Repair** | Emit correction matching exact source ID—never synthesize random customer IDs |
| **Recheck** | Completeness `PASS` + referential checks + downstream dependent rules |
| **Close** | All 54 events corrected/excepted + downstream reconciled |

The `54/8970 ≈ 0.602%` rate crosses `0.50%`, yet still evaluate **minimum denominators, 2-window persistence**, and critical subset impact. Place critical payment failures on immediate `HOLD`, while non-critical metadata feeds might continue `PROVISIONAL`.

### 9.3. When Must You Never "Fill Default Values"?

Imputing `customer_id='UNKNOWN'` makes fields non-blank without pointing to any real parent. Imputing `amount=0` turns missing data into understated revenue. Only impute under **explicit data contracts, documented algorithms, confidence tags, business approvals, and lineage**—never to silence alerts.

## 10. Runbook Group `VALIDITY`: Formatting, Parsing, and Domain Bounds

**Signals:** `INVALID_AMOUNT_TEXT`, `DATE_PARSE_ERROR`, `ENUM_UNRECOGNIZED`, `SCHEMA_TYPE_MISMATCH`, `UNICODE_LENGTH_INVALID`. The fixture reports **18 malformed amount strings** out of **8,970 closed records** (`0.201% > 0.15%`).

### 10.1. Triage Checklist

1. Compare **raw payloads** against schema versions and producer releases—never inspect post-cast or normalized fields alone.
2. Separate **`MISSING_FIELD`/`NULL`** from **`INVALID_TEXT`** and **`TYPE_OVERFLOW`**.
3. Verify locale, casing, Unicode/byte length, decimal separators, and timezone contracts.
4. Draw a redacted sample across the 18 keys to spot patterns without logging PII/secrets.
5. Distinguish **converter bugs** from **producer contract breaches**: e.g., parsing into 32-bit `int` when values need `long` points to platform converter fixes.
6. Separate **parsing failures** from **parsed values failing business bounds**.
7. Containment: quarantine unparsed rows durably rather than defaulting amounts to `0` or dates to `Instant.now()`.
8. Repair/re-evaluation: versioned producer correction or parser update backed by golden compatibility suites.
9. Closure: all 18 defects fixed or approved under exception, typed parsing clean, downstream business rules executed.

| Example | Category | Reason |
|---|---|---|
| `"12x00"` amount | Conversion validity | Fails integer text contract |
| `"9223372036854775808"` to `long` | Type range | Overflows signed 64-bit `long` |
| `"-200"` to `long` | Post-parse business rule | Parses cleanly; fails `PAID` amount > 0 |
| `"2026-02-30T09:00:00+07:00"` | Date-time conversion | Non-existent calendar date |
| `"2026-12-09T09:00:00"` missing offset | Representation | Must never guess local timezone |
| `"1,234"` when expecting canonical digits | Representation policy | Must never guess thousands vs decimal comma |

**Never do:** catch every `Exception` and return `INVALID_BUSINESS_DATA`; relax parsers silently to drive invalid counts down; or drop the 18 rejected rows from the raw denominator to report higher pass rates.

### 10.2. Routing to the True Owner

Breaking schema drift belongs to **producer + contract owners**. Library parser overflows belong to the **data platform**. Parsed amounts exceeding limits belong to **business rule owners**. Runbooks must support **re-routing after verification**, rather than blaming producers blindly.

### 10.3. Closing Only Under Full Contract Rules

Correcting `"12x00"` to `"12000"` means it merely **PARSED**—checks for `amount > 0`, currency/status consistency, Customer MDM lookup, uniqueness, and effective timestamps must still execute. **"Parses cleanly" does not mean "safe to publish."**

## 11. Runbook Group `ACCURACY`: Divergence From Authoritative Sources

**Signals:** `AMOUNT_MISMATCH_VS_LEDGER`, `CUSTOMER_IDENTITY_CONFLICT`, `SOURCE_OF_TRUTH_DISAGREEMENT`, `REFERENCE_QUALITY_DEGRADED`. This group poses high **false-certainty** risk when operators assume any `"master"` table is automatically authoritative.

In the fixture, **300 sampled logical payments** matched against an assumed authoritative settlement ledger yield **6 mismatches** (**2% sample**) above a **1% sample** threshold. Never extrapolate 2% across all 8,970 events as a proven exact population rate.

### 11.1. Verify the "Authoritative Truth" First

- Who owns the ledger? Does it store **settled amounts** or **authorized amounts**, matching the event's semantics?
- Do the reference snapshot and `as_of` share exact transaction cutoffs with payment events?
- Could refunds, fees, taxes, currency/FX rounding legitimately explain differences?
- Did joins match `(tenant, payment_id, business_version)` cleanly rather than approximate dates/amounts?
- Was the 300-row sample simple random, stratified, or oversampled on high-risk amounts (introducing selection bias)?
- Could the reference itself lag behind recent corrections, or could **both** sides contain errors?

### 11.2. Standard Procedure

1. **Check authority confidence:** confirm ledger authority and reproduce the 6 mismatches.
2. **Slice variances:** group by tenant, channel, amount band, merchant, and data version; check major vs minor currency units (`VND`).
3. **Assess impact:** do discrepancies hit financial statements, settlements, or customer balances? If yes, pull critical gates and notify Finance.
4. **Compare raw evidence:** signed source events, settlement records, adjustments/reversals, and correction lineage.
5. **Fix the verified faulty side only**—never force accurate events to match a stale/broken reference.
6. **Re-evaluate:** reconcile per-payment IDs, exact balances, and downstream totals.
7. **Publish transparently:** report sample scope and statistical uncertainty; move to full-population checks or formal inference if full estimates are mandatory.

**Never do:** multiply `6/300 = 2%` by `8,970` and report **"exactly 179 wrong records."** Population estimation demands inclusion probabilities and CIs, and even estimates never substitute for record-level proof.

### 11.3. Pattern for Detecting Mismatches Post-Normalization

~~~sql
-- Illustrative schema only, not the TEMP metrics fixture.
SELECT
    e.tenant_id,e.payment_id,
    e.amount_vnd AS source_amount_vnd,
    l.settled_amount_vnd,
    l.ledger_snapshot_id
FROM payment_events_verified AS e
JOIN settlement_ledger_verified AS l
  ON l.tenant_id=e.tenant_id
 AND l.payment_id=e.payment_id
 AND l.transaction_version=e.transaction_version
WHERE e.currency='VND'
  AND l.currency='VND'
  AND e.amount_vnd IS DISTINCT
      FROM l.settled_amount_vnd;
~~~

Confirm both columns share **identical business semantics** before comparing. While `IS DISTINCT FROM` handles `NULL`s, missing values on either side require separate **`missing` classification** rather than mislabeling unparsed values as accuracy mismatches.

## 12. Runbook Group `CONSISTENCY`: Conflicting Fields, Systems, or States

**Signals:** `STATUS_CONFLICT`, `AMOUNT_CURRENCY_INCONSISTENT`, `ORDER_PAYMENT_STATE_MISMATCH`, `EVENT_SEQUENCE_VIOLATION`. Fixture reports **12/8,970 closed records** with status conflicts (`0.134% > 0.10%`).

### 12.1. Explicit Logical Constraints

Seeing `status=PAID` in source A alongside `order_state=CANCELLED` in source B has multiple plausible causes:

- System B processed a post-payment refund and the two `as_of` timestamps differ.
- Event A arrived delayed after B transitioned validly.
- Producer mis-mapped state codes.
- Both systems define `PAID` vs `SETTLED` differently.
- Cross-tenant or cross-version key collision joined unrelated entities.

Never assume "system B is wrong" simply because it is the comparator; enforce explicit contracts for **allowed state transitions**, business timestamps, and event ordering.

### 12.2. Verification-Driven Triage

1. Pin order/payment ID, tenant, source versions, event-time vs processing-time, and system of record.
2. Confirm both sides describe the **exact same business entity and milestone**.
3. Check cross-field invariants: `PAID ⇒ amount > 0`, `REFUNDED ⇒ refund_authorization_exists`, valid sequence order.
4. Check whether **bad join keys** or **out-of-order arrivals** caused false conflicts.
5. Inspect full state-transition event histories instead of current snapshots alone.
6. Contain risky transitions downstream whenever double-execution harm threatens.
7. Route fixes to the verified causal owner after inspecting event lineage.
8. Re-evaluate against compatible as-of snapshots confirming zero remaining conflicts or regressions.
9. Closure requires proving **state-machine consistency**, not merely forcing two text columns to match.

### 12.3. State Invariant Query Sketch

~~~sql
SELECT tenant_id,payment_id,status,amount_vnd
FROM payment_events_typed
WHERE (status='PAID' AND amount_vnd<=0)
   OR (status='REFUNDED'
       AND refund_authorization_id IS NULL);
~~~

Schema is illustrative. If `amount` failed parsing upstream, evaluate this rule as **`NOT_EVALUATED_DEPENDENCY`** rather than evaluating `amount <= 0` to false and returning `PASS`. Post-close state corrections require versioned restatements.

## 13. Runbook Group `UNIQUENESS`: Duplicate Deliveries, Duplicate Keys, Payload Conflicts

**Signals:** `DUPLICATE_EVENT_KEY`, `CONFLICTING_DUPLICATE`, `NON_IDEMPOTENT_REPLAY`. Fixture detects **9 affected events** via logical-key uniqueness in the closed cohort (`0.100% > 0%` strict threshold).

### 13.1. Four Cases That Must Stay Distinct

| Case | Characteristics | Action |
|---|---|---|
| **Delivery duplicate** | Same logical key, same version/payload hash, at-least-once transport | Deduplicate with audit; never double-count revenue |
| **Logical duplicate** | Two raw records share business key with differing metadata/versions | Check authority and canonicalization |
| **Conflicting duplicate** | Identical key/version carrying conflicting payload | Hold, investigate producer, retain both raw proofs |
| **Intentional correction** | Same entity with new **approved version** | Supersede by event-time/version rather than flagging duplicate if contract permits |

`9/8970` measures **affected logical events**, not automatically "9 extra raw deliveries"; count attempt multiplicity and conflict groups separately to quantify true excess load.

### 13.2. Runbook to Prevent Double Side Effects

1. Determine the canonical **dedup key**: `(tenant_id, source_system, payment_id, source_event_version)` or equivalent business transaction ID.
2. Compare payload hashes/canonical fields, producer event IDs, ingest retry IDs, and timestamps.
3. Prior to replay, inspect downstream **idempotency keys and settlement effects**; place transactions on `HOLD` whenever double-charge risk remains uncertain.
4. For byte-identical retries, retain one canonical logical event per contract, tagging physical retries without deleting raw receipts.
5. For payload conflicts, escalate to producer/business owners—never pick "latest wins" absent formal supersession rules.
6. Verify unique constraints, upsert keys, concurrency controls, and checkpoint restores on target sinks.
7. Fix upstream versioning or idempotency keys, logging change IDs and replay plans.
8. Reconcile affected payment IDs, settlement ledgers, audit trails, and consumer `ACK`s.
9. Closure requires proving uniqueness invariants and zero downstream double-count/double-charge exposure.

Finding duplicate logical keys on a conceptual schema:

~~~sql
SELECT
  tenant_id,source_system,payment_id,
  COUNT(*) AS delivery_rows,
  COUNT(DISTINCT payload_hash) AS payload_variants
FROM payment_raw_deliveries
WHERE business_date=DATE '2026-12-09'
GROUP BY tenant_id,source_system,payment_id
HAVING COUNT(*)>1;
~~~

**Warning:** When `payload_hash` can be `NULL`, `COUNT(DISTINCT payload_hash)` ignores nulls, demanding completeness checks and canonical hashing beforehand; never trust incomplete hashes to infer identical payloads. Nor does grouping alone distinguish transport retries from versioned corrections.

### 13.3. Never Let Deduplication Erase Distinct Transactions

If two genuine payments share similar amounts, customers, and close timestamps while carrying **distinct `payment_id`s**, never merge them just because "they look alike." Fuzzy deduplication risks false-positive data loss and demands strong multi-signal evidence, tuned thresholds, and human review—never treat exact-key idempotency and heuristic matching as the same thing.

## 14. Runbook Group `TIMELINESS`: Late Data, Stale Snapshots, and Event Time

**Signals:** `LATE_AFTER_SLA`, `PARTITION_COMPLETION_LATE`, `WATERMARK_STALL`, `STALE_REFERENCE`, `EVENT_TIME_FUTURE_SKEW`. Fixture shows **45/8,970 closed events** breaching ingestion latency SLA relative to `event_at` (`0.502% > 0.40%`).

**Do not confuse:** `LATE_AFTER_SLA` across **45 arrived events** differs from `P10`'s `SOURCE_PARTITION_NOT_CLOSED`. The former arrived late yet was observed; the latter lacks proof that the full partition was ever emitted.

### 14.1. Timestamps to Capture

| Timestamp | Purpose | Common Pitfall |
|---|---|---|
| `event_at` | Business occurrence time | Treating it as ingest time |
| `produced_at` | Producer message emit time | Confusing with business event time |
| `ingested_at` | Pipeline ingress time | Ignoring network/queue latency |
| `processed_at` | Validator execution time | Mistaking compute time for source time |
| `source_closed_at` | Publisher snapshot finalization time | Ignoring `OPEN` source windows |
| `watermark` | Event-time cutoff under lateness rules | Assuming zero late events can ever follow |
| `published_at` | When DQ results reach consumers | Equating with ingestion SLA |
| `correction_recorded_at` | When upstream corrections arrive | Overwriting original `event_at` |

An SLA like `ingested_at - event_at <= 10 minutes` holds meaning only when clocks are synchronized and negative skew handled cleanly. Offline mobile events syncing hours after `event_at` follow a completely different contract. Never substitute `processed_at - event_at` for ingestion latency if internal queues stall.

### 14.2. Triage and Remediation

1. Verify timestamp parsing and clock synchronization; unparseable dates route to `VALIDITY`.
2. Slice latency by **source/tenant/partition/cohort**, isolating network lag, producer buffering, CDC lag, backlog, and clock skew.
3. Distinguish **late-arrived events**, **unarrived events**, **unclosed sources**, and **post-close late corrections**.
4. Verify allowed lateness watermarks, idle partitions, and grace periods against contracts.
5. Containment: restrict critical real-time decisions from reading stale snapshots; non-critical batch consumers may mark `PROVISIONAL` with age/coverage labels.
6. Repair: drain backlogs, scale capacity safely, or fix producer/ordering bugs once proven.
7. Reconcile: backfill exact target windows and publish versioned restatements whenever late arrivals shift published metrics.
8. Closure: event-time/ingest-time SLAs met with consumer `ACK`s across affected windows.

PostgreSQL pattern on a conceptual table:

~~~sql
SELECT
    tenant_id,partition_id,
    COUNT(*) FILTER (
      WHERE ingested_at-event_at > INTERVAL '10 minutes'
    ) AS late_event_n,
    COUNT(*) AS observed_event_n
FROM payment_event_times
WHERE source_snapshot_status='CLOSED'
GROUP BY tenant_id,partition_id;
~~~

This measures **ingest delay across valid timestamps** only; verify clock skew, retry dedup, snapshot cutoffs, timezones, and eligibility before lifting straight into production SLOs.

### 14.3. Never Mutate Event Times to Beautify SLIs

Setting `event_at = ingested_at` drives latency artificially to zero while breaking business timing, window attribution, and audits. If raw clocks truly broke, sources issue documented corrections; when valid events simply arrive late, apply **late-event policy** while preserving original timestamps.

## 15. Runbook Group `REFERENTIAL`: Orphans, Inactive Parents, and Source of Truth

**Signals:** `CUSTOMER_REF_MISSING`, `PARENT_NOT_EFFECTIVE`, `PARENT_INACTIVE`, `AMBIGUOUS_PARENT`, `REFERENCE_NOT_READY`. Fixture detects **27/8,970 events** carrying non-blank keys failing authoritative Customer lookup (`0.301% > 0.20%`), **assuming MDM is `CLOSED` and checks finished**.

### 15.1. Not Every Unmatched Lookup Is an Orphan

| Case | Classification | Action |
|---|---|---|
| Child `customer_id` is `NULL`/blank | `COMPLETENESS` | Producer supplies key |
| Child key non-blank, missing in `CLOSED` MDM | `REFERENTIAL` / `ORPHAN` | Verify source mapping or MDM identity |
| Parent exists only under another tenant | Wrong namespace / orphan in scope | Keep tenant boundary; never cross-join |
| Parent existed yet expired by business date | `TEMPORAL_REFERENCE` | MDM valid-time steward |
| Parent exists yet `INACTIVE` while rule requires `ACTIVE` | `PARENT_INACTIVE` | Business status policy owner |
| Two overlapping `ACTIVE` SCD2 parent rows | `AMBIGUOUS_REFERENCE` | Steward resolves conflict; never `LIMIT 1` |
| MDM shard unclosed or unavailable | `UNKNOWN_REFERENCE` | Wait for reference; never fake orphan |
| Lookup timed out | `CHECK_EXECUTION`/`TIMEOUT` | Runner/DBA; never `DATA_FAIL` |

### 15.2. Operational Procedure

1. Pin `(tenant, customer_id, identity_namespace, as_of_business_date, reference_snapshot)`.
2. Verify non-blank format on child keys so missing child IDs never double as orphan parents.
3. Verify MDM authority, scope, `CLOSED`/`EXHAUSTIVE` state, and health; otherwise record `UNKNOWN` and escalate reference availability.
4. Run tenant/namespace-scoped `NOT EXISTS` to isolate physical orphans; run temporal checks and parent multiplicity counts (`>1`) to catch expired, inactive, and ambiguous parents.
5. Check whether affected payments feed critical billing/identity paths and apply `HOLD` where warranted.
6. Trace source mappings and MDM lineage; never conjure `"ghost"` parents or drop tenant filters to force matches.
7. Update child keys or MDM history strictly via approved versioned corrections.
8. Re-evaluate over as-of-aligned source and reference snapshots, reconciling IDs downstream.
9. Closure requires proving **exactly one eligible parent** (or formal exception), rather than `"lookup returned a row"` while hiding SCD2 duplicates.

### 15.3. `NOT EXISTS` Query Pattern

~~~sql
SELECT
    p.tenant_id,p.payment_id,p.customer_id
FROM payment_events_typed AS p
WHERE p.customer_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM customer_mdm_snapshot AS c
    WHERE c.snapshot_id=p.reference_snapshot_id
      AND c.tenant_id=p.tenant_id
      AND c.customer_id=p.customer_id
      AND c.valid_from<=p.business_date
      AND (
        c.valid_to IS NULL
        OR p.business_date<c.valid_to
      )
      AND c.customer_status='ACTIVE'
  );
~~~

**Note:** this surfaces keys having **zero `ACTIVE` parent as of `business_date`**, not strictly zero physical rows overall. Run only after passing the reference-readiness gate; pair with `COUNT(eligible parents) > 1` checks since ambiguous SCD2 parents satisfy `EXISTS` and escape this query.

### 15.4. Proper Closure Verification

If 27 orphan findings drop to 0 because an **MDM outage** caused lookups to skip, that is **not recovery**. Close only after verifying MDM is `CLOSED`/healthy, checks completed cleanly, affected IDs re-ran, defective parents/mappings were repaired or excepted, and downstream systems reconciled.

## 16. Runbook Group `DISTRIBUTION/DRIFT`: Distribution Shifts Are Not Automatically Row Errors

**Signals:** `AMOUNT_DISTRIBUTION_PSI`, `NULL_SPIKE`, `HIGH_CARDINALITY_SHIFT`, `QUANTILE_SHIFT`, `SEASONAL_BASELINE_BREAK`. Fixture reports `PSI = 0.23 > 0.20`.

### 16.1. Verify Baselines Before Blaming Records

- Does the baseline match **exact tenant/source, business calendar, seasonality, and eligibility**?
- Did currency units, FX mix, customer segments, schemas, or amount scaling change?
- Is partial **`OPEN` `P10` data** skewing the current snapshot via incomplete cohorts?
- Are bin sample sizes adequate, with versioned bin edges, smoothing, and zero-count policies?
- Could telemetry/instrumentation changes mimic drift?
- Remember: PSI captures **distributional shift**, never proving individual records broke rules.

### 16.2. Formula and Scope Bounds

PSI is commonly defined as:

\[
\mathrm{PSI}=
\sum_i
(p_i-q_i)\ln\left(\frac{p_i}{q_i}\right),
\]

where \(p_i, q_i\) represent bin shares in two distributions (symmetric under reversing both terms simultaneously). Calculation requires strictly positive probabilities (or a versioned **zero-bin smoothing rule**) and identical bin boundaries. `PSI = 0.23` never means `"23% corrupted records"`; urgency depends on downstream model/analytics sensitivity and baseline quality.

### 16.3. SOP Steps

1. Confirm current source and baseline cover identical `CLOSED` scopes—never diagnose full drift from incomplete `P10`.
2. Inspect bin edges, normalization, sample counts, cohort filters, and baseline provenance.
3. Compare quantiles, histograms, null/zero shares, and currency mixes across tenants/channels.
4. Correlate against known launches, marketing campaigns, and seasonal calendars to distinguish **legitimate business shifts** from mapping bugs.
5. Protect sensitive downstream models/analytics with warnings or owner-approved gating—never quarantine every payment record blindly.
6. Fix upstream bugs if pipeline defects caused the shift; if real business change occurred, **approve a versioned baseline refresh**.
7. Re-profile on the right snapshot verifying model/metric behavior.
8. Close once cause and impact are clear, baseline/rule versions saved, and material risks mitigated.

**Never do:** raise PSI caps or hot-swap baselines right as alerts fire just to turn them green. Baseline updates require versioning, effective windows, comparability notes, and owner approvals.

## 17. Runbook Group `CHECK_EXECUTION`: Timeouts, Coverage Gaps, Resource Guards

Infra execution failures can be just as dangerous as corrupt data because an **unverified feed** may still flow downstream unchecked. Signals: `RULE_TIMEOUT`, `RESOURCE_EXHAUSTED`, `RULE_NOT_EVALUATED`, `CHECKER_CRASH`, `INSUFFICIENT_RULE_COVERAGE`, `UNKNOWN_RESULT`.

### 17.1. Ordered Diagnostic Steps

1. Pull the **planned key set** `(run, partition, rule, policy, snapshot)` from manifests/catalogs.
2. Tally attempted, completed, timed-out, cancelled, unrun, and unknown **deduplicated per key** (never inflating attempts).
3. Identify critical checks gating downstream releases.
4. Check queue wait times, connection pools, DB execution time, lock contention, temp spill, reference uptime, GC pauses, and networks.
5. Never mark failed checks as data `FAIL`—record **`UNKNOWN`** or `NOT_EVALUATED_DEPENDENCY`.
6. Containment: `HOLD` critical releases (or `PROVISIONAL` on permitted partial scopes) while preventing retry storms.
7. Recovery: bounded retries respecting **original hard deadlines**, ensuring query cancellation/cleanup before rerunning; tune resources/caps only after DBA/capacity review.
8. Re-evaluation: run missing keys against pinned source/reference snapshots under a fresh generation.
9. Closure: **planned coverage met**, terminal verdicts complete, zero lingering orphan DB queries, downstream notified.

### 17.2. Count Trap Example

Suppose `100` planned checks result in `80` completed (`70 PASS, 10 FAIL`), `15 TIMEOUT`, and `5 SKIPPED` on dependencies:

\[
\mathrm{Coverage}=80/100=80\%,
\quad
\mathrm{PASS\ among\ completed}=70/80=87.5\%.
\]

**Never state `"87.5% of all data passed."`** Across planned checks only **`70/100` are known `PASS`**, leaving 20 unproven. Even one critical rule hitting `TIMEOUT` can demand `HOLD` despite a high pass rate among completed rules.

### 17.3. Never Turn Missing Results Into Zero Metrics

If `invalid_amount_rate` times out, never emit `value=0` as healthy. Emit `status=UNKNOWN` with `reason=CHECK_TIMEOUT`, routing the **checker failure** to platform ops and keeping the release gate informed. Equally never flip `TIMEOUT` to `INVALID_AMOUNT`—that fabricates unverified defects.

## 18. Runbook Group `PUBLICATION`: Stale Reports, Version Mismatch, Missing Consumer ACKs

Signals: `STALE_DQ_REPORT`, `PUBLISHED_WITH_UNVERIFIED_CRITICAL_RULE`, `VERSION_MISMATCH`, `RESTATEMENT_PENDING`, `CONSUMER_ACK_MISSING`.

### 18.1. Publication Verification Checks

- Do `source_snapshot_id` and manifests match the intended reporting period?
- Does `reference_snapshot_id` align with the valid-time/business window?
- Was `rule_policy_version` effective at evaluation time?
- Which `evaluation_generation` feeds the active dashboard?
- Did all critical rules complete, and are `HOLD`/`PROVISIONAL` labels properly rendered?
- Did the outbox/publication transaction commit atomically, or did `"PUBLISHED"` flip prior to delivery?
- Did consumers `ACK` exact `publication_id`s idempotently?
- Whenever prior figures change, were restatement and impact notifications delivered?

### 18.2. Action Playbook

1. Halt `FINAL` publication if mandatory evidence is missing or stale snapshots masquerade as current.
2. Audit every consumer/downstream feed that already consumed the stale/unverified report.
3. Roll forward or retract via **publication versions**—never mutate historical table rows untracked.
4. Publish idempotent outbox messages, awaiting consumer `ACK`s or logging pending state explicitly.
5. Reconcile business actions taken on bad releases, triggering authorized compensations if required.
6. Close once corrected versions are consumed, dashboards clearly mark superseded versions, and full audit trails persist.

**Never treat `"email sent"` as `"consumer reconciled"`**—explicit `ACK` or verified ingestion receipts are mandatory. Alerts stay `OPEN` until required consumers receive corrected notifications per contract.

## 19. Decision Matrix: Which Group Demands HOLD, PROVISIONAL, or Observation?

| Group | Evidence Ready? | Critical Risk | Illustrative Gate | Notes |
|---|---|---|---|---|
| `SOURCE_READINESS` `P10` `OPEN` | **No** | Full-run report requires `P10` | **`HOLD`** full scope | May `PROVISIONAL` closed `P01–P09` |
| `COMPLETENESS` closed gap 30 | Yes | Ledger requires full events | `HOLD` / repair | Missing-key proof needs manifest |
| `COMPLETENESS` field null 54 | Yes | Customer required prior to pay | Quarantine affected keys | No auto-imputation |
| `VALIDITY` invalid amount 18 | Yes (parse layer) | Amount is critical | Quarantine affected keys | Dependent checks unrun |
| `ACCURACY` sample mismatch 6/300 | Sample evidence | Financial accuracy | Review / `HOLD` affected | Never extrapolate exact full count |
| `CONSISTENCY` status conflict 12 | Yes if as-of matches | Side-effect hazard | `HOLD` affected transitions | Verify event sequence |
| `UNIQUENESS` duplicate 9 | Yes if keys valid | Double-charge hazard | `HOLD` affected / assess | Check idempotency ledger |
| `TIMELINESS` late 45 | Yes (event timestamps) | Consumer-dependent | `Provisional` / backfill | Late does not imply wrong amount |
| `REFERENTIAL` missing 27 | Yes if MDM `CLOSED` | Identity critical | Quarantine affected | Never invent ghost parents |
| `DRIFT` `PSI=0.23` | Baseline/closed scope complete | Model/report sensitivity | Review / model gate | Never auto-mark row `DATA_FAIL` |
| `CHECK_EXECUTION` timeout | **No** | Required rule missing | `HOLD` / `UNKNOWN` | Never flip to `DATA_FAIL` |
| `PUBLICATION` stale | Publication evidence | Consumers already read | Stop / restate | Requires consumer `ACK` |

This is a **directional decision matrix**, not a universal prescription. Whenever two incidents coincide (e.g., `P10 OPEN` plus an MDM outage), enforce the **stricter gate policy** for consumers relying on both while tracking two separate causes and owners.

### 19.1. Stop Conditions During Remediation

Pause execution for explicit approval whenever actions risk:

- Double charges, erroneous refunds, or irreversible ledger mutations.
- Deleting/modifying raw evidence or breaking audit lineage.
- Disrupting in-flight user transactions via unreviewed quarantines/replays.
- Masking financial/regulatory issues through rule threshold/baseline edits.
- Accessing PII or secrets beyond role permissions.
- Killing active transactions/workers belonging to another business system.
- Lacking authoritative source/reference proof for proposed edits.

**Escalate upward when lacking permissions** instead of bypassing controls. Every runbook defines escalation paths when primary owners are unreachable, alongside clean shift handover rules.

## 20. Preventing Alert Storms: Deduplication, Grouping, Persistence, and Hysteresis

A source outage lasting one hour must never open 60 identical tickets when checks poll every minute. Conversely, folding every tenant's `COMPLETENESS` failures into one bucket obscures owners and scopes. Design **alert identity** and **incident lifecycle** before adding more rules.

### 20.1. Separating Five Keys

| Key | Definition | Example |
|---|---|---|
| **Metric sample key** | `(asset, metric, tenant, window, snapshot, checkpoint)` | One evaluation of null rate |
| **Alert occurrence key** | `(rule, scope, policy, evaluation_generation)` | One candidate breach at `T1` `10:20` |
| **Incident correlation key** | `(root alert family, asset, scope, impact window, policy)` | One continuous `P10 OPEN` incident |
| **Finding key** | `(entity key, rule, source version, policy)` | One payment lacking ID |
| **Notification key** | `(incident, recipient, delivery generation)` | One notification persisted in outbox |

**Metric sample keys** and **incident keys** sit at different grains: 20 samples can map to one incident. **Distinct generation keys** apply after source corrections/re-evaluations so old findings stay preserved without vanishing.

### 20.2. Hysteresis to Prevent Flapping

Suppose null rate alerts trigger **`> 0.50%`**, yet the rate fluctuates `0.49%–0.51%` minute to minute without wanting `OPEN`/`CLOSED` flapping.

Configure:

- **Open threshold:** rate **`> 0.50%`** across **2 consecutive complete windows**.
- **Close threshold:** rate **`< 0.30%`** across **3 consecutive complete windows**, with zero open critical findings per close policy.
- **Cooldown:** stop paging an already `ACK`ed incident every minute if impact stays flat; keep incrementing occurrences.
- **Reopen:** if fresh violations recur on the same key post-`RESOLVED`, open a new incident generation linked to the prior issue.
- **Escalation:** bypass persistence delays immediately whenever critical consumer harm emerges.

**This is illustrative, not universal across critical rules.** Financial **`DUPLICATE_EVENT_KEY > 0`** with conflicting side effects triggers containment immediately—never wait two polling windows when losses become irreversible.

### 20.3. Hysteresis Must Never Shield Critical Records

`CUSTOMER_ID_NULL` on dashboards may use multi-window persistence against noise, yet **a live payment about to disburse money with `customerId = NULL`** still hits immediate per-record validation/quarantine at the business gate. **Monitoring alerts** and **synchronous critical validators** are separate mechanisms; never delay gates behind alert smoothing.

### 20.4. Evidence-Based Correlation Over Coincidental Timestamps

Suppose after producer release `X`:

- `CUSTOMER_ID_NULL` spikes;
- `INVALID_AMOUNT_TEXT` spikes;
- `STATUS_CONFLICT` spikes.

One broken schema mapper could underlie all three, yet **verify deployment IDs, producer versions, shared affected cohorts, raw payload samples, and `first_seen` timestamps** first. Once proven, group into **one parent incident** for release `X` linking three **child alerts/findings**, retaining distinct metrics and repair owners without summing nulls + syntax errors + conflicts into one bogus affected-event count.

### 20.5. Rate Alerts Can False-Trigger on Small Denominators

In a cohort of 4 events, 1 `NULL` yields `25%` (`> 0.50%`) without signifying systemic drift. Never blindly drop small-cohort alerts either: combine **absolute thresholds + minimum sample sizes + risk tiers**. Critical defects still hold immediately regardless of size, while diagnostic trends transition to `INSUFFICIENT_SAMPLE` until volume accrues.

## 21. Rapid Coordinator Checklist Before Handling Any Alert

Even with group-specific SOPs, on-call responders need eight answers within the first minutes:

1. **What actual metric over which population?** Numerator, denominator, `as_of`, source/reference snapshot.
2. **Is it proven data `FAIL`, data `UNKNOWN`, or a checker failure?** Never lump all three under `ERROR`.
3. **Are sources `CLOSED` and checkers complete?** Otherwise verify completeness of evidence first.
4. **Who is exposed right now?** Business gates, external feeds, regulatory reports, payment side effects.
5. **Does an incident with the same correlation key already exist?** Deduplicate/attach instead of spamming.
6. **Who actually holds modification authority?** Producer, MDM steward, platform, DBA, finance, security.
7. **Which data/side effects need containment first?** `HOLD`, quarantine, stop publish, rate-limit, freeze snapshot.
8. **What closes this safely?** Re-evaluation under aligned policy/snapshot, reconciliation, and consumer `ACK`.

### 21.1. Shift Handover Essentials

Every handover records at minimum:

~~~text
incident_id, severity, primary_group, current_owner
asset, tenant/partition/business_window, rule/version
first_seen, last_seen, last_action_at, next_update_due
numerator, denominator, coverage, source_ready
known_failing_keys_ref, unknown_count, suspected_cause
confirmed_cause_and_evidence, containment_state
pending_approval, replay/correction_plan
downstream_impacts, consumer_ACKs, residual_risk
next_action_and_owner, escalation_deadline, runbook_version
~~~

If the incoming shift sees only `"DQ red"`, they risk replaying data mid-correction, paging the wrong team, or closing prematurely. Structured handovers belong in the runbook, not ad-hoc chat notes.

### 21.2. Status Update Cadence While Root Cause Is Unclear

Schedule updates by severity (e.g., frequent `P1` updates per policy). Every initial update separates:

- **Confirmed facts:** "`P10` remains `OPEN` past `10:10` deadline; `970/1,000` keys observed."
- **Indeterminate items:** "30-key difference not classified final missing until source closes."
- **Containment applied:** "Full-scope `FINAL` publication held."
- **Under investigation:** "Producer offsets, CDC lag, manifest close status."
- **Next step:** "Await source owner confirmation, then re-evaluate post-close."

Never promise repair ETAs or fake exact numbers without proof. Honest status updates stop stakeholders from making decisions on unverified guesses.

## 22. Hands-On SQL Design: Normalizing Metrics and Generating Alert Candidates

Execute the PostgreSQL blocks below sequentially inside **one session**. They create **`TEMP` tables** with fixed timestamps to exercise alert mechanics without touching live pipelines or production tables. The goal is verifying `9 closed / 1 open`, `30 confirmed closed gap`, `9 metric breaches`, `1 readiness breach`, and idempotent incident deduplication.

### 22.1. 10-Partition Manifest Table

~~~sql
CREATE TEMP TABLE dq_ops_partitions (
    asset TEXT NOT NULL,
    business_date DATE NOT NULL,
    partition_id TEXT NOT NULL,
    expected_logical_events INTEGER NOT NULL
        CHECK (expected_logical_events>=0),
    observed_logical_events INTEGER NOT NULL
        CHECK (observed_logical_events>=0),
    source_state TEXT NOT NULL
        CHECK (source_state IN ('CLOSED','OPEN')),
    source_close_deadline TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (asset,business_date,partition_id)
);

INSERT INTO dq_ops_partitions (
    asset,business_date,partition_id,
    expected_logical_events,observed_logical_events,
    source_state,source_close_deadline
) VALUES
('PAYMENT_EVENTS','2026-12-09','P01',1000, 995,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P02',1000, 995,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P03',1000,1000,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P04',1000, 990,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P05',1000,1000,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P06',1000, 995,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P07',1000,1000,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P08',1000, 995,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P09',1000,1000,'CLOSED','2026-12-10 10:10:00+07'),
('PAYMENT_EVENTS','2026-12-09','P10',1000, 970,'OPEN',  '2026-12-10 10:10:00+07');
~~~

In production, `expected_logical_events` comes from authoritative publisher manifests; hardcoded integers never verify exact **key sets**. Here `observed_logical_events` represents deduplicated logical events, not raw Kafka delivery counts.

### 22.2. Reconciling `CLOSED` vs `OPEN`

~~~sql
SELECT
    COUNT(*) AS partition_count,
    COUNT(*) FILTER (
      WHERE source_state='CLOSED'
    ) AS closed_partitions,
    COUNT(*) FILTER (
      WHERE source_state='OPEN'
    ) AS open_partitions,
    SUM(expected_logical_events) AS expected_all,
    SUM(observed_logical_events) AS observed_all,
    SUM(expected_logical_events) FILTER (
      WHERE source_state='CLOSED'
    ) AS expected_closed,
    SUM(observed_logical_events) FILTER (
      WHERE source_state='CLOSED'
    ) AS observed_closed,
    SUM(expected_logical_events-observed_logical_events)
      FILTER (WHERE source_state='CLOSED')
      AS confirmed_closed_count_gap
FROM dq_ops_partitions;
~~~

Expected:

~~~text
partition_count=10
closed_partitions=9
open_partitions=1
expected_all=10000
observed_all=9940
expected_closed=9000
observed_closed=8970
confirmed_closed_count_gap=30
~~~

**Important boundary:** `expected - observed` is a **confirmed count gap** strictly when authoritative manifests attest `CLOSED`/`EXHAUSTIVE` and `observed` is deduplicated. When duplicates offset missing rows, only **key-set comparison** exposes the missing keys.

### 22.3. Pre-Computed Rule Engine Metrics Table

The SQL below models an **alert evaluator reading pre-computed metric outcomes**, rather than scanning 8,970 synthetic raw rows (which are omitted from the fixture). Each row stores a `COMPLETED` coverage metric paired with a versioned threshold.

~~~sql
CREATE TEMP TABLE dq_ops_metric_results (
    metric_id TEXT PRIMARY KEY,
    primary_group TEXT NOT NULL,
    metric_unit TEXT NOT NULL
       CHECK (metric_unit IN ('RATE','PSI')),
    numerator INTEGER,
    denominator INTEGER,
    observed_value NUMERIC(12,6),
    threshold_value NUMERIC(12,6) NOT NULL,
    evaluation_status TEXT NOT NULL
       CHECK (evaluation_status IN (
           'COMPLETED','UNKNOWN','NOT_EVALUATED'
       )),
    source_scope TEXT NOT NULL,
    source_snapshot TEXT NOT NULL,
    rule_policy_version TEXT NOT NULL,
    CHECK (
      (metric_unit='RATE'
        AND numerator IS NOT NULL
        AND denominator IS NOT NULL
        AND denominator>0
        AND observed_value IS NULL)
      OR
      (metric_unit='PSI'
        AND numerator IS NULL
        AND denominator IS NULL
        AND observed_value IS NOT NULL)
    )
);
~~~

This table omits `business_gate` and `root_cause` intentionally—those require impact assessment and triage rather than coming directly from `threshold`.

### 22.4. Loading Closed-Cohort and Sample Accuracy Metrics

~~~sql
INSERT INTO dq_ops_metric_results (
    metric_id,primary_group,metric_unit,
    numerator,denominator,observed_value,
    threshold_value,evaluation_status,
    source_scope,source_snapshot,rule_policy_version
)
WITH closed AS (
    SELECT
      SUM(expected_logical_events) AS expected_n,
      SUM(observed_logical_events) AS observed_n
    FROM dq_ops_partitions
    WHERE source_state='CLOSED'
)
SELECT
    'CLOSED_RECORD_GAP','COMPLETENESS','RATE',
    (expected_n-observed_n)::INTEGER,
    expected_n::INTEGER,
    NULL,0.002000,'COMPLETED',
    'CLOSED_P01_P09','PAY-20261209-CLOSE',
    'DQ-OPS-V1'
FROM closed;

INSERT INTO dq_ops_metric_results (
    metric_id,primary_group,metric_unit,
    numerator,denominator,observed_value,
    threshold_value,evaluation_status,
    source_scope,source_snapshot,rule_policy_version
)
VALUES
('CUSTOMER_ID_NULL','COMPLETENESS','RATE',
 54,8970,NULL,0.005000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('INVALID_AMOUNT_TEXT','VALIDITY','RATE',
 18,8970,NULL,0.001500,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('CUSTOMER_REF_MISSING','REFERENTIAL','RATE',
 27,8970,NULL,0.002000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('DUPLICATE_EVENT_KEY','UNIQUENESS','RATE',
 9,8970,NULL,0.000000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('STATUS_CONFLICT','CONSISTENCY','RATE',
 12,8970,NULL,0.001000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('LATE_AFTER_SLA','TIMELINESS','RATE',
 45,8970,NULL,0.004000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1'),
('AMOUNT_MISMATCH_SAMPLE','ACCURACY','RATE',
 6,300,NULL,0.010000,'COMPLETED',
 'VERIFIED_SAMPLE_300','PAY-20261209-CLOSE','DQ-OPS-V1'),
('AMOUNT_DISTRIBUTION_PSI','DISTRIBUTION','PSI',
 NULL,NULL,0.230000,0.200000,'COMPLETED',
 'CLOSED_P01_P09','PAY-20261209-CLOSE','DQ-OPS-V1');
~~~

### 22.5. Checking Metric Ratios Without Merging Denominators

~~~sql
SELECT
    metric_id,primary_group,metric_unit,
    numerator,denominator,
    CASE
      WHEN metric_unit='RATE'
        THEN numerator::NUMERIC
             /NULLIF(denominator,0)
      ELSE observed_value
    END AS actual,
    threshold_value,
    CASE WHEN evaluation_status<>'COMPLETED'
      THEN 'UNKNOWN'
      WHEN metric_unit='RATE'
        AND numerator::NUMERIC
            /NULLIF(denominator,0)
            >threshold_value
      THEN 'BREACH'
      WHEN metric_unit='PSI'
        AND observed_value>threshold_value
      THEN 'BREACH'
      ELSE 'NO_BREACH'
    END AS metric_decision
FROM dq_ops_metric_results
ORDER BY metric_id;
~~~

All **9 metric rows** hit `BREACH` here. These represent **9 immediate-threshold alert candidates**, lacking persistence/hysteresis rules that would govern production paging. Note that **`AMOUNT_MISMATCH_SAMPLE` divides by 300** rather than `8,970`, while **`PSI = 0.23` is a dimensionless distribution divergence**, not a defective-row ratio.

### 22.6. An `UNKNOWN` Metric Must Never Turn Into a Healthy `0%`

Test inside a rolled-back transaction without mutating the baseline fixture:

~~~sql
BEGIN;

UPDATE dq_ops_metric_results
SET evaluation_status='UNKNOWN'
WHERE metric_id='CUSTOMER_REF_MISSING';

SELECT metric_id,evaluation_status,
       numerator,denominator
FROM dq_ops_metric_results
WHERE metric_id='CUSTOMER_REF_MISSING';

ROLLBACK;
~~~

Inside this test transaction, stale numbers on the row **cannot serve as certified current metrics**; `UNKNOWN` demands source/checker diagnostics and risk-gated containment. After `ROLLBACK`, `CUSTOMER_REF_MISSING` returns to `COMPLETED`.

**Rule:** whenever `evaluation_status <> 'COMPLETED'`, treat stored values strictly as **stale/provisional**, never as clearing or breaching thresholds—and emit a dedicated checker-health alert.

### 22.7. Generating 9 Metric Candidates and 1 Source-Readiness Candidate

~~~sql
CREATE TEMP VIEW dq_ops_alert_candidates AS
WITH metric_breaches AS (
    SELECT
      'PAYMENT_EVENTS'::TEXT AS asset,
      DATE '2026-12-09' AS business_date,
      metric_id AS alert_id,
      primary_group,
      source_scope AS scope_id,
      rule_policy_version AS policy_version,
      'METRIC_BREACH'::TEXT AS signal_kind,
      CASE
        WHEN metric_unit='RATE'
          THEN numerator::NUMERIC
               /NULLIF(denominator,0)
        ELSE observed_value
      END AS actual_value,
      threshold_value
    FROM dq_ops_metric_results
    WHERE evaluation_status='COMPLETED'
      AND (
        (metric_unit='RATE'
         AND numerator::NUMERIC
             /NULLIF(denominator,0)>threshold_value)
        OR
        (metric_unit='PSI'
         AND observed_value>threshold_value)
      )
),
source_not_ready AS (
    SELECT
      asset,
      business_date,
      'SOURCE_PARTITION_NOT_CLOSED'::TEXT AS alert_id,
      'SOURCE_READINESS'::TEXT AS primary_group,
      partition_id AS scope_id,
      'DQ-OPS-V1'::TEXT AS policy_version,
      'SOURCE_LATE'::TEXT AS signal_kind,
      NULL::NUMERIC AS actual_value,
      NULL::NUMERIC AS threshold_value
    FROM dq_ops_partitions
    WHERE source_state<>'CLOSED'
      AND source_close_deadline
          < TIMESTAMPTZ '2026-12-10 10:20:00+07'
)
SELECT * FROM metric_breaches
UNION ALL
SELECT * FROM source_not_ready;
~~~

~~~sql
SELECT
    alert_id,primary_group,scope_id,
    signal_kind,actual_value,threshold_value
FROM dq_ops_alert_candidates
ORDER BY primary_group,alert_id,scope_id;
~~~

**Expected 10 rows:** 9 metric breaches (with `AMOUNT_DISTRIBUTION_PSI` reported as a PSI scalar) plus 1 `SOURCE_PARTITION_NOT_CLOSED` on `P10`. Production views parameterize **evaluation timestamps** and **versioned policies** from control tables rather than hardcoding cutoffs in SQL.

### 22.8. Asserting Candidate Counts in SQL

~~~sql
DO $check$
DECLARE
  metric_n INTEGER;
  readiness_n INTEGER;
  all_n INTEGER;
BEGIN
  SELECT COUNT(*) INTO metric_n
  FROM dq_ops_alert_candidates
  WHERE signal_kind='METRIC_BREACH';

  SELECT COUNT(*) INTO readiness_n
  FROM dq_ops_alert_candidates
  WHERE signal_kind='SOURCE_LATE';

  SELECT COUNT(*) INTO all_n
  FROM dq_ops_alert_candidates;

  IF metric_n<>9 OR readiness_n<>1 OR all_n<>10
  THEN
    RAISE EXCEPTION
      'Unexpected alerts: metrics %, readiness %, total %',
      metric_n,readiness_n,all_n;
  END IF;
END
$check$;
~~~

**Never treat `all_n = 10` as a static production target:** it simply asserts fixture parity. Approved policy or scope changes must update expected test assertions explicitly.

### 22.9. Event Ledger and Incident Ledger Have Distinct Primary Keys

**Alert events** record per-checkpoint observations, while **incidents** track ongoing issues across checkpoints; they operate at different grains.

~~~sql
CREATE TEMP TABLE dq_ops_alert_events (
    checkpoint_id TEXT NOT NULL,
    asset TEXT NOT NULL,
    business_date DATE NOT NULL,
    alert_id TEXT NOT NULL,
    primary_group TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    signal_kind TEXT NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      checkpoint_id,asset,alert_id,scope_id,policy_version
    )
);

CREATE TEMP TABLE dq_ops_incidents (
    asset TEXT NOT NULL,
    business_date DATE NOT NULL,
    alert_id TEXT NOT NULL,
    primary_group TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN'
       CHECK (status IN (
         'OPEN','ACKED','MITIGATING',
         'MONITORING','RESOLVED'
       )),
    first_seen TIMESTAMPTZ NOT NULL,
    last_seen TIMESTAMPTZ NOT NULL,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    owner_id TEXT,
    close_evidence_ref TEXT,
    PRIMARY KEY (
      asset,business_date,alert_id,scope_id,policy_version
    )
);
~~~

### 22.10. Replaying the Same Checkpoint Twice Creates Zero Duplicate Incidents

This `DO` block executes **twice** for checkpoint `CP-20261210T1020` to simulate consumer replay. Strictly **newly inserted** alert events increment incident occurrence counts.

~~~sql
DO $replay$
DECLARE
  attempt INTEGER;
BEGIN
  FOR attempt IN 1..2 LOOP
    WITH new_events AS (
      INSERT INTO dq_ops_alert_events (
        checkpoint_id,asset,business_date,
        alert_id,primary_group,scope_id,
        policy_version,signal_kind,detected_at
      )
      SELECT
        'CP-20261210T1020',
        asset,business_date,
        alert_id,primary_group,scope_id,
        policy_version,signal_kind,
        TIMESTAMPTZ '2026-12-10 10:20:00+07'
      FROM dq_ops_alert_candidates
      ON CONFLICT DO NOTHING
      RETURNING
        asset,business_date,alert_id,primary_group,
        scope_id,policy_version,detected_at
    )
    INSERT INTO dq_ops_incidents (
      asset,business_date,alert_id,primary_group,
      scope_id,policy_version,first_seen,last_seen,
      occurrence_count
    )
    SELECT
      asset,business_date,alert_id,primary_group,
      scope_id,policy_version,detected_at,detected_at,1
    FROM new_events
    ON CONFLICT (
      asset,business_date,alert_id,scope_id,policy_version
    )
    DO UPDATE SET
      last_seen=GREATEST(
        dq_ops_incidents.last_seen,
        EXCLUDED.last_seen
      ),
      occurrence_count=
        dq_ops_incidents.occurrence_count
        +EXCLUDED.occurrence_count;
  END LOOP;
END
$replay$;
~~~

~~~sql
SELECT
  (SELECT COUNT(*) FROM dq_ops_alert_events)
      AS unique_alert_events,
  (SELECT COUNT(*) FROM dq_ops_incidents)
      AS incident_rows,
  (SELECT SUM(occurrence_count)
   FROM dq_ops_incidents)
      AS total_unique_occurrences;
~~~

Expected:

~~~text
unique_alert_events=10
incident_rows=10
total_unique_occurrences=10
~~~

Because duplicate delivery of the same checkpoint hits `ON CONFLICT DO NOTHING` on the event ledger, the second `new_events` CTE returns empty and `occurrence_count` **does not climb**. When a **new real checkpoint** hits the exact `(asset, alert, scope, window, policy)`, it inserts a fresh event and bumps `occurrence_count` on the **existing incident** rather than opening duplicate tickets.

**Correctness note:** the demo uses a single PostgreSQL `DO` transaction; production uses **atomic outbox persistence** so notifications never dispatch without committing incidents or vice versa. `ON CONFLICT` enforces deduplication strictly over the columns in the primary/unique constraint.

### 22.11. `ACK` Does Not Mean `RESOLVED`

~~~sql
-- Simulates an on-call responder acknowledging an incident.
-- Production must enforce auth, RBAC, rota, and audit logs.
UPDATE dq_ops_incidents
SET
    status='ACKED',
    owner_id='PAYMENT_SOURCE_ONCALL'
WHERE alert_id='SOURCE_PARTITION_NOT_CLOSED'
  AND scope_id='P10'
  AND business_date=DATE '2026-12-09';

SELECT
    alert_id,scope_id,status,owner_id,
    occurrence_count,close_evidence_ref
FROM dq_ops_incidents
WHERE scope_id='P10';
~~~

Output confirms `status=ACKED` while `close_evidence_ref` remains `NULL`, and `P10` remains `OPEN`. **Never mark `RESOLVED`** simply because someone acknowledged an alert or a later check omitted a candidate.

### 22.12. Simulating a Subsequent Checkpoint Update

In production, newer checkpoints evaluate **fresh source/metric measurements**. To demonstrate occurrence tracking alone while underlying source data stays fixed, insert another checkpoint from the same candidate view:

~~~sql
WITH new_events AS (
  INSERT INTO dq_ops_alert_events (
    checkpoint_id,asset,business_date,
    alert_id,primary_group,scope_id,
    policy_version,signal_kind,detected_at
  )
  SELECT
    'CP-20261210T1025',
    asset,business_date,alert_id,primary_group,scope_id,
    policy_version,signal_kind,
    TIMESTAMPTZ '2026-12-10 10:25:00+07'
  FROM dq_ops_alert_candidates
  ON CONFLICT DO NOTHING
  RETURNING
    asset,business_date,alert_id,primary_group,
    scope_id,policy_version,detected_at
)
INSERT INTO dq_ops_incidents (
    asset,business_date,alert_id,primary_group,
    scope_id,policy_version,first_seen,last_seen,
    occurrence_count
)
SELECT
    asset,business_date,alert_id,primary_group,
    scope_id,policy_version,detected_at,detected_at,1
FROM new_events
ON CONFLICT (
    asset,business_date,alert_id,scope_id,policy_version
)
DO UPDATE SET
    last_seen=GREATEST(
      dq_ops_incidents.last_seen,
      EXCLUDED.last_seen
    ),
    occurrence_count=
      dq_ops_incidents.occurrence_count
      +EXCLUDED.occurrence_count;
~~~

Expected after the second synthetic checkpoint:

~~~text
unique_alert_events=20
incident_rows=10
total_unique_occurrences=20
P10 incident status=ACKED (never silently resets to OPEN)
P10 occurrence_count=2
~~~

**This purely simulates persistence reuse without fresh measurement**, proving nothing about whether live metrics still breached at `10:25`. Real hysteresis/closure policies must evaluate **fresh real source runs** rather than recycling stale metrics as recovery evidence.

### 22.13. SQL Defects When Incident Grains Lack Proper Key Columns

Keying incidents solely on `(alert_id, business_date)` merges independent tenants `T1` and `T2`. Keying solely on `event_id` lets two policy versions overwrite each other. Conversely, placing `checkpoint_id` into the **incident unique key** spawns brand-new incidents every 5 minutes—`checkpoint_id` belongs on the **alert occurrence key**, never the incident correlation key.

**Open exercise:** explore grouping rules triggered by one verified producer release into a **parent incident** while preserving independent child alert keys, metric histories, and owner-specific remediation steps. Never merge blindly from timestamps alone.

## 23. Java 17: Rule-to-Runbook Routing and Incident Idempotency Simulation

`DataQualityAlertRunbookDemo.java` reproduces the exact 10 partitions and 9 metrics from SQL. It classifies **alert candidates**, applies thresholds, maintains **checkpoint-scoped occurrence keys** alongside **checkpoint-independent incident keys**, and demonstrates `ACK` and replay. With zero DB/queue/API I/O, this JDK 17 algorithm simulation shows cleanly how **detection** separates from **remediation coordination**.

### 23.1. Self-Contained Java 17 Code

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class DataQualityAlertRunbookDemo {

    static final String ASSET = "PAYMENT_EVENTS";
    static final String POLICY = "DQ-OPS-V1";
    static final LocalDate BUSINESS_DATE =
        LocalDate.of(2026,12,9);

    static final Instant DEADLINE =
        Instant.parse("2026-12-10T03:10:00Z");
    static final Instant CHECKPOINT_ONE =
        Instant.parse("2026-12-10T03:20:00Z");
    static final Instant CHECKPOINT_TWO =
        Instant.parse("2026-12-10T03:25:00Z");

    enum Unit { RATE, PSI }

    enum IncidentState {
        OPEN, ACKED, MITIGATING, MONITORING, RESOLVED
    }

    record Partition(
        String partitionId,
        int expected,
        int observed,
        boolean closed,
        Instant deadline
    ) {}

    record Metric(
        String metricId,
        String primaryGroup,
        Unit unit,
        Integer numerator,
        Integer denominator,
        BigDecimal directValue,
        BigDecimal threshold,
        String scope,
        boolean completed
    ) {
        BigDecimal actual() {
            if (unit == Unit.PSI) {
                return directValue;
            }

            if (numerator == null
                || denominator == null
                || denominator <= 0) {
                throw new IllegalArgumentException(
                    "Invalid metric denominator");
            }

            return BigDecimal.valueOf(numerator)
                .divide(
                    BigDecimal.valueOf(denominator),
                    12,RoundingMode.HALF_UP);
        }
    }

    record AlertKey(
        String asset,
        LocalDate businessDate,
        String alertId,
        String primaryGroup,
        String scope,
        String policyVersion
    ) {}

    record Alert(
        AlertKey key,
        String signalKind,
        BigDecimal actual,
        BigDecimal threshold
    ) {}

    record OccurrenceKey(
        String checkpointId,
        AlertKey alertKey
    ) {}

    static final class Incident {
        private final AlertKey key;
        private final Instant firstSeen;
        private Instant lastSeen;
        private int occurrenceCount;
        private IncidentState state;
        private String owner;

        Incident(AlertKey key,Instant firstSeen) {
            this.key=key;
            this.firstSeen=firstSeen;
            this.lastSeen=firstSeen;
            this.occurrenceCount=0;
            this.state=IncidentState.OPEN;
        }

        void observe(Instant at) {
            occurrenceCount++;
            if (at.isAfter(lastSeen)) {
                lastSeen=at;
            }

            // Repeated observations do not silently
            // reset an ACKED incident to OPEN.
        }

        void acknowledge(String owner) {
            if (owner==null || owner.isBlank()) {
                throw new IllegalArgumentException(
                    "Owner must be nonblank");
            }
            this.owner=owner;
            this.state=IncidentState.ACKED;
        }

        int occurrences() { return occurrenceCount; }
        IncidentState state() { return state; }
        String owner() { return owner; }
    }

    static final class Router {
        final Map<OccurrenceKey,Alert> occurrences =
            new LinkedHashMap<>();

        final Map<AlertKey,Incident> incidents =
            new LinkedHashMap<>();

        void ingest(
            String checkpointId,
            Instant checkpointAt,
            List<Alert> alerts
        ) {
            for (Alert alert : alerts) {
                OccurrenceKey occurrenceKey =
                    new OccurrenceKey(
                        checkpointId,alert.key());

                if (occurrences.putIfAbsent(
                    occurrenceKey,alert)!=null) {
                    // Same checkpoint/event key replayed.
                    continue;
                }

                Incident incident =
                    incidents.computeIfAbsent(
                        alert.key(),
                        key -> new Incident(
                            key,checkpointAt));

                incident.observe(checkpointAt);
            }
        }

        int occurrenceTotal() {
            return incidents.values().stream()
                .mapToInt(Incident::occurrences).sum();
        }
    }

    static Partition partition(
        String id,int expected,int observed,
        boolean closed
    ) {
        return new Partition(
            id,expected,observed,closed,DEADLINE);
    }

    static List<Partition> partitions() {
        return List.of(
            partition("P01",1000,995,true),
            partition("P02",1000,995,true),
            partition("P03",1000,1000,true),
            partition("P04",1000,990,true),
            partition("P05",1000,1000,true),
            partition("P06",1000,995,true),
            partition("P07",1000,1000,true),
            partition("P08",1000,995,true),
            partition("P09",1000,1000,true),
            partition("P10",1000,970,false)
        );
    }

    static Metric rate(
        String id,String group,
        int affected,int denominator,
        String threshold,String scope
    ) {
        return new Metric(
            id,group,Unit.RATE,
            affected,denominator,null,
            new BigDecimal(threshold),
            scope,true);
    }

    static Metric psi(
        String id,String actual,
        String threshold
    ) {
        return new Metric(
            id,"DISTRIBUTION",Unit.PSI,
            null,null,new BigDecimal(actual),
            new BigDecimal(threshold),
            "CLOSED_P01_P09",true);
    }

    static List<Metric> metrics(
        int closedExpected,int closedObserved
    ) {
        return List.of(
            rate(
                "CLOSED_RECORD_GAP","COMPLETENESS",
                closedExpected-closedObserved,
                closedExpected,"0.002","CLOSED_P01_P09"),
            rate(
                "CUSTOMER_ID_NULL","COMPLETENESS",
                54,closedObserved,"0.005",
                "CLOSED_P01_P09"),
            rate(
                "INVALID_AMOUNT_TEXT","VALIDITY",
                18,closedObserved,"0.0015",
                "CLOSED_P01_P09"),
            rate(
                "CUSTOMER_REF_MISSING","REFERENTIAL",
                27,closedObserved,"0.002",
                "CLOSED_P01_P09"),
            rate(
                "DUPLICATE_EVENT_KEY","UNIQUENESS",
                9,closedObserved,"0",
                "CLOSED_P01_P09"),
            rate(
                "STATUS_CONFLICT","CONSISTENCY",
                12,closedObserved,"0.001",
                "CLOSED_P01_P09"),
            rate(
                "LATE_AFTER_SLA","TIMELINESS",
                45,closedObserved,"0.004",
                "CLOSED_P01_P09"),
            rate(
                "AMOUNT_MISMATCH_SAMPLE","ACCURACY",
                6,300,"0.01","VERIFIED_SAMPLE_300"),
            psi(
                "AMOUNT_DISTRIBUTION_PSI",
                "0.23","0.20")
        );
    }

    static AlertKey key(
        String alertId,String group,String scope
    ) {
        return new AlertKey(
            ASSET,BUSINESS_DATE,
            alertId,group,scope,POLICY);
    }

    static List<Alert> detect(
        List<Partition> parts,
        List<Metric> values,
        Instant checkpoint
    ) {
        List<Alert> out=new ArrayList<>();

        for (Metric metric : values) {
            if (!metric.completed()) {
                // A real engine must create a separate
                // CHECK_EXECUTION/UNKNOWN signal.
                continue;
            }

            BigDecimal actual=metric.actual();
            if (actual.compareTo(
                metric.threshold())>0) {
                out.add(new Alert(
                    key(metric.metricId(),
                        metric.primaryGroup(),
                        metric.scope()),
                    "METRIC_BREACH",
                    actual,metric.threshold()));
            }
        }

        for (Partition part : parts) {
            if (!part.closed()
                && checkpoint.isAfter(part.deadline())) {
                out.add(new Alert(
                    key(
                        "SOURCE_PARTITION_NOT_CLOSED",
                        "SOURCE_READINESS",
                        part.partitionId()),
                    "SOURCE_LATE",null,null));
            }
        }

        return List.copyOf(out);
    }

    static void require(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+" expected="+expected+
                " actual="+actual);
        }
    }

    static void require(
        boolean ok,String label
    ) {
        if (!ok) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        List<Partition> parts=partitions();

        int closed=0;
        int expectedAll=0;
        int observedAll=0;
        int expectedClosed=0;
        int observedClosed=0;

        for (Partition p : parts) {
            expectedAll+=p.expected();
            observedAll+=p.observed();

            if (p.closed()) {
                closed++;
                expectedClosed+=p.expected();
                observedClosed+=p.observed();
            }
        }

        int gap=expectedClosed-observedClosed;
        require(parts.size(),10,"partitions");
        require(closed,9,"closed partitions");
        require(expectedAll,10000,"expected all");
        require(observedAll,9940,"observed all");
        require(expectedClosed,9000,"expected closed");
        require(observedClosed,8970,"observed closed");
        require(gap,30,"closed count gap");

        List<Metric> metricRows=
            metrics(expectedClosed,observedClosed);

        List<Alert> alerts=
            detect(parts,metricRows,CHECKPOINT_ONE);

        long metricBreaches=alerts.stream()
            .filter(a -> "METRIC_BREACH"
                .equals(a.signalKind())).count();
        long sourceLate=alerts.stream()
            .filter(a -> "SOURCE_LATE"
                .equals(a.signalKind())).count();

        require(metricRows.size(),9,"metric rows");
        require(metricBreaches,9,"metric breaches");
        require(sourceLate,1,"readiness breach");
        require(alerts.size(),10,"all alert candidates");

        Router router=new Router();

        // Simulate at-least-once delivery of
        // the SAME checkpoint twice.
        router.ingest(
            "CP-20261210T1020",
            CHECKPOINT_ONE,alerts);
        router.ingest(
            "CP-20261210T1020",
            CHECKPOINT_ONE,alerts);

        require(
            router.occurrences.size(),10,
            "deduped occurrence log");
        require(
            router.incidents.size(),10,
            "incident key count");
        require(
            router.occurrenceTotal(),10,
            "occurrence count after replay");

        AlertKey p10Key=key(
            "SOURCE_PARTITION_NOT_CLOSED",
            "SOURCE_READINESS","P10");

        Incident p10=router.incidents.get(p10Key);
        require(p10!=null,"P10 incident exists");

        p10.acknowledge("SOURCE_ONCALL");
        require(
            p10.state()==IncidentState.ACKED,
            "P10 ACKED");
        require(
            p10.occurrences(),1,
            "P10 first occurrence");

        // A second distinct checkpoint.
        // For teaching only: it reuses the same
        // immutable metric fixture and assumes
        // the source has not changed.
        List<Alert> second=
            detect(parts,metricRows,CHECKPOINT_TWO);
        router.ingest(
            "CP-20261210T1025",
            CHECKPOINT_TWO,second);

        require(
            router.occurrences.size(),20,
            "two checkpoint occurrences");
        require(
            router.incidents.size(),10,
            "same logical incidents");
        require(
            router.occurrenceTotal(),20,
            "sum of unique occurrences");
        require(
            p10.occurrences(),2,
            "P10 two checkpoints");
        require(
            p10.state()==IncidentState.ACKED,
            "P10 ACK retained");

        System.out.printf(
            "partitions=%d closed=%d open=%d "+
            "expected_all=%d observed_all=%d "+
            "closed_gap=%d%n",
            parts.size(),closed,parts.size()-closed,
            expectedAll,observedAll,gap);

        System.out.printf(
            "metric_rows=%d metric_breaches=%d "+
            "source_late=%d alerts=%d%n",
            metricRows.size(),metricBreaches,
            sourceLate,alerts.size());

        System.out.printf(
            "after_replay events=%d incidents=%d "+
            "occurrence_sum=%d%n",
            10,10,10);

        System.out.printf(
            "after_new_checkpoint events=%d incidents=%d "+
            "occurrence_sum=%d p10_state=%s "+
            "p10_occurrences=%d%n",
            router.occurrences.size(),
            router.incidents.size(),
            router.occurrenceTotal(),
            p10.state(),p10.occurrences());
    }
}
~~~

### 23.2. Expected Output

~~~text
partitions=10 closed=9 open=1 expected_all=10000 observed_all=9940 closed_gap=30
metric_rows=9 metric_breaches=9 source_late=1 alerts=10
after_replay events=10 incidents=10 occurrence_sum=10
after_new_checkpoint events=20 incidents=10 occurrence_sum=20 p10_state=ACKED p10_occurrences=2
~~~

These assertions verify Java and PostgreSQL parity on the identical synthetic fixture. Do not read expected output as proof of runtime execution in STEP 4.

### 23.3. Limitations You Must Understand

- `LinkedHashMap` is **non-durable**, cannot survive restarts, and does not coordinate concurrent processes. Production needs unique constraints plus transactional persistence.
- `Router` models only `OPEN`/`ACKED`, omitting full approval state machines, RBAC, escalations, notifications, and closure evidence.
- `Router.ingest` sends no pages; production needs an **outbox / idempotent delivery** mechanism preventing missed or duplicate notifications.
- `detect` skips metrics where `!completed()`; production must emit a distinct **`CHECK_EXECUTION`/`UNKNOWN`** alert instead of dropping silently.
- PSI and counts in Java are **pre-supplied fixture constants**, not live histogram binning or 8,970-row scans.
- Reusing identical metrics across both checkpoints merely illustrates idempotency; **never reuse stale metrics in production to claim defects stayed open or cleared**.
- `BigDecimal` prevents floating-point threshold bugs on tiny ratios; yet **thresholds and denominators must still originate from authoritative policy and source evidence**.
- `SOURCE_PARTITION_NOT_CLOSED` opens one alert for `P10`—it **never emits 30 fake missing-record findings** for an `OPEN` partition.
- `IncidentState.ACKED` acknowledges receipt only; code **never auto-resolves** incidents across checkpoints or transient candidate disappearance.
- Correlation keys use strongly typed fields (`record`) rather than fragile delimiter-joined strings; production adds tenant, data-product instance, window type, and policy generation as needed.
- Reliable alert engines keep **scope and policy semantic stability**: changing numerator/denominator definitions under an existing ID demands a version bump so pre/post numbers are never mixed.

### 23.4. Extension Exercise From the Class

Try simulating an **`UNKNOWN` metric** by setting `completed=false` on `CUSTOMER_REF_MISSING`. The breach detector can no longer compare old rates and must emit **`CHECK_EXECUTION`/`UNKNOWN_REFERENCE`** per policy. Next, design a `CloseEvidence` record storing source snapshot, re-evaluation coverage, approved corrections, consumer `ACK`, and observation window—permitting `RESOLVED` strictly when every criterion passes. Note this is a **proposed extension**, not claiming the demo implements it today.

## 24. End-to-End Scenario: Coordinating a Multi-Group Alert Wave

Suppose checkpoint `10:20` fires 10 candidates per the fixture. This is a **training scenario to practice triage**, not real corporate telemetry. Never treat root-cause hypotheses as verified facts before inspecting evidence.

### 24.1. Initial Bulletin for On-Call

~~~text
INCIDENT_CANDIDATES: CP-20261210T1020
DATA_PRODUCT: PAYMENT_EVENTS
BUSINESS_DAY: 2026-12-09 Asia/Ho_Chi_Minh
POLICY: DQ-OPS-V1

SOURCE:
  expected_partitions=10
  closed_partitions=9
  open_partitions=P10
  observed_events=9940 / expected=10000
  closed_scope_expected=9000
  closed_scope_observed=8970
  confirmed_closed_count_gap=30
  P10_current_gap=30 (NOT FINAL)
  P10_close_deadline=10:10+07
  detected_at=10:20+07

METRIC CANDIDATES:
  closed_missing=30/9000
  customer_null=54/8970
  invalid_amount=18/8970
  missing_customer_ref=27/8970
  duplicate_affected=9/8970
  status_conflict=12/8970
  late_after_sla=45/8970
  sample_amount_mismatch=6/300
  PSI=0.23

STATUS:
  9 metric breaches on completed closed-scope checks
  1 source-readiness late breach
  10 candidates ≠ 10 proven root causes
  full-scope final publication not authorized
~~~

### 24.2. Risk-Prioritized Triage

Illustrative priority ordering (adaptable to consumer contracts):

1. **Protect against double side effects:** inspect all 9 duplicate-affected keys and settlement/idempotency ledgers. Hold affected payouts immediately under policy if double charges threaten.
2. **Protect period-wide reporting:** `P10` stays unclosed; block `FULL-SCOPE FINAL` publication. If a closed-scope report ships provisionally, label `9/10 partitions` and `8,970 observed logical events`.
3. **Protect customer/reference integrity:** shield consumers requiring verified customer identities from the 27 missing-reference and 54 missing-customer records.
4. **Protect financial accuracy:** reconcile the 6 mismatches in the 300-row sample against ledger authority; escalate Finance if real monetary balances diverge.
5. **Investigate status/transition conflicts:** inspect business event ordering across the 12 conflicted events before triggering reversals or adjustments.
6. **Investigate validity defects:** return the 18 malformed amount strings for upstream producer correction rather than defaulting to `0`.
7. **Investigate timeliness:** measure event-time vs ingest-time breakdowns across the 45 late arrivals.
8. **Investigate distribution drift:** inspect cohorts, baselines, and campaigns for `PSI = 0.23` without mislabeling rows defective.
9. **Coordinate and correlate:** intersect impacted keys and upstream releases; merge under a parent incident only after proving shared cause.
10. **Communicate clearly:** publish status stating knowns vs unknowns, active containment, owners, and next checkpoint—never fabricating repair ETAs.

### 24.3. Conditional Response Timeline

| Time | Action / Observation | Accurate State |
|---|---|---|
| **10:10** | `P10` misses close deadline | Condition starts; source alert becomes eligible |
| **10:20** | Monitor catches `P10 OPEN` and 9 metric breaches | Alert occurrences logged; full-scope `FINAL` `HOLD` |
| **10:23** | Source on-call `ACK`s `P10` incident | `ACKED`, not resolved |
| **10:30** | Producer/CDC/shard triage confirms 30 `P10` keys unarrived | Remains `PENDING`; never mark 30 missing `FINAL` |
| **10:40** | Assumed transport backlog trace pinpoints `P10` delay | Verified cause for **`P10`**—does not explain other 9 metrics |
| **11:00** | Approved replay triggered for missing `P10` events | Enforces idempotency and source version integrity |
| **11:20** | **Assumed:** `P10` receives 30 keys and publisher marks `CLOSED` | `P10` expected = `1,000`, observed = `1,000` |
| **11:30** | Re-evaluation + consumer `ACK` finishes for `P10` | Readiness incident eligible to mark `RESOLVED` |

Once `P10` closes with 30 **matching logical keys**, updated totals:

\[
\mathrm{ObservedAll}=9940+30=9970,
\quad
\mathrm{ExpectedAll}=10000,
\]

\[
\mathrm{ConfirmedGapAllClosed}=10000-9970=30.
\]

**Crucial:** those remaining 30 missing events are **confirmed gaps inside `P01`/`P02`/`P04`/`P06`/`P08`** that **do not vanish** when `P10` recovers. Never close `CLOSED_RECORD_GAP` simply because `P10`'s readiness incident resolved. Even if later backfills bring observed up to `10,000`, verify **key-set equality** (not just counts) and re-evaluate rules on backfilled records.

### 24.4. Fixing One Source Slice Never Auto-Passes All Metrics

Once `P10` closes, the closed population rises from **8,970** to **9,970 observed events**. Older ratios (`54/8970`, `18/8970`, `27/8970`) reflect the **old cohort** and are no longer current full-scope figures. Re-run rules across `P10` and recompute numerators over the updated denominator—never divide old numerators by `9,970` and call that current! `P10` itself may even bring fresh defects.

Similarly, sample accuracy keeps denominator **300** until sampling plans or reference snapshots change; recompute PSI across **full-scope data** or keep its label pinned to **`CLOSED_P01_P09`** instead of calling `0.23` full-source drift.

### 24.5. Sample Stakeholder Update

> At checkpoint 10:20 (Vietnam time), 9/10 partitions have closed. We confirmed a count gap of 30 logical events across those 9 partitions; `P10` remains `OPEN` past its 10:10 deadline, so its 30-event discrepancy is **not yet classified as permanently missing**. Separate quality alerts have been logged per group and downstream exposure is under review; full-scope `FINAL` reporting remains held. Our next update will cover key-level source checks, contained transactions, approved repair progress, and re-evaluation status against refreshed snapshots.

A sound bulletin **never claims all alerts share one cause**, never exposes PII, and never says `"resolved"` after a bare `ACK`.

### 24.6. Three Operational Timings From This Scenario

From the timeline above:

- **Detection delay from SLA breach:** breach at `10:10`, detected `10:20` → **10 minutes**.
- **Acknowledgment latency:** detected `10:20`, `ACK` at `10:23` → **3 minutes**.
- **Scenario incident duration:** detected `10:20`, closure evidence ready `11:30` → **70 minutes**.

This reflects **one single scenario**, not organizational averages `MTTD`/`MTTA`/`MTTR`. Reporting aggregate KPIs requires defined incident cohorts, standardized timezones, censoring rules for open tickets, and using true `first_seen` rather than repeated notification timestamps.

## 25. Testing Runbooks Prior to On-Call Handover

An untested runbook can worsen production outages. Run **tabletop drills** and **synthetic fixtures** to exercise every branch without risking live data.

### 25.1. Minimum Verification Scenario Matrix

| Case | Simulated Condition | Expected Behavior |
|---|---|---|
| 1 | `P10 OPEN` before `10:10` | Do not mark missing; track deadline |
| 2 | `P10 OPEN` at `10:20` | `SOURCE_READINESS_LATE`, route to owner, hold full scope |
| 3 | Closed expected `9,000`, observed `8,970` | Gap `30`; verify exact expected key set |
| 4 | Expected = observed count, yet 1 missing + 1 duplicate | Key-set diff catches missing event |
| 5 | `customer_id = NULL` | `COMPLETENESS`, never label missing parent |
| 6 | Non-blank child key missing in `CLOSED` MDM | `REFERENTIAL` finding backed by authority proof |
| 7 | MDM incomplete / shard missing | `UNKNOWN_REFERENCE`, never label orphan `FINAL` |
| 8 | Amount string `"12x00"` | `VALIDITY` parse fail; downstream business amount `NOT_EVALUATED` |
| 9 | Parsed negative amount `-200` | `BUSINESS_FAIL`, not `NumberFormatException` |
| 10 | `6/300` ledger mismatches in sample | `ACCURACY_SAMPLE`, never extrapolate exact full count |
| 11 | `PSI = 0.23` while one partition stays `OPEN` | Verify closed cohort/baseline before declaring full drift |
| 12 | Two `ACTIVE` SCD2 customer rows at `as_of` | `AMBIGUOUS`, never `LIMIT 1` |
| 13 | Two byte-identical delivery retries | Deduplicate, retain audit proof, avoid double revenue |
| 14 | Same key, mismatched payload hash | `HOLD` affected item, escalate to producer |
| 15 | Approved new version / correction | Link supersession cleanly without flagging arbitrary duplicate |
| 16 | Valid event arrives 15m past 10m SLA | `TIMELINESS` finding preserving `event_at` |
| 17 | Invalid date `"Feb 30"` | `VALIDITY` parse fail; never compute fake latency |
| 18 | DQ query hits timeout | `CHECK_EXECUTION`/`UNKNOWN`, never `PASS`/`FAIL` |
| 19 | Critical check `NOT_EVALUATED` while other rules show 99% `PASS` | Enforce `HOLD` and surface coverage gap |
| 20 | Source `READY`, yet consumer lacks `ACK` for corrected publish | `PUBLICATION` incident stays `OPEN` |
| 21 | Identical checkpoint alert replayed | 1 occurrence; incident count stays unchanged |
| 22 | New checkpoint hits unresolved key | Increment occurrence on same incident |
| 23 | `P1` alert misses `ACK` SLO | Escalate backup / incident commander per rota |
| 24 | Alert with `denominator = 0` | `N/A`/`UNKNOWN`, never `0%` or `100%` |
| 25 | 2-window persistence unmet yet (`1/2`) | Candidate pending; no page unless critical bypass |
| 26 | Metric fluctuates around cutoff | Hysteresis suppresses flapping |
| 27 | Threshold updated mid-incident | Requires policy approval; retain old version proof |
| 28 | Upstream data fixed before re-eval runs | Remediation pending; incident stays open |
| 29 | Recheck passes while consumer side effects stay unreconciled | `MONITORING`/`OPEN`, never premature close |
| 30 | False positive caused by broken tenant join | Fix rule, re-evaluate, document false-positive lineage |
| 31 | Producer release sparks both nulls and syntax bugs | Evidence-backed correlation keeping distinct child findings |
| 32 | `P10` closes (`+30`), leaving 30 closed-cohort gaps | Resolve readiness; keep completeness open |
| 33 | Quarantine job retries identically | Idempotency prevents duplicate side effects |
| 34 | Query lingers on backend after client cancel | DBA cleanup before launching overlapping reruns |
| 35 | Alert payload contains customer PII | Redact/mask; treat per security incident rules |

### 25.2. Acceptance Tests for the Alert Engine

- **Metric semantic invariant:** exact numerator/denominator/grain/snapshot; minimum denominator enforced; `UNKNOWN` never read as `COMPLETED`.
- **Threshold invariant:** `>` vs `>=`, units, and scaling match policy; PSI never treated as error rate.
- **Dedup invariant:** replaying `(checkpoint, asset, alert, scope, policy)` adds zero duplicate occurrences; new checkpoints increment occurrences without spawning duplicate open tickets.
- **Lifecycle invariant:** `ACKED` never auto-transitions to `RESOLVED` on signal silence; closure demands evidence, approval, and consumer `ACK`.
- **Routing invariant:** `SOURCE_READINESS → source owner`, `REFERENTIAL → MDM + producer`, `CHECK_EXECUTION → runner/DBA`, with active escalation paths.
- **Security invariant:** zero PII/secrets in alert payloads; pointers stay access-controlled.
- **Reprocessing invariant:** old/new evaluation generations stay reproducible without overwriting raw values.
- **Failure invariant:** monitor outages, backpressure, and timeouts never collapse into `0` defects or fake `PASS`.

### 25.3. Testing Hysteresis Over a Fixed Sequence

Policy: **open when `> 0.50%` for two complete windows**; **close when `< 0.30%` for three complete windows**:

~~~text
Window 1: 0.58% -> pending_open_1
Window 2: 0.61% -> OPEN
Window 3: 0.49% -> still OPEN, above close threshold
Window 4: 0.29% -> close_candidate_1
Window 5: 0.25% -> close_candidate_2
Window 6: 0.28% -> metric condition cleared
~~~

At window 6, the **metric condition** qualifies to clear after three below-threshold windows; yet the **incident** transitions to `RESOLVED` only once repair, revalidation, and consumer checks complete. Transitioning through `MONITORING` before `RESOLVED` protects against premature closure and re-paging.

Whenever one record violates a `critical_payment_violation`, policy may escalate immediately bypassing 2-window wait—every bypass must be versioned and logged.

## 26. Independent Exercise: Designing Runbooks for 8 `ORDER_PAYMENTS` Partitions

Another system publishes `ORDER_PAYMENTS` across **8 partitions `Q01–Q08`** for business date `2026-12-09`, expecting **500 logical events per partition** per source manifest. At `10:20+07` on Dec 10, `Q01–Q07` are `CLOSED`/`EXHAUSTIVE`, while `Q08` stays `OPEN` past the `10:10+07` source-close deadline.

| Partition | Expected | Observed | State |
|---|---:|---:|---|
| `Q01` | 500 | 498 | `CLOSED` |
| `Q02` | 500 | 500 | `CLOSED` |
| `Q03` | 500 | 495 | `CLOSED` |
| `Q04` | 500 | 500 | `CLOSED` |
| `Q05` | 500 | 499 | `CLOSED` |
| `Q06` | 500 | 500 | `CLOSED` |
| `Q07` | 500 | 498 | `CLOSED` |
| `Q08` | 500 | 480 | `OPEN` |

Across **7 `CLOSED` partitions**, rule engines computed these metrics (assuming full source/reference readiness, `COMPLETED` evaluations, and deduplicated numerators):

| Metric | Issues | Denominator | Threshold | Primary Group |
|---|---:|---:|---:|---|
| `CLOSED_RECORD_GAP` | Compute from manifest | Expected `CLOSED` | > 0.20% | `COMPLETENESS` |
| `CUSTOMER_ID_NULL` | 28 | Observed `CLOSED` | > 0.50% | `COMPLETENESS` |
| `INVALID_AMOUNT_TEXT` | 7 | Observed `CLOSED` | > 0.30% | `VALIDITY` |
| `CUSTOMER_REF_MISSING` | 10 | Observed `CLOSED` | > 0.20% | `REFERENTIAL` |
| `DUPLICATE_EVENT_KEY` | 4 | Observed `CLOSED` | > 0% | `UNIQUENESS` |
| `STATUS_CONFLICT` | 6 | Observed `CLOSED` | > 0.20% | `CONSISTENCY` |
| `LATE_AFTER_SLA` | 21 | Observed `CLOSED` | > 0.50% | `TIMELINESS` |
| `AMOUNT_MISMATCH_SAMPLE` | 4 | **200 sampled** | > 1.50% | `ACCURACY` |
| `AMOUNT_DISTRIBUTION_PSI` | — | Baseline/current bins | > 0.20 | `DISTRIBUTION` |

To simplify calculation, apply **immediate threshold comparisons** (`PSI=0.18` for question 14) and treat each exceeding metric as generating one candidate alert. Real systems must layer persistence, severity, confidence, and business gating on top.

### 26.1. Numbers and Scope Questions

1. How many expected and observed logical events exist across all 8 partitions?
2. How many `CLOSED` partitions, expected `CLOSED`, and observed `CLOSED` exist?
3. What is the **confirmed missing-by-count** gap across the 7 `CLOSED` partitions?
4. What is `Q08`'s observed–expected difference, and may it be declared confirmed missing?
5. What is the total **apparent source gap** overall, and why is it not confirmed missing?
6. Compute `CLOSED_RECORD_GAP` rate over expected `CLOSED`.
7. Compute `CUSTOMER_ID_NULL` rate over observed `CLOSED`.
8. Compute `INVALID_AMOUNT_TEXT` rate over observed `CLOSED`.
9. Compute `CUSTOMER_REF_MISSING` rate over observed `CLOSED`.
10. Compute `DUPLICATE_EVENT_KEY` rate over observed `CLOSED`.
11. Compute `STATUS_CONFLICT` rate over observed `CLOSED`.
12. Compute `LATE_AFTER_SLA` rate over observed `CLOSED`.
13. Compute `AMOUNT_MISMATCH_SAMPLE` rate and explain its denominator.
14. Given `PSI = 0.18`, does it mean 18% bad records, and does it breach the cap?
15. Which **metric alerts** cross threshold under immediate triggers?
16. How many metric breaches and how many `SOURCE_READINESS` alerts trigger?
17. How many **total alert candidates** arise at the checkpoint?
18. May you sum all defect counts into distinct affected logical events?
19. If `Q08` stays `OPEN` while observed climbs from 480 to 495, may the readiness incident close?
20. Once `Q08` receives its remaining 20 events and closes (`CLOSED`), what are overall expected/observed and remaining confirmed closed gaps?

### 26.2. Runbook Selection and Ownership Questions

21. Do `CUSTOMER_ID_NULL` and `CUSTOMER_REF_MISSING` follow the same remediation workflow? Why or why not?
22. When `CUSTOMER_REF_MISSING` spikes while MDM is not `CLOSED`, what should you conclude?
23. When `INVALID_AMOUNT_TEXT` reads `"12x00"`, should you also open a `AMOUNT_NOT_POSITIVE` business defect?
24. Once `-200` parses to `long`, which group handles the defect?
25. `Q03` misses 5 closed records: who inspects producer vs ingestion, and using what evidence?
26. Four payments hit duplicates: what checks precede any replay?
27. When one payment key yields two mismatched payload hashes, may you simply pick the newest row?
28. Seeing `PAID` in system A vs `REFUNDED` in system B, how do you avoid false consistency alerts?
29. How do `LATE_AFTER_SLA` and `Q08 SOURCE_NOT_CLOSED` differ?
30. Why does `4/200` mismatches fail to prove 2% of all `3,490` events are wrong?
31. When does a PSI spike represent a valid business shift rather than corrupt pipelines?
32. If a timed-out `CHECK_TIMEOUT` reports `FAIL=0`, is data healthy?
33. When a critical alert misses `ACK` SLO, who coordinates and escalates?
34. When should full-scope publication `HOLD` rather than emitting `PROVISIONAL` closed scope?
35. Who holds authority to grant exceptions or edit thresholds to close an alert?

### 26.3. Alert Engine Engineering and Remediation Workflow Questions

36. Design a minimal incident correlation key separating tenants, windows, and rule versions properly.
37. Contrast `alert occurrence key` vs `incident correlation key`.
38. If one checkpoint replays three times, how many unique occurrences and incidents should exist?
39. If a second checkpoint delivers the same 7 candidates, how do occurrences and incidents update?
40. Why does `ACK` never equal `RESOLVED`? List closure proofs required.
41. List at least 12 auditable metadata fields in an alert contract.
42. Sketch SQL computing `CLOSED` expected/observed gaps and past-SLA `OPEN` partitions.
43. Sketch SQL computing null rates safely guarding `denominator = 0` with `NULLIF`.
44. Sketch SQL identifying missing expected keys via anti-join rather than row counts.
45. Show how to surface uncompleted rule evaluations without branding data `FAIL`.
46. Apply hysteresis (open `>0.50%` over 2 windows; close `<0.30%` over 3 windows) across `0.58%, 0.61%, 0.29%, 0.25%, 0.28%`.
47. Outline remediation steps when an upstream bug gets fixed after consumers already consumed reports.
48. Propose at least 10 golden tests for runbooks and alert routers.
49. Compute detection delay and `ACK` latency if close deadline is `10:10`, detected `10:20`, and `ACK` at `10:24`.
50. Draft a faithful on-call/dashboard bulletin citing exact counts, at least 3 alert groups, and explicitly noting indeterminate scopes.

## 27. Detailed Answers for All 50 Questions

### 27.1. Metrics, Thresholds, and Scopes

**Q1.** Total expected across all 8 partitions is `8 × 500 = 4,000`. Total observed:

\[
498+500+495+500+499+500+498+480
=\boxed{3,970}.
\]

**Q2.** There are **7 `CLOSED` partitions**. Expected `CLOSED` = `7 × 500 = 3,500`. Observed `CLOSED`:

\[
498+500+495+500+499+500+498
=\boxed{3,490}.
\]

**Q3.** Confirmed count gap across `CLOSED`:

\[
3,500-3,490=\boxed{10}.
\]

By partition: `Q01` misses 2, `Q03` misses 5, `Q05` misses 1, `Q07` misses 2; summing to 10. Proving the **exact 10 missing logical keys** still requires key-set reconciliation; count subtraction provides batch-level gap evidence only.

**Q4.** `Q08` shows `500 - 480 = 20` apparent difference while **`OPEN`**, producing **no final missing-data finding yet**; it stays `SOURCE_NOT_READY`/`UNKNOWN_FINAL_COMPLETENESS`, with late close tracked separately.

**Q5.** Total apparent gap overall:

\[
4,000-3,970=\boxed{30},
\]

comprising 10 confirmed closed gaps and 20 `Q08 OPEN` pending rows. Never announce all 30 as **confirmed missing**.

**Q6.** Closed gap rate:

\[
\frac{10}{3500}\times100
=\boxed{0.2857\%\approx0.286\%}.
\]

**Breaches `> 0.20%`.**

**Q7.** Customer ID null rate:

\[
\frac{28}{3490}\times100
=\boxed{0.8023\%\approx0.802\%}.
\]

**Breaches `> 0.50%`.**

**Q8.** Invalid amount text rate:

\[
\frac7{3490}\times100
=\boxed{0.2006\%\approx0.201\%}.
\]

**Does not breach `> 0.30%`.** The rule still logs 7 findings; staying below alert threshold never means data `PASS`ed.

**Q9.** Missing Customer reference rate:

\[
\frac{10}{3490}\times100
=\boxed{0.2865\%\approx0.287\%}.
\]

**Breaches `> 0.20%`**, assuming MDM is `CLOSED`, child keys are non-blank, and evaluation completed.

**Q10.** Duplicate affected rate:

\[
\frac4{3490}\times100
=\boxed{0.1146\%\approx0.115\%}.
\]

**Breaches `> 0%`**. This counts four affected logical keys per the prompt, never assuming four double charges occurred automatically.

**Q11.** Status conflict rate:

\[
\frac6{3490}\times100
=\boxed{0.1719\%\approx0.172\%}.
\]

**Does not breach `> 0.20%`**; still apply per-record critical gates where contracts demand.

**Q12.** Late-after-SLA rate:

\[
\frac{21}{3490}\times100
=\boxed{0.6017\%\approx0.602\%}.
\]

**Breaches `> 0.50%`**.

**Q13.** Sample accuracy mismatch rate:

\[
\frac4{200}\times100=\boxed{2.00\%}.
\]

**Breaches `> 1.50%`**. Its denominator is **`200` verified sampled records**, not `3,490` closed events.

**Q14.** `PSI = 0.18` quantifies distributional divergence across binned distributions, **never `18%` bad records**, and stays **below `> 0.20`**.

**Q15.** Six metric breaches: `CLOSED_RECORD_GAP`, `CUSTOMER_ID_NULL`, `CUSTOMER_REF_MISSING`, `DUPLICATE_EVENT_KEY`, `LATE_AFTER_SLA`, `AMOUNT_MISMATCH_SAMPLE`. Three non-breaches: `INVALID_AMOUNT_TEXT`, `STATUS_CONFLICT`, `AMOUNT_DISTRIBUTION_PSI`.

**Q16.** **6 metric breaches** and **1 `SOURCE_READINESS` alert** (`Q08` past `10:10` at `10:20`).

**Q17.** Total **7 alert candidates** under immediate thresholds—counting raw signals rather than proven root causes or deduplicated parent incidents.

**Q18.** No. Findings can overlap across one logical event; sample accuracy uses 200 rows; PSI is dimensionless. Exact distinct impacted events require taking distinct logical keys across verified findings under a unified grain/scope.

**Q19.** No. Climbing from 480 to 495 only trims the open gap from 20 to 5 while `Q08` stays `OPEN`. Readiness closes strictly after `CLOSED`/`EXHAUSTIVE` attestation, key-set reconciliation, re-evaluation, and downstream sign-off.

**Q20.** Once `Q08` receives its remaining 20 keys and closes: total observed = `3,970 + 20 = 3,990` vs `4,000` expected, leaving **10 confirmed closed gaps** in `Q01`/`Q03`/`Q05`/`Q07` (never cleared just because `Q08` finished). Data metrics must recompute across all `3,990` closed events.

### 27.2. Runbooks, Root Causes, and Containment

**Q21.** Different paths. `CUSTOMER_ID_NULL` is child completeness (producer supplies missing key); `CUSTOMER_REF_MISSING` is non-blank key failing MDM lookup (verify tenant/namespace, MDM readiness, valid-time, and identity mappings). Never synthesize ghost parents for either.

**Q22.** If MDM stays unclosed or lookups timed out, report `UNKNOWN_REFERENCE_NOT_READY` / `CHECK_EXECUTION` rather than claiming orphans exist; route to source/platform owners and hold gates per risk.

**Q23.** No. `"12x00"` fails decimal parsing, leaving `AMOUNT_NOT_POSITIVE` as `NOT_EVALUATED_DEPENDENCY`. Only `INVALID_AMOUNT_TEXT` under validity is proven.

**Q24.** `-200` parses cleanly into `long`; against `PAID amount > 0`, it belongs to **business value `FAIL`** (consistency/validity domain rules), not conversion failure.

**Q25.** Producer/source and ingestion owners inspect authoritative expected manifests, `CLOSED` attestation, transport/CDC offsets, sink errors, eligibility filters, and potential duplicate masking. Never fabricate the 5 missing records.

**Q26.** Inspect tenant/business keys, source versions, payload hashes, delivery retries, downstream idempotency/settlement state, ACKs, and payload conflicts—holding replays until double-charge safety is proven.

**Q27.** Never arbitrarily pick "newest wins." Check supersession contracts, separate conflicting duplicates from legitimate versioned edits, and `HOLD` affected payouts when uncertain.

**Q28.** Align both sides on entity key, valid-time vs recorded-time, sequence order, and valid state transitions. `REFUNDED` following `PAID` can be completely valid; mismatched snapshot timestamps are not automatic inconsistency.

**Q29.** `LATE_AFTER_SLA` flags observed records arriving behind event/ingest SLAs; `Q08 OPEN` means full population arrival remains unattested. Late arrival differs from unclosed source.

**Q30.** `4/200 = 2%` describes the sampled subset only. Absent random/stratified sampling frames, inclusion probabilities, authority validation, and CIs, you cannot project `2%` accurately over all `3,490` records (e.g., high-value items may be oversampled).

**Q31.** Under matching sources, tenants, bins, and baselines, campaigns, seasonality, pricing tiers, or customer behavior changes create legitimate shifts requiring business review. Unit/mapper bugs represent pipeline defects. PSI itself never distinguishes them.

**Q32.** No. `CHECK_TIMEOUT` makes results **`UNKNOWN`/`NOT_EVALUATED`**, never healthy or zero errors; surface both coverage gaps and checker health alerts.

**Q33.** Primary on-call coordinates triage; breaching `ACK` SLO escalates automatically to backup / secondary rota / incident commander per severity with audited timestamps.

**Q34.** Whenever consumers require all 8 partitions completely and closed-scope subsets cannot be isolated safely, **`HOLD` full scope**. Allow `PROVISIONAL` strictly when contracts tolerate partial feeds, scope/unknown labels render clearly, and critical financial/regulatory rules permit.

**Q35.** Threshold changes need DQ + business/risk approvers with policy versions and effective timestamps; **approved exceptions** require accountable risk owners specifying scope and expiry. On-call responders never tweak caps simply to close alerts.

### 27.3. Correlation Keys, SQL, and Incident Governance

**Q36.** Minimal key: `(asset, primary_alert_family, tenant_or_partition_scope, business_window, policy_version)`—adding `rule_id` whenever sub-rules within one family carry independent remediation. Avoid coarse keys like `"all-completeness-2026-12-09"` that merge distinct tenants or causes.

**Q37.** `Alert occurrence key` preserves checkpoint/generation granularity for per-run audits; `incident correlation key` intentionally **omits checkpoint** so recurring observations update one open incident. Post-resolution recurrences or post-correction triggers mint a linked new incident generation.

**Q38.** Replaying 7 candidates from **one identical checkpoint** three times keeps **7 unique alert occurrences** and at most **7 incident keys** prior to root-cause correlation—never 21 tickets.

**Q39.** A second distinct checkpoint delivering the same 7 correlation keys increases unique occurrences to **14**, keeping **7 incidents** with `ACKED`/`MITIGATING` states intact rather than resetting to `OPEN`.

**Q40.** `ACK` proves receipt only. `RESOLVED` requires source/reference finality, approved corrections, full re-evaluation on compatible snapshots/versions, zero remaining unexplained key discrepancies, consumer publication `ACK`s, documented risk acceptance for any exceptions, stability over monitoring windows, and closure audits.

**Q41.** Example 12+ fields: `alert_id, rule_id, metric_id, primary_group, asset, source_system, tenant_id, partition_id, business_date, source_snapshot_id, reference_snapshot_id, policy_version, observed_at, numerator, denominator, coverage, evaluation_status, threshold, trigger_policy, severity, confidence, incident_key, owner_id, backup_owner_id, runbook_version, evidence_ref, required_gate, first_seen, last_seen, close_evidence_ref, notification_status`.

**Q42.** Example SQL over `exercise_partitions`:

~~~sql
SELECT
  SUM(expected_count) FILTER (
    WHERE source_state='CLOSED'
  ) AS expected_closed,
  SUM(observed_count) FILTER (
    WHERE source_state='CLOSED'
  ) AS observed_closed,
  SUM(expected_count-observed_count) FILTER (
    WHERE source_state='CLOSED'
  ) AS closed_count_gap
FROM exercise_partitions;

SELECT partition_id,expected_count,observed_count
FROM exercise_partitions
WHERE source_state<>'CLOSED'
  AND source_close_deadline
    < TIMESTAMPTZ '2026-12-10 10:20:00+07';
~~~

Outputs **`3,500`, `3,490`, `10`** and **`Q08`**. Count subtraction flags batch gaps only; key-set proofs remain mandatory.

**Q43.** Safe rate SQL over `exercise_customer_null_results`:

~~~sql
SELECT
    missing_n,eligible_observed_n,
    ROUND(
      100.0*missing_n/NULLIF(eligible_observed_n,0),
      2
    ) AS missing_pct
FROM exercise_customer_null_results
WHERE evaluation_status='COMPLETED'
  AND business_date=DATE '2026-12-09';
~~~

Returns `NULL`/`N/A` on zero denominator rather than `0%`/`100%`; `UNKNOWN` status surfaces readiness/checker alerts rather than stale rates.

**Q44.** Key-based anti-join:

~~~sql
SELECT
  e.tenant_id,e.partition_id,e.event_id
FROM expected_events AS e
WHERE e.source_snapshot_id='EXERCISE-CLOSED-V1'
  AND NOT EXISTS (
      SELECT 1
      FROM observed_events AS o
      WHERE o.tenant_id=e.tenant_id
        AND o.partition_id=e.partition_id
        AND o.event_id=e.event_id
        AND o.source_snapshot_id=e.source_snapshot_id
  );
~~~

Conceptual schema; expected keys must be publisher-attested with version/retraction rules, catching cases where duplicates mask missing keys (`COUNT(expected) = COUNT(observed)`).

**Q45.** Reconcile planned evaluation manifests against terminal states across `(run, partition, rule, policy, snapshot)` distinguishing `PASS`/`FAIL` from `TIMEOUT`/`NOT_EVALUATED`/`UNKNOWN`/`CANCELLED`. Fire `INSUFFICIENT_RULE_COVERAGE` on missing evaluations rather than marking data `FAIL`; perform bounded retries only within time/resource limits and idempotency rules.

**Q46.** Window 1 `0.58%` → `pending_open_1`; Window 2 `0.61%` → **`OPEN`**; Windows 3, 4, 5 stay `< 0.30%`, clearing **the metric alert condition** after Window 5. Still keep the incident open until repair, revalidation, and downstream evidence pass—never close solely on three clean metrics.

**Q47.** When upstream fixes arrive after reports already published downstream: run versioned re-evaluation on aligned source/reference snapshots, diff old/new metrics and affected keys, publish a new generation and restatement, send idempotent notices, gather consumer `ACK`s, check side effects, and retain full audit/closing evidence—never silently edit past outputs.

**Q48.** At least 10 golden tests: (1) `OPEN` pre-SLA; (2) `OPEN` post-SLA; (3) closed count gap; (4) matched count with key mismatch; (5) `customer_id NULL` vs missing parent; (6) MDM down → `UNKNOWN`; (7) identical retry deduplication; (8) conflicting hash duplicate; (9) invalid text vs negative long; (10) late arrival vs missing event; (11) PSI drift on partial source; (12) missing checker output; (13) identical-checkpoint replay; (14) new checkpoint updating same incident; (15) `ACK` not equaling `RESOLVED`; (16) missing consumer `ACK`; (17) boundary `>` vs `>=`; (18) zero denominator; (19) critical immediate escalation; (20) exception expiry and reopening.

**Q49.** Breach at `10:10`, detected `10:20` → **10-minute detection delay**; `ACK` at `10:24` → **4-minute acknowledgment latency**. Both describe **one event/incident**, not organizational `MTTD`/`MTTA`.

**Q50.** Sample bulletin:

> Period `2026-12-09` for `ORDER_PAYMENTS` as of `10:20` on Dec 10: **7/8 partitions `CLOSED`**. Across closed scope, **`3,500` expected vs `3,490` observed events**, confirming a **10-event count gap** pending logical key reconciliation. `Q08` stays `OPEN` with `480/500` observed past its deadline; the **20-event delta is not yet confirmed `FINAL` missing**. Across `3,490` closed events: `CUSTOMER_ID_NULL = 28/3490 ≈ 0.802%`, `CUSTOMER_REF_MISSING = 10/3490 ≈ 0.287%`, `DUPLICATE_AFFECTED = 4/3490 ≈ 0.115%`, `LATE_AFTER_SLA = 21/3490 ≈ 0.602%`; accuracy sample `4/200 = 2%` (not full-population error rate). Under immediate rules, **6 metric breach candidates** and **1 source-readiness candidate** fired and were routed to group owners; full-scope `FINAL` publication remains held while `Q08` stays `OPEN`. Fixes and re-evaluations will emit a dedicated publication version.

This bulletin avoids guessing root causes, avoids calling the 30 apparent gap permanently missing, never conflates the 200-row sample with `3,490`, and never misreports `PSI = 0.18` as `18%` errors.

## 28. Evaluating Runbook Quality and Operational Checklists

A runbook is not good simply because it is long. It must be **easy to locate at the right version during on-call, steer safe containment decisions, cut response latency, prevent fake fixes, and drive sustained quality improvement**.

### 28.1. Operational Effectiveness Scorecard

| KPI | Definition | Interpretation / Pitfall to Avoid |
|---|---|---|
| **Detection delay** | `alert_detected_at - condition_began_at` | Only meaningful when condition start is known; never swap in `event_at` arbitrarily |
| **MTTD** | Mean detection delay over defined incident population | Specify cohort, sample size, event types |
| **MTTA** | Mean `first_ack_at - first_alert_at` | `ACK` never implies fixed |
| **Time to containment** | `containment_confirmed_at - first_detected_at` | Downstream safety; data itself may stay broken |
| **MTTR** | Mean recovery time per **approved recovery definition** | Service recovery differs from all records repaired |
| **Time to verified repair** | `revalidation_accepted_at - detected_at` | Spans source fix and re-checks |
| **Consumer reconciliation delay** | `last_required_consumer_ack - corrected_publication_at` | Matched to exact publication generation |
| **Alert precision (adjudicated)** | Confirmed actionable alerts / adjudicated alerts | Never hide inconclusive cases uncounted |
| **Alert adjudication coverage** | Alerts with final true/false disposition / alerts due review | Keep FPs and unknowns explicit |
| **Missed-detection rate** | Proven unalerted incidents / total proven incidents | Requires independent audits/telemetry |
| **Repeated incident rate** | Incidents recurring from identical verified cause inside window | Compare root causes, not raw alert IDs |
| **Auto-resolution without evidence** | Incidents closed lacking re-eval/approval/`ACK` | Target near `0` on critical assets |
| **Runbook adoption** | Incidents following the versioned SOP per policy | Adapt cleanly; avoid empty checklist theater |
| **Runbook coverage** | Alert families having SOPs with owners/triage/closure / required families | Include backup and escalation rotas |
| **Quarantine/replay failure rate** | Failed approved remediation attempts / total attempts | Never conflate upstream delivery retries with incidents |
| **Change-induced alerts** | Alerts causally linked to schema/policy/code changes | Correlation ≠ causation |
| **Evaluation coverage** | Completed required DQ checks / planned applicable checks | `0 FAIL` at `0%` coverage is broken, not green |
| **Unresolved critical alert age** | Elapsed time since `first_seen` | Keep lingering `OPEN` items visible |

### 28.2. Precision Example With Indeterminate Scope

Suppose a period evaluates **20 alerts due adjudication**: **15 confirmed actionable**, **3 false positives** from instrumentation/rule defects, and **2 lacking sufficient evidence**. Then:

\[
\mathrm{AdjudicationCoverage}
=\frac{15+3}{20}=\boxed{90\%}.
\]

Over the **18 definitively adjudicated alerts**:

\[
\mathrm{PrecisionOnAdjudicated}
=\frac{15}{15+3}
=\boxed{83.33\%}.
\]

Here `15/20 = 75%` is the **confirmed actionable share across all 20 alerts**, not final precision since 2 stay inconclusive. Once resolved, true full precision lies in **`[15/20, 17/20] = [75%, 85%]`**—a **logical partial-identification bound**, not a statistical confidence interval.

Never optimize blindly for ultra-high precision alone: alerting only after irreversible harm minimizes false positives while **missing early warnings**. Balance precision, recall, triage load, and business risk.

### 28.3. Post-Incident and Tabletop Review Questions

After every major incident, briefly review:

1. Did the alert cite exact metric name, source scope, and severity?
2. Could earlier signals have fired, or did source/monitor lag delay detection?
3. Did on-call locate the right runbook version on the first try?
4. Was source readiness verified before claiming data `FAIL`?
5. Were business side effects contained in time across the right scope?
6. Did duplicate alerts, spam tickets, or misrouted owners occur?
7. Did the guide state approval boundaries and **"when NOT to act"** clearly?
8. Was any true defect swept under the rug by **bumping thresholds**?
9. Did re-evaluation pin matching source/reference/policy generations?
10. Did downstream consumers `ACK` and reconcile?
11. Did repairs maintain versioning, rollback paths, and audit logs?
12. Were golden regression tests added to prevent repeats?
13. Do systemic contract, architectural, or ownership fixes belong in the backlog?
14. Do runbooks, routing rules, or suppression windows require approved updates?

Every improvement needs an **owner, due date, acceptance test, and measurement window**—never just `"monitor further."`

### 28.4. Alert Contract Design Checklist

- [ ] `alert_id`, group, `rule_id`, and `metric_id` clearly defined and versioned.
- [ ] Specifies source, asset, tenant, partition, business window, and logical grain.
- [ ] Numerator, denominator, and eligibility owned under a data contract.
- [ ] Checks source/reference `CLOSED`/`EXHAUSTIVE` readiness or separates `UNKNOWN`.
- [ ] Measures and surfaces required rule evaluation coverage.
- [ ] Thresholds define exact units, comparator (`>` vs `>=`), and policy version.
- [ ] Handles minimum population, minimum sample sizes, and low-confidence policies.
- [ ] Configures baselines, persistence, and hysteresis with critical bypass rules.
- [ ] Sample/drift alerts never auto-extrapolate defects across the full population.
- [ ] Severity scales by business impact and blast radius, not raw count alone.
- [ ] Active primary owner, backup, and escalation rota assigned.
- [ ] Separates correlation key, occurrence key, and notification key grains.
- [ ] Duplicate deliveries avoid duplicate incidents and double paging.
- [ ] Independent tenants/causes never merge without causal proof.
- [ ] Runbook links and evidence pointers remain reachable without leaking PII.
- [ ] Timed-out, unrun, and unknown checks never display green.
- [ ] Consumer gating policy and approval workflow explicitly attached.

### 28.5. Per-Group Runbook Content Checklist

- [ ] Lists user-visible symptoms and group reason codes.
- [ ] Contrasts lookalike failures belonging to different domains.
- [ ] States mandatory source, authority, and snapshot checks before triaging.
- [ ] Defines **immediate containment** alongside explicit do-not-touch prohibitions.
- [ ] Lists diagnostic SQL/queries/logs/traces while scrubbing raw PII.
- [ ] Provides a decision tree spanning missing, invalid, inaccurate, inconsistent, duplicate, late, drift, and execution failures.
- [ ] Verifies root causes jointly with source/business owners before assigning blame.
- [ ] Restricts repairs to authorized actions and idempotent replays.
- [ ] Forbids wiping raw history or tweaking thresholds/baselines to force alerts closed.
- [ ] Handles unready references, open manifests, and checker timeouts gracefully.
- [ ] Maps `HOLD`/`PROVISIONAL`/`QUARANTINE` by severity and consumer contract.
- [ ] Specifies re-evaluation on approved source/reference/policy versions and grains.
- [ ] Recalculates metrics against updated denominators rather than recycling stale cohorts.
- [ ] Requires consumer notifications and `ACK`/reconciliation whenever reports already shipped.
- [ ] States explicit closure criteria covering evidence, soak time, and residual risk.
- [ ] Includes regression/tabletop tests for false positives, false negatives, and rare edge cases.
- [ ] Includes shift handover templates and backup escalation paths.
- [ ] Links root causes and recovery gaps straight into improvement backlogs.

### 28.6. Active `OPEN` Incident On-Call Checklist

- [ ] Incident `ACK`ed with primary and backup owners assigned.
- [ ] Evidence scope captured and numerators/denominators checked.
- [ ] Source/reference readiness and checker execution states verified.
- [ ] Downstream consumer, financial, and safety exposure assessed.
- [ ] Protective gates set per policy with zero unauthorized shortcuts.
- [ ] Suspected hypotheses kept distinct from verified root causes.
- [ ] Repair planned strictly via the authoritative source system.
- [ ] Physical attempts, logical events, and findings separated to avoid overcounting.
- [ ] Correlation key deduplicates repeats while keeping full occurrence audit.
- [ ] Logged actions, timestamps, decisions, and approvals (including intentional holds).
- [ ] Post-fix re-evaluation source and downstream reconciliation planned.
- [ ] Alert kept open despite threshold silence or bare `ACK` until closure proof completes.
- [ ] Stakeholders updated transparently on knowns, unknowns, and next update time.

### 28.7. Closure and Improvement Checklist

- [ ] Authoritative source/reference snapshots finalized across window and tenant.
- [ ] Required checks meet coverage rules with zero hidden critical `UNKNOWN`s.
- [ ] Affected logical keys repaired/reconciled or bound by approved exceptions.
- [ ] **New evaluation generation** completed with per-key proofs and regressions.
- [ ] Metric ratios recomputed over revised denominators whenever cohorts grew.
- [ ] Post-fix stability verified over approved monitoring windows.
- [ ] `HOLD`/`PROVISIONAL` lifted per formal business gate rather than ad-hoc edits.
- [ ] Corrected publication version matched against consumer `ACK`s.
- [ ] Historical outcomes, corrections, and incident records retained per privacy/audit policies.
- [ ] Root cause and preventive actions assigned owners and due dates.
- [ ] Runbook, alert definitions, and routing updates reviewed and versioned.
- [ ] False-positive lessons documented without quietly loosening thresholds.
- [ ] Incident moved to `RESOLVED` strictly upon **evidence-based closure**.

## 29. Key Takeaways: A Good Handling Guide Is an Accountability Contract

1. **Alerts are signals, not root causes:** crossing a threshold never proves automatically whether the defect lives upstream in data or inside producers.
2. **Alert group determines the SOP:** `COMPLETENESS`, `VALIDITY`, `ACCURACY`, `CONSISTENCY`, `UNIQUENESS`, `TIMELINESS`, `REFERENTIAL`, and `DRIFT` require tailored procedures, alongside dedicated guides for `SOURCE_READINESS`, `CHECK_EXECUTION`, and `PUBLICATION`.
3. **Classify before repairing:** missing fields differ from orphan parents; late events differ from unarrived events; timed-out checks differ from `DATA_FAIL` rows.
4. **Metrics require numerator, denominator, scope, and version:** `54/8970 ≈ 0.602%` means far more than `54` without a population, and `6/300 = 2% sample` is never `2%` source-wide.
5. **Preserve `UNKNOWN` when evidence falls short:** `P10` staying `OPEN` past deadline never proves 30 events are permanently missing.
6. **Partition closing does not replace key-set validation:** matching counts can still hide duplicates offsetting dropped keys.
7. **Findings across groups overlap on events:** never add issue totals blindly into unique impacted records.
8. **Risk drives severity:** 9 duplicate payment keys warrant tight containment against double charges, while `PSI = 0.23` triggers model/analytics review without auto-marking individual records invalid.
9. **Every runbook defines owners, permissions, triage, containment, repair, re-evaluation, and closure**—far beyond pasting one SQL snippet.
10. **Separate occurrence deduplication from incident correlation:** identical checkpoint replays never inflate incidents, while new checkpoints track recurring waves cleanly on open issues.
11. **Hysteresis reduces flapping without muting synchronous controls:** critical per-record payment gates still block immediately even when alert monitors require two windows.
12. **`ACK` is never `RESOLVED`:** silent alerts might reflect dead checkers, dropped data, or tweaked thresholds.
13. **Corrections and replays demand versioning and idempotency:** never fake raw fields, ghost parents, event timestamps, or amounts just to slip past checks.
14. **Re-evaluate with full provenance:** updated cohorts update denominators—never treat `8,970` as full-scope after `P10` finishes closing.
15. **Consumer reconciliation matters as much as upstream fixes:** corrected reports unused or unacknowledged by downstream consumers still leave risk exposed.
16. **PostgreSQL** generates alert candidates, reconciles source manifests, evaluates thresholds, and manages key-deduplicated incident ledgers.
17. **Java 17** models alert routing, occurrence keys, and incident states cleanly; in-memory demos never replace durable DBs, RBAC, or production automation.
18. **Measure operational health by response, recovery, and evidence**—never chase pretty metrics by muting alerts or watering down thresholds.
19. **Tested, continuously improved runbooks** handle false positives/negatives, rollback paths, escalations, and audits rather than gathering dust unread.
20. The true purpose of **`DATA_QUALITY`** is never painting dashboards green—it is **protecting business decisions with evidenced data, clear accountability, and dependable recovery paths**.

**Closing Check:** *"When an alert fires under heavy production load, can your on-call responder tell immediately whether the issue is corrupt data, unclosed sources, or unrun checkers—know exactly which downstream feeds to hold or release—know who holds authority to repair it—and verify the exact evidence needed to close safely?"* If the answer is yes across **every alert family**, your organization operates a trustworthy data quality and continuous improvement practice.
