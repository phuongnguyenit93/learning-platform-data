# Security Monitoring: Security Monitoring and Proving Detection Capability

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **security monitoring** and distinguish it from logging, performance monitoring, security detection, incident response, and security assurance.
2. Select events, signals, and observability scope based on system assets, threats, and trust boundaries.
3. Design a testable collection, normalization, protection, storage, analysis, and alerting pipeline.
4. Create a **detection use case** with hypothesis, detection logic, severity, exclusions, response, and positive/negative testing.
5. Evaluate completeness, effectiveness, and trustworthiness of a monitoring program using metrics and reproducible evidence.
6. Connect continuous monitoring with incident investigation, finding management, remediation, and risk reassessment.

## 1. What Problem Does Security Monitoring Solve?

**Security monitoring** is the continuous collection, inspection, correlation, and evaluation of data reflecting behavior, configuration state, and security-relevant events—enabling timely detection and response to anomalies, policy violations, or attacks.

An application may pass pre-deployment security testing yet still suffer token abuse, unauthorized privilege changes, port scanning, or misconfigurations later on. Security monitoring detects behaviors and changes occurring **during operations**.

Within the **SECURITY_SECURITY_ASSURANCE** module, security monitoring continuously checks whether systems still meet security objectives. It links **risk analysis → security requirements → controls → testing → auditing → detection → remediation → re-verification**. However, possessing logs or dashboards alone does not prove a control is operating effectively.

**Example:** a team claims “every production admin privilege change is monitored and alerted within 5 minutes”. Verifying this requires proving at minimum: the right audit source emits events; permission-change events reach the analytics engine completely; the rule detects accurately; alerts reach accountable responders within the limit; and tests carry corresponding timestamps and evidence.

### 1.1. Terms to Distinguish

| Concept | Core Question | Typical Output |
|---|---|---|
| **Logging** | What happened in the system? | Audit events, access logs, application logs, system events. |
| **Observability** | How well can system state and root causes of behavior be understood? | Logs, metrics, traces, dashboards, correlations. |
| **Performance/availability monitoring** | Are services meeting performance and SLO targets? | Latency, error rates, CPU, saturation, availability alerts. |
| **Security monitoring** | Which behaviors or states pose security risk? | Security signals, detections, alerts, findings, risk trends. |
| **Detection engineering** | Which threat scenarios must be detected, with what logic, and within what error bounds? | Detection rules, tests, versioning, and quality records. |
| **Security operations/SOC** | Who investigates, decides, and responds when signals fire? | Triage, cases, escalation, containment, lessons learned. |
| **Security assurance** | Is there trustworthy evidence that detection and response meet committed targets? | Coverage matrices, test results, SLAs, exceptions, independent reviews. |

Common tools include **SIEM** (centralizing/correlating data and detection), **EDR** (endpoint monitoring/response), **NDR/IDS** (network behavior observation), **cloud security monitoring** (audit/control-plane and posture), and **SOAR** (response workflow orchestration). Quality must never be judged solely by which tools an organization purchased.

### 1.2. Monitoring Must Answer Actionable Questions

Examples of sound questions:

- Did anyone just use a privileged identity from an anomalous device or location?
- Who changed configurations to disable audit logs, shorten retention, or open public access?
- Was a new workload deployed with host, secret, or network privileges exceeding baseline?
- Is sensitive data being read at unusual volume or cadence?
- Have logs from a critical system stopped emitting, lagged, or dropped events?
- Are signals delivered to the right responders, investigable, and acted upon on time?

Asking “how many logs per second?” helps capacity planning, but does not prove malicious behavior is detected.

## 2. Starting from Risk and Monitoring Objectives

Design monitoring around **assets, threat models, potential impact, and response requirements**, rather than defaulting to “log everything and alert as much as possible”.

### 2.1. Analyzing a Threat Scenario

Suppose a system includes a **billing-api** service, an invoice database, a Kubernetes cluster, and an identity management system.

- **Assets:** invoice data, service tokens, cluster admin rights, and configuration stores.
- **Potential adversaries:** compromised employee accounts, leaked service accounts, compromised application processes, privileged insiders abusing access.
- **Attack path:** anomalous login → privilege escalation → privileged workload creation → secret read → unauthorized data access → disabling audit logs.
- **Preventive controls:** MFA, RBAC, network policies, admission policies, secret management.
- **Monitoring:** login events, role grants, policy edits, privileged pod creation, secret accesses, and audit pipeline health.
- **Response:** investigate actor and effective permissions, revoke sessions/tokens when warranted, block dangerous changes, preserve evidence, and verify impact.

One threat may require multiple telemetry sources. Conversely, one high-quality audit source can serve multiple scenarios.

### 2.2. Building a Detection Use Case Catalog

| Threat | Security Question / Use Case | Potential Signal Sources | Typical Priority |
|---|---|---|---|
| Account takeover | Successful login after suspicious failure sequence? | IdP, VPN, SSO, MFA. | High for privileged accounts. |
| Privilege escalation | Admin rights or sensitive role bindings just added? | IAM audit, Kubernetes API audit, cloud activity logs. | High. |
| Monitoring degradation | Audit logging disabled or event writer altered? | Control-plane audit, agent health, config changes. | Very high for critical systems. |
| Runtime boundary bypass | New workload running privileged or mounting sensitive `hostPath`? | Admission logs, Kubernetes audit, runtime telemetry. | Based on impact. |
| Anomalous data access | Actor exporting large data volumes relative to role/baseline? | DB audit, object-storage access logs, egress proxies. | High for sensitive data. |
| Suspicious code execution | Unfamiliar process running on app servers? | EDR, process telemetry, container runtime events. | Based on confidence and impact. |
| Service attacks | Auth error spikes or anomalous request patterns? | Gateway, WAF, apps, IdP. | Depends on scale and impact. |
| Config leakage | Secrets appearing in logs or shared files? | DLP, secret scanning, log inspection. | High if secret remains valid. |

Adjust priorities by **likelihood × impact × actionable response window × data sensitivity**, rather than a keyword match in logs. Use cases can be mapped to **MITRE ATT&CK** tactics/techniques to govern detection scope; mapping tags are classification tools, not proof of effective detection.

### 2.3. Defining Measurable Requirements

Example requirement:

> For every production administrative privilege grant, the system must ingest valid audit events, generate an alert identifying actor and affected target, and route it to security on-call within 5 minutes of source event emission, with explicitly approved exclusions.

This is an **illustrative target**, not a universal SLA. Turning it into assurance evidence requires defining how “5 minutes” is measured, clock reliability, test case counts, audit read permissions, and pipeline failure behavior.

## 3. Security Monitoring Architecture: From Source to Response

Typical architecture:

~~~mermaid
flowchart LR
    S["Sources: IdP, API, cloud, host, K8s, DB"] --> C["Agent / Collector"]
    C --> Q["Transport and buffer"]
    Q --> N["Parse, normalize, enrich"]
    N --> L["Access-controlled store"]
    N --> D["Detection rules and correlation"]
    D --> A["Alert / Case"]
    A --> T["Triage and investigation"]
    T --> R["Containment / Remediation"]
    R --> F["Retest and rule improvement"]
    F --> D
    Q --> H["Pipeline health monitoring"]
    H --> A
~~~

In this diagram, **sources, collectors, queues, parsers, storage, and the rule engine** must all be protected and monitored. Attackers can target observability by deleting logs, flooding pipelines, breaking parsers, or spoofing data; therefore **monitoring of monitoring** is essential.

### 3.1. Inputs: Event Sources

| Layer | Key Event Types | Implementation Notes |
|---|---|---|
| **Identity/SSO/IAM** | Logins, MFA challenges, tokens, permission additions/removals, auth policy edits. | Distinguish login success, failure, MFA denial, and technical errors. |
| **Cloud/control plane** | Resource create/update/delete; firewall/IAM/logging edits; root/break-glass activity. | Verify scope covers all designed accounts/projects/regions. |
| **Kubernetes/orchestrator** | API audits, admission denials, workload/RoleBinding/Secret creation, container exec, node edits. | Tune audit policy to avoid missing events or logging secrets. |
| **Host/endpoint/runtime** | Process creation, privilege elevation, sensitive commands, EDR detections, agent tampering. | Verify sensors actively run on nodes needing protection. |
| **Network** | DNS, firewalls, proxies, WAF, flow logs, IDS/NDR. | NAT, proxies, and encryption can mask true flow identities or payloads. |
| **Applications/APIs** | Authn, authz denials, business permission changes, data downloads, sensitive transactions. | Design business-semantic events; avoid logging HTTP status alone. |
| **Databases and data services** | Sensitive queries, data exports, schema permission edits, bucket accesses. | Curb data/PII leaks in logs; identify true actors behind connection pools. |
| **CI/CD and supply chain** | Pipeline edits, artifact builds, production deploys, secret/config edits, approvals. | Link deployments to commits, artifact digests, and actor identities. |

Not every source needs every event collected. Scope is governed by the risk register, audit requirements, and operational capacity; significant gaps require owners and remediation plans.

### 3.2. Event Quality: Requiring Structure and Context

A useful security event generally includes:

| Field | Role | Quality Requirement |
|---|---|---|
| **event_id** | Record identifier for deduplication and tracing. | Stable within source scope, or an equivalent composite key. |
| **event_time** | Time the activity was observed by the source. | UTC or timezone-aware timestamp; synchronized source clocks. |
| **observed_at / ingested_at** | Time the collector/analytics received the event. | Supports ingest lag calculation and backlog detection. |
| **source** | Emitting system, cloud account, cluster, host, workload. | Includes environment ID and trust tier. |
| **actor** | Identity of user, workload, service principal, or admin. | Store immutable identifiers, not display names alone. |
| **action** | Action such as `login`, `role.grant`, `secret.read`, `policy.update`. | Consistent taxonomy; preserve raw action for reconciliation. |
| **target** | Affected resource. | Include resource ID, tenant, and sensitivity where appropriate. |
| **outcome** | Success/deny/failure/unknown and reason. | Do not infer failure was blocked by a security control without knowing why. |
| **context** | IP, device, user agent, session/correlation/trace ID, request ID. | Account for NAT, proxies, spoofed headers, and trust limits. |
| **schema_version** | Normalization and parser version. | Track schema drift and detect parse failures. |

Simplified synthetic event example:

~~~json
{
  "event_id": "evt-2026-012345",
  "event_time": "2026-11-28T03:20:17Z",
  "ingested_at": "2026-11-28T03:20:19Z",
  "source": {
    "system": "identity-provider",
    "environment": "production",
    "tenant_id": "tenant-demo"
  },
  "actor": {
    "id": "user-4812",
    "type": "human",
    "privileged": true
  },
  "action": "authentication.login",
  "outcome": "success",
  "source_ip": "192.0.2.25",
  "session_id": "session-redacted-8a6f",
  "mfa_result": "passed",
  "correlation_id": "request-0318",
  "schema_version": "1.0"
}
~~~

Address **192.0.2.25** belongs to the documentation IP range. In practice, avoid storing reusable session IDs, access tokens, passwords, secrets, cookies, raw request bodies, or unnecessary personal data. When correlation is needed, use identifiers designed for safe tracing and enforce appropriate retention.

### 3.3. Source Visibility Does Not Equal Source Trustworthiness

Trustworthiness depends on:

- Is the source configured with **auditing enabled** covering the exact actions to detect?
- Does the collector have sufficient read rights without arbitrary power to alter originals?
- Are clocks, timezones, schemas, and versions consistent?
- Are events lost to **sampling, throttling, filtering, rate limiting**, full queues, or parser failures?
- Does the system recognize **duplicates**, out-of-order events, and late arrivals?
- When connectivity to the SIEM drops, do agents buffer and resend, with queue limits and overflow alerts?
- Are logs and evidence captured when sources stop emitting or collection configs change?

An event “not appearing” has two possibilities: **the behavior did not happen** or **the system failed to observe it**. Design must help distinguish the two.

## 4. Protecting the Pipeline and Monitoring Data

### 4.1. Protection Objectives

1. **Integrity:** unauthorized actors cannot alter/delete records or tamper with rules and test results.
2. **Availability:** logs continue being collected and queried within acceptable lag/loss bounds.
3. **Confidentiality:** log viewers do not automatically gain access to full PII, secrets, and business payloads.
4. **Authenticity/provenance:** emitting source, parser version, transport path, and transformation steps are known.
5. **Retention:** durations match requirements, with tiering and policy-driven deletion.
6. **Auditability:** access, exports, parser edits, rule changes, retention adjustments, and permission changes are traced.

Common mechanisms: TLS/mTLS in transit where appropriate; least-privilege IAM; separating producer/reader/admin duties; encryption at rest; immutable/WORM storage where required; controlled retention locks; hashes/signatures or integrity verification; backups and recovery capability; log-store auditing; and monitoring for agent deletion/disabling.

**“Immutable” must be evaluated against permission boundaries.** If the same principal can alter retention, delete encryption keys, delete the storage account, or disable the pipeline, evidence preservation may still fall short.

### 4.2. Permissions and Data Partitioning

In multi-tenant systems, events may include identifiers and data from multiple customers. Read-access design should consider:

- Does the SOC view investigative metadata or sensitive payloads?
- Should developers view only their service's application logs or all production logs?
- Who holds audit/forensics export rights, and how are exports approved and logged?
- How are CI/CD and log-shipping service accounts kept to least privilege?
- During incident evidence preservation, who may place legal/retention holds per procedure?

Mitigate **log injection**: user-supplied strings can contain newlines, control characters, or forged labels. Use structured formats, proper escaping, and separate untrusted data fields from system-set metadata.

### 4.3. Latency and Data Loss

Key pipeline health metrics:

- **Ingestion latency:** \(\text{ingested\_at} - \text{event\_time}\), tracked at p50/p95/p99 and per source.
- **Coverage of reporting sources:** mandatory sources sending heartbeats/events within the observation window divided by total mandatory sources.
- **Event rejection / parse error rate:** unprocessable records over total inputs.
- **Queue age / backlog:** age of oldest unprocessed event and backlog depth.
- **Loss estimate:** missing proportion derived from sequence numbers, agent acknowledgments, or reconciliation sources—never inferred solely from total event volume.
- **Rule execution health:** last run time, query errors, backlogs, test outcomes, and alert creation lag.

Set thresholds according to each source's criticality. IAM audit logs have very different latency and completeness requirements than routine access logs.

## 5. Detection Engineering: From Hypothesis to Verifiable Rule

A detection use case ready for operations and auditing should include:

| Component | Questions to Answer |
|---|---|
| **Use case ID and owner** | Who maintains the rule and whom to contact during incidents? |
| **Threat hypothesis** | Which specific risky behavior must be recognized? |
| **Risk/asset scope** | Which systems, data, tenants, and environments are at risk? |
| **Data prerequisites** | Which events and fields are mandatory? What happens if sources fail? |
| **Detection logic** | What filters, joins, aggregations, time windows, thresholds, and context apply? |
| **Exclusions** | Which valid exceptions exist, who approved them, and when do they expire? |
| **Severity/confidence** | Why is the alert prioritized this way? How reliable is the signal? |
| **Response** | Runbook, on-call owner, escalation, SLA, and actions requiring pre-confirmation? |
| **Validation** | Positive tests, negative tests, synthetic/anonymized data, and expected outcomes? |
| **Evidence** | Rule version, test inputs, results, run date, and approver? |
| **Lifecycle** | Last review date, update triggers, and exception expiration dates? |

An alert **does not mean an incident is confirmed**. An alert is a hypothesis backed by initial evidence; triage determines validity, scope, and impact.

### 5.1. Example A — Successful Login After Multiple Failures

**Hypothesis:** an identity experiencing multiple failed logins in a short window followed by success from the same source or related session may indicate password guessing or credential compromise.

**Required data:** `actor` ID, `outcome`, `event_time`, source IP/device, MFA result, correlation/session ID if available, and network attribution trustworthiness.

**Illustrative rule (pseudocode):**

~~~text
RULE: auth.success_after_failures
SCOPE: production identity events
WINDOW: 10 minutes
GROUP BY: actor.id + verified_source_context
WHEN:
  count(action == "authentication.login" AND outcome == "failure") >= 8
  AND exists(action == "authentication.login" AND outcome == "success"
             AFTER last_failure WITHIN 10 minutes)
THEN:
  emit alert with actor, source, failures_count, first_seen,
       last_seen, success_time, mfa_result
SEVERITY:
  high when actor is privileged or device is untrusted
  medium otherwise
~~~

Thresholds of 8 attempts and 10 minutes are **illustrative only**. When production uses SSO, automated retries, shared-IP proxies, out-of-order events, or shifting IDs across auth steps, tune the logic accordingly. Never treat a shared public IP as proof of the same device or user; use more trustworthy context.

**Positive test:** simulate the failure-then-success sequence and confirm detection identifies the right actor and chronological order.

**Negative test:** a few normal user typos; unrelated actors' errors; success outside the window; an IP shared by thousands; legitimate tests must not alert or should be tuned to minimize noise.

**Triage:** inspect MFA, device, trusted source location, active sessions, recent permission changes, and post-login behavior. Never auto-lock every account from this signal alone without safe guardrails, especially for critical operations accounts.

### 5.2. Example B — Admin Privilege Grant in Kubernetes

**Hypothesis:** an actor creates/modifies a **ClusterRoleBinding** or **RoleBinding** granting privileges beyond baseline, expanding capabilities to read secrets, exec into pods, or alter workloads.

An inspection pipeline might normalize the event as:

~~~json
{
  "event_time": "2026-11-28T03:27:22Z",
  "source": {"system": "kubernetes-api", "cluster": "prod-eu-1"},
  "actor": {"id": "service-account-release", "type": "workload"},
  "action": "k8s.rbac.binding.create",
  "target": {"kind": "ClusterRoleBinding", "name": "temporary-admin"},
  "outcome": "success",
  "new_role": {"kind": "ClusterRole", "name": "cluster-admin"},
  "request_id": "req-814",
  "change_ticket": null
}
~~~

Rule:

- Monitor RBAC binding creation/modification in **production**.
- Analyze **effective permissions**, not just role names. Role names can vary, and roles can be mutated after binding.
- Alert when a binding grants sensitive permissions—especially cluster-wide admin rights—without a valid change ticket or outside standard workflows.
- Correlate actor, target, timestamp, subsequent pod creations/secret reads, and deployment history.
- If API audits capture only metadata without enough object detail to evaluate the role, capture an RBAC snapshot via authorized API access and preserve it as point-in-time evidence.

**Assurance evidence:** provenance-checked raw audit event; rule version; tests creating an unauthorized `RoleBinding` in a test namespace and a controlled admin permission change; alert outcomes; delivery time to on-call; and handling records.

### 5.3. Example C — Audit Logging Disabled

**Hypothesis:** an actor intentionally reduces observability before or after an attack.

Detection sources must sit **sufficiently independent from the disabled component**. Relying solely on logs from a disabled agent cannot reliably observe the command that stopped it.

Possible designs:

- Monitor control-plane events changing audit policies, deleting collectors, altering IAM/retention, or disabling EDR.
- Check heartbeats, sequence gaps, and ingestion lag for critical sources.
- Reconcile existing asset inventories against active telemetry-reporting sources.
- Verify logging disablement via an independent channel, such as central control-plane audits and inventories.
- Treat “loss of observability” alerts as investigable events even without other attack indicators.

A program that detects only “bad events” without detecting “inability to receive events” suffers a critical blind spot.

### 5.4. Example D — Anomalous Data Access

Sensitive data analytics should combine:

- Actor identity, job role, tenant scope, and granted permissions.
- Data/object volume, velocity, timing, and novelty of export destination.
- Normal workload query/download patterns and seasonality.
- Destination IPs/domains/buckets and preceding permission/secret changes.
- Legitimate backup, migration, and ETL jobs recorded in change management.

A “download > 1 GB” alert may flood responders with false positives on valid backups while missing a 10 MB exfiltration of highly sensitive records. Tune by **asset sensitivity risk**, not byte count alone.

## 6. From Signal to Alert, Case, and Incident

### 6.1. Raising Signal Quality

Systems typically progress through stages:

1. **Raw event:** single observation, not necessarily security-significant.
2. **Normalized event:** standardized data with context.
3. **Signal/detection hit:** rule criteria matched.
4. **Alert:** prioritized signal concerning an entity needing attention.
5. **Case/investigation:** grouped signals and evidence for triage.
6. **Confirmed incident:** verified security violation or impact requiring formal response.
7. **Finding/control gap:** identified weakness in controls or coverage, with owner and remediation deadline.

Do not open an incident for every raw event; conversely, one incident may encompass multiple alerts. Clear status definitions preserve accurate metrics.

### 6.2. Implementing Alert Triage Tiers

| Example Priority | Suggested Criteria | Action |
|---|---|---|
| **Critical** | Active threat against critical data/privileged access with clear evidence and high impact. | Page on-call, initiate incident response per procedure, prioritize safe containment. |
| **High** | Strong indicators or unauthorized privileged action requiring further confirmation. | Priority triage, gather context, check related changes, escalate appropriately. |
| **Medium** | Suspicious signal likely due to valid operations or limited impact. | Handle within SLA, correlate with other events and baselines. |
| **Low/Informational** | Weak anomaly or auditable activity not requiring immediate action. | Retain as context, track trends, refine logic as needed. |

Severity must factor both **asset impact** and **detection confidence**. Severity assignment rules must be approved appropriately and not rely blindly on severity strings self-reported by external sources.

### 6.3. Runbook for a Practical Alert

A runbook should specify:

- **Trigger:** alert conditions, link to rule, use case ID, owner, and dashboard.
- **Initial checks:** are source logs complete; are there duplicates, parser bugs, or skewed timestamps?
- **Context:** asset/actor/tenant/source, preceding/subsequent activity, deployment changes, data sensitivity.
- **Dispositions:** expected behavior, false positive, benign anomaly, suspicious, confirmed incident, insufficient evidence.
- **Escalation:** contact paths when uncertain, breaching SLA, spanning multiple accounts, or facing pipeline blindness.
- **Containment:** permitted options such as session revocation, privilege reduction, egress blocking, or workload isolation per procedure with business-impact review.
- **Preservation:** preserve raw data, query versions, timestamps, logs, and investigative action audits.
- **Closure:** closure rationale, lessons learned, remediation tickets, and rule re-check date.

SOAR can assist with enrichment, ticketing, token revocation, and notifications. For potentially disruptive actions, gate automation by **confidence, reversibility, and approval**; never assume every alert is safe to auto-block immediately.

## 7. Proving Detection Effectiveness Beyond “Rule Enabled”

Monitoring requires testing like any other security control: acceptance criteria, controlled inputs, observed outputs, and evidence.

### 7.1. Three Verification Levels

**Level A — Data Readiness**

- In-scope sources have auditing enabled and emit events.
- Required fields are present, parsed properly, and timestamps/actors/targets are trustworthy.
- Pipeline quality meets defined loss and latency thresholds.
- Schema changes are detected, parse errors are recorded, and owners are assigned.

**Level B — Detection Effectiveness**

- **Positive tests:** generate rule-matching behavior and confirm alerts fire.
- **Negative tests:** generate similar legitimate behavior to measure false positives.
- **Boundary tests:** exact/near time windows, thresholds, out-of-order events, duplicates, late arrivals.
- **Context tests:** privileged vs. non-privileged actors, different tenants, test/prod environments, label shifts.
- **Bypass/gap tests:** missing fields, disconnected agents, newly added services, policy changes.
- **Regression:** after parser/rule updates, previously passing scenarios remain verified.

**Level C — Response Effectiveness**

- Alerts reach the right on-call channel with sufficient context.
- Tickets/cases have owners; on-call responds within defined targets.
- Responders have enough information to classify, escalate, and contain safely.
- Conclusions, root causes, remediations, and rule updates are documented.
- Drills/simulations measure the full path **event → alert → triage → action**.

### 7.2. Assurance Traceability Matrix

| Program Claim | Acceptance Test | Evidence Retained | Conclusion Limitations |
|---|---|---|---|
| **A1: Critical sources are observed.** | Reconcile asset inventory with telemetry sources; check heartbeats, schemas, lag. | Timestamped inventory + coverage report + health metrics. | Proves source scope, not that every needed behavior emits events. |
| **A2: Privileged IAM changes are detected.** | Perform controlled change; measure event → alert → case against SLA. | Audit event, rule version, alert timeline, ticket. | Bound by tested permissions, environment, and change types. |
| **A3: Audit-weakening changes are detected.** | Simulate config change and check independent signals/heartbeat gaps. | Config snapshot, independent audit, alert/case. | Cannot claim every telemetry-disabling technique is caught. |
| **A4: Rules separate valid from suspicious behavior.** | Run positive/negative and boundary test suites. | Test fixtures, outcomes, false-positive reviews. | Test suite does not represent all live traffic. |
| **A5: Responders act within deadline.** | Drill with controlled event timing and live on-call rotation. | Alert delivery, ACK time, runbook execution, after-action report. | Drill timings do not guarantee identical speed in every real incident. |
| **A6: Evidence data is protected.** | Check permissions, retention, delete/edit blocks, access audits. | IAM snapshots, policies, access audits, permission test results. | Must inspect privileged admins and indirect destruction paths too. |

A table claiming “SIEM enabled on 100% of servers” does not satisfy claims A2–A6.

### 7.3. Testing with Canary Events

To periodically verify the pipeline, emit a harmless, uniquely identified **canary event** from an authorized source. Then measure when the source emitted it, when the SIEM ingested it, when the rule ran, and when the alert reached on-call.

Example:

~~~json
{
  "event_type": "security-monitoring.canary",
  "canary_id": "validation-run-2026-001",
  "source": "production-safe-canary",
  "event_time": "2026-11-28T04:00:00Z",
  "expected_detection": "monitoring-health-canary-v1"
}
~~~

Canaries must be designed so they are **never mistaken for real attacks** and contain no sensitive data. They verify traversal across one specific pipeline, but **do not** replace testing real threat use cases: a canary can succeed even while IAM or database logs are dropping.

## 8. Measuring Security Monitoring with KPIs and Measurement Limits

Metrics must inform decisions: expanding coverage, reducing detection time, improving triage, or cutting noise. Avoid treating “higher alert counts” as automatic proof of stronger security.

### 8.1. Core KPIs

| Metric | Formula / Definition | Interpretation and Limitations |
|---|---|---|
| **Asset/source coverage** | Mandatory assets/sources with valid telemetry ÷ total mandatory assets/sources. | Denominator needs an authoritative inventory; source coverage ≠ threat coverage. |
| **Use-case coverage** | Priority risk scenarios with validated detections ÷ total priority scenarios in scope. | Depends on threat model quality and definition of “pass”. |
| **Ingestion latency** | `ingested_at − event_time`, by percentile and source. | Unsynced clocks or reprocessing times can skew values. |
| **Detection latency** | `alert_created_at − event_time`. | Includes upstream lag, batch/windows, and rule scheduler intervals. |
| **MTTD** | Mean time from observable initiating event to detection across defined incidents. | Needs clear definition of “initiating event” and sample set; excludes undetected incidents. |
| **MTTA** | Mean time from alert creation/routing to recorded responder acknowledgment. | Reflects pickup speed only, not investigation quality. |
| **MTTR** | Mean time to recover/remediate per chosen definition. | Easily conflates response, containment, and recovery; state exact endpoints. |
| **Alert precision (estimated)** | Alerts judged actionable for investigation ÷ evaluated alerts in representative sample. | Sensitive to labeling and sample size; “not a confirmed incident” ≠ false positive. |
| **False-positive rate** | Proportion of alerts classified false per definition and sample. | Cannot be inferred from total alerts alone; requires consistent triage labels. |
| **Investigation backlog** | Open cases exceeding SLA by severity. | Measures handling capacity, not attack rates directly. |
| **Telemetry health** | Ratio of sources meeting latency, parse quality, and heartbeat thresholds. | Break down by criticality rather than averaging over blind spots. |

**False negatives** generally lack comprehensive metrics because unobserved incidents may exist. Estimate missed-detection risk via purple teaming, dataset replays, threat-informed testing, post-incident reviews, and authorized red-team exercises; never claim “zero false negatives” simply because none were reported.

### 8.2. Timing Calculation Example

An audit event has:

~~~text
event_time        = 10:00:00 UTC
ingested_at       = 10:00:08 UTC
alert_created_at  = 10:01:30 UTC
acknowledged_at   = 10:03:00 UTC
contained_at      = 10:12:00 UTC
~~~

When all timestamps share a trusted clock source:

- **Ingestion latency** = 8 seconds.
- **Detection latency** = 90 seconds.
- **Time to acknowledge** = 90 seconds from alert creation.
- **Time to containment** = 12 minutes from the event.

These numbers apply to **one case only**. Never generalize a single sample into a system-wide SLA conclusion. If events arrive late or clocks drift, check clock skew and document uncertainty instead of altering timestamps to “meet SLA”.

### 8.3. Focus on Effectiveness, Not Rule Volume

Three outcomes can occur together when adding more rules:

1. More threats are detected.
2. Excessive redundant alerts overload on-call responders.
3. New data sources bring parser errors causing noisy misfires.

Monitor simultaneously: coverage, detection precision, SLA compliance rate, pipeline latency, percentage of rules with current tests, and staff time spent on low-value investigations.

## 9. Practical Scenario: Detecting Anomalous Administrative Privileges

**Context:** an organization uses Kubernetes for an application handling customer records. An automation account authorized to deploy apps is compromised. The attacker leverages its access to create a `ClusterRoleBinding` for another identity. The system has a SIEM and a dashboard reading “all clusters connected”, yet lacks a direct rule for RBAC edits.

**Assurance objective:** detect every admin privilege grant outside an allowlist in production clusters and route to on-call within 5 minutes.

### 9.1. Design

**Assets:** Kubernetes API, secrets, workloads, and customer data.

**Signals:** Kubernetes API audit capturing `actor`, `verb`, `object`, `response`; RBAC snapshots to determine effective permissions; IAM/deployment events for correlation.

**Additional preventive controls:** least-privilege RBAC, service account restrictions, permission change policies, and approval tracking.

**Detection logic:** when a binding is created/updated granting `cluster-admin` or equivalent rights, inspect actor, namespace/cluster, target identity, and verify against approved changes. Escalate priority if the principal bypasses process or comes from automation lacking designed admin scope.

**Triage:** verify the audit event; inspect actor/credentials, timestamp, current binding, effective permissions, and subsequent secret reads or pod creations; verify with owner for a valid change ticket; contain per runbook.

### 9.2. Minimum Test Suite

| Test ID | Controlled Input / Behavior | Expected Outcome |
|---|---|---|
| T01 | Create an RBAC binding in test environment granting approved low privilege. | No high-severity alert. |
| T02 | Create an admin binding using an authorized test account in test environment with test-configured rule. | Detection hit and alert with actor/target/change context; zero production changes. |
| T03 | Update a binding from low privilege to admin privilege. | Rule catches the **update** path too, not just creation. |
| T04 | Add a binding granting sensitive rights via a role whose name lacks “admin”. | Detected via effective permissions or defined permission policy. |
| T05 | API events arrive delayed or duplicated. | System handles time windows and deduplication per design without dropping required alerts. |
| T06 | Stop heartbeat of simulated source in monitoring sandbox. | Appropriate health alert fires distinguishing “no events” from “lost visibility”. |
| T07 | Drill routing alert to on-call via live notification channel. | Case, owner, send/receive timestamps, decision, and test closure recorded. |

RBAC modification tests must use authorized resources and identities with rollback plans prepared. Never intentionally weaken production logging or permissions to generate evidence without proper approvals and environments.

### 9.3. Evidence Package

~~~text
evidence/security-monitoring/rbac-admin-change/
  scope-and-risk.md
  detection-use-case.yaml
  log-source-inventory.csv
  data-quality-report.json
  raw-events-sanitized.jsonl
  normalized-events.jsonl
  rule-version.txt
  positive-negative-tests.json
  alert-and-case-timeline.csv
  runbook-review.md
  owner-approval-and-exceptions.md
~~~

**Each evidence record must include at minimum:** use-case ID, environment/cluster, rule version, data source/version, UTC timestamp, test ID, expected/actual outcome, links to event/alert/case, tester, reviewer, status, and next review date. Never place raw credentials or sensitive content inside reports; store in an access-controlled repository.

### 9.4. Analyzing Results

If T02 alerts in 45 seconds, T03 and T04 miss detection, and T06 alerts on source loss after 30 minutes, then:

- Evidence confirms **one detection branch works**; it cannot support “all admin privilege changes are detected”.
- Rules/parsers or RBAC enrichment must be extended to cover updates and equivalent permissions.
- Source-outage detection timing must be reviewed. If blind spots must be caught sooner than 30 minutes, the target is currently unmet.
- Log findings, owners, remediation deadlines, and re-run T01–T07 after fixes.

An assurance-grade report must present **failed tests and unverified scopes**, not only passing tests.

## 10. Continuous Monitoring and Change Governance

### 10.1. Operational Lifecycle

~~~mermaid
flowchart TD
    Risk["Risk assessment / Threat modeling"] --> U["Prioritize detection use cases"]
    U --> DS["Define telemetry + rules + runbooks"]
    DS --> V["Testing + approval"]
    V --> P["Deployment and health monitoring"]
    P --> O["Triage / Incident / Finding"]
    O --> C["Tuning, remediation, coverage update"]
    C --> V
    P --> M["Measure coverage, latency, precision, SLA"]
    M --> Risk
~~~

The following changes must trigger detection and runbook re-evaluation:

- Adding new assets/tenants/clusters or changing sensitive data scope.
- Migrating SSO/IdP, upgrading APIs, altering event schemas, or changing audit configs.
- Changing agents/CNIs/runtimes or log pipeline architecture.
- Modifying IAM/RBAC, rotating on-call staff, or altering alert channels.
- New incidents or emerging attack techniques within the threat model.
- Changes to retention laws, privacy obligations, or audit scope.

A rule can still display “enabled” in a UI while silently failing because schemas shifted, resource labels mismatched, or streams from new environments were never connected.

### 10.2. Accountability Assignment

| Role | Primary Responsibilities |
|---|---|
| **Asset owner / service team** | Defines sensitive business actions, provides event semantics and valid context. |
| **Platform/logging team** | Collects, transports, normalizes, stores, and monitors pipeline health; protects log infrastructure. |
| **Detection engineering** | Builds hypotheses, rules, test suites, tuning, versioning, and coverage records. |
| **SOC / security operations** | Receives, triages, escalates, investigates, and responds via runbooks. |
| **Incident response / forensics** | Coordinates incidents, containment, evidence preservation, and post-incident lessons. |
| **Security assurance / audit** | Establishes criteria, independently evaluates evidence, tracks gaps, and verifies remediation. |
| **Risk owner** | Accepts residual risks and exceptions within authority, approves appropriate targets. |

Roles may overlap in smaller organizations, yet accountability and approval authority must stay separated commensurate with risk.

### 10.3. Managing Exceptions and Alert Suppression

Tuning does not mean deleting all alerts. When temporarily disabling or excluding a rule:

1. Record the rationale and data proving benign activity/noise.
2. Specify exact actors, assets, sources, timeframe, and exclusion criteria.
3. Estimate attack behaviors that the exception might mask.
4. Assign an owner, approver, and expiration date.
5. Audit rule changes; require retesting and impact assessment.

A blanket suppression across all production because “alerts are noisy” can strip detection capability precisely when needed.

## 11. Privacy, Cost, and System Constraints

Security monitoring handles sensitive data, so detection needs must be balanced with data minimization and access controls.

- **Data minimization:** retain only fields needed for justifiable detection/investigation; avoid collecting passwords, tokens, raw payment details, or unnecessary personal payloads.
- **Retention:** select durations based on risk, obligations, cost, and investigative needs; document backup handling and expiration deletion.
- **Regional/tenant boundaries:** storage locations and access permissions must match data/tenant classification.
- **Integrity vs. privacy:** immutable logs preserve evidence but must be designed alongside retention limits and lawful deletion workflows; never keep data beyond purpose.
- **Volume/cost:** high-cardinality events escalate costs; prioritize sources by risk, measure ingest/storage/query expenses, and evaluate sampling impact.
- **Resilience:** when pipelines fail, define fail-safe strategies: buffering, alerts, gap investigation, backfill where possible, and scoped assurance claims.
- **Noise management:** low-priority alerts can be grouped, correlated, or batched; ensure critical signals still reach responders.

Never silently drop security-critical logs just to trim costs. Every sampling or filtering choice must appear in coverage scopes and risk assessments.

## 12. Common Design and Assessment Mistakes

1. **“Having a SIEM means effective monitoring.”** A SIEM is only one piece; sources, rules, testing, and response form real monitoring capability.
2. **“Collecting more logs is always safer.”** Unnormalized events, missing actors, excessive noise, or leaked secrets degrade quality and add risk.
3. **“No alerts means no attacks.”** Sources may be lost, rules missing, parsers broken, or attacker techniques outside coverage.
4. **“One detection hit equals one incident.”** Signals require triage, context checks, and classification.
5. **“A rule passed in testing so it will always work.”** Schemas, permissions, deployments, and responders change; regression tests and health monitoring are required.
6. **“Alert count is the best KPI.”** Rising alerts may just be noise while major threats go missed.
7. **“All IPs and timestamps are completely reliable.”** NAT, proxies, spoofed headers, clock skew, late events, and ingest backlogs cause false conclusions.
8. **“Immutable logs don't need RBAC.”** Unauthorized users can still read PII or destroy usability through other admin paths.
9. **“Testing detection alone is enough without testing responders.”** Unread or unactionable alerts still fail assurance objectives.
10. **“False positives must be eliminated completely.”** Overbroad suppression induces false negatives; manage trade-offs and time-bound exceptions.

## 13. Auditable Security Monitoring Implementation Checklist

- [ ] Maintain up-to-date inventories of assets, event sources, tenants/environments, and criticality.
- [ ] Maintain a detection use case catalog linked to threat models, risks, and security objectives.
- [ ] Each use case specifies required events/fields, parsers, rule logic, owners, severity, and runbooks.
- [ ] Critical sources have health/heartbeats, parse quality checks, ingestion delay metrics, and signal-loss alerts.
- [ ] Timestamps, actors, targets, tenants, and correlation IDs are trustworthy or have stated limitations.
- [ ] Log pipelines and evidence stores enforce RBAC, access controls, integrity, and appropriate retention.
- [ ] Critical rules have versioned positive/negative/boundary/regression tests with retained results.
- [ ] Signals route to on-call via the right channels; triage and escalation are drilled.
- [ ] Coverage, latency, precision, backlog, and response effectiveness are measured with clear formulas/denominators.
- [ ] Incidents, false positives, missing data, and rule failures enter an improvement backlog with owners/deadlines.
- [ ] Exceptions and alert suppressions have minimal scope, approvals, expiration dates, and evidence.
- [ ] Changes to sources, schemas, rules, apps, or risks trigger re-verification of linked claims.
- [ ] Evidence records let independent reviewers trace **objective → control → test → outcome → decision**.

## 14. Self-Assessment Questions

1. At which step does security monitoring diverge from plain logging? If an organization keeps all logs yet lacks runbooks and on-call responders, can a 5-minute detection claim pass? Why?
2. When zero IAM events appear over 24 hours, which hypotheses must be checked before concluding no permission changes occurred?
3. Why does a canary event reaching the SIEM in 2 seconds not prove the admin RBAC change rule is effective?
4. If a rule achieves 95% valid alerts yet covers only a small fraction of the threat model, can overall detection capability be judged comprehensive?
5. When an IdP changes its event schema, what steps ensure the suspicious-login-sequence rule keeps detecting?
6. What evidence helps an auditor distinguish “rule enabled” from “rule tested and responders can act”?

**Key takeaway:** Security monitoring provides operational visibility and risk detection, yet assurance value rests on **source completeness, tested detection logic, response capability, and reproducible evidence**. A mature program continuously measures its own monitoring health, identifies blind spots, and proves findings are addressed until risks are controlled.
