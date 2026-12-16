# Tracking Time to Detect, Acknowledge, Confirm, and Resolve Issues

> **Chapter:** Quality Monitoring  
> **Module:** DATA_QUALITY  
> **Objective:** Build timing measurements across the lifecycle of a data quality issue: onset, detection, acknowledgment, confirmation, mitigation, source correction, revalidation, and consumer recovery. Learners define proper timestamps and measurement units, distinguish data defects from measurement outages, implement event logs and KPIs in PostgreSQL/Java 17, handle lateness/backfills, unresolved cases, alerting, false alarms, recurrences, and evaluate remediation effectiveness.

## 1. Why Does “Fast Detection” Not Guarantee “Fast Resolution”?

A sales pipeline updates table `orders_curated`. The source was expected to deliver all partitions at 09:00; at 09:07 the monitor detects that partition `p02` is missing. At 09:10 the on-call engineer acknowledges ownership, at 09:16 verifies from the manifest that this is a genuine source defect, and at 09:20 quarantines incomplete data to prevent bad publication. The source resends at 09:45, checks confirm completeness at 10:05, yet the final consumer only finishes applying the update at 10:12.

```text
09:00  issue starts, based on agreed source manifest / deadline
09:07  detected (DETECTED)
09:10  responder takes ownership (ACKNOWLEDGED)
09:16  confirmed genuine impact (CONFIRMED)
09:20  mitigation: block publishing incomplete version (MITIGATED)
09:45  source corrected / redelivered (SOURCE_CORRECTED)
10:05  revalidated on exact source snapshot: issue confirmed resolved
10:12  downstream consumers applied corrected data version
```

Elapsed intervals:

| From → To | Measurement in scenario | Interval |
| --- | --- | ---: |
| Onset → detection | Time to detect (TTD) | 7 minutes |
| Detection → acknowledgment | Time to acknowledge (TTA) | 3 minutes |
| Detection → confirmation | Time to confirm (TTC) | 9 minutes |
| Confirmation → mitigation | Time to mitigate | 4 minutes |
| Confirmation → source correction | Time to source correction | 29 minutes |
| Confirmation → verified resolution | Time to verified resolution | 49 minutes |
| Onset → downstream recovery | End-to-end time to recovery | 72 minutes |

**09:20 is not when the data was fixed**: it only stopped spread. **09:45 does not mean the issue is over**: revalidation, completeness checks, consistency, and downstream propagation remain. **10:05 does not guarantee consumers have clean data**: only at 10:12 does application evidence exist. Therefore, a blanket `MTTR` metric without specifying start and end milestones easily misleads.

### 1.1. Four Distinct Measurement Questions

1. **Do we spot issues quickly?** From actual impact start until a reliable detection signal is recorded.
2. **Do we triage and confirm accurately?** From alert → responder → proof via source, rules, and evidence; how many false alarms occur?
3. **Do we contain impact and fix root causes quickly?** Risk containment happens separately from source correction and reprocessing completion.
4. **Have data consumers actually recovered?** Are curated tables, decision ledgers, data marts, and consumers synchronized on the valid version?

To measure properly, record each milestone alongside **evidence, confidence, and denominators**; never substitute “ticket closed” for verified quality outcomes.

### 1.2. Mapping to the Six DATA_QUALITY Dimensions

| Quality dimension | Real-world issue | Trustworthy completion milestone |
| --- | --- | --- |
| Completeness | Manifest shows missing expected keys/partitions. | Keyset or count/range reconciled after source sealed. |
| Validity | Malformed JSON types, out-of-domain codes. | Repaired source/transform parses and passes validity rules. |
| Accuracy | Currency or actual prices incorrect. | Reconciled against approved truth source and properly backfilled. |
| Consistency | Two systems hold conflicting amounts/versions. | Reconciliation at matching grain/as-of/version passes. |
| Uniqueness | Retries create two current rows for one logical key. | Current projection is idempotent and duplicate effects are remediated. |
| Timeliness | Partition/snapshot or consumer arrives late. | Current state caught up; **historical lateness SLA stays recorded**. |

One incident can span **multiple dimensions**. For example, a missing partition triggers completeness FAIL, revenue dashboard discrepancy (consistency/accuracy risk), and timeliness breach. Open **one root incident** linking affected rules/datasets when sharing a root cause under grouping policy; do not sum dimension alerts into separate incidents.

## 2. Defining an “Issue” and Measurement Boundaries

### 2.1. DQ Failure, Measurement Failure, and Incident Are Not Synonymous

- **DQ rule FAIL:** sufficient evidence proves an applicable check ran and data violated it.
- **INSUFFICIENT_DATA (U):** insufficient inputs/reference/snapshot to conclude Pass/Fail; not itself a confirmed data FAIL.
- **NOT_APPLICABLE (N/A):** proof the rule does not apply to the identified subtype/cohort.
- **MISSING_RESULT/STALE_RESULT:** an expected check timed out, produced no result, or evaluated a stale version; this is a measurement/collection outage.
- **Monitoring alert:** signal that a condition crossed policy thresholds, which may prove true or false.
- **Confirmed incident:** verified impact group with scope, owner, preliminary classification, timeline, and evidence.

One rule FAILing across 10,000 records may form **one incident** (producer bug) rather than 10,000 incidents. Conversely, one incident can cover millions of affected records. You must define incident identity and correlation policy before calculating MTTR.

### 2.2. Incident Key and Blast-Radius Scope

A practical key structure:

```text
incident_id: INC-101
incident_family: SOURCE_COMPLETENESS
tenant_scope: T1
source_system: SALES_A
affected_source_window: 2026-12-10T09:00+07/10:00+07
affected_partition: p02
symptom_rule_ids: [EXPECTED_SOURCE_KEYS_PRESENT, PUBLISH_READY]
source_manifest_id: manifest-S12
severity: SEV2
owner: sales-data-ingestion
```

**Never use `rule_id` alone as the incident key.** The same rule can fail across two sources with independent root causes. Nor should a single `document_id` span multi-partition outages. A sound correlation key includes source, cohort/window, failure fingerprint, causal source/revision, and approved merge/split policy.

### 2.3. Record Errors, Source Errors, and Measurement-System Failures

| Grain | Scenario | Measure separately |
| --- | --- | --- |
| Record/rule instance | `buyer.id` missing on one invoice. | Rule FAIL counts, defect rate over expected population. |
| Batch/partition | 200 expected orders did not arrive. | Missing key/partition counts, source window SLIs. |
| Pipeline | Evaluator timed out without recording decision. | Rule-execution availability, `MISSING_RESULT`, retry age. |
| Reference | Registry not finalized as-of 09:55. | Reference-readiness lag, U pending age. |
| Consumer | Consumer applies stale revision. | Consumer recovery lag and applied checkpoint. |
| Incident | One causal issue linking millions of records. | TTD/TTC/verified resolution/recovery and severity. |

If an organization changes its **incident grouping** policy from “one incident per record” to “one incident per producer outage”, average MTTR can swing sharply even when fix speed has not changed. Version `incident_grouping_policy` and never compare unconditioned trends across versions.

### 2.4. Scope, Owner, Severity, and State Must Carry Semantics

An incident record minimally captures:

```text
incident_id / episode_id
incident_classification:
  CONFIRMED_DATA_QUALITY / CONFIRMED_PIPELINE /
  CONFIRMED_REFERENCE / FALSE_ALARM / UNDER_REVIEW
impact:
  expected_population, confirmed_affected, unassessable,
  data_products, consumers, business_deadline
owner/oncall_team, escalation_state, severity_policy_version
detection_policy_version, incident_grouping_policy_version
occurrence_start_evidence, timestamps/provenance
root_cause and remediation links
```

Severity must stem from business impact (product criticality, consumer count, sensitivity, SLA), not raw `ERROR` log volume. One error in a settlement report can outweigh thousands of missing optional fields in staging data.

### 2.5. Recurring or Reopened Incidents

An incident marked “resolved” at 10:05 where the same defect returns at 10:30 may be:

- A **reopened episode** because the fix proved unstable.
- A **new incident** if driven by a distinct source, snapshot, or root cause.

Policy and evidence must decide; never silently erase the 10:05 milestone. On reopen, record `episode_no`, `reopened_at`, and re-evaluation runs. Dashboards should separate **first resolution**, **final sustained resolution**, **reopen rate**, and **repeat-incident frequency**.

## 3. Standard Timeline from Onset to Recovery

### 3.1. Mandatory and Optional Observational Milestones

| Milestone | Meaning | Typical evidence |
| --- | --- | --- |
| `occurrence_start` | Actual business impact begins. | Source commit/expected deadline/first bad version. |
| `detected_at` | Monitor reliably records a signal. | Alert/event with ID and source/rule version. |
| `acknowledged_at` | Responder/team takes ownership. | On-call ACK; auto-receipt does not replace human ACK if SLO specifies human response. |
| `confirmed_at` | Verified genuine issue with impact. | Manifest/reference/row proof + triage owner. |
| `mitigated_at` | Risk reduced or spread halted. | Audited publish freeze, quarantine, rollback. |
| `source_corrected_at` | Producer/transform delivered fix. | New source revision/CDC offset. |
| `revalidation_started_at` | Rules/pipeline rerun checks. | New evaluation run + pinned snapshots. |
| `verified_resolved_at` | Data/evidence proves defect cleared in scope. | Rule P/F/U/N/A/M accounting + source manifests + RCA. |
| `consumer_recovered_at` | Required downstream consumers applied fix. | Applied decision version/checkpoint/reconciliation. |
| `closed_at` | Incident record closed per policy. | Approvals/audit/RCA/observation window. |

`closed_at` may sit **after** `consumer_recovered_at` while awaiting RCA, or a ticket bot may close it prematurely out of policy. Never use `closed_at` as data-remediation latency without defining its semantics.

### 3.2. State Diagram Including False-Alarm Branch

```mermaid
flowchart TD
    A["Expected data / detector signal"] --> B["DETECTED"]
    B --> C["ACKNOWLEDGED"]
    C --> D{"Triaged with evidence?"}
    D -->|Confirmed impact| E["CONFIRMED"]
    D -->|Verified false alarm| FA["FALSE_ALARM_DISMISSED"]
    D -->|Not enough evidence| U["UNDER_REVIEW / awaiting reference"]
    U --> D
    E --> M["MITIGATED / stop propagation"]
    M --> R["SOURCE_CORRECTED / reprocess"]
    R --> V{"Verified DQ scope passes and complete?"}
    V -->|No| R
    V -->|Yes| VR["VERIFIED_RESOLVED"]
    VR --> CC{"Required consumers caught up?"}
    CC -->|No| CC
    CC -->|Yes| REC["CONSUMER_RECOVERED"]
    REC --> CL["VERIFIED_CLOSED after RCA/approval"]
    CL -->|Recurrence by policy| RE["REOPEN episode or new incident"]
    RE --> E
```

The diagram shows **logical relationships**, not a claim that every incident passes through every milestone. Config rollbacks recover quickly without a traditional `SOURCE_CORRECTED`; false alarms terminate at `FALSE_ALARM_DISMISSED` rather than reporting zero “data fix duration”.

### 3.3. Chronological and Causal Ordering

Typically:

\[
t_{\mathrm{detected}}\le t_{\mathrm{ack}}
\le t_{\mathrm{confirmed}}\le t_{\mathrm{verified}}
\le t_{\mathrm{consumer\_recovered}}
\]

Yet distributed systems may log `recorded_at` late or run skewed clocks. Validate **actual event occurrence**, clock sources, and causal order; never sort blindly by raw timestamps or silently rewrite history. Sometimes containment applies prior to full confirmation — record real timestamps and define which metric applies rather than shifting `mitigated_at` to fit an “ideal template”.

### 3.4. Milestones Requiring Both Business Time and Observation Time

A data shortage might begin at 09:00 yet only be provable once the producer seals its manifest at 09:20. Track separately:

```text
source_event_or_deadline_time = 09:00
manifest_sealed_at = 09:20
detector_observed_at = 09:22
alert_recorded_at = 09:22:01
human_acknowledged_at = 09:24
confirmed_at = 09:26
```

If measuring “detection since data was due”, TTD≈22 minutes. If measuring “detection after manifest seal”, it is ≈2 minutes. **Both can be useful, yet they are not the same SLI**; name them clearly and report producer manifest lag too.

### 3.5. Stage Events vs Current State

Store every state transition as an **append-only event**:

```json
{
  "incident_id": "INC-101",
  "episode_no": 1,
  "event_id": "INC-101-E03",
  "stage": "CONFIRMED",
  "occurred_at": "2026-12-10T09:16:00+07:00",
  "recorded_at": "2026-12-10T09:16:20+07:00",
  "actor": "sales-data-steward",
  "source_snapshot_id": "orders-S12",
  "evidence_ref": "restricted-confirmation-proof",
  "cause_key": "missing-partition-p02"
}
```

Current status is a projection built from the event ledger and can be rebuilt or reconciled. **Never store only `last_status` and overwrite timestamps**, which destroys history needed for confirmation/recovery timing and reopen investigations.

## 4. Timing KPIs: Define Formulas Before Naming MTTD/MTTR

### 4.1. Time to Detect (TTD) and MTTD

For incident `i` with a verifiable start time:

\[
TTD_i=t_{\mathrm{detected},i}-t_{\mathrm{occurrence},i}
\]

\[
MTTD=\frac{\sum_{i\in I_{\mathrm{eligible}}}TTD_i}
{|I_{\mathrm{eligible}}|}
\]

**Eligible set**: genuine incidents (or specific defined classes) with evidenced onset and trustworthy detection timestamp within the same cohort/cutoff. Exclude false alarms from true-incident MTTD; likewise never drop hard-to-date onsets while hiding the **unknown-onset count**.

### 4.2. Time to Acknowledge (TTA) and Time to Confirm (TTC)

\[
TTA_i=t_{\mathrm{acknowledged},i}-t_{\mathrm{detected},i}
\]

\[
TTC_i=t_{\mathrm{confirmed},i}-t_{\mathrm{detected},i}
\]

**TTA** measures responder engagement speed. **TTC** measures how long it takes to gather sufficient confirming evidence. An auto-acknowledging bot taking 0 seconds while a steward spends 3 hours confirming cannot be reported as “handled in 0 seconds”.

`MTTA` usually means **mean time to acknowledge**, though conventions vary; always publish from/to milestones and population definitions. Report **p50/p90/p95** alongside means because tail latency on critical incidents matters.

### 4.3. Time to Mitigate and Time to Correct

\[
TTM_i=t_{\mathrm{mitigated},i}-t_{\mathrm{confirmed},i}
\]

\[
TTCorr_i=t_{\mathrm{source\_corrected},i}
-t_{\mathrm{confirmed},i}
\]

Containment (e.g., blocking publish) does not prove data is fixed; source correction (e.g., a new CDC batch) does not prove consumers applied it. Incidents intentionally skipping mitigation per policy must record **not applicable / not observed per policy**, never duration 0.

### 4.4. Time to Verified Resolution and End-to-End Recovery

Define **TTVR** explicitly:

\[
TTVR_i=t_{\mathrm{verified\_resolved},i}
-t_{\mathrm{confirmed},i}
\]

And **end-to-end recovery**:

\[
TTER_i=t_{\mathrm{consumer\_recovered},i}
-t_{\mathrm{occurrence},i}
\]

If an organization defines `MTTR` from `detected`, that **differs** from `confirmed→verified` and from `onset→consumer recovery`. This lesson **never uses bare `MTTR` alone**; write `mean_time_confirmed_to_verified` or `mean_time_onset_to_consumer_recovered` with explicit formula and population.

### 4.5. Time from Source Fix to Revalidation Matters Too

\[
TTValidate_i=t_{\mathrm{verified\_resolved},i}
-t_{\mathrm{source\_corrected},i}
\]

This interval captures **reprocessing, backlogs, rule reruns, waiting on manifests/references, and publish gates**. If the source fixes data at 09:45 yet verification finishes at 10:05, `TTValidate=20 minutes`. Shortening this stage requires automating rechecks and reconciliation, not demanding faster producer patches.

### 4.6. Time to Dismiss False Alerts Is a Separate KPI

\[
TTDismiss_j=t_{\mathrm{false\_alarm\_dismissed},j}
-t_{\mathrm{detected},j}
\]

For alerts confirmed as false alarms, measure verification/dismissal time **separately from true-incident MTTR**. An **unverified** alert must not be labeled false positive automatically; keep it Under Review/open. Measuring detector recall also requires discovering **undetected real incidents**, not only reviewing fired alerts.

### 4.7. Denominators, Unfinished Cases, and Missing Results

Example at a 12:00 cutoff:

```text
detected incidents = 5
confirmed genuine incidents = 4
verified resolved incidents = 3
open confirmed incidents = 1
confirmed false alarms = 1
```

Average TTVR computed **strictly across the 3 resolved** can look low while concealing the lingering fourth incident. Report **eligible counts, open counts, age of unresolved cases, censored cases, and % resolved within SLA** together. Never assign duration 0 to an unresolved incident or let it vanish because it lacks an end timestamp.

## 5. True Onset May Be Uncertain: Handling Timing Ambiguity

### 5.1. Problems Detected After They Began

A source emits bad data starting at 08:30, the earliest saved artifact dates from 08:45, and the monitor detects it at 09:00. **Never assign onset=09:00** just because detection happened then — that fakes TTD=0 and conceals detection lag.

Investigate source revision history, expected partition deadlines, consumer lineage, audit logs, or backward profiling. Where evidence is lacking, report onset as unknown.

### 5.2. Onset Intervals Instead of Guessing a Single Timestamp

If evidence shows **data was healthy at 08:30** and **already corrupted at 08:45**, true onset lies within:

\[
t_{\mathrm{onset}}\in[08{:}30,\ 08{:}45]
\]

An alert at 09:00 implies:

\[
TTD \in [15,\ 30]\text{ minutes}
\]

Never present midpoint 08:37:30 as **fact** unless explicitly documented as an assumption-based estimate. Store `occurrence_lower_at, occurrence_upper_at, onset_confidence` and report ranges rather than fabricating an “exact MTTD”.

### 5.3. Absent Data Differs from Arrived-But-Faulty Data

If a source expects event E1 by deadline 09:00 yet nothing arrives by 09:15:

- **Missing source incident** can anchor onset to the *expected due time* 09:00 **provided** the source manifest/schedule is verified.
- **Rule validity incident** cannot mark payload E1 FAIL before E1 arrives.
- A **consumer staleness incident** may begin at a separate business SLA (e.g., 09:30), not necessarily 09:00.

Choose onset according to **incident class and SLO contract**, not a one-size-fits-all timestamp across every DQ dimension.

### 5.4. Late Manifest Sealing Hides Detection Latency

A detector runs only after the producer sets `sealed=true` at 10:00 for a window due at 09:00; the detector alerts immediately at 10:01. Measured from `sealed_at`, TTD is 1 minute, yet users lost data for 61 minutes.

Track at least **two lags**: source-manifest seal lag vs deadline, and detector latency after readiness. Depending on consumer commitments, end-to-end onset-to-detect includes producer delay.

### 5.5. Predictive Alerts and Early Detection Before Impact

A monitor forecasts a partition will miss its 09:00 SLA at 08:55. This is an **early warning**, not TTD = −5 minutes as if an “incident already happened”. Track separately:

```text
warning_at=08:55
expected_deadline=09:00
incident_occurrence_at=09:00 (if missing at deadline)
incident_detected_at=09:01
lead_time_before_deadline=5 minutes
confirmed TTD=1 minute
```

Early warnings help prevent incidents; measure **prevented incidents, forecast precision, and lead time** separately from occurred incidents.

### 5.6. Distributed Clocks and Timestamp Provenance

`occurred_at` recorded by a source can skew against `recorded_at` in the observability store; late events may also replay old timestamps. Require:

- Normalized UTC instants or `timestamptz`, rendering display time zones separately.
- NTP/clock skew health, source clock quality, and ingest offsets.
- Distinct `occurred_at` (event evidence), `recorded_at` (ledger write), and `observed_at` (detector scan).
- `causality_seq` or source revisions for out-of-order arrivals.
- Explicit policy for negative durations or unknown timestamps — never apply silent `ABS(duration)`.

A negative duration signals a **clock/order/provenance defect** that must quarantine the metric for review, never zero-clamp it to flatter SLOs.

## 6. Detection Design: From Signals to Confirmed Incidents

### 6.1. Detection Channels and Latency Trade-Offs

| Mechanism | What it catches | What it can miss |
| --- | --- | --- |
| **Ingest-time validation** | Bad JSON, missing fields, schema/types. | Completely silent sources sending zero events. |
| **Source manifest reconciliation** | Missing expected keys/partitions, count mismatch. | Unsealed manifests or errors inside the manifest itself. |
| **Rule-based quality monitor** | Completeness, validity, uniqueness, reference/consistency. | Missing rules, unknown applicability, `MISSING` runs. |
| **Drift/anomaly detector** | Distribution shifts, defect spikes, source mix shifts. | Valid business drift, low-rate defects, unknown causes. |
| **Consumer reconciliation** | Curated/consumer version drift or aggregate mismatches. | Identical bugs affecting both source and consumer. |
| **User reports** | Business logic flaws noticed only by domain users. | Slow, dependent on manual feedback loops. |

Each channel carries different latency and provenance. For example, a **rule monitor** scheduled every 30 minutes can lag almost 30 minutes even if evaluation executes in milliseconds. Separate **time from onset to next evaluation**, **evaluation latency**, and **alert delivery latency** to optimize the true bottleneck.

### 6.2. The First Signal Is Not Necessarily Conclusive

A distribution drift alarm at 09:00 might stem from an approved promotion campaign, whereas proof of missing source keys only arrives at 09:20. Store:

```text
first_suspected_at = 09:00
first_actionable_detected_at = 09:20
confirmed_at = 09:30
signal_types = [DISTRIBUTION_DRIFT, SOURCE_KEY_GAP]
evidence = [source manifest, campaign schedule, row-level checks]
```

Organizations must specify **which milestone defines `detected_at`**. Counting every raw drift tick lowers MTTD at the cost of false alarms; waiting until full confirmation conflates TTD with TTC and hides detector performance. Track **suspected / actionable_detected / confirmed** separately under a versioned policy.

### 6.3. Distinguish Data Defects from Checker Outages

A rule worker timeout may raise an alert at 09:07. This proves **evaluation availability failed**, not that source data is corrupt. Conversely, an unexecuted check can conceal 200 bad rows. Dashboards require:

- `expected_rule_instances` and `executed_rule_instances`.
- `PASS/FAIL/U/verified_NA/MISSING/STALE`.
- `first_missing_evaluation_at` and `time_to_restore_measurement`.
- Independent `source expected/received`.
- Health of rule catalogs, reference readiness, and metric collection itself.

Once the evaluator recovers, it may uncover a **previously hidden DQ incident**. Where source evidence pins earlier defect onset, calculate the DQ incident’s TTD from true onset to detection, not from evaluator restart.

### 6.4. Alert Grouping and Duplication

A producer sending an invalid `currency` breaks 50,000 rule evaluations and emits waves of alerts. If the ticketing system creates 50,000 incidents, `mean_time_to_confirm` and `MTTR` skew toward row counts; conversely, collapsing all `CURRENCY` errors across every tenant into one ticket hides independent outages.

Example grouping policy:

```text
correlation_key =
  environment + tenant_scope + source_system
  + root_failure_fingerprint
  + impacted_source_window_group
  + source_version

do not group solely by:
  rule_id, document_id or human-readable error text
```

Keep `alert_id` for alert counts and `incident_id` for incident counts. An alert deduplicated/merged into an open incident must retain `first_seen_at`, evidence sources, and impacted scope; never erase history to artificially shrink TTD.

### 6.5. Detector Precision and Recall

Given an independently reviewed truth set:

| Ground truth | Alert fired | No alert |
| --- | --- | --- |
| Real issue present | TP | FN |
| No real issue | FP | TN |

\[
\mathrm{precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{recall}=\frac{TP}{TP+FN}
\]

For **trustworthy MTTD**, a detector must catch real defects early while controlling false alarms. A monitor firing 100 alerts/day with 99 false alarms might boast low TTD on 1 real issue while imposing massive **triage verification cost**. Conversely, a silent monitor has 0 false alarms yet fails completely if it misses real incidents. Never claim recall without truth-reviewed non-alert periods.

### 6.6. Provisional Alerts Before Source Completeness Proof

A source expects 1,000 messages, 800 arrived, and the producer manifest is unsealed. Emitting `SOURCE_INCOMPLETE_PROVISIONAL` can kick off investigation early, yet **must not assert confirmed DQ FAIL** lacking proof. After manifest seal and deadline, if 200 remain absent, update the incident with evidence, record `confirmed_at`, and trigger remediation.

This leaves TTC non-zero even when detection worked well — that cost reflects **evidence confirmation**, not necessarily poor detection.

## 7. Confirming Incidents: Verifying Before Closing or Wasting Time

### 7.1. Triage Classification Matrix

| Signal | What to confirm | Operational outcome |
| --- | --- | --- |
| `count_expected=1000, received=800` | Is source manifest sealed and keyspace verified? | Confirmed missing source vs pending/U. |
| `customer reference JOIN NULL` | Was reference snapshot complete for tenant/keyspace/as-of? | Confirmed orphan/FAIL vs U. |
| `amount_vnd < 0` | Is this a SALE or a valid REFUND? | Confirmed validity FAIL vs business exception. |
| `duplicate order_id` | Is grain order or event/CDC revision? | DQ duplicate vs multiple legitimate events. |
| `large PSI` | Source mix, campaign, schema shift, or arrival completeness? | Drift needing investigation; not automatic DQ FAIL. |
| `job timeout` | Did decision commit before client missed ACK? | Infra incident, `MISSING_RESULT`, or already committed. |
| `consumer stale` | Required consumer list and authoritative decision version? | Confirmed downstream consistency lag. |

An incident can achieve **confirmed product availability impact** even before data root cause is known. Separate `CONFIRMED_IMPACT` from `ROOT_CAUSE_VERIFIED`; do not block confirmation while awaiting full RCA.

### 7.2. Minimum Confirmation Evidence

A real incident record should capture:

```yaml
incident_id: "INC-101"
confirmation:
  incident_classification: "CONFIRMED_DATA_QUALITY"
  occurred_from: "2026-12-10T09:00:00+07:00"
  detection_signal_ref: "alert-source-gap-009"
  source_manifest_ref: "manifest-S12"
  expected_partition: "p02"
  observed_partition: null
  source_sealed: true
  manifest_integrity_verified: true
  confirmed_at: "2026-12-10T09:16:00+07:00"
  confirmed_by: "sales-data-steward"
  rule_id: "EXPECTED_SOURCE_PARTITIONS_PRESENT"
  rule_version: "v3"
  evidence_ref: "restricted-proof-INC-101"
```

**IDs are illustrative.** `manifest_integrity_verified=true` reflects independent verification of manifest signatures/checkpoints, not YAML self-attestation. For personal or financial records, store evidence metadata and ACL-guarded locators without printing raw payloads or PII into tickets.

### 7.3. Class-Specific Confirmation Workflows

For missing source data:

1. Check expected source windows/partitions committed by the producer.
2. Inspect receipt/offset ledgers, detect gaps, and check unexpected keys.
3. Verify cutoffs, watermarks, and retroactive restatements.
4. Identify affected data products and consumers.
5. Record `confirmed_at` and evidence; keep pending if source proof is incomplete.

For reference data:

1. Check key namespace/tenant, source revision, and event as-of time.
2. Check registry completeness/CDC watermark and valid-time intervals.
3. Distinguish `NOT_FOUND_WITH_READY_REFERENCE` from `NOT_FOUND_REFERENCE_NOT_READY`.
4. Confirm impact and pin reference snapshot version.

For accuracy:

1. Select an authoritative independent truth source.
2. Match grain, unit/currency, FX version, and rounding rules.
3. Verify sampling design if auditing subsets; avoid generalizing from biased samples.
4. Confirm defect, scope, and reviewer evidence.

### 7.4. Time to Confirm Includes Waiting for Evidence

`TTC` can grow because producer manifests arrive late or documentation verification takes time. To diagnose bottlenecks, split:

```text
alert_to_first_triage
triage_to_source_manifest_ready
triage_to_reference_ready
time_waiting_for_business_owner
verification_compute_duration
decision_recording_lag
```

Do not blame all of TTC on on-call responders. If 60 minutes of TTC came from an **unsealed reference snapshot**, prioritize reference readiness rather than pressuring engineers to “ack faster”.

### 7.5. Misclassification: False Alarms and Reclassifications

An alert initially marked `UNDER_REVIEW` may transition to `FALSE_ALARM_DISMISSED` because the source delivered legitimately under an approved schedule change. Record:

- `detected_at`, `dismissed_at`, and reason `VALID_BUSINESS_EXCEPTION`.
- Evidence of the approved exception/calendar change/contract version.
- Reviewer and approval authority.
- Impact on detector rules (does threshold/schedule generation need tuning?).

**Never score a false alarm as a “DQ incident resolved in 0 minutes”.** If a dismissed alert later turns out to be a genuine defect, emit an audited **classification correction** and new metric revision without erasing old labels silently.

### 7.6. Do Not Equate “Confirmed” with “Root Cause Known”

For instance, a revenue dashboard diverges 5% from the ledger with full proof → **impact is confirmed** even before isolating whether the bug is FX conversion, duplicate joins, or source corrections. Separate milestones:

```text
confirmed_impact_at
suspected_root_cause_at
verified_root_cause_at
fix_approved_at
```

Delaying `confirmed_at` until root cause is solved artificially inflates TTC and obscures early impact triage.

## 8. Resolution: Containment, Correction, Verification, and Consumer Recovery

### 8.1. One Defect Has Multiple “Done” States

A batch source delivers 200 faulty records:

| Action | Meaning | What must NOT be inferred |
| --- | --- | --- |
| Block publish at 09:20 | Halts spreading new faulty data. | The 200 records are repaired. |
| Send source revision 2 at 09:45 | Producer delivers correction. | Parser/rules/consumers ingested it. |
| Backfill staging at 09:55 | Transform re-ran. | Full manifest/quality checks passed. |
| Verified data DQ at 10:05 | Scope passes per evidence & rule version. | Consumers/dashboards refreshed. |
| Consumer applied at 10:12 | Required destinations align on revision. | Historical SLA breach disappeared. |
| RCA approved at 11:30 | Incident holds prevention actions. | Cannot reopen afterward. |

A **fix patch** without validation evidence is a **candidate correction**, not resolution. A replay job exiting with code 0 does not prove all expected keys arrived or downstream outputs updated.

### 8.2. Conditions for Verified Resolution in DATA_QUALITY

Minimally:

1. Expected impacted scope holds a verified manifest/source checkpoint; never rely on received-only denominators.
2. Current authoritative source revisions are pinned without mixing versions.
3. Mandatory DQ checks ran **against the right rules/snapshots with stored evidence**.
4. Zero remaining confirmed FAILs in repair scope, or explicit owner-approved waivers.
5. Mandatory U/MISSING outcomes carry owners and closure policies; **never convert U/M to PASS/N/A**.
6. Post-replay uniqueness/idempotency verified so logical effects do not duplicate.
7. Cross-layer reconciliation across source, staging, curated, and required data products passes.
8. Record `verified_resolved_at` from **evaluation verification time**, not ticket closure clicks.

An incident closed under an approved waiver moves to **RISK_ACCEPTED** per governance while **preserving the original rule FAIL**; never label it “remediation succeeded” if underlying data remains invalid.

### 8.3. Measuring Source Fix Speed vs Recheck-System Speed

`TTSourceFix` captures producer turnaround; `TTValidation` captures pipeline, manifest, reference, and recheck waits. Teams improve TTVR via two distinct levers:

- Pushing validation upstream to sources before producers publish.
- Automating reprocessing, eliminating queue lag, and cutting evidence/approval wait times.

Scoring the DQ team under one catch-all MTTR misattributes producer and consumer delays. Stage-level breakdowns assign accountability cleanly.

### 8.4. Consumer Recovery: The Commonly Forgotten Step

The decision ledger passed v2, yet the BI mart still serves v1. Confirming consumer recovery requires checking all required targets:

```text
required_consumers = [finance_mart, order_search, fraud_view]
authoritative_decision_version = 2

finance_mart.applied_version = 2
order_search.applied_version = 2
fraud_view.applied_version = 1

consumer_recovered = false
```

Do not stop **end-to-end recovery** tracking while any mandatory consumer remains stale. Version `required_consumer_set_version` with effective times: adding a new consumer after an incident must not retroactively stretch TTER without policy restatement.

### 8.5. Replay/Backfill and Idempotency

A new source revision may arrive multiple times under at-least-once delivery. Verify:

- Stable keys `(tenant,source,event_id,source_revision)`.
- Monotonic `decision_version` and `applied_version`.
- Idempotent upsert/outbox/inbox semantics; replays never double-count monetary amounts.
- Append-only audit logs preserving prior source/decision versions.
- Rebuilding affected aggregates at matching business grain and cutoff.

**A pipeline that “fixes data” while creating duplicate effects has not finished remediation.** Accuracy and consistency require reconciling against independent truth/control totals, not merely checking job exit codes.

### 8.6. Mitigation Can Happen Before Confirmation

To stop spreading sensitive PII or wrong payments, on-call may **quarantine preemptively on high-risk signals** before final proof. Record actual `mitigated_at` with `mitigation_basis=PRECAUTIONARY`; never massage timestamps afterward to force confirmation ahead of mitigation.

If `confirmed→mitigated` yields a negative duration here, **do not apply it blindly**; measure `detected→containment` consistently across the cohort. Never take `ABS()` or `max(0,duration)` to hide negative intervals.

### 8.7. Reopens and Sustained Recovery

Checks pass at 10:05, yet fresh arrivals fail identically at 10:30; if caused by the same unresolved root cause, reopen the incident or spawn a new episode per policy. Track:

```text
first_verified_resolution_at
reopened_at
final_verified_resolution_at
sustained_stable_window_minutes
reopen_count / reopen_rate
number_of_fix_attempts
```

Preserve `first_verified_resolution_at` to expose **false fixes/relapses**. Reporting only first resolution flatters metrics; reporting only final sustained resolution must disclose open/censored cases and policy definitions.

### 8.8. Historical Timeliness Cannot Be “Cured” by Backfill

If valid data arrives 60 minutes past deadline, **current completeness** reaches 100%, yet **historical timeliness** remains FAIL. Dashboards need separate series:

```text
current_dataset_completeness = PASS after backfill
historical_arrival_sla = FAIL for the original deadline
incident_verified_resolution = 10:05
incident_end_to_end_recovery = 10:12
```

Never erase historical SLA breaches once data recovers; emit metric revisions reflecting corrected current state while preserving original deadline as-ofs.

## 9. PostgreSQL: Incident Model and Immutable Transition Ledger

The SQL below illustrates **PostgreSQL**. Tables are pedagogical and do not replace every production constraint or transaction boundary. Separating **incidents**, **episodes**, and **transition events** preserves milestones across reopens. Timestamps use `timestamptz`; sample literals show local offsets for readability while PostgreSQL stores UTC instants.

### 9.1. Incident Registry and Linked Policies

```sql
CREATE SCHEMA IF NOT EXISTS dq_incident;

CREATE TABLE dq_incident.incidents (
    incident_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    incident_family text NOT NULL,
    classification text NOT NULL CHECK (
        classification IN (
            'CONFIRMED_DQ',
            'CONFIRMED_PIPELINE',
            'CONFIRMED_REFERENCE',
            'FALSE_ALARM',
            'UNDER_REVIEW'
        )
    ),
    severity text NOT NULL,
    grouping_policy_version text NOT NULL,
    detection_policy_version text NOT NULL,
    source_manifest_ref text,
    created_at timestamptz NOT NULL
);
```

`classification` is a current projection requiring versioned/evidenced classification history on changes. Changing grouping policies alters incident counts; never compare raw counts/trends across grouping versions without qualification.

### 9.2. Each Episode Tracks Independent Onset and Confidence

```sql
CREATE TABLE dq_incident.episodes (
    incident_id text NOT NULL
        REFERENCES dq_incident.incidents(incident_id),
    episode_no integer NOT NULL CHECK (episode_no >= 1),
    occurrence_lower_at timestamptz,
    occurrence_upper_at timestamptz,
    onset_quality text NOT NULL CHECK (
        onset_quality IN ('EXACT','BOUNDED','UNKNOWN')
    ),
    onset_evidence_ref text,
    source_snapshot_id text,
    reference_snapshot_id text,
    PRIMARY KEY (incident_id, episode_no),
    CHECK (
        (
            onset_quality = 'UNKNOWN'
            AND occurrence_lower_at IS NULL
            AND occurrence_upper_at IS NULL
        )
        OR
        (
            onset_quality IN ('EXACT','BOUNDED')
            AND occurrence_lower_at IS NOT NULL
            AND occurrence_upper_at IS NOT NULL
            AND occurrence_lower_at <= occurrence_upper_at
        )
    ),
    CHECK (
        onset_quality <> 'EXACT'
        OR occurrence_lower_at = occurrence_upper_at
    )
);
```

For `BOUNDED` onsets, preserve **lower/upper bounds** without guessing from detection. Whenever new source/reference evidence revises onset, record an **onset evidence/version revision** rather than mutating historical columns silently. Our lab uses `EXACT` onsets for the 4 confirmed incidents and `UNKNOWN` for the false alarm.

### 9.3. Append-Only Stage Events

```sql
CREATE TABLE dq_incident.stage_events (
    incident_id text NOT NULL,
    episode_no integer NOT NULL,
    event_seq integer NOT NULL CHECK (event_seq >= 1),
    transition_id text NOT NULL UNIQUE,
    stage text NOT NULL CHECK (
        stage IN (
            'DETECTED',
            'ACKNOWLEDGED',
            'CONFIRMED',
            'MITIGATED',
            'SOURCE_CORRECTED',
            'REVALIDATION_STARTED',
            'VERIFIED_RESOLVED',
            'CONSUMER_RECOVERED',
            'FALSE_ALARM_DISMISSED',
            'REOPENED',
            'VALIDATION_FAILED'
        )
    ),
    occurred_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL,
    actor_type text NOT NULL,
    evidence_ref text,
    reason_code text,
    PRIMARY KEY (incident_id, episode_no, event_seq),
    FOREIGN KEY (incident_id, episode_no)
        REFERENCES dq_incident.episodes (
            incident_id, episode_no
        )
);

CREATE INDEX incident_stage_by_time
ON dq_incident.stage_events (
    incident_id, episode_no, stage, occurred_at
);
```

**`event_seq` defines authoritative transition order**; `occurred_at` records evidenced event time, and `recorded_at` records ledger persistence time. Delayed events can carry a later `recorded_at` yet an earlier `occurred_at`. Never infer stage order solely from `recorded_at` or `MIN(timestamp)` across reopens/corrections without causal ordering.

### 9.4. Impact Scope and Closure Evidence

```sql
CREATE TABLE dq_incident.impact_scope (
    incident_id text NOT NULL,
    scope_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_window_id text,
    data_product text NOT NULL,
    expected_population bigint CHECK (
        expected_population >= 0
    ),
    confirmed_affected bigint CHECK (
        confirmed_affected >= 0
    ),
    unassessable_count bigint CHECK (
        unassessable_count >= 0
    ),
    source_manifest_ref text,
    rule_set_version text,
    impact_snapshot_version text NOT NULL,
    PRIMARY KEY (incident_id, scope_id),
    FOREIGN KEY (incident_id)
        REFERENCES dq_incident.incidents(incident_id)
);
```

One incident may impact multiple `data_product`s and source windows. `confirmed_affected` cannot necessarily be summed across products because the same logical event can flow into multiple downstream outputs. Counting total affected company-wide events requires grain alignment and key deduplication.

### 9.5. Evidence and Invariants Not Enforced by DDL Alone

Production systems additionally enforce:

- Immutability of historical stage events; append approved correction/retraction events instead of `UPDATE`/`DELETE`.
- `transition_id` as an idempotency key so retries after commit never duplicate transitions.
- `CONFIRMED` transitions require evidence, source/reference readiness, and policy-approved reviewers.
- `VERIFIED_RESOLVED` validates actual rule/source/consumer scopes and evidence artifacts, not merely string status.
- No episode may have two primary `DETECTED` roots without an explicit correction/rollback protocol.
- `event_seq`, causal ordering, and fencing controlled by a trusted event writer.
- Dedicated audit ledgers for classification changes, stage/metric policy versions, and source snapshots.

If an on-call responder emits `VERIFIED_RESOLVED` prior to consumer sync, store **verified data-layer resolution** while keeping `CONSUMER_RECOVERED` gated on separate consumer receipts/proof.

### 9.6. Metric Snapshots and Result Versioning

```sql
CREATE TABLE dq_incident.metric_snapshots (
    metric_id text NOT NULL,
    metric_definition_version text NOT NULL,
    report_scope text NOT NULL,
    as_of_cutoff timestamptz NOT NULL,
    metric_revision bigint NOT NULL
        CHECK (metric_revision >= 1),
    eligible_count bigint NOT NULL
        CHECK (eligible_count >= 0),
    unknown_onset_count bigint NOT NULL
        CHECK (unknown_onset_count >= 0),
    unresolved_count bigint NOT NULL
        CHECK (unresolved_count >= 0),
    value_seconds numeric(24,3),
    numerator_seconds numeric(28,3),
    denominator_count bigint,
    evidence_ref text NOT NULL,
    calculated_at timestamptz NOT NULL,
    PRIMARY KEY (
        metric_id, metric_definition_version, report_scope,
        as_of_cutoff, metric_revision
    )
);
```

Never store bare “MTTR=40”: persist cohort, counts, cutoff timestamp, definition version, unknown/censored counts, and evidence. Recomputing history after late detections or onset revisions emits a new `metric_revision` linked to the prior one so trend lines do not shift silently.

## 10. PostgreSQL: Fixture of Five Alerts with Four Real Incidents

The fixture below is **synthetic test data**, not real operational records. All timestamps fall on Dec 10, 2026 in `+07`. Three incidents recover, one confirmed incident stays open, and one alert is dismissed as a false alarm.

### 10.1. Creating Five Incidents and Episodes

```sql
INSERT INTO dq_incident.incidents (
    incident_id, tenant_id, source_system,
    incident_family, classification,
    severity, grouping_policy_version,
    detection_policy_version, source_manifest_ref,
    created_at
) VALUES
('INC-101','T1','SALES_A','SOURCE_MISSING',
 'CONFIRMED_DQ','SEV2','g-v1','det-v1','manifest-S12',
 '2026-12-10 09:07:00+07'),
('INC-102','T1','ERP_A','INVALID_JSON',
 'CONFIRMED_DQ','SEV3','g-v1','det-v1','manifest-E20',
 '2026-12-10 09:35:00+07'),
('INC-103','T1','REF_A','REFERENCE_LAG',
 'CONFIRMED_REFERENCE','SEV2','g-v1','det-v1','registry-R9',
 '2026-12-10 09:45:00+07'),
('INC-104','T1','SALES_A','DRIFT_WARNING',
 'FALSE_ALARM','SEV4','g-v1','det-v1','campaign-C4',
 '2026-12-10 11:00:00+07'),
('INC-105','T1','SALES_B','SOURCE_MISSING',
 'CONFIRMED_DQ','SEV2','g-v1','det-v1','manifest-SB8',
 '2026-12-10 11:12:00+07');

INSERT INTO dq_incident.episodes (
    incident_id, episode_no,
    occurrence_lower_at, occurrence_upper_at,
    onset_quality, onset_evidence_ref, source_snapshot_id
) VALUES
('INC-101',1,'2026-12-10 09:00:00+07',
 '2026-12-10 09:00:00+07',
 'EXACT','manifest-S12-due-time','orders-S12'),
('INC-102',1,'2026-12-10 09:30:00+07',
 '2026-12-10 09:30:00+07',
 'EXACT','source-revision-E20','erp-E20'),
('INC-103',1,'2026-12-10 09:40:00+07',
 '2026-12-10 09:40:00+07',
 'EXACT','reference-slo-R9','reference-R9'),
('INC-104',1,NULL,NULL,
 'UNKNOWN',NULL,'orders-S12'),
('INC-105',1,'2026-12-10 11:00:00+07',
 '2026-12-10 11:00:00+07',
 'EXACT','manifest-SB8-due-time','orders-SB8');
```

Assuming `EXACT` onset relies on the **fixture’s verified evidence sources**. In production, a missing source might only yield a bounded onset interval if schedules shifted; update evidence/quality per policy rather than flipping flags alone.

### 10.2. Generating Stage Events from Offsets and Base Timestamps

Each `minutes_after_detection` offset is measured from its incident’s `detected_at`. This avoids typing 27 timestamps manually and enables deterministic verification.

```sql
WITH baseline(incident_id, detected_at) AS (
    VALUES
      ('INC-101',
       '2026-12-10 09:07:00+07'::timestamptz),
      ('INC-102',
       '2026-12-10 09:35:00+07'::timestamptz),
      ('INC-103',
       '2026-12-10 09:45:00+07'::timestamptz),
      ('INC-104',
       '2026-12-10 11:00:00+07'::timestamptz),
      ('INC-105',
       '2026-12-10 11:12:00+07'::timestamptz)
),
stage_offsets(incident_id, event_seq, stage,
              minutes_after_detection) AS (
    VALUES
      ('INC-101',1,'DETECTED',0),
      ('INC-101',2,'ACKNOWLEDGED',3),
      ('INC-101',3,'CONFIRMED',9),
      ('INC-101',4,'MITIGATED',13),
      ('INC-101',5,'SOURCE_CORRECTED',38),
      ('INC-101',6,'VERIFIED_RESOLVED',58),
      ('INC-101',7,'CONSUMER_RECOVERED',65),

      ('INC-102',1,'DETECTED',0),
      ('INC-102',2,'ACKNOWLEDGED',3),
      ('INC-102',3,'CONFIRMED',6),
      ('INC-102',4,'MITIGATED',15),
      ('INC-102',5,'SOURCE_CORRECTED',25),
      ('INC-102',6,'VERIFIED_RESOLVED',35),
      ('INC-102',7,'CONSUMER_RECOVERED',40),

      ('INC-103',1,'DETECTED',0),
      ('INC-103',2,'ACKNOWLEDGED',3),
      ('INC-103',3,'CONFIRMED',8),
      ('INC-103',4,'MITIGATED',20),
      ('INC-103',5,'SOURCE_CORRECTED',45),
      ('INC-103',6,'VERIFIED_RESOLVED',50),
      ('INC-103',7,'CONSUMER_RECOVERED',60),

      ('INC-104',1,'DETECTED',0),
      ('INC-104',2,'ACKNOWLEDGED',2),
      ('INC-104',3,'FALSE_ALARM_DISMISSED',10),

      ('INC-105',1,'DETECTED',0),
      ('INC-105',2,'ACKNOWLEDGED',3),
      ('INC-105',3,'CONFIRMED',8)
)
INSERT INTO dq_incident.stage_events (
    incident_id, episode_no, event_seq, transition_id,
    stage, occurred_at, recorded_at,
    actor_type, evidence_ref, reason_code
)
SELECT
    s.incident_id,
    1,
    s.event_seq,
    s.incident_id || '-T-' || s.event_seq::text,
    s.stage,
    b.detected_at
        + s.minutes_after_detection * INTERVAL '1 minute',
    b.detected_at
        + s.minutes_after_detection * INTERVAL '1 minute'
        + INTERVAL '10 seconds',
    CASE WHEN s.stage = 'ACKNOWLEDGED'
         THEN 'HUMAN' ELSE 'TRUSTED_WORKFLOW' END,
    'evidence-' || s.incident_id || '-'
        || s.event_seq::text,
    'FIXTURE_' || s.stage
FROM stage_offsets AS s
JOIN baseline AS b USING (incident_id);
```

This section uses **one episode** per incident, allowing queries to take the first stage timestamp. Production systems supporting `REOPENED`, multiple retries, and correction events must select authoritative transitions by `episode_no, event_seq, decision_version` rather than blindly aggregating `MIN(stage_time)` across episodes.

### 10.3. Expected Timeline Table After INSERT

| Incident | Onset | Detect | Ack | Confirm | Mitigate | Source corrected | Verified | Consumer recovered |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| INC-101 | 09:00 | 09:07 | 09:10 | 09:16 | 09:20 | 09:45 | 10:05 | 10:12 |
| INC-102 | 09:30 | 09:35 | 09:38 | 09:41 | 09:50 | 10:00 | 10:10 | 10:15 |
| INC-103 | 09:40 | 09:45 | 09:48 | 09:53 | 10:05 | 10:30 | 10:35 | 10:45 |
| INC-104 | — | 11:00 | 11:02 | *False alarm 11:10* | — | — | — | — |
| INC-105 | 11:00 | 11:12 | 11:15 | 11:20 | — | — | **Open at 12:00** | — |

**Never replace blanks with 0 minutes.** INC-104 is a dismissed false alarm; INC-105 lacks a verified end time. Neither enters the completed `confirmed→verified` duration set, yet both remain in denominators of alert and pending metrics.

### 10.4. Recording Independent Impact Scope

```sql
INSERT INTO dq_incident.impact_scope (
    incident_id, scope_id, tenant_id, source_system,
    source_window_id, data_product,
    expected_population, confirmed_affected,
    unassessable_count, source_manifest_ref,
    rule_set_version, impact_snapshot_version
) VALUES
('INC-101','orders-curated-W09','T1','SALES_A','W09',
 'orders_curated',1000,200,0,'manifest-S12','dq-rules-v4','S12'),
('INC-102','erp-parser-W09','T1','ERP_A','W09',
 'invoice_staging',500,20,0,'manifest-E20','dq-rules-v4','E20'),
('INC-103','customer-reference-W09','T1','REF_A','W09',
 'customer_enrichment',800,0,80,'registry-R9','dq-rules-v4','R9'),
('INC-105','orders-curated-W11','T1','SALES_B','W11',
 'orders_curated',600,140,0,'manifest-SB8','dq-rules-v4','SB8');
```

INC-103 has 80 **unassessable** records due to reference lag without proving 80 records are actually corrupted. The reference-availability incident is confirmed, while row-level referential outcomes remain U. Setting `confirmed_affected=0` means **zero invalid rows confirmed**, not “zero impact from reference lag”.

## 11. PostgreSQL: Reconstructing Timelines and Validating Milestones

### 11.1. Projecting One Episode Timeline from the Event Ledger

```sql
WITH timeline AS (
    SELECT
        c.incident_id,
        p.episode_no,
        c.incident_family,
        c.classification,
        c.severity,
        p.onset_quality,
        p.occurrence_lower_at,
        p.occurrence_upper_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'DETECTED'
        ) AS detected_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'ACKNOWLEDGED'
        ) AS acknowledged_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'CONFIRMED'
        ) AS confirmed_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'MITIGATED'
        ) AS mitigated_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'SOURCE_CORRECTED'
        ) AS source_corrected_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'VERIFIED_RESOLVED'
        ) AS verified_resolved_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'CONSUMER_RECOVERED'
        ) AS consumer_recovered_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.stage = 'FALSE_ALARM_DISMISSED'
        ) AS false_alarm_dismissed_at
    FROM dq_incident.incidents AS c
    JOIN dq_incident.episodes AS p
      ON p.incident_id = c.incident_id
    LEFT JOIN dq_incident.stage_events AS e
      ON e.incident_id = p.incident_id
     AND e.episode_no = p.episode_no
    GROUP BY
        c.incident_id, p.episode_no,
        c.incident_family, c.classification,
        c.severity, p.onset_quality,
        p.occurrence_lower_at, p.occurrence_upper_at
)
SELECT
    incident_id, episode_no, classification, severity,
    occurrence_lower_at, detected_at,
    acknowledged_at, confirmed_at,
    mitigated_at, source_corrected_at,
    verified_resolved_at, consumer_recovered_at,
    false_alarm_dismissed_at
FROM timeline
ORDER BY incident_id, episode_no;
```

`MIN(FILTER)` works here because the **fixture has at most one meaningful transition per stage per episode**. Production must resolve the authoritative `event_seq`, handling corrections, reopens, and retractions without assuming `MIN` always represents valid state.

### 11.2. Detecting Negative Durations or Invalid Milestone Order

Reuse the `timeline` CTE from Section 11.1 and replace the final `SELECT`:

```sql
SELECT
    incident_id,
    CASE
      WHEN detected_at IS NULL
        THEN 'DETECTION_NOT_RECORDED'
      WHEN onset_quality = 'EXACT'
       AND detected_at < occurrence_lower_at
        THEN 'DETECTION_BEFORE_ONSET_REVIEW'
      WHEN acknowledged_at IS NOT NULL
       AND acknowledged_at < detected_at
        THEN 'ACK_BEFORE_DETECTION_REVIEW'
      WHEN confirmed_at IS NOT NULL
       AND confirmed_at < detected_at
        THEN 'CONFIRM_BEFORE_DETECTION_REVIEW'
      WHEN verified_resolved_at IS NOT NULL
       AND confirmed_at IS NULL
        THEN 'VERIFIED_WITHOUT_CONFIRM_REVIEW'
      WHEN verified_resolved_at IS NOT NULL
       AND verified_resolved_at < confirmed_at
        THEN 'NEGATIVE_VERIFICATION_DURATION_REVIEW'
      WHEN consumer_recovered_at IS NOT NULL
       AND verified_resolved_at IS NULL
        THEN 'CONSUMER_RECOVERY_WITHOUT_VERIFY_REVIEW'
      ELSE 'TIMELINE_BASIC_CHECK_PASS'
    END AS timeline_health
FROM timeline
ORDER BY incident_id;
```

The query does not force ordering between **mitigation** and confirmation because precautionary containment can precede confirmation under risk policy. Likewise, `FALSE_ALARM` lacks `CONFIRMED`. Add per-class rules in production; absent mandatory transitions must fail stage-coverage checks rather than silently passing.

### 11.3. Checking Missing Stages by Classification

```sql
WITH summary AS (
    SELECT
        c.incident_id,
        c.classification,
        BOOL_OR(e.stage = 'DETECTED') AS has_detected,
        BOOL_OR(e.stage = 'ACKNOWLEDGED') AS has_ack,
        BOOL_OR(e.stage = 'CONFIRMED') AS has_confirm,
        BOOL_OR(
            e.stage = 'FALSE_ALARM_DISMISSED'
        ) AS has_false_dismissal
    FROM dq_incident.incidents AS c
    LEFT JOIN dq_incident.stage_events AS e
      ON e.incident_id = c.incident_id
     AND e.episode_no = 1
    GROUP BY c.incident_id, c.classification
)
SELECT
    incident_id,
    classification,
    CASE
      WHEN has_detected IS DISTINCT FROM true
        THEN 'MISSING_DETECTION'
      WHEN classification IN (
           'CONFIRMED_DQ',
           'CONFIRMED_PIPELINE',
           'CONFIRMED_REFERENCE'
      )
       AND has_confirm IS DISTINCT FROM true
        THEN 'MISSING_CONFIRMATION'
      WHEN classification = 'FALSE_ALARM'
       AND has_false_dismissal IS DISTINCT FROM true
        THEN 'MISSING_FALSE_ALARM_PROOF'
      ELSE 'BASIC_STAGES_PRESENT'
    END AS stage_coverage
FROM summary
ORDER BY incident_id;
```

Fixture output: all five incidents report `BASIC_STAGES_PRESENT`. INC-105 is unresolved yet not a **missing incident record**; it is **open/censored**, requiring pending-age and escalation tracking. Production needs complete expected stage rules across multi-episodes, reopens, and evidence proofs.

## 12. PostgreSQL: Computing TTD, TTC, Resolution, and Recovery Times

### 12.1. Creating a Timeline View for Independent Queries

To avoid duplicating the CTE from Section 11 in every query, create a view:

```sql
CREATE OR REPLACE VIEW dq_incident.v_episode_timeline AS
SELECT
    c.incident_id,
    p.episode_no,
    c.tenant_id,
    c.source_system,
    c.incident_family,
    c.classification,
    c.severity,
    c.grouping_policy_version,
    c.detection_policy_version,
    p.onset_quality,
    p.occurrence_lower_at,
    p.occurrence_upper_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'DETECTED'
    ) AS detected_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'ACKNOWLEDGED'
    ) AS acknowledged_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'CONFIRMED'
    ) AS confirmed_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'MITIGATED'
    ) AS mitigated_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'SOURCE_CORRECTED'
    ) AS source_corrected_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'VERIFIED_RESOLVED'
    ) AS verified_resolved_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'CONSUMER_RECOVERED'
    ) AS consumer_recovered_at,
    MIN(e.occurred_at) FILTER (
        WHERE e.stage = 'FALSE_ALARM_DISMISSED'
    ) AS false_alarm_dismissed_at
FROM dq_incident.incidents AS c
JOIN dq_incident.episodes AS p
  ON p.incident_id = c.incident_id
LEFT JOIN dq_incident.stage_events AS e
  ON e.incident_id = p.incident_id
 AND e.episode_no = p.episode_no
GROUP BY
    c.incident_id, p.episode_no,
    c.tenant_id, c.source_system,
    c.incident_family, c.classification, c.severity,
    c.grouping_policy_version, c.detection_policy_version,
    p.onset_quality, p.occurrence_lower_at,
    p.occurrence_upper_at;
```

This view serves as a **current interpretation** of the illustrative ledger. With multiple transitions per stage, resolve the state machine’s authoritative stage version and causal sequence rather than treating `MIN(occurred_at)` as final sustained resolution. Production views should parameterize `report_as_of`, `decision_version`, and `episode_no`.

### 12.2. Computing Component Durations Per Incident

```sql
SELECT
    incident_id,
    classification,
    onset_quality,
    CASE
      WHEN onset_quality = 'EXACT'
       AND detected_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (detected_at - occurrence_lower_at)
        ) / 60, 2)
    END AS time_to_detect_min,
    CASE
      WHEN detected_at IS NOT NULL
       AND acknowledged_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (acknowledged_at - detected_at)
        ) / 60, 2)
    END AS time_to_ack_min,
    CASE
      WHEN detected_at IS NOT NULL
       AND confirmed_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (confirmed_at - detected_at)
        ) / 60, 2)
    END AS time_to_confirm_min,
    CASE
      WHEN confirmed_at IS NOT NULL
       AND mitigated_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (mitigated_at - confirmed_at)
        ) / 60, 2)
    END AS time_to_mitigate_min,
    CASE
      WHEN confirmed_at IS NOT NULL
       AND source_corrected_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (source_corrected_at - confirmed_at)
        ) / 60, 2)
    END AS time_to_source_fix_min,
    CASE
      WHEN confirmed_at IS NOT NULL
       AND verified_resolved_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (verified_resolved_at - confirmed_at)
        ) / 60, 2)
    END AS time_confirmed_to_verified_min,
    CASE
      WHEN onset_quality = 'EXACT'
       AND consumer_recovered_at IS NOT NULL
        THEN ROUND(EXTRACT(
            EPOCH FROM (
                consumer_recovered_at - occurrence_lower_at
            )
        ) / 60, 2)
    END AS end_to_end_recovery_min
FROM dq_incident.v_episode_timeline
ORDER BY incident_id, episode_no;
```

Expected results in **minutes**:

| Incident | TTD | TTA | TTC | TTM | Confirm → source fix | Confirm → verified | Onset → consumer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| INC-101 | 7 | 3 | 9 | 4 | 29 | 49 | 72 |
| INC-102 | 5 | 3 | 6 | 9 | 19 | 29 | 45 |
| INC-103 | 5 | 3 | 8 | 12 | 37 | 42 | 65 |
| INC-104 (false alert) | — | 2 | — | — | — | — | — |
| INC-105 (open) | 12 | 3 | 8 | — | — | — | — |

INC-102 confirmed at 09:41, mitigated 09:50 (9 minutes), source fixed 10:00 (19 minutes), verified 10:10 (29 minutes). INC-103 confirmed 09:53, mitigated 10:05 (12 minutes), source fixed 10:30 (37 minutes), verified 10:35 (42 minutes). Cross-check figures against timelines and never operate on timezone-naive input strings.

### 12.3. Means Across the Proper Confirmed Population

```sql
SELECT
    COUNT(*) FILTER (
        WHERE classification IN (
            'CONFIRMED_DQ',
            'CONFIRMED_PIPELINE',
            'CONFIRMED_REFERENCE'
        )
    ) AS confirmed_incidents,
    COUNT(*) FILTER (
        WHERE classification IN (
            'CONFIRMED_DQ',
            'CONFIRMED_PIPELINE',
            'CONFIRMED_REFERENCE'
        )
        AND verified_resolved_at IS NOT NULL
    ) AS verified_resolved_incidents,
    COUNT(*) FILTER (
        WHERE classification IN (
            'CONFIRMED_DQ',
            'CONFIRMED_PIPELINE',
            'CONFIRMED_REFERENCE'
        )
        AND verified_resolved_at IS NULL
    ) AS open_confirmed_incidents,
    COUNT(*) FILTER (
        WHERE classification = 'FALSE_ALARM'
    ) AS verified_false_alarms,
    ROUND(
        AVG(EXTRACT(
            EPOCH FROM (detected_at - occurrence_lower_at)
        ) / 60) FILTER (
            WHERE classification IN (
                'CONFIRMED_DQ',
                'CONFIRMED_PIPELINE',
                'CONFIRMED_REFERENCE'
            )
            AND onset_quality = 'EXACT'
        ), 2
    ) AS mean_time_to_detect_min,
    ROUND(
        AVG(EXTRACT(
            EPOCH FROM (confirmed_at - detected_at)
        ) / 60) FILTER (
            WHERE classification IN (
                'CONFIRMED_DQ',
                'CONFIRMED_PIPELINE',
                'CONFIRMED_REFERENCE'
            )
        ), 2
    ) AS mean_time_to_confirm_min,
    ROUND(
        AVG(EXTRACT(
            EPOCH FROM (
                verified_resolved_at - confirmed_at
            )
        ) / 60) FILTER (
            WHERE classification IN (
                'CONFIRMED_DQ',
                'CONFIRMED_PIPELINE',
                'CONFIRMED_REFERENCE'
            )
            AND verified_resolved_at IS NOT NULL
        ), 2
    ) AS mean_confirmed_to_verified_min,
    ROUND(
        AVG(EXTRACT(
            EPOCH FROM (
                consumer_recovered_at - occurrence_lower_at
            )
        ) / 60) FILTER (
            WHERE classification IN (
                'CONFIRMED_DQ',
                'CONFIRMED_PIPELINE',
                'CONFIRMED_REFERENCE'
            )
            AND onset_quality = 'EXACT'
            AND consumer_recovered_at IS NOT NULL
        ), 2
    ) AS mean_end_to_end_recovery_min
FROM dq_incident.v_episode_timeline
WHERE episode_no = 1;
```

Fixture output:

```text
confirmed_incidents           = 4
verified_resolved_incidents   = 3
open_confirmed_incidents      = 1
verified_false_alarms         = 1
mean_time_to_detect_min       = (7+5+5+12)/4 = 7.25
mean_time_to_confirm_min      = (9+6+8+8)/4 = 7.75
mean_confirmed_to_verified    = (49+29+42)/3 = 40.00
mean_end_to_end_recovery_min  = (72+45+65)/3 = 60.67
```

**40 minutes is not the resolution time of all four confirmed incidents.** It averages only the three verified episodes; INC-105 remains open and may run much longer. Report `open_count`, `age`, SLO compliance, and right-censoring methodology alongside it.

### 12.4. Median, p90, and Tail Latency

```sql
WITH resolved AS (
    SELECT
        incident_id,
        EXTRACT(
            EPOCH FROM (
                verified_resolved_at - confirmed_at
            )
        ) / 60 AS minutes_to_verified
    FROM dq_incident.v_episode_timeline
    WHERE classification IN (
        'CONFIRMED_DQ',
        'CONFIRMED_PIPELINE',
        'CONFIRMED_REFERENCE'
    )
      AND confirmed_at IS NOT NULL
      AND verified_resolved_at IS NOT NULL
)
SELECT
    COUNT(*) AS completed_count,
    ROUND(AVG(minutes_to_verified), 2)
        AS mean_minutes,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY minutes_to_verified
    ) AS median_minutes,
    PERCENTILE_CONT(0.90) WITHIN GROUP (
        ORDER BY minutes_to_verified
    ) AS p90_minutes,
    MAX(minutes_to_verified) AS worst_minutes
FROM resolved;
```

Durations 29, 42, 49 yield **median=42**, mean=40, worst=49. Interpolating p90 from **just three samples** carries wide uncertainty; never cite tiny-sample p90 to claim SLO gains. Segment by severity/source/incident family without shattering dashboards into 1–2 incident micro-cohorts.

### 12.5. Tracking False-Alarm Dismissal and Unconfirmed Cases Separately

```sql
SELECT
    incident_id,
    detected_at,
    false_alarm_dismissed_at,
    ROUND(
        EXTRACT(
            EPOCH FROM (
                false_alarm_dismissed_at - detected_at
            )
        ) / 60, 2
    ) AS minutes_to_dismiss
FROM dq_incident.v_episode_timeline
WHERE classification = 'FALSE_ALARM'
  AND false_alarm_dismissed_at IS NOT NULL;
```

INC-104 took 10 minutes to dismiss. There is 1 false alert out of 5 detected alerts, i.e., **a 20% false-positive alert share on the fully reviewed fixture set**; never extrapolate production precision/recall without truth-reviewed unalerted intervals, under-review alerts, and representative cohorts.

## 13. Open Incidents, SLA Deadlines, and Selection Bias

### 13.1. Right-Censoring: Knowing Wait Time Without Knowing Total Time

At the 12:00 reporting cutoff:

```text
INC-105 onset=11:00, detect=11:12, confirm=11:20
verified_resolved_at = unknown / not happened yet

current_age_from_onset = 60 minutes
time_since_detected = 48 minutes
time_since_confirmed = 40 minutes
```

Never record `TTVR=40` as if INC-105 closed. We only know **if unresolved by cutoff, its true resolution time is at least 40 minutes** (right-censored). Surface **ongoing duration** or censoring-aware survival metrics rather than folding open ages into completed means.

### 13.2. SQL Distinguishing Completed vs Censored at Exact Cutoff

```sql
WITH report AS (
    SELECT
        v.*,
        '2026-12-10 12:00:00+07'::timestamptz
            AS report_cutoff
    FROM dq_incident.v_episode_timeline AS v
    WHERE v.classification IN (
        'CONFIRMED_DQ',
        'CONFIRMED_PIPELINE',
        'CONFIRMED_REFERENCE'
    )
      AND v.confirmed_at <=
          '2026-12-10 12:00:00+07'::timestamptz
)
SELECT
    incident_id,
    confirmed_at,
    verified_resolved_at,
    CASE
      WHEN verified_resolved_at IS NOT NULL
       AND verified_resolved_at <= report_cutoff
        THEN 'OBSERVED_VERIFIED'
      ELSE 'RIGHT_CENSORED_AT_CUTOFF'
    END AS resolution_observation,
    ROUND(
        EXTRACT(
            EPOCH FROM (
                LEAST(
                    COALESCE(verified_resolved_at, report_cutoff),
                    report_cutoff
                ) - confirmed_at
            )
        ) / 60, 2
    ) AS observed_or_lower_bound_minutes
FROM report
ORDER BY incident_id;
```

INC-105 reports `RIGHT_CENSORED_AT_CUTOFF=40 minutes`. The remaining durations 49, 29, 42 are observed endpoints. When incidents reopen after verification, policy/episode logic must designate authoritative endpoints; the demo contains one episode without reopens.

### 13.3. “Mean Over Completed Only” Suffers Selection Bias

When dashboards average only closed incidents, **the longest-running incidents remain open** and drop out of the denominator, creating an optimistic bias. Conversely, substituting open age as final duration **understates** true latency. Sound reporting pairs:

- Completed-only mean/median, **clearly labeled**.
- Open count, age distribution, and worst currently open age.
- Cohort `% resolved within SLO by deadline` scoped strictly to **matured observation windows**.
- For deeper analysis: survival curves/Kaplan–Meier or hazard models **under valid censoring assumptions**, segmentation, and confidence intervals — never as magic cover when incident detection misses cases.
- Track **unknown onsets** and **undetected incidents** via independent truth channels.

### 13.4. SLO Example: Verified Resolution Within 45 Minutes of Confirmation

With `SLO=45 minutes` at cutoff 12:00:

| Incident | Confirmed | Deadline | Verified | Outcome at 12:00 |
| --- | --- | --- | --- | --- |
| INC-101 | 09:16 | 10:01 | 10:05 | Breached (4 min late). |
| INC-102 | 09:41 | 10:26 | 10:10 | Met. |
| INC-103 | 09:53 | 10:38 | 10:35 | Met. |
| INC-105 | 11:20 | 12:05 | None yet | Pending, **not yet due** at cutoff. |

Only three incidents have **matured** by 12:00; two met and one breached → **matured cohort SLO compliance = 2/3 ≈ 66.67%**. Never count INC-105 as “met” while still under deadline, nor as “breached” before 12:05.

### 13.5. SQL Computing SLO Over the Matured Cohort

```sql
WITH scope AS (
    SELECT
        incident_id,
        confirmed_at,
        verified_resolved_at,
        confirmed_at + INTERVAL '45 minutes'
            AS resolution_deadline,
        '2026-12-10 12:00:00+07'::timestamptz
            AS report_cutoff
    FROM dq_incident.v_episode_timeline
    WHERE classification IN (
        'CONFIRMED_DQ',
        'CONFIRMED_PIPELINE',
        'CONFIRMED_REFERENCE'
    )
      AND confirmed_at <=
          '2026-12-10 12:00:00+07'::timestamptz
)
SELECT
    COUNT(*) AS confirmed_as_of_cutoff,
    COUNT(*) FILTER (
        WHERE resolution_deadline <= report_cutoff
    ) AS matured_by_cutoff,
    COUNT(*) FILTER (
        WHERE resolution_deadline <= report_cutoff
          AND verified_resolved_at <= resolution_deadline
    ) AS met_slo,
    COUNT(*) FILTER (
        WHERE resolution_deadline <= report_cutoff
          AND (
              verified_resolved_at IS NULL
              OR verified_resolved_at > resolution_deadline
          )
    ) AS breached_slo,
    COUNT(*) FILTER (
        WHERE resolution_deadline > report_cutoff
          AND verified_resolved_at IS NULL
    ) AS pending_not_due,
    ROUND(
        COUNT(*) FILTER (
            WHERE resolution_deadline <= report_cutoff
              AND verified_resolved_at <= resolution_deadline
        )::numeric
        / NULLIF(
            COUNT(*) FILTER (
                WHERE resolution_deadline <= report_cutoff
            ), 0
        ), 4
    ) AS slo_compliance
FROM scope;
```

Expected: `confirmed=4, matured=3, met=2, breached=1, pending_not_due=1, compliance≈0.6667`. When immature cases finish early ahead of their deadlines, expose a separate `completed_early` metric and cohort policy so operational wins remain visible; scoring the **matured cohort** intentionally prevents immature recent cases from inflating compliance ratios.

### 13.6. The Denominator Extends Beyond Alerted Incidents

MTTD computed strictly across **detected** incidents misses defects that fired **zero alerts**. If truth review or independent source controls uncover 10 genuine incidents while the monitor detected 8, mean TTD over those 8 detections **does not reflect** overall detection effectiveness.

A balanced summary reports:

```text
true_incidents_from_independent_review = 10
detected_by_monitor = 8
missed_or_found_by_other_channel = 2
detector_recall_on_reviewed_scope = 8/10 = 80%
mean_TTD_on_8_detected = ... (state its scope)
unknown_onset_count = ...
```

Never infer detector recall from `COUNT(alerts)`: truth sets require independent evidence and proper sampling. The two undetected incidents have **unobserved detection latency** — never assign 0 or an arbitrary small duration.

### 13.7. Business-Hours SLOs Differ from Wall-Clock SLOs

An issue confirmed Friday 17:50 and resolved Monday 09:10 spans:

- Multiple days in `wall_clock_duration`.
- Only 20 `business_minutes` under an 09:00–18:00 weekday business calendar.

Never use raw `EXTRACT(EPOCH)` for **business-time SLOs** when contracts exclude weekends/holidays. Maintain versioned calendars/working intervals and sum intersections of `[confirmed,resolved)` with active hours. For 24/7 critical incidents, wall-clock remains appropriate; specify policy per severity/service.

### 13.8. What Do Missing Milestones Mean?

| Missing milestone | Interpretation |
| --- | --- |
| Unknown onset | Exclude from exact TTD; preserve unknown/bounded onset. |
| No detection yet truth confirms incident | Undetected incident; track in detection-coverage metrics. |
| Unacknowledged | Open unacknowledged; track age and ACK SLA. |
| Unconfirmed | Under review; exclude from confirmed→verified SLO. |
| Confirmed, unverified | Right-censored/open pending; never record duration 0. |
| Verified, consumer unrecovered | Data-layer resolved while end-to-end recovery remains incomplete. |
| Missing or stale evidence | Metric/decision untrusted; requires re-verification. |

## 14. Metric Contracts, Segmentation, and Temporal Comparability

### 14.1. An Auditable Definition

```yaml
metric_id: "dq.mean_confirmed_to_verified_minutes"
definition_version: "v1"
unit: "minute"
start_stage: "CONFIRMED"
end_stage: "VERIFIED_RESOLVED"
population:
  classification:
    - "CONFIRMED_DQ"
    - "CONFIRMED_PIPELINE"
    - "CONFIRMED_REFERENCE"
  episode_policy: "one_authoritative_episode"
  severity_filter: "all"
aggregation: "mean_of_completed_episodes"
include_open_in_mean: false
report_open_and_censored_separately: true
onset_required: false
time_basis: "wall_clock_utc_instant"
as_of_cutoff: "2026-12-10T12:00:00+07:00"
grouping_policy_version: "g-v1"
evidence_ref: "restricted-metric-proof-RUN1"
```

`mean_of_completed_episodes` explicitly signals a **completed-only mean**, not the true mean of the full cohort including open cases. Matured-cohort SLOs require their own metric ID/definition.

### 14.2. Operationally Meaningful Segmentation

Slice and drill down by:

- `incident_family` (completeness, schema, reference, accuracy, uniqueness, timeliness).
- `severity` and data product/business criticality.
- `source_system`, tenant tier/region (mindful of PII/cardinality).
- `detection_channel` (source manifest vs rules vs consumer vs user reports).
- `time basis` (wall clock vs business calendar).
- `grouping_policy_version` and rule/alert policy version.
- `responsible_team` across source, validator, and consumer stages.
- `source snapshot readiness`, reopens, and validation attempts.

If overall `MTTD` drops because a new period happens to hit an easy-to-detect source while harder sources lose monitoring, you cannot claim detector improvement. Segmentation and per-cohort detection coverage expose mix shifts.

### 14.3. Latency Metrics Differ from Quality and Capacity Metrics

A team with low MTTD yet **60% false alarms** pays heavy triage cost; short TTVR with a **30% reopen rate** indicates shallow fixes; rapid recovery after a 1-hour miss still breaches **historical timeliness SLAs**. Always pair timing metrics with guardrails:

| Timing metric | Quality/capacity guardrail |
| --- | --- |
| TTD | Detector precision/recall, expected window coverage. |
| TTA | Authentic human ACK, alert volume/correlation, shift capacity. |
| TTC | Evidence validity, false-confirmation rate, U pending backlog. |
| TTM | Exposure reduction, blocked consumer count, residual risk. |
| TTVR | Revalidation coverage, reopen rate, source correctness. |
| End-to-end recovery | Applied consumer versions, reconciliation lag, historical SLA breaches. |

### 14.4. Do Not Beautify Trends by Changing Definitions

If Month 1 defines `MTTR=detected→ticket closed` and Month 2 defines `MTTR=confirmed→source corrected`, claiming improvement from 60→30 minutes is **invalid**. Every metric snapshot must lock:

```text
metric_id
definition_version
start_event / end_event
eligible incident cohorts
grouping_policy_version
source_manifest or truth scope
sample_size, completed/open/unknown/censored counts
calculated_at, as_of_cutoff, metric_revision
evidence_ref
```

For genuine comparisons, **restate** both periods under the same definition or plot them as separate series. Never manually tweak historical incident timestamps to improve charts.

### 14.5. Impact Evidence and Timeseries Audits

An incident initially records `confirmed_affected=200`, then post-review uncovers 250 defective rows; store an **impact revision** with updated source evidence. An impact-weighted mean time to repair:

\[
\frac{\sum_i \mathrm{affected}_i \cdot TTVR_i}
{\sum_i \mathrm{affected}_i}
\]

makes sense only when `affected_i` shares one unit, record sets do not overlap, and weighting policies are transparent. Never substitute it silently for unweighted per-incident means, as high-volume outages dominate. Deduplicate logical business keys across products first.

## 15. Java 17: Computing Timelines and Cutoff KPIs Independently

This code uses **standard Java 17** with zero external dependencies. It consumes incidents and stage events for **one authoritative episode** per incident (for brevity), blocks duplicate stage counts, and evaluates a fixed cutoff. Production requires DB/event-ledger adapters, verified evidence, source manifests, multi-episode versioning, distributed clock checks, and versioned metric writers; **this code does not validate underlying evidence trustworthiness on its own**.

### 15.1. Date-Time Modeling with `Instant`

For real timestamps, use `Instant` and `Duration` rather than strings or timezone-less types. Local `09:07+07` equals `02:07Z`. Never compute durations across distributed systems using bare `LocalDateTime`.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class IncidentTimingCollector {

    enum Classification {
        CONFIRMED_DQ, CONFIRMED_PIPELINE,
        CONFIRMED_REFERENCE, FALSE_ALARM, UNDER_REVIEW
    }

    enum Stage {
        DETECTED, ACKNOWLEDGED, CONFIRMED, MITIGATED,
        SOURCE_CORRECTED, VERIFIED_RESOLVED,
        CONSUMER_RECOVERED, FALSE_ALARM_DISMISSED
    }

    record Incident(
        String id,
        Classification classification,
        Instant onset,
        boolean onsetExact
    ) {}

    record Transition(
        String incidentId,
        String transitionId,
        Stage stage,
        Instant occurredAt
    ) {}

    record Step(Stage stage, long minutesAfterDetection) {}

    record Report(
        long detectedAlerts,
        long confirmedIncidents,
        long falseAlarms,
        long verifiedResolved,
        long openConfirmed,
        long maturedSloCases,
        long metSloCases,
        long breachedSloCases,
        long pendingNotDue,
        Double meanTimeToDetectMinutes,
        Double meanTimeToConfirmMinutes,
        Double meanConfirmedToVerifiedMinutes,
        Double meanOnsetToConsumerRecoveryMinutes
    ) {}

    private static final class Average {
        private long count;
        private double sum;

        void add(double sample) {
            if (Double.isNaN(sample)
                    || Double.isInfinite(sample)
                    || sample < 0) {
                throw new IllegalArgumentException(
                    "Invalid duration sample"
                );
            }
            sum += sample;
            count++;
        }

        Double valueOrNull() {
            return count == 0 ? null : sum / count;
        }
    }

    private static boolean isConfirmed(
        Classification classification
    ) {
        return classification == Classification.CONFIRMED_DQ
            || classification == Classification.CONFIRMED_PIPELINE
            || classification == Classification.CONFIRMED_REFERENCE;
    }

    private static Instant required(
        Map<Stage, Instant> timeline,
        Stage stage,
        String incidentId
    ) {
        Instant value = timeline.get(stage);
        if (value == null) {
            throw new IllegalStateException(
                "Missing " + stage + " for " + incidentId
            );
        }
        return value;
    }

    private static double minutesBetween(
        Instant from,
        Instant to
    ) {
        long milliseconds = Duration.between(
            from, to
        ).toMillis();
        if (milliseconds < 0) {
            throw new IllegalStateException(
                "Negative duration: investigate clock/evidence"
            );
        }
        return milliseconds / 60_000.0;
    }

    public static Report summarize(
        List<Incident> cases,
        List<Transition> events,
        Instant reportCutoff,
        Duration verifiedResolutionSlo
    ) {
        if (reportCutoff == null
                || verifiedResolutionSlo == null
                || verifiedResolutionSlo.isNegative()
                || verifiedResolutionSlo.isZero()) {
            throw new IllegalArgumentException(
                "Invalid cutoff or SLO"
            );
        }

        Map<String, Incident> byId = new HashMap<>();
        for (Incident incident : cases) {
            if (incident == null || incident.id() == null
                    || incident.classification() == null
                    || byId.putIfAbsent(
                        incident.id(), incident
                    ) != null) {
                throw new IllegalArgumentException(
                    "Invalid or duplicate incident"
                );
            }
        }

        Map<String, EnumMap<Stage, Instant>> timelines =
            new HashMap<>();
        Set<String> transitionIds = new HashSet<>();
        for (Transition event : events) {
            if (event == null
                    || !byId.containsKey(event.incidentId())
                    || event.transitionId() == null
                    || event.occurredAt() == null
                    || event.stage() == null
                    || !transitionIds.add(event.transitionId())) {
                throw new IllegalArgumentException(
                    "Invalid/duplicate transition"
                );
            }
            // Report is an AS-OF view. Future events are
            // excluded, not pulled back into earlier cutoffs.
            if (event.occurredAt().isAfter(reportCutoff)) {
                continue;
            }
            EnumMap<Stage, Instant> t =
                timelines.computeIfAbsent(
                    event.incidentId(),
                    ignored -> new EnumMap<>(Stage.class)
                );
            if (t.putIfAbsent(
                    event.stage(), event.occurredAt()
                ) != null) {
                throw new IllegalArgumentException(
                    "Multiple same-stage transitions: "
                    + event.incidentId()
                );
            }
        }

        Average ttd = new Average();
        Average ttc = new Average();
        Average verified = new Average();
        Average recovered = new Average();
        long confirmed = 0, falseAlarms = 0;
        long resolved = 0, open = 0, detected = 0;
        long matured = 0, met = 0, breached = 0;
        long pendingNotDue = 0;

        for (Incident incident : cases) {
            Map<Stage, Instant> t = timelines.get(
                incident.id()
            );
            if (t == null) {
                // In production, a case may have no signal yet:
                // account it in an expected-incident inventory.
                throw new IllegalStateException(
                    "Incident has no transition: "
                    + incident.id()
                );
            }
            Instant detectedAt = required(
                t, Stage.DETECTED, incident.id()
            );
            detected++;

            if (incident.classification()
                    == Classification.FALSE_ALARM) {
                Instant dismissed = required(
                    t, Stage.FALSE_ALARM_DISMISSED,
                    incident.id()
                );
                minutesBetween(detectedAt, dismissed);
                falseAlarms++;
                continue;
            }

            if (!isConfirmed(incident.classification())) {
                // UNDER_REVIEW: not in confirmed incident
                // resolution metrics. Account separately
                // in real monitoring.
                continue;
            }

            confirmed++;
            Instant confirmedAt = required(
                t, Stage.CONFIRMED, incident.id()
            );
            ttc.add(minutesBetween(
                detectedAt, confirmedAt
            ));

            if (incident.onsetExact()) {
                if (incident.onset() == null) {
                    throw new IllegalStateException(
                        "Exact onset is missing"
                    );
                }
                ttd.add(minutesBetween(
                    incident.onset(), detectedAt
                ));
            }

            Instant verifiedAt = t.get(
                Stage.VERIFIED_RESOLVED
            );
            Instant deadline = confirmedAt.plus(
                verifiedResolutionSlo
            );

            if (verifiedAt != null) {
                minutesBetween(
                    confirmedAt, verifiedAt
                );
                verified.add(minutesBetween(
                    confirmedAt, verifiedAt
                ));
                resolved++;

                Instant recoveryAt = t.get(
                    Stage.CONSUMER_RECOVERED
                );
                if (recoveryAt != null) {
                    minutesBetween(verifiedAt, recoveryAt);
                    if (incident.onsetExact()) {
                        recovered.add(minutesBetween(
                            incident.onset(), recoveryAt
                        ));
                    }
                }
            } else {
                open++;
            }

            if (!deadline.isAfter(reportCutoff)) {
                matured++;
                if (verifiedAt != null
                        && !verifiedAt.isAfter(deadline)) {
                    met++;
                } else {
                    breached++;
                }
            } else if (verifiedAt == null) {
                pendingNotDue++;
            }
        }

        return new Report(
            detected,
            confirmed,
            falseAlarms,
            resolved,
            open,
            matured,
            met,
            breached,
            pendingNotDue,
            ttd.valueOrNull(),
            ttc.valueOrNull(),
            verified.valueOrNull(),
            recovered.valueOrNull()
        );
    }

    private static void addSequence(
        List<Transition> dst,
        String incidentId,
        Instant detectedAt,
        Step... steps
    ) {
        int sequence = 0;
        for (Step step : steps) {
            sequence++;
            dst.add(new Transition(
                incidentId,
                incidentId + "-T-" + sequence,
                step.stage(),
                detectedAt.plus(
                    Duration.ofMinutes(
                        step.minutesAfterDetection()
                    )
                )
            ));
        }
    }

    private static Step s(Stage stage, long minuteOffset) {
        return new Step(stage, minuteOffset);
    }

    public static void main(String[] args) {
        List<Incident> incidents = List.of(
            new Incident(
                "INC-101", Classification.CONFIRMED_DQ,
                Instant.parse("2026-12-10T02:00:00Z"), true
            ),
            new Incident(
                "INC-102", Classification.CONFIRMED_DQ,
                Instant.parse("2026-12-10T02:30:00Z"), true
            ),
            new Incident(
                "INC-103", Classification.CONFIRMED_REFERENCE,
                Instant.parse("2026-12-10T02:40:00Z"), true
            ),
            new Incident(
                "INC-104", Classification.FALSE_ALARM,
                null, false
            ),
            new Incident(
                "INC-105", Classification.CONFIRMED_DQ,
                Instant.parse("2026-12-10T04:00:00Z"), true
            )
        );

        List<Transition> events = new ArrayList<>();
        addSequence(
            events, "INC-101",
            Instant.parse("2026-12-10T02:07:00Z"),
            s(Stage.DETECTED, 0),
            s(Stage.ACKNOWLEDGED, 3),
            s(Stage.CONFIRMED, 9),
            s(Stage.MITIGATED, 13),
            s(Stage.SOURCE_CORRECTED, 38),
            s(Stage.VERIFIED_RESOLVED, 58),
            s(Stage.CONSUMER_RECOVERED, 65)
        );
        addSequence(
            events, "INC-102",
            Instant.parse("2026-12-10T02:35:00Z"),
            s(Stage.DETECTED, 0),
            s(Stage.ACKNOWLEDGED, 3),
            s(Stage.CONFIRMED, 6),
            s(Stage.MITIGATED, 15),
            s(Stage.SOURCE_CORRECTED, 25),
            s(Stage.VERIFIED_RESOLVED, 35),
            s(Stage.CONSUMER_RECOVERED, 40)
        );
        addSequence(
            events, "INC-103",
            Instant.parse("2026-12-10T02:45:00Z"),
            s(Stage.DETECTED, 0),
            s(Stage.ACKNOWLEDGED, 3),
            s(Stage.CONFIRMED, 8),
            s(Stage.MITIGATED, 20),
            s(Stage.SOURCE_CORRECTED, 45),
            s(Stage.VERIFIED_RESOLVED, 50),
            s(Stage.CONSUMER_RECOVERED, 60)
        );
        addSequence(
            events, "INC-104",
            Instant.parse("2026-12-10T04:00:00Z"),
            s(Stage.DETECTED, 0),
            s(Stage.ACKNOWLEDGED, 2),
            s(Stage.FALSE_ALARM_DISMISSED, 10)
        );
        addSequence(
            events, "INC-105",
            Instant.parse("2026-12-10T04:12:00Z"),
            s(Stage.DETECTED, 0),
            s(Stage.ACKNOWLEDGED, 3),
            s(Stage.CONFIRMED, 8)
        );

        Report report = summarize(
            incidents,
            events,
            Instant.parse("2026-12-10T05:00:00Z"),
            Duration.ofMinutes(45)
        );

        if (report.detectedAlerts() != 5
                || report.confirmedIncidents() != 4
                || report.falseAlarms() != 1
                || report.verifiedResolved() != 3
                || report.openConfirmed() != 1
                || report.maturedSloCases() != 3
                || report.metSloCases() != 2
                || report.breachedSloCases() != 1
                || report.pendingNotDue() != 1
                || Math.abs(
                    report.meanTimeToDetectMinutes() - 7.25
                ) > 0.001
                || Math.abs(
                    report.meanTimeToConfirmMinutes() - 7.75
                ) > 0.001
                || Math.abs(
                    report.meanConfirmedToVerifiedMinutes() - 40.0
                ) > 0.001
                || Math.abs(
                    report.meanOnsetToConsumerRecoveryMinutes()
                        - (182.0 / 3.0)
                ) > 0.001) {
            throw new AssertionError(
                "Timing report differs from fixture: " + report
            );
        }

        System.out.println(report);
    }
}
```

### 15.2. Interpreting the Output

```text
detected=5, confirmed=4, falseAlarms=1
verifiedResolved=3, openConfirmed=1
maturedSloCases=3, metSloCases=2
breachedSloCases=1, pendingNotDue=1
meanTimeToDetectMinutes=7.25
meanTimeToConfirmMinutes=7.75
meanConfirmedToVerifiedMinutes=40.0
meanOnsetToConsumerRecoveryMinutes≈60.6667
```

Using `Math.abs(...-expected)` in assertions only accommodates floating-point formatting tolerances, not arbitrary rounding on DQ monetary amounts. Durations report in **minutes**, while `Instant` carries millisecond-or-finer precision; production requires rounding policies and clock provenance.

### 15.3. Conditions Explicitly Guarded by the Code

| Condition | Behavior |
| --- | --- |
| Duplicate incident ID | Throws; never double-counts incidents. |
| Duplicate transition ID | Throws; prevents retries from double-counting transitions. |
| Two events for the same stage in one episode | Throws; production stateful logic must select authoritative transitions. |
| Negative duration | Throws; never clamps to 0 or takes absolute value. |
| Uncertain onset | Excluded from exact MTTD; requires separate unknown/bounded reporting. |
| False alarm | Dismissed separately; excluded from confirmed resolution mean. |
| INC-105 unverified | Remains open; excluded from resolved mean. |
| Deadline not yet reached | Pending; neither SLO met nor breached. |
| Transitions after report cutoff | Excluded so future knowledge never leaks into past snapshots. |

### 15.4. What Must NOT Be Inferred from the Illustrative Code

Merely compiling does not make this application production-ready. It omits:

- **Independent evidence checks**, source manifests, and detection policies.
- Multi-episode reopens, classification corrections, stage reversals, and authoritative `event_seq`.
- Source clock-skew handling and bounded onset intervals.
- Reporting unknown-onset counts, under-review cases, unresolved age distributions, and confidence intervals.
- Business calendars, severity-specific SLAs, and holidays.
- Persistent metric/decision revision stores, DB transactions, idempotent outboxes, and consumer ACKs.
- API credential management, ACLs, PII redaction, and retention enforcement.

For production implementations, build property-based/stateful tests covering post-COMMIT pre-ACK crashes, out-of-order updates, and retention. **The code here was not executed by shell tooling**; it serves as a design sample for learners to compile and test in a Java 17 environment.

### 15.5. Emitting the Java Report into a Metrics System

Never publish just `meanConfirmedToVerified=40.0`. A structured metric payload needs:

```json
{
  "metric_id": "dq.mean_confirmed_to_verified_minutes",
  "definition_version": "v1",
  "grouping_policy_version": "g-v1",
  "as_of_cutoff": "2026-12-10T12:00:00+07:00",
  "unit": "minute",
  "numerator_minutes": 120.0,
  "denominator_completed_incidents": 3,
  "value": 40.0,
  "confirmed_incidents": 4,
  "open_confirmed_incidents": 1,
  "unknown_onset_count": 0,
  "collection_state": "COMPLETE_AS_OF_CUTOFF",
  "metric_revision": 1,
  "evidence_ref": "restricted-metric-RUN1"
}
```

`COMPLETE_AS_OF_CUTOFF` means **the collector accounted for all incidents within scope/cutoff**, not that every incident resolved. In production, `evidence_ref` must resolve to audited source/stage ledgers, queries, and manifests; here it is illustrative.

## 16. Real-Time Collection: Metrics, Logs, Traces, and Evidence

### 16.1. Three Distinct Observability Layers

| Layer | What to store | Purpose |
| --- | --- | --- |
| **Incident/decision ledger** | Incident/episode/transition IDs, stages, `occurred_at`/`recorded_at`, evidence, versions, owners. | Authoritative source of truth to recompute timing. |
| **Aggregate metric snapshots** | Numerators/denominators, means/quantiles, open/censored/unknown counts, definitions, cutoffs. | Auditable dashboards and historical trends. |
| **Logs/traces** | Detector runs, rule attempts, on-call ACKs, source replays, validator/consumer spans. | Diagnosing per-stage latency bottlenecks. |

Never take `COUNT(stage logs)` from a sampled logging pipeline as true incident count. Nor is a producer log saying `"source fixed"` proof of `VERIFIED_RESOLVED` without revalidation, lineage checks, and scope alignment.

### 16.2. Structured Event Log with Separated Timestamps

```json
{
  "schema_version": "dq-incident-event-v1",
  "service": "DATA_QUALITY",
  "event_name": "INCIDENT_STAGE_RECORDED",
  "incident_id": "INC-101",
  "episode_no": 1,
  "transition_id": "INC-101-T-6",
  "stage": "VERIFIED_RESOLVED",
  "occurred_at": "2026-12-10T10:05:00+07:00",
  "recorded_at": "2026-12-10T10:05:10+07:00",
  "actor_type": "TRUSTED_WORKFLOW",
  "source_system": "SALES_A",
  "tenant_bucket": "tier-1",
  "rule_set_version": "dq-rules-v4",
  "input_snapshot_id": "orders-S12-repaired",
  "source_manifest_id": "manifest-S12",
  "evidence_ref": "restricted-INC101-revalidation",
  "trace_id": "trace-INC101-revalidation",
  "reason_code": "SOURCE_SCOPE_REVALIDATED"
}
```

`occurred_at` preceding `recorded_at` is normal; do not assume the pipeline “went backward in time”. However, widening `recorded_at−occurred_at` indicates **incident/evidence pipeline lag** that can delay dashboard alerts. Record both to separate **when it happened** from **when monitoring learned about it**.

### 16.3. Measuring Latency Span by Span

```mermaid
flowchart LR
    A["Source impact starts"] --> B["Next scheduled check"]
    B --> C["Detector creates signal"]
    C --> D["Alert delivered"]
    D --> E["Human ACK"]
    E --> F["Manifest/truth/reference ready"]
    F --> G["Impact confirmed"]
    G --> H["Contain/quarantine"]
    H --> I["Producer correction"]
    I --> J["Revalidation"]
    J --> K["Publish revision"]
    K --> L["Consumer reconciliation"]
    L --> M["Verified end-to-end recovery"]
```

When `TTC` rises, pinpoint which span grew: on-call queue, reference readiness, source proof, or compute time. When `TTVR` climbs, check source correction, reprocessing backlog, or validator `MISSING_RESULT`. One overly broad total obscures which component to fix.

### 16.4. Recommended Metric Series

Conceptual naming examples:

```text
dq_incident_detected_total
dq_incident_acknowledged_total
dq_incident_confirmed_total
dq_incident_false_alarm_total
dq_incident_verified_resolved_total
dq_incident_reopened_total

dq_incident_open_confirmed
dq_incident_oldest_open_age_seconds
dq_incident_unknown_onset_count
dq_incident_pending_confirmation_count
dq_incident_slo_due_count
dq_incident_slo_breached_count

dq_incident_time_to_detect_seconds_bucket
dq_incident_time_to_confirm_seconds_bucket
dq_incident_confirmed_to_verified_seconds_bucket
dq_incident_onset_to_consumer_seconds_bucket

dq_incident_stage_event_ingestion_lag_seconds
dq_incident_last_successful_aggregation_timestamp_seconds
```

Use **counters** with idempotency for lifecycle events, **gauges** for open counts and oldest age, and **histograms** for completed duration distributions with sample counts. Unresolved incidents **must never** emit duration=0 into completed histograms. Metric names are illustrative conventions, not mandatory backend names.

### 16.5. Bounded-Cardinality Labels

Use governed labels with finite domains:

```text
environment
source_group
incident_family
severity
stage
classification
policy_version_group
team
```

Never put `incident_id, event_id, customer_id, payload_hash, evidence_ref, full_trace_id` into metric labels; series cardinality and costs explode per incident while leaking PII. Keep per-incident specifics in access-controlled ledgers, logs, and traces.

### 16.6. Never Double-Count Counters on Retries

A worker persists `VERIFIED_RESOLVED` to the DB, times out before ACK, and retries. Calling `counter.inc()` on each attempt records **2 resolved events** despite one authoritative transition in the ledger. Safe design:

1. Give every stage event a unique `transition_id`.
2. Persist the stage event and outbox record in the same transaction.
3. Deduplicate in the dispatcher/metric consumer via inbox idempotency keys.
4. Allow the aggregator to recompute from the authoritative ledger/source data.
5. On out-of-order arrivals or reopens, emit metric revisions and update current gauges rather than assuming cumulative counters reflect final state.

Never promise network-level exactly-once delivery; guarantee **exactly-once effects** through keyed transactions and idempotency protocols.

### 16.7. Missing/Stale Metrics and Monitoring the Monitor

If the incident aggregator stalls for 6 hours, dashboards freezing on `open_incidents=0` fool operators into thinking everything is fine. Monitor:

```text
expected_incident_metric_windows
last_stage_event_observed_at
last_successful_metric_aggregation_at
metric_ingestion_lag
source_manifest_heartbeat
notification_delivery_success
unmatched_alert_to_incident_count
evidence_verification_backlog
```

Heartbeats must originate from an independent scheduler/expected-window inventory, never solely from **the worker that might crash**. An absent series does not equal zero.

### 16.8. Privacy and Retention of Incident Evidence

Timelines can link to financial transactions, customers, or on-call personnel. Ensure:

- Record `incident_id`/reasons/owner teams while minimizing individual personal identifiers unless required.
- Store evidence in restricted vaults with ACLs, retention, integrity hashes, and access audits.
- Keep raw payloads and tax IDs out of public alert messages and metric labels.
- Tier retention: short for debug traces, longer for aggregated metrics, and policy-governed for decisions/evidence.
- Once raw records expire per policy, preserve metadata stating **re-verification limits** instead of fabricating evidence.

## 17. SLOs, Alerting, and Per-Stage Accountability

### 17.1. Illustrative Severity-Based SLO Suite

Thresholds below are **practice examples only**, requiring risk approval from data owners, on-call, security, and legal:

| Group | SLI/SLO | Unit and milestones |
| --- | --- | --- |
| SEV1 | 95% of actionable alerts acknowledged within 5 min. | Detected → human ACK. |
| SEV1 | 90% of confirmed incidents mitigated within 15 min. | Confirmed → mitigation. |
| SEV2 | 95% of confirmed incidents verified within 45 min. | Confirmed → verified, matured cohort. |
| SEV2 | 95% consumer recovery within 90 min. | Onset → all required consumers applied. |
| All | 100% of incidents retain source/evidence lineage with zero missing policy transitions. | Measurement integrity, not data pass rate. |
| All | False-alarm triage finishes within approved window. | Detected → dismissed, verified false alarms. |

An SLO like **95% verified within 45 minutes** must declare its evaluation window, severity mix, holiday calendar, onset rules, reopen handling, matured denominator, and waivers — never present it as a universal guarantee across all sources and time zones.

### 17.2. Alert on Open Pending Age, Not Just Historical Averages

For `INC-105`, open and confirmed at 11:20:

```text
at 12:00  -> pending age 40m, resolution deadline 12:05
at 12:04  -> 44m, proactively escalate before due if policy
at 12:06  -> 46m, confirmed-to-verified SLA breached
```

A monitor checking only `AVG(TTVR)` over closed incidents misses `INC-105` breaching its deadline in real time. Track `open_age`, `deadline_remaining`, `deadline_breached`, and SLO state per open incident (kept in DB details; aggregates in time series).

### 17.3. Two-Window Alerting and Denominator Guards

Across higher-volume groups, combine:

- **Fast window:** sudden spikes or immediate SLO breaches.
- **Long window:** multi-hour/multi-day trends in TTD, TTC, and SLO breach rates.
- **Minimum eligible counts** to stop single-incident percentage swings from spamming.
- **Absolute high-impact thresholds** for SEV1 regardless of small sample counts.
- **Expected source/monitoring coverage** to catch sources missing from incident samples.

Never apply “p90 TTD > 30m” across only two confirmed incidents to judge an entire source portfolio. Expose sample size, open/unknown counts, and onset-evidence quality.

### 17.4. Routing to the Team Responsible for the Slow Stage

| Where lag occurs | Signal | Primary owner |
| --- | --- | --- |
| Source manifest/seal | Expected window overdue, missing keyspace. | Producer/ingestion. |
| Detector schedule | Source ready yet next scan delayed. | DQ observability team. |
| Alert delivery/ACK | Detected yet human ACK slow. | On-call/notification system. |
| Confirmation | Reference/truth source unsealed. | Data steward/reference owner. |
| Mitigation | Gate/quarantine/rollback not applied. | Data platform/on-call. |
| Source correction | Producer/transform patch undelivered. | Source service owner. |
| Revalidation | Worker/rules missing/timeout/backfill slow. | DQ evaluator/platform. |
| Consumer recovery | Outbox/inbox/stale applied version. | Downstream data product owner. |
| RCA/reopen prevention | Same defect recurs. | Code owner/governance. |

Incidents often span multiple teams, so **each stage needs a clear RACI/OLA**. Never pin all of TTC/TTVR onto one team’s KPI when dependent on upstream producers, reference stewards, or downstream consumers outside their control.

### 17.5. Distinguishing SLAs, OLAs, and End-to-End SLOs

- **SLA:** consumer/business commitment on the data product, e.g., complete report before 10:30.
- **SLO:** internal reliability target measured via explicit population/time-basis SLIs.
- **OLA:** stage-level operational agreements among producer, reference, evaluator, and consumer teams.

A source meeting a 5-minute manifest OLA and a DQ team meeting a 3-minute check OLA can still breach the **end-to-end SLA** if the consumer stalls. Track both individual segments and end-to-end delivery; never declare end users recovered based on one team’s local OLA.

### 17.6. Closure Criteria and Finalizing Timing Metrics

To mark `VERIFIED_CLOSED`:

1. Proof exists for `confirmed_at` and impacted source scope.
2. Source/dataset is remediated or carries approved risk acceptance; never overwrite FAIL into fake PASS.
3. Revalidation ran on exact rule/reference/snapshot versions with all expected checks accounted for.
4. Required consumers applied the valid version (where closure scope is end-to-end).
5. Historical SLA breaches, open ages, and reopen risks remain recorded.
6. Metric snapshots/revisions, source clocks, and evidence refs remain accessible per retention policy.
7. RCA/prevention actions carry owners, deadlines, and post-fix monitoring.

Not every incident stems from **CONFIRMED_DQ FAIL**: reference unavailability and evaluator outages also disrupt measurement. Match closure checks to **incident classification**.

### 17.7. Avoid Perverse Incentives When Rewarding “Lower MTTR”

Rewarding teams purely for **closing tickets fast** encourages gaming:

- Closing tickets before sufficient revalidation evidence exists.
- Merging long incidents into unrelated buckets to alter denominators.
- Converting U into N/A or rubber-stamped waivers.
- Patching the source while leaving stale consumers broken.
- Suppressing alerts on hard-to-detect bugs so MTTD tracks only easy checks.

Build **counter-metric scorecards**: % reopens, confirmed false resolutions, evidence completeness, detected vs undetected coverage, consumer applied lag, and source/data SLA breaches. Speed metrics carry value only alongside **confirmation rigor and true remediation quality**.

## 18. Incident Runbook and Common Measurement Pitfalls

### 18.1. From Raw Alert to an Evidenced Timeline

**Step A — Inspect alert metadata and observation health.**

1. Open `incident_id, alert_id, episode_no` plus `first_suspected_at, detected_at, recorded_at`; distinguish their meanings.
2. Review `incident_family, source/tenant, impacted business window, severity, grouping_policy_version`.
3. Verify the monitor executed across expected windows with fresh logs/metrics; zero alerts from a stalled collector never imply safety.
4. Check which signal fired: source manifest, DQ rule, anomaly detector, consumer reconciliation, or user report.
5. Check source event/manifest/reference snapshots and active *time-to-detect* rules; never assume detector timestamp equals onset without proof.
6. Inspect trace/attempt logs to confirm timeouts or `MISSING_RESULT` did not mask earlier failures.

**Output:** an incident dossier naming source, scope, responders, suspected incident, evidence refs, and initial milestones tagged `PROVISIONAL` until proven.

### 18.2. Step B — Confirm the True Issue

1. List hypotheses: missing source, parse/schema error, delayed CDC reference, business exception, valid duplicate redelivery, transform bug, consumer lag.
2. Verify expected source manifests/sequences/keyspaces independently of received rows.
3. Reconcile rule versions, grain, tenant/source namespaces, event times, and business cutoffs.
4. For reference/accuracy alerts, verify authoritative truth sources by as-of time and completeness.
5. Record confirmed impact once proof suffices; continue isolating root cause in parallel.
6. If a false alarm, record `FALSE_ALARM_DISMISSED`, reasons/evidence, and reviewer while retaining the alert for false-alarm metrics.
7. If evidence is lacking, record `UNDER_REVIEW` with owner and `next_check_after`; never fabricate FAIL or N/A to rush closure.

**Output:** `CONFIRMED`/`FALSE_ALARM`/`UNDER_REVIEW` backed by reasons, proofs, timestamps, and classification version.

### 18.3. Step C — Mitigate Risk and Fix the Source

1. Inventory impacted data products, consumers, and expected/confirmed/unassessable record counts.
2. Quarantine/gate/roll back per severity policy; record real mitigation times without retroactively altering timelines.
3. Assign action tracks across producer, transform, reference, evaluator, and consumer owners.
4. Source owner repairs upstream records, increments source revision, or emits keyed correction events.
5. Pipeline reprocesses using pinned source/rule/reference versions and checks post-replay uniqueness.
6. Re-evaluate completeness/validity/accuracy/consistency/uniqueness/timeliness rules across affected scope.
7. For unfixable remnants, obtain transparent risk acceptance/waivers while keeping original FAIL outcomes intact.

**Output:** verified candidate correction with `source_corrected_at`/`revalidation_started_at`/`verified_resolved_at` evidence — not merely job exit code 0.

### 18.4. Step D — Verify Downstream Recovery and Close the Loop

1. Compare authoritative decision version against applied versions across the **exact required consumer set**.
2. Rebuild affected marts, reports, and aggregates; run source-to-consumer reconciliation.
3. Record `consumer_recovered_at` only once every required consumer confirms application, not when the outbox merely sends.
4. Recompute incident KPIs at the as-of cutoff while preserving old metric revisions and historical SLA breaches.
5. Monitor for reopens or repeat defects during the approved observation window.
6. Close the incident per policy while preserving transitions, RCA, approvals, and residual risk records.

**Output:** an auditable incident record clearly separating TTD, TTC, TTM, verified resolution, consumer recovery, and closure.

### 18.5. Template Incident Report Without Sensitive Data Leakage

```yaml
incident_id: "INC-101"
episode_no: 1
service: "DATA_QUALITY"
classification: "CONFIRMED_DQ"
incident_family: "SOURCE_MISSING"
source_system: "SALES_A"
affected_scope_ref: "restricted-impact-scope-101"
severity: "SEV2"
grouping_policy_version: "g-v1"
detection_policy_version: "det-v1"
timeline:
  onset: "2026-12-10T09:00:00+07:00"
  onset_quality: "EXACT"
  detected: "2026-12-10T09:07:00+07:00"
  acknowledged: "2026-12-10T09:10:00+07:00"
  confirmed: "2026-12-10T09:16:00+07:00"
  mitigated: "2026-12-10T09:20:00+07:00"
  source_corrected: "2026-12-10T09:45:00+07:00"
  verified_resolved: "2026-12-10T10:05:00+07:00"
  consumer_recovered: "2026-12-10T10:12:00+07:00"
durations_minutes:
  onset_to_detect: 7
  detected_to_ack: 3
  detected_to_confirm: 9
  confirmed_to_mitigate: 4
  confirmed_to_verified: 49
  onset_to_consumer_recovery: 72
proof:
  source_manifest_ref: "manifest-S12"
  onset_evidence_ref: "restricted-manifest-due-101"
  confirmation_evidence_ref: "restricted-confirmation-101"
  revalidation_evidence_ref: "restricted-recheck-101"
  consumer_checkpoint_ref: "restricted-consumer-ack-101"
closure:
  state: "RECOVERY_VERIFIED"
  root_cause_owner: "sales-ingestion"
  prevention_action_ref: "restricted-prevent-101"
  historical_sla_breach_retained: true
```

All `restricted-*` paths are illustrative locators; production requires ACLs, hash/integrity checks, retention, and access auditing. When only a bounded onset is known, replace `onset` with `onset_lower/upper` and report a TTD interval rather than inventing a single timestamp.

### 18.6. Per-Stage Anti-Patterns

| Mistake | Why it is dangerous | Right design |
| --- | --- | --- |
| Using `detected_at` as onset. | TTD collapses toward 0, hiding earlier impact. | Use source/manifest onset evidence, bounds, or unknown. |
| Using `ticket_closed_at` as end-to-end recovery. | Consumers may still sit on stale data. | Separate verified data checks from consumer checkpoints. |
| Merging ACK with CONFIRM. | Bots auto-ack immediately while proof trails hours behind. | Separate human ACK from evidenced confirmation. |
| Merging MITIGATED with RESOLVED. | Blocking publish leaves data defective. | Separate containment from full revalidation. |
| Merging source fix with consumer recovery. | Marts remain un-replayed. | Enforce required consumer sets and version guards. |
| Reporting completed means without open counts. | Optimistic selection bias. | Show open/censored counts and matured SLOs. |
| Assigning duration 0 to unresolved incidents. | Artificially lowers means. | Track right-censored lower bounds and pending age. |
| Scoring false alerts as 0-minute resolved incidents. | Noisy detectors inflate resolution speed. | Track time-to-dismiss and FP shares separately. |
| Setting unknown onsets to confirmed time. | Conceals detection lag. | Track unknown/bounded onsets and coverage metrics. |
| Comparing time trends across grouping policy changes. | Denominators and ticket counts shift. | Version metadata or restate history consistently. |
| Taking `ABS(end-start)` on negative durations. | Hides clock/order defects. | Quarantine metrics and audit clocks/provenance. |
| Using `MIN(stage_time)` across multiple episodes. | Picks wrong milestones on reopens. | Respect episode, causal sequence, and revisions. |
| Estimating recall solely from fired alerts. | Ignores undetected incidents. | Run independent truth reviews and source controls. |
| Measuring durations from processing time instead of event time. | Replays yield different timelines. | Pin time semantics and separate occurred vs recorded. |
| Counting each rule FAIL as an independent incident. | Inflates volume and skews averages. | Govern with grouping keys, cause keys, and versions. |
| Marking reference U as confirmed FAIL. | Triggers false alarms and bad quarantines. | Verify reference readiness before final verdict. |
| Erasing history during replay/source fixes. | Breaks SLAs, audits, and false-fix tracking. | Keep append-only decisions and event/metric revisions. |
| Logging raw PII to speed debugging. | Security breach and cost bloat. | Use restricted evidence refs and low-cardinality labels. |
| Showing 0 alerts while collectors sit dead. | Monitoring blind spots. | Independent heartbeats and expected-window inventories. |
| Obsessing over MTTR while ignoring reopens. | Encourages hasty patches just to close tickets. | Track reopen rates, sustained recovery, and proof rigor. |

### 18.7. When Timing Looks Poor Yet Real Risk Was Low

A minor incident might have `TTVR=180 minutes` awaiting approvals while nothing published and zero consumers saw bad data. Meanwhile, a `TTVR=5 minutes` incident could still execute corrupted transfers. Timing metrics measure **one dimension of response speed**, never replacing `severity, exposure duration, affected population, financial/risk impact, truth confidence`.

Pair timing with a fuller scorecard:

```text
number of affected logical events
number of affected required consumers
exposure duration before mitigation
confirmed DQ violations and U/MISSING counts
evidence completeness and quality
severity/business criticality
reopen rate / repeat root cause
source SLA and end-to-end consumer SLA breaches
```

### 18.8. Self-Checks on the Timing-Metrics Pipeline

1. Expected incident stage events exist wherever required by classification and policy.
2. Every `transition_id` is unique and logged idempotently.
3. Timestamps, `event_seq`, and episode causal ordering validate or carry audited exception proofs.
4. `EXACT` onsets link to verified proof; `BOUNDED` keep lower/upper bounds; `UNKNOWN` never get fabricated timestamps.
5. False alarms carry dismissal verification and zero fake data-fix durations.
6. Open/censored incidents track live age, deadlines, and owners.
7. `metric_snapshots` store numerators, denominators, counts, definitions, cutoffs, and revisions.
8. Metric generators and alert managers have independent heartbeats and ingestion-lag monitors.
9. Evidence refs remain resolvable with valid hashes, ACLs, and retention compliance.
10. Completed-only means always accompany **completed/open/unknown/unobserved** counts without extrapolating the subset to the whole.

Whenever these self-checks fail, flag metrics with `MEASUREMENT_INSUFFICIENT_DATA` or fire a health alert — **never** grade teams using unverified MTTD/MTTR numbers.

## 19. Practice Exercises with Answers

### Exercise 1 — Identifying Milestones in a Single Incident

A source defect begins at 09:00, detected 09:07, human ACK 09:10, confirmed 09:16, mitigated 09:20, source corrected 09:45, verified 10:05, consumer recovered 10:12.

**Prompt:** Compute TTD, TTA, TTC, `confirmed→mitigated`, `confirmed→verified`, and `onset→consumer recovery`.

**Answer:**

```text
TTD = 09:07 - 09:00 = 7 minutes
TTA = 09:10 - 09:07 = 3 minutes
TTC = 09:16 - 09:07 = 9 minutes
confirmed_to_mitigated = 09:20 - 09:16 = 4 minutes
confirmed_to_verified = 10:05 - 09:16 = 49 minutes
onset_to_consumer = 10:12 - 09:00 = 72 minutes
```

Do not call 09:20 “data fixed”, 09:45 “verified”, or 10:05 “all consumers recovered”.

### Exercise 2 — Computing Mean TTD Over Genuine Incidents

The fixture contains four true incidents with exact onsets whose TTDs are 7, 5, 5, and 12 minutes, plus one false alert without an onset.

**Answer:** `MTTD=(7+5+5+12)/4=29/4=7.25 minutes`. The false alert does not belong in true-incident MTTD, yet must be tracked via `false_alarm_count/time_to_dismiss`.

### Exercise 3 — Separating TTA and TTC

A bot opens a ticket and ACKs in 1 second, an engineer picks it up in 4 minutes, and the incident confirms at 25 minutes.

**Answer:** under a **human acknowledgement** SLO, `TTA≈4 minutes`, not 1 second. `TTC=25 minutes` measured from detection. Log `automated_ticket_receipt_at` separately; never equate bot responses with human ownership. Check reference/source readiness to see whether the extra 21 minutes reflected waiting for evidence or slow triage.

### Exercise 4 — Source Fix Does Not Equal Consumer Recovery

INC-101 has source correction at 09:45, verified DQ at 10:05, and consumer recovery at 10:12.

**Answer:** `source_fix_to_verified=20 minutes`, `verified_to_consumer=7 minutes`. End-to-end product recovery completes only at 10:12. While consumers hold stale revisions, `SOURCE_CORRECTED` cannot close the consumer SLA.

### Exercise 5 — A False Alarm Is Not a 0-Minute DQ Fix

An alert fires at 11:00, receives human ACK at 11:02, and is dismissed as a false alarm at 11:10.

**Answer:** `time_to_dismiss=10 minutes` and `TTA=2 minutes`; classify `FALSE_ALARM` with proof. Never record `confirmed→verified=0` or fold this into real-incident resolution means. Track detector precision/FP share across reviewed samples.

### Exercise 6 — Right-Censoring and Incident Age

INC-105 onset is 11:00, detected 11:12, confirmed 11:20. By 12:00 it remains unverified.

**Answer:** pending age since confirmation is 40 minutes; time since detection 48 minutes; age since onset 60 minutes. **Do not** record `TTVR=40` as a finished duration; only `TTVR >= 40` holds at cutoff (right-censored). Report open counts and SLA pending/due state.

### Exercise 7 — 45-Minute SLO at the 12:00 Cutoff

INC-101 confirmed 09:16 verified 10:05; INC-102 confirmed 09:41 verified 10:10; INC-103 confirmed 09:53 verified 10:35; INC-105 confirmed 11:20 unresolved.

**Answer:**

```text
INC-101 deadline 10:01: breached (verified 10:05)
INC-102 deadline 10:26: met (verified 10:10)
INC-103 deadline 10:38: met (verified 10:35)
INC-105 deadline 12:05: not yet due at 12:00

matured = 3
met = 2
breached = 1
pending_not_due = 1
compliance_on_matured = 2/3 ≈ 66.67%
```

Neither count the pre-deadline open case as met nor mark it prematurely breached.

### Exercise 8 — Biased Mean for Confirmed→Verified

Three resolved incidents have durations 49, 29, 42; one stays open after 40 minutes at cutoff.

**Answer:** completed-only mean `(49+29+42)/3=40 minutes`. This is **not** the resolution mean across all four genuine incidents because the fourth has no endpoint yet. If the fourth eventually takes 200 minutes, the final mean rises substantially. Report completed=3/open=1, open ages, matured SLOs, and censoring handling.

### Exercise 9 — Bounded Onset Intervals

A source is verified healthy at 08:30 and corrupt at 08:45; the detector alerts at 09:00.

**Answer:** `onset∈[08:30,08:45]`, `TTD∈[15,30] minutes`. Never overwrite onset with detected 09:00 (`TTD=0`) or treat midpoints as fact. You may report an estimate with stated assumptions while excluding it from exact-MTTD numerators and reporting unknown/bounded counts separately.

### Exercise 10 — Late-Sealed Manifests

A data window was due at 09:00, the producer sealed its manifest at 10:00, and the detector flagged missing data at 10:01.

**Answer:** `sealed_at` to detect is 1 minute, yet due time to detect is 61 minutes. Those are two separate SLIs: detector responsiveness **post readiness** vs end-to-end source-due-to-detection. Track source-manifest seal lag so monitoring never claims “1-minute detection” while users waited over an hour.

### Exercise 11 — Many Alerts from One Root Cause

A source schema bug causes 40,000 records to FAIL validity and emits 2,000 alert events. A team computes `MTTR` across 2,000 alerts as if they were 2,000 incidents.

**Answer:** wrong grain. This represents one root incident spanning many affected records, rule instances, and alerts per grouping policy. Track `incident_id` separately from `alert_id` and affected counts. Conversely, keep distinct sources or independent root causes as separate incidents rather than merging solely by rule ID to pad metrics.

### Exercise 12 — Missing Rule Results Are Not Data FAILs

A rule worker times out from 09:07–09:15, producing no result for an expected rule instance. Source data itself may be valid or corrupt.

**Answer:** `execution_status=TIMEOUT`, `collection_status=MISSING_RESULT`, with no verified DQ outcome yet. Open a **measurement availability incident** rather than emitting fake data FAILs. Check the authoritative ledger before retrying in case a post-COMMIT decision persisted; re-evaluate idempotently if absent.

### Exercise 13 — Reference Not Ready

A 09:55 event carries a customer ID, yet the customer registry is only complete through 09:40; a `LEFT JOIN` finds no match. A reference-lag alert confirmed at 09:53 for that cohort.

**Answer:** for the 09:55 event, `CUSTOMER_REFERENCE_EXISTS` should be U while the reference lags, rather than FAIL “customer does not exist”. A **reference availability** incident can confirm independently while tracking `time_to_restore_reference`. Once the registry catches up past 09:55, re-evaluate to P/F, emitting a decision revision and updating consumers.

### Exercise 14 — Negative Durations from Clock Skew

On-call System A logs `detected=09:07`, while System B logs `acknowledged=09:06` due to clock skew. SQL yields `TTA=-1 minute`.

**Answer:** never apply `ABS(-1)=1` or zero-clamp to score SLOs. Audit UTC instants, NTP/clock metadata, `occurred_at/recorded_at`, causal `event_seq`, and on-call logs. Until reliably reconciled, flag `INVALID_TIMELINE/MEASUREMENT_INSUFFICIENT_DATA` and report excluded duration counts.

### Exercise 15 — Lower Mean on Fewer Closed Tickets Does Not Prove Speedup

Month A has 20 incidents with 18 verified; Month B has 20 with 10 verified, while completed-only mean drops from 50 to 20 minutes.

**Answer:** you cannot conclude faster remediation from completed-only means; Month B’s 10 open incidents may be dragging much longer. Compare `% verified within matured SLO`, open ages, right-censored counts, and matching cohorts/severity/grouping versions. Also verify detector coverage since fewer closed cases can stem from blind checks.

### Exercise 16 — Changing Metric Definitions

Last month’s dashboard measured `detected→ticket closed`, whereas this month measures `confirmed→source corrected` under the same “MTTR” label.

**Answer:** never compare those series directly. Version metric IDs/definitions, start/end stages, populations, and time bases, and restate history under one uniform contract before drawing trend claims. Keep time-to-verified and consumer recovery separate.

### Exercise 17 — Reopening After Verification

INC-101 verifies resolved at 10:05; fresh arrivals fail identically at 10:30, reaching final verification at 11:20.

**Answer:** preserve first resolution and emit `REOPENED` with a new episode (or incident per reopen policy). Report `reopen_count`, `final_sustained_resolution_at`, observation windows, and relapse risk. Treating 10:05 as final hides brittle patches; erasing 10:05 hides the earlier failed fix and regression.

### Exercise 18 — Designing an End-to-End DQ Incident Timing System

An order pipeline processes batch/stream workloads with delayed CDC references, expected manifests, DQ rules, quarantine, retries, and three downstream consumers. Propose an auditable data model, KPI suite, and runbook.

**Suggested design:**

1. **Scope:** source/tenant/window/partition, expected logical events, rule instances, source revisions, data products, required consumers, plus grouping/alert policy versions.
2. **Stages:** onset lower/upper/proof, suspected, detected, human ACK, confirmed, mitigated, source corrected, revalidated, verified resolved, consumer recovered, closed/reopened; separate occurred vs recorded times.
3. **Ledger:** PostgreSQL tables for incidents, episodes, append-only stage events, incident impact, source manifests, expected checks, decision/metric revisions, and evidence locators.
4. **Timestamps:** UTC instants + business timezone/calendars; explicit formulas for TTD, TTA, TTC, `confirmed→mitigated`, source fix, `confirmed→verified`, and `onset→consumer recovered`.
5. **Uncertainty:** unknown/bounded onsets; U/unready references; missing rule results; duration anomalies and clock skew — never assume every timestamp is exact.
6. **Dedup:** alert IDs distinct from incident IDs; policy-governed root-cause correlation; retries never multiply counters or duplicate transitions.
7. **Confirmation:** independent manifest/reference/truth evidence rather than inferring causes solely from PSI or NULL joins; separate confirmed impact from verified root cause.
8. **Mitigation & correction:** audited quarantine/gates, incremented source revisions, idempotent reprocessing, DQ re-evaluation on exact snapshots without erasing prior outcomes.
9. **Recovery:** source completeness, P/F/U/N/A/M accounting, uniqueness/current projection checks, and applied decision versions across all three required consumers.
10. **Metrics:** completed/open/censored/unknown counts, mean/median/p90, matured SLO compliance, sample size, cutoffs, definition/grouping versions, plus truth-reviewed detector FP/FN.
11. **Alerting:** SLIs for source, detector, on-call, reference, validator, and consumers; live pending ages/deadlines; explicit owner routes; independent metric-pipeline heartbeats.
12. **Safety:** zero PII in metric labels or plaintext logs; ACL/hash/retention/audits on evidence vaults.
13. **Reopens:** episode versioning and false-fix tracking; backfills never erase historical timeliness breaches.
14. **Closure:** proof across scope/rules/versions, consumer checkpoints, RCA/prevention owners, and updated metric revisions on late corrections.

**Final takeaway:** a system cannot be judged merely by how fast **tickets get closed**. What it must prove is **when the issue began, when it was spotted, whether it was real, how risk was contained, whether data truly healed, and whether downstream consumers actually updated**.

## 20. Implementation Checklist and Takeaways

### 20.1. Incident Definitions and Milestones

- [ ] Maintain versioned **incident grouping**, correlation/dedup, and reopen policies.
- [ ] Distinguish **record DQ FAIL**, **reference U**, **MISSING_RESULT**, **alerts**, **confirmed incidents**, and **false alarms**.
- [ ] Separate incident grain from rule instance, alert, raw delivery, and consumer receipt grains.
- [ ] Record `tenant/source/partition/window/data_product` and expected population from manifests.
- [ ] Classify onsets as `EXACT/BOUNDED/UNKNOWN` with evidence and bounds; never fake onset from detection.
- [ ] Track `occurred_at/recorded_at`, time zones, clock health, and causal sequence.
- [ ] Separate `first_suspected/detected/human_ACK/confirmed`; never equate bot ACKs with confirmed evidence.
- [ ] Separate `mitigated/source_corrected/revalidation/verified_resolved/consumer_recovered/closed`.
- [ ] Track retries/reopens via `episode_no` and event revisions without overwriting earlier stages.
- [ ] Group shared-cause issues under one approved incident while keeping affected record/alert counts at proper grain.

### 20.2. Proper Denominators for KPI Design

- [ ] Attach `definition_version, start_stage, end_stage, eligible cohorts, grouping version` to every metric.
- [ ] Compute `TTD` from true onset (or report bounds/unknown), never from `detected_at`.
- [ ] Measure `TTA` and `TTC` separately; human acknowledgment is not proof confirmation.
- [ ] Never equate `TTM` with `TTVR` or source fixes with consumer recovery.
- [ ] Avoid bare `MTTR` without explicit formulas; specify `confirmed→verified` or `onset→consumer` end-to-end.
- [ ] Pair completed-only means with **completed/open/censored/unknown-onset** counts.
- [ ] Display `age` and `deadline_remaining/breached` for open incidents so they never vanish from dashboards.
- [ ] Score SLOs on matured cohorts; neither count immature open cases as met nor prematurely breached.
- [ ] Control for severity/source/family mix, sample size, and grouping policy before comparing trends.
- [ ] Keep false alarms out of true-incident means; track `time_to_dismiss` and FP share separately.
- [ ] Check missed incidents via independent truth/sources; detected-only MTTD never proves recall.
- [ ] Treat negative durations or out-of-order milestones as measurement integrity issues, never `ABS()`.
- [ ] Version business calendars for business-hours SLOs instead of raw wall-clock SQL.
- [ ] Emit metric revisions for late data and onset/classification updates without deleting history.

### 20.3. Collecting Logs, Evidence, and Metrics

- [ ] Store incident/episode stage events append-only with idempotent `transition_id`s.
- [ ] Bind evidence, actor, source snapshot, rule/reference versions, and causal sequence to every stage event.
- [ ] Maintain independent manifest/expected-key inventories so **completely missing sources** surface.
- [ ] Require proof for confirmed DQ FAILs; keep unready references U or track separate reference-availability incidents.
- [ ] Verify evidence via hashes, locators, ACLs, and retention rather than trusting self-reported `sealed=true`.
- [ ] Use logs/traces to diagnose step latencies, never relying on sampled logs for final incident counts.
- [ ] Persist numerators, denominators, open/unknown/censored counts, cutoffs, and definition versions in metrics.
- [ ] Restrict metric labels to low-cardinality keys; never emit `incident_id, customer_id, payload_hash, evidence_ref`.
- [ ] Monitor independent scheduler/expected-window heartbeats to catch dead monitors.
- [ ] Display `metric_age` and states `NO_DATA/PROVISIONAL/COMPLETE_AS_OF_CUTOFF` on dashboards.
- [ ] Ensure retries and uncertain commits never duplicate stage events, counters, decisions, or consumer side effects.
- [ ] Enforce ACLs, retention/erasure, and access audits on evidence vaults and PII.

### 20.4. Remediation and Closing the Feedback Loop

- [ ] Bind every issue to owners/OLAs, severity, and business impact, not bare alert counts.
- [ ] Triage cleanly across false alarms, valid exceptions, DQ defects, reference delays, and measurement outages.
- [ ] Record containment milestones and residual risk for quarantines/gates/rollbacks without claiming data fixed.
- [ ] Create new source revisions on correction rather than deleting faulty raw records or decisions.
- [ ] Revalidate against exact source/rule/reference snapshots covering P/F/U/N/A/M and manifests.
- [ ] Verify backfill/replay idempotency and uniqueness so amounts/records never duplicate.
- [ ] Verify consumer recovery via applied versions/checkpoints across **every required consumer**.
- [ ] Retain historical timeliness breaches even after current completeness catches up.
- [ ] Gate incident closure on verified evidence, owner sign-off, RCA, prevention owners, and observation windows.
- [ ] On reopen, preserve first resolution, add episodes, and track **sustained recovery and reopen rates**.
- [ ] Evaluate teams using speed paired with false alarms, missed incidents, evidence completeness, and reopen risk.

### 20.5. Core Principles Summary

1. **Never measure time against ambiguous state names.** Detection, confirmation, source correction, revalidation, consumer recovery, and ticket closure are distinct milestones.
2. **Know exactly which population you are measuring.** Alerts ≠ incidents ≠ defective records; open cases, unknown onsets, and false alarms must never vanish or score as 0-minute fixes.
3. **Milestones require independent evidence.** Event times, source manifests, reference readiness, snapshots, actor/event logs, and causal sequences anchor TTD/TTC/TTVR trustworthiness.
4. **A single average duration cannot govern operations.** Pair it with eligibility, completed/open/censored/unknown counts, distributions, matured SLO compliance, severity/source cuts, and detector FP/FN.
5. **Remediation requires revalidation and downstream reconciliation.** Mitigation only slows spread; source fixes remain candidates until checked; consumer recovery requires verified applied versions.
6. **Version revisions instead of prettifying history.** Late arrivals, reference fixes, and reopens produce new metric/decision revisions while preserving historical SLA breaches.
7. Within **DATA_QUALITY**, combine profiling, rules across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, PostgreSQL, Java 17, expected source manifests, evidence ledgers, and incident timing to measure **detection speed, confirmation rigor, and remediation effectiveness** without distorting denominators or evidence.
