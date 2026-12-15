# Anomaly-based alerting

## 1. What is anomaly-based alerting in IAM?

**Anomaly-based alerting** is an alert triggered when an activity or metric deviates significantly from expected behavior within a defined context. In IAM, context can be authentication flow type, application group, job role, environment, time of day, or a workload's history.

For example, 500 failed authentications in 5 minutes may be highly unusual for a small internal app yet normal for a high-volume login portal. Conversely, a single out-of-process admin privilege grant on a rarely used system may warrant immediate investigation despite very low total event volume.

Anomalies answer **“what differs from expectation?”**. They do not by themselves answer “is this an attack?”, “who caused it?”, or “which account should be blocked?”. A deployment, federation error, shift change, or delayed log ingestion can all generate anomaly signals.

The goal of alerting is to deliver the right evidence and context to someone able to evaluate it, with appropriate urgency. Achieving that requires designing data sources, baselines, alert-firing conditions, noise reduction, and response workflows together.

## 2. Distinguishing fixed thresholds, anomalies, and policy violations

| Mechanism | Compared against what? | Example in IAM | Main limitation |
|---|---|---|---|
| Fixed threshold | A pre-set mark | Technical error rate exceeds operational mark | Hard to fit every traffic level and group |
| Time-series anomaly | History of the same entity or group | Token refreshes surge vs. same time window | Needs baseline and handles seasonality, behavior shifts |
| Peer-group anomaly | Behavior of a group sharing similar traits | A workload's access pattern diverges from peers | Wrong comparison group yields wrong conclusions |
| Novelty | Traits not observed in historical scope | Workload requests an audience for the first time | New does not mean dangerous |
| Policy violation | An explicitly defined condition | Privilege granted without required approval | Depends on policy and evidence capture |

These mechanisms can complement one another. An explicitly prohibited action should not be allowed merely because it occurs frequently and has become “normal” in the data.

Similarly, anomaly alerting does not replace availability monitoring. If an entire authentication source stops responding, explicit error, timeout, and dependency-health checks are needed rather than waiting for statistical models to notice.

## 3. Starting from concrete investigative questions

A request like “turn on AI to detect all IAM anomalies” is too broad to operate and verify well. Select questions with clear data sources and follow-up actions.

| Question | Usable signals | Additional context needed |
|---|---|---|
| Did login flows change unusually? | Attempt counts, outcomes, failure rate, completion | App group, method, timing, identity source |
| Are more principals rejected during auth than normal? | Distinct principals in a controlled group | Counting method, data coverage, IdP outages |
| Are workloads acquiring tokens differently from usual? | Issuance rate, grants, requested audience, scopes | Deployment calendar, instance count, workload purpose |
| Did access permissions shift noticeably? | Role additions, grants, group changes | Actor, target, approvals, and org changes |
| Is privileged activity out of context? | Access timing, resources, action types | On-call schedule, approved tasks, emergency procedures |
| Is the observability system degraded? | Log latency, dropped sources, schema changes, event counts | Maintenance schedule, pipelines, and source reconciliation |

For each question, define upfront who receives the alert, what they need to inspect, and which decisions they can make. A detector with no accountable owner or next investigative step easily adds queue backlog while doing little to reduce risk.

## 4. Normalizing events before looking for anomalies

### 4.1. Choosing the observation unit

One login transaction can generate multiple requests, multiple MFA challenges, and multiple logs across gateway, IdP, and application. Summing all logs as independent attempts can make an apparent spike merely reflect an instrumentation change.

Specify clearly whether you are counting transactions, requests, authentication steps, permission changes, or administrative actions. Use a primary outcome source or proper deduplication when events are forwarded across multiple systems.

For example, login analysis must separate:

```text
MFA challenge issued          -> transaction in progress
One code entry rejected       -> outcome of a step
Login completed successfully  -> terminal outcome of transaction
Insufficient permission       -> authorization decision
```

Do not mix these units and build a baseline for a ratio generically called “failure”.

### 4.2. Context and attribute trustworthiness

Events may need occurrence time, ingestion time, source, environment, flow type, reason group, and permitted correlation info.

Distinguish attributes verified by trusted systems from client-supplied values. IP addresses may belong to shared proxies; geolocation has limited accuracy; user agents can be altered. Such attributes add context without proving who controls the request.

When tracking new locations or devices, account for VPNs, NAT, shared devices, and inference limitations. Never present inferred location as exact, definitive proof.

### 4.3. Data quality is an input to the decision

Late-arriving logs can pile many old events into a single ingestion timestamp. A connector stopping log delivery can drop failure counts to 0 without reflecting a security improvement.

Track at minimum:

- Which sources are sending data and their coverage.
- Latency between occurrence time and ingestion time.
- Rate of events failing parsing, missing fields, or duplicated.
- Changes in schemas, filters, sampling, and collector versions.
- Clock status and late-event handling rules.

When data quality fails detector requirements, output `insufficient_data` or an appropriate degraded status. Simultaneously emit telemetry-health signals; do not turn missing data into “no anomalies”.

## 5. Building context-appropriate baselines

### 5.1. Comparing the right peers

A baseline describes expected behavior, potentially based on history, peer groups, or governed configuration. It is not a list of authorized behaviors.

For instance, consider separating:

- Human logins from workload token issuance.
- Production from development environments.
- Administrative groups from regular user groups.
- Flows with different grant types or identity sources.
- Regions with differing usage histories and load scales.

Too little segmentation causes distinct populations to mask each other. Too much segmentation produces groups with only a few samples, unstable baselines, and high processing overhead. Choose granularity suited to investigative questions, with handling for sparse groups.

### 5.2. Seasonality, work schedules, and legitimate changes

Monday morning traffic differs from weekends; batch jobs may run overnight; operations teams may work shifts. Comparing everything to one flat average causes false alerts.

Baselines can be built by matching time windows or day types, alongside deployment calendars, organizational shifts, and approved maintenance. Granularity depends on actual historical volume.

Do not treat nighttime hours as automatically anomalous for every organization. A feature is meaningful only when tied to history, role, and intended use.

### 5.3. Cold starts and low-activity groups

New clients, new applications, or emergency accounts may lack enough history to learn an individual baseline. Use approved initial configs, suitable peer groups, or event- and policy-based detectors instead.

Lack of history must be displayed explicitly. Do not assign a seemingly precise anomaly score to an entity the system lacks enough data to evaluate.

A sensitive privilege grant in a low-traffic group may still require policy checks. Do not use a statistical detector's “insufficient samples” condition to turn off all controls for that group.

## 6. Choosing signals and detection methods

No single method fits every IAM signal.

| Signal or method | Usefulness | What must be controlled |
|---|---|---|
| Windowed counts | Easy to grasp when load or action counts surge | Traffic scale, window, duplicate events |
| Outcome ratios | Separates quality shifts from pure load growth | Consistent denominators, sample counts, outcomes |
| Historical expected bands | Shows deviation from comparable history | Seasonality, data gaps, and drift |
| Median and robust spread | Limits impact from extreme outliers | Does not handle seasonality or population shifts alone |
| Peer-group comparison | Useful when entities lack individual history | Group must share matching intent and traits |
| Novelty of attribute combinations | Finds previously unseen contexts | Incomplete history and legitimate changes |
| Multi-signal combination | Adds corroborating evidence across facets | Signal correlation and explainability |

A z-score built on mean and standard deviation is simple to explain, yet one should not assume every IAM count or ratio fits its distributional assumptions. Skewed distributions, many zeros, low samples, and seasonality all affect score meaning.

Robust dispersion measures also have edge cases, such as zero historical spread. Detectors must have tested handling rules; never divide by zero or silently substitute a constant and present it as a standard statistical result.

### Example of sample size and denominator

Suppose an illustrative baseline for a flow typically shows a ~2% rejection rate. In the current window:

```text
Case A: 120 rejections / 1,000 attempts = 12%
Case B:   1 rejection  /     2 attempts = 50%
```

Case B has a higher percentage yet far less data. One cannot compare 50% to 12% alone to conclude Case B is more severe.

Case A also does not yet prove malicious behavior. Check whether rejections stem from credentials, policy, account status, or identity-source configuration. Baseline bands, sample counts, and alert thresholds must match real data and goals; numbers in examples are not universal thresholds.

## 7. From anomaly detection to alert emission

A data point deviating from baseline does not automatically justify waking an on-call responder. Split the pipeline into clear decisions:

```text
Normalized events
    -> check data quality and scope
    -> build features in appropriate window
    -> compare against versioned baseline
    -> identify anomaly and evidence
    -> evaluate alert conditions, severity, and recipient group
    -> investigate, respond, and track outcomes
```

### 7.1. Alert-firing conditions

Conditions can weigh deviation magnitude, absolute counts, ratios, persistence, entity criticality, and supporting signals.

The example below is illustrative logic, not runnable product configuration:

```text
If data source is missing or baseline insufficient:
    record insufficient_data status
    route data-quality signal to appropriate channel
Else:
    compare flow against comparable historical windows
    generate evidence on deviation and sample size
    if detector alert criteria met:
        group related findings into one alert
        assign severity by impact and context
        send to response workflow owner
```

Some detectors require anomalies persisting across several windows to reduce noise. Critical privileged events may require immediate policy-driven investigation without waiting for volume-based persistence rules.

### 7.2. An anomaly score is not a complete risk level

An extremely rare behavior on a test account may carry less impact than a small deviation involving production admin privileges.

Severity assessment must separately consider:

- Confidence and completeness of evidence.
- Criticality of the affected resource and privilege.
- Scope of affected principals, applications, and environments.
- Signs of notable successful activity following prior rejections.
- Likelihood of an authorized change or technical outage.

If the system computes a composite risk score, publish its meaning, limitations, and key inputs. Do not assume a score represents a calibrated attack probability.

## 8. Contents of an investigable alert

An alert should state what deviated, what it deviated from, and which evidence the recipient can inspect.

Illustrative example:

```yaml
detector: iam-login-rejection-anomaly
detectorVersion: example-v1
scope:
  environment: production
  flowGroup: workforce-login
window:
  start: "2030-01-15T08:00:00Z"
  end: "2030-01-15T08:05:00Z"
observed:
  attempts: 1000
  rejected: 120
  rejectionRate: 0.12
baseline:
  comparison: comparable-historical-windows
  typicalRejectionRate: 0.02
dataQuality: sufficient_for_this_detector
severity: needs_triage
owner: identity-operations
```

The schema, timestamps, and values above are for lesson illustration only. In a real system, alerts also need access-controlled query links, trigger reasons, detector status, related changes, and specific runbooks.

Never embed tokens, passwords, OTPs, cookies, or secrets in alert payloads. Chat and email alert channels may have broader audiences or different retention than log stores, so minimize data when building payloads.

Detailed identifiers needed for investigation can stay in access-controlled systems with appropriate reference links. Data minimization in alerts should not prevent investigators from tracing back to source evidence.

## 9. Grouping, noise reduction, and alert lifecycle management

An SSO source outage can trigger thousands of anomalies across many applications. Firing one alert per event makes it hard for on-call responders to spot the shared root cause.

Group by detector, affected scope, dependency source, and appropriate time window. Each group should retain counts, start time, last update, and drill-down access to detailed evidence.

Common operational techniques include:

- Deduplication to avoid creating multiple identical alerts from the same condition.
- Cooldowns to curb repeated notifications while state has not changed.
- Hysteresis so open and close thresholds do not oscillate around one mark.
- Escalation when conditions persist or impact widens.
- Maintenance annotations to explain scheduled changes.

Suppressions must have scope, reason, accountable owner, and expiration time. Never suppress all of IAM simply because one connector is under maintenance.

Closing an alert is also an evidence-based decision. A signal returning to baseline does not prove the root cause was fixed; the baseline may have shifted or the data source dropped. Check telemetry health and investigation results.

For critical low-activity users or workloads, consider dedicated channels and detectors so they are not lost inside high-volume grouping rules.

## 10. Investigation runbook by evidence type

Alert recipients can follow this sequence:

1. Verify detector, window, scope, baseline version, and data quality.
2. Inspect counts, ratios, denominators, and relevant slices.
3. Separate technical errors, policy denials, and successful authentications.
4. Correlate deployments, maintenance, role changes, onboarding, or approved batch jobs.
5. Query logs or traces within authorized permissions to find evidence supporting or refuting hypotheses.
6. Determine impact and route to the right accountable owner.
7. Execute permitted actions, document results, and monitor post-response.

### Scenario A: Login rejections spike across multiple apps

A set of applications deviates from baseline right after a mapping change at the identity source. Errors concentrate on one source while other sources stay stable.

The priority hypothesis is a configuration or dependency issue. Check reason groups, mapping changes, and affected account scope. Locking users en masse based on anomaly scores can widen the outage.

### Scenario B: Workload token requests surge abruptly

A production workload shows token issuance requests above historical levels. Concurrently, instance counts and retries increase.

Inspect how the app manages tokens, startup times, and dependency errors. If the workload also requests new audiences or undergoes out-of-process permission changes, that is separate evidence warranting further investigation. Rising request rate alone does not prove credential compromise.

### Scenario C: Rare privileged activity

An admin account adds a sensitive role to a workload for the first time during an unusual historical window. Total event count is just one.

Check the actor's permissions, change approvals, emergency procedures, receiving entity, and subsequent actions. Do not wait for hundreds of events to meet a volume detector's sample threshold; this event may fall under dedicated policy controls.

## 11. Bounded responses and evidence preservation

Do not attach high-impact automated actions directly to every anomaly. An alert may need additional context, human review, or escalation into an approved response workflow.

Automation can assist by gathering log references, opening investigation tickets, annotating change markers, and sending notifications. Actions like revoking sessions, rotating credentials, or disabling accounts require explicit conditions, authority, and blast-radius limits.

If automated response mechanisms exist, define upfront:

- What evidence suffices to trigger and when human review is required.
- Which accounts, workloads, or resources are in scope.
- How to prevent loops, cascading reactions, and self-inflicted denial of service.
- How to roll back or handle false assessments.
- How to audit decisions and execution outcomes.

Preserve relevant evidence within authorized access and retention limits. Do not delete logs or alter source data to make alerts disappear. During incident handling, uphold least privilege and necessary authentication checks.

## 12. Drift, feedback, and detector quality

### 12.1. When normal behavior changes

Concept drift occurs as operational traits evolve over time—such as migrating to MFA, adding SSO sources, or shifting workloads. Old baselines may no longer fit.

Monitor distribution shifts, alert volumes, frequently flagged groups, and detectors lacking data. New baselines should be versioned, with clear training intervals and comparability against previous versions.

Never automatically learn all new data as legitimate behavior. An ongoing incident or prolonged abuse can poison baselines. Have ways to identify and handle suspicious intervals, plus change-approval workflows scaled to detector criticality.

### 12.2. Investigation feedback

Investigated alerts can be classified as confirmed malicious activity, legitimate change, operational incident, data error, or inconclusive. Do not force every inconclusive alert into false positive.

Useful metrics include:

- Alerts per detector and percentage investigated.
- Rate of alerts reaching conclusions among investigated items, clearly defined.
- Time to detect, acknowledge, and resolve.
- Repeat alerts, suppression counts, and recipient overload indicators.
- Data-source coverage and entities lacking baselines.
- Test scenarios caught or missed by the detector.

Precision among investigated alerts can be skewed by triage prioritization. Recall also requires knowing target events that were missed and cannot be reliably calculated from generated alerts alone. Use controlled test scenarios, labeled datasets, or post-incident reviews as supporting evidence.

Before moving a new detector into on-call paging channels, run it in observation mode to evaluate signal semantics and processing load. Phased rollouts must still keep existing controls active.

## 13. Privacy, cardinality, and access control

IAM analysis may need per-principal views, yet not every identifier belongs in metric labels. Millions of subject IDs, IPs, or request IDs create massive time-series counts and increase data-exposure risk.

Aggregate metrics should use bounded groups. When per-principal or event-sequence analysis is needed, use event stores or analytical tools designed and access-controlled for that purpose. Hashing identifiers does not reduce cardinality and does not guarantee unlinkability.

Restrict who can view, edit detectors, modify baselines, suppress alerts, and execute responses. Because these permissions directly affect detection capability, changes must be audited with appropriate separation of duties.

Collect only data needed for defined goals; control retention, exports, and sharing scope. Do not use observability requirements as a reason to log credentials or open query permissions broader than investigative need.

## 14. Pre-production and operational verification

| Verification scenario | What to confirm |
|---|---|
| Legitimate traffic rises while outcome ratios stay steady | Detector does not equate higher load with bad behavior |
| Rate spikes in a group with only a few events | Output reflects sample volume and appropriate certainty |
| One sensitive privilege change | Policy-based control still fires despite low sample count |
| Redelivered duplicate events | Counts are not inflated beyond counting contract |
| Late logs or batched pipeline delivery | Windows and late-data logic preserve intended meaning |
| Log source stops sending | Data-quality signal fires rather than concluding system is safe |
| New client with no history | Cold-start state and appropriate tracking exist |
| Approved legitimate change | Explanatory context exists; suppression, if used, is bounded and scoped |
| Condition persists across multiple windows | Grouping, updates, and escalation work as designed |
| Baseline changes or learns from suspicious interval | Versioning, controls, and reconcilability exist |
| Unauthorized user opens evidence link | Data protected by access control |
| Alert assessed as wrong | Feedback can be recorded and prior response impacts addressed |

An anomaly alert is valuable when recipients understand which data produced it, which baseline was used, what remains uncertain, and what the next investigative step is. Combining anomaly signals with policy, operational context, and protected evidence helps IAM detect notable shifts while keeping responses proportionate.
