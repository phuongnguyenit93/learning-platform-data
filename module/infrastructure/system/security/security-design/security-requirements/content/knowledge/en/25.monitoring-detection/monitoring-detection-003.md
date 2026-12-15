# Alerting on authorization failures

## 1. From denial events to an actionable signal

An authorization failure alert is an alert generated from access denial decisions or a correlated pattern thereof, aimed at detecting activity that warrants review.

A denied request may indicate resource enumeration, scope-bypass attempts, or credential abuse. It can also stem from stale links, valid role changes, UI bugs, or misconfigured workloads.

Therefore, a requirement to "alert on authorization errors" is insufficient. You must specify:

- Which events are valid inputs?
- Is the counting unit a request, a decision, or a log copy?
- How are events grouped by actor, tenant, resource, and action?
- Over what window and count does the alert condition trigger?
- How quickly must the alert be generated and delivered to the right destination?
- Who receives it, how is noise reduced, and how are misses verified?
- When input data fails or is missing, what status does the system report?

OWASP requires designing logging, monitoring, and alerting based on risk, while noting that mechanical application can generate excessive noise that causes real signals to be ignored. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#which-events-to-log).

This lesson aims to turn a detection hypothesis into measurable and verifiable security requirements, from event sources to alert handling.

## 2. Distinguishing events, detections, alerts, and incidents

| Concept | Meaning | What must not be inferred |
|---|---|---|
| Event | Record of a decision or activity | A single event is not an attack |
| Detection condition | Condition or pattern to detect | A matching condition does not prove intent |
| Detection candidate | Machine determination that a pattern matched | Not guaranteed to have been delivered to handlers |
| Alert | Signal with context and lifecycle for handling | Creating an alert does not mean someone read it |
| Incident | Incident declared under an authoritative process | Not every alert becomes an incident |
| Response | Remediation action | An alert does not grant authority to lock accounts or alter data |

### 2.1. Authorization denied differs from authentication failure

An authenticated principal lacking permission to read an object is one event type. Failure to verify credentials is another.

Authorization-evaluation service errors must also be distinguished from policy determinations of insufficient privilege. If infrastructure fails to return a decision, do not increment a "user attempted unauthorized privilege" counter as if that evidence existed.

In this lesson, the primary rule uses valid DENY decisions from authoritative enforcement points. Input or evaluation errors are tracked by a separate signal group.

### 2.2. HTTP status codes do not replace event semantics

Counting 403 responses at a proxy can include many causes unrelated to business authorization. An API may also mask forbidden resources with different responses or return partial errors in batches.

Detectors need events with explicit type, source, and decision outcomes. Response codes can add context but are not the sole basis.

### 2.3. Absence of DENY does not prove security

A bypass path may allow access without generating any denials. A compromised credential with broad privileges may also perform only permitted actions.

DENY-based alerts have their own detection scope. Do not use them as proof that all unauthorized privilege use is detected.

## 3. Building risk-based detection hypotheses

### 3.1. State the behavior to look for

Example hypothesis:

> An authenticated principal repeatedly attempts to read multiple out-of-scope resource references within a short time; the system must emit a signal to check for resource enumeration or integration errors.

The hypothesis specifies actor, action, target diversity, and timeframe. It does not conclude that every principal matching the pattern is an attacker.

Another hypothesis might be a workload that should never need administrative functions repeatedly calling that action. It need not use the same threshold as routine resource reads.

### 3.2. From threat to rule properties

| Scenario | What to detect | Conditions to consider |
|---|---|---|
| Trying multiple object IDs | Resource scope enumeration | Decision count and distinct target reference count |
| Calling admin functions outside duties | Privilege escalation attempt or misconfiguration | Action group and actor type |
| Multiple tenant errors | Cross-tenant access or mapping bugs | Trusted tenant context |
| Spike in denials right after deployment | Policy or client bug | Application version and deployment history |
| Multiple principals failing evaluation simultaneously | Shared dependency outage | Separate infrastructure events; do not merge into DENY |
| One actor probing slowly over a long period | Evading short-window rules | Rules or analysis with different windows |
| Multiple coordinated actors | Distributed behavior | Permitted linkage signals, not IP alone |

One rule does not have to address every row in the table. However, scope and blind spots must be documented.

### 3.3. Priority and confidence are two dimensions

A sensitive action may carry high impact even when attack evidence is weak. A counting pattern may match with certainty while the root cause remains legitimate activity.

Distinguish impact level, input trustworthiness, certainty that the pattern matched, and post-investigation root-cause assessment.

Do not label something a "confirmed attack" merely because an arithmetic threshold was crossed.

## 4. Input data contract

### 4.1. Fields required for rules

| Group | Required data |
|---|---|
| Source | Service, enforcement point, and trusted producer scope |
| Decision | Event type, outcome, reason, and decision reference |
| Actor | Principal, issuer domain, and verification status |
| Tenant | Scope established by a trusted source |
| Action | Action or action group via versioned mapping |
| Target | Type and safely handled reference |
| Time | Event timestamp and ingestion reception timestamp |
| Linkage | Event ID, interaction, or appropriate request reference |
| Context | Policy version, application, and details needed for analysis |

Do not include passwords, tokens, full request bodies, or resource contents in alerts.

### 4.2. Authoritative fields vs. self-asserted values

Principals and tenants used for grouping must come from verified context, not headers or JSON set by callers.

If a sufficiently trusted principal is unavailable, do not lump all events into one user named UNKNOWN and generate false alerts. Require an insufficient-data state, separate handling bucket, and coverage reporting.

A requested resource reference does not prove the resource exists. Detectors can count distinct references without reading content or querying owners unnecessarily.

### 4.3. Counting units must be defined

In this example, the unit is a final logical denial decision at the enforcement point selected by the rule.

Descriptions of the same decision across multiple layers or transport duplicates must not increment counts. A batch containing multiple independent decisions requires a clear per-item contract.

A new request denied from cache can still be a new logical decision. Do not drop it merely because the policy service was not called.

Event IDs and decision references need appropriate uniqueness scopes. A Request ID reused by a caller is not a safe key for dropping independent attempts.

## 5. Specifying an illustrative rule

### 5.1. Scope and assumptions

Suppose a multi-tenant system has document-read actions. The sample rule looks for one principal attempting multiple target references and getting denied within a short period.

The following numbers are learning assumptions, not standard thresholds for every system:

- 60-second sliding window by event time.
- At least 20 distinct logical denial decisions.
- At least 10 distinct target references.
- Grouped by identity issuer, principal, trusted tenant, and action group.
- Only selected sources and decision types included.

Allowed reasons include missing action permission and resource scope mismatch. Authorization-evaluation infrastructure errors are excluded from this count.

### 5.2. Formal conditions

Let G be a group:

~~~text
G = (identity_issuer, principal_ref, actor_tenant_ref, action_group)

E_G(t) = valid, distinct decisions belonging to G
         with occurred_at in the interval (t - 60 seconds, t]

The rule matches when:
    count(E_G(t)) >= 20
and count(distinct target references in E_G(t)) >= 10
~~~

The exact point t - 60 seconds is excluded; t is included. Choose and maintain consistent boundary rules so tests and the engine do not interpret them differently.

A sliding window is not the same as calendar-minute buckets. A sequence spanning a minute boundary can still fall within 60 seconds and must be evaluated.

t may be the timestamp of an event that causes the decision set to satisfy conditions. When data arrives out of order, the engine must re-evaluate affected windows per contract.

### 5.3. Count only semantically valid evidence

Redelivered transport events do not increment decision counts. Multiple logs describing the same decision do not increment counts either.

If the same `principal_ref` can exist in two issuers, `identity_issuer` must be part of the key. If IDs can overlap across tenants, the tenant key must not be omitted.

Target references need appropriate types and namespaces. Do not treat two encodings of the same reference as two targets if normalization contracts define them as equivalent.

At the same time, do not arbitrarily normalize in ways that merge genuinely distinct IDs.

### 5.4. A pattern match does not prove resources were read

The rule counts denied requests and attempted references. It does not prove those resources exist, that data was exposed, or that the actor had malicious intent.

If a legitimate program tries 20 times across 12 references and all are denied, the pattern still matches the specification. Judging whether that is a useful alert or noise belongs to root-cause analysis, context, and versioned tuning.

Do not arbitrarily discard results just because a tester knows the program is legitimate when the rule lacks a corresponding exception condition.

## 6. Event time, late-arriving data, and latency

### 6.1. Milestones must be distinct

A model may use:

- T_qualify: event time at which the window meets conditions.
- T_ready: milestone when ingestion has received the full set of events needed to prove the condition.
- T_candidate: candidate and linkage info durably persisted.
- T_destination_ack: destination acknowledges receipt per contract.
- T_human_ack: accountable person acknowledges handling.

T_ready must rely on timestamps established by a trusted ingestion component. Never use the time the engine started processing to reset latency when it was backlogged for minutes.

Distinguishing occurrence time from observation time also appears in OpenTelemetry's log model via Timestamp and ObservedTimestamp. Field names in this lesson are design examples, not a default mapping to every system. [OpenTelemetry, Logs](https://opentelemetry.io/docs/concepts/signals/logs/).

### 6.2. Specifying latency per segment

Example choices:

~~~text
T_candidate - T_ready <= 30 seconds

T_destination_ack - T_candidate <= 30 seconds
~~~

These are deadlines for candidate creation and delivery to the destination, not promises that an on-call responder has read it in 30 seconds.

If sources can take minutes to reach ingestion, these two bounds do not prove fast end-to-end detection. Separate requirements are needed for transport, freshness, clock skew, and failure models.

If targeting an end-to-end deadline, the budget must cover every segment, durable writes, and measurement accuracy. Do not report only query execution time.

### 6.3. Late-arriving events

Suppose the realtime processing path accepts up to 30 seconds of input lateness under the chosen measurement method.

State must be retained long enough for the window, lateness, and recovery needs. Do not immediately evict window data simply because processing wall-clock time has moved past event time.

Events within limits update relevant windows and may generate candidates after the sequence occurred. Alerts must reflect the actual behavior timeframe.

If threshold proof already holds from available events and conditions do not require waiting for other data, do not unnecessarily wait for watermark completion before creating a candidate.

### 6.4. Out-of-bounds events and historical replay

Events that are too late must not silently disappear from all reports. Require a backfill policy, historical analysis, or tagging as outside realtime guarantees.

Alerts from replay must carry appropriate labels. Do not depict a sequence from yesterday as an ongoing attack simply because it was ingested today.

Missing or anomalous future timestamps require data quality handling. Do not replace everything with receive time while still claiming intact event-time semantics.

## 7. Alert lifecycle, deduplication, and routing to the right place

### 7.1. From rule match to handler

~~~mermaid
flowchart LR
    A["Trusted events"] --> B["Normalize and deduplicate"]
    B --> C["Compute windows and conditions"]
    C --> D["Candidate durably persisted"]
    D --> E["Group, prioritize, and route"]
    E --> F["Destination acknowledges receipt"]
    F --> G["Handler acknowledges and analyzes"]
    G --> H["Conclude or escalate to incident process"]
~~~

A dashboard showing a candidate does not prove the handling queue received it. A destination ACK also does not prove an on-call person read it.

Each state needs timestamps and confirmation sources. Routing failures must have bounded retries and separate detection mechanisms.

### 7.2. One sequence need not create a new alert per event

In the example, after the initial trigger, subsequent matches in the same group can update the same alert episode.

An illustrative cooldown is 300 seconds from the recorded notification milestone. During this period, counts, targets, and evidence continue updating; only repeated notifications are throttled per rule.

Do not reset the cooldown on every new event, as that can delay subsequent notifications indefinitely.

If severity escalation conditions trigger, policy may require supplemental notification without waiting for cooldown. This condition must be specified and tested.

### 7.3. Delivery deduplication differs from noise reduction

Candidates or alerts need stable IDs so retrying the same notification does not create multiple cases when the destination supports idempotency.

Do not promise exactly-once delivery if the destination lacks that capability. Specify how lost ACKs or duplicate notifications are handled.

Deduplication must not merge different tenants, principals, or rule versions just because alert titles match.

### 7.4. Restarts and closing episodes

Window checkpoints, input offsets, and alert ledgers need a consistent recovery model. After a restart, do not forget half a sequence or re-send bursts of previously delivered alerts.

An episode can close after a quiet period or defined handling decision. However, having no new events while the pipeline lost data does not prove activity stopped.

Alert status and data health must be viewed together. Recovery or replay must not automatically close unresolved cases.

## 8. Alert contents must be sufficient and bounded

### 8.1. Required information

An alert should include rule ID and version, hypothesis, actor group, authorized tenant scope, window, decision count, target count, and evidence reference.

Distinguish impact level, pattern-match result, and investigation conclusion. Do not label "compromised" from denials alone.

Evidence links must enforce authorization on access. Knowing an alert ID does not grant permission to download logs of another tenant.

### 8.2. Summary alert example

~~~json
{
  "alert_id": "alert-demo-31",
  "rule_id": "AUTHZ-DENY-ENUM",
  "rule_version": "demo-v1",
  "hypothesis": "Repeated denied access to diverse requested references",
  "group": {
    "identity_issuer": "issuer-demo-a",
    "principal_ref": "principal-demo-01",
    "actor_tenant_ref": "tenant-demo-a",
    "action_group": "document.read"
  },
  "window": {
    "start_exclusive": "2026-11-27T02:00:00Z",
    "end_inclusive": "2026-11-27T02:01:00Z"
  },
  "evidence_summary": {
    "distinct_denial_decisions": 20,
    "distinct_requested_refs": 12,
    "evidence_set_ref": "evidence-set-demo-31"
  },
  "severity": "MEDIUM",
  "pattern_state": "MATCHED",
  "incident_assessment": "UNCONFIRMED",
  "created_at": "2026-11-27T02:01:20Z",
  "destination_ack_at": "2026-11-27T02:01:35Z",
  "human_ack_at": null
}
~~~

The example uses synthetic data. Destination acknowledgment does not mean a handler has acknowledged it.

All 20 events, raw credentials, or document contents do not belong in notifications. Details can reside in an evidence store with separate authorization.

Principal and tenant references remain protected data; they do not become public information merely because opaque IDs are used.

## 9. Reducing noise without losing detection scope

### 9.1. Understanding normal activity

Legitimate causes can generate many DENYs:

- Users opening old links after a permission was revoked.
- Clients still displaying features removed from a role.
- Jobs calling wrong APIs or mis-mapped tenants.
- A deployment changing policy versions.
- Authorized verification tasks generating test data as planned.

These situations still have operational value. Classify or route them appropriately instead of blindly discarding all of them.

An internal workload or highly privileged principal can also be compromised. Do not exempt that actor type across all rules.

### 9.2. Count, diversity, and ratio answer different questions

Decision count indicates volume. Distinct reference count indicates target diversity. Denial ratio can help compare against total activity.

If using ratios, the denominator must match the exact scope: same actor, tenant, action, window, and request type. Do not divide business DENYs by total requests including health checks and call that a privilege error rate.

A principal with one denial on one request has a 100% ratio but little evidence of a sequence. Minimum counts alongside context may be needed.

Conversely, a high-volume actor can still make many unauthorized attempts despite a low ratio. Do not look solely at percentages.

### 9.3. Exceptions need owners and expirations

A valid suppression requires:

- Actor, tenant, action, and rule scope.
- Rationale and decision source.
- Accountable owner.
- Start and expiration times.
- Review or revocation conditions.
- Change audit trail.

Do not auto-extend suppressions just because events keep appearing. Do not use unlifecycle-managed "trusted" lists.

Suppression can reduce notifications or adjust priority per policy, but must not delete raw events or hide suppressed match counts.

Upon expiration, the rule must revert to its defined behavior. This must be tested, not assumed from having an `expires_at` field.

### 9.4. Versioned tuning

Changing thresholds, action mappings, reason lists, or grouping keys can alter detection scope.

Record version, rationale, evaluation data, and effective time. Backtesting under the same version must produce reproducible results under published assumptions.

Do not raise thresholds solely to cut alert volume without examining patterns that may be missed. If deliberately accepting a blind spot, document it and identify compensating controls or detectors where needed.

Cold start or missing baseline data also needs a dedicated state. A baseline without history does not become strong grounds for labeling anomalies.

### 9.5. Limits of short-term rules

A rule of 20 decisions in 60 seconds can miss actors probing slower, using multiple principals, or performing a single high-impact action.

Long-window rules, sensitive-action rules, or multi-source correlation may be needed. They require separate requirements and must not be implicitly claimed as covered by the sample rule.

Do not group all principals sharing an IP as definitely the same actor. Proxies, NAT, and unverified IPs can create false correlations.

## 10. Data health and detector health

### 10.1. Absence of alerts has many causes

There may genuinely be no matching patterns. Or the source stopped emitting, the collector halted, the schema changed, the rule was disabled, or the alert destination stopped receiving.

A separate observability layer is needed for:

- Source and enforcement point coverage.
- Input events: valid, missing fields, or dropped by reason.
- Ingestion latency and overly late events.
- Checkpoints, queues, processing errors, and state health.
- Enabled rules and actual running versions.
- Persisted candidates, ACKed notifications, and delivery failures.
- Active suppressions and affected match counts.

Heartbeats prove a level of connectivity, not that every decision was completely recorded. Appropriate reconciliation is needed if higher completeness is required.

### 10.2. Do not hide lost data inside filters

A schema change can cause all events to fail actor or reason filters. Looking only at zero alerts makes the system appear healthy when it is actually blind.

Filters need metrics by drop reason and quality alerts. Unqualified events must not be dumped into an UNKNOWN group just to maintain counts.

Distinguish policy-compliant filtering from inability to process due to data contract errors.

### 10.3. Load capacity and bounded state

Load requirements must specify event rate, concurrent groups, target diversity, window length, lateness, and replay demand.

A system handling high event volume for one principal may not handle the same volume distributed across thousands of principals.

If state is evicted due to resource exhaustion, surface that guarantees are no longer met. Do not silently forget groups and report no suspicious activity.

Backpressure, buffers, and recovery all have limits. Load profiles and failure models must be chosen before claiming SLAs.

### 10.4. Detector failures must not weaken authorization

Observability systems may become unavailable while enforcement points must still uphold mandatory access policies.

Absence of alerts does not become evidence that a request was allowed. Detector errors must also never turn DENY into ALLOW.

If a design needs an inline blocking decision from a risk system, that is a different control from asynchronous alerting and needs separate failure requirements.

### 10.5. Detecting alert delivery failures

If a destination does not ACK, require bounded retries and clear pending or failed statuses.

Detecting delivery failures must not depend solely on the broken channel itself. It can be a defined fallback channel, a monitored dashboard, or an independent health mechanism.

Do not record DELIVERED merely because the send function returned before the destination actually accepted receipt per contract.

## 11. Ownership, privacy, and post-alert response

### 11.1. An alert needs a concrete intake point

Define the team or role responsible by service, tenant, impact level, and on-call hours.

Milestones to distinguish:

- Intake destination.
- Handler acknowledgment.
- Analysis start.
- Reassignment or escalation.
- Conclusion or incident declaration.

For instance, if no human acknowledges within 5 minutes of destination ACK during committed on-call coverage, the system must escalate per the sample workflow. This is an overdue detection and forwarding requirement, not a machine promise that forces a human to read.

On-call schedules, time zones, and after-hours coverage must be defined. Do not assume all teams are continuously staffed.

### 11.2. Runbooks must start with verification

Review steps may include:

1. Check source health and data completeness.
2. Confirm group, window, and exact rule version.
3. Rule out duplicates, client bugs, or known policy changes.
4. Inspect actions, sensitivity, and relevant privilege relationships.
5. Reconcile privilege changes or related actions if sources exist.
6. Assess whether to escalate to an incident, fix an integration, or keep monitoring.
7. Record the conclusion and minimum evidence.

You do not need to open forbidden resource contents to prove an actor attempted to access them.

### 11.3. Do not react automatically from a single label

If an alert can trigger account locking, credential revocation, or tenant blocking, the response mechanism needs separate authorization, conditions, and audits.

Actors must not be able to inject arbitrary commands into an alert field and cause response systems to execute them. Runbooks and automated actions must rely on authoritative configuration.

Consider whether attackers can generate signals to cause false lockouts against others. An alert referencing an unverified IP or ID is insufficient to establish definitive attribution.

Response measures may require re-checking current context, idempotency, and false-positive recovery paths.

### 11.4. Evidence and notifications have separate permissions

Alerts may contain principals, tenants, source addresses, and activity histories. Limit recipients and data in sent payloads.

Do not put raw tokens or document contents into messages. Do not use URLs containing credentials to share evidence.

Alert recipients do not implicitly gain permission to view every tenant. Evidence stores must check permissions at access time, not only at link creation.

Candidates, cases, notifications, exports, and test data all need appropriate retention. Closing a case does not mean immediately deleting all evidence, nor retaining it indefinitely.

## 12. Measurable requirement set for the sample rule

### 12.1. Assurance scope

The sample rule applies to inventoried document-read denial sources with trusted actors and tenants, where events follow identity and timing contracts.

Thresholds in this lesson include a 60-second window, 20 decisions, 10 references, 30-second input lateness, 30-second candidate creation, 30-second destination ACK, and 300-second cooldown.

For source health in the example, heartbeats are every 10 seconds. A source is marked STALE when more than 20 seconds elapse without a valid heartbeat per trusted observation timestamps. This is only a connectivity signal; other completeness checks remain necessary.

Load profiles, group counts, recovery capability, and clock bounds must be locked before verification. Do not use a small-data test to promise the same latency for unbounded load.

### 12.2. Requirement and acceptance criteria matrix

| ID | Requirement | Acceptance criteria |
|---|---|---|
| DA-01 | Only DENY decisions with valid type, source, and context are counted | Auth failures, evaluation errors, or spoofed events do not increment counts; data errors tracked separately |
| DA-02 | Group by issuer, principal, trusted tenant, and versioned action group | Principals sharing names across issuers or cross-tenant events are not merged outside policy |
| DA-03 | Create candidate when at least 20 decisions and 10 distinct references occur in (t - 60s, t] | Verify thresholds, missing one condition, and exact boundaries; do not substitute minute buckets |
| DA-04 | Transport duplicates do not increment counts; independent decisions are not wrongly merged | Event redelivery creates no false threshold; independent request repeats and cache DENYs count properly |
| DA-05 | Late events within 30 seconds are processed by event-time; out-of-bounds follow separate policy | Relevant windows can be re-evaluated; backfills do not masquerade as realtime detections |
| DA-06 | Candidate is durably persisted within 30 seconds from T_ready | Measured from complete-input milestone, not reset to when the engine began computing |
| DA-07 | Destination ACKs within 30 seconds of candidate per delivery contract | Missing ACKs trigger retries or error status; machine ACKs are not recorded as human reads |
| DA-08 | 300-second cooldown is not extended merely by new events; matches keep updating | Does not send a new alert per event; does not lose evidence or block defined escalations |
| DA-09 | STALE sources and data quality errors are not interpreted as zero activity | Sample STALE condition triggers health alert within 60 seconds of occurring; missing-field sources have indicators and owners |
| DA-10 | Restarts, replays, and version changes do not silently drop windows or duplicate cases | Checkpoints and ledgers reconcile; unrecoverable segments are reported as lacking assurance |
| DA-11 | Alerts are routed by scope with owners and evidence access permissions | Cross-tenant users cannot read details; missing acknowledgment within 5 minutes of on-call scope escalates per plan |
| DA-12 | Rule and suppression changes require authorization, versioning, auditing, and expiration | Callers cannot disable rules or add exceptions; expired suppressions restore defined behavior and retain impact metrics |

DA-09 does not promise heartbeats prove every event arrived. It requires not confusing an unobservable source with a source having zero denials.

DA-10 does not claim every outage leaves SLAs unaffected. If recovery exceeds limits, report violations and remediate rather than shifting baselines to mark a pass.

### 12.3. Traceable specification example

~~~yaml
requirement_id: DA-03
risk_id: TH-DETECTION-02
hypothesis: A principal attempts to read multiple unauthorized references in a short time
rule_id: AUTHZ-DENY-ENUM
rule_version: demo-v1
input_contract:
  event_type: authorization.denied
  outcome: DENY
  actor_state: VERIFIED
  source: Document-read enforcement point in inventory
  allowed_reasons:
    - MISSING_ACTION_PERMISSION
    - RESOURCE_SCOPE_MISMATCH
group_by:
  - identity_issuer
  - principal_ref
  - actor_tenant_ref
  - action_group
window:
  type: SLIDING
  time_basis: occurred_at
  span_seconds: 60
  left_boundary: EXCLUSIVE
  right_boundary: INCLUSIVE
thresholds:
  minimum_distinct_logical_denials: 20
  minimum_distinct_requested_refs: 10
late_input:
  maximum_realtime_delay_seconds: 30
  outside_limit: Flag and process per backfill policy
alert_behavior:
  candidate_deadline_from_ready_seconds: 30
  destination_ack_deadline_seconds: 30
  cooldown_seconds: 300
  keep_evidence_during_cooldown: true
failure_behavior:
  - Do not relax authorization because detector failed
  - Do not merge events missing principal into a synthetic actor
  - Report insufficient-assurance status and notify owner
verification:
  - Test thresholds and boundaries
  - Test tenant, issuer, and duplicates
  - Test late arrival, restart, and suppression
owner: Document service team and security monitoring team
~~~

This is an illustrative specification, not a configuration for a specific product. When applied, bind it to specific inventories, schemas, load models, and delivery mechanisms.

## 13. Evaluating quality without misreading metrics

### 13.1. Separating engine correctness from detection utility

Engine correctness answers: when data satisfies the rule, is the candidate produced accurately; when it does not, is it miscounted?

Detection utility answers: how well does the candidate locate risky situations, how much unnecessary work does it cause, and what behaviors does it miss?

A legitimate batch hitting the threshold can produce a candidate per spec yet provide low value for attack detection. That is a hypothesis or context-tuning issue, not necessarily a counter bug.

### 13.2. Precision and recall require clear labeled sets

When evaluating over episodes with ground truth:

~~~text
TP: target episode detected
FP: non-target episode alerted as target
FN: target episode missed
TN: non-target episode not alerted

precision = TP / (TP + FP)
recall    = TP / (TP + FN)
~~~

Keep units consistent—episode, case, or chosen unit—without mixing event counts with incident counts.

If the denominator is zero, report undefined or insufficient data per measurement rules; never default to 100%.

The proportion of alerts concluded not to be incidents is not itself the false-positive rate. FPR uses FP + TN as its denominator in an appropriately labeled set; this denominator is often incomplete in live operations.

### 13.3. Do not measure recall solely from existing alerts

Investigated alert lists do not reveal all missed behaviors. Labeled verification sets, simulated cases, or other evaluation sources are required.

Production numbers can also skew because only a subset of alerts gets investigated. Undetermined cases should not automatically be labeled false positives.

Results must include data scope, time period, rule version, measurement unit, and unknowns.

### 13.4. Measure timing by milestone

Separate source latency, candidate processing time, destination delivery, human acknowledgment, and analysis time.

If the commitment is a hard maximum, averages or p95 are insufficient to prove all cases pass. Examine violations, overly late events, and unobservable intervals.

A fast detector on late inputs may still miss response goals. Conversely, a rapidly delivered alert without an owner is not yet a useful handling capability.

## 14. Risk-based verification design

### 14.1. Dataset and expectations prior to execution

Use synthetic events or authorized test environments. Each case needs inputs, group, timing, source labels, rule version, and expected outcomes.

Define the test oracle from the specification rather than copying the engine's own query and using it as the answer key.

Do not make unauthorized calls against real data to generate samples. When verifying emitters, use synthetic tenants and resources within permitted scope.

### 14.2. Basic test matrix

| Case | Data or condition | Expectation |
|---|---|---|
| Meets both thresholds | 20 decisions, 10 references in same group within window | Properly scoped candidate |
| Below decision count | 19 decisions and sufficient references | Does not match sample rule |
| Below diversity count | 20 decisions but 9 references | Does not match sample rule |
| Duplicates inflate count | 19 decisions and one redelivery | Does not become 20 |
| Same name, different issuer | Each issuer below threshold individually | Not wrongly summed |
| Different tenant | Each tenant below threshold individually | No alert from cross-tenant summing |
| Different action group | Two separate groups each below threshold | Not mixed outside defined mapping |
| Exact left boundary | One event at exact t - 60 seconds | That event is excluded |
| Across calendar minute | Qualifying sequence within 60 seconds crossing a minute boundary | Still matches |
| Policy evaluation error | UNAVAILABLE or INVALID event | Does not increment DENY; tracked on separate signal |
| Unknown principal | No trusted actor | Not dumped into shared UNKNOWN principal |
| Legitimate batch matches pattern | Legitimate batch hits 20 and 10 | Candidate per spec; noise evaluated against goals |

Positive threshold cases must have valid sources and fields. Do not use schema-invalid events in a positive case and conclude the engine missed behavior.

### 14.3. Timing, late arrival, and windows

Generate events whose event order differs from ingestion order. Late events within bounds must update windows accurately.

Test future timestamps, missing timestamps, and out-of-bounds lateness. Outcomes must follow quality or backfill policies, not overwrite with current time to be counted.

Measure T_ready from ingestion, T_candidate from durable write, and ACK from the destination. When pausing the engine, wait time must still appear in measurements.

Test sliding windows with near-boundary sequences. Do not use events fitting neatly inside one calendar minute, as that misses fixed-bucket bugs.

### 14.4. Cooldown, suppression, and versioning

Continue a sequence after the first alert is created. Confirm the same episode updates, evidence is retained, and alerts are not resent for every event.

Trigger matches near the end of cooldown to prove new events do not extend its duration. Verify escalation conditions are not masked by repeat-notification suppression.

Test wrong-scope, expired, and revoked suppressions. Raw events and match metrics must not disappear.

Change rule versions and action mappings as planned. Results must trace to the active version; never use a new rule to rewrite explanations of old alerts.

### 14.5. Restarts, replays, and load

Restart mid-sequence, after candidate creation, and after sending before recording ACK.

Reconcile state, offsets, alert IDs, and destination cases. Neither lose pre-restart data nor duplicate cases due to lost delivery ledgers.

Historical replay needs labels and separate delivery rules to avoid blasting old alerts as current incidents.

Load test per selected profile, including many groups and many references. If state capacity is exceeded, observe degradation and unmet guarantees rather than a false green dashboard.

### 14.6. Data, routing, and responses

Test callers spoofing tenant, principal, event ID, and reason. Those values must not overwrite authoritative fields.

Inject synthetic secrets or control strings into fields likely to enter notifications. Inspect candidates, notifications, error paths, and exports against data limits.

Test unauthorized recipients opening evidence. Alert IDs or links must not grant access.

Simulate missing destination ACKs, missing human acks, and primary channel outages. Statuses, retries, and escalations must work accurately without marking handled falsely.

If automated responses exist, separately test authorization, scope, idempotency, and false-alert impact. A detector pattern match does not substitute for these conditions.

## 15. Operations and specification fixes

Monitor source completeness, field quality, overly late events, per-stage latency, candidate counts, sent alerts, suppressions, unacknowledged cases, and investigation outcomes.

Decreasing alert counts may mean less activity, better tuning, lost sources, or disabled rules. Do not conclude from one number.

Changes require owners and audits. People authorized to investigate do not automatically hold authority to change system-wide thresholds or suppressions.

| Insufficient phrasing | Risk | Clarification |
|---|---|---|
| Report an attack on 403 | Wrong root cause and noise | Use semantic DENY events, sources, and context |
| 20 errors in one minute | Unclear unit, group, and window | Logical decisions, grouping key, and sliding boundaries |
| Same IP means same user | False correlation | Trusted identity; IP only as appropriate context |
| Duplicate logs count as new tries | False thresholds | Deduplicate by authoritative ID |
| Merge unknown actors together | One giant synthetic group | Separate data quality path |
| Events arriving today happened today | Misreports replays or backlogs | Separate event-time, receive-time, and backfill mode |
| Creating an alert is enough | Nobody receives or handles it | Destination ACK, owner, human ack, and escalation |
| Every match resets cooldown | Infinite silence | Tie cooldown timestamp to notification, not every event |
| Turn off alerts for internal bots | Misses compromised credentials | Scoped, owned, time-limited exceptions |
| High precision means zero misses | Confuses precision and recall | Labeled sets, consistent units, and separate metrics |
| No alerts means system is safe | May miss lost sources or missing scope | Monitor health and blind spots |
| Alerts authorize account locking | False alerts cause disruption | Independent response policy and authorization |

An authorization failure alert specification must connect risk hypotheses, trusted data, window logic, delivery lifecycles, and accountable handlers. Only when milestones and boundaries are explicit can a system prove alerts are both accurately generated and capable of driving appropriate action.
