# Monitoring Anomalous Behavior

A system can pass all functional tests and still be exploited through valid accounts, misconfigurations, API abuse, or out-of-process operations. Therefore, in secure design, it is necessary to determine early **which behaviors must be observed**, **what is considered anomalous**, **who will receive the signal**, and **how the operations team can verify and respond**.

This lesson belongs to the **Observability** topic of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The focus is on building anomalous behavior monitoring into the architectural design: identifying trust boundaries, restricting permissions for collecting and processing data, reducing the attack surface, defending in depth, and handling errors safely. Anomaly detection is a supplementary monitoring layer; authentication, authorization, and access control checks must still be enforced directly at the authoritative points.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish between anomalous behavior, security events, and confirmed incidents; avoid equating an alert with an attack.
2. Select signals from logs, metrics, traces, and audit events to observe high-risk behaviors at trust boundaries.
3. Design detection rules based on context, baselines, and multi-signal correlation; understand the limitations of fixed thresholds and statistical models.
4. Build alerting, investigation, and response workflows with clear ownership, auditability, and no sensitive data leakage.
5. Evaluate trade-offs between coverage, operational cost, privacy, availability, and false positive risk.

## 2. Understanding Anomalies Correctly

**Normal behavior** is the pattern of activity expected by the system within a specific context: user group, role, function, time window, deployment version, and business phase. **Anomalous behavior** deviates from that expectation. **Suspicious activity** is an anomaly with additional indicators related to abuse or policy violation. A **security incident** requires evidence and a verification process, and must not be inferred solely from a single number exceeding a threshold.

For example, a five-fold increase in login requests may result from a marketing campaign, an application bug retrying requests automatically, or a password-guessing attack. Conversely, an attacker using a stolen login session may generate very few requests and never cross volume thresholds. Therefore, monitoring design must answer both questions: *Is the behavior unusual?* and *If so, what risk is that difference associated with?*

| Concept | Core Question | Example | Appropriate Action |
| --- | --- | --- | --- |
| Event | What happened? | A user calls the data export API | Record a structured event |
| Anomaly | What deviates from expectation? | Export count rises sharply compared to peers in the same role | Enrich with context, evaluate |
| Suspicious activity | Is it linked to an attack path? | Exporting data after creating a high-privilege token from an unfamiliar device | Generate an alert and investigate |
| Confirmed incident | Is there evidence that security has been compromised? | A token was compromised and data was downloaded without authorization | Trigger the incident response process |

There is no single baseline for all users or all services. Applying the same threshold to administrators, service accounts, new users, and enterprise users often leads to missed detections or alert fatigue.

## 3. Start from Assets, Trust Boundaries, and Abuse Cases

Before choosing monitoring tools, map out where behavior can cause harm. Every point of risk should be tied to a **security decision** of the system and the **evidence** needed to evaluate that decision.

| Boundary or Asset | Primary Control | Behavior to Observe | Evidence to Store |
| --- | --- | --- | --- |
| Internet → API gateway | Authentication, rate limiting, input validation | Endpoint probing, spikes in `401`/`403`, calling prohibited APIs | Normalized route, outcome, verified identity, network labels |
| Identity provider → application | MFA, session management, token policies | Consecutive failures followed by successful login, creating multiple tokens | Event type, authentication method, session, device, and trust level |
| Application → admin API | RBAC/ABAC, least privilege | Out-of-process privilege escalation, unusual use of sensitive permissions | Principal, before/after permissions, approval source, outcome |
| Application → sensitive data | Object-level access control, export limits | Scanning many records, bulk downloads, reading data out of scope | Data category, record count, authorized scope, authorization decision |
| Service → service | mTLS, service identity, network policies | Calling never-before-seen destinations, misusing service identity | Workload identity, source/destination, policy decision, trace ID |
| CI/CD → production environment | Separation of duties, change approval | Disabling controls, modifying policies or audit settings | Human/bot actor, before/after diff, commit, and ticket |

A useful technique is to write an **abuse case** before writing rules: "If an attacker compromises a support agent's session, how can they access customer accounts? What trail will the system generate? Would that trail be missing when requests are denied or fail?" Abuse cases help distinguish security signals from general operational metrics.

In particular, **denied actions** must also be observed. Logging only successful operations loses evidence of permission probing, ID enumeration, or attempts to cross trust boundaries. At the same time, do not log secrets just to support investigation.

## 4. Designing Observability Directly into Processing Flows

### 4.1. Four Complementary Signal Sources

- **Security/audit events** record critical decisions: authentication, authorization, permission changes, data exports, key creation, and configuration updates. These are typically the primary source of evidence.
- **Structured application logs** add context about requests, errors, callers, and processing steps. Inconsistent free-form logs are hard to correlate.
- **Metrics** show rates, velocities, and deviations: login failure counts, authorization denial rates, exported data volumes, and request counts per endpoint. Metrics help spot trends but are usually insufficient to identify the actor.
- **Distributed traces** link steps across multiple services to trace origin and impact. Traces may be sampled, so critical audit events must be recorded independently of trace sampling decisions.

Reference flow:

```mermaid
flowchart LR
    C[Client or workload] --> G[Gateway]
    G --> A[Application service]
    A --> I[Identity system]
    A --> D[(Data store)]
    G --> E[Security events]
    A --> E
    I --> E
    D --> E
    E --> P[Collector and schema validation]
    P --> Q[Access-controlled event store]
    Q --> R[Detection and correlation rules]
    R --> N[Contextualized alerts]
    N --> S[Investigation and response]
    S --> T[Tune rules and controls]
    T --> R
```

The telemetry collection and storage layer is a **new trust boundary**: data from applications may be forged or contain user-controlled content. The collector must authenticate senders, validate schemas, enforce size limits, deduplicate, and enforce access policies. Every field extracted from a request must be treated as data, never as an instruction for log processors, queries, or dashboards.

### 4.2. Event Contract

An event should answer: *who* performed it, *what* they did, *on which object*, *when*, *where in the architecture*, *how the system decided*, and *what the related trail is*.

Illustrative JSON example for an access-denied event:

```json
{
  "schema_version": "1.0",
  "event_id": "evt_7f2b9",
  "occurred_at": "2026-12-03T03:20:41Z",
  "observed_at": "2026-12-03T03:20:42Z",
  "environment": "production",
  "service": "customer-api",
  "event_type": "authorization.decision",
  "actor": {
    "principal_id": "usr_pseudonymous_8a4",
    "principal_type": "human",
    "role": "support_agent"
  },
  "action": "customer.export",
  "resource": { "type": "customer_dataset", "classification": "restricted" },
  "decision": "deny",
  "reason_code": "POLICY_SCOPE_MISMATCH",
  "request_id": "req_42e91",
  "trace_id": "3fa85f64b5ac4a5c9e2a1d8c1321afc4",
  "source_zone": "external",
  "client_context": { "device_trust": "unknown" }
}
```

This is sample data, not a mandatory format for any specific platform. A real system must define schema contracts, allowlisted values, versioning, and policies for removing or masking sensitive data. Stable reason codes (`reason_code`) should be used instead of arbitrary error messages so queries remain reliable.

The `event_id`, `request_id`, and `trace_id` fields serve three distinct purposes: identifying a single event, identifying a single request, and linking a processing chain. For asynchronous operations, add a correlation ID across queues or workflows. Timestamps should use UTC; store the time the event occurred separately from the time the collector received it to determine latency, late-arriving events, and clock skew.

### 4.3. Identity Must Be Verified Before Attaching to Events

Only attach `actor.principal_id` from an identity verified by an authoritative component. Do not treat client-supplied headers as the basis for concluding who performed an action. For service accounts, record the workload identity explicitly; for tasks acting on behalf of a user, distinguish the *executing service*, the *requesting user*, and the *delegated permissions*.

For example, a worker processing a data export request may run under a service account. If the event only records `actor=export-worker`, investigators will not know who initiated the task. The event must link back to the initially authenticated request and its corresponding authorization decision, without blindly trusting unsigned or unverified delegation metadata.

## 5. Building Context-Aware Baselines

A fundamental detection approach is comparing the current observed level against the expected level for a peer group. A baseline can be a business rule, an operational threshold, historical statistics, or a combination of these.

### 5.1. Segment Before Comparing

Consider the following dimensions when sufficient data is available and aligned with risk:

- Principal type: end user, admin, system account, automated workload.
- Role and permission scope: support agent, finance, operations; export permission vs. read-only.
- Function: login, administration, lookup, data export, configuration change.
- Environment and context: production/staging, business hours, workdays, maintenance windows, release rollouts.
- Access source: managed vs. unknown device, internal vs. external network zone; do not assume an IP address corresponds 1-to-1 with a person.

If segments are too small, sparse data makes baselines unstable. If segments are too broad, dangerous operations can be masked by normal traffic. For new accounts or new features without sufficient history, apply **fixed policy-based rules** and mark statistical estimates as low-confidence.

### 5.2. Common Detection Techniques

| Technique | Idea | When Useful | Limitations |
| --- | --- | --- | --- |
| Absolute threshold | Alert if a count or value exceeds an allowed limit | Clear policy limits, such as key creations within a short window | Does not adapt to legitimate fluctuations |
| Ratio over total | Compare failures to total requests instead of counting failures alone | Varying traffic levels across services | Small sample sizes produce large swings |
| Sliding window | Count or aggregate over the last 5, 15, or 60 minutes | Detecting bursts and unusual growth rates | Prone to duplicate alerts when windows overlap |
| Seasonal baseline | Compare against the same hour/day from previous weeks | Systems with diurnal cycles or scheduled campaigns | Requires sufficient history and handling of holidays and product changes |
| Robust statistics | Use median and median absolute deviation (MAD) | Data with rare spikes where averages break down | Unsuitable if samples are too few or distributions shift abruptly |
| Event-chain correlation | Link multiple steps representing an attack hypothesis | Unfamiliar login → privilege escalation → data export | Depends on correlation IDs, event quality, and event latency |

For example, consider hourly calls to a data export API: on comparable workdays, an account normally makes 0–2 calls; today it makes 30. This is a clear anomaly, but before escalating the alert, check the role, approved workflows, actual number of exported records, and login session details.

A simple formula, *for illustration only*, for a normalized deviation score is:

```text
anomaly_score = (observed - expected) / max(scale, epsilon)

observed : value in the current window
expected : baseline for the corresponding segment and time window
scale    : variability estimated from historical data
epsilon  : small positive value to avoid division by zero
```

A high score does not automatically prove an attack. Thresholds must be set based on impact and tested against historical data. With sparse data, do not rely solely on this formula; policy rules and reliable correlated signals are often more valuable.

### 5.3. Guarding Against Baseline Drift

Baselines can be skewed by deployments, policy changes, business events, or prolonged attacker activity. Sustained activity must not be treated as normal automatically. Track changes by version, preserve reviewed reference datasets, and periodically check for stale or ineffective rules (rule drift). Do not train or tune thresholds automatically on unvalidated data, especially during an active incident.

## 6. From Risk Hypotheses to Detection Rules

Every rule needs an **objective**, **inputs**, **trigger conditions**, **controlled exceptions**, an **owner**, and a **verification method**. Do not start with "detect everything unusual": a vague scope is very hard to evaluate.

### 6.1. Scenario A: Password Guessing and Session Hijacking

Hypothesis: an attacker tries multiple credentials, then succeeds in logging in and uses sensitive functions from an unfamiliar context.

Signals:

1. Multiple `authentication.failure` events within the same 5-minute window, grouped by account or an appropriate source indicator.
2. A subsequent `authentication.success` belonging to the same suspicious sequence.
3. The new session has low device trust, changes authentication method, or performs sensitive actions.

*Pseudocode* configuration example, not ready-to-run syntax for a specific SIEM:

```yaml
rule_id: AUTH-ABUSE-001
title: Successful login after unusual failure sequence
window: 5m
group_by: [principal_id]
signal_a:
  event_type: authentication.failure
  count_gte: 10
signal_b:
  event_type: authentication.success
  occurs_after: signal_a
context_boost:
  - device_trust == unknown
  - privileged_action_within == 10m
dedup_key: [rule_id, principal_id]
action: alert_for_investigation
```

The threshold of 10 is illustrative only and must be calibrated against real data and policies. Do not group solely by IP: NAT, proxies, and shared devices can make many legitimate users appear as a single source. A distributed source may also test passwords slowly across many accounts; add views across account ranges, devices, client types, and longer windows. Combined signals must link the exact identity and event ordering, avoiding false matches across two independent users.

### 6.2. Scenario B: Privilege Abuse

Hypothesis: a compromised account or a buggy automated process granted permissions beyond the required scope.

Sequences to observe include `role.grant`, `policy.update`, `service_account.key.create`, `audit.configuration.disable`, and the use of sensitive permissions immediately after changes. When administrative privileges are granted outside approved change windows, prioritize checking the approval source, executing account, before/after permissions, and immutable logs. A **syntactically valid** grant command can still violate process or least-privilege requirements.

Here, permission-change events carry higher value than CPU or latency metrics. High-priority alerts should fire when audit logging is disabled or telemetry export paths are modified without authorization, because losing visibility may be part of an attack chain.

### 6.3. Scenario C: Unusual Data Access and Export

Hypothesis: an account authorized to read part of a dataset scanned or downloaded data beyond job needs.

Signals may include the number of unique objects accessed, returned data volume, read-to-modify ratio, scope of customer cohorts, pagination velocity, export operations, and destinations. These must be compared against **authorized permissions**, **role**, and **business purpose**, not just request counts.

For example, a support agent normally views a few records per shift; suddenly one session reads thousands of records and creates an export file after a device change. Tracing helps identify the involved APIs and resources; the audit event only needs to record the data category and count, not the record contents in the monitoring system.

For network signals, outbound byte spikes may be caused by scheduled backups or legitimate synchronization. Only raise priority when corroborated with destination, data type, permission changes, timing, and authorization policy.

### 6.4. Scenario D: Anomalous Service-to-Service Activity

A workload that normally only calls `inventory-api` suddenly starts calling `admin-api` under a new service identity. This could be a misconfiguration, a legitimate deployment change, or lateral movement. To distinguish them, record the verified service identity, network boundaries, call destination, policy decision, and link to deployment version. Calls denied by the service mesh or API authorization layer must also be counted and correlated by source.

## 7. Correlating Multiple Signals to Increase Confidence

A single indicator usually has low precision. Building sequence-based detections helps explain why an alert fired and reduces false positives.

```mermaid
flowchart TD
    A[Login from unfamiliar context] --> B{Additional risky behavior?}
    B -- No --> C[Store evidence, continue monitoring]
    B -- Yes --> D[Modify permissions or create sensitive token]
    D --> E{Unusual data access?}
    E -- No --> F[Investigation-level alert]
    E -- Yes --> G[High-priority alert]
    G --> H[Verify identity, permissions, business request]
    H --> I{Incident confirmed?}
    I -- Not yet --> J[Continue gathering evidence]
    I -- Yes --> K[Trigger incident response workflow]
```

Correlation requires **time bounds** and **reliable join keys**. `request_id`, `principal_id`, `session_id`, and `workload_id` have different meanings; they must not be mixed arbitrarily. Policies must also define how to handle late-arriving, duplicate, and incomplete events. If only aggregated metrics are available without a basis to identify the subject, the alert must state that uncertainty explicitly.

To prioritize alerts, evaluate dimensions such as asset sensitivity, principal privilege level, number of controls bypassed, number of independent confirming sources, behavioral novelty, and blast radius. Scoring models should explain *why* an alert is high-severity, avoiding an opaque "risk score 93" with no supporting evidence.

## 8. Designing Alerts and Handling Workflows

### 8.1. A Useful Alert Must Be Actionable

Minimum fields:

- **What**: rule name, version, timestamp, and observed behavior.
- **Who/what is involved**: verified principal/workload, asset, service, environment, expected blast radius.
- **Why it is suspicious**: comparison threshold, event sequence, relevant policy, and confidence level.
- **Where to check**: references to raw events, traces, or pre-saved queries with access control.
- **Who handles it**: on-call team, priority, runbook, and escalation path on timeout.

Alert notifications sent via chat, email, or tickets must not contain tokens, passwords, raw customer data, or URLs with secrets. Investigation links must point to systems protected by authentication and authorization. Never treat log inputs as high-privilege automated commands.

### 8.2. Triage and Response

| Illustrative Priority | Situation | Action |
| --- | --- | --- |
| Informational | A minor deviation with no clear impact | Store and review in batches |
| Investigation needed | Multiple login failures followed by success from an unfamiliar context | Verify identity, source, and session; look for corroborating signals |
| High | Out-of-process sensitive privilege grant combined with unusual data access | Route to security on-call, consider containment actions per runbook |
| Critical | Clear evidence of active unauthorized access or unauthorized disabling of security telemetry | Trigger incident response and preserve evidence |

**Do not automatically lock all accounts** based solely on a statistical signal. Automated responses can become a denial-of-service vector if an attacker intentionally triggers alerts for other users' accounts. Lower-risk actions such as increasing event logging, requiring conditional re-authentication, or rate limiting may be appropriate in some systems; decisions must follow approved policies and user-impact assessments.

### 8.3. Example Runbook for a Suspicious Login Alert

1. Verify the triggering rule and check completeness and chronological ordering of the underlying events.
2. Cross-check the login session, device details, MFA type, and requests sharing the same verified identity.
3. Inspect subsequent activity: permission changes, token creation, sensitive API calls, data access.
4. Contact the responsible party per procedure to determine whether activity is legitimate or requires incident handling.
5. If abuse is confirmed, execute approved containment: revoke sessions, rotate credentials, isolate workloads, or block specific access paths; preserve evidence before clearing the investigation state.
6. Record the conclusion, root cause of any false positive, and updates to controls or detection rules.

## 9. Common Design Mistakes

| Mistake | Consequence | Design-Stage Fix |
| --- | --- | --- |
| Monitoring only system errors or CPU | Misses abuse of valid operations | Add security/audit events for access decisions |
| Not logging denied decisions | Misses permission probing and API enumeration | Selectively log `allow`/`deny` outcomes, protecting sensitive data |
| Trusting identity from client headers | Misattribution, log spoofing | Derive identity from verified authentication and propagation mechanisms |
| Using one threshold for the whole organization | False positives or missed subtle behavior | Segment by role, workflow, and time window; test thresholds |
| Relying solely on IP or geolocation | False positives on VPN/NAT users, misses spoofed devices | Correlate with identity, session, device trust level, and actions |
| Logging tokens and raw personal data | Creates new leak vectors and expands sensitive access scope | Minimize data, mask fields, restrict access and retention |
| Marking every alert high priority | On-call alert fatigue, delayed detection of real incidents | Rank by risk, deduplicate alerts, measure signal quality |
| Telemetry pipeline as a single point of failure | Blind spots when collector is overloaded or disabled | Add redundancy, bounded queues, telemetry-loss alerts, and pipeline health checks |
| Auto-tuning baselines during an active attack | Abusive behavior gradually becomes "normal" | Version baselines, review drift, and exclude anomalous periods |

## 10. Protecting the Observability System Itself

Security monitoring often holds sensitive metadata about user behavior, internal architecture, access rights, and critical assets. Secure design must apply security principles to the telemetry transport, storage, and analysis tools themselves.

### 10.1. Least Privilege and Data Minimization

- Collect only the fields required for detection objectives; never log access tokens, private keys, passwords, session cookies, or full sensitive payloads.
- Use protected stable identifiers or pseudonymous IDs when direct identities do not need to be exposed. Enforce an authorization workflow when decoding or cross-referencing identities is needed.
- Separate permissions for dashboard viewers, rule authors, collection-config editors, and storage administrators; audit access to sensitive monitoring data.
- Enforce retention, deletion, and sharing policies aligned with legal and organizational requirements, balancing investigative needs against privacy and cost.

### 10.2. Integrity, Provenance, and Resilience

Sensitive decisions require high-integrity audit events, such as append-only stores, controls over modification/deletion permissions, and integrity verification where appropriate. Encryption in transit and at rest protects confidentiality; by itself, it **does not prove** that an event was not altered by an actor with write access.

The pipeline must monitor itself: dropped event rates, source authentication failures, ingestion latency, queue depth, signal-loss duration, and logging policy changes. Alert whenever a critical source suddenly goes **silent**, because missing data does not mean no attacks are occurring.

If the collector is unavailable, handling must reflect criticality. Design bounded buffers, bounded retries, and deduplication-safe redelivery. For sensitive business decisions with mandatory audit requirements, the architecture must specify when to deny operations to prevent unauditable activity; do not mechanically apply a blanket policy that halts the entire system. Authorization decisions must remain safe even when the detection pipeline is disrupted.

### 10.3. Resistance to Signal Manipulation

Attackers may generate noise to mask real indicators, inject special characters to break dashboards, inflate storage costs, spoof metric labels, or attempt to poison baselines. Mitigations include schema validation, size limits, metric label cardinality caps, producer authentication, output encoding on display, and appropriate quotas. Never allow client-controlled fields to become unbounded metric labels.

## 11. Measuring Effectiveness, Not Just Alert Volume

A good monitoring system must detect important scenarios within a useful timeframe and help responders verify them quickly. An increase in alerts does not automatically mean better security.

| Metric | Meaning | Caveats |
| --- | --- | --- |
| Scenario coverage | How many critical abuse cases have testable signals and rules | Requires a prioritized scenario catalog, not just counting rules |
| Precision | Among triaged alerts, the fraction that genuinely required action | Depends on label quality and triage consistency |
| Recall | Among known or simulated attack scenarios, the fraction that triggered alerts | Hard to measure fully for rare real incidents; use controlled exercises |
| Mean Time to Detect (MTTD) | Time from when behavior occurred to when the system detected it | Requires consistent time anchors and clock-skew accounting |
| Investigation/response time | From alert firing to verification or containment | Depends on priority tiering and on-call staffing |
| Telemetry latency and loss rate | Does data arrive completely and fast enough to detect? | Track per source and critical event type |
| Duplicate/repeat alert rate | How many alerts reflect the same underlying situation | Helps reduce alert fatigue |

Hypothetical example: in one week there are 200 alerts, and after investigation only 24 required action. Precision on triaged alerts is `24 / 200 = 12%`. This indicates a need to review rule quality, thresholds, segmentation, and deduplication; it is not enough to conclude how many attacks were missed because there is no recall evaluation sample yet.

When evaluating a new rule, prepare representative datasets or simulations: normal peak-hour activity, maintenance days, known attack events, and safe synthetic sequences. Check detection capability, alert reasoning, cost impact, and explainability. After deployment, maintain a feedback loop from investigators to update rules under version control.

## 12. End-to-End Design Example: Customer Data Export Service

Suppose a system provides report exports for authorized employees. The security requirements are that employees may only export data within their scope of responsibility, operations must leave an investigative trail, and suspicious bulk behavior must be detected early.

**Step 1 — Identify boundaries and controls.** The gateway validates tokens, the service checks object-level permissions and data scope, the job worker uses a dedicated identity, and storage allows exports only to approved destinations. Adding monitoring does not replace any of these controls.

**Step 2 — Emit events at decision points.** The gateway records authentication outcomes; the authorization layer records `allow/deny` and reason codes; the service records `export.requested`; the worker records `export.started`, `export.completed` or `export.failed`, data category, record count, size, and the verified initiator. Steps are linked via a correlation ID.

**Step 3 — Formulate detection hypotheses.** Within a short window, the same principal creates significantly more export jobs than baseline, accesses records beyond assigned customer cohorts, or creates export jobs right after permission/session changes. Rules combine signals while accounting for scheduled periodic reports and special approvals.

**Step 4 — Alert with evidence.** The alert presents job and object counts against baseline, role, permission scope, request/trace references, and status of each export. Do not attach customer data files to notifications.

**Step 5 — Test and handle failures.** Exercise legitimate month-end closing exports, compromised-account export usage, and collector disconnection. Verify rules still work with late-arriving events; the service continues enforcing authorization and follows an explicit policy for audit-required operations when logging is unavailable.

**Step 6 — Evaluate and improve.** After each triage, record verification outcomes, measure detection latency and false positives, and update rules or primary controls when design gaps are found. Preserve change evidence so others can audit it.

## 13. Practical Exercise

### Scenario

A company has an admin API that modifies money-transfer limits. One night, the system logs an admin account successfully logging in from an unmanaged device, modifying a service account's permissions, and then that service account calling the limit-increase API multiple times. At the same time, the rate of `403` requests to an internal endpoint spikes. The application team reports a release occurred the same night.

**Tasks:**

1. Identify at least three trust boundaries and the controls that must be enforced at each boundary.
2. List the events, metrics, correlation IDs, and deployment change metadata needed for investigation.
3. Propose a time-windowed correlation rule; list at least two potential causes of false positives.
4. State the preliminary alert priority and the first three runbook steps. Distinguish suspicious activity from a confirmed incident.
5. Propose how to test the case where logs stop arriving from the admin service while still protecting authorization decisions.

### Reference Hints

Key boundaries may include client → IdP/API, admin → high-privilege API, service identity → limit API, and service → audit store. Needed signals include authentication, MFA, privilege grants, authorization decisions, and limit changes; correlate trace/request IDs with change tickets, deployment versions, and device details. The correlation rule "unfamiliar-context login → privilege change → limit operation" takes precedence over an isolated `403` spike. The release could explain rejected requests or a new service identity, but does not by itself prove the privilege change and sensitive operations are legitimate. Investigation must verify approvals, permission scope, and actual impact before concluding.

## 14. Architecture Design Checklist

- [ ] A prioritized list of assets, trust boundaries, and abuse cases exists for the system.
- [ ] Authentication, authorization, privilege-grant, and sensitive data operations emit contextual audit events.
- [ ] Identity, session, and workload are bound from verified sources, never trusting client-supplied fields.
- [ ] Events include a schema, UTC timestamps, unique ID, correlation ID, outcome, and stable reason code.
- [ ] Rules have clear objectives, segment-appropriate thresholds or baselines, time windows, and bounds.
- [ ] Alerts provide evidence, recipients, priority, runbooks, and deduplication mechanisms.
- [ ] The telemetry pipeline is authenticated, access-controlled, data-minimized, integrity-protected, and health-monitored.
- [ ] Handling is defined for late-arriving events, duplicates, log loss, and collector unavailability.
- [ ] Testing covers both legitimate and abusive scenarios, measuring false positives and detection latency.
- [ ] Permission controls, access limits, and fail-secure states operate independently of the alerting mechanism.

## 15. Key Takeaways

Anomalous behavior monitoring is valuable when tightly tied to **specific risks**, **trust boundaries**, **context-rich events**, and **accountable investigation workflows**. Start from abuse cases to select signals, use appropriate baselines to detect deviations, combine multiple signals to assess suspicion, and continuously validate through drills and operational feedback. The observability system itself must also adhere to least privilege, secure defaults, defense in depth, and confidentiality, integrity, and availability requirements.
