# Detection Testing: Testing Detection Capability in Security Assurance

## Learning Objectives

After this lesson, learners can:

1. Explain **detection testing** and distinguish tests of detection logic, telemetry quality, pipeline integration, and response effectiveness.
2. Author a verifiable **detection contract**: threat hypothesis, scope, data sources, trigger conditions, exceptions, and acceptance criteria.
3. Build **positive, negative, boundary, adversarial, and regression** test data; evaluate outcomes against expected/actual results rather than gut-feel dashboard checks.
4. Test time windows, event ordering, late-arriving, duplicate, and missing data, schema changes, and pipeline outages.
5. Design controlled end-to-end tests from source behavior or events through alerts, cases, and on-call responder actions.
6. Preserve sufficient evidence for auditors or independent reviewers to assess **claim → control → test → evidence → decision**, while identifying gaps and residual risks.

## 1. What Is Detection Testing?

**Detection testing** is the activity of generating, replaying, or simulating events with predefined expected outputs to verify that a security detection mechanism accurately identifies target behaviors, limits false alerts, and delivers results to the right destination within target timeframes.

A rule marked enabled in a SIEM, EDR, or log analytics platform **does not mean** the rule has been tested or is actively capable of detecting. A rule may have valid syntax yet wrong field names; pass on dummy data while production sources lack logs; fire alerts that never reach on-call staff; or work initially and break silently when a parser updates its schema.

In the **SECURITY_SECURITY_ASSURANCE** module, detection testing generates evidence for continuous security assurance: from risk analysis and security controls to testing, auditing, finding tracking, and remediation verification. Detection testing focuses on **signal detection and handling capability**; it does not by itself prove preventive measures blocked intrusions.

### 1.1. A Claim Requiring Verification

Suppose the security team makes this claim:

> In the production cluster, every unauthorized creation or modification of administrative access permissions is recorded, detected, and turned into an alert with sufficient investigative details within 5 minutes.

At least four elements must be proven:

- **Visibility:** do sources emit events for in-scope operations?
- **Logic:** does the rule distinguish prohibited actions, approved actions, and variant patterns?
- **Delivery:** do results flow through collector, parser, correlation, alert router, and case system?
- **Response readiness:** do alerts reach the right owner with sufficient context and get acknowledged/investigated on time?

Replaying a single JSON file and seeing the rule return true proves only **one piece of logic** on **one sample input**. The end-to-end claim remains unproven.

### 1.2. Distinguishing Related Activities

| Activity | Question Answered | Typical Output |
|---|---|---|
| **Detection testing** | Does the detection hypothesis hold under defined conditions? | Pass/fail per test case, latency, evidence. |
| **Telemetry validation** | Do sources and pipelines deliver complete fields on time? | Coverage, parse/ingest quality, health. |
| **Detection engineering** | Which behaviors to detect, using what signals, logic, and workflows? | Use cases, rules, versions, runbooks, test suites. |
| **Threat hunting** | Are there suspicious signs not yet covered by automated detections? | Investigation hypotheses, findings, detection gaps. |
| **Adversary emulation / purple teaming** | When a threat technique is simulated safely, what do defense/monitoring layers observe? | Execution outcomes, observed telemetry, alerts, and gaps. |
| **Penetration testing** | Which weaknesses can an attacker exploit and what impact occurs within authorized scope? | Exploitation evidence, risks, recommendations. |
| **Incident response exercise** | Do people and response workflows execute properly? | Timelines, decisions, runbook quality. |

These activities complement one another. Detection testing does not require staging real intrusions; many checks use controlled synthetic events or anonymized data replays.

## 2. Layered Testing Model

A detection pipeline can be modeled as:

~~~mermaid
flowchart LR
    T["Behavior / test event"] --> S["Telemetry source"]
    S --> C["Collector + transport"]
    C --> P["Parse + normalize"]
    P --> R["Rule / correlation"]
    R --> A["Alert routing"]
    A --> I["Case + triage"]
    I --> O["Response outcome"]
    S -.-> H["Data health"]
    C -.-> H
    P -.-> H
~~~

Tests can target one layer, multiple layers, or the full chain:

| Test Layer | Input | What It Proves | What It Does Not Prove |
|---|---|---|---|
| **T1 — Rule unit test** | Normalized event fixtures. | Rule conditions, filters, joins, grouping, thresholds, suppressions, and outputs in test harness. | Real source behavior, parsers, collectors, routing. |
| **T2 — Parser/schema contract test** | Raw events from specific source versions. | Mapping into normalized fields, timestamps, and required values. | Whether rules fire alerts or end-to-end latency. |
| **T3 — Pipeline integration test** | Raw events injected into an authorized ingress/bus. | Transport, ingest, parsing, correlation, accurate alert creation. | Whether real sources emit events for live behavior; responder action. |
| **T4 — Source-to-alert test** | Safe action executed on a test system. | Real source emits telemetry; alert reaches target within SLA. | Whether responders understand and follow process. |
| **T5 — End-to-end response test** | Announced, authorized exercise scenario. | Alerting, routing, acknowledgment, triage, escalation, action controls. | Coverage of all possible attack techniques. |
| **T6 — Resilience/health test** | Controlled schema shifts, simulated source drops, delayed/duplicate events, parser errors. | Capability to detect outages and recovery behavior. | Absence of blind spots outside tested scope. |

**Principle:** conclusions must match the tested layer. A passing T1 test must never be reported as a T5 result.

### 2.1. When to Choose Which Layer?

- When **writing/editing rules**, start with T1 and T2 for fast, deterministic, low-cost defect discovery.
- When **changing collectors, parsers, indexes, or correlation engines**, prioritize T2/T3 plus late and malformed input tests.
- When **enabling new sources or environments**, require T4 to catch cases where rules are valid yet live events never generate.
- When **committing to detection/response SLAs**, require T4/T5 with full timestamp measurement.
- When **running continuous assurance programs**, require T6, synthetic canaries, regressions, and monitored source inventories.

## 3. Write the Detection Contract Before Writing Tests

A solid test begins with observable acceptance criteria, not an isolated query.

### 3.1. Detection Contract Structure

| Component | Content to Define |
|---|---|
| **ID, version, owner** | Stable identifier; owner of rule and test suite. |
| **Threat hypothesis** | Risky behavior, assumed actor, protected asset, impact. |
| **Scope** | Cloud accounts, clusters, namespaces, tenants, assets, environments. |
| **Required telemetry** | Log sources, event types, mandatory fields, schema/parser versions. |
| **Logic** | Predicates, thresholds, time windows, grouping keys, joins, allowlists. |
| **Output contract** | Alert type, severity, actor, target, timestamp, correlation ID, raw evidence link. |
| **Time contract** | `event_time` vs. `ingest_time`; window calculation; allowed lateness duration. |
| **Exception/suppression** | Permitted conditions, approver, validity, and expiration. |
| **Response contract** | Destination channel, owner, runbook, SLA milestones. |
| **Pass/fail** | Mandatory test suite, expected outcomes, max latency, data criteria. |
| **Limitations** | Uncovered techniques, intentional blind spots, source limits. |

### 3.2. Illustrative YAML Contract Template

~~~yaml
id: DET-K8S-RBAC-007
version: "1.0.0"
title: "Alert on unapproved cluster-admin privilege assignment"
owner: "security-detection-team"
scope:
  environment: production
  clusters: ["cluster-prod-a"]
threat:
  hypothesis: "Actor escalates cluster access privileges against policy"
data:
  source: "kubernetes-api-audit"
  schema_version: "v1"
  required_fields:
    - event_time
    - cluster
    - actor.id
    - action
    - target.kind
    - target.name
    - response.status
rule:
  actions: ["rbac.binding.create", "rbac.binding.update"]
  required_effective_privilege: "cluster-admin-equivalent"
  allowlist_policy: "approved-change-v3"
  dedupe_window_seconds: 300
alert:
  severity: high
  required_fields:
    - actor_id
    - cluster
    - target
    - evidence_reference
  max_delivery_seconds: 300
test:
  required_cases: ["P01", "P02", "N01", "N02", "B01", "I01"]
  max_delivery_seconds: 300
exceptions:
  approval_required: true
  expiration_required: true
~~~

This is an **educational descriptive format**, not a standard schema for any specific SIEM; keys like `required_effective_privilege` demand real privilege-resolution logic in implementation. "cluster-admin-equivalent" must have a verifiable definition, as arbitrary role names cannot establish effective privileges.

## 4. Designing Test Data and Expected Outcomes

### 4.1. Anatomy of a Test Case

A test case should contain:

1. **Preconditions:** environment, rule/parser version, privilege sets, and data sources.
2. **Input:** raw events, normalized events, or test actions, with ordering/timing.
3. **Expected observation:** detection hit count, alerts, fields, severity, targets, and expected timing.
4. **Negative expectations:** which events must **not** trigger alerts.
5. **Acceptance thresholds:** latency, field accuracy, dropped-event count, dedup behavior.
6. **Cleanup/rollback:** delete test data/privileges and restore configs within authorized scope.
7. **Evidence:** test ID, timestamp, artifact versions, actual output, and reviewer.

Distinguish **test failed** from **test inconclusive**. A test aborted by infrastructure failure or missing source data must not automatically count as a rule logic failure—nor as a pass.

### 4.2. Core Test Categories

| Category | Input | Question |
|---|---|---|
| **Positive** | Behavior clearly matching the rule. | Does it detect and alert accurately? |
| **Negative** | Legitimate or out-of-scope behavior. | Does it avoid false alerts? |
| **Near-miss/boundary** | Just below, at, or above thresholds; window edges. | Does the rule handle operators, window bounds, and state accurately? |
| **Variant/evasion-resistant** | Variations in role names, actors, IPs, API calls, or execution orders still within the threat. | Does the rule rely on overly narrow assumptions? |
| **Correlation** | Multiple sources, actors, tenants, complex event ordering. | Does it join/group the right subjects and context? |
| **Schema/parser** | Missing/null fields, enum shifts, nested fields, bad timestamps. | Does the system fail safely and emit health signals? |
| **Reliability** | Duplicates, delays, out-of-order, replays, backlogs, bus errors. | Any dropped alerts, double-counting, or false positives? |
| **Routing/response** | Alert priority, on-call channel, ticket/case intake. | Can alerts be handled and traced? |
| **Regression** | Suite of previously passed/fixed failed scenarios. | Did updates break preserved behaviors? |

A rule tested only against easy positive cases risks **overfitting**. Pay special attention to negative cases closely resembling real threats, where noisy false alerts commonly arise.

### 4.3. Representative, Deterministic, and Safe Test Data

Four strategies, depending on the verification question:

- **Synthetic fixtures:** fabricated events adhering to schema; fast, zero real-data leakage, yet risks missing true source quirks.
- **Sanitized historical replay:** scrubbed real data preserving needed semantics; great for regression, yet requires privacy governance and drift management.
- **Controlled behavior generation:** executing benign authorized actions in sandboxes/test clusters; confirms real sources emit telemetry.
- **Authorized adversary emulation:** simulating threat techniques under approved scope, goals, and stop conditions; uncovers blind spots outside initial assumptions.

Never make tests "realistic" by using real credentials, secrets, or customer data in unsafe environments. Dummy data suffices for testing logic; live behavior tests should use purpose-built test objects.

### 4.4. Labeled Datasets and Caution Cases

A test record may be labeled:

- **`should_alert=true`**: sufficient evidence per detection contract to alert.
- **`should_alert=false`**: legitimate activity or conditions unmet.
- **`indeterminate`**: insufficient fields, unrepresentative sample, or expert disagreement.

Labels serve as **ground truth for test scenarios**, not automatic production traffic ground truth. Labels can be wrong or change when risk policies evolve; track versions and reviewers.

## 5. Running Example: Testing Kubernetes RBAC Change Detection

### 5.1. Threat Hypothesis

A compromised identity may grant cluster-admin permissions to another subject via a **ClusterRoleBinding**, or modify an existing binding to reference a stronger role. The objective is detecting when this happens **outside approved changes**, including custom-named roles carrying equivalent effective privileges.

**Verification boundary:** an authorized test cluster plus logic tests against the production rule. Extending claims to production requires additional configuration and production telemetry evidence; never assume sandbox results transfer verbatim.

### 5.2. Normalized Sample Event

~~~json
{
  "event_id": "audit-000314",
  "event_time": "2026-11-28T08:00:01Z",
  "ingested_at": "2026-11-28T08:00:04Z",
  "environment": "test",
  "cluster": "cluster-lab-1",
  "actor": {
    "id": "system:serviceaccount:lab:automation-test",
    "type": "service-account"
  },
  "action": "rbac.binding.create",
  "target": {
    "kind": "ClusterRoleBinding",
    "name": "grant-test-admin"
  },
  "role_ref": {
    "kind": "ClusterRole",
    "name": "cluster-admin"
  },
  "subject": {
    "kind": "ServiceAccount",
    "name": "sandbox-test",
    "namespace": "lab"
  },
  "response": {"status": "success"},
  "approved_change": false,
  "correlation_id": "run-20261128-01"
}
~~~

Source and actor names here are **synthetic data**. Real Kubernetes audit logs differ from this JSON structure; parsers must transform them and resolve effective privileges. `approved_change` must come from a trusted change-management source, never copied blindly from actor-controlled payloads.

### 5.3. Rule Logic Under Test

~~~text
DETECTION: unexpected_privileged_rbac_binding

INPUT: normalized Kubernetes API audit events

1. Consider only environments within production policy scope.
2. Consider only create/update/patch actions on RoleBinding
   or ClusterRoleBinding with successful outcome.
3. Resolve effective privileges granted via roleRef at check time
   and the affected permission scope.
4. If privileges belong to sensitive privilege policy:
      - reconcile actor, target, time against valid approvals
      - exclude only when verified approval matches scope and action
5. If no valid approval exists:
      create alert attaching actor, cluster, binding, subject,
      effective_privilege, event_time, and raw-event reference
6. Deduplicate events belonging to the same change by stable
   event ID / appropriate correlation key.
~~~

**Note:** audit events sometimes lack full effective-privilege details. When querying current cluster state, guard against **race conditions**: the role/binding may have been edited or deleted after the action. Assert point-in-time privileges with certainty only when backed by trustworthy snapshots or audit chains enabling state reconstruction.

### 5.4. Mandatory Test Matrix

| ID | Input Condition | Expected | Purpose |
|---|---|---|---|
| **P01** | Create new ClusterRoleBinding granting cluster-admin, no approval. | 1 High alert, complete actor/target/subject. | Positive test for create. |
| **P02** | Update/patch binding escalating effective privileges, no approval. | High alert. | Detects modifications, not only creations. |
| **P03** | Bind arbitrarily named role carrying equivalent sensitive privileges. | Matching alert. | Avoids relying on role name strings. |
| **N01** | Create RoleBinding granting only authorized read-only test access. | 0 alerts for this detection. | Reduces false positives. |
| **N02** | Sensitive change with verified, valid approval matching actor and resource. | 0 violation alerts; may retain audit info. | Verifies narrow exception. |
| **N03** | Privilege change rejected by Kubernetes API; no effective privileges granted. | No "privileges granted" alert; separate attempt rule if applicable. | Separates attempts from completed changes. |
| **B01** | Approval expired one second before `event_time`. | Alert. | Tests exception expiration boundary. |
| **B02** | Approval valid for cluster A while event occurs in cluster B. | Alert. | Prevents cross-scope bleed. |
| **C01** | Two events share correlation ID yet target two distinct bindings. | Exactly two alerts or two findings per contract. | Prevents over-deduplication. |
| **C02** | Single event redelivered with identical `event_id`. | Does not double-count alerts. | Idempotency. |
| **D01** | Event missing `roleRef` or trusted actor. | Do not label "benign"; emit health/parser finding per contract. | Handles missing data safely. |
| **E01** | Alert reaches on-call channel with runbook and linked evidence. | Alert/case created within SLA. | End-to-end delivery. |

Never alter expected outputs merely to fit a buggy rule. If a detection intentionally ignores attempted changes, keep N03 as a negative test and add a separate use case to track anomalous attempts if the threat model requires it.

### 5.5. Simple Fixture Format

In practice, a fixture suite can specify cases as follows:

~~~yaml
suite_id: DET-K8S-RBAC-007-regression
version: "1.0"
rule_under_test: unexpected_privileged_rbac_binding
schema_version: "normalized-k8s-audit-v1"
cases:
  - id: P01
    input_file: fixtures/p01-unapproved-create.jsonl
    expected:
      alert_count: 1
      alert_severity: high
      actor_id: "system:serviceaccount:lab:automation-test"
      target_kind: ClusterRoleBinding
  - id: N01
    input_file: fixtures/n01-readonly-binding.jsonl
    expected:
      alert_count: 0
  - id: C02
    input_file: fixtures/c02-duplicate-event.jsonl
    expected:
      alert_count: 1
  - id: D01
    input_file: fixtures/d01-missing-roleref.jsonl
    expected:
      security_alert_count: 0
      data_quality_finding_count: 1
~~~

This structure lets CI compare **actual** vs. **expected**. It is an educational schema that must be mapped to your organization's test framework and live query/alert mechanisms.

### 5.6. Step-by-Step Manual Testing Procedure

1. Prepare namespace, service account, role/binding, and policies in an **authorized sandbox**.
2. Record rule, parser, source-config commit/digest versions, and the test run ID.
3. Confirm Kubernetes audit source, collector, and transport are healthy; sync clocks and log original timestamps.
4. Run N01 to verify permitted changes do not trigger sensitive alerts.
5. Run P01 in the test environment using a test-scoped subject and privileges; trace raw audit → normalized event → detection hit → alert.
6. Run P02/P03 and boundary variants; verify actor/target fields, privilege logic, and approval handling.
7. Run C02 to catch duplicate alerts and D01 to confirm missing-data reporting.
8. Verify E01 against a test on-call channel or announced drill; preserve event IDs and stage timestamps.
9. Clean up test roles/bindings/configs; archive evidence, verdict, and tickets for any failed cases.

**Never experiment by granting real new cluster-admin rights in production just to verify an alert fires.** When production path verification is required, use authorized canaries, non-sensitive test accounts/resources, or approved verification methods appropriate for the system.

## 6. Testing Correlation and Time Windows

Event-sequence rules may pass on a pre-sorted JSON file yet fail in production due to delayed logs, duplicates, or clock skew.

### 6.1. Example: Multiple Auth Failures Followed by Success

Hypothesis: an actor with **at least 5 failures within 10 minutes** followed by a successful login from the same trusted context warrants investigation. Values are illustrative only.

~~~text
RULE login_after_failures

GROUP BY actor_id + trusted_session_context
WINDOW  = 10 minutes measured by event_time
MATCH   = 5 or more failed logins,
          followed by 1 successful login in that window
OUTPUT  = one alert per relevant session/sequence
EXCLUDE = verified synthetic load tests with valid approval
~~~

By **event_time**:

~~~text
09:00:00  failure
09:01:00  failure
09:02:00  failure
09:03:00  failure
09:04:00  failure
09:05:00  success
EXPECTED: 1 alert

09:00:00  failure
09:01:00  failure
09:02:00  failure
09:03:00  failure
09:05:00  success
EXPECTED: 0 alerts under threshold of 5

09:00:00  failure (actor A)
09:01:00  failure (actor B)
09:02:00  failure (actor A)
09:03:00  failure (actor B)
09:04:00  failure (actor A)
09:05:00  success (actor A)
EXPECTED: 0 alerts since actor A only has 3 failures
~~~

Window definitions must be exact:

- If a rule uses `[t-10 minutes, t]`, are boundary events at the exact start included?
- Does it count failures **preceding** success or any event in the window?
- If the success arrives before failures on the bus while `event_time` order holds, does the engine re-evaluate?
- If the same `event_id` is replayed, does the counter double?
- If actors share a proxy/NAT IP, is there reliable identity to avoid merging two users?
- If `event_time` skews 4 minutes from system clocks, how are results and alert timing affected?

### 6.2. Event Time, Processing Time, and Late Arrivals

| Milestone | Meaning | Risk When Confused |
|---|---|---|
| **event_time** | When the action was recorded by the source. | Wrong source clock or spoofed timestamps. |
| **ingested_at** | When the collector/ingestion received the record. | Skewed by transport lag or backpressure. |
| **processed_at** | When the rule engine evaluated the record. | Delayed by queues or batch schedules. |
| **alert_created_at** | When the alert was created. | Differs from when responders actually receive it. |
| **acknowledged_at** | When on-call/case staff acknowledged receipt. | Unmeasurable without ticketing integration. |

For example, an event occurs at **10:00:00**, arrives at the pipeline at **10:03:00**, alerts at **10:03:10**, and is acknowledged at **10:03:20**. Detection latency from behavior to alert is **190 seconds**, of which **180 seconds** is ingest lag; fast query runtime does not mean fast end-to-end detection.

### 6.3. Event Timing Test Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| TW01 | Event exactly on window boundary. | Outcome matches documented boundary convention. |
| TW02 | Event arrives late yet within allowed lateness. | Rule preserves detection per contract. |
| TW03 | Event arrives after window closes. | Handled per policy: late finding, backfill/re-eval, or gap logged—never silently ignored. |
| TW04 | Same `event_id` duplicated three times. | Does not inflate counts if system commits to dedup. |
| TW05 | Events arrive out of order. | Target sequence preserved within defined bounds. |
| TW06 | Timestamp missing or unparseable. | Quarantine/data-quality alert; never silently labeled benign. |
| TW07 | Two actors share one public IP. | Correlation does not wrongly merge if keyed by actor. |
| TW08 | Service restarts mid-window. | State recovered or gap flagged per committed guarantees. |

**For stateful systems:** verify checkpointing, window eviction, reprocessing, and processing semantics. "Exactly once" is a complex end-to-end property—never infer it merely from message-broker acknowledgments.

## 7. Testing Source Data, Parsers, and Schema Drift

A detection can fail despite unchanged logic because upstream formats shift.

### 7.1. Common Issues

- API renames `user.id` to `principal.id`, causing old filters to skip events.
- Log changes data type: status code emitted as string instead of integer.
- Action field changes casing, namespace, or prefix.
- Timestamps lose timezone or switch between milliseconds and seconds.
- New log source supplies `roleName`, yet the rule needs effective privileges rather than names.
- Agent stops pushing events or ships only a subset due to filter/retention changes.
- Multi-tenant pipeline drops tenant ID, causing wrong targets or bad correlations.
- Parser errors leave empty event templates that get classified "no risk."

### 7.2. Parser Contract Test

Example raw event input:

~~~json
{
  "kind": "Event",
  "verb": "create",
  "objectRef": {
    "resource": "clusterrolebindings",
    "name": "grant-test-admin"
  },
  "user": {
    "username": "system:serviceaccount:lab:automation-test"
  },
  "responseStatus": {"code": 201},
  "requestReceivedTimestamp": "2026-11-28T08:00:01Z"
}
~~~

Expected normalized fields:

~~~yaml
action: "rbac.binding.create"
target.kind: "ClusterRoleBinding"
target.name: "grant-test-admin"
actor.id: "system:serviceaccount:lab:automation-test"
response.status: "success"
event_time: "2026-11-28T08:00:01Z"
~~~

**Distinction to keep clear:** mapping `responseStatus.code = 201 → success` confirms only that the API succeeded for that request scope. It does **not** prove the role granted admin access; enrichment/parser logic must resolve the referenced object from a trusted source. If the raw event omits `roleRef`, fetch additional state or report "insufficient context."

### 7.3. Negative Contract Tests

- `target.name` is null → parser logs error or flags quality finding; never substitute another valid name.
- `event_time` fails to parse → never fabricate a timestamp and claim latency SLA met.
- `actor.id` missing → data-quality finding; never default actor to `"system"`.
- Event with status **403** denied → never map into "privileges modified."
- Event from tenant B → never attach to a tenant A case due to missing tenant scope.

These tests protect **data integrity** and deliver security value even before alerts fire.

## 8. Testing Alert Output, Suppression, and Routing

A rule that matches accurately yet outputs alerts lacking actor info, carrying wrong severity, or hitting the wrong channel fails assurance needs.

### 8.1. Output Contract

A useful alert typically contains:

- Detection ID, rule version, trigger conditions, severity, and confidence.
- Event/case ID, actor, target, tenant, cluster/account, timestamp, and raw log reference.
- Explanation of why the rule matched, decisive fields, runbook link.
- Owner, routing channel, SLA, and handling status.
- Auditable suppression/dedup/enrichment traces without losing raw evidence.

Alert testing must verify **content**, **count**, **latency**, **recipients**, and **view permissions**. For instance, an alert routed properly to the SIEM yet unreadable by on-call staff slows investigation.

### 8.2. Suppression and Allowlists

Valid exceptions must constrain actor, action, target, environment, and time—not match solely on actor name.

Tests should cover:

| Test | Expected |
|---|---|
| Valid approval, matching actor and target, within active window. | No violation alert; audit trail records applied exception. |
| Expired approval. | Alert. |
| Approval for a different cluster. | Alert. |
| Different actor reusing the same ticket ID. | Alert if outside approved scope. |
| Ticket exists yet not approved. | Alert. |
| Suppression rule modified/deleted by unauthorized principal. | Change blocked or audit/finding emitted per relevant control. |

If a rule encounters a genuinely dangerous privilege change yet stays completely silent due to broad suppression, tests must flag this as a **coverage gap**, not "false positive reduction success."

### 8.3. Preventing Alert Storms and Signal Loss

Test scenarios where one behavior spawns multiple logs:

- Multiple pods or collectors emit duplicate events.
- Update events and watch notifications overlap in content with distinct `event_id`s.
- Rule re-evaluates overlapping windows and re-emits old alerts.
- One actor performs several distinct changes close together, requiring separate findings.

Dedup criteria must curb noise without collapsing distinct compromised targets. If tests check only alert counts, add checks on **alert payloads** and **affected assets/actors**.

## 9. From Rule Testing to End-to-End Exercises

### 9.1. Executing Tests in Authorized Environments

A practical workflow:

~~~mermaid
flowchart TD
    A["Lock claim + scope + risk"] --> B["Create test ID and expected outcome"]
    B --> C["Verify sources and pipeline healthy"]
    C --> D["Run fixtures / controlled behavior"]
    D --> E["Collect raw and normalized events"]
    E --> F["Reconcile detection hit, alert, case"]
    F --> G{"All acceptance criteria met?"}
    G -->|Yes| H["Store evidence + PASS verdict"]
    G -->|No| I["FAIL/INCONCLUSIVE + root cause"]
    I --> J["Fix and regression test"]
    J --> C
    H --> K["Review + schedule retest"]
~~~

Steps:

1. Approve scope, operators, and permitted test actions.
2. Confirm tests will not impact real users; use synthetic events or lab resources where sufficient.
3. Record baseline states of sources, collectors, parsers, rules, and alert channels.
4. Assign a unique test run ID to separate from live activity.
5. Log action, ingest, detection, routing, and acknowledgment times in UTC.
6. Verify expected vs. actual under the same rule version and dataset.
7. Gather evidence and clean up test state/permissions.
8. Classify outcomes, remediate, and re-run failed cases alongside core regressions.

If exercises could trigger disruptive automated responses, pre-configure test mode or approval gates. Never deliberately disable production logs, exploit real vulnerabilities, or grant real admin privileges merely to generate evidence.

### 9.2. Testing Data and Logic Does Not Replace Testing People

Suppose a rule generates alerts in 20 seconds while the on-call channel sits unmonitored for 30 minutes. The "detect within one minute" objective may pass while "acknowledge within five minutes" **fails**. Test routing and human response in drills to separate these conclusions.

## 10. Measuring Effectiveness: Metrics and Accurate Interpretation

### 10.1. Confusion Matrix for Labeled Test Suites

| | Behavior Truly Requires Alert | Behavior Does Not Require Alert |
|---|---|---|
| **Rule emits alert** | True positive (TP) | False positive (FP) |
| **Rule emits no alert** | False negative (FN) | True negative (TN) |

Metrics:

- **Precision** = TP / (TP + FP): fraction of emitted alerts matching positive labels.
- **Recall / sensitivity** = TP / (TP + FN): fraction of target situations in the **test set** detected.
- **False-positive rate** = FP / (FP + TN): fraction of negative test cases falsely alerted.
- **Specificity** = TN / (TN + FP): fraction of negative cases accurately ignored.
- **Detection latency** = `alert_created_at - event_time`, given synchronized, trusted clocks.
- **Delivery latency** = `received_at - alert_created_at`, given trusted receipt timestamps.
- **Coverage** = priority use cases with passing tests / total priority use cases in scope and reporting period.

**Never evaluate formulas when the denominator is zero.** In particular, a positive-only dataset cannot determine precision or false-positive rate; testing only one attack style yields recall strictly for that style.

### 10.2. Example Metric Calculation from a Test Suite

A test suite of 40 reviewer-labeled cases contains 20 positives and 20 negatives. Results:

- 17 positives alerted → TP = 17.
- 3 positives missed → FN = 3.
- 4 negatives alerted → FP = 4.
- 16 negatives silent → TN = 16.

Hence:

- **Precision** = 17 / (17 + 4) ≈ **81.0%**.
- **Recall** = 17 / (17 + 3) = **85%**.
- **False-positive rate** = 4 / (4 + 16) = **20%**.
- **Specificity** = 16 / (16 + 4) = **80%**.

These reflect **only the chosen test suite**, not guaranteed production rates. Synthetic datasets rarely mirror live traffic mixes; real-world threat base rates differ sharply from a 50% positive test suite. Pair with incident post-mortems, operational data, alert sampling, and authorized emulation to understand limits.

### 10.3. Measuring Timing with Accurate Timestamps

Suppose:

~~~text
event_time         = 10:00:00 UTC
ingested_at        = 10:00:07 UTC
rule_evaluated_at  = 10:00:20 UTC
alert_created_at   = 10:00:25 UTC
received_at        = 10:00:33 UTC
acknowledged_at    = 10:01:10 UTC
~~~

With trustworthy timestamps:

- Ingestion latency = **7 seconds**.
- Detection latency (event → alert) = **25 seconds**.
- Delivery latency (alert → received) = **8 seconds**.
- Time-to-ack (received → acknowledged) = **37 seconds**.

State definitions explicitly before comparing against SLAs. Never equate real-incident MTTD with canary event detection latency.

## 11. Automating Tests in CI/CD and Scheduled Runs

### 11.1. Test Pipeline Structure

A workflow can follow:

~~~mermaid
flowchart LR
    PR["Rule / parser change"] --> L["Lint + schema check"]
    L --> U["Unit positive/negative/boundary"]
    U --> C["Correlation + replay"]
    C --> E["Integration test"]
    E --> R["Review approval"]
    R --> D["Controlled deployment"]
    D --> S["Scheduled canary + health + regression"]
    S --> F["Findings / improvements"]
    F --> PR
~~~

Suggested gates:

| Gate | When Run | Pass Condition |
|---|---|---|
| **Static/schema gate** | Every pull request. | Rule parses cleanly; valid fields, owner, and test metadata complete. |
| **Logic regression gate** | Every rule/allowlist edit. | Mandatory positive/negative/boundary cases match expected. |
| **Parser contract gate** | Whenever parser/source schema changes. | Critical fields preserved or covered by tested migrations. |
| **Integration gate** | Pre-deploy and pipeline changes. | Events traverse ingestion, correlation, and alerting accurately. |
| **Response gate** | Scheduled and on routing/runbook edits. | Alerts route accurately; cases/acks leave traces. |
| **Continuous health gate** | Scheduled operations. | Critical sources healthy; latency and backlog within bounds. |

A failing false-positive test can be a release blocker for high-impact operational rules. Classify blocking severity by risk and approval authority—avoid building a "security" pipeline that waves through unreviewed failures.

### 11.2. Maintaining a Valuable Test Suite

- Version rules, parsers, fixtures, environments, and expected outcomes together.
- Use stable test IDs to trace defects from discovery to fix.
- Map tests to threat/use-case IDs and control requirements to clarify scope.
- Save past bug scenarios as permanent regression tests.
- Threshold edits must update expected cases alongside noise and coverage checks.
- Never delete failing tests just to turn CI green; any temporary exclusion needs owner, rationale, risk, and expiry.
- Monitor test flakiness; separate infrastructure failures from logic errors.
- Periodically test with controlled live-source/raw events, since unit fixtures bypass parsers and collectors.

### 11.3. Synthetic Canaries Are Health Checks, Not Full Threat Tests

A synthetic `security.detection.test_canary` event carrying `test_run_id`, emitted from a dedicated source through the pipeline, validates ingest and alerting paths. However, canaries do not prove **real** IAM audits or Kubernetes audits retain permissions, complete fields, and right environments. Supplement with source health, asset inventories, data-quality sampling, and authorized action tests.

## 12. Assurance Evidence and PASS/FAIL Decisions

### 12.1. Traceability from Objective to Evidence

~~~mermaid
flowchart LR
    Risk["Risk / threat"] --> Claim["Detection claim"]
    Claim --> Control["Telemetry + rule + runbook"]
    Control --> Cases["Test cases + criteria"]
    Cases --> Results["Actual results"]
    Results --> Evidence["Evidence + provenance"]
    Evidence --> Decision["PASS / FAIL / INCONCLUSIVE"]
    Decision --> Action["Fix / exception / retest"]
    Action --> Claim
~~~

A test record must answer:

- **What was tested?** Detection/use-case ID, security objective, and scope.
- **Where was it tested?** Environment, tenant/cluster, log source, integration path, rule/parser versions.
- **What was generated?** Test IDs, inputs or actions, timestamps, expected outcomes.
- **What actually happened?** Raw/normalized events, alerts/cases, timing, errors, and health signals.
- **Who evaluated it?** Operator, reviewer, owner, verdict, and expiration.
- **What is still missing?** Production untested, missing variant techniques, delayed data past bounds, or inconclusive impacts.

### 12.2. Illustrative Evidence Directory Structure

~~~text
assurance/detection-tests/DET-K8S-RBAC-007/
  contract.yaml
  scope-and-risk.md
  run-2026-11-28/
    run-metadata.json
    rule-version.txt
    parser-version.txt
    data-source-health.json
    test-fixtures/
      positive.jsonl
      negative.jsonl
      boundary.jsonl
    expected-results.json
    actual-results.json
    raw-events-sanitized.jsonl
    normalized-events.jsonl
    alert-and-case-timeline.csv
    evidence-integrity.txt
    exceptions-and-gaps.md
    review-decision.md
~~~

This is an **illustrative storage layout**, not a rigid tool mandate. In real environments:

- Enforce access controls, encryption, retention, and personal-data limits.
- Never store tokens/secrets or sensitive payloads in fixtures and reports.
- Link events/alerts by ID traceable to sources; avoid relying solely on dashboard screenshots.
- Store timezone-aware timestamps, rule/parser commits/digests, and schema versions.
- Protect evidence from unauthorized modification/deletion and audit admin access.
- If privacy allows retaining only aggregates, document limits on reproducibility and reconciliation.

### 12.3. Recording Clear Verdicts

| Status | When Used | Action |
|---|---|---|
| **PASS** | Valid test execution; all critical expected conditions met. | Archive evidence, update coverage status and retest schedule. |
| **FAIL** | Valid test execution yet actual violates expected. | Open finding/ticket, severity, owner, fix plan, and regression test. |
| **INCONCLUSIVE** | Insufficient data or test-infra failure prevented determining effectiveness. | Fix environment/source, rerun; never count as pass. |
| **NOT RUN** | Unexecuted due to out-of-scope, unapproved, or unmet prerequisites. | Document rationale, risk, and plan/exception. |
| **WAIVED/EXCEPTION** | Formal residual-risk acceptance approved. | Record approver, limits, and expiry; never rewrite to PASS. |

**Conclusions must honor claim scope.** Passing all unit tests supports only that logic works on fixtures. Claiming detection works in production requires source-quality, pipeline, and alerting evidence in that environment, with verification boundaries disclosed.

## 13. Common Failures and Remedies

| Issue | Why Conclusions Go Wrong | Remedy |
|---|---|---|
| Positive-only tests. | Rule might alert on every event. | Add negative and near-miss cases to measure discrimination. |
| Treating event replay as end-to-end testing. | Replay skips real sources and early pipeline stages. | Label T1/T3 accurately; supplement with T4/T5. |
| Comparing expected solely on alert count, ignoring payload. | Alerts missing actor/target, wrong tenant, or wrong severity still pass. | Assert mandatory fields and provenance. |
| Using same dataset to build and evaluate rules. | Overfitted metrics. | Keep independent holdouts/cases; test controlled variants. |
| Skipping late or out-of-order events. | Stateful rules drop chains or miscount. | Test time windows, replays, dedup, and restarts. |
| Treating missing logs as negative outcomes. | Conflates absence of activity with lost telemetry. | Data-health gates, inconclusive states, source-gap alerts. |
| Not testing expired approvals/suppressions. | Broad allowlists mask dangerous actions. | Boundary and scope tests for exceptions. |
| Hard-coding role names or usernames. | Name variants miss equivalent privileges. | Test effective permissions and actor identities. |
| Measuring only rule execution time. | Slow ingest/routing still breaches SLA. | Timestamp event → ingest → alert → delivered → ack. |
| Inferring production FNR from synthetic data. | Synthetic distributions differ from live traffic. | State limits; combine incident reviews and authorized emulation. |
| Triggering dangerous actions in production. | Testing adds more risk than assurance value. | Sandboxes, canaries, controlled rollback plans. |
| Saving screenshots without versions. | Auditors cannot reproduce or tell which rule ran. | Attach fixtures, raw/normalized events, expected/actual, commits, and timelines. |

## 14. Applied Exercise: Evaluating a Flawed Test Suite

**Context:** a detection team owns a rule alerting on "multiple failed logins followed by success." To prove quality, they run 10 positive fixtures; all 10 alert. They report "100% detection accuracy" and close the issue. After deployment, on-call staff receive hundreds of alerts from a service account auto-retrying, while several genuinely suspicious activities go undetected because events arrive later than the rule's window.

**Analysis:**

1. **Claim exceeds evidence:** 10/10 passing positives proves recall only on **those 10 specific positive fixtures**; accuracy, precision, and FPR cannot be computed without negative cases.
2. **Missing negative context:** service-account retries and shared IPs belong as negative/near-miss tests if defined as legitimate behavior.
3. **Missing time-window tests:** allowed lateness, event-time ordering, and window closure were never verified.
4. **Missing integration layer:** fixtures fail to verify parsers, production sources, alert routing, and on-call handling.
5. **Remediation decision:** retain the 10 positive fixtures, add negative/edge cases, inspect rule filtering/correlation, update the runbook, run regressions, and execute source-to-alert tests in an authorized environment.
6. **Assurance finding:** document unmet claim scope, owner, new quality thresholds, remediation due date, and rerun evidence.

**Practical task:** design at least 8 test cases (2 positive, 2 negative, 2 boundary, 1 reliability, 1 end-to-end). For each case, state inputs, expected alert count, required accurate fields, and one piece of evidence to preserve.

## 15. Checklist Before Concluding a Detection Test Passes

- [ ] Tests tie to a specific threat hypothesis, use-case ID, and security claim.
- [ ] System, data, environment, and attack-technique scope are explicit.
- [ ] Rule version, parser version, schema, and data sources are locked down.
- [ ] Risk-relevant positive, negative, boundary, and regression tests exist.
- [ ] Correlation verifies actor, tenant, target, timing conditions, and join keys.
- [ ] Duplicates, out-of-order, late arrivals, and missing fields tested where applicable.
- [ ] Low-quality data emits health findings or inconclusive verdicts per policy.
- [ ] Alert payload, severity, dedup, suppression, routing, and runbooks verified.
- [ ] SLA claims measure event, ingest, alert, delivery, and acknowledgment timestamps properly.
- [ ] End-to-end tests executed within authorized scope with rollback/cleanup.
- [ ] `PASS`/`FAIL`/`INCONCLUSIVE` separated cleanly; failed cases have owners and fix plans.
- [ ] Evidence includes IDs, timestamps, versions, expected/actual, and reviewer.
- [ ] Conclusions apply strictly to tested scope; blind spots and residual risks documented.
- [ ] Test suite reruns after changes to rules, parsers, sources, policies, or operations.

## 16. Self-Assessment Questions

1. A rule emits one accurate alert on a JSON fixture. Can you claim "detects all admin privilege grants in production"? What extra evidence is needed?
2. Why are negative tests and near-miss tests necessary even when the organization's top priority is never missing dangerous behavior?
3. An event has `event_time` 10:00 yet ingests at 10:05; the rule creates an alert at 10:05:05. If the SLA requires detecting within 2 minutes of occurrence, what is the verdict?
4. A privilege-change request is denied by the API, yet the rule still alerts "admin privilege granted." What kind of bug is this, and what tests should cover it?
5. When a rule is edited to cut false positives, why must both positive and regression suites rerun?
6. A canary traverses the SIEM normally while Kubernetes audit collection has stopped. Which claim does the canary support, and which remains unproven?
7. Which evidence artifacts would you archive so someone outside the test can reproduce or audit your verdict?

**Core takeaway:** detection testing checks far more than whether a query runs. Within a **defined scope**, it proves that data sources supply adequate signals, logic accurately separates behaviors, alerts reach the right destination on time, and limits are transparently recorded. That forms the foundation for operating continuous security assurance and remediating detection gaps with evidence.
