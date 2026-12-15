# Security monitoring requirement

## 1. Monitoring requirements must tie to risks and decisions to be made

A security monitoring requirement specifies how a system must observe, analyze, and route security information to an accountable entity in order to manage an identified risk.

For example, a system may continue serving requests quickly with zero 5xx errors while a compromised account is exporting data outside its authorized purpose. Tracking CPU, latency, and uptime is useful for operations, but it does not cover that security scenario.

A vague requirement:

> The system must have security monitoring and timely alerting.

A more verifiable specification:

> For successful administrative privilege changes within the defined scope, the system must collect events from a trusted source, reconcile them against approval decisions, and generate an alert for the on-call team if detection conditions are met. Time limits, behavior when data is missing, and evidence for the entire pipeline must be specified.

NIST CSF 2.0 distinguishes Continuous Monitoring, DE.CM, from Adverse Event Analysis, DE.AE, within the Detect function. Observing assets and analyzing related events are both necessary to detect and understand adverse situations. See [NIST Cybersecurity Framework 2.0](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf).

In the security requirements module, the goal is to connect:

> Risk → scenario to detect → assets and signal sources → logic and time limits → alert and owner → response → testing and improvement.

Having monitoring does not mean preventing every attack. The specification must state the coverage guarantees and the blind spots that remain accepted.

## 2. Distinguishing logging, monitoring, detection, and response

| Concept | Role | Limitation |
|---|---|---|
| Logging or telemetry | Generates and delivers structured observations | Having logs does not prove the logs are accurate, complete, or being analyzed |
| Monitoring | Tracks state, behavior, controls, and signal quality | A green dashboard does not prove there are no security events |
| Detection | Evaluates conditions or patterns to identify situations requiring attention | Results may require verification and may still miss incidents |
| Alerting | Routes a detection to the appropriate channel and entity | Successful delivery does not prove someone acknowledged it |
| Triage | Verifies, classifies, prioritizes, and determines scope | Not every alert is an incident |
| Incident response | Coordinates handling of an incident that meets criteria | Requires authorization, procedures, evidence, and outcome verification |
| Control assurance | Assesses whether a control still operates and fits the risk | Cannot be inferred from a single successful sample test |

A requirement to "use a SIEM" or "install an agent" describes a tool choice. It still needs the required outcomes, data sources, timing, accountability, and acceptance evidence.

NIST SP 800-137 places continuous monitoring in the context of visibility into assets, threats, and control effectiveness. Refer to [NIST SP 800-137 — Information Security Continuous Monitoring](https://csrc.nist.gov/pubs/sp/800/137/final) when defining program scope.

Continuous monitoring also does not mean every signal is collected at the same frequency. Frequency and latency must match the risk, source type, and processing capacity.

## 3. Starting from risk scenarios instead of generic metric lists

### 3.1. Building a use case catalog

| Illustrative risk | Scenario to observe | Potential signal sources needed |
|---|---|---|
| R1: account takeover | Anomalous login sequence or session usage | Identity provider, application, session context |
| R2: out-of-band privilege escalation | Administrative privileges granted without an appropriate decision | Privilege audit, approval system, role catalog |
| R3: bulk data extraction | Exports or reads exceeding approved patterns and scope | Access audit, export jobs, artifact distribution |
| R4: control tampering | Disabling logging, changing policy, removing sensors, or altering retention | Administrative audit, configuration state, and independent verification sources |
| R5: integrity impact | Modifying critical configuration or data outside permitted conditions | Change audit, manifests, integrity check results |
| R6: loss of observability | Source stopped, pipeline backed up, parser dropping events, or rule not running | Health, heartbeat, counters, end-to-end checks |
| R7: leakage from monitoring | Telemetry or alerts containing secrets or personal data beyond purpose | Schema, collection policy, and destination checks |
| R8: harmful response | Automatically locking principals or blocking services from insufficiently trusted signals | Detection decisions, response policy, and action audit |

This table is an example for a multi-tenant application, not an exhaustive list for every product.

Each use case needs a risk owner, an impact to constrain, and a scope to protect. Use cases can be prioritized by data sensitivity, privilege level, potential impact, and the time the organization has to respond.

### 3.2. Writing bounded detection hypotheses

A useful hypothesis is:

> If administrative privileges are successfully granted to a principal without valid approval evidence under the policy at that time, the system must generate a detection for inspection.

This hypothesis needs further answers: is the privilege-granting source trustworthy; how late can approval evidence arrive; how are emergency cases represented; and if the approval system fails, what is the outcome?

"Many login failures" cannot be translated directly into "account compromised." The situation must be analyzed alongside available data and confidence levels.

### 3.3. Recording blind spots

An unconfigured source, an uninstrumented endpoint, or a log delivered only on a best-effort basis can all cause missing evidence.

The catalog should carry statuses such as covered, degraded, uncovered, or unverified. The percentage of connected sources is not itself the percentage of attacks detectable.

If a blind spot is accepted, it requires an accountable owner, rationale, scope, compensating measures, and a review date. It must not be left as an unowned note.

## 4. Defining assets, sources, and data quality

### 4.1. Assets must have an owner and link to functions

Inventory applications, APIs, identity providers, databases, object stores, workers, administrative accounts, infrastructure, and vendors within scope. For each asset, know which functions it supports and what types of data it stores or processes.

A new service is not automatically monitored simply because it is deployed in the same cluster. Telemetry sources, schemas, and related rules must be verified as connected.

If scope also includes physical devices or environments, sources and responsibilities for that part must be defined separately as well.

### 4.2. Source contract

| Source attribute | Questions to answer |
|---|---|
| Owner | Who enables, maintains, and handles source loss? |
| Event types | Which actions generate events, including success, denial, or error? |
| Trusted source | Who is permitted to emit events, and which fields are verified? |
| Completeness | Is there sampling, rate limiting, unrecorded gaps, or activation conditions? |
| Latency | When is an event generated, delivered, parsed, and ready for evaluation? |
| Ordering and duplicates | Can there be redelivery, out-of-order delivery, batching, or sequence resets? |
| Schema | What are the field versions, types, units, and semantics? |
| Health | Which indicators distinguish normal silence from a broken source? |
| Permissions and lifecycle | Who may read, export, modify configuration, and how long is data retained? |

A source suitable for post-incident forensics may not meet a requirement for detection within minutes. Source guarantees must be reconciled against use case objectives.

### 4.3. Data quality is a prerequisite for detection

If the actor field is missing, a per-actor rule may miss activity or lump multiple people together under "unknown." If timestamps are untrustworthy, time windows may be evaluated inaccurately.

There should be checks for schema, missing-field rates, latency, parse errors, and dropped data. If data quality is insufficient for a rule, the rule's status must reflect inability to evaluate or degraded state.

Do not drop a malformed event and assume by default that the source is still completely healthy. Appropriate signals are needed for unusable data portions and their causes within observation scope.

## 5. Metadata, time, and identity boundaries

### 5.1. Collect enough to explain, not all content

An event may need an event ID, type, producer, timestamp, tenant reference, actor reference, action, resource or scope, decision, and outcome.

By default, request bodies, tokens, cookies, keys, personal records, or full queries are not needed. Collection must have a schema, purpose, read permissions, and retention.

Detection notifications can use references to access-restricted evidence. Sensitive details do not need to be copied into every pager message, ticket, and dashboard.

### 5.2. Self-asserted identity must be distinguished

A username in a request is not yet an authenticated actor. A tenant in a payload does not prove authority over that tenant. An IP from a header is not trustworthy enough unless proxy boundaries are handled.

Rules and responses must not rely on those fields as verified identities without an authoritative source. If network signals are used, record their source, trust level, and shared-use potential.

Request IDs, trace IDs, and incident IDs assist correlation; they do not by themselves grant permission to read evidence or perform recovery actions.

### 5.3. Time and causal relationships

Distinguish when an event occurred or committed, when it was received, when sufficient data became available for evaluation, when an alert was created, and when the receiving channel acknowledged it.

Two services may have clock skew or deliver events out of order. Correlation, causation, sequences within a defined scope, and time-reliability metadata support accurate interpretation better than sorting timestamps alone.

Late-arriving events need a policy: whether old windows are re-evaluated, whether supplemental alerts are generated, and whether prior conclusions are updated. Never rewrite source time to receive time to make latency look lower.

## 6. Specifying detection logic through a use case

### 6.1. Simulated context

Suppose a tenant administration system has an approval workflow for granting ADMIN privileges. The project wants to detect successful changes that cannot be reconciled against a valid approval.

Required inputs:

- Successful privilege-grant events from an authenticated privilege-management service.
- Tenant, granted principal, actor, and privilege scope.
- Approval reference or emergency decision if applicable.
- Effective time, policy version, and change ID.
- Approval source with appropriate status, scope, and timing.

Merely seeing a string `role=ADMIN` in input or arbitrary logs does not satisfy the condition to trigger the use case as a successful change.

### 6.2. Illustrative logic

```text
When receiving a successful ADMIN change from an authorized source:

    verify required schema and data scope

    reconcile approval by tenant, principal, privilege,
    timestamp, and applicable policy

    if a valid approval is found:
        record matched reconciliation result

    if the approval may arrive late:
        wait within the specified window and re-evaluate

    if the approval source cannot be verified:
        mark INDETERMINATE or DEGRADED
        emit health signal or route for review per policy

    if the waiting condition expires with no matching approval:
        create a detection for triage with evidence and confidence level
```

Pseudocode describes responsibilities, not a complete implementation. The project must clearly define when "no approval" is a complete reconciliation result versus when the source simply could not be read.

### 6.3. Detection results must be explainable

A detection should contain the rule ID and version, evidence sources, scope, met conditions, unknowns, suggested priority, and owner.

The situation can be described as "privilege change not reconciled to an approval." Do not assert "user has successfully attacked" if the evidence is insufficient.

NIST CSF 2.0 distinguishes analysis, information correlation, and incident declaration according to established criteria. See [NIST CSF 2.0 — DE.AE](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf). In the illustrative design, an alert is an input to triage, not the final conclusion by itself.

## 7. Specifying timing by stage

### 7.1. Choosing observable milestones

An illustrative timeline:

```text
t0: change is committed at a trusted source
t1: required data is present at the analysis layer
t2: detection conditions are met for rule evaluation
t3: alert is created
t4: handling channel acknowledges receipt
t5: accountable person acknowledges intake
t6: triage or response decision is recorded
```

These milestones answer different questions:

- Signal latency: t1 - t0.
- Data or window wait time: t2 - t1.
- Alert generation latency after conditions are met: t3 - t2.
- Alert delivery latency: t4 - t3.
- Human acknowledgment time: t5 - t4.
- Time to a handling decision: start and end milestones must be chosen separately.

Do not use "realtime" or "immediately" in place of defined bounds. A rule requiring a five-minute observation window cannot both wait for the full window and guarantee detection from the first event within one second.

### 7.2. End-to-end latency includes both data and alert delivery

Measuring only from when an event enters the detector ignores slow source delivery or backlogs. Both per-stage metrics and a target from source milestone to key output are needed.

For the privilege-granting example, the project might target alert creation within 240 seconds from t0 when defined operating conditions are met, including the approval wait window. Delivery to the handling channel within the next 60 seconds is a separate requirement; the total target to the channel is at most 300 seconds under those conditions.

If a time source is unreliable or skewed beyond limits, metrics must be flagged. Never compute negative latencies and interpret them as faster detection.

### 7.3. MTTD requires clear definition

Mean time to detect is meaningful only when the start time, detection time, incident set, and aggregation method are specified. The earliest timestamp with available evidence is not necessarily when the attack actually began.

Measuring only detected incidents can conceal those completely missed. A low average can also coexist with several very slowly detected incidents.

Track sample count, appropriate distributions or percentiles, and unmeasurable intervals. Do not use a single average number as sufficient evidence for every use case.

## 8. Measuring detection quality and managing false alerts

### 8.1. Results must be based on labeled sets

In a simulated test suite, each scenario has a defined label and outcome criteria:

| Ground-truth label in test suite | Appropriate detection present | No appropriate detection |
|---|---|---|
| Scenario requiring detection | True positive, TP | False negative, FN |
| Scenario not requiring detection | False positive, FP | True negative, TN |

The unit may be a scenario, operation sequence, or incident, but it must be consistent. One scenario producing ten duplicate alerts must not be counted as ten true detections.

### 8.2. Example of different rates

Suppose there are 10 scenarios requiring detection and 1,000 legitimate scenarios. The rule correctly detects 8, misses 2, and generates false detections for 10 legitimate scenarios.

```text
TP = 8
FN = 2
FP = 10
TN = 990

Precision = TP / (TP + FP) = 8 / 18 ≈ 44.4%
Recall    = TP / (TP + FN) = 8 / 10 = 80%
FPR       = FP / (FP + TN) = 10 / 1000 = 1%
```

A low FPR does not mean most alerts are true. The false-alert ratio in the example is 10/18, which differs from FPR.

These numbers describe only the test suite. In production, an organization usually does not know all missed scenarios, so true recall cannot be inferred solely from investigated alerts.

### 8.3. Choosing targets by use case and response cost

A critical use case may prioritize minimizing misses and require deeper triage. A noisy rule with automated user-impacting responses requires tight control over false-detection consequences.

Do not set a goal of "zero false positives and zero misses" without basis. Requirements should state the test suite, load scope, must-catch scenarios, must-not-trigger scenarios, and acceptable operational noise level.

Exceptions need scope, owner, justification, and expiration. Do not exempt all admin accounts or partners just because they frequently generate many events.

## 9. Monitoring the monitoring capability itself

### 9.1. Silence has many causes

No alerts may mean no trigger conditions occurred. It may also mean a producer stopped, a parser failed, a queue backed up, a rule was disabled, a schedule broke, or a notification channel stopped receiving.

A heartbeat only proves a component was still signaling at that point. It does not prove every business operation remains fully instrumented.

Appropriate checks are needed across layers:

| Layer | Indicators or checks to consider |
|---|---|
| Source | Heartbeat, configuration state, expected event counters |
| Collection | Latency, backlog, quota, buffers, and rate-limited events |
| Parser and schema | Parse error rate, missing fields, unsupported versions |
| Detector | Last run, rule version, skipped data, and evaluation status |
| Notification | Delivery outcome, channel receipt, retries, and fallback paths |
| Handling | Unowned alerts, unacknowledged alerts, and overdue triage |

### 9.2. End-to-end checks with controlled synthetic signals

A canary or synthetic scenario can traverse the source, collector, detector, and intake channel to verify end-to-end operation.

That signal must be safe, with an authenticated source and clear test scope. There is no need to actually grant admin privileges or export real data just to test an alert channel.

Clients must not be able to attach a `test=true` flag and cause data to be bypassed. Test markers and exceptions must be managed at a trust boundary.

A canary passing through the pipeline still does not prove every source or every rule is correct. Combine it with inventory, per-use-case tests, and business reconciliation.

### 9.3. Avoiding common points of failure

If a "collector dead" alert is only sent through that same collector, notification capability may be lost in the same outage. Health paths or fallback channels must be evaluated under the failure model.

Similarly, an identity provider outage can affect both the application and operators' ability to open the dashboard. Emergency operating procedures must be designed and tested with authorization, without creating arbitrary backdoors.

When observability degrades, status should reflect the affected coverage. Do not continue displaying all use cases as healthy just because the dashboard page still loads.

## 10. Safe alerting, triage, and response

### 10.1. Alert contents must support action

An alert should include the rule and version, observed condition, scope, timing, confidence, data quality, evidence references, owner, and runbook.

The summary sent to an on-call channel should contain only necessary information. Sensitive details are opened through an authorization-checking service, not via links carrying long-lived tokens.

The SRE principle that alerts must be actionable can be applied when designing on-call flows. See [Google SRE — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/). For security, impact must consider risks to data and controls, not only user-visible errors.

### 10.2. Role assignment and escalation

Know who receives alerts, who verifies them, who declares an incident, and who is authorized to take remediation actions. Acknowledgment deadlines must match realistic on-call schedules.

If a team only works business hours, do not commit to human response within minutes 24/7 without a corresponding mechanism.

Runbooks must guide reconciliation, stop conditions, evidence preservation, action scope, post-response verification, and escalation. Triage trails must retain the rationale for conclusions and the accountable person.

NIST SP 800-61 Rev. 3 connects detection, response, and recovery to risk management under CSF 2.0. Refer to [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) when linking monitoring requirements to incident response responsibilities.

### 10.3. Automated responses require separate authorization and limits

Generating an alert does not automatically grant permission to lock accounts, revoke all sessions, or change firewalls. Those actions require conditions, confidence thresholds, scope, time limits, audit, and recovery procedures.

A self-asserted username from an external caller must not be used as the sole basis to lock someone else's account. Shared IP sources also require scrutiny before broad-impact responses.

If response input data cannot be verified, a safe fallback branch per policy is required. Do not turn the monitoring system into a path for input senders to control administrative tasks.

### 10.4. Protecting the monitoring system as a sensitive asset

Collectors, data stores, rule engines, and investigation tools require authentication, authorization, tenant isolation, and change auditing.

Data minimization, protection in transit and at rest, controlled evidence export, and management of retention and copies are required. Someone authorized to view an alert is not implicitly authorized to read all source data.

Changing rules, disabling sources, altering thresholds, or creating mutes requires scope, an accountable person, and expiration where appropriate. Reducing monitoring levels must not happen uncontrolled just to make dashboards quieter.

## 11. Example of measurable specification and acceptance matrix

### 11.1. Context and illustrative targets

Suppose a multi-tenant system selects targets for the ADMIN privilege-grant use case:

- Privilege-change sources and approval sources belong to the mandatory catalog, with schemas and owners.
- Successful in-scope privilege changes are not sampled.
- Internal events are available for analysis within 30 seconds from durable write at the source when normal operating conditions are met.
- A 90-second approval wait window is allowed under defined timing rules.
- If the "no matching approval" condition is verified and still holds, create an alert within 240 seconds from t0.
- The handling channel acknowledges alert receipt within 60 seconds from alert creation.
- The appropriately scheduled on-call team acknowledges intake within 5 minutes of channel receipt.
- Mandatory sources missing heartbeats for more than 180 seconds or failing quality checks must emit a degraded signal per policy.
- Monitoring metadata in the primary store is retained for 90 days on a trusted basis; supplemental data, mappings, and backups have separately managed lifecycles.
- Each rule has a linked version, owner, test suite, and runbook.

**The numbers are illustrative assumptions, not mandatory deadlines from NIST or Google.** They must be tested under specific load, failures, schemas, and architecture.

The 240-second mark is a source-to-alert-creation target for the defined use case, not a claim that every type of attack is detected in four minutes. If approval data cannot be verified, the system must represent an ineligible/indeterminate state rather than fabricating a reconciliation result.

### 11.2. Risk, requirement, and evidence matrix

| ID | Risk | Specific requirement | Acceptance evidence |
|---|---|---|---|
| SM-01 | R1–R6 | Each priority use case links risk, assets, sources, owner, and blind spots | Reconcile inventory with functions and architecture; uncovered sources have explicit status and decisions |
| SM-02 | R2, R6 | Privilege-grant and approval sources have checked contracts, identities, and schemas | Spoofed events from unauthorized producers, wrong tenants, or missing fields do not produce valid evidence |
| SM-03 | R2 | Rule matches exact principal, privilege, scope, and timestamp | Valid approvals are recognized; wrong-tenant, expired, or different-privilege approvals do not validate the change |
| SM-04 | R2, R6 | Distinguish missing approval from unreadable source; handle late-arriving data | Source failures produce INDETERMINATE or DEGRADED state; approvals arriving within the window are evaluated properly |
| SM-05 | R1–R5 | Positive, negative, and boundary tests per rule; quality evaluated in consistent units | Test suite reports TP, FP, FN, and edge cases; duplicate alerts are not counted as multiple true detections |
| SM-06 | R6 | Source events are available for analysis within 30 seconds when defined conditions are met | Measured from durable write at source; backlogs and untrusted timestamps are not silently excluded from reports |
| SM-07 | R2 | Alert created within 240 seconds from t0 for the specified scenario | End-to-end drill including data wait, evaluation, and alert creation; scenario set and load conditions recorded |
| SM-08 | R6 | Alert delivered within 60 seconds; on-call intake acknowledged within 5 minutes per committed schedule | Channel receipt, retries, escalation, and ack evidence verified; successful delivery does not replace human ack |
| SM-09 | R4, R6 | Monitor source, parser, detector, and channel; missing heartbeat over 180 seconds signals degradation | Controlled stop of each component; dashboard shows degradation and appropriate notification path triggers |
| SM-10 | R7 | Minimized schema, read/export permissions, and scoped retention | Test data containing secrets does not leak to unauthorized sinks; other-tenant users cannot read evidence |
| SM-11 | R4, R8 | Rules, mutes, and responses have permissions, versions, audits, and limits | Unauthorized threshold changes or rule disabling are rejected; responses do not run on unverified self-asserted identity |
| SM-12 | R1–R8 | Product and rule changes must update coverage, test suites, and runbooks | Adding services, schema changes, or provider changes trigger required updates; regression tests and owners recorded |

Requirements must specify where enforcement occurs and where evidence is stored. Do not use a screenshot of a green dashboard or a list of installed tools as complete acceptance results.

### 11.3. Acceptance criteria for detection and latency

```gherkin
Given a successful ADMIN change from an authenticated source committed at t0
And the approval source is operational and has no matching decision
And the data wait window has been applied per policy
When the pipeline evaluates the change
Then an alert is created no later than t0 + 240 seconds under defined conditions
And the alert includes rule version, scope, evidence, owner, and runbook
And the handling channel records receipt within 60 seconds of alert creation
```

### 11.4. Acceptance criteria for loss of verification capability

```gherkin
Given a verified successful ADMIN grant event
When the approval source cannot be checked
Then the system does not conclude with certainty that no approval exists
And the evaluation status shows INDETERMINATE or DEGRADED per contract
And a health signal or escalation occurs per policy
And the principal is not automatically locked solely from unverified data
```

### 11.5. Acceptance criteria for pipeline silence

```gherkin
Given a mandatory source is required to emit heartbeats per contract
When no new heartbeat arrives for over 180 seconds
Then the related monitoring scope is marked degraded
And a notification occurs via a tested path
And the dashboard does not interpret the absence of alerts as absence of risk
```

These snippets are criteria for building project tests, not statements that an actual system has passed them.

## 12. End-to-end verification and improvement in the development lifecycle

### 12.1. Test suites must cover both legitimate and adversarial behavior

Include positive, negative, near-threshold, duplicate, out-of-order, late-arriving, failing-source, clock-skew, and missing-field cases.

For count- or window-based rules, test multiple activity cadences. A burst pattern does not represent every slow or distributed behavior a use case may care about.

Test suites should use synthetic data and controlled environments. Test signals must not cause unintended real administrative impacts; recording test markers also requires trust boundaries.

Testing a rule by injecting events directly into the detector verifies only that segment. Additional tests from source to channel and triage operations are needed to verify the entire contract.

### 12.2. Post-alert and post-incident review

Triage outcomes must feed back into the rule catalog: what was accurate, noisy cases, miss causes, missing data, and needed changes.

If an incident is discovered that a rule missed, record the false negative within verifiable scope and re-evaluate coverage. Do not merely tweak the dashboard to hide gaps.

Cases lacking evidence or remaining undetermined should keep an appropriate status. Do not label them "benign" just to clear the queue quickly.

### 12.3. Accountable change management

Adding assets, SDKs, providers, or new data flows can create blind spots. Changing schemas, parsers, sampling, or privilege policies can invalidate old rules.

Version control, testing, approval per project process, scoped rollout, and configuration rollback are required. Changing a threshold to reduce noise must evaluate the impact on misses.

Exceptions and uncovered gaps need review dates. A risk acceptance decision should not persist indefinitely after architecture or impact has changed.

### 12.4. Specification statements that need clarification

| Vague statement | What must be added |
|---|---|
| "Has security monitoring" | Risks, use cases, assets, sources, logic, time limits, and owners |
| "24/7 monitoring" | Collection, detection, alert delivery capabilities, and human intake schedule |
| "Realtime alerting" | Measurement points, source latency, rule windows, receipts, and operating conditions |
| "Zero false positives" | Test suite, counting unit, noise target, and conclusion limits |
| "Detects 100% of attacks" | Defined scenarios, required sources, blind spots, and verification scope |
| "No logs means no incidents" | Health, backlog, parsing, sampling, and lost sources |
| "Alerts auto-lock accounts" | Identity source, confidence, authorization, scope, duration, and recovery |
| "Installing the tool meets requirements" | End-to-end outcomes, operability, evidence, and regression tests |

A complete security monitoring specification must connect **risk → source coverage → data quality → bounded detection → timing → accountable handlers → safe response → verification and updates**. This chain turns monitoring into a measurable, operable capability rather than merely collecting more logs or generating more alerts.
