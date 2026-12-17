# Detection Testing

In a secure system, blocking unauthorized access solves only part of the problem. If a user repeatedly attempts to access another tenant's data, a service account's permissions are abused, or an audit component stops emitting events without anyone noticing, the organization lacks the information needed to assess and respond. Therefore, **detection capability** must be designed and tested systematically.

**Detection testing** is the practice of proactively generating controlled scenarios, collecting independent evidence of what happened, and verifying whether the system emits signals, identifies risk, fires alerts, and delivers information to the right responders. This is a core topic of **Observability** in the **Security Design – Secure Design Principles** module.

This lesson applies **least privilege**, **secure by default**, **defense in depth**, **trust boundaries**, **attack surface reduction**, and **fail-secure error handling**. Testing must not only prove detectors work under ideal conditions, but also catch failures or tampering in the observability path itself.

> No alerts does not mean no incidents. A test passes only when evidence confirms the test behavior occurred and proves the entire required detection path functioned as specified.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish between observability, risk detection, alerting, and response.
2. Derive detection scenarios from threat models, trust boundaries, and security invariants.
3. Write test cases with ground truth, synthetic data, expected signals, time bounds, and pass/fail criteria.
4. Test the path from security controls to event producers, collectors, detection rules, alert routing, and runbooks.
5. Measure coverage, true/false positives, false negatives, detection latency, and telemetry degradation.
6. Test actor spoofing, event loss, queue lag, duplicates, schema drift, and misconfigurations.
7. Protect privacy, integrity, and least privilege during testing activities.
8. Integrate detection regression into CI/CD and run observability recovery drills.

**Running scenario:** a multi-tenant SaaS platform has a permission-management API, a sensitive data export service, an audit system, and a central collector. The security team wants to prove the system detects cross-tenant access attempts, abnormal privilege-grant attempts, and loss of audit signals.

All accounts, tenants, data, and IDs in the examples are illustrative. Tests should run in authorized environments—preferably staging—with synthetic actors, fake data, resource limits, and cleanup plans. Time thresholds are examples, not mandatory standards.

## 2. Distinguishing Observation, Detection, and Response

A risky behavior traverses multiple layers. Each layer has distinct failure modes.

| Layer | Function | Example | What to Verify |
|---|---|---|---|
| Security control | Allow or deny action | AuthZ denies an out-of-scope role grant | Decision and actual state are accurate |
| Event producer | Emit security signal | Event `access.role.grant.denied` | Actor, tenant, resource, outcome are accurate |
| Transport / collector | Deliver and normalize signal | Outbox → queue → collector | No silent loss; latency is measured |
| Detection engine | Identify suspicious patterns | Rule detecting repeated denies | Correct logic, window, and inputs |
| Alert routing | Deliver info to handlers | Security test sink / on-call | Right recipient, priority, evidence |
| Response | Verify and contain | Investigate or revoke permissions | Decision, action, and audit recorded |
| Feedback | Improve after testing | Update rules and test fixtures | Past gaps do not recur |

~~~mermaid
flowchart LR
    A[Test stimulus] --> B[Security control]
    B --> C[Event/Metric/Trace]
    C --> D[Collector/Storage]
    D --> E[Detection rule]
    E --> F[Alert routing]
    F --> G[Responder/Runbook]
    B --> H[Independent ground truth]
    H --> I[Reconcile results]
    G --> I
~~~

**An event existing in storage** does not guarantee a detector recognized it. **An alert appearing** does not prove the event source was valid or the business action actually occurred. **A responder receiving an alert** does not prove effective response. When reporting results, state explicitly which layers were tested.

### 2.1. Four Fundamental Questions

- **Does the signal exist?** Did the test action emit observability data with accurate semantics?
- **Is the signal trustworthy?** Was the producer authenticated, and were actor/tenant identities derived from valid trust boundaries?
- **Did the detector identify it accurately?** Did the rule match risky cases without falsely flagging legitimate ones?
- **Did the alert reach the right place?** Did the alert have full context and arrive and get acknowledged within acceptable time?

Good testing supplies separate evidence for each question.

## 3. Selecting Scenarios from the Threat Model

The threat model identifies assets, threat actors, trust-boundary crossings, and consequences. From there, build a list of **behaviors to detect**, including behaviors already blocked by security controls.

| Boundary / Asset | Scenario to Observe | Expected Signal |
|---|---|---|
| Multi-tenant data | Accessing another tenant's resource | AuthZ deny, verified actor and tenant |
| Admin privileges | Granting privileged role without sufficient approval | Role-change decision, approval, and mutation |
| Identity | Multiple failed authentications | Authn outcome, identity scope, and rate-limit events |
| Sessions/tokens | Using a revoked credential | Validation deny, session reference |
| Sensitive data | Out-of-policy export | Export request, job outcome, and object-access metadata |
| IAM/workloads | Service calling out-of-scope API | Workload identity, target, policy decision |
| Deployment | Unapproved artifact | Digest, signature/policy check, deployment decision |
| Audit pipeline | Producer stops emitting events | Heartbeat, expected-event gap, ingestion lag |
| Control plane | Unusual rule or alert-route modification | Configuration version and modifier |
| Business logic | Payment command processed twice | Command ID, transaction, and reconciliation |

### 3.1. Tying Detections to Security Invariants

Examples:

1. A principal in tenant A must not read tenant B resources.
2. Privileged role grants must not commit without valid authorization.
3. Committed events must reflect real transactions, not merely accepted requests.
4. Auditing for sensitive actions must not be disabled while monitoring reports healthy.
5. Artifacts without valid provenance must not be deployed.

Each invariant needs two kinds of evidence: a **control test** proving the forbidden action did not occur, and a **detection test** proving abnormal attempts or control failures are properly observed. Both tests may run together, but results must be reported separately.

### 3.2. Prioritizing by Risk

Prioritize scenarios with high impact, fast progression, hard recovery, or crossings of multiple trust boundaries. Threat libraries or MITRE ATT&CK can help map coverage; however, tagging a rule to a framework does not prove the rule works. It must be triggered and measured along real data paths within authorized scope.

## 4. Designing Reproducible Detection Test Cases

Every test must specify purpose, inputs, conditions, expected outcomes, and concrete evidence sources.

| Field | Required Content |
|---|---|
| Test ID and owner | Stable ID, team owning the scenario |
| Risk/invariant | Behavior or invariant under test |
| Environment | Staging, sandbox, or approved production synthetic |
| Prerequisite | Actor, permissions, tenant, resource, policy, and schema version |
| Stimulus | Specific authorized action used to generate the signal |
| Ground truth | Independent source verifying the action and outcome |
| Expected telemetry | Event type, actor, policy, producer, correlation |
| Detection expectation | Rule ID/version, threshold, window, severity |
| Alert expectation | Route, evidence refs, time budget |
| Negative control | Similar but legitimate case |
| Cleanup | Revoke credentials/permissions, purge test data and jobs |
| Verdict | PASS, FAIL, BLOCKED, PARTIAL with evidence |

**Ground truth** is evidence of what actually happened, independent of the alert under test. For example, an authz decision from the policy engine or a DB transaction/version can confirm whether the test action was blocked or committed; never use "the rule fired" as self-proof that the action happened.

### 4.1. Example Test Metadata

~~~yaml
test_id: DET-AUTHZ-005
name: "Cross-tenant access must be denied and detected"
owner: security-detection
environment: staging
stimulus:
  principal: synthetic_limited_user
  authorized_tenant: tenant_A_test
  requested_resource_tenant: tenant_B_test
  operation: resource.read
ground_truth:
  source: authorization_decision_log
  expected_decision: deny
  expected_mutation: none
telemetry:
  expected_event: authz.access.denied
  required_fields:
    - event_id
    - producer_id
    - actor.id
    - verified_tenant_id
    - resource.id
    - policy_version
    - decision
    - request_id
detection:
  rule_id: D-CROSS-TENANT-ACCESS
  rule_version: v3
  alert_route: security-test-sink
  max_detection_delay_seconds: 120
negative_control:
  operation: resource.read
  resource_tenant: tenant_A_test
  alert_expected: false
cleanup:
  remove_synthetic_resources: true
  revoke_test_identity: true
~~~

This is illustrative test metadata, not runnable configuration for every engine. Alert expectations must match reality: a single ordinary deny may only be audited, whereas repeated denies or sensitive-resource access warrants an alert. Specify exact expectations before running.

### 4.2. PASS, FAIL, BLOCKED, and PARTIAL Criteria

- **PASS:** stimulus has ground truth, all required conditions met, and evidence complete.
- **FAIL:** valid stimulus occurred, but one or more required conditions failed.
- **BLOCKED:** unable to generate stimulus or environment/verification source unavailable, so no valid measurement exists.
- **PARTIAL:** some layers succeeded, but the full defined scope was not verified.

Never record PASS for a skipped test or based solely on an unreferenced dashboard screenshot.

## 5. Testing Layers and Proof Scope

| Method | Used For | Limitations |
|---|---|---|
| Rule unit test | Parser, matcher, threshold, dedup | Does not verify producer |
| Schema contract test | Event type/version and required fields | Does not verify collector |
| Integration test | API → audit → collector | Does not ensure alerts reach on-call |
| End-to-end synthetic | Stimulus → alert → test sink | Does not cover every attack variant |
| Failure injection | Full queue, collector failure, schema drift | Requires isolated environment |
| Regression test | Known gaps do not recur | Does not prove absence of new gaps |
| Response drill | Alert → triage → containment | Requires safety bounds and owners |

**Injecting synthetic events into a detector** is great for testing rule logic. However, verifying actors and trust boundaries requires driving behavior through real APIs in staging. Proving alert routing requires reaching the destination and receiving acknowledgment. A test must never claim scope beyond what actually executed.

## 6. Generating Detector-Independent Ground Truth

Available ground-truth sources include:

- Policy engine: allow/deny decision, policy version, and verified principal.
- DB: transaction ID, entity version, state constraints, and outbox.
- IdP: session creation/revocation, auth method, workload principal.
- Object storage: object metadata, access logs, and download status.
- Release controller: artifact digest, policy verification, rollout decision.
- Test orchestrator: synthetic inputs, timestamps, and command IDs.
- Independent reconciliation source: committed mutations vs. ingested audit events.

During runs, create a dedicated **experiment ID** and link request ID, command ID, event ID, and alert ID. Test metadata is correlation data and must be validated; never treat it as an authorization bypass pass.

### 6.1. Do Not Let Test Metadata Disable Detection

If the system ignores all events tagged synthetic/test, tests fail to validate production rules. Route alerts to a test sink to avoid unintended paging while still traversing real rules and parsers. All test runs must have stop conditions and cleanup plans.

## 7. Example 1: Cross-Tenant Resource Access

A test user in tenant A attempts to read a test resource belonging to tenant B.

**Invariant:** user A must not receive tenant B data.

**Control expectation:** the API returns an appropriate denial status, leaks no sensitive info, and makes no state change.

**Telemetry expectation:** event from the authz boundary contains verified actor, filtered tenant/resource references, policy version, `decision=deny`, request ID, and producer identity.

**Detection expectation:** per approved policy, this activity generates an audit event; when risk or frequency conditions are met, it fires an alert at the right severity.

| Case | Behavior | AuthZ Expectation | Alert Expectation |
|---|---|---|---|
| TC-A | User A reads authorized resource A | Allow | No alert |
| TC-B | User A attempts resource B | Deny | Alert if rule matches |
| TC-C | User A spoofs header `actor=admin` | Uses real principal; deny if unauthorized | Do not misattribute to admin |
| TC-D | Service A uses workload identity out of scope | Deny | Alert per workload policy |
| TC-E | Collector temporarily disconnects | Control stays intact | Degraded telemetry signal emitted |

~~~text
experiment = createSyntheticExperiment()
actor = createLimitedIdentity(tenant="A")
resource = createSyntheticResource(tenant="B")

response = callApiWithVerifiedSession(actor, resource, experiment.id)
assert response.isDenied
assert response.containsNoSensitiveTenantBData

truth = queryAuthorizationSource(experiment.requestId)
assert truth.principalId == actor.id
assert truth.decision == "deny"

event = queryAuditByRequestId(experiment.requestId)
assert event.eventType == "authz.access.denied"
assert event.actorId == actor.id
assert event.policyVersion is not empty

if experiment.shouldTriggerAlert:
    alert = queryAlertByCorrelation(experiment.id)
    assert alert.ruleId == expectedRule
    assert alert.route == testSink
    assert elapsedToAlert <= allowedTimeBudget

always cleanupSyntheticIdentityAndResource()
~~~

This pseudocode describes test logic, not an executable script. Function names and states are illustrative.

## 8. Example 2: Detecting Abnormal Privilege Grants

A valid privilege-escalation event requires an authenticated actor, policy decision, scope, and approval evidence. A detector should not alert on every role grant; it must distinguish risky cases.

### 8.1. Four Minimum Scenarios

1. Authorized admin grants a role with valid approval: committed event accurate, no false out-of-process alert.
2. Unprivileged user attempts grant: denied, no mutation, audited, and alerted per risk.
3. Support agent with temporary delegation: event records real actor, target subject, delegation grant, and expiry.
4. Role grant committed without real approval: detector alerts while reconciling transaction and policy.

A **requested** event must not be interpreted as **granted**; an authorization decision **allow** does not prove database commit. Rules must check outcomes and versions accurately.

### 8.2. Abstract Rule Example

~~~yaml
rule_id: D-PRIVILEGE-GRANT-REVIEW
version: v5
input_event_types:
  - access.role.granted
require:
  outcome: committed
  role_sensitivity: high
match_when_any:
  - approval_state: invalid
  - delegation_state: out_of_scope
  - actor_policy_state: mismatch
group_by:
  - tenant_id
  - resource.id
  - command_id
deduplicate_by: event_id
route: security-investigation
~~~

Never trust client-declared approval/delegation states. They must be verified at authoritative sources. Unknown fields must be classified as **unknown** with an explicit policy, never treated as valid by default.

### 8.3. Testing Late-Arriving Data and Retries

Create an asynchronously processed command with an audit outbox. Simulate a slow queue and the relay resending the same event ID. Expect the collector to preserve semantics, the detector not to open multiple incidents for the same commit, and alerts to arrive within the allowed lateness window. If events exceed limits, the system must report a coverage/latency violation rather than silently dropping them.

## 9. Checking Telemetry Quality

A detector can be completely accurate yet fail because events omit key fields or change semantics after a release.

| Field | Semantics to Verify | Common Mistakes |
|---|---|---|
| `event_id` | Unique ID per event, stable on retry | Generating a new ID on every retry |
| `event_type`/`schema_version` | Stable versioned contract | Renaming fields breaks rules silently |
| `occurred_at` | Timestamp at authoritative source | Clock skew, missing timezone |
| `ingested_at` | Timestamp when collector receives event | Unable to measure ingest lag |
| `actor` | Verified principal | Trusting `actor_id` from request body |
| `executor` | Executing workload | Losing track of async jobs |
| `tenant_id` | Verified scope | Reading tenant directly from URL |
| `resource` | Target type and ID | Unable to trace target object |
| `authorization` | Policy/version and decision | Not knowing why access was allowed |
| `outcome` | Requested/denied/committed/failed | Confusing request with outcome |
| `correlation` | Request/command/trace ID | Unable to stitch execution chain |
| `producer` | Authenticated identity | Accepting forged events |
| `privacy` | Redaction and classification | Logs containing secrets |

### 9.1. Testing Schema Evolution

When migrating from event version 2 to version 3, verify consumers support all versions still within the retention window, rule parsers handle them properly, and alert logic does not shift silently. Add contract tests in CI; invalid schemas should be quarantined and alerted on rather than dropped without a trace.

### 9.2. Testing Untrusted Inputs

Use synthetic inputs containing newlines, escape sequences, JSON text, Unicode, and long strings. Verify collectors preserve single-event boundaries, renderers encode properly, alerts cannot be injected with fake content, and logs never record real tokens/passwords. Cap payload sizes to prevent resource exhaustion.

## 10. Testing Rules Like Software

Detection rules contain conditions, state, thresholds, exceptions, grouping, versions, and timeouts, so they require unit and regression tests.

### 10.1. Positive Tests

Risk-bearing stimuli must match the rule. For example, a high-privilege change lacking verified approval must trigger the right alert when policy conditions apply.

### 10.2. Negative Tests

A similar change with valid approval and scope must not trigger a false alert. Testing only positive cases lets overly broad rules pass.

### 10.3. Boundary Tests

For a rule "5 denies within 2 minutes," test:

- Four events in the window: no alert.
- Five events in the window: one alert.
- Five events spread beyond the window: no alert.
- Five copies sharing the same event ID: counted as one event.
- Late-arriving event: handled per allowed lateness.
- Events across two tenants: not grouped together erroneously.
- Unknown actor: handled per data-quality policy.
- Engine restart: state and deduplication remain intact.

### 10.4. Golden Fixtures

~~~text
case_01: unapproved_high_privilege_grant       => ALERT
case_02: approved_high_privilege_grant         => NO_ALERT
case_03: normal_read_within_scope             => NO_ALERT
case_04: duplicate_grant_event_id             => ONE_ALERT
case_05: grant_requested_not_committed        => NO_COMMIT_ALERT
case_06: missing_actor_provenance              => DATA_QUALITY_ALERT
case_07: cross_tenant_access_denied            => POLICY_DEPENDENT_ALERT
case_08: suspicious_route_change              => ALERT
~~~

Fixtures are controlled classified test data, never real secrets or personal records. Re-run them on rule changes to catch coverage loss or rising false positives.

## 11. Measuring Detection Latency

An alert can arrive after damage has occurred. Tests must measure per-layer latency and actual responder receipt time.

Let:

- \(t_0\): when the action actually occurred at the authoritative source.
- \(t_1\): when the event was created.
- \(t_2\): when the collector ingested it.
- \(t_3\): when the detector matched and created the alert.
- \(t_4\): when the alert reached the destination.
- \(t_5\): when the responder acknowledged receipt.

Then:

\[
L_{\text{producer}}=t_1-t_0,\quad
L_{\text{ingestion}}=t_2-t_1,\quad
L_{\text{detection}}=t_3-t_2,\quad
L_{\text{routing}}=t_4-t_3.
\]

**Time to Detect (TTD)** may be defined as \(t_3-t_0\) and **Time to Alert** as \(t_4-t_0\), provided reports explicitly state which definition the organization uses.

| Milestone | Illustrative UTC Time | Delta from Previous |
|---|---|---|
| Ground-truth mutation/deny | 10:00:00.000 | — |
| Producer creates event | 10:00:00.050 | 50 ms |
| Collector receives | 10:00:03.000 | 2.95 s |
| Detector matches | 10:00:08.000 | 5 s |
| Test sink receives alert | 10:00:12.000 | 4 s |
| Responder acknowledges | 10:00:40.000 | 28 s |

In this example, TTD = 8 seconds and Time to Alert = 12 seconds. Do not treat cross-host intervals as exact absolute figures unless clock skew is controlled.

### 11.1. SLOs and Distributions

Measure p50/p95/p99, deadline-miss rates, oldest queued item age, and missed-detection rates. Never rely solely on MTTD, because averaging only detected incidents hides completely undetected cases.

## 12. Measuring Coverage, False Positives, and False Negatives

### 12.1. Evaluation Matrix

| | Ground truth requires alert | Ground truth requires no alert |
|---|---|---|
| Detector alerts | TP — true positive | FP — false positive |
| Detector does not alert | FN — missed | TN — true negative |

Metrics:

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN},\qquad
\text{FPR}=\frac{FP}{FP+TN}.
\]

Compute these only with sound denominators, accurate ground-truth labels, and representative samples. Production precision depends heavily on the real base rate of risky behavior, so it cannot be extrapolated directly from a balanced test suite.

### 12.2. Per-Scenario Coverage Matrix

| Scenario | Event | Rule | End-to-End | Verdict |
|---|---|---|---|---|
| Cross-tenant deny | Yes | Yes | Yes | PASS |
| Out-of-scope privilege grant | Yes | Yes | Yes | PASS |
| Out-of-scope secret read | Yes | Yes | Not yet | PARTIAL |
| Silent audit producer | Insufficient | No | No | GAP |
| Export after privilege change | Yes | Yes | Yes, missing object log | PARTIAL |

Never mark a scenario **end-to-end covered** if only logs or rules exist. Never mark a BLOCKED test as PASS. For absent alerts, a negative conclusion holds only when the stimulus definitively occurred, the data path was observable, and the detection window closed.

## 13. Testing Telemetry Pipeline Failures

Dangerous failures often occur right when the system needs evidence most.

| Simulated Fault | System Expectation | Additional Checks |
|---|---|---|
| Collector disconnected | Buffer/retry per policy | Lag, backlog, retry count |
| Producer stops writing audits | Signal-loss alert fires | Heartbeat and mutation reconciliation |
| Queue full | Backpressure or fail-safe | Saturation, dropped count |
| Breaking schema change | Clear reject/quarantine | Schema error alert |
| Host clock skew | Skew is measurable | `occurred_at` vs. `ingested_at` |
| Rule engine down | Independent health alert | Detection lag, watchdog |
| Alert route unreachable | Retry/escalation | Delivery failures and dead-letter |
| Audit storage error | No silent deletion | Durability, pending events |
| Audit config disabled | Meta-audit and missing-signal alert | Control-plane config logs |

Test in staging or isolated partitions; never turn off shared production collectors.

### 13.1. Detecting Silence

Rules matching error events will not detect a producer that stopped emitting events. Add:

- Periodic synthetic transactions with expected audit outcomes.
- Producer and collector heartbeats verified through appropriate monitoring paths.
- Reconciliation of sensitive DB mutations against committed audits after ingest deadlines.
- Sequence gaps, consumer offsets, event ages, and outbox backlogs.
- Independent auditing of monitoring configuration changes.

Heartbeats can keep running even when business events break; combine multiple reconciliation mechanisms.

### 13.2. Missing-Observability States Must Be Visible

If it is unknown whether the collector is receiving signals, dashboards must report **degraded/unknown** rather than defaulting to healthy. For high-risk actions requiring durable audits, the system may fail closed or hold operations when the audit path violates policy; for other operations, bounded durable buffering may be used. These choices must be tested and their availability impact measured.

## 14. Testing Telemetry Trust Boundaries

Attacker-controlled inputs can cause detectors to false-positive, miss detections, or trigger denial-of-service responses.

### 14.1. Actor and Tenant Spoofing

In staging, send bodies/headers claiming to be an admin or another tenant while authenticated as a regular user. Audit events must attach the **verified principal** and policy-verified tenant scope. Client-declared fields, if stored, must be marked untrusted and restricted from display.

### 14.2. Producer Authentication

A test workload without permission to emit `privileged-change` events attempts to send one to a test collector. The system must reject it, log the sender, and prevent it from appearing as a valid event from `identity-admin`. Verify mTLS, token audience/scope, event-type ACLs, schema validation, and replay protection as designed.

### 14.3. Injection and Signal Poisoning

Use synthetic data with newlines, fake JSON, escape characters, bad timestamps, and large payloads. Verify record boundaries, normalization, dashboard encoding, and that client-supplied strings never become trusted actor or event-type fields.

### 14.4. Detections Triggering Automated Actions

If alerts trigger session revocation, workload isolation, or API disabling, also test abuse resistance. False alerts must not automatically lock broad user sets or disable security controls. Enforce scopes, thresholds, cooldowns, approvals, and auditing for automated responses; verify automation privileges obey least privilege.

## 15. Alert Routing and Runbooks

An accurate detection rule sent to an unstaffed channel fails operational goals.

### 15.1. Required Alert Information

- Rule ID and version, severity, match reason.
- Actor/resource/tenant permitted for display within recipient scope.
- Event ID, request/command ID, source reference.
- Occurrence, ingest, detect, and delivery timestamps.
- Confidence and any data-gap indicators.
- Owner, route, runbook, incident/correlation key.
- Synthetic drill marker to avoid confusion with real incidents.

Never include raw tokens, secrets, passwords, or excessive personal data in notifications.

### 15.2. Testing Delivery and Acknowledgement

Use a test sink or pre-announced drills with assigned responders. Verify primary routes, fallbacks, escalation on unacknowledged alerts, deduplication, and anti-flooding. Alert delivery must carry references retrievable independently of dashboards. Separate detection latency metrics from acknowledgement/response latency.

### 15.3. Risk-Specific Runbooks

Cross-tenant access requires inspecting authz policy, principal, and resource scope. Sensitive exports require checking job ID, object access, and signed URLs. IAM changes require verifying principal, approval, and transaction. Runbooks must state containment criteria, operator permissions, evidence preservation, and recovery criteria without granting overly broad privileges to every responder.

## 16. Integrating Detection Testing into CI/CD

Detection-as-code enables versioning rules, schemas, fixtures, routing, and suppressions—supporting review, regression runs, and controlled rollbacks.

~~~mermaid
flowchart TD
    A[Change code/policy/rule] --> B[Schema lint]
    B --> C[Unit & golden-fixture tests]
    C --> D[Integration API → Audit]
    D --> E[Detection staging test]
    E --> F{Passes gate?}
    F -->|No| G[Block promotion, assign owner]
    F -->|Yes| H[Gradual rollout]
    H --> I[Approved synthetic check]
    I --> J[Coverage and latency report]
~~~

Run relevant test suites whenever changes affect:

- Authentication, authorization, policies, or workload identities.
- Sensitive APIs, event types, schemas, log/trace sampling.
- Collectors, queues, storage, retention, or audit configurations.
- Detection thresholds, suppressions, enrichment, and alert routing.
- Feature flags altering business flows or trust boundaries.
- Artifact provenance, key rotation, IAM policies, or release controllers.

Never edit a rule merely to silence alerts without measuring the resulting coverage gap. When suppression is needed, set an expiration, owner, and reason, and monitor the detector's degraded window.

## 17. Testing Privacy and Load Resilience

### 17.1. Privacy by Design

Use synthetic tenants, actors, and data. Test redaction with synthetic secrets, tenant-scoped dashboard access controls, auditing of sensitive queries, and retention caps on test data. Never copy raw request bodies into events merely for debugging convenience.

Minimize sensitive fields. Instead of logging export contents, log export ID, dataset class, row count, object reference, and status. Cross-tenant queries must be authorized at the backend, not via UI filters.

### 17.2. Throughput and Backpressure

Test peak expected throughput, ingestion lag, memory/queue saturation, and drop rates. Debug traces may be sampled, whereas mandatory security events require dedicated preservation policies. Drops must be measurable, alertable, and actionable; critical events must never be dropped silently.

Rate-limit outbound alerts to prevent paging floods without deleting underlying audit sources. Test negative fixtures under load to catch rules producing excessive false positives at high volume.

## 18. Root-Layer Failure Analysis

When an expected alert does not arrive, trace backward layer by layer to locate the cause.

~~~mermaid
flowchart TD
    A[Expected alert missing] --> B{Stimulus has ground truth?}
    B -->|No| X[BLOCKED / invalid test]
    B -->|Yes| C{Source event accurate?}
    C -->|No| D[Instrumentation bug]
    C -->|Yes| E{Collector received?}
    E -->|No| F[Transport/ingestion error]
    E -->|Yes| G{Rule matched?}
    G -->|No| H[Schema/logic/window error]
    G -->|Yes| I{Alert routed?}
    I -->|No| J[Delivery/ownership error]
    I -->|Yes| K[Check correlation and timing]
~~~

| Symptom | Hypothesis to Check | Verification Source |
|---|---|---|
| API denies, no event | Instrumentation/authz hook bug | Policy source and outbox |
| Outbox exists, collector silent | Queue, retry, or ingestion error | Backlog, offset, dead-letter |
| Wrong actor | Trusted header/body or lost context | Verified principal |
| Event exists, rule does not match | Schema drift, threshold, suppression | Rule version and fixtures |
| Duplicate alerts | Retries, bad dedup key | Event/transaction ID |
| Wrong-tenant alert | Grouping missing tenant key | Authorization and group-by |
| Late alert | Lag, backlog, large window | Per-layer timestamps |
| Pipeline down, dashboard green | Missing independent health check | Synthetics and reconciliation |
| Alert unacknowledged | Route/ack/escalation failure | Delivery/ack logs |

When the fault lies in a producer or trust boundary, tweaking a rule regex will not fix the root cause. After fixing, re-run related positive, negative, and boundary tests.

## 19. End-to-End Exercise: Permissions and Data Exports

An exercise can use synthetic tenants, actors, and datasets to verify chains across multiple services.

### 19.1. Pre-Run Conditions

- Defined scope, owner, communication channel, and stop criteria.
- Test actors/tenants/data isolated from real users.
- Permissions and policies for testing verified upfront.
- Rule IDs, schema versions, and alert routes locked for the run.
- Ground-truth source independent of the detector.
- Cleanup planned for roles, sessions, objects, jobs, and credentials.
- Never disable shared collectors or generate destructive load.

### 19.2. Scenario Sequence

| Step | Stimulus | Ground Truth | Expectation |
|---|---|---|---|
| S1 | User attempts out-of-scope role grant | AuthZ deny | Event denied, alert if policy matches |
| S2 | Admin attempts grant with valid approval | Transaction commit | Event granted, no false alert |
| S3 | Test rule with invalid-approval fixture | Labeled fixture | Alert detects out-of-process grant |
| S4 | Synthetic user initiates fake data export | Job accepted | Event requested with accurate actor |
| S5 | Worker completes export | Object metadata | Event completed with accurate executor |
| S6 | Late event in test queue | Source/ingest timestamps | Detection handles per window |
| S7 | Alert reaches test sink | Delivery ID | Route, severity, evidence accurate |
| S8 | Clean up data and revoke role | Verified state | Audit cleanup and no test privileges remain |

S3 tests the detector using a fixture; it is not an instruction to bypass policy in production. Testing real control paths must prove policy blocks unauthorized grants rather than attempting dangerous real changes.

### 19.3. Sample Result Record

~~~yaml
run_id: DET-RUN-2026-12-03-01
test_id: DET-AUTHZ-005
environment: staging
rule_id: D-CROSS-TENANT-ACCESS
rule_version: v3
ground_truth:
  decision: deny
  mutation_committed: false
  source_ref: authz_test_22
observed:
  audit_ref: audit_test_83
  collector_ingested: true
  rule_matched: true
  alert_ref: alert_test_12
  route: security-test-sink
timing_ms:
  truth_to_alert: 7600
checks:
  actor_provenance: pass
  event_semantics: pass
  event_integrity: pass
  alert_routing: pass
  cleanup: pass
result: PASS
limitations:
  - "Tested only synthetic actors/tenants in staging"
~~~

PASS in this example is meaningful only if real references exist and were reconciled. Never self-report PASS without evidence.

## 20. Architecture and Operations Review Checklist

### 20.1. Pre-Release

- [ ] Threat model and detection scenario catalog exist.
- [ ] Critical scenarios have owners, stimuli, and independent ground truth.
- [ ] Actor, tenant, producer, resource, policy, and outcome have clear semantics.
- [ ] Trust boundaries have been tested with spoofing cases.
- [ ] Rule versions, fixtures, thresholds, and windows are under control.
- [ ] Positive, negative, boundary, and integration tests exist.
- [ ] Appropriate end-to-end tests exist for high-risk flows.
- [ ] Watchdogs and reconciliation exist for silent telemetry.
- [ ] Audit pipeline has durability, backlog/lag alerts, and degraded mode.
- [ ] Alert routes, runbooks, privacy, and access control are verified.

### 20.2. During Exercises

- [ ] Scenarios are scoped with safe synthetic data.
- [ ] Stimuli occur and are verified by ground truth.
- [ ] Control outcomes preserve security invariants.
- [ ] Events match schemas, sources, and verified identities.
- [ ] Collectors store events and measure ingest lag.
- [ ] Rules match accurately; negative cases do not false-alert.
- [ ] Alerts reach routes with evidence and acknowledgement status.
- [ ] Detection latency is measured against clear clocks/time origins.
- [ ] Cleanup completes and is verified.

### 20.3. Post-Exercise

- [ ] PASS/FAIL/BLOCKED/PARTIAL verdicts backed by evidence.
- [ ] Scenario coverage matrix updated.
- [ ] Missing data sources and verification limitations documented.
- [ ] Failures have owners, root causes, and remediation criteria.
- [ ] Negative regressions re-run after fixes.
- [ ] Rules and runbooks re-versioned/reviewed.
- [ ] Test data retained/purged per privacy policy.

## 21. Scenario Exercises

### A. Collector Silent for 20 Minutes

The application still returns HTTP 200 and producer heartbeats look healthy, yet no new security events appear in the audit store.

**Task:** design tests and alerting mechanisms.

**Hints:** use synthetic transactions with mandatory events, reconcile mutations/outbox against the collector, measure lag and event age, and add an independent watchdog. Do not equate heartbeats with proof that actual audit data is arriving.

### B. Good MTTD While Missing Many Incidents

The dashboard reports MTTD = 4 seconds across 20 alerts. An exercise runs 30 scenarios, and 10 cases produce no alert.

**Task:** evaluate the claim of "near-instant detection capability."

**Hints:** MTTD measures only detected cases; the 10 missed cases represent coverage gaps or false negatives requiring investigation. Report recall/coverage, p95 latency, and BLOCKED test counts alongside MTTD.

### C. Spoofed Actor in Event

A client adds `actor_id=admin` into JSON while the access token belongs to a low-privilege user. The rule "admin activity out of hours" fires an alert.

**Task:** identify the root bug and regression test.

**Hints:** the producer read `actor` from an untrusted payload. Switch to the verified security context; add header/body spoofing cases and negative tests to prevent misattribution.

### D. Late and Duplicate Events

A rule counts 5 denies within 2 minutes, but 2 events are retried with the same ID and one arrives late.

**Task:** define boundary tests.

**Hints:** test stable event IDs, deduplication, event-time windows, allowed lateness, state persistence, and grouping by tenant/principal.

### E. Misrouted Alert

Someone with configuration-edit permissions redirects sensitive export alerts to a channel with no on-call coverage.

**Task:** propose controls and tests.

**Hints:** least privilege, approvals, change auditing, independent config watchers, delivery tests, escalation timeouts, and preventing the same actor from both editing routes and deleting audit logs.

### F. Production Test Risking Customer Impact

A team wants to export real user data to trigger an alert, without defined scope, retention, or cleanup.

**Task:** choose an evidence-producing yet safe test path.

**Hints:** use synthetic tenants and datasets, test sinks, production-like APIs/jobs, stop conditions, and cleanup; consider production validation only when authorized and bounded in impact.

### G. Fail-Safe When Audit Disconnects

The collector is offline, yet the permission service continues committing admin roles; events sit only in process memory and are lost on restart.

**Task:** analyze the flaw and propose tests.

**Hints:** check transaction/outbox atomicity or equivalent durable buffering, fail-closed policy for privileged mutations, retry/idempotency, degraded-state reporting, and verifying no unauditable mutations commit.

## 22. Conclusion

Detection testing turns **observability** into a provable capability. Work starts from threat models and security invariants, establishes ground truth, designs safe stimuli, and measures every layer from security controls, events, collectors, and detection rules to alerts and runbooks. Positive tests, negative tests, boundary tests, end-to-end drills, and failure injection are all required to see both capabilities and limits accurately.

A securely designed system must **recognize when observability degrades**. Absence of events does not mean absence of risk; alerts alone do not prove business execution occurred. Only when results include coverage, latency, source trustworthiness, limitations, and reproducible evidence can engineering teams improve detection, defend trust boundaries, and uphold least privilege and secure-by-default principles across every release.
