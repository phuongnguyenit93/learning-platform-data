# Measuring Detection Effectiveness in Security Assurance

## 1. Why Does "Having Detection Rules" Not Equal "Effective Detection"?

A SIEM can hold hundreds of detection rules, millions of events, and thousands of daily alerts while still missing dangerous behavior. Conversely, a rule that rarely fires is not necessarily useless: it may target low-probability, high-impact behavior. Thus, **rule counts, log counts, and alert counts do not self-prove detection capability**.

In the **Detection engineering** chapter of the **SECURITY_SECURITY_ASSURANCE** module, measuring detection effectiveness is the process of collecting and analyzing **verifiable evidence** to answer: *does the platform observe the right protected behaviors, detect them under appropriate conditions, alert fast enough with minimal noise, and sustain effectiveness after changes?*

This serves the overarching goal of security assurance: linking **risk → security objective → requirements → security control → testing/measurement → audit → finding remediation → re-verification**. Detection is a control supporting awareness and response, not proof that the system cannot be breached.

For instance, an approved requirement states:

> In production environments, special administrative privilege grants must emit audit events, trigger appropriate alerts, and reach on-call channels within defined time limits.

To declare the control met, you must know at least: whether log sources emit the right events, whether pipelines deliver them, whether rules match, whether alerts get suppressed, how long event-to-delivery takes, and whether on-call responders follow process. Checking `rule: enabled` alone answers none of those questions.

### Learning Outcomes

After this lesson, learners can:

1. Define **units of measurement, scope, ground truth**, and pass criteria for a detection use case.
2. Calculate and interpret **precision, recall, false-positive rate, and F1** from a labeled test suite.
3. Distinguish **coverage**, **source observability**, **pipeline reliability**, **detection latency**, and **alert-handling quality**.
4. Design controlled tests—from source events to alerts and cases—to uncover blind spots.
5. Build evidence packages and detection improvement workflows with owners, rule versions, findings, retests, and drift tracking.

## 2. Defining the Right Unit of Measurement

Before computing any ratio, agree on what "one detection outcome" means.

| Unit | Example | Best Suited to Measure |
|---|---|---|
| **Source event** | One IAM role-change event with distinct `event_id` | Telemetry coverage, parse success, ingestion lag |
| **Rule match** | One correlation predicate satisfied on data | Logic quality and rule evaluation |
| **Alert** | One or more matches bundled into an alert | Alert precision, noise, delivery latency |
| **Case/incident** | Multiple alerts belonging to one triaged affair | Investigation capacity, handled situations, outcomes |
| **Test scenario** | One behavior simulation tagged with `test_run_id` | Scenario detection rate, end-to-end test success |
| **Attack step/technique** | One action within a threat emulation scenario | Verified technique scope |
| **Asset/source** | One endpoint, workload, cloud account, identity tenant | Monitoring coverage across assets |

You cannot directly compare **50 alerts** against **40 incidents** without grouping rules. One behavior may emit 12 events, match three rules, yet require only one useful alert/case; measuring per event versus per alert yields different figures.

**Meaningful denominators matter:** "detected 9/10 simulations of behavior X" differs starkly from "detected 9/10 techniques in the full threat model." The first reflects executed tests; the second requires a defined technique set, scenario representativeness, and operational conditions.

### From Claim to Metric

Example control `DET-ADMIN-01`:

- **Claim:** detects out-of-process admin privilege grants in production identity tenants.
- **Scope:** tenant/role/event type, audit sources, log collectors, rules, and handling queues.
- **Expected behavior:** qualifying events create high-severity alerts routed accurately within approved time bounds.
- **Test unit:** one privilege-change scenario tagged with `test_run_id`; deduplicate alerts per test run rather than counting duplicates.
- **Success:** verify source event, ingest, rule match, alert, delivery, and corresponding outcome.
- **Limitations:** covers only tested action paths, API versions, and environments; other paths require separate checks.

## 3. Ground Truth: What Defines "Right" and "Wrong"?

**Ground truth** is a trustworthy label set identifying which cases truly belong to the target behavior class and which do not. In controlled tests, "positive" and "negative" scenarios are known upfront. In production incidents, labels typically require investigation, can remain incomplete, or shift as new evidence emerges.

| Label Source | Strengths | Limitations |
|---|---|---|
| Approved test scenarios verified at source | Known generated behavior, timing, and expected outcome | May lack the diversity of live operations |
| Controlled purple-team/adversary emulation | Verifies action chains close to live operations | Must stay bounded; cannot represent every variant |
| Investigated and concluded incidents | Grounded in live production context and real impact | Biased toward incidents that were actually detected |
| Analyst-labeled alerts | Useful for estimating precision over triaged samples | Labels like "benign," "false positive," or "unknown" may be applied inconsistently |
| Synthetic/replayed events | Repeatable and comparable across rule updates | Injecting mid-pipeline skips earlier stages |
| Independent audits/sample reviews | Uncovers SOC labeling bias or drift | High cost, small samples, residual uncertainty |

**Never treat untriaged alerts as false positives.** Separate `"unknown/pending"` states; feed only trustworthy labeled samples into confusion matrices. Never assume un-alerted events are true negatives, since suspicious activity may simply have gone unobserved.

Archive `label_source`, `label_version`, `reviewer`, `reviewed_at_utc`, `confidence`, dispute-resolution notes, and evidence references. If investigations revise labels, recompute metrics on the exact same dataset while retaining assessment history.

## 4. Confusion Matrix and Four Outcome Types

Over a **fully labeled test set** sharing the same measurement unit and observation window, build a confusion matrix:

| Ground truth \ Detection result | Timely detection | No timely detection |
|---|---:|---:|
| **Target behavior present** | **TP – True Positive** | **FN – False Negative** |
| **Target behavior absent** | **FP – False Positive** | **TN – True Negative** |

Define how alerts map to scenarios. For instance, a rule firing 4 duplicate alerts for one positive test may count as **1 TP per test scenario** alongside **3 duplicate alerts** tracking noise. Never count 4 TPs to inflate recall.

**Late detections:** if acceptance criteria require alerting within five minutes, an alert arriving after seven minutes does not count as a **timely** TP. Report separately that detection eventually fired yet **end-to-end SLO FAILED**. Lock counting rules before running tests—never redefine criteria after viewing outcomes.

### Consistent Numeric Example

Suppose an assessment runs 40 positive and 200 negative scenarios under identical rules and conditions, each with confirmed labels. Outcomes:

| Outcome | Count | Meaning |
|---|---:|---|
| TP | 32 | 32 target scenarios alerted on time |
| FN | 8 | 8 target scenarios missed or alerted late |
| FP | 10 | 10 normal scenarios triggered alerts |
| TN | 190 | 190 normal scenarios triggered no alerts |
| **Total** | **240** | 40 positive + 200 negative |

This is **hypothetical data for a test suite**, not a production assessment result. In live operations, confirming TNs across all normal activity is nearly impossible; thus operational reports emphasize precision on triaged alerts and detection success across positive tests rather than fabricating system-wide confusion matrices.

## 5. Precision, Recall, FPR, F1, and Practical Meaning

### 5.1. Precision — Out of Emitted Alerts, How Many Are Relevant?

\[
\mathrm{Precision} = \frac{TP}{TP+FP}
\]

Using the example: `32 / (32 + 10) = 76.19%`.

Low precision indicates many alerts within the labeled set do not belong to the target group, driving triage cost and **alert fatigue**. However, precision depends on the **positive base rate in the sample**; never carry numbers directly from a balanced test set into production when base rates diverge sharply.

### 5.2. Recall — Out of Target Behaviors, How Many Were Caught?

\[
\mathrm{Recall} = \frac{TP}{TP+FN}
\]

Example: `32 / (32 + 8) = 80%`.

Recall measures **completeness** over the known positive set. High recall on synthetic tests does not prove coverage of untested variants. A rule can score high recall repeating one test pattern while failing on other behaviors or environments.

### 5.3. False-Positive Rate and True-Negative Rate

\[
\mathrm{FPR} = \frac{FP}{FP+TN},\qquad
\mathrm{TNR} = \frac{TN}{FP+TN}
\]

Example: FPR = `10 / (10 + 190) = 5%`; TNR = `95%`.

FPR requires labeled negatives. It **differs** from `"fraction of alerts that are false positives"` (`FP/(TP+FP)`), commonly called *false discovery rate*. Mixing these denominators renders reports meaningless.

### 5.4. F1 and Overall Accuracy

\[
F_1 = \frac{2PR}{P+R}
    = \frac{2TP}{2TP+FP+FN}
\]

Example: `64 / (64+10+8) = 78.05%`.

Accuracy:

\[
\mathrm{Accuracy} = \frac{TP+TN}{TP+TN+FP+FN}
\]

Example: `(32+190)/240 = 92.5%`. That looks high, yet **does not isolate detection ability on dangerous scenarios**. In systems where genuine attacks are ultra-rare, a classifier nearly always predicting "normal" achieves high accuracy while missing almost every threat.

**Conclusion:** no single metric is "best." For high-consequence behaviors, prioritize recall and low latency; for high-volume, triage-expensive rules, precision and alert load matter heavily. Set priorities from threat models and SOC capacity rather than mechanically optimizing F1.

## 6. The Base-Rate Paradox and Test-Suite Limits

In production, target behaviors are far rarer than normal activity. A rule with high recall and low false-positive rate can still emit floods of false positives when negative volume is massive.

Consider an illustrative measurement:

- 100 positive cases;
- 100,000 negative cases;
- 90% Recall;
- 1% FPR.

Then TP = 90, FN = 10, FP = 1,000, TN = 99,000. Precision drops to roughly **90/1,090 = 8.26%**. These numbers are illustrative only, yet prove why **test samples and real-world base rates** must accompany metrics.

Never infer production precision from lab recall/FPR measured in a different environment. Evaluate representativeness across:

- Asset types, identities, applications, environments, and operating hours.
- Event languages and schemas, normal business workflows, peak loads.
- OS version and cloud API distributions.
- Behaviors seen in real triage data plus unlabeled populations.
- Sampling methods, deduplication rules, and rule edits within the measurement window.

Small samples make metrics swing wildly. A `1/1` passing positive test equals "100%" yet offers virtually no basis to claim reliable detection. Reports should publish **sample sizes, test conditions, measurement windows, and uncertainty**; use statistical confidence intervals where sample size and sampling design permit.

## 7. Coverage: "Having a Rule" vs. "Observing and Detecting"

Detection coverage is multi-layered; it cannot be reduced to `"% of ATT&CK techniques mapped to rules."`

| Coverage Layer | Question | Evidence |
|---|---|---|
| **Risk/use-case coverage** | Which critical threats have use cases and owners? | Threat model, risk register, control mapping |
| **Asset/source coverage** | Do all assets needing telemetry have active sources? | Inventory reconciled with live heartbeats/events |
| **Telemetry/field coverage** | Are right event types and required fields present for detections? | Source audit config, schema validation, sample events |
| **Rule coverage** | Does detection logic exist for target behaviors in scope? | Rule repo, mappings, versions, scope |
| **Enforcement/evaluation coverage** | Are rules enabled, loaded, and running on right data? | Engine state, rule eval logs, selectors, queries/schedules |
| **Tested behavioral coverage** | Which scenarios actually trigger timely alerts? | Test catalog, ground truth, test runs/results |
| **Response-chain coverage** | Do alerts reach the right channels and get acknowledged? | Delivery receipts, cases, acknowledgments, on-call schedules |

**MITRE ATT&CK mapping** helps organize techniques and detection hypotheses. However, tagging a rule with a technique ID does not prove it detects every way to perform that technique. Pair mappings with **concrete data paths, detection conditions, executed tests, and limits**.

Example: out of 20 priority techniques, 15 have rules, 10 were tested, and 8 passed tests. Report:

- Rule-mapped coverage: **15/20** priority techniques.
- Tested coverage: **10/20** priority techniques.
- Passed tested coverage: **8/20** priority techniques.

Never write `"80% of techniques detected"` when 8/10 tested techniques passed and 10 remain untested; keep denominators and meanings explicit. You may report **8/10** separately as the pass rate among tested items alongside both perspectives.

## 8. Data Reliability and Detection Pipeline Health

For rules to work, **sources and pipelines** must work. When a detection fails, isolate where the fault occurred before editing rule logic.

```mermaid
flowchart LR
  A["Verified test behavior<br/>ground truth"] --> B["Source event"]
  B --> C["Collector / queue"]
  C --> D["Ingestion + parse"]
  D --> E["Rule evaluate / correlate"]
  E --> F["Alert + suppression"]
  F --> G["Delivery / case"]
  G --> H["Triage / action"]
  B -.-> I["Evidence: source ID/timestamp"]
  D -.-> J["Evidence: parse, drops, lag"]
  F -.-> K["Evidence: rule version, alert ID"]
  H -.-> L["Evidence: ack, outcome, retest"]
```

### Frequently Overlooked Failure Modes

- **Source blindness:** auditing disabled, event type unlogged, agent offline, endpoint un-onboarded.
- **Transport loss:** collector lost permissions, queue full, rate-limited, retries exhausted, network partition.
- **Parser drift:** field renamed or type changed, timestamp skewed, or event-type mapping outdated.
- **Rule execution:** rule disabled, wrong schedule, wrong tenant/index, query timeout, missing join key, bad threshold.
- **Suppression/dedup:** alerts silenced beyond planned duration, wrongly merged into unrelated cases.
- **Routing/response:** alerts exist yet delivery channel fails or routes to wrong on-call staff.

**Injecting synthetic events directly into a SIEM tests only stages downstream of injection.** To prove end-to-end operation, trigger signals at the source via **authorized, harmless actions** using a test identity, then trace the event ID through every hop.

If scanners lack permission to inspect sources or trace data, never default `"no errors seen"` to PASS. Record **INCONCLUSIVE** for the detection control when evidence is lacking, while separately assessing pipeline health and telemetry coverage controls.

### Measuring Source Coverage

\[
\mathrm{VerifiedSourceCoverage}
=\frac{\text{In-scope sources with verified telemetry}}
{\text{Total in-scope sources}}\times100\%
\]

`"Agent installed"` does not equal `"source delivering all mandatory events."` For low-frequency sources, use heartbeats, health metrics, or authorized synthetic events to separate legitimate quietness from lost data.

## 9. Measuring Detection and Response Latency

**Mean Time To Detect (MTTD)** is widely cited, yet systems use different start and end milestones. Good reports define formulas and timestamp sources explicitly.

| Milestone | Meaning | Notes |
|---|---|---|
| `t_action` | Behavior starts in ground-truth scenario | Clear in tests; not always known in live incidents |
| `t_event` | Event generated at source | Depends on clock synchronization |
| `t_ingest` | Pipeline receives and stores event | Measures transport/ingestion |
| `t_match` | Rule matches or engine decides | Not always logged separately by tools |
| `t_alert` | Alert created | Commonly recorded inside SIEM |
| `t_delivered` | Alert delivery acknowledged by target system | Does not guarantee responder read it |
| `t_ack` | On-call staff acknowledges receipt | Driven by schedules, paging, or cases |
| `t_triage` | Initial review starts/completes per definition | Not equivalent to containment/remediation |

Example formulas:

\[
T_{\mathrm{event\to alert}}=t_{\mathrm{alert}}-t_{\mathrm{event}}
\]

\[
T_{\mathrm{event\to delivery}}=t_{\mathrm{delivered}}-t_{\mathrm{event}}
\]

\[
T_{\mathrm{alert\to ack}}=t_{\mathrm{ack}}-t_{\mathrm{alert}}
\]

These quantities are not interchangeable. A rule firing in 10 seconds with 15-minute paging lag **fails** a two-minute delivery control. Conversely, timely alerts do not prove analysts triaged accurately.

**Report latency as distributions:** medians/p50 and p95/p99 over adequate samples reveal far more than single averages, exposing long latency tails. State sample size, timeframe, non-alerting scenarios, and timeout handling (never drop failed samples just to make latency look better).

**Clock skew:** verify source clock sync, timestamp precision, timezones, and event delays. When timestamps cannot be trusted, latency results become `INCONCLUSIVE`; fix clock sync or pick more reliable reference milestones.

## 10. Measuring Noise, Alert Fatigue, and Handling Cost

Precision measures accuracy solely within **labeled subsets**. For SOC operations, measure actual operational burden too:

| Metric | Purpose | Interpretation Warning |
|---|---|---|
| Alerts/day by rule and asset group | Assess queue capacity | High volume may stem from real attacks or overly broad rules |
| Distinct cases/alerts | Separate duplicates from incident counts | Aggressive dedup can mask independent events |
| False-positive alerts/day | Confirmed noisy workload | Compute only over investigated/trustworthily labeled alerts |
| Duplicate/reopened rate | Assess grouping and suppression | Count consistently across events/alerts/cases |
| Median/p95 triage time | Effort and response lag | Segment by severity and shift schedules |
| Benign-pattern distribution | Spot noisy legitimate workflows | Do not tune too broadly and spike FNs |
| Alert-to-case conversion | Track triage workflow outcomes | "No case opened" does not equal false alert |
| Analyst feedback / label quality | Find blind spots and refine rules | Subjective feedback requires labeling guidelines |

Example: a rule emits 300 alerts/day; 60 inspected alerts confirm benign at 4 minutes each on average. Across those 60 alerts, estimated effort is **240 minutes**. Never extrapolate that all 300 alerts are false positives or total SOC cost is 20 hours without classifying the rest. Reports must state **analyzed sample**, sampling bias, and unclassified cases.

When tuning thresholds, plot **precision–recall trade-offs** on the same labeled dataset, checking high-risk scenarios and alert volume separately. A change cutting 50% of alerts while dropping critical behaviors is a risky trade-off, not automatically an improvement.

## 11. Designing a Reproducible Detection Testing Program

A detection engineering program needs a **test catalog** linked to risks/use cases and data requirements—not just a folder of queries.

### 11.1. Structure of Each Test

1. **Test ID, control ID, and objective:** specify which behavior must be detected and under which version.
2. **Approvals and safety boundaries:** environment, test targets, timing, accountable owners, rollback, on-call pre-notification.
3. **Ground truth:** behavior to trigger, timestamps, test identities, identifying markers for tracing.
4. **Injection path:** at live source, controlled replay, or synthetic injection at a defined point; explicitly state which layer is proven.
5. **Expected result:** rule ID, severity, correlation, single vs. multiple alerts, latency limits, route/case.
6. **Negative/control tests:** similar legitimate activities, non-matching scenarios, exclusion logic verification.
7. **Raw evidence:** source events, ingest status, rule evaluations, alerts, delivery/triage, and errors.
8. **Decision and retest:** `PASS`/`FAIL`/`INCONCLUSIVE`, root cause, finding ID, fixed version, and retest.

### 11.2. Testing Tiers

| Test Type | Best Proves | Limitations |
|---|---|---|
| Query/parser unit tests on fixtures | Logic and schema on known inputs | Ignores sources, transport, routing |
| Labeled log replay in test environment | Stability across rule edits, version comparisons | Historical/sampling bias |
| SIEM + alert routing integration tests | Rule matches, notifications, case workflows | Skips hops upstream of injection |
| Approved end-to-end benign simulation | Source → ingest → detection → delivery | Covers only tested cases and environments |
| Controlled purple-team exercises | Behavior breadth, sequences, blind spots | Operational risk; cannot cover every variant |
| Production shadow/dry-run (if supported) | Volume and impact estimates on live data | Shadow mode does not prove live enforcement/notifications |

You do not need destructive actions, real data exfiltration, or real privilege hijack to measure detection. Use test identities, simulated environments, authorized audit actions, synthetic sources, and verified methods agreed with system owners. Potentially disruptive actions require separate approval processes.

### 11.3. Test Matrix for Admin Privilege Changes

| Case | Test Scenario | Expected |
|---|---|---|
| T01 | Grant high admin role in approved test environment | Alert on right rule, right channel, on time |
| T02 | Read IAM metadata without changing privileges | No admin-role-change alert |
| T03 | Modify non-control role outside scope | Handled per scope without misfiring |
| T04 | Test run from another in-scope tenant/region | Still detected when control covers it |
| T05 | Source event differs in fields/timestamps from prior version | Parser/rule does not silently skip |
| T06 | Collector disconnects in test environment | Health alert; detection control judged per missing-data rules |
| T07 | Rule suppression active | Does not silence positive tests against policy |
| T08 | Newly deployed rule version | New test and baseline comparable to previous version |

## 12. Detection Logic Example and Illustrative Rule Test

Rule records must capture **current state, query, version, inputs, and alert behavior**. Below is illustrative pseudocode, independent of any SIEM syntax:

```text
rule_id: det-admin-role-change
rule_version: v3
scope: production identity audit
required_fields:
  - event_type
  - actor_id
  - target_id
  - resource_id
  - event_time

when event_type == "iam.role_assignment_changed"
  and target_role in APPROVED_HIGH_PRIVILEGE_ROLE_SET
  and environment == "production":
    create alert(severity="high", correlation_key=event_id)
    route to security_oncall

exceptions:
  - approved change window is metadata for triage
  - do not silently suppress every admin-role event
```

This example highlights the **difference between detection conditions** and **alert evaluation**. Clarify whether the rule intends to alert on all admin privilege changes or only **unapproved** ones. Distinguishing `"authorized/unauthorized"` via change tickets requires enrichment steps and ticket evidence—authorization cannot be inferred from event type alone.

Sample test fixture with two synthetic events containing zero real info:

```json
{
  "test_run_id": "det-test-20261128-01",
  "events": [
    {
      "id": "evt-positive-01",
      "event_type": "iam.role_assignment_changed",
      "target_role": "high-privilege-role",
      "environment": "production",
      "expected_alert": true
    },
    {
      "id": "evt-negative-01",
      "event_type": "iam.role_assignment_viewed",
      "target_role": "high-privilege-role",
      "environment": "production",
      "expected_alert": false
    }
  ]
}
```

**Note on test data:** if a rule processes events tagged `synthetic_test` differently from real data, disclose that limit; passing on fixtures alone does not prove production paths. Separate parser, rule, and end-to-end coverage to avoid overstating assurance.

## 13. From Test Event to a Standard Evidence Record

Illustrative **simulated** YAML record containing links enabling an auditor to re-verify:

```yaml
assessment_id: det-assurance-20261128-010
control_id: DET-ADMIN-01
baseline_version: security-detection-v4
scope:
  environment: production-test-scope
  source_id: identity-audit-main
  rule_id: det-admin-role-change
  rule_version: v3
  assessment_unit: test_scenario
expected:
  event_type: iam.role_assignment_changed
  alert_route: security_oncall
  max_event_to_delivery_seconds: 300
test:
  test_run_id: det-test-20261128-01
  authorization_ref: TEST-APPROVAL-143
  label: positive
  label_source: controlled_test
observed:
  source_event_id: evt-positive-01
  occurred_at_utc: "2026-11-28T03:00:00Z"
  ingested_at_utc: "2026-11-28T03:00:15Z"
  rule_matched_at_utc: "2026-11-28T03:00:25Z"
  alert_id: alert-301
  alert_created_at_utc: "2026-11-28T03:00:27Z"
  delivered_at_utc: "2026-11-28T03:01:09Z"
  delivery_seconds: 69
  route: security_oncall
assessment:
  result: PASS
  evaluator_version: det-eval-v2
  limitations:
    - "One approved scenario; does not measure unseen variants"
collection:
  collector_id: assurance-reader
  collected_at_utc: "2026-11-28T03:05:00Z"
  outcome: success
raw_evidence:
  source_ref: "secure-evidence/DET-ADMIN-01/source-event.json"
  ingestion_ref: "secure-evidence/DET-ADMIN-01/ingestion.json"
  rule_ref: "secure-evidence/DET-ADMIN-01/rule-revision.json"
  alert_ref: "secure-evidence/DET-ADMIN-01/alert-301.json"
  delivery_ref: "secure-evidence/DET-ADMIN-01/delivery.json"
  checksum_manifest_ref: "secure-evidence/DET-ADMIN-01/checksums.sha256"
owner: detection-engineering
```

The `PASS` outcome above is **simulated data**, proving criteria for one scenario when sources and timestamps are verified. It does not establish statistical precision/recall like Section 4; ratios require **multi-sample test suites** with consistent labels and units.

### Requirements for an Evidence Record

| Group | Required Metadata | Question |
|---|---|---|
| Claim and scope | `control_id`, `rule_id`/version, asset/source, baseline version | Which control is measured, and where? |
| Ground truth | Scenario, label, label origin, timestamp | How do we know it should or should not alert? |
| Raw data | Event ID, input schema, raw artifacts, ingest outcome | Can we prove the signal reached the system? |
| Rule/evaluation | Rule revision, mode, match/suppress outcome, rationale | Which logic executed? |
| Alert/response | Alert ID, route, delivery receipt, case/ack if required | Did the alert reach the right channel? |
| Timing | UTC per hop, clock-skew bounds | Was it on time? |
| Verdict | Evaluator version, `PASS`/`FAIL`/`INCONCLUSIVE`, limitations | Can the verdict rationale be reconstructed? |
| Integrity | Raw refs, checksums/manifests, access logs, retention | Can exact assessment data be retrieved? |

Raw file hashes detect content tampering **only if the original manifest is reliably protected**; hashes alone cannot prove collectors read the right source or events truly occurred. Authenticate collectors, protect write permissions, audit activity, synchronize clocks, and restrict evidence access.

## 14. Rules for Verdict Conclusions: PASS, FAIL, and INCONCLUSIVE

Each control needs pre-approved measurement and decision rules.

| Outcome | When Applied | Next Action |
|---|---|---|
| `PASS` | Scope and sources valid, ground-truthed tests, fresh evidence meeting criteria | Archive evidence, monitor rule/telemetry drift |
| `FAIL` | Valid source and test conditions, yet rule misses, misfires, lags, or misroutes against requirements | Open finding, prioritize, assign owner, fix, and retest |
| `INCONCLUSIVE` | Lacking collection rights, unproven source event, untrusted clocks, lab errors, or insufficient data | Document cause, collect missing checks; never force PASS |
| `NOT_APPLICABLE` | Use case inapplicable under approved scope/baseline conditions | Record rationale and approver where needed |
| Risk-accepted exception | Time-bound decision accepting unmet criteria with compensating controls | Retain actual measured status; track `exception_id` separately |

Example timeliness decision rule:

```text
if not applicable_to_scope(test, control):
    return NOT_APPLICABLE

if not verified_ground_truth(test):
    return INCONCLUSIVE with reason

if source_event_unavailable_and_source_health_unknown:
    return INCONCLUSIVE with source_gap

if evidence_clock_quality_insufficient:
    return INCONCLUSIVE with clock_skew_reason

if test_is_positive and verified_source_event and
   no_valid_alert_by_deadline:
    return FAIL with missed_detection

if test_is_positive and valid_alert_delivered_after_deadline:
    return FAIL with excessive_latency

if test_is_negative and matching_alert_created:
    return FAIL with false_positive_for_test

return PASS if all acceptance criteria are verified
```

**Distinguish controls:** when an audit source is confirmed disabled, the **telemetry enabled** control may `FAIL`, while **detection accuracy** may be `INCONCLUSIVE` due to missing rule inputs. Report both findings/limits rather than equating `"no alerts"` with `"no behavior."`

### When Is "No Alert" a FAIL?

- **FAIL:** authorized test action confirmed to emit source event, sources and pipelines supplied complete data, rule is in scope, and the deadline expired without the expected alert.
- **INCONCLUSIVE:** cannot prove test action emitted an event; lack source query rights; data lost at an unknown stage; clock skew prevents confirming evaluation windows.

If tests pinpoint collector failure, record **FAIL end-to-end detection** when claims cover the whole chain alongside a pipeline finding—while **rule-level metrics** remain `INCONCLUSIVE` because the rule received no input. Claim scope always governs classification.

## 15. Assessing Effectiveness Over Time and Detecting Regressions

One `PASS` measurement reflects conditions only at runtime. Detections easily degrade when:

- Log sources alter schemas, field names, or retention.
- Endpoint agents upgrade/shift policies, or cloud audits reconfigure.
- SIEM indexes/tenants/schedules change, or parsers drop events.
- Rule thresholds, aggregation windows, exclusions, suppressions, or routes change.
- Legitimate business workflows shift, driving up false positives.
- Attackers evolve techniques while use cases remain static.
- New data sources launch outside rule scopes.

### Continuous Assurance Process

1. **Baseline:** version rules, test catalogs, mandatory sources, target SLAs, and metric definitions.
2. **Pre-merge tests:** unit/fixtures, replays on labeled data, negative tests, and risk reviews.
3. **Staging/integration:** verify parsers, pipelines, and alert routing in isolated environments.
4. **Controlled rollout:** canary/shadow modes per platform capabilities; monitor alert volume, triage precision, and latency.
5. **Production validation:** run approved checks within live scope without disrupting systems.
6. **Continuous monitoring:** rule health, coverage, ingestion errors, dropped events, latency, analyst feedback, and drift.
7. **Finding & retest:** pinpoint root cause, fix rule/pipeline/route, rerun original fixtures plus new scenarios, save before/after evidence.

**Compare A/B rule versions on compatible test sets.** If rule v2 hits 90% precision on 20 triaged alerts while v3 hits 80% on 500 alerts from another environment, you cannot conclude v3 is worse from two percentages alone. Record sampling strategies, labels, class mixes, thresholds, windows, and suppression logic.

When updating rules, regression-test both past TPs and FNs. A rule fixing operational false positives can inadvertently drop recall for sensitive admin groups; keep both sides in the test catalog.

## 16. KPIs/SLOs and Scorecards for Governance

Review metrics by detection use case **risk tier**, with appropriate owners and review cadences. No universal `"95% precision"` or `"5-minute MTTD"` fits every system.

| Axis | Metric | Unit / Evidence | Decision Supported |
|---|---|---|---|
| **Observability** | Verified source coverage, missing required fields | Source/control pairs, coverage reports | Need to onboard sources or fix parsers? |
| **Detectability** | Positive scenario success, recall on labeled suite | TP/FN, test catalog, rule revisions | Which cases does the rule miss? |
| **Alert quality** | Precision, false-positive volume, unresolved labels | Labeled alerts/cases, sampling reports | Need rule or triage tuning? |
| **Timeliness** | p50/p95 event-to-alert/delivery and SLO attainment | Timestamps, delivery receipts | Are handling times breaching limits? |
| **Reliability** | Rule eval success, source heartbeats, ingest/drop/parse errors | Health metrics, error logs | Risk of blind monitoring? |
| **Use case breadth** | Risk/technique scenarios mapped, tested, passed | Threat models and test inventories | Which priority risks remain blind spots? |
| **Responsiveness** | Alert ack/triage SLO, accurate routing | Case histories, runbook evidence | Does on-call receive and act? |
| **Lifecycle** | Test age, rule age, overdue findings, exception expirations | Git, tickets, CI/test logs | Which retests or exception revocations are due? |

### Sample Scorecard (Hypothetical Data)

| Control | Scope | Outcome | Evidence Gap / Finding |
|---|---|---|---|
| DET-ADMIN-01 | Production identity | Positive tests 8/10 timely | 2 FNs; finding opened, investigating role-change paths |
| DET-ENDPOINT-02 | Bastion fleet | 44/50 hosts emit mandatory events | 6 hosts lack data; source coverage 88% |
| DET-NET-03 | Egress monitoring | 40 triaged alerts: 30 TP, 10 FP | Sample triage precision = 75%; check selection bias |
| DET-CLOUD-04 | Cloud IAM | Unable to read logs in 1 project | `INCONCLUSIVE`; missing audit read permissions |

Never average rows into `"detection effectiveness = 82%"` without an approved formula and risk weighting. Model-free composite averages mask **failing high-risk controls**.

## 17. Applied Scenario: High-Precision Rule Missing Attack Branches

**Context:** a detection use case aims to catch sensitive admin role edits across multiple identity providers and production cloud accounts. The rule was tuned after noisy normal alerts. SOC reports `"96% precision"` over 50 triaged alerts that month.

**Problem:** an authorized purple-team run executes 12 positive scenarios across three sources. Only 7 alert on time; 3 never reach the SIEM because a filter dropped the wrong event type, and 2 reach the SIEM yet miss the rule due to schema differences at one cloud provider.

**Accurate analysis:**

- 96% precision across **50 triaged alerts** does not measure recall on non-alerting behaviors.
- On the labeled suite, **scenario success is 7/12 = 58.33%**; assuming all 7 met deadlines, 5 end-to-end FNs remain.
- For the 3 missing ingestion, source/collector filtering is at fault; for the remaining 2, logic/parser/rule scope is at fault. Raising rule sensitivity alone cannot fix all five.
- Precision can remain 96% precisely because missed behaviors **never enter the triaged alert sample**.

**Remediation:** open separate findings for event filters and schema mappings; expand the test catalog across all three sources with per-source owners. Update pipelines/rules under change control, rerun all 12 positive scenarios, and add negative cases representing legitimate admin work. Monitor alert load and triage cost to prevent excessive noise.

**Finding closure evidence:** source event logs, ingest status, rule revisions, new test outputs, accurately routed timely alerts, and before/after reports with metric definitions and limits. Never close findings simply because a rule is enabled or alert volume rose.

This scenario underscores: **high precision does not guarantee high recall**; defending assurance claims demands knowing *which behaviors should have alerted yet failed to do so*.

## 18. Common Mistakes When Measuring Detection

| Mistake | Why Dangerous | Remedy |
|---|---|---|
| Counting rules and alerts as coverage | Does not prove rules run on right data or catch real threats | Map control–source–scenario; test behaviors |
| Measuring only precision on triaged alerts | Hides non-alerting FNs | Pair with positive tests and independent ground truth |
| Labeling unknowns as false positives | Distorts precision and masks untriaged backlogs | Separate pending/unknown and label quality |
| Counting duplicate alerts as multiple TPs | Inflates performance | Standardize test/event/case units and dedup |
| Using accuracy on class-imbalanced problems | Masks missed rare positives | Report recall, precision, FP workload, and base-rate context |
| Comparing metrics from different datasets | Ignores shifts in sample mix | Fix test catalog, window, version, and sampling method |
| Reporting MTTD without defining milestones | Uncomparable and unauditable | Specify action/event/alert/delivery/ack timestamps |
| Dropping timeouts from latency stats | Artificially improves distributions when tests fail | Report deadline misses, timeouts, and excluded counts |
| Injecting synthetic logs into SIEM and calling it E2E | Skips source/collector/transport | State injection point; test from source where needed |
| Treating zero alerts as "system secure" | May reflect blindness or broken rules | Check telemetry, rule health, and positive/negative tests |
| Optimizing FPs by blocking every noisy source | Spikes FNs, especially on high-risk use cases | Review against threat models and regression suites |
| Accepting exceptions and rewriting status to PASS | Hides residual risk | Keep measured verdict; govern time-bound exceptions separately |
| Not saving raw evidence/rule versions | Assessments become non-reproducible | Evidence packages, checksums, and change histories |
| Testing via dangerous actions in production | Creates unnecessary operational risk | Authorized simulations, dummy data, staging, rollbacks |

## 19. Exercise: Computing Metrics and Planning Quality Improvements

**Prompt.** Security Operations evaluates a rule detecting production admin privilege changes. The labeled test suite has **40 positives** and **200 negatives**:

- 32 positives alert on time; 8 positives are missed or late.
- 10 negatives false-alert; 190 negatives stay silent.
- Out of 50 in-scope sources, only 44 are confirmed shipping all required event types.
- Among the 8 FNs, 3 resulted from collectors failing to ship events, 3 from parsers dropping the role field, and 2 from overly strict rule thresholds.

### Tasks

1. Compute TP, FP, FN, TN, precision, recall, FPR, TNR, and F1. State denominators and the test-scenario unit.
2. Compute verified source coverage and explain why it **does not equal** recall.
3. Categorize findings by **source/collector**, **parser/schema**, and **rule logic**, assigning owners, evidence, and retest steps.
4. Design a representative positive and negative test matrix covering tenant/region, actor, role type, log source, and deployment timing.
5. Propose risk-based SLOs for event-to-alert and event-to-delivery; explicitly define timestamps, clock skew, and timeout handling.
6. Assemble an evidence package linking test run, event IDs, rule ID/version, raw logs, alert/case, evaluation outcome, and approval history.
7. Estimate the impact of raising sensitivity to recover the 2 threshold-caused FNs; **which metrics** must you track to prevent alert fatigue?

**Reference answers:**

- `TP=32, FN=8, FP=10, TN=190`.
- `Precision=32/42≈76.19%`; `Recall=32/40=80%`.
- `FPR=10/200=5%`; `TNR=190/200=95%`.
- `F1=64/82≈78.05%`.
- `Verified source coverage=44/50=88%`.
- These statistical rates describe **only the labeled test suite**; they cannot predict detection probability across all real-world attacks.

### Self-Assessment Questions

- Why can reliable recall never be computed from analyst-labeled TP/FP alerts without ground truth for missed behaviors?
- Are a 1% FPR and the false-positive rate among alerts the same quantity or two distinct quantities?
- What happens to precision when malicious behavior is ultra-rare and normal activity is massive?
- If an ATT&CK technique has a mapped rule that has never been tested, how should coverage reports record it?
- Why is testing directly inside the SIEM insufficient to prove source-host telemetry?
- If a rule emits an alert yet on-call notification arrives past deadline, how should detection-level and end-to-end controls be concluded?
- Which metrics ensure v3 improvements do not regress behaviors v2 previously caught?

## 20. Evidence Handover Checklist for Detection Effectiveness

Before concluding a detection control passes, assessors need:

- **Threat/use-case statement** and testable criteria approved by risk tier.
- **Inventory scope** of assets, telemetry sources, fields, rules, and routing paths.
- **Ground truth** from authorized tests or verified incidents; unknowns separated.
- **Rule ID/version**, filter/threshold/suppression configs, active/evaluation modes, and live log sources.
- **Measurement units and denominators** whenever publishing precision/recall/FPR, coverage, and test pass rates.
- **Raw evidence** across sources, pipelines, matches, alerts, deliveries/acks, and reliable timestamps.
- **Explicitly bounded verdicts:** `PASS`, `FAIL`, `INCONCLUSIVE`, `NOT_APPLICABLE`; exceptions tracked separately.
- **Findings and retests:** root causes, owners, deadlines, approved edits, and post-remediation measurements.
- **Protected, intact evidence:** artifact IDs, collecting agent/operator, UTC timestamps, trusted hashes/manifests, access controls, and retention.
- **Periodic tracking:** rule health, data drift, schema shifts, test age, FP workload, and uncovered high-risk scenarios.

**Measuring detection effectiveness** is not polishing KPI dashboards. It is proving, within a defined scope and with trustworthy evidence, that the system **sees critical behaviors, detects them on time, controls noise, and keeps working after changes**. Where blind spots or unverified data remain, reports must state unknowns explicitly and turn them into trackable remediation—embodying continuous security assurance across development and operations.
