# Incident detection

## 1. Distinguishing events, alerts, and incidents

**Incident detection** is the process of collecting and analyzing signals to recognize a situation that may require handling as an information security incident. In security requirements design, the task is to define what the system must observe, when an alert must be generated, who receives it, and on what basis further evaluation proceeds.

Distinguish the following:

| Concept | Meaning | Example |
| --- | --- | --- |
| Event | Something that happened and was recorded | A record export job completes |
| Signal | Information used to evaluate a hypothesis | Record export count rises sharply under the same identity |
| Alert | Result of a detection condition being satisfied | An identity exports beyond a defined threshold |
| Incident | Situation determined to require handling under the incident process | Identity is compromised and exporting data outside permitted purpose |

An alert does not by itself prove an intrusion occurred. An employee performing a legitimate task can also generate an unusual signal. Conversely, the absence of alerts does not prove the system has no incident: source data may be missing, rules may lack coverage, or the detection path may be failing.

Therefore, detection requirements need to link:

> Risk → scenario to detect → observed data → alert condition → deadline and recipient → verification evidence.

Codes, thresholds, deadlines, and scenarios in this lesson are **illustrative assumptions for learning**. They are not default thresholds, notification obligations, or commitments suitable for every system.

## 2. Starting from risk scenarios

A requirement stating "the system must detect all anomalous behavior" lacks scope and cannot be fully verified. Specific scenarios must be selected from protection objectives and threat models.

For example, in a multi-tenant payment record processing service:

| Risk or scenario | Signals that may be needed | Questions to specify |
| --- | --- | --- |
| Valid identity compromised and exports large data | Export outcome, record count, principal, tenant, and timestamp | How many, within what window, across which export paths? |
| Attempts using invalid credentials | Authentication outcome and throttling state | Can distributed brute-force or source changes be recognized? |
| Cross-tenant data access | Denial decisions, target object, and principal scope | Is this an integration bug, operator error, or deliberate sequence? |
| Elevated privileges granted out of process | Permission change events and approval references | Who executed, which permission, is there a valid decision? |
| Audit pipeline stops receiving data | Heartbeat, backlog age, and source status | Is a quiet system distinguished from a blinded observation source? |
| Recovery restores an old security state | Revoked sessions or permissions accepted again, configuration version | Is post-recovery regression recognized? |

Not all signals need to become the same alert. Each scenario has different data, conditions, severity, and handlers.

A bulk data export scenario covers only part of data exfiltration risk. Slow, low-volume, or alternate-channel activity needs separate scenarios if in scope. Do not stretch one rule's conclusion into a claim of detecting all ways to exfiltrate data.

### Writing observable objectives

Instead of:

> Quickly detect suspicious accounts.

An objective can be written as:

> Recognize an identity initiating multiple completed export jobs on the same tenant whose total record count exceeds confirmed conditions; generate sufficient evidence for an on-call responder to verify permissions, purpose, and data scope.

The objective still needs to be translated into concrete rules, data, and deadlines.

## 3. Identifying data sources and trust boundaries

A rule that looks right on paper can still fail if data sources cannot supply the conditions to observe.

### Signal sources by security domain

| Domain | Useful data | Limits to note |
| --- | --- | --- |
| Authentication | Principal, outcome, method, verification level, timestamp | Successful login does not prove the user is the legitimate owner |
| Authorization | Action, object, tenant, decision, and reason | A single denial does not by itself prove an attack |
| Data | Export job, record count, sensitivity, delivery channel | Counts must reflect actual data, not trust a client-supplied value |
| Logging | Event ID, correlation ID, source, ingestion timestamp | Missing sources or fields can prevent rule evaluation |
| Recovery and operations | Deployment version, configuration, permission state, canary | Service returning to operation does not prove controls remained intact |

Data for detection should be sufficient for its purpose without defaulting to capturing full record contents. Record counts, data classes, and controlled object identifiers can be used instead of sensitive payloads.

### Key fields for the data export example

- eventId: stable identifier of a logical event.
- eventTime: event timestamp per business definition.
- ingestTime: timestamp when the collection system received the event.
- initiatingPrincipal: initiating identity propagated from a trusted context.
- executionPrincipal: executing service or worker, if different from the initiator.
- tenantId: actual data scope.
- exportId, outcome, and recordCount: outcome along with confirmed record count.
- correlationId: links steps of the same flow.
- schemaVersion and source: schema version and emitting source.

Do not group all worker events under one service account and treat the entire system's total as one user's activity. Nor take self-declared fields in a request as initiatingPrincipal or tenantId.

If a source cannot determine a field, there must be an explicit state and handling rule. Filling in dummy values so rules keep running will produce false conclusions.

## 4. Hypothetical detection requirement set

Suppose the primary risk is a compromised identity performing multiple data export jobs. The team has agreed on the following requirements.

| Code | Content |
| --- | --- |
| DET-EXPORT-01@1 | For the same initiatingPrincipal and tenantId, generate an alert when there are at least 3 completed export jobs totaling at least 10,000 records within a 300-second window |
| DET-TIME-02@1 | Under defined normal conditions, the alert must be stored within at most 90 seconds from the qualifying event; the test notification destination must receive it within at most 30 seconds after the alert is stored |
| DET-OWNER-03@1 | Every alert must have an intake role; an on-call responder must acknowledge intake within at most 5 minutes after the notification destination receives it, or trigger the confirmed escalation mechanism |
| DET-DEDUP-04@1 | Do not double-count the same eventId; within 10 minutes of the initial alert, new evidence for the same identity, tenant, and rule version updates that alert; different tenants are not merged |
| DET-SOURCE-05@1 | Sources emit a dedicated heartbeat every 30 seconds; when no heartbeat is received for 120 seconds, an observability degradation alert must fire within the next 60 seconds via an appropriate monitoring path |
| DET-CONTROL-06@1 | Rules, exceptions, and evidence are access-controlled, versioned, and change-audited; do not include tokens or record contents in alerts |

Supporting conditions for the example:

- Valid events are ingested within at most 60 seconds under normal conditions.
- Time sources and measurement error bounds suffice to evaluate the limits.
- The processor supports recomputing windows affected by out-of-order events within the stated late-arrival bound.
- Events arriving later than the supported bound are not silently treated as normal activity; they must be recorded for degraded-mode handling or retrospective analysis.
- Valid exceptions, if any, must specify scope and expiration; do not blanket-exempt all activity of an account.
- Alert grouping still updates counts and new evidence, rather than merely suppressing for 10 minutes.

The detection condition is an illustrative rule. There is no basis that these specific thresholds perform well for a given organization; rule quality must be evaluated using appropriate data and feedback.

## 5. Specifying windows, thresholds, and alert grouping

### Windows must have clear conventions

Given an event-time evaluation point t, the window in the example includes events with:

> eventTime strictly greater than t − 300 seconds and less than or equal to t.

An event exactly at t − 300 is no longer inside the window. This convention must be kept consistent across implementation and tests.

Count only valid export.completed events with a completed outcome per source definition. Do not use export.requested in place of completion.

### Job count and total records are two conditions

| Data within the same window, identity, and tenant | Outcome under DET-EXPORT-01 |
| --- | --- |
| 2 jobs, total 12,000 records | Job count condition not met |
| 3 jobs, total 9,999 records | Record total condition not met |
| 3 jobs, total 10,000 records | Conditions met |
| 3 jobs, but one job lies outside the window | Recompute using events remaining in the window |
| Duplicate delivery of one of two jobs | Must not be counted as a third job |
| 3 jobs split across two tenants | Evaluated separately per tenant |

One export job emitting multiple status events is also not multiple completed jobs. Map exportId and eventId accurately per the data contract.

### Event time and processing time

An event occurring earlier may arrive later due to network delays or retries. Using arrival order alone and dropping late data can cause the processor to miss a qualifying window.

Define how state is retained, windows recomputed, and alerts updated within the supported late-arrival bound. When data exceeds that bound, retrospective analysis may be needed; retrospective alerts must accurately reflect the true timestamps and evaluation mode.

Do not label an alert discovered by replaying old data hours later as "on-time real-time detection."

### Alert grouping must still preserve evidence

Grouping prevents responders from receiving repeated identical notifications. However:

- Each new piece of evidence must remain linkable.
- Metrics must not stop updating.
- Another tenant must not be hidden under an existing alert.
- Changes in severity or escalation triggers must follow confirmed policy.
- Grouping intervals must not become indefinite exemptions.

Reducing alert counts does not by itself prove a rule is better; multiple distinct activities may simply be hidden under one label.

## 6. Detection architecture and alert content

```mermaid
flowchart TD
    A[Trusted event sources] --> B[Ingestion and schema validation]
    B --> C[Normalization, correlation, and deduplication]
    C --> D[Versioned rule evaluation]
    D --> E[Store alerts and evidence]
    E --> F[Notification destinations and on-call]
    F --> G[Triage and handling decisions]
    H[Heartbeats, backlog, and source errors] --> I[Observability degradation detection]
    I --> J[Appropriate monitoring path]
    G --> K[Controlled feedback and tuning]
    K --> D
```

If pipeline failure alerts are sent only through the failing pipeline itself, no one may notice the loss of observability. Define monitoring paths aligned with the failure model.

A useful alert should contain:

| Field | Purpose |
| --- | --- |
| alertId | Identifier for intake and updates |
| ruleId and ruleVersion | Identify which condition generated the alert |
| Scenario and severity | Aid routing, without substituting an unconfirmed intrusion claim |
| Identity and tenant | Scope requiring review |
| Event interval and qualification timestamp | Reconcile windows and deadlines |
| Storage and notification timestamps | Evaluate detection chain latency |
| Job count and total records | Explain why the condition matched |
| Event references | Enable evidence verification |
| Source status | Distinguish complete data from degraded data |
| Intake role | Ensure no alert lacks an owner |

Do not put full records, tokens, or secrets into notifications. Investigators need role-authorized access paths to appropriate evidence, not sensitive data pushed across every channel.

### Distinguishing behavioral alerts from blindness alerts

An anomalous data export alert states a behavioral hypothesis. A missing heartbeat alert indicates observability may be degraded.

Both may need priority, yet the same claim "customer data is being exfiltrated" should not be made merely because a log source went silent.

## 7. From alert to incident decision

After receiving an alert, the intake responder needs to acknowledge work and evaluate relevant questions:

1. Does the evidence match the identity, tenant, and time?
2. Are sources missing, duplicated, or schema-invalid?
3. Was the action confirmed legitimate by an authorized party?
4. Are there related permission changes, login sessions, or access channels?
5. Do other signs strengthen or weaken the hypothesis?
6. Does it need handling under the incident process while still being verified?

There is no need to wait for a perfect conclusion before acknowledging or escalating. However, separate facts, hypotheses, and conclusions to avoid making reports stronger than the evidence.

### A triage example

An alert shows user-demo-07 exported 12,000 records across 3 jobs in tenant A.

Possibilities include:

- A legitimate, approved export batch.
- A new workflow increased volume while the rule lacks context.
- Miscounted data or a duplicated event.
- The identity is being used outside its permitted purpose.

Having export permission does not rule out identity compromise. High volume alone also does not confirm compromise.

If the activity is confirmed legitimate, record how it was verified and assess whether the rule needs adjustment. Do not create a permanent exemption solely because one alert turned out to be legitimate activity.

### Acknowledging intake differs from completing investigation

DET-OWNER-03 requires acknowledgment within 5 minutes. That milestone measures a person or role accepting accountability per process, not a commitment to finish investigating within 5 minutes.

A notification destination accepting delivery also does not prove an on-call responder read it. The system must track delivery, acknowledgment, and escalation separately.

## 8. Specification template for a detection requirement

A sufficiently clear requirement should include these components:

| Component | Content to define |
| --- | --- |
| ID and version | Stable identifier of the requirement and rule |
| Objective | Risk or scenario to recognize |
| Scope | Services, data, tenants, and identity groups |
| Sources | Event types, schema, trusted fields, and supported latency |
| Conditions | Filters, grouping keys, windows, counts, sums, and boundaries |
| Data handling | Duplicates, late arrivals, invalid schema, and missing fields |
| Outputs | Alert content, evidence, and states |
| Deadlines | Start milestones, end milestones, and measurement conditions |
| Ownership | Rule owner, intake role, and escalation path |
| Exceptions | Scope, authority, expiration date, and audit trail |
| Verification | Test data, oracles, and limits of conclusions |

Illustrative representation of the conditions portion:

```yaml
ruleId: DET-EXPORT-01
ruleVersion: 1
sourceEvent: export.completed
groupBy:
  - initiatingPrincipal
  - tenantId
window:
  basis: eventTime
  seconds: 300
  lowerBound: exclusive
  upperBound: inclusive
conditions:
  minDistinctExports: 3
  minTotalRecords: 10000
deduplicateBy: eventId
groupAlertForSeconds: 600
normalDetectionDeadlineSeconds: 90
notificationDeadlineAfterAlertSeconds: 30
```

This is an illustrative structure, not a specific product's configuration. Support for late-arriving events, failure models, permissions, and human workflows still needs to be described.

Do not substitute threshold configuration for the full requirement. A rule might compute accurately yet lack an owner, fail to preserve evidence, or fail to detect a lost source.

## 9. Test case for threshold-exceeding data export detection

**ID:** TC-DET-EXPORT-001.  
**Requirements:** DET-EXPORT-01@1, DET-TIME-02@1, and DET-DEDUP-04@1.

**Preconditions:**

- A test identity authorized to create export jobs in tenant A.
- Events have valid schemas and trusted source fields.
- Pipeline is operating under normal conditions.
- Intake role and test notification destination are configured.
- Test harness controls or measures time with appropriate precision.
- No stale data with the same grouping key pollutes the window.

**Illustrative steps:**

1. At second 0, complete job E1 with 3,500 records.
2. At second 100, complete E2 with 3,500 records.
3. At second 200, complete E3 with 3,000 records.
4. Verify all three business outcomes and the expected event set.
5. Monitor ingestion, processing, and alert storage.
6. Monitor receipt by the test notification destination.
7. Resend a duplicate copy of one event with the same eventId.
8. Generate additional evidence in the same group within the grouping interval.
9. Reconcile counts and alert links.

**Expected results:**

- Prior to E3, the group has not met both conditions.
- E3 brings the window total to 3 jobs and 10,000 records.
- Alert matches identity, tenant, rule, and version.
- Evidence links E1, E2, and E3 completely; contains no record contents.
- Alert is stored within at most 90 seconds from when E3 satisfied the condition.
- Test notification destination receives it within at most 30 seconds from alert storage.
- The resent event does not increase job count or total records.
- New evidence within the grouping interval updates the alert properly per policy.

### Testing the human component appropriately

To evaluate DET-OWNER-03, conduct a drill or simulation with clear personnel and responsibilities, recording intake acknowledgment and escalation.

Automated tests showing a notification endpoint returning success only support conclusions about notification delivery. They do not prove the on-call schedule is staffed, that the responder accepted responsibility, or that an investigation occurred.

Tests must use test destinations to evaluate mechanisms without accidentally creating a real incident in production operations.

## 10. Condition and boundary verification matrix

| Scenario | Expected outcome under example requirement set |
| --- | --- |
| 2 jobs, total over 10,000 | No alert generated by this rule |
| 3 jobs, total 9,999 | No alert generated by this rule |
| 3 jobs, total exactly 10,000 | Alert generated |
| One event exactly at lower bound t − 300 | Event excluded from window |
| Jobs split across two tenants | Not merged to cross threshold |
| One event resent multiple times | Counted logically only once |
| Out-of-order events within supported bound | Recomputed and condition recognized accurately |
| Missing mandatory identification field | Do not fabricate identity; log data error per policy |
| Client self-declares record count or different identity | Does not overwrite trusted source fields |
| Late data beyond normal bound | Evaluated under appropriate mode; not reported as meeting normal deadline |
| Multiple evidence items in same group within 10 minutes | Updates alert and retains evidence |
| Same identity, different tenant qualifies | Not masked by previous tenant's alert |
| Business-approved legitimate job without rule exemption | Rule still matches if condition met; triage confirms context |
| Business source has no activity but heartbeat continues | Do not confuse lack of transactions with lost source |
| No heartbeat received for 120 seconds | Degradation alert within subsequent limit |

The row about legitimate jobs is crucial: meeting technical conditions and actually being an incident are two different labels. If the rule lacks exclusion criteria, do not write a test demanding silence solely because the tester knows the activity is legitimate.

When a real source omits an event type, a test suite injecting data directly into the rule engine does not prove the system detects end-to-end. Check the entire path from business action to output.

## 11. Measuring detection latency and quality

### 11.1. Separating measurement milestones

| Milestone | Meaning |
| --- | --- |
| t0 | First related activity milestone defined by the scenario |
| t* | Time when the rule condition becomes satisfied per event data |
| ti | Time when required data is ingested |
| ta | Time when alert is stored |
| tn | Time when notification destination receives it |
| tack | Time when responder acknowledges responsibility |
| tc | Time when triage or handling decision is made per process |

In the test above, t* is second 200. Under the illustrative requirements:

- Normal data must arrive within source limits; final data could arrive at second 260.
- ta must not be later than second 290.
- If ta is at second 290, tn must not be later than second 320.
- Intake acknowledgment has a separate limit measured from tn, not reset from ta or t0.

The 90-second limit of DET-TIME-02 measures from when the condition is satisfied, not from the first job at second 0. Requiring multiple actions can itself create a waiting interval before the threshold is crossed. Risk assessments must consider that interval as well, especially when harm can occur from the very first job.

### 11.2. Do not conflate metrics with different meanings

Time from initial activity to detection, from alert to notification, from notification to acknowledgment, and from acknowledgment to conclusion should not be used interchangeably.

A system may generate alerts on time while notification fails. Or notifications may arrive quickly while nobody acknowledges them. Both affect handling capability but have different faults and owners.

If using MTTD, define "start time" and "detected" for the measurement set. In production, the actual start time of harmful activity may be unknown; using the earliest discovered event must be explicitly recorded as an estimate based on available evidence.

Do not fill in 0 for unknown durations. Averages can also mask very slow cases, so examine distributions and limit-breaching cases.

### 11.3. Evaluating true and false alerts under clear labels

Distinguish:

- Rule evaluated condition accurately, yet situation confirmed as legitimate activity.
- Rule evaluated wrongly due to double counting, wrong tenant grouping, or bad data.
- Scenario requiring detection where rule failed to generate an alert.
- Unclassified alerts.

To compute precision, TP / (TP + FP) can be used over classified alerts under an agreed definition. Do not automatically treat unclassified alerts as FP.

To evaluate recall, there must be a basis of situations that should have been detected, including missed ones. Labeled drill data supports that measurement for synthetic scenarios, without proving recall across all real-world incidents.

Zero recorded incidents does not mean zero misses. Data may simply be insufficient to know.

## 12. Detecting when the observation system fails

### 12.1. Heartbeats and canaries

Heartbeats show a source is still sending periodic signals even when there are no business transactions.

A canary can check more deeply by generating a test signal passing through the steps to verify. Checking only that a process is running leaves unknown whether parsers, rules, or notifications work.

Canaries must be identified via a trusted mechanism and managed separately in metrics. Do not allow a user-supplied field to mark activity as "test" and evade detection.

For DET-SOURCE-05, the silence timer relies on the last valid heartbeat received. A future timestamp self-declared in a payload must not trick the monitor into believing the source remains healthy for hours.

### 12.2. Backlog, schema errors, and storage exhaustion

Monitor at least the factors appropriate to the architecture:

- Ingestion latency.
- Age of unprocessed events.
- Count or rate of schema errors.
- Queue, storage, and index health.
- Health of alert and notification outputs.
- Processor read permissions for the right data.

Having connectivity to the data store does not prove new data is arriving. Having high log volume does not prove the event types needed by rules remain complete.

During overload, policies for dropping, buffering, late processing, or escalation must be specified. Do not silently drop collection of mandatory events while still reporting normal detection status.

### 12.3. Restarts and recovery

After a restart or recovery, verify:

- Rule versions and exceptions remain accurate.
- Window state and deduplication IDs were not lost or reused incorrectly.
- Duplicate alerts are not generated from re-reading data.
- Open windows prior to the disruption were not missed.
- How replayed data is distinguished from new activity.
- Notification and escalation mechanisms actually recovered.

Detecting a pattern in old data can still matter, but must be explicitly recorded as retrospective analysis. Replaying data does not retroactively meet previously missed alert deadlines.

Service recovery must also examine related controls: if old permissions are inadvertently restored, regression signals and detection conditions must be within confirmed scope.

## 13. Maintaining rules and evidence across the lifecycle

A detection rule can become unsuitable after products, data, or usage patterns change.

Triggers requiring re-evaluation include:

- Adding export channels or changing record counts per job.
- Changing how initiators are attached to workers.
- Changing schemas, tenant identifiers, or time sources.
- Changing how alerts are sent, grouped, or stored.
- Changing on-call schedules or notification services.
- Changing recovery configurations, window state, or deduplication mechanisms.
- Discovering a missed scenario or excessive legitimate alerts causing overload.

Every change to thresholds, windows, or exceptions needs versioning and rationale. Do not reduce alert volume by raising thresholds and call it an improvement without assessing missed-risk exposure.

### Exceptions must be scoped

An exception for an approved export batch may need to specify identity, tenant, channel, time range, limits, and responsible owner.

Test cases both inside and outside the exception. Expiration must be enforced; those modifying exceptions need authority and an audit trail.

An exception to one rule does not grant exemption from all logging, authorization, or all other detections for that identity.

### Evidence to retain

| Artifact | Purpose |
| --- | --- |
| Versioned requirements and rules | Know the exact conditions applied |
| Risk scenarios and test suites | Know the verified scope |
| Linked events and alerts | Inspect the basis of decisions |
| Storage, send, receipt, and acknowledgment timestamps | Evaluate each deadline |
| Source status and pipeline errors | Explain data limitations |
| Triage outcomes and classification rationale | Feed back on detection quality |
| Threshold or exception changes | Trace tuning decisions |

Evidence may contain sensitive information about operations and weaknesses. Enforce access control, data minimization, and retention periods based on appropriate grounds, rather than collecting and retaining everything indefinitely.

## 14. Common specification and evaluation errors

| Error | Consequence | Improvement |
| --- | --- | --- |
| "Detect all anomalies" | Lacks scope or oracle | Choose specific scenarios, sources, and conditions |
| Equating alerts with incidents | Conclusions exceed evidence | Keep triage, certainty level, and rationale |
| Injecting data only into rule engine | Misses source and transport failures | Include end-to-end tests from business actions |
| Counting requests instead of completions | Wrong data semantics | Fix which events and states count |
| Grouping all workers under one user | Wrong grouping or loses initiator | Keep initiating and execution identities separate |
| Ignoring duplicates or out-of-order arrivals | Miscounts or misses windows | Specify IDs, windows, and supported late bounds |
| Measuring from log ingestion and calling it end-to-end latency | Omits transport latency | Track milestones per requirement definitions |
| Treating notification endpoint receipt as responder acknowledgment | Hides accountability gaps | Track acknowledgment and escalation separately |
| Treating quiet sources as no incidents | Blindness goes unnoticed | Heartbeats, canaries, and degradation alerts |
| Raising thresholds to cut alert volume | May mask more risk | Evaluate quality on labeled sets and missed scenarios |
| Allowing non-expiring exceptions | Creates long-term unmonitored blind spots | Bind scope, approver, and termination conditions |
| Putting tokens and record contents into alerts | Detection system leaks data | Use references and role-authorized minimal data |

## 15. Completion criteria for detection specification and verification

A detection requirement is ready for implementation and evaluation when:

- Specific risk scenarios, assets, and scope exist.
- Catalog of sources and trusted data fields exists.
- Conditions, grouping keys, windows, thresholds, and boundaries are clear.
- Handling of duplicates, late arrivals, and missing data is defined.
- Alerts explain rationale, include evidence, and expose no secrets.
- Each deadline has distinct start and end milestones.
- Intake, acknowledgment, and escalation roles exist.
- Loss of observability has appropriate detection mechanisms.
- Positive, negative, boundary, source-failure, and end-to-end tests exist.
- Rule versions, exceptions, and changes are traceable.
- Results accurately report normal, degraded, or retrospective conditions.
- Coverage limits and measurement quality are not masked behind a generic safety claim.

The value of incident detection lies in turning a risk hypothesis into verifiable signals and accountable work. A rule has operational meaning only when data, deadlines, evidence, and intake processes jointly satisfy confirmed requirements.
