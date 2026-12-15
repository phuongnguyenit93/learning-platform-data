# Detective Controls: Detection Controls and Effectiveness Evidence in Security Assurance

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **detective control** is, distinguishing it from *preventive*, *corrective*, *recovery*, and *deterrent controls* by **purpose and timing of effect**.
2. Translate a **risk scenario** into detection objectives, observable signals, alerting logic, responders, and testing criteria.
3. Design the chain **event → collection → normalization → correlation → detection → alerting → triage → response** accounting for system boundaries and monitoring data-loss scenarios.
4. Select appropriate evidence sources: application audit logs, IAM, endpoints, network, cloud, CI/CD, business data, reconciliation results, and vendor feedback.
5. Evaluate effectiveness using coverage, latency, signal quality, **false positives/false negatives**, traceability, and verification of response workflows.
6. Demonstrate **control design, implementation, and operating effectiveness** using tests with results, versioned configurations, alert/incident records, audits, and retests.
7. Design continuous operations: responsibilities, review schedules, tuning, log access and retention controls, detecting disabled monitoring, and managing findings and exceptions.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is to establish **evidence-based evaluation** that a system meets security objectives—from risk assessment and security requirements to controls, testing, auditing, and remediation. **Detective controls** play a vital role: when preventive controls may be bypassed or incidents arise from operational mistakes, the organization needs to **recognize them early enough, accurately enough, and with enough context to respond**.

## 1. What Is a Detective Control?

A **detective control** is a measure designed to **identify and signal indicators of anomalous events, unauthorized behavior, policy violations, incidents, or the failure of other controls**, within a defined scope and timeframe.

Examples:

- Detecting an account logging in from an unusual location/device combined with administrative permission changes.
- Recording and alerting when an API returns another tenant's data to an unauthorized account.
- Detecting a refund order whose actual beneficiary differs from the approved record.
- Alerting when a service account is granted additional data-decryption privileges.
- Detecting a sensitive-data bucket becoming public or production configuration drifting from baseline.
- Reconciling to identify duplicate payouts or inconsistent recovered data.
- Detecting when an audit log stream stops sending events while the application remains active.

The keyword is **"detect."** A detective control does not necessarily prevent an event from happening. Having alerts without **assigned recipients, handling procedures, or investigative data** makes it difficult to prove the practical effectiveness of a security program.

### 1.1. Distinguishing Control Types by Purpose

| Type | Question | Examples | Limitations |
|---|---|---|---|
| **Preventive** | How do we stop an unwanted event from happening? | Server-side authorization denying out-of-scope access | May still contain bugs, bypass paths, or misconfigurations |
| **Detective** | How do we recognize an event or signs of failure? | Cross-tenant invoice access alerts, discrepancy reconciliation | Subject to latency, false positives, or missed detections |
| **Corrective** | How do we fix mistakes or reduce harm after detection? | Revoke privileges, fix data under control, patch flaws | Depends on decision authority and deployment capability |
| **Recovery** | How do we restore capability/data to objectives? | Backup restoration, failover, ledger reconciliation | Restoration may not remove the root cause |
| **Deterrent** | What reduces intent to violate rules? | Policy-backed monitoring notices, appropriate sanctions | Cannot be treated as an absolute blocking mechanism |

A single measure may have **multiple effects**: EDR can detect suspicious processes and automatically isolate a host; the **detection** and **blocking/isolation** parts require distinct criteria, permissions, logs, and evidence. Similarly, a fraud-detection rule may put a transaction on *hold* before payout, combining detective and preventive elements; the **risk-event milestone** must be specified to speak accurately about effectiveness.

### 1.2. How Detective Controls Affect Risk

In a scenario where "a user reads customer data without authorization," an alert after the record has already been returned **does not undo** that data exposure. It can reduce:

1. **Dwell time:** The system recognizes and blocks subsequent attempts sooner.
2. **Blast radius:** Locking the account, revoking tokens, limiting the volume of data exfiltrated.
3. **Handling latency:** Enabling faster investigation, scoping, notification, and remediation.
4. **Escalation likelihood:** Detecting early indicators before a larger harmful step completes, if the scenario unfolds in stages.

However, to claim a reduction in the **likelihood of the initial event**, a control must actually block the event path or detect it early enough to stop it. Therefore, risk assessments must distinguish **event likelihood**, **detection capability**, **detection latency**, and **impact reduced after response**.

## 2. Starting from Security Objectives and Risk Scenarios

Do not start by "installing a SIEM and enabling lots of rules." Start with **assets, objectives, and what can go wrong**.

### 2.1. Detection Requirement Statement Template

A detective control requirement can be written as:

> When **[condition/event to identify]** occurs within **[system, version, environment, and scope]**, the system must generate **[verifiable signals]**, detect within **[approved time threshold]**, route information to **[receiving role]**, retain **[minimum investigative evidence]**, and handle according to **[escalation/response procedure]**.

This specification differentiates real detection from weak statements like "The system must have security monitoring." If an appropriate time target does not yet exist, **derive it from risk assessment and operational capacity** rather than inventing a universal number.

### 2.2. Example: Changing a Refund Beneficiary After Approval

**Security objective:** Executed refund orders must match the approved amount and beneficiary.

**Risk scenario:** A user with edit privileges changes the beneficiary after approval; the worker reads the updated content and pays out based on unapproved details.

**Preventive control:** Bind the approval record to a data version and reject execution if the versions mismatch.

**Detective controls that can supplement this:**

- Detect beneficiary edits **after an order is approved**, especially if the editor differs from the approver.
- Detect an order entering *ready to pay* state when **approved version differs from execution version**.
- Reconcile partner payout results against the **approved snapshot**, not just the current DB record.
- Alert when **the approval log stream stops** or related rules/feature flags change.

These controls vary in signal, latency, and reliability. An edit alert may be **worth reviewing** even when the change is legitimate and re-approved; reconciling paid-out data provides stronger proof of discrepancy, though it arrives later.

### 2.3. Separating Three Timelines

| Milestone | Interpretation | Detection Effect |
|---|---|---|
| **T0 — Precursor action** | Request to change beneficiary after approval | Can alert early and route the record for review |
| **T1 — Execution decision** | Worker picks up order; approved version mismatches | If detected and blocked before payout, the control plays a preventive role |
| **T2 — Consequence occurred** | Partner confirms payout to wrong beneficiary | Reconciliation is a detective control; supports response, recovery, and impact scoping |

If a control only operates at **T2**, do not document that it prevents the entire event at T1. In assurance, explicitly record the **event milestone** each control is designed to observe.

## 3. Architecture of a Detective Control

A detection mechanism is more than a log query. It consists of **signal sources, collection pipelines, recognition logic, intake workflows, and response**, backed by evidence that each stage remains functional.

```mermaid
flowchart LR
    S1["Application / audit logs"] --> C["Collector / ingest"]
    S2["IAM / cloud / endpoint"] --> C
    S3["Business reconciliation"] --> C
    C --> N["Normalization, schema<br/>and time validation"]
    N --> D["Rule / correlation /<br/>detection engine"]
    D --> A["Context-rich alert"]
    A --> T["Triage / classification"]
    T --> R["Response / remediation"]
    R --> E["Evidence, incident,<br/>finding, retest"]
    E --> D
    M["Telemetry and rule<br/>health monitoring"] -. "Checks" .-> C
    M -. "Checks" .-> D
```

### 3.1. Potential Failure Points

| Stage | Failure Mode | Impact on Assurance |
|---|---|---|
| **Event source** | Fails to emit events for legacy API paths, background jobs, or a specific role | Cannot conclude the scenario is fully covered |
| **Collector** | Agent crashes, read permission lost, queue full, connection dropped | Events may never reach the detection system |
| **Schema/normalization** | Wrong tenant ID, missing correlation ID, clock skew, renamed fields | Rules misfire or fail to correlate events |
| **Detection logic** | Poor thresholds, disabled rules, overly broad whitelists | False negatives or false positives increase |
| **Alert routing** | Sent to wrong channel, no on-call staff, notifications rate-limited | Detection happens but nobody handles it on time |
| **Triage** | Missing runbooks, insufficient data, alerts closed without verification | Fails to turn detections into useful action |
| **Response** | No permission to isolate, unclear approver, broken playbook | Event continues despite alerts |
| **Evidence storage** | Logs editable/deletable, retention too short, missing query permissions | Cannot investigate or prove the control worked |

This is why testing a single rule in a console is insufficient. **End-to-end paths** from the target behavior to ticket/incident and handling evidence must be tested within required scope.

## 4. Signal Sources and Their Limitations

Depending on the scenario, choose signals from the **closest observation point to the event**; sometimes multiple sources must be cross-checked to distinguish legitimate from anomalous behavior.

| Source | Example Signals | What Can It Detect? | Blind Spots to Verify |
|---|---|---|---|
| **Application audit logs** | Actor, action, target, before/after state, request ID | Sensitive business behaviors and state transitions | If app fails to log or actor/target is misattributed |
| **API gateway/WAF** | Route, method, outcome, rate, source identity/network | Scanning, request spikes, communication errors | Cannot see internal business rules or exported data contents |
| **IAM/IdP** | Logins, MFA failures, role grants, token issuance | Permission changes, anomalous authentication behavior | Valid session abuse, application-level object misauthorization |
| **Database audit** | DB queries/privileges, changes to sensitive tables | Direct DB access, admin activity | Hard to determine exact business meaning without context |
| **Cloud configuration** | Public buckets, open security groups, KMS policy updates | Drift and configuration risks | Periodic scans have latency; may miss accounts/regions |
| **Endpoint/EDR** | Unusual processes, code execution, persistence | Signs of workstation or server compromise | Does not see all actions within SaaS/business apps |
| **Network/IDS** | Anomalous traffic, protocol signatures | Lateral movement, strange connections, certain attack patterns | Encrypted payloads, NAT, flows bypassing sensors |
| **CI/CD and artifact registry** | Builds, publishes, deploys, pipeline/secret edits | Out-of-process releases or artifact tampering | Does not guarantee application enforces runtime invariants |
| **Business reconciliation** | Mismatches across approvals, ledger, and payment partner | Duplicate transactions, wrong payee, inconsistent data | May arrive later than the event; depends on partner data |
| **Vendor/managed service** | Security alerts, access logs, anomaly reports | Events within vendor-managed boundaries | Scope, format, latency, and evidence access depend on contract |

**Scenario-driven design** means picking signals reflecting what must be detected. For example, to detect **duplicate payouts**, HTTP 200 access logs are weaker evidence than reconciling **business transaction IDs** and confirmed transactions at the payment partner.

### 4.1. Minimum Fields of a Security Event

There is no single mandatory schema for every system, though sensitive operations typically require:

| Field | Meaning |
|---|---|
| **eventId** | Event identifier to prevent double counting |
| **eventType** | Action type: beneficiary edit, approval, payout, privilege change |
| **occurredAt** and **ingestedAt** | Event occurrence time and ingestion time; analyzes delay/out-of-order arrival |
| **actorId / actorType** | User, service account, or executing agent |
| **system / environment / version** | System, environment, deployment build, or configuration |
| **targetId / tenantId** | Target object, data scope, and associated tenant |
| **action / outcome** | Action and outcome: allowed, denied, error, pending |
| **correlationId** | Links request, queue event, worker, and partner response |
| **businessVersion / approvalVersion** | Business state needed to verify invariants, if applicable |
| **source / integrity metadata** | Log origin and metadata to trace/verify trustworthiness |

**Do not log secrets, full access tokens, card numbers, passwords, or unnecessary copies of sensitive data into events.** Select minimum fields needed for investigation, applying data classification, access control, retention, and appropriate masking/encryption.

### 4.2. Timestamps and Asynchronous Event Processing

In distributed systems, logs from APIs, queues, and workers can:

- Arrive **out of order**; ingest time differs from when the behavior occurred.
- Be **delivered repeatedly** due to retries, causing rules to miscount occurrences.
- Be **dropped or delayed** when queues fill, agents go offline, or clocks drift.
- Lack a **common identifier** to correlate the same transaction.

Rules must properly handle **event time**, allowed lateness, idempotency/deduplication, and states when data arrives late. An empty log stream must never be treated as evidence that no anomalous behavior occurred.

## 5. Choosing Detection Techniques

### 5.1. Explicit Condition-Based Rules

**Rule-based detection** checks states or events against a defined condition:

- Account assigned administrative privileges outside the approval workflow.
- Refund order has `executionVersion != approvedVersion`.
- Bucket containing sensitive data switches to public access.
- Same business payment ID is confirmed successful more than once.

Strengths: explainable, easy to test, and directly traceable to security requirements. Limitations: only detects conditions **explicitly described and accurately measured**; when schemas or workflows change, rules may miss events.

### 5.2. Threshold and Behavioral Rules

For example, an account repeatedly:

- Attempts to access many object IDs it does not own.
- Calls multiple sensitive endpoints right after receiving new permissions.
- Generates many export requests in a short window.

Thresholds must consider **baseline levels, roles, tenants, time windows, and actual operational capacity**. A number like "100 requests/minute" only makes sense when the system's operating model supports it. Too low causes alert fatigue; too high misses target scenarios.

### 5.3. Correlation Detection

Combining multiple signals increases usefulness:

> Within a timeframe: account receives new permissions → edits beneficiary after approval → worker shows anomalous payout result.

Requires identity mapping, correlation IDs, reliable events, and ordering rules. A correlation **does not by itself prove causality**; investigative conclusions must examine context and evidence.

### 5.4. Statistical / ML Anomaly Detection

Anomaly analysis can spot shifts not yet captured by rules, such as a sharp rise in exports or login pattern changes. However, it requires:

1. Data of sufficient quality and representative scope.
2. Criteria tracking **drift, false positives, and false negatives**.
3. Minimum alert explainability so responders can investigate.
4. Thresholds, training/update schedules, and impact boundaries.
5. Controls on sensitive data and avoiding mistaking a signal for proof of malicious intent.

An anomaly score **does not equal a confirmed incident**, and models can lose effectiveness as user behavior or architecture shifts. Periodic testing against defined scenarios is needed.

### 5.5. Reconciliation as a Detective Control

In payment, distribution, or accounting flows, **reconciliation** is a powerful detection technique because it compares **actual outcomes** against business invariants:

- Approved and executed records must match on beneficiary/amount.
- One transaction ID yields only one valid payout effect.
- Total ledger amounts and partner totals must reconcile per policy.
- Restored backups must preserve balances and event history at the target point.

Reconciliation may run in batches, so **detection latency and discrepancy handling** must be documented. If a reconciliation cycle finishes after money was wrongly paid out, it remains a useful detective control, though not proof that the error was prevented.

## 6. Designing a Detective Control with Pass/Fail Criteria

Consider the scenario **changing beneficiary after approval**. A control can be defined as follows:

| Attribute | Illustrative Value |
|---|---|
| **Control ID** | `DET-REFUND-01` |
| **Objective** | Detect any executed order whose beneficiary or version mismatches the approved record |
| **Risk ID** | `RSK-REFUND-CHANGE-01` |
| **Data sources** | Approval events, refund execution events, vendor settlement reconciliation |
| **Detection condition** | `executedBeneficiary != approvedBeneficiary` or `executedVersion != approvedVersion` |
| **Scope** | Production API and payment workers, including retries/batches within approved scope |
| **Timing requirements** | Detection/triage latency within thresholds approved by risk owner and operations |
| **Action** | Alert on-call, preserve evidence, assess related orders, escalate per runbook |
| **Control owner** | Payments Observability Lead and Payment Service Owner as assigned |
| **Evidence** | Rule version, event sources, test injection, alerts/tickets, escalation timings |
| **Blind spots** | Uncovered legacy paths or vendor responses must be documented |

### 6.1. Illustrative Rule Configuration Example

The YAML sample below is **not directly deployable syntax for any particular SIEM**. It describes **detection requirements** and how evidence links together:

```yaml
control:
  id: DET-REFUND-01
  title: Detect execution inconsistent with approved refund
  type: detective
  system: Refund Service
  riskScenarioId: RSK-REFUND-CHANGE-01
  ownerRole: Payments Observability Lead
  scope:
    environment: production
    components:
      - refund-api
      - payment-worker
      - partner-settlement-reconciliation
  requiredSignals:
    - refund-approved
    - refund-executed
    - partner-payment-confirmed
  correlationKey: refundId
  detection:
    when:
      - executedVersion differs from approvedVersion
      - executedBeneficiary differs from approvedBeneficiary
    consider:
      - retries and duplicate events
      - events received out of order
      - approved changes that require reapproval
    severityRule: Based on payout state and possible financial impact
  routing:
    team: payments-oncall
    runbookId: RB-REFUND-MISMATCH
    incidentEscalation: According to approved incident policy
  assurance:
    requiredTests:
      - DET-REFUND-01-TRIGGER
      - DET-REFUND-01-NO-FALSE-ALERT
      - DET-REFUND-01-LATE-EVENT
      - DET-REFUND-01-MISSING-LOG
    evidenceIds:
      - TEST-DET-REFUND-2026-11
      - ALERT-TRACE-REFUND-SIM-17
  knownLimitations:
    - Legacy manual payout flow requires separate coverage check
  reviewTriggers:
    - Approval state machine changes
    - Payment provider integration changes
    - New alert suppression rule
```

Values in the example such as `ownerRole` and `evidenceIds` are **illustrative references**, not proof that a real system has implemented or satisfied them.

### 6.2. Why Is a Trusted Source of Truth Needed?

If a rule compares two values **both taken from an altered record**, the mismatch may never surface even though the business rule was violated. For example, someone with permission to edit both the current contents and "approvedBeneficiary" in the same table can make both values appear to match.

Considerations:

- Approvals are stored as **protected or verifiable versions/snapshots** per design.
- Events carry correlation IDs and **accurate relationships** to the transaction, not blindly trusting client-sent fields.
- The monitoring system has **appropriately independent evidence sources**, such as partner responses or reconciliation ledgers.
- Actors permitted to execute transactions do not automatically hold permission to **delete or alter detection evidence**.

The goal is not to "log everything" but to have trustworthy data to evaluate **critical invariants**.

### 6.3. Behavioral Test Illustration

```gherkin
Feature: Detect refund execution mismatch

  Scenario: Execution differs from approved beneficiary
    Given refund R100 was approved for beneficiary A at version 5
    And monitoring receives a trustworthy approved-version record
    When payment execution confirms beneficiary B at version 6
    Then detection DET-REFUND-01 produces an alert for R100
    And the alert links both approval and execution evidence
    And the alert reaches the designated triage queue

  Scenario: Legitimate change with fresh approval
    Given refund R200 was approved for beneficiary A at version 5
    And a permitted change creates version 6 with beneficiary B
    And version 6 receives fresh approval before execution
    When the worker confirms execution of approved version 6
    Then no mismatch alert should be produced for that execution

  Scenario: Monitoring signal stops arriving
    Given refund processing is active
    When the approved-event stream unexpectedly stops beyond its health threshold
    Then a telemetry health finding is raised to the control owner
    And the system must not report detection coverage as healthy
```

**Crucial point:** The third scenario tests **the reliability of the detection system itself**. A rule that fires zero alerts when **input logs stop arriving** cannot be treated as having "verified no anomalies."

## 7. Detection Quality: What to Measure and How to Interpret

The goal is not maximizing alert volume. An effective control must **accurately detect meaningful cases within an appropriate timeframe and enable useful response**.

### 7.1. Confusion Matrix and Four Outcomes

| Actual Outcome | Control Raises Alert | Control Does Not Alert |
|---|---|---|
| **In-scope event occurred** | **True positive (TP)** – accurate detection | **False negative (FN)** – missed detection |
| **No in-scope event** | **False positive (FP)** – false alarm | **True negative (TN)** – rightly quiet |

Two useful formulas when **a reliable labeled dataset or test suite exists**:

```text
Precision = TP / (TP + FP)
Recall (detection sensitivity) = TP / (TP + FN)
```

Precision answers: "Of the alerts generated, how many were truly valid?" Recall answers: "Of the in-scope events that should have been detected, how many were recognized?"

**Limitation:** In production, knowing the **total number of false negatives** is very hard without independent observation. Do not report recall = 100% simply because all raised alerts were triaged, or because no incidents were recorded. For rare attack scenarios, metrics must be explained alongside **labeled data sources, test methods, and representativeness**.

### 7.2. Observation and Response Timings

Timestamps should be recorded separately:

| Milestone | Meaning |
|---|---|
| `t_event` | Event actually occurred or met rule conditions |
| `t_ingest` | Required data arrived at the collection system |
| `t_alert` | Rule generated an actionable alert |
| `t_ack` | On-call person/team received and acknowledged |
| `t_contain` | Impact-limiting containment action executed |
| `t_resolve` | Incident/violation handled per definition of done |

Example:

```text
Detection latency = t_alert - t_event
Acknowledgment latency = t_ack - t_alert
Containment latency = t_contain - t_event
```

**MTTD (mean time to detect)** is the average detection time across a defined set of events. **MTTR** is often used with multiple meanings (*repair*, *respond*, or *recover*); a program must define it specifically before using it in reports. Averages can hide very long distribution tails, so consider percentiles and counts of SLA breaches.

In control design, consider the **practically permissible window** of the scenario. Detecting a wrong payout during end-of-day reconciliation is valuable for resolving discrepancies, but may fall short of stopping multiple bad transactions occurring back-to-back within minutes.

### 7.3. Additional Metrics

| Metric | Governance Meaning | What Not to Infer |
|---|---|---|
| **Coverage of scoped scenarios** | % of critical risk scenarios with designed and tested detection use cases | Paper coverage does not mean events are actually emitted |
| **Telemetry health / completeness** | Log sources and required fields arrive completely and on time | Log loss may go unseen without independent checks |
| **Alert-to-triage rate** | How many alerts are reviewed by owners within SLA | High triage volume does not mean accurate handling |
| **False positive rate in test set** | Rule noise on labeled datasets | Does not automatically represent all production activity |
| **Verified true-positive detection rate** | Capability to detect verified test scenarios | Does not prove recall across all novel techniques |
| **Rule disabled / overdue tuning** | Detects ineffective or overly long-suppressed rules | "Rule enabled" does not prove data sources are still active |
| **Alert without owner/runbook** | Gaps in the handling loop | An emailed alert does not guarantee a response |
| **Retest closure rate** | Findings remediated and re-verified | Closed ticket does not mean it was re-tested |

A rising alert rate may reflect more violations, **better coverage**, newly enabled log sources, or noisy rules. Do not treat low alert counts as proof of safety without baseline data and sensor health checks.

## 8. Distinguishing Design, Implementation, and Operating Effectiveness

In security assurance, a detective control typically needs at least three layers of evidence.

| Assessment Layer | Question | Typical Evidence |
|---|---|---|
| **Design effectiveness** | Are the rule, data sources, logic, scope, and workflow fit for the scenario? | Risk mapping, detection use-case design, event schema review, runbook |
| **Implementation** | Are the exact rule/source/routing actually deployed in the running environment? | Rule config/version, collector config, source inventory, routes, on-call roster |
| **Operating effectiveness** | When the condition occurs, does the control generate a signal, reach the right person, and get handled per criteria? | End-to-end tests, alerts/tickets, timings, triage/response outcomes, retests |

**Example:** A SIEM has a cross-tenant access rule (design), the rule is enabled (implementation), yet API v1 logs are missing and alerts route to an unstaffed queue. That constitutes **insufficient evidence of operating effectiveness**, even though a config screenshot shows the rule enabled.

### 8.1. Types of Testing to Combine

1. **Unit/logic tests:** Does simulated data matching conditions yield the right result? Are valid cases falsely flagged?
2. **Schema tests:** How are missing/malformed fields, different timezones, out-of-order, or duplicate events handled?
3. **Pipeline tests:** Real source emits event → collector → rule → alert → recipient within allowed latency.
4. **Coverage tests:** Are legacy/new APIs, batches, tenants, deployment regions, service accounts, and in-scope vendor paths covered?
5. **Failure/health tests:** Are stopped collectors, severed log streams, disabled rules, schema changes, or dropped connections detected?
6. **Triage/response tests:** Does on-call receive, classify, retrieve evidence, and escalate per runbook?
7. **Regression tests:** When rules, apps, feature flags, vendors, or platforms change, are key scenarios re-run?

Do not run simulated attacks or alter real transactions in production without approval and safeguards. **Identifiable test events, isolated environments, synthetic transactions, or tabletop exercises** may be used, provided what was proven and what was not are clearly documented.

### 8.2. Testing Non-Alerting Cases

Testing false positives keeps alerts operational:

- Refund beneficiary edited **before approval** or **re-approved under a new version**.
- Admin modifies permissions under an approved change request, within valid scope and window.
- System reprocesses the **same event ID**, not a new transaction.
- Late-arriving data, monitored replay jobs, and documented maintenance workflows.

However, **whitelists** must not swallow all behavior from an account or subnet labeled "trusted." Every suppression requires **an owner, rationale, scope, expiration date, and review evidence**.

### 8.3. Testing Missed Detections

To uncover false negatives, create **controlled scenarios where conditions are known to occur and independent observation exists**:

- Events originating from API v1 path bypassing shared logging middleware.
- User edits beneficiary via a background job rather than the UI.
- Payload is processed twice with **different eventIds** regenerated by retries/gateways.
- Rule relies on old field names while a new release changed the schema.
- Collector drops 10 minutes of data during queue overload.
- Admin account alters log permissions to hide activity.

If the control fails to detect, file a finding for the corresponding **data source, logic, scope, or routing**—do not solve it merely by raising thresholds.

## 9. Protecting Trustworthiness of Audit Logs and Detection Evidence

Detective controls live by **observability**. When logs are untrustworthy, calculating MTTD or confirming events becomes ambiguous.

### 9.1. Log Protection Principles

- **Authorization:** Application accounts should typically only append via permitted mechanisms, without arbitrarily editing/deleting stored evidence.
- **Separation of duties:** Log storage and access controls should prevent the same subject from both causing an event and wiping all evidence.
- **Time reliability:** Use proper time synchronization; retain both event time and ingest time when needed.
- **Integrity:** Control modification/deletion, audit admin operations, and apply integrity verification mechanisms suited to requirements.
- **Availability:** Check for dropped streams, latency, drops, queues, quotas, and investigative retrieval capability.
- **Confidentiality protection:** Mask PII/secrets, classify, restrict access, encrypt, and apply appropriate retention.
- **Traceability:** Event IDs, correlation IDs, schema versions, and trusted origin metadata for cross-checking.

Full sensitive payloads do not need to enter logs for investigation. Often **identifiers, minimized/classified values, necessary before/after fields, protected snapshots, and authorized references to source data** suffice.

### 9.2. Detecting Disabled Monitoring

A monitoring system must monitor itself, for example:

| Situation | Detection Measure |
|---|---|
| No audit logs received despite active service traffic | Heartbeat / expected-event-volume check against baseline |
| Collector disconnected or queue full | Pipeline health metrics, dead-letter/error counters, and alerts |
| Rule disabled, suppression edited, or alert route altered | Rule config audits, change reviews, and admin alerts |
| Schema change causes parse failures | Parse error rate, missing-field alerts, contract tests |
| Event/ingest lag increases | Measure event-time lag, flag degraded coverage |
| Log store / read permissions modified | Access reviews and auditing of log administration operations |

A system may need health checks **separate** from the monitored pipeline itself to avoid a single common failure wiping out both data and health alerts.

### 9.3. Appropriate Retention

Log retention periods must be based on **investigative needs, detection latency, risks, obligations, and data classification**—not a single arbitrary number across all organizations. When legal holds or incident investigations apply, retention/deletion must follow authorized mechanisms. Conversely, retaining sensitive logs indefinitely creates additional security and privacy risks.

## 10. Triage and Response Process: An Alert Is Not Yet a Conclusion

An alert is a **signal requiring verification**, not proof of a violation on its own. Typical flow:

```mermaid
flowchart TD
    A["Alert with rule ID,<br/>system, and correlation ID"] --> B["Acknowledge / intake,<br/>check signal quality"]
    B --> C{"Event in scope<br/>and sufficient evidence?"}
    C -- "No" --> D["Enrich data,<br/>record limits / tuning"]
    C -- "Yes" --> E["Triage: type, severity,<br/>impact, scope"]
    E --> F{"Need to trigger<br/>incident response?"}
    F -- "Yes" --> G["Incident commander /<br/>authorized containment"]
    F -- "No" --> H["Finding / operational<br/>action per policy"]
    G --> I["Preserve evidence, investigate,<br/>remediate, retest"]
    H --> I
    D --> J["Update detection rules<br/>and coverage"]
    I --> J
```

### 10.1. Minimum Requirements for a Useful Alert

- **Control ID and rule version**, signal type, threshold/condition triggered.
- **Target and timing:** System, environment, event time, ingest time, target/tenant appropriately masked for sensitive data.
- **Correlation:** Related events, correlation ID, log sources, and retrievable evidence.
- **Priority:** Based on risk and state, not solely anomaly score magnitude.
- **Recipients:** Responsible team, on-call channel, runbook, and escalation criteria.
- **Limitations:** Missing sources, insufficient permissions, or delays?

### 10.2. Triage Must Establish Ground Truth

For example, on a "beneficiary changed after approval" alert, the on-call team must:

1. Verify the order and original approval status from a trusted source.
2. Identify who edited it, with what permissions, and whether it was a legitimate change with fresh approval.
3. Check whether the worker already paid out, to whom, and if related orders exist.
4. Reconcile against partner logs and ledger state if authorized.
5. Classify: **test/synthetic**, legitimate behavior, control failure, suspected fraud, or insufficient evidence.
6. Trigger response/recovery or additional checks within scope and authority.

**Do not automatically penalize accounts or reverse refunds** solely from an unverified rule if procedures, consequences, and decision authority do not permit it. Where emergency automated responses are needed, impact-limiting safeguards and policy approvals must be in place.

### 10.3. Collaborating Across Roles

| Role | Typical Responsibilities |
|---|---|
| **Business/data owner** | Define which events cause harm, data/financial impact severity |
| **Risk owner** | Own scenario risk, prioritize remediation, and decide/escalate per authority |
| **System owner** | Define scope and dependencies, coordinate controls, evidence, and remediation |
| **Control owner / detection engineer** | Design rules, telemetry sources, operate, test, and tune |
| **Application / platform owner** | Ensure reliable events, fix log schemas, integrate pipelines, and patch code/config |
| **SOC / on-call analyst** | Receive, triage, and verify alerts, trigger escalations |
| **Incident commander / response team** | Lead response when activation criteria are met |
| **Security assurance / QA** | Assess design/effectiveness, test, review evidence, and retest |
| **Internal audit** | Independently assess compliance within assigned scope and objectives |

**Clear responsibility boundaries** are especially critical for cross-team controls: the logging platform may be the control owner for the collection pipeline, while the application team owns **completeness of business events**. One cannot infer from a "healthy" logging dashboard that all sensitive application events were actually emitted.

## 11. Proving a Detective Control Satisfies Security Assurance

### 11.1. Mandatory Traceability Chain

An assurance conclusion should be traceable through:

```text
Asset / security objective
  -> Risk scenario and event to detect
  -> Detection requirement, Control ID, and owner
  -> Event source, rule, threshold, routing, runbook
  -> Deployment build / environment / period
  -> Test cases and evidence (trigger + no-trigger + health)
  -> Actual or controlled synthetic alert/triage/response
  -> Finding, remediation, and retest
  -> Conclusion with limitations + reassessment schedule
```

### 11.2. Requirement – Control – Evidence Matrix

| Requirement | Verification Goal | Design/Implementation Evidence | Effectiveness Evidence |
|---|---|---|---|
| `DET-REFUND-01` | Detect execution deviating from approved record | Event schema, rule version, owner, routing | Mismatch tests, alerts, tickets, triage outcomes |
| `DET-IAM-02` | Detect out-of-process admin privilege grants | IAM event mapping, policy change-monitoring | Controlled grant test, alerts, authorization reviews |
| `DET-EXPORT-03` | Recognize data downloads/exports outside behavior or permission model | Audit events, object limits, rules/thresholds | Role tests, download volumes, alerts, and false-positive checks |
| `DET-CLOUD-04` | Detect drift on in-scope buckets/KMS/network | Asset inventory, IaC baseline, config event sources | Authorized change simulation, findings, config restoration verification |
| `DET-LOG-05` | Detect audit pipeline log loss or parse errors | Expected volume, heartbeats, health rules | Synthetic log failure tests and alerts to on-call |
| `DET-PAY-06` | Detect duplicate payments via reconciliation | Business invariants, partner sources, reconciliation | Replay tests, successful reconciliation, and discrepancy handling |

### 11.3. Claim–Argument–Evidence Conclusion Example

> **Claim:** Within the scope of production Refund API and Payment Worker for the specified release, executions with a beneficiary or version differing from the approved record will generate alerts per current testing criteria.
>
> **Argument:** Approval and execution events carry identifiers/versions; the pipeline delivers complete signals to the comparison rule; alerts route to on-call staff; health checks detect loss of event sources.
>
> **Evidence:** Event schema and rule version reviews, mismatch and valid-case test results, event-stream interruption test, alerts/tickets with timestamps, deployment records, triage records, and retest results.
>
> **Limitations:** Legacy manual payout paths and alerts when vendors report results past the delay window have not been verified; these paths require separate assessment plans.

A claim must state **precisely what was tested**. If logs merely contain indicators without evidence of routing/triage, one can conclude "logged" but not "detected and handled in a timely manner."

### 11.4. Audit Verification Package

A control evidence package should state:

1. Control ID, risk scenario, objective, and applicable policy clauses.
2. Telemetry sources and scope, data lineage, schema version, known blind spots.
3. Reviewed rule expression/logic, change process, and suppression history.
4. Deployed version, timestamp, environment, rule enabled/routed to proper owner.
5. **True-positive, false-positive, delayed/duplicate, and failure/health** test suite.
6. Controlled test inputs, expected/actual results, alert IDs, timestamps, and investigation outcomes.
7. Findings and handling/remediation/retests with accountable owners.
8. Conclusion and limitations, confidence level, and reassessment timing.

This package enables auditors to **independently verify**, rather than merely trusting a dashboard screenshot showing "All rules enabled."

## 12. Continuous Assurance: Sustaining Post-Release Effectiveness

### 12.1. Changes That Degrade Detection

- Changes to **event schemas**, field names, sources, or correlation ID generation.
- Adding API v2, background jobs, tenants, vendors, or environments from which rules do not yet collect logs.
- Alterations to collector/IAM configs, retention, routing, or alert suppressions.
- On-call roster ownership changes, broken alert channels, or outdated runbooks.
- Raising thresholds due to "too many alerts" without preserving rationale, tests, and approvals.
- Pipeline failures without health alerts.
- Business workflows evolving so previously "anomalous behavior" becomes normal or vice versa.
- Data volume growth hitting ingest caps, slowing processing, or dropping events.

### 12.2. Recommended Operating Cycle

```mermaid
flowchart TD
    A["Risk scenarios /<br/>detection coverage"] --> B["Design rules, events,<br/>and owners"]
    B --> C["Deploy, run authorized tests,<br/>and verify routing"]
    C --> D["Operate, triage,<br/>respond, and audit trail"]
    D --> E["Measure quality:<br/>latency, FP/FN, health"]
    E --> F{"Gaps or<br/>system changes?"}
    F -- "Yes" --> G["Findings, tuning,<br/>fix sources, and retest"]
    G --> B
    F -- "No" --> H["Assurance reporting<br/>and periodic reviews"]
    H --> A
```

### 12.3. Tuning Principles

When a rule produces excessive alerts:

1. Analyze **which alerts are false**, why, and by source and context.
2. Try improving accuracy by **correlating additional signals** or business conditions rather than simply raising thresholds.
3. Assess the risk of introducing **false negatives** from the change.
4. Record **rationale, approver, rule version, before/after tests, and review expiry**.
5. Add regression tests for key scenarios; monitor shifts in alerts and telemetry.

**Never disable a critical rule just to make dashboards look cleaner.** If temporary suppression is needed for an operational incident, obtain proper approval, establish compensating monitoring, set an expiration date, and assign an accountable owner.

### 12.4. Events That Must Trigger Reassessment

Reassessment is not purely calendar-driven. Key triggers include: **architecture, permission, or business workflow changes; API updates; new vendors; incidents; critical findings; log/collector/rule changes; telemetry loss detection; expired exceptions; or shifts in risk appetite**.

System owners and control owners need a mechanism to communicate changes from development/operations to detection engineering to prevent "rules still enabled while no longer listening to the right events."

## 13. Comprehensive Scenario: Alerts Exist, Yet Wrong Payouts Go Undetected

A refund service has user authentication, RBAC, a payment worker, and centralized logging. Security reported "alerts enabled for every beneficiary modification." A month later, bank reconciliation revealed several orders had been paid to beneficiaries not matching approved records.

Investigation showed:

1. The frontend emitted audit events when users changed beneficiaries in the UI, but a **legacy batch import job** updated the DB directly without emitting the same event.
2. The rule only compared **UI change events**, never comparing **approved records against execution outcomes**.
3. Some events reached the SIEM past the correlation window and were dropped.
4. Alerts were sent to an email list for a team whose on-call rotation had changed, with no acknowledgment tracking.
5. Dashboards reported "all rules enabled," yet **no end-to-end tests existed after worker changes**.

### 13.1. Gap Analysis

| Gap | Failure Layer | What Must Be Added |
|---|---|---|
| Batch job emits no event | **Coverage / event source** | Business-layer audit events covering all update paths; appropriate DB reconciliation measures |
| Rule only watches UI | **Detection design** | Compare trusted approval record with execution outcomes and independent reconciliation |
| Late-arriving events | **Pipeline/correlation** | Event-time handling, appropriate lateness windows, late-arrival tests |
| Alerts sent to unstaffed email | **Routing/response** | On-call ownership, ack/escalation tests, and runbooks |
| Relying solely on "rule enabled" | **Assurance evidence** | Trigger/no-trigger/health tests, tracing alert→ticket→response |

### 13.2. Fixing the System Through Prevention and Detection

**Prevention:** Bind approvals to versions/snapshots; validate at the worker prior to payout side effects. Do not leave the UI as the sole rule-enforcing layer.

**Early detection:** Generate trustworthy events when approved data changes and upon execution; correlate on business ID/version; verify batch/retry scope.

**Outcome detection:** Reconcile actual payout sources with approvals and transaction ledgers; alert on discrepancies within accepted latency.

**Telemetry protection:** Alert on log drops, parse errors, rule suppressions, ingest overload, and misrouting.

**Assurance:** Test authorized scenarios across UI, API, batch, and retries; measure `t_event → t_alert → t_ack`; record test results, alert IDs, tickets, and remediation evidence.

### 13.3. How Should Conclusions Be Phrased?

Before remediation, an appropriate conclusion is:

> In the tested release, the system logs certain beneficiary changes from the UI. There is insufficient evidence that the control detects all cases where execution mismatches approval, particularly via legacy batch jobs, late-arriving events, and routing workflows. These gaps are recorded as findings with owners and remediation plans.

After remediation, conclusions may cover only the **tested flows, environments, builds, and latencies**. Do not claim "100% of fraud events will be detected" without demonstrating full path coverage and adversary modeling.

## 14. Common Mistakes

| Mistake | Why Is It Wrong? | Improvement |
|---|---|---|
| "We have a SIEM/SOC, so we have effective detective controls" | Tools do not guarantee proper scope, rules, and response | Map risk scenario → detection use case → evidence |
| Counting logs as incidents | Logs may represent denied requests, duplicate events, or valid behavior | Define event milestones and classification criteria |
| Treating post-event alerts as prevention | Initial damage may have already occurred | Separate detection, prevention, and impact reduction |
| Monitoring only main UI/API paths | Misses batch jobs, retries, exports, CI/CD, and vendors | Review complete data flows and component inventories |
| Logging without protecting against edits/deletions | Actors causing events can cover their tracks | Access controls/separation of duties and integrity tests |
| Rule enabled with no recipient | Fails to translate signals into action | Test routing, on-call, acknowledgment, and escalation |
| Disabling rules due to high alert volume | Creates unassessed risk blind spots | Tested, approved tuning; time-bound suppressions |
| Assuming no alerts means safe | Telemetry may be lost or rules may miss events | Health checks, negative tests, coverage reviews |
| Claiming 100% recall from a few real alerts | Total FNs outside observation scope are unknown | State labeled test sets and limitations |
| Testing only detection data without testing response | Control fails to deliver required risk reduction | Test end-to-end and measure time to triage/containment |
| Using screenshots as operational evidence | Lacks build, timestamp, context, and test outcomes | Maintain traceable evidence records |
| Logging full sensitive payloads | Creates a new data-leakage surface | Data minimization/masking, access controls, and retention |

## 15. Practice Exercises

### Exercise 1 — Designing a Detector for a Risk Scenario

An e-commerce platform lets support staff change shipping addresses after an order is locked. Data can be updated via the support UI or through batch uploads.

**Task:** Write a detector specification containing **risk scenario, event to detect, telemetry sources, correlation ID, trigger conditions, legitimate false positives, owner, time thresholds, routing, test cases, and evidence**. Include at least one log-loss condition requiring an alert.

**Hint:** Distinguish "an address changed" from "an address was changed outside the approval process and used for delivery." Pick the event milestone matching the detector's goal.

### Exercise 2 — Assessing Evidence Quality

The platform team submits two screenshots: "SIEM rule ENABLED" and "log ingestion 100%" for one day. The system has three APIs and one batch worker; the latest audit did not inspect the batch path.

**Task:** Identify **at least six questions** security assurance must ask before concluding effectiveness. Design trigger, no-trigger, and health tests; specify the scope limitations that must appear in the report.

**Hint:** Focus on event schemas, production versions, emission paths, latency, alert routing, retests, and trustworthiness of ingestion numbers.

### Exercise 3 — Computing Precision and Recall on a Labeled Set

A controlled test includes 40 scenarios genuinely meeting detection conditions and 60 scenarios that do not. The rule produces **30 true positives**, **10 false negatives**, **12 false positives**, and **48 true negatives**.

**Task:** Calculate precision and recall and explain their meaning; explain whether these rates can support claiming production will detect 75% of all future attacks.

**Hint:**

```text
Precision = 30 / (30 + 12) ≈ 71.4%
Recall    = 30 / (30 + 10) = 75%
```

Conclusions reflect only the **known labeled test set**; representativeness, drift, and out-of-scope paths must be evaluated before generalizing.

### Exercise 4 — Assigning Roles and Handling Decisions

A detector spots a service account granted decryption access across multiple tenants. Operations proposes disabling the rule for two weeks to avoid alerts; the risk owner has not been consulted.

**Task:** Assign roles for **system owner, control owner, on-call, IAM owner, risk owner, and exception approver**. Propose noise-reduction steps without creating blind spots, evidence to retain, and reassessment conditions.

**Hint:** Modifying suppressions can increase risk; decisions require assessment, expiration, compensating controls, authorized approval, and retesting.

### Exercise 5 — Writing an Assurance Claim

A public-bucket detection rule was deployed across two cloud accounts; a third account storing sensitive backups is out of scope due to missing configuration-read permissions.

**Task:** Write an appropriate **claim–argument–evidence–limitations** statement, draft a finding for the out-of-scope area, and outline steps to add detection/assurance. Explain why passing tests on two accounts does not permit concluding "no public buckets exist across the organization."

## 16. Checklist for Verifiable Detective Controls

- **Scenario:** Are assets, objectives, events, and assessment periods clearly defined?
- **Purpose:** What does the control detect; does it prevent initial events or only reduce impact?
- **Coverage:** Are all in-scope APIs, batches, queues, vendors, tenants, environments, and versions identified?
- **Telemetry:** Do events carry trustworthy fields, timestamps, correlation IDs, and traceability?
- **Monitoring health:** Are broken collectors, schema drift, missing logs, disabled rules, and anomalous suppressions detected?
- **Logic:** Are trigger/no-trigger criteria, duplicate/late-event handling, and uncertainty clearly documented?
- **Effectiveness:** Have TP/FP/FN, latency, and end-to-end results been tested appropriately?
- **Response:** Do alerts have owners, on-call staff, runbooks, acknowledgments, escalations, and remediation privileges?
- **Evidence:** Is there linkage across risk → control → rule/config → build/env → test/alert → ticket → remediation/retest?
- **Privacy:** Are excess secrets/PII kept out of logs? Who can read, edit, delete, and for how long are logs retained?
- **Governance:** Are risk owner, control owner, system owner, and exception approval authority clear?
- **Continuity:** Do changes/releases, incidents, telemetry loss, and audit findings trigger control reviews?

**Key takeaway:** A detective control is not simply "enabling alerts." It is the **capability to accurately detect a risk event within a defined scope and timeframe, backed by reliable data and an accountable response workflow**. In **security assurance**, a detective control is considered effective only within the scope verified by **rules, telemetry, tests, alerts, triage, audits, and remediation evidence**, and must be reassessed whenever the system changes.
