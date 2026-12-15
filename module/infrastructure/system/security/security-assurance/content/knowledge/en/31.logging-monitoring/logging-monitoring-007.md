# Alert Rules: Designing Verifiable Security Alert Rules

## 1. Why Having Logs Does Not Guarantee Incident Detection

A Java/Spring Boot learning platform provides features to read exam results, export gradebooks, and manage accounts across multiple tenants. The system has enabled access logs, audit logs, and cloud monitoring. A test reveals that an account in tenant A repeatedly sent requests to read resources belonging to tenant B; the backend properly denied them with HTTP `403`. Every request appears in the logs, yet nobody receives an alert because the dashboard only displays total daily HTTP error counts.

In another scenario, an administrator was granted broader IAM privileges than usual at midnight. The cloud audit trail recorded the event, but alert rules monitored only CPU utilization. The critical event went unnoticed until the next audit cycle.

These two scenarios illustrate a core truth: **collecting logs does not mean suspicious behavior is detected**. A mechanism is needed to translate signals into actionable operational decisions.

An **alert rule** is a defined set of conditions, scopes, and handling instructions that converts observations from logs, metrics, events, or traces into an **alert** when a behavior, state, or trend of concern occurs. In security, an alert rule must tie to a **risk scenario, security requirement, detection objective, observable signals, confidence level, and response action**.

Within the **Logging and Monitoring** chapter of the **SECURITY_SECURITY_ASSURANCE** module, an alert rule is a key **detective security control**. Its purpose goes beyond sending notifications: it provides evidence that the organization **can detect, route, and handle risk-relevant situations**, while controlling errors, protecting observational data, and improving continuously.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish event, signal, detection, alert, finding, and incident.
2. Translate threat scenarios and security invariants into detection hypotheses and acceptance criteria.
3. Identify log/metric/audit/trace sources, data schemas, and pipeline trust boundaries.
4. Design alert rules with appropriate conditions, time windows, thresholds, grouping, severity, and routing.
5. Apply aggregation, deduplication, suppression, maintenance windows, and correlation without masking risk.
6. Write illustrative alert rules for Prometheus/Alertmanager and SIEMs in proper context.
7. Design alerts for authentication, multi-tenant authorization, IAM, audit logging, and Kubernetes.
8. Evaluate precision, recall, false positives, false negatives, detection delay, and alert fatigue.
9. Test alerts end-to-end from **event → ingestion → evaluation → notification → triage**, capturing evidence for assurance.
10. Connect alerts with runbooks, incident response, remediation, auditing, and continuous monitoring.

## 2. Concepts That Must Be Distinguished

| Concept | Meaning | Example |
|---|---|---|
| **Event** | An observed or recorded occurrence | A user sends a request to download a report |
| **Log record** | A record describing an event or diagnostic | JSON containing `actorId`, `action`, `decision` |
| **Metric** | Numerical measurement aggregated over time | Count of `authorization deny` events over five minutes |
| **Trace/span** | Observation of a request or workflow path | API → queue → worker → object storage |
| **Signal** | Information potentially relevant to state or risk | Abnormally rising rate of denied requests |
| **Detection hypothesis** | Testable hypothesis about signals of suspicious behavior | Attempting to access many unauthorized objects may indicate privilege probing |
| **Alert rule** | Logic converting signals into an alerting condition | `count(denied_cross_tenant) > threshold` within a window |
| **Alert instance** | One firing of a rule for a specific scope/group | Alert “CrossTenantAuthorizationDenials” on service A |
| **Finding** | Verified issue with evidence and impact | Authorization bypassed via legacy API |
| **Security incident** | Classified event/chain requiring response per policy | Suspected leakage of learner data |
| **Notification** | Delivering alert details to a recipient person/system | Pager, ticket, chat channel, or webhook |
| **Runbook/playbook** | Predefined analysis and response steps | Inspect logs, confirm scope, escalate |
| **Assurance evidence** | Data supporting a claim about a control | Synthetic event triggering alert, delivery receipt, triage record |

**Not every alert is an incident**: an alert can stem from a valid change, test, deployment, or data bug. Conversely, **no alerts does not prove no attacks occurred**; rules may lack coverage, telemetry may be lost, or detection conditions may be insufficient.

### Example Decision Chain

```text
HTTP request / admin action
    -> application/cloud event
    -> normalized log or metric
    -> alert rule evaluation
    -> alert instance and notification
    -> human/automation triage
    -> confirmed finding / incident / benign event / unknown
    -> remediation + detection improvement
```

Each stage can fail independently. A syntactically valid rule does not prove notifications reach on-call; a sent notification does not guarantee receipt or handling.

## 3. Role of Alert Rules in Security Assurance

**Security assurance** seeks evidence that a system meets security objectives. Alert rules generally support three categories of claims:

1. **Detectability:** the system can detect a class of behavior or control violation.
2. **Timeliness:** critical signals are detected and delivered within acceptable latency.
3. **Operability:** owners, routing, runbooks, and real alert-handling processes exist.

### Example of a Scoped Assurance Claim

> **CLM-DET-01:** On release R of `result-service` in staging cluster C, denied request sequences attempting cross-tenant object access are recorded, ingested into observability, evaluated by rule DET-01, and delivered to the on-call channel within the defined test timeframe.

Supporting this claim requires:

- Security requirement for detecting privilege-probing behavior.
- Log/metric schema containing required attributes.
- Rule DET-01 at the exact version and environment.
- Valid, invalid, and boundary test events.
- Actual rule evaluation results.
- Routing/delivery evidence, owner, and runbook.
- Timestamps of emission, ingestion, firing, and notification receipt.
- Asset scope, uncovered sources, and limitations.

**Insufficient:** “The repository contains an alert YAML file” or “Alertmanager is running”.

### From Risk to Evidence

```mermaid
flowchart TD
    R["Risk scenario: cross-tenant result access"] --> O["Detection objective"]
    O --> H["Detection hypothesis"]
    H --> S["Data source + fields + coverage"]
    S --> RULE["Rule logic + thresholds + time window"]
    RULE --> RESP["Severity + routing + runbook"]
    RULE --> TEST["Positive / negative / failure tests"]
    TEST --> EV["Evidence + observed latency"]
    RESP --> EV
    EV --> DEC{"Claim supported?"}
    DEC -->|Yes| A["Scoped assurance decision"]
    DEC -->|No| F["Finding / gap / remediation"]
    F --> S
```

An alert rule can detect anomalous activity even when preventive controls successfully blocked it. This matters: **“denied” does not necessarily mean an incident; a sequence of denials can still be a probing signal or client misconfiguration requiring analysis**.

## 4. Rule Inputs: Risk Scenarios and Detection Hypotheses

Do not start with “Here are the logs we have, let's write alerts for them.” A more effective starting question is:

**What could cause harm? If it happened, what observable signs would the system show?**

### 4.1. Risk and Signal Matrix

| Risk Scenario | Security Property | Detection Hypothesis | Observable Signals |
|---|---|---|---|
| Credential stuffing | Only valid principals can log in | Multiple auth failures by account/source within window | Auth failure events, source context |
| Cross-tenant object probing | No unauthorized cross-object access | Unusual burst of object authorization denials | `reason=cross_tenant`, service, actor class |
| Out-of-process admin grant | Privileged access requires approval | Privilege grant outside approved window/source | Cloud IAM admin change audit events |
| Disabling audit logging | Security events continue to be collected | Config change or log gap observed | Audit config events, collector health |
| Anomalous data downloads | Data access follows policy | Sharp spike in successful exports/downloads of sensitive data | Export job count, object access logs |
| Service account abuse | Least-privilege workload identity | Workload invokes actions/resources outside profile | IAM denied/allowed cloud API events |
| Kubernetes privilege drift | Workloads do not run privileged outside policy | New pod has prohibited config or admission violation | Admission/audit/cluster posture events |
| Availability degradation via abuse | API maintains SLO and resource budget | Abnormal quota/resource exhaustion | Rate-limit events, queue depth, latency |
| Anomalous key/secret changes | Keys managed per policy | Secret/key policy update without change ticket | KMS/secret/audit changes |

### 4.2. What a Good Detection Hypothesis Must Contain

1. **Threat actor or fault condition:** who/what could cause it.
2. **Affected asset:** user, data, service, tenant, cloud account.
3. **Observable behavior:** specific events expected to appear.
4. **Data availability assumptions:** event sources exist, log properly, and deliver completely.
5. **Selection logic:** criteria distinguishing investigable signals from normal activity.
6. **Response expectation:** who receives, what to verify, and when to escalate.
7. **Validation method:** how to build safe test scenarios and verify end-to-end.
8. **Known blind spots:** which behaviors might go undetected.

### 4.3. Mapping to MITRE ATT&CK

Teams can use MITRE ATT&CK tactics and techniques to define detection objectives and track coverage. However, mapping is only a **classification aid**, not proof that a rule catches every variant of a technique. Describe concrete observable indicators, sources, and assumptions.

**Do not use the count of tagged ATT&CK techniques as the sole metric for detection quality.** A critical rule protecting tenant data may lack a clean direct mapping yet remain high value.

## 5. Data Sources: Logs, Metrics, Traces, and Audit Events

### 5.1. Selecting Sources by Characteristic

| Source | Best Used to Detect | Risk if Used Alone |
|---|---|---|
| **Application security events** | Authentication, authorization, exports, privilege changes | Developers may forget to emit on a code path |
| **HTTP access logs** | Request volume, status, endpoints, latency | `403` does not explain why denied or what actor had access |
| **Prometheus-style metrics** | Rates, counts, resource saturation, error ratios | High-cardinality labels and lack of event context |
| **Distributed tracing** | Request chains, span errors, queue-worker paths | Sampling may drop critical transactions |
| **Cloud audit logs** | IAM, resource policies, control-plane actions | Event coverage/latency/regions vary across services |
| **Identity provider logs** | Logins, MFA, sessions, token issuance | Cannot see application object-level authorization |
| **Kubernetes audit/admission** | API server changes, privileged resources | Does not replace runtime syscall/network observations |
| **Network/flow logs** | Accepted/denied flows, unusual egress | May lack user identity and application payload |
| **Database audit logs** | Privileged DB operations, access violations | May lack business-request tenant context |
| **Storage access logs** | Object downloads, permission denials | Does not always include request context or app actor |
| **CI/CD change events** | Deployments, policy changes, build identity | A valid change does not guarantee safe runtime |

### 5.2. Signal Completeness

For each rule, answer:

- Are events emitted on **every entry point** in scope?
- Do requests traverse gateways, services, queues, and workers as designed?
- Is actor identity propagated accurately through async processing?
- Does the log pipeline filter out or sample away critical security events?
- Can requests be linked using correlation IDs?
- Are event times and collector receive times trustworthy?
- Do all environments, versions, namespaces/regions share the same schema?

**A flawless rule over incomplete data remains a weak detective control.** Treat data source coverage as an independent assurance dimension.

## 6. Designing Security Event Schemas

Durable alert rules need **structured, consistent, context-rich** events rather than relying purely on regex over free text.

### 6.1. Recommended Fields

| Field | Meaning | Notes |
|---|---|---|
| `event_time` | Time the event occurred | UTC, synchronized clocks, precision |
| `received_time` | Time the pipeline received it | Measures ingestion lag |
| `event_type` | Stable event category | E.g., `authorization_decision` |
| `schema_version` | Structure version | Prevents breaking rules on app updates |
| `service` / `environment` | Emitting source and scope | Bounded dimensions |
| `resource_type` | Resource category | `result`, `report`, `class` |
| `action` | Business action | `read`, `export`, `grant_role` |
| `decision` | `allow`, `deny`, or `error` | Distinguish fail-safe from exceptions |
| `reason_code` | Structured reason code | `cross_tenant`, `missing_permission` |
| `actor_ref` | Controlled actor identifier | Consider pseudonymization, limit PII |
| `actor_kind` | User, workload, admin, anonymous | Bounded enum |
| `tenant_ref` | Tenant scope when needed | Potentially sensitive; avoid arbitrary metric labels |
| `target_ref` | Acted-upon object | Minimize; never log data contents |
| `request_id` / `trace_id` | Links requests and spans | Check against leaking sensitive info |
| `source_context` | Normalized network/identity context | Never trust self-declared client headers |
| `outcome` | Actual result | Distinguish denials from side effects occurring |
| `policy_version` | Applied policy version | Useful for auditing, schema compatibility |

### 6.2. Illustrative JSON Event

```json
{
  "schema_version": "1.0",
  "event_type": "authorization_decision",
  "event_time": "2026-11-28T04:00:00Z",
  "service": "result-service",
  "environment": "staging",
  "actor_kind": "user",
  "actor_ref": "pseudonym-test-teacher-A",
  "tenant_ref": "tenant-A",
  "resource_type": "result",
  "target_ref": "synthetic-result-B",
  "action": "read",
  "decision": "deny",
  "reason_code": "cross_tenant",
  "request_id": "test-request-001",
  "trace_id": "test-trace-001",
  "policy_version": "authz-v5",
  "outcome": "request_blocked"
}
```

This is a **synthetic** event. Names, identities, and timestamps are illustrative; a real pipeline must define fields per its own logging/data privacy policies.

### 6.3. What Must Not Appear in Logs

- Raw bearer tokens, refresh tokens, session cookies, API keys, private keys.
- Passwords, OTPs, account recovery codes.
- Contents of gradebooks, exams, personal files, or unnecessary JSON bodies.
- Sensitive data in query strings or intact signed URLs.
- Excess personal identifiers if unneeded for detection and lacking processing authorization.

An event sufficient to show “an authorization denial occurred on object type X at the tenant boundary” rarely needs the full data record or the caller's token.

### 6.4. Context Must Have a Trusted Origin

Do not blindly trust client-supplied `X-Forwarded-For` or `X-Tenant-ID` as authoritative. To obtain source IP/tenant, rely on a trusted proxy chain, verified principals, and server-side mappings. Rules risk poisoning or misattribution if caller-declared fields go unverified.

## 7. Alerting Architecture and Trust Boundaries

```mermaid
flowchart LR
    U["Application / IdP / Cloud / Kubernetes"] -->|Events| C["Collectors / Agents"]
    C --> PIPE["Buffer + Normalize + Redact"]
    PIPE --> STORE[("Log / Metric / Event Store")]
    STORE --> EVAL["Rule Engine / SIEM / Prometheus"]
    EVAL --> AM["Alert Routing / Dedup / Grouping"]
    AM --> OC["On-call / SOC / Ticket"]
    OC --> TRI["Triage + Runbook"]
    TRI --> INC["Finding / Incident / Benign"]
    TRI --> EV["Evidence & Response Record"]
    C --> HEALTH["Pipeline health monitoring"]
    PIPE --> HEALTH
    STORE --> HEALTH
    EVAL --> HEALTH
    AM --> HEALTH
```

### 7.1. Trust Boundaries

1. **Producer → Collector:** events must arrive from trusted, identified sources, restricting who may submit.
2. **Collector → Pipeline:** data is normalized, redacted, protected from injection/poisoning, and not silently lost.
3. **Pipeline → Storage:** retention, access control, encryption, integrity, and timestamps.
4. **Storage → Rule engine:** query permissions, schema versions, latency, and complete results.
5. **Rule → Notification:** grouping, severity, routing, retries, dedup, suppression.
6. **Notification → Responder:** real recipients, on-call schedules, acknowledgement/escalation.
7. **Responder → Evidence store:** triage outcomes, actions, approvals, audit trails.

### 7.2. Where Can an Alert Be Lost?

- Application fails to emit a security event on one code path.
- Agent stops or quota/throttling drops events.
- Parser changes schema; rule filters stop matching.
- Wrong `event_time`; evaluation window skips or delays processing.
- Query hits cardinality/rate limits and times out.
- Rule is disabled or runs only in staging.
- Notification is muted, misrouted, or webhook is unavailable.
- Page routes to an unstaffed on-call schedule.
- Ticket is created with no owner or follow-up.

Any link in this chain can become a **detective control weakness** requiring verification.

## 8. Complete Structure of an Alert Rule

A production-grade rule typically has two parts: **detection logic** and **operational contract**.

| Component | Question |
|---|---|
| **Rule ID/name** | Stable, non-colliding identifier? |
| **Owner** | Who maintains rule quality and updates? |
| **Security objective** | Which risk/control/requirement does the rule serve? |
| **Data source** | Specific log/metric/audit stream and scope? |
| **Required fields** | Which fields must exist and be verified? |
| **Filter** | Which events are selected? |
| **Aggregation** | Count/rate/correlate by actor, service, action, or tenant? |
| **Time window** | Observation span and event vs. processing time semantics? |
| **Threshold/model** | What condition produces a signal? |
| **Persistence/debounce** | How long must the condition hold to curb noise? |
| **Severity/priority** | Impact, confidence, and urgency per policy? |
| **Grouping/dedup key** | Which alerts collapse into one instance? |
| **Routing** | Which team/on-call/channel must receive it? |
| **Runbook link** | How to verify, investigate, escalate, and safely stop? |
| **Silence/exception rules** | Scoped, approved, and time-bounded? |
| **Test plan** | Positive, negative, boundary, and delivery tests? |
| **Evidence lifecycle** | Where are configs, test results, and alert/ACK logs stored? |
| **Review trigger** | When must the rule be updated for behavior or system changes? |

### 8.1. Illustrative Rule-as-Code (Engine-Agnostic)

```yaml
rule_id: "DET-AUTHZ-001"
name: "CrossTenantAuthorizationDenialBurst"
owner: "application-security"
objective: "Detect burst of cross-tenant object access attempts"
requirement_id: "REQ-DETECTION-TENANT-01"
source:
  kind: "application-security-events"
  event_type: "authorization_decision"
  required_fields:
    - "event_time"
    - "service"
    - "decision"
    - "reason_code"
logic:
  filter:
    decision: "deny"
    reason_code: "cross_tenant"
  aggregation: "count"
  group_by: ["service", "environment"]
  window: "5m"
  threshold: "greater_than_10"
  persistence: "2m"
response:
  severity: "medium"
  route: "application-security-triage"
  runbook: "internal://<approved-runbook-reference>"
quality:
  known_benign_sources: "approved synthetic tests, with controlled tagging"
  missing_data: "INCONCLUSIVE"
  review_frequency: "<risk-defined-cadence>"
status: "DRAFT_NOT_EVALUATED"
```

This is a **logical specification**, not verbatim YAML runnable in Prometheus or a SIEM. The threshold `10` and five-minute window are illustrative placeholders to be tuned against normal traffic and detection requirements.

### 8.2. A Condition Alone Is Insufficient Without a Handling Path

A rule with only an `expression` does not specify who responds, what delay is acceptable, which events are benign, or how to produce retest evidence. For security assurance, **owner, runbook, routing, tests, and review history are essential**.

## 9. Types of Detection Logic

| Rule Type | Idea | Example | Cautions |
|---|---|---|---|
| **Single-event match** | One event is critical enough to alert | Disabling audit logging or unusual privileged grant | Context/approvals to avoid false positives |
| **Count/threshold** | Event count exceeds limit | Multiple authz denials within five minutes | Thresholds and traffic baselines |
| **Rate/ratio** | Proportion rather than raw count | Ratio of login failures / attempts | Small denominators, missing series |
| **Anomaly/baseline** | Deviation from normal behavior | Sudden off-hours export spike | Seasonality, drift, model training |
| **Sequence/correlation** | Multiple related events | Privilege grant → sensitive download | Event ordering, clock skew, identity linkage |
| **Absence/heartbeat** | Missing signal that must exist | Audit collector stops sending heartbeats | Missing data differs from zero events |
| **State change** | Critical config or permission shift | Bucket changed from private to public | Approved changes and provider event semantics |
| **Risk scoring** | Combining multiple weak signals | Multiple denials + unusual role + data export | Score transparency, explainability |
| **SLO/availability** | Operational behavior impacting targets | Queue backlog or error burst | Not every availability issue is an attack |

### 9.1. Do Not Use One Condition for Every Problem

A sensitive IAM change may warrant alerting on **every single event** without waiting for 10 occurrences. Conversely, a single mistyped password rarely warrants an incident alert. A lost heartbeat requires **absence detection**, which cannot be written as a standard `count > threshold` expression.

### 9.2. Combining Signals to Improve Quality

When a user triggers both multiple cross-tenant denied requests and bulk export jobs, the situation warrants higher priority than either signal alone. However, ensure events link to the **same verified actor/context**; never correlate solely by a shared school IP or NAT.

### 9.3. Anomaly-Based Detection Is Not Automatically Accurate

A statistical model might flag exam-week traffic spikes as anomalous even though legitimate. Account for academic calendars, test dates, new feature launches, peak seasons, and security signals. Rules need owners to tune and assess false positives rather than letting model scores trigger automatic actions unchecked.

## 10. Time Windows, Thresholds, and Persistence Conditions

Alert rules typically evaluate sliding windows like `[5m]`, `[15m]`, or defined intervals. Choosing the wrong window makes alerts either too slow or too noisy.

### 10.1. Design Questions

- Does a single occurrence require escalation?
- What count/rate is abnormal relative to typical daily traffic?
- Is the aggregation unit service, tenant, actor, or system-wide?
- How much does `event_time` diverge from `ingestion_time`?
- Must the condition hold continuously or merely exceed a total count?
- Is a recovery condition or hysteresis needed to stop alert flapping?
- Does the baseline shift by hour, day, or exam period?
- What maximum latency from event to notification is acceptable?

### 10.2. Comparing Three Rules

| Rule | Illustrative Logic | Benefit | Risk |
|---|---|---|---|
| A | Single `401` → alert | High sensitivity | Flood of benign failures |
| B | 10 auth failures / 5 min per actor | Cuts single-event noise | Easily misses slow or distributed probing |
| C | 10 auth failures / 5 min + other behavior + asset context | Can improve precision | Depends on multiple sources; misses if a source drops |

No single rule is “always best”. Choose based on detection objective, risk appetite, baselines, downstream triage capacity, and cost of misses.

### 10.3. Thresholds Are Not Absolute Measures of Risk

A `count > 10` threshold does not mean the 11th event is definitely an attack. It only surfaces an **investigation candidate**. Conversely, attackers can stay below thresholds or distribute attempts; supplement threshold detection with other controls, event correlation, or periodic risk-based reviews.

### 10.4. Short vs. Long Windows

- Short windows catch fast bursts but are noisier.
- Long windows are steadier yet slower and blend unrelated sources.
- Per-actor rules can miss low-and-slow attacks across actors.
- Service-wide rules can let high-volume tenants mask a small tenant.

Use risk-based segmentation where helpful, balancing **cost, privacy, cardinality, and alert volume**.

### 10.5. Event Time, Processing Time, and Late Arrivals

SIEMs handling delayed events must define window semantics: use `event_time` or `ingested_at`? If clocks drift or queues back up, ordering and correlation can break. Detection evidence should retain event, ingestion, evaluation, and notification timestamps to measure real delay.

## 11. Designing Authentication Alerts

### 11.1. Risk Scenarios

- Credential guessing or credential stuffing.
- Unusual MFA challenges or repeated failures.
- Successful login following notable failure sequences.
- Changes to recovery factors, MFA policies, or privileged sessions.
- Rarely used identities appearing in sensitive environments.
- Revoked credentials still used outside policy windows.

### 11.2. Suggested Rule Matrix

| Detection Objective | Signal | Initial Action |
|---|---|---|
| Detect login failure bursts | Auth failure counts by identity/source context | Triage root cause; do not assume compromise |
| Detect anomalous logins | Success event tied to new device/location/context | Verify risk per IdP and privacy policy |
| Detect critical MFA changes | MFA method/policy modification | Confirm approval and actor |
| Detect revoked credential use | Access attempts using revoked keys/tokens | Check revocation lifecycle and misuse |
| Detect IdP audit gaps | Collector heartbeat/log feed absence | Inspect telemetry; never treat “0 failures” as safe |

### 11.3. Avoiding Misattribution

A school with thousands of users shares proxies/NATs, so IP is not a reliable single-actor identity. Grouping strictly by IP merges legitimate users and drives false positives. Depending on purpose, combine verified principal pseudonyms, source context, device/session, and tenant boundaries with privacy safeguards.

### 11.4. Auto-Locking Accounts Should Not Be Default

Automatically locking every account after multiple login failures can be abused to cause denial of service, especially during exams. Automated response must weigh harm, blast radius, alternatives like step-up authentication or rate limiting, and approval authority. Alert rules should separate **detection** from **session termination or account disabling**, unless a playbook is explicitly approved and tested.

### 11.5. Limiting Personal Data in Logs

Authentication logs may include IP addresses, device identifiers, and user IDs. Minimize unnecessary detail, enforce retention, restrict access, and limit data sent over alert channels. Paging notifications typically need only rule ID, severity, service, window, and a link to an access-restricted internal case—never raw tokens or learner profiles.

## 12. Alert Rules for Authorization and Tenant Isolation in Spring Boot

### 12.1. Distinguishing Two Things to Prove

**Preventive objective:** the backend blocks requests trying to read another tenant's data or act without permission.

**Detective objective:** when suspicious unauthorized access patterns appear, the organization receives a timely signal to investigate.

These objectives are independent yet complementary. The backend might successfully deny every unauthorized request while no alert rule fires. Conversely, rules might fire hundreds of alerts while the API still leaks data if authorization is bypassed.

### 12.2. Signal for a Permission Denial Decision

Example `authorization_decision` event:

```json
{
  "schema_version": "1.0",
  "event_type": "authorization_decision",
  "service": "report-service",
  "environment": "staging",
  "action": "export",
  "resource_type": "class_report",
  "actor_kind": "user",
  "actor_ref": "synthetic-teacher-A",
  "decision": "deny",
  "reason_code": "cross_tenant",
  "request_id": "synthetic-request-002",
  "outcome": "no_export_job_created"
}
```

An application-emitted `outcome` is valid only if code actually verifies state. If an API returns `403` after publishing a queue message, logging `no_export_job_created` is **factually false**. Independent checks on job/event/storage state may be necessary when testing controls.

### 12.3. Instrumenting Metrics with Bounded Labels

In Java/Spring Boot with Micrometer, authorization decisions can be counted:

```java
// Illustrative instrumentation after the backend makes the actual decision.
// Counter names and tags in code are project-defined conventions.
public void recordAuthorizationDecision(
        MeterRegistry registry,
        String service,
        String decision,
        String reason) {

    Counter.builder("security.authorization.decisions")
        .description("Security authorization decisions")
        .tag("service", service)
        .tag("decision", decision) // Enum: allow / deny / error
        .tag("reason", reason)     // Bounded set of reason codes
        .register(registry)
        .increment();
}
```

**This is an illustrative snippet**, omitting imports, validation, and call sites. `reason` and `service` must come from an allowlist; never accept arbitrary request strings.

Important:

- Never put `userId`, `email`, tokens, `requestId`, or object IDs into metric labels due to **high cardinality, privacy risk, and storage cost**.
- Increment counters only once the decision type is known; distinguish `deny` from `error`.
- Do not assume denials always mean attacks; bursts of denials can reflect policy mismatches or client bugs.
- Emit detailed events with access controls for triage when aggregated metrics trigger.
- If tracking per tenant, check whether tenant counts are bounded and permitted in labels; generally keep sensitive IDs in event stores rather than metrics.

### 12.4. From Application to Prometheus

Micrometer/Prometheus exposition may convert `security.authorization.decisions` into a series such as `security_authorization_decisions_total` for counters, depending on naming conventions, registries, and versions. **Do not assume illustrative names exist verbatim**; inspect actual metrics output before writing rules with exact names.

Scrapers/collectors must protect metrics endpoints per policy. Metric metadata can reveal topology or system state even without passwords.

### 12.5. Positive and Negative Detection Tests

| Case | API / Security Behavior | Alert Behavior |
|---|---|---|
| Teacher A reads own results | Allow | No denial signal generated |
| Teacher A reads one tenant B result | Deny | Event logged; paging not necessarily triggered |
| Multiple cross-tenant requests in test window | All denied | Rule may fire per threshold |
| Valid request following a denial | Allow | No extra denial generated |
| Event missing valid `reason_code` | Reject/quarantine/log parser error per policy | Must not silently read as zero risk |
| Telemetry collector down | API still enforces permissions | Pipeline health alert fires; do not assume clean |
| Legacy API v1 bypasses authz | Preventive control failure | Requires success-anomaly coverage and pentest/regression tests, not just deny counts |

**Critical blind spot:** if BOLA causes the server to **allow** cross-tenant access, rules counting only `decision=deny` will miss it. Combine with anomalous export/download detections, access-control testing, and multi-layer assurance.

## 13. Prometheus Alert Rule Example: Measuring Denial Bursts

For applications exposing suitable counters, Prometheus rules can evaluate denial counts over a window.

### 13.1. PrometheusRule Example for Prometheus Operator

```yaml
# Example PrometheusRule CRD; metric names must be instrumented
# and verified in the live environment before deployment.
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: learning-security-alerts
  namespace: monitoring
  labels:
    role: security-alert-rules
spec:
  groups:
    - name: learning.security.authorization
      rules:
        - alert: CrossTenantAuthorizationDenialBurst
          expr: |
            sum by (service, environment) (
              increase(
                security_authorization_decisions_total{
                  decision="deny",
                  reason="cross_tenant"
                }[5m]
              )
            ) > 10
          for: 2m
          labels:
            severity: warning
            team: application-security
            control_id: DET-AUTHZ-001
          annotations:
            summary: "Unusual surge in cross-tenant authorization denials"
            description: >-
              Service {{ $labels.service }} in {{ $labels.environment }}
              recorded over 10 deny/cross_tenant decisions in a 5-minute window.
            runbook_url: "https://runbooks.example.org/security/cross-tenant-denials"
```

This is a **conditional example**, not a verified deployment configuration. The manifest requires the Prometheus Operator/CRD and matching rule selectors so Prometheus loads it. `example.org` is a placeholder domain, not a real runbook.

### 13.2. Interpreting the Expression Accurately

- `security_authorization_decisions_total` is an application-emitted counter.
- `increase(...[5m])` estimates the increase over 5 minutes, handling counter resets, but relies on sample continuity and can yield fractional floats from extrapolation.
- `sum by (service, environment)` aggregates across those two labels, without separating individual users or tenants.
- `> 10` is an illustrative threshold; it does not assert the 11th event is an attack.
- `for: 2m` requires the condition to persist across evaluation cycles before moving from `pending` to `firing`; it does not mean “count for the next 2 minutes exact”.
- `severity: warning` is a routing/policy label; it does not automatically reflect business impact in every case.

### 13.3. Do Not Forget Rule Loading and Notification

Valid YAML alone is insufficient. Confirm:

1. CRD/manifest is applied in the right cluster/namespace.
2. Prometheus selects the `PrometheusRule` and scrapes the targets.
3. Metrics carry `service`, `environment`, `decision`, and `reason` labels as expected.
4. The expression returns the expected vector on test data.
5. The rule transitions `pending → firing` per window/interval design.
6. Alertmanager receives the alert and applies routing/grouping/dedup as intended.
7. The right on-call responder receives notifications/acknowledgements.
8. Once the condition clears, the alert resolves properly.

### 13.4. Rule Limitations

This rule aggregates by `service`/`environment`, catching broad spikes without revealing specific actors or requests. Detailed investigation requires querying access-controlled log events. An actor can stay below threshold, distributed probes can blend in, and unauthorized `allow` bypasses remain invisible to this counter.

**An assurance claim for this rule must state accurately “detects bursts of deny decisions”**, never inflating it to “detects all cross-tenant intrusion attempts”.

## 14. Pitfalls in PromQL and Metric Monitoring

### 14.1. Counters, Rate, Increase, and Resets

Never compare a raw counter directly to an absolute integer like `security_authorization_decisions_total > 100` to detect bursts, since counters accumulate over process lifetimes. Use `rate` or `increase` over an appropriate window, accounting for scrape intervals and resets.

```promql
# Illustrative expressions; metrics are supplied by the application.

# Estimated total denied events over 5 minutes.
sum by (service) (
  increase(
    security_authorization_decisions_total{decision="deny"}[5m]
  )
)

# Denied events per second, averaged over 5 minutes.
sum by (service) (
  rate(
    security_authorization_decisions_total{decision="deny"}[5m]
  )
)
```

These two expressions have different units: `increase` yields **estimated events per window**, whereas `rate` yields **events per second**. Thresholds must match units.

### 14.2. Ratios Require Reliable Denominators

Example denial ratio:

```promql
sum by (service) (
  rate(
    security_authorization_decisions_total{decision="deny"}[5m]
  )
)
/
clamp_min(
  sum by (service) (
    rate(security_authorization_decisions_total[5m])
  ),
  0.001
)
```

This snippet is **mathematically illustrative only**; understand the semantics of total and denominator metrics. When the denominator approaches 0, ratios trigger meaningless spikes; `clamp_min` prevents division by zero but does not replace **minimum traffic checks**. For security alerts, combine a minimum count with a ratio to avoid noise at very low request rates.

### 14.3. Label Matching and Empty Vectors

When dividing two vectors, PromQL label matching can drop unmatched series silently without any error. If no `deny` occurs, a counter initialized lazily on the first denial may **have no series at all**, which differs from an existing series with value 0. Ensure instrumentation pre-initializes series or handle absence per policy, especially in tests.

### 14.4. Missing Data Is Not Healthy Data

If an exporter or collector is down, queries return empty. A rule like `sum(increase(...)) > 10` will not fire, yet that does not prove zero denied events occurred. Maintain **dedicated monitoring for telemetry health**: target availability, scrape errors, ingestion lag, missing log feeds, and last successful collection.

### 14.5. Limitations of `up`

Prometheus's `up` metric indicates target scrape status, not whether application audit events still emit or the end-to-end log pipeline works. A collector can report `up=1` while filters discard security events; therefore add synthetic heartbeat/event tests.

### 14.6. High Cardinality and Sensitive Labels

Never create time series per email, JWT, request ID, object ID, or URL with query parameters. That drives up cost and storage pressure, degrades query performance, and leaks sensitive data. Use bounded-cardinality labels such as `service`, `environment`, `decision`, `reason_code`, and controlled resource groups.

## 15. SIEM Example: Alerting on Privilege and Control-Plane Changes

Cloud audit alerts can detect **critical permission or security configuration changes**. Unlike Prometheus metrics, SIEMs typically evaluate event attributes, identities, context, and correlations.

### 15.1. Detection Hypothesis

> Broad administrative IAM privilege grants in production outside an approved workflow must generate a security alert to verify legitimacy and impact.

Evidence sources may include cloud control-plane audit logs, identity providers, change/approval systems, and resource inventories.

### 15.2. SIEM-Agnostic Query Pseudocode

```sql
-- Illustrative detection pseudocode; not verbatim runnable
-- across all SIEMs or all cloud providers.
SELECT event_time, cloud_account, actor_ref, action, resource_ref,
       request_id, change_reference
FROM normalized_cloud_audit_events
WHERE environment = 'production'
  AND event_category = 'iam_permission_change'
  AND action IN (
      'privilege_granted',
      'role_trust_policy_changed',
      'permission_boundary_removed'
  )
  AND event_outcome = 'success'
  AND NOT approved_change_matches(
      actor_ref, resource_ref, event_time, change_reference
  );
```

`approved_change_matches` is **hypothetical logic** that must be implemented and controlled. Specific SIEMs differ in query languages, event fields, provider action names, and join semantics. Never cite illustrative action names as proof of covering all AWS/Azure/GCP APIs.

### 15.3. Signals and Context to Preserve

| Attribute | Why It Matters |
|---|---|
| Cloud account/project | Avoid confusing staging with production |
| Actor principal and session | Know who requested the action |
| Action and resource | Distinguish narrow from broad grants |
| Outcome success/failure | A denied attempt differs from actually granted privileges |
| Change reference | Reconcile approval, timing, and scope |
| Trusted source context | Aids triage; do not rely solely on IP |
| Old/new policy diff if available | Understand extent of permission change |
| Time and ingestion lag | Assess freshness and response timing |

### 15.4. Tests and Exceptions

Perform **a controlled permission change on a dummy resource in a staging account** under an approved workflow to verify the rule ingests and routes events. Also test an approved change to confirm proper context enrichment; never suppress all IAM alerts simply because infrastructure deployments are running.

A rule may assign high severity to **successful unauthorized privileged grants** in production without automatically concluding compromise. On-call must reconcile change records, actor/session, and effective permissions.

### 15.5. Do Not Turn Allowlists into Blind Spots

If a rule ignores every action by service principal `ci-deployer`, compromised credentials for that principal could perform unexpected actions silently. Exceptions should bind **identity, resource/action, change window, approval, and expiration**, not account names alone.

## 16. Alerts for Kubernetes, Cloud Storage, and Pipelines

### 16.1. Kubernetes

| Risk Scenario | Observable Event | Example Alert Condition |
|---|---|---|
| Unusual privileged pod | Admission/audit event with sensitive security context | Pod outside approved exceptions uses prohibited config |
| New high-privilege ClusterRoleBinding | Kubernetes API audit change | Privileged binding created outside workflow |
| Security policy removed | Admission/policy config event | Required policy disabled/deleted |
| Anomalous service account token use | Workload identity/cloud audit, if available | Action/resource outside profile |
| Namespace network isolation drift | Network policy inventory/change event | Critical policy deleted/altered or connectivity test fails |
| Image outside approved release | Runtime image digest vs. deployment inventory | Unexpected digest/revision in scope |

Do not apply identical rules to every pod. Platform controllers, maintenance, and approved system namespaces may have legitimate differences requiring owned, reviewed exceptions.

### 16.2. Object Storage

Alerts can target:

- Public access or resource policies widened without approval.
- A principal abruptly reading/deleting unusual volumes of sensitive objects.
- Unusual signed URL/download activity by tenant/data classification.
- Changes to deletion/retention settings or encryption/key references.
- Interruptions to cloud audit or object-access feeds.

**High download volume is not automatically exfiltration**: releasing exam scores can cause legitimate spikes. Combine business calendars, principals, object scope, approvals, and detection confidence.

### 16.3. Pipeline Security Controls

| Control Failure | Alert Objective |
|---|---|
| SAST/SCA or security tests skipped on sensitive release | Alert on release lacking expected evidence |
| Branch protection modified | Notify on approval workflow changes |
| Artifact digest differs from tested build | Detect deployment drift |
| Secret appears in CI logs | Alert to restrict access and handle secret exposure |
| Collector/CI telemetry stops | Detect loss of assurance coverage |
| Expired exception still applied | Escalate unapproved residual risk |

These rules detect **operational and process deviations**, not just direct attacks. They are valuable because they alert when preventive controls or assurance gates are bypassed.

## 17. Alert Routing, Severity, Grouping, and Deduplication

### 17.1. A Correct Alert Sent to the Wrong Place Can Be Useless

A rule firing in Prometheus does not mean accountable responders know. Routing must define:

- An on-call team capable of receiving and acting.
- Appropriate priority tiers and on-call hours.
- Primary and fallback channels upon delivery failure.
- Dedup/grouping to prevent thousands of identical notifications.
- Escalation when unacknowledged within required timeframes.
- Channels fit for sensitive info, never embedding tokens/PII in notifications.

### 17.2. Severity Differs from Confidence and Priority

| Attribute | Meaning |
|---|---|
| **Technical severity** | Potential impact if the condition is true |
| **Detection confidence** | Reliability that the signal reflects the scenario |
| **Operational priority** | Urgency and resources required to respond |
| **Business criticality** | Assets, data, exam/grading periods |
| **Alert status** | Pending, firing, resolved, acknowledged, investigating |

A low-confidence rule may need async review; an unapproved production privileged IAM change may require paging. Priority must follow policy rather than arbitrary `critical` labels chosen by rule authors.

### 17.3. Grouping

If 500 pods of a service log errors simultaneously because the IdP is down, sending 500 pages makes no sense. Group by `alertname`, `service`, `environment`, or an incident correlation key. Overly broad grouping, however, can mask distinct incidents across different tenants or data classifications.

### 17.4. Deduplication

Deduplication prevents an actively firing alert instance from creating new tickets every evaluation cycle. Define stable **fingerprints/group keys** and rules for distinguishing new occurrences after resolution.

### 17.5. Suppression and Maintenance Windows

- **Silence** temporarily mutes notifications without necessarily stopping rule evaluation.
- **Inhibition** suppresses secondary alerts when a primary root-cause alert is already firing.
- **Maintenance windows** can curb false positives during approved changes.
- **Exceptions** must specify scope, owner, reason, approval, and expiration.

Never silence all security alerts for days just because a deployment is underway. Real incidents can occur during maintenance windows; separate noise-prone alerts from high-risk alerts that must still reach on-call.

### 17.6. Illustrative Alertmanager Config

```yaml
# Illustrative Alertmanager configuration fragment.
# Do not deploy verbatim without verifying receivers,
# root route, secrets, routing policy, and version.
route:
  receiver: "general-triage"
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - 'team="application-security"'
      receiver: "appsec-triage"
receivers:
  - name: "general-triage"
  - name: "appsec-triage"
```

In this example, receivers lack `email_configs`/`webhook_configs`, so **external notification delivery is not yet proven**. The file illustrates routing structure only; configure real channels, store credentials in a secret manager, test delivery, and curb content leakage.

## 18. Runbooks, Triage, and Incident Response

### 18.1. Why Runbooks Must Accompany Rules

A “CrossTenantAuthorizationDenialBurst” alert tells responders nothing about what to do unless paired with:

- Objective and firing conditions.
- Potential benign causes.
- Data sources and example events.
- Scope, affected service, and minimized tenant context.
- Safe correlation queries and charts.
- Escalation triggers.
- Permitted actions versus actions requiring approval.
- Finding/incident creation, handover, and evidence retention procedures.
- Owner and review cadence.

### 18.2. Runbook for Cross-Tenant Denial Bursts

1. **Verify the rule:** alert ID, label scope, expression version, firing window, observed value.
2. **Check the pipeline:** are sources active; are metrics/logs experiencing ingestion errors?
3. **Inspect audit context:** actor type, service, API action, resource type, release version, recent change events.
4. **Check justified false positives:** approved test automation, migrations, client bugs, role mapping updates.
5. **Assess scope and trends:** affected identities/tenants, denied vs. allowed ratios, time series, related signals.
6. **Verify preventive controls:** were unauthorized requests truly blocked before side effects; coordinate with service owner.
7. **Escalate when warranted:** signs of data exposure, successful unauthorized access, credential compromise, or exploitation.
8. **Execute authorized response:** containment, credential rotation, rate limiting, or incident response; never auto-lock users without approval.
9. **Record outcome:** benign, confirmed finding, incident, telemetry defect, or inconclusive, with redacted evidence.
10. **Feedback:** update rules/runbooks, regression tests, and monitoring as needed.

### 18.3. Alerts Do Not Automatically Confirm Attacks

Suppose an instructor was reassigned to a different class, yet a cached client keeps calling the old API. The backend properly denies requests per policy; the rule fires accurately on the condition, but the cause is **client configuration drift**, not necessarily malicious intent. The detection remains valuable by surfacing a defect to fix.

### 18.4. When Is It an Incident?

Incident criteria must follow organizational policy. Indicators such as unauthorized reads of real data, admin role abuse, or credential compromise may require immediate escalation, evidence preservation, and containment. **Never classify every denied request as a security breach**, yet never ignore confirmed unauthorized successes.

### 18.5. Automated Response Requires Guardrails

Auto-locking accounts, revoking roles, or blocking entire traffic sources can disrupt classes, exams, or critical services. Evaluate false positives, blast radius, recovery, authorization, and approvals; test in isolated environments with auditing. Start with human-approved tickets/notifications before destructive actions.

## 19. Ensuring Reliable Observability Pipelines

### 19.1. Monitoring the Monitoring System

A detection system can fail silently without independent self-monitoring. Track:

| Health Signal | Question |
|---|---|
| **Source coverage** | Is every in-scope service/account/region sending events? |
| **Collector availability** | Are agents/forwarders running? |
| **Ingestion lag** | How late do events arrive relative to `event_time`? |
| **Drop/rejection count** | Are parsers, quotas, or buffers dropping events? |
| **Rule evaluation health** | Are rules loaded, and do queries/evaluations error? |
| **Notification delivery** | Do alerts reach receivers, or retry/timeout? |
| **Routing ownership** | Are receivers and on-call schedules still valid? |
| **Synthetic heartbeat** | Do end-to-end test events produce expected alerts? |
| **Storage retention** | Are evidence logs retained for the required period? |
| **Integrity/access changes** | Did anyone disable logging/rules or delete evidence improperly? |

### 19.2. Heartbeat and Absence Alerts

For an audit source expected to emit periodic heartbeats, alert when heartbeats go missing past a threshold. Check:

- Is the source actually designed to emit heartbeats at a stable cadence?
- When no business events occur, is there a way to confirm the collector is alive?
- If heartbeats are delayed by network lag, do alerts behave reasonably?
- Is an independent source used to detect failure of the rule engine itself?

If a source emits events only upon violations, **zero events** may be normal; absence of violation events cannot prove collector health.

### 19.3. Event Delivery Semantics

Pipelines may be at-most-once, at-least-once, or use distinct deduplication. **Duplicated events** can trigger false counting alerts; **dropped events** cause missed detections. Define event IDs, duplicate handling, retry behavior, and lag; never assume events are recorded exactly once system-wide.

### 19.4. Time and Clock Synchronization

If cloud audit logs, Java services, and SIEMs suffer clock skew, correlations like “role granted → file downloaded” can invert chronologically. Record event/ingest times, configure NTP/trusted time and tolerances, and define re-evaluation or backfill policies for late events where meaningful.

### 19.5. Fail-Safe Behavior for Detective Controls

A disabled rule does not automatically mean business requests must halt; that depends on risk/controls. However, raise a **monitoring gap finding** and escalate appropriately, especially when detection serves as a compensating control for accepted risk.

## 20. End-to-End Alert Rule Testing

**Alert testing** goes beyond verifying an expression passes on a test vector. Prove the chain from emitter to recipient and response inside an authorized environment/path.

### 20.1. Testing Levels

| Level | Target | Evidence |
|---|---|---|
| **Syntax/static** | YAML, queries, schemas, rule labels | Lint/parse tests |
| **Unit evaluation** | Thresholds/windows/grouping on sample data | Expected vs. actual firing tests |
| **Source instrumentation** | App/cloud emits accurate events | Test log/metric audit samples |
| **Pipeline ingestion** | Collector/parser stores accurate events | Source → normalized record traces |
| **Evaluation integration** | Engine receives data and fires accurately | Rule status, evaluation logs |
| **Notification** | Routing/dedup/receivers | Delivery receipts, test channels |
| **Triage operational** | On-call receives and follows runbook | Acknowledgements, triage records |
| **Failure-mode** | Event drops, collector down, schema drift | Missing-data alerts/findings |
| **Regression** | Rules keep working across releases/configs | Versioned tests + evidence |

### 20.2. Positive Tests

Positive tests safely produce **alert-worthy signals**:

- Send denied requests using test identities and dummy data exceeding illustrative thresholds.
- Trigger privileged configuration changes **on dummy resources with authorization**, never production admin grants.
- Emit synthetic events with defined schemas and test markers for tracing.
- Verify exact rule firing, groups/labels, receivers, and runbooks.

### 20.3. Negative Tests

Confirm no unintended alerts fire:

- A single denial below threshold.
- Successful authorized user requests.
- High volumes of legitimate requests during exam windows.
- Wrong event types or out-of-scope environments.
- Test fixtures tagged inside approved suppression scopes.
- Events with duplicate IDs under clear dedup semantics.
- Rule evaluations below threshold sending no pages.

### 20.4. Boundary Tests

| Scenario | What to Verify |
|---|---|
| Exactly at threshold | `>` and `>=` behave accurately |
| Just above threshold | Triggers per expected logic |
| Events before/on window boundary | Rule handles time boundaries accurately |
| Metric counter reset | Rule does not fire spuriously on reset |
| One missing label | Rule does not silently drop all coverage |
| Late-ingested events | Handled per time policy with known limits |
| Rule engine restart | Pending/firing semantics match tool and version |
| Maintenance silence | Strictly scoped and expires on time |
| Duplicate events | Do not inflate counts beyond policy |
| Unreachable receiver | Retries/escalation or delivery failure detected |

### 20.5. Avoiding Unnecessary Impact

Never generate thousands of failed logins in production just to test an alert. Use **test tenants/identities**, lower staging thresholds, event fixtures, or dummy replays with appropriate permissions. If testing directly in authorized production, enforce tight impact plans and boundaries so real users are never locked out or disrupted.

### 20.6. Testing Alertmanager / Notification Paths

An engine rule test can PASS while its route points to no receiver. Therefore run end-to-end tests with synthetic alerts or controlled events, verifying timestamps:

`event emitted → collected → rule firing → receiver accepted → human acknowledgement`.

If any hop lacks evidence, claims of **end-to-end detection delivery** remain incomplete.

## 21. Alert Rules as Code: Versioning, CI/CD, and Rollout

### 21.1. Why Govern Rule Changes?

Changing `> 10` to `> 1000` can wipe out coverage; renaming a `team` label can route alerts to an unmonitored receiver; editing a parser can break filter matching. Alert rules therefore require review like any security control.

### 21.2. Controlled Lifecycle

```mermaid
flowchart LR
    H["Detection hypothesis"] --> PR["Rule PR + owner + runbook"]
    PR --> ST["Static lint + rule unit tests"]
    ST --> INT["Test collector + evaluation + routing"]
    INT --> CAN["Staging / canary rollout"]
    CAN --> PROD["Production activation"]
    PROD --> OBS["Quality + pipeline health monitoring"]
    OBS --> TUNE["Tuning + change review"]
    TUNE --> PR
```

### 21.3. Illustrative Pipeline

```yaml
# Pseudocode, not configuration for a specific CI provider.
pipeline: security-alert-rule-validation
inputs:
  rule_id: "DET-AUTHZ-001"
  source_commit: "<reviewed-commit>"
steps:
  - validate_rule_schema_and_owner
  - lint_query_and_static_security_labels
  - verify_required_metrics_and_event_fields
  - evaluate_unit_fixtures_for_threshold_windows
  - test_grouping_dedup_suppression
  - simulate_collector_missing_data_and_schema_change
  - deploy_rule_to_isolated_staging
  - emit_authorized_synthetic_events
  - assert_firing_resolved_and_notification_delivery
  - confirm_runbook_and_oncall_receiver
  - store_redacted_evidence_and_limitations
  - approve_change_and_rollout_with_monitoring
gate:
  syntax_or_logic_failure: "BLOCK"
  required_detection_test_missing: "REVIEW_OR_BLOCK_PER_POLICY"
  notification_route_missing: "BLOCK_CRITICAL_RULE"
  collector_gap: "INCONCLUSIVE_NOT_PASS"
outputs:
  - "rule-version-and-approvals"
  - "unit-and-integration-test-results"
  - "end-to-end-delivery-evidence"
  - "risk-and-exception-decisions"
```

### 21.4. Testing Rules with Test Vectors

For Prometheus, `promtool check rules` and `promtool test rules` can be used where appropriate; unit tests define input series and expected alert outcomes at specific timestamps. Yet **passing rule unit tests does not prove the application emits the metric or notifications work**. Those require integration/end-to-end tests.

### 21.5. Canary and Shadow Mode

For new potentially noisy rules:

1. Run queries and log evaluation results without paging on-call.
2. Compare outputs against labeled test events and normal traffic.
3. Tune thresholds, windows, and grouping.
4. Enable limited routing to the deploying team and verify runbooks.
5. Activate under production policy and monitor noise/delivery.

**Shadow mode is neither a preventive control nor fully operational alerting**. If risk requires immediate detection, leaving rules in shadow mode long-term must be tracked as a gap or exception.

### 21.6. Managing Rollbacks

If a new rule floods pagers, rollback/tuning may be needed to protect operations. However, reverting to an old rule can reopen blind spots; record risk, owner, and temporarily throttle or reroute rather than disabling unconditionally. Audit such changes and set review conditions.

## 22. Evaluating Detection Quality: Precision, Recall, and False Negatives

A rule firing few alerts is not necessarily good; it may miss every critical behavior. A rule firing many alerts is not necessarily bad; real risk may be spiking. Distinguish **signal quality** from **alert volume**.

### 22.1. Outcome Confusion Matrix

Given a reliably labeled set of scenarios:

| | Truly Alert-Worthy | Truly Benign |
|---|---:|---:|
| **Rule alerts** | True positive (TP) | False positive (FP) |
| **Rule stays silent** | False negative (FN) | True negative (TN) |

On test sets with trustworthy ground truth:

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

\[
\text{False Positive Rate} = \frac{FP}{FP + TN}
\]

**Precision** answers: among generated alerts, what fraction truly warranted attention per the test set definition?

**Recall** answers: among target scenarios in the test set, what fraction did the rule catch?

These metrics **depend on how ground truth and test scope are defined**. In live operations, false negatives are rarely fully observable; precision/recall on labeled sets are scoped estimates and never replace threat modeling.

### 22.2. Test-Data Evaluation Example

Suppose 100 labeled scenarios exist: 20 alert-worthy and 80 normal. The rule alerts on 16 true scenarios and 8 normal scenarios:

- TP = 16, FP = 8.
- FN = 4, TN = 72.
- Precision = 16 / (16 + 8) ≈ 66.7%.
- Recall = 16 / (16 + 4) = 80%.
- False positive rate = 8 / 80 = 10%.

These figures help **compare configurations within the same test set**; they do not prove production recall is 80%, as traffic, actor behavior, and attack patterns differ.

### 22.3. The Base-Rate Problem

When real attacks are rare against millions of legitimate requests, even a small false positive rate yields many false alerts. High-quality security alerting therefore combines:

- Signals enriched with asset/identity/approval context.
- Grouping and deduplication to curb duplicate notifications.
- Baseline-validated thresholds and windows.
- Multi-signal independent correlation when appropriate.
- Confidence and operational priority tiering.
- Expert reviews grounded in labeled incidents/synthetic tests.

**Never chase high precision by raising thresholds until attacks are missed.** Balance against false-negative costs, risk severity, and response capacity.

### 22.4. Measuring Response Timestamps Across Milestones

| Milestone | Symbol | Meaning |
|---|---|---|
| Event occurred | `t0` | From producer or test fixture |
| Collector received | `t1` | Ingestion delay |
| Rule fired | `t2` | Evaluation/window latency |
| Notification reached receiver | `t3` | Delivery delay |
| On-call acknowledged | `t4` | Acknowledgement latency |
| Active handling began | `t5` | Response latency |

Measurable intervals:

- **Time to detect** = `t2 - t0`.
- **Time to notify** = `t3 - t0`.
- **Time to acknowledge** = `t4 - t3`.
- **Time to respond** = `t5 - t0` per program definition.

Measure latency using trustworthy synchronized clocks and document assumptions; skewed clocks or replayed events distort numbers.

### 22.5. Alert Fatigue and Handling Capacity

On-call teams bombarded with alerts lacking runbooks start ignoring critical signals. Track **alerts per shift, duplicate ratio, unacknowledged alerts, false-positive themes, time-to-triage**, and runbook quality.

The goal is not “zero alerts”, but **detecting true risks and routing actionable signals to responders** without overwhelming response capacity.

## 23. Assurance Matrix: Detection Claim – Rule – Test – Evidence

### 23.1. Testable Claims

| Claim ID | Security / Detection Claim | Rule / Controls | Evidence |
|---|---|---|---|
| **CLM-ALERT-01** | Denied cross-tenant requests are fully logged in scope | App security event instrumentation | Synthetic request → event, source coverage |
| **CLM-ALERT-02** | Bursts of cross-tenant denials are detected per criteria | Rule DET-AUTHZ-001 | Rule unit tests, firing traces |
| **CLM-ALERT-03** | Critical IAM privilege changes are monitored | Cloud IAM change rule | Cloud audit events + change approval correlation |
| **CLM-ALERT-04** | Control-plane audit gaps are not mistaken for healthy | Collector/heartbeat rule | Missing-feed simulation and health alerts |
| **CLM-ALERT-05** | Detections reach accountable responders | Routing/receiver/on-call config | Synthetic notifications + acknowledgements |
| **CLM-ALERT-06** | Alerts have response and escalation paths | Runbook, triage workflow | Triage/test outcomes, escalation evidence |
| **CLM-ALERT-07** | Rules do not cause excess noise on tested normal traffic | Negative/baseline tests | Labeled test sets, FP measurements |
| **CLM-ALERT-08** | Events and evidence are protected | Log access, redaction, retention | Redaction tests, access controls, audits |
| **CLM-ALERT-09** | Rules keep working across deploys and schema updates | Rule-as-code, regression, drift detection | PRs, CI, live rule evaluations, versions |
| **CLM-ALERT-10** | Unobservable gaps are governed | Inventory + collector health | Coverage reports and gap/finding records |

### 23.2. Evidence for Three Distinct Claims

**Claim A: “The rule exists in source control”**

Evidence: reviewed Git commit and passing YAML parser.

**Claim B: “The rule is loaded in the monitoring engine”**

Evidence: active rule inventory, evaluation state, and deployment/config version.

**Claim C: “The rule detects accurately and notifies within required time”**

Evidence: test events, collector logs, evaluation/firing, routing, delivery receipts, acknowledgements, and measured latency.

**Never use evidence for Claim A to assert Claim C.**

### 23.3. Evaluation Status Matrix

| Situation | More Accurate Conclusion |
|---|---|
| Rule exists in Git but not deployed | `DESIGNED/NOT_DEPLOYED`, not operational PASS |
| Rule loaded, no test events executed | `IMPLEMENTED_NOT_VERIFIED` |
| Test event emitted but dropped by parser | `CONTROL_FAILED` or telemetry finding |
| Rule fires accurately but receiver missing | Notification control failure |
| Receiver accepted but no acknowledgement | Detection delivery observed; response claim insufficient |
| No logs due to collector failure | `INCONCLUSIVE/NOT_ASSESSED` for activity; pipeline gap |
| Rule passes on fixtures, untested in prod topology | PASS in test scope; document limitation |
| Alert suppressed under valid exception | Neither auto-fail nor pass; check scope and risk decision |
| Rule misses legacy API outside test inventory | Open coverage gap and review broader scope claim |

An **assurance decision** must distinguish *no suspicious behavior existed* from *no data existed to evaluate*.

## 24. Sample Alert Rule Evidence Record

A record linking threat scenario, rule config, version, assessment outcome, and recipient.

```yaml
evidence_id: "EV-ALERT-DEMO-007"
control_id: "DET-AUTHZ-001"
claim_id: "CLM-ALERT-02"
requirement_id: "REQ-DETECTION-TENANT-01"
rule:
  name: "CrossTenantAuthorizationDenialBurst"
  source_commit: "<reviewed-rule-commit>"
  active_rule_version: "<observed-rule-revision>"
  engine: "prometheus"
  environment: "staging-isolated"
scope:
  service: "report-service"
  cluster: "<cluster-id>"
  namespace: "learning"
  application_image_digest: "sha256:<observed-image-digest>"
  tenant_fixtures: ["tenant-A", "tenant-B"]
test:
  id: "DET-T-05"
  objective: "Synthetic denied requests generate alert"
  authorized_source: "test-tenant-fixtures"
  expected:
    unauthorized_requests: "denied, no export side effects"
    alert_firing: true
    routed_receiver: "appsec-triage"
    notification: "delivered within approved limit"
  actual:
    authorization_decisions: "DENY"
    alert_firing: true
    routed_receiver: "appsec-triage"
    notification: "delivered in synthetic test"
  outcome: "PASS_WITH_LIMITATIONS"
timing:
  event_time: "<UTC-t0>"
  ingestion_time: "<UTC-t1>"
  firing_time: "<UTC-t2>"
  delivery_time: "<UTC-t3>"
evidence:
  - "restricted://<redacted-app-event>"
  - "restricted://<metric-and-rule-evaluation>"
  - "restricted://<notification-delivery>"
  - "restricted://<authorized-test-approval>"
quality:
  required_event_fields_present: true
  ingestion_healthy_for_test: true
  collector_scope_verified: "staging-only"
  limitations:
    - "Production accounts/regions were not tested"
    - "Does not prove detection of all BOLA variants"
owner: "application-security"
reviewer: "<authorized-assurance-reviewer>"
reviewed_at: "<UTC-timestamp>"
```

This template is an **illustrative scenario, not a real test execution**. Any `PASS_WITH_LIMITATIONS` value must be replaced with actual observed results in practice. Evidence stores should restrict access and retain references rather than pasting full requests/logs into tickets.

### 24.1. Fields Required for Auditability

- Who created/configured the rule, who reviewed it, and when.
- Rule ID, query, engine/tool version, labels, and active config.
- Data sources plus resource/environment coverage.
- Test fixtures, expected/observed behavior, and timings.
- Notification delivery and acknowledgements if required by claim.
- Any suppressions/exceptions and approvals.
- Outcome, limitations, and next-action owner.
- Artifact identities: source commit, deployment revision, and runtime image where relevant.

### 24.2. Integrity Does Not Equal Correctness

Hashing a log file shows content did not change relative to the digest, yet does not confirm the right application emitted the log or received all events. Producer/pipeline provenance and validation are required. A signed log can still record the wrong `decision` due to buggy application instrumentation.

### 24.3. Protecting Triage Data

Alert evidence can expose user identities, login patterns, or network topology. Separate minimal notification payloads from restricted investigative case stores. Enforce access, retention, export, redaction, deletion, and audit controls on evidence per organizational data policy.

## 25. End-to-End Case Study: Detecting Cross-Tenant Exam Result Access Bursts

### 25.1. Architecture and Requirements

A multi-tenant learning platform comprises:

- `result-service`: reads results and checks object ownership.
- `report-service`: creates export jobs.
- `report-worker`: consumes queue messages and builds PDFs on object storage.
- `identity-provider`: issues tokens for learners/teachers/admins.
- `PostgreSQL`: stores results, classes, and tenant relationships.
- `Prometheus`: scrapes application metrics.
- `Central log/SIEM`: collects security events and cloud audits.
- `Alertmanager/on-call`: routes and handles alerts.

```mermaid
flowchart LR
    C["Teacher A (test)"] --> GW["Gateway"]
    GW --> API["Result / Report API"]
    API --> DB[("Per-tenant DB")]
    API --> QUE["Export Queue"]
    QUE --> WK["Report Worker"]
    WK --> OBJ[("Object Storage")]
    API --> EVT["Structured security events"]
    EVT --> SIEM["Event pipeline / SIEM"]
    API --> MET["Micrometer metrics"]
    MET --> PRO["Prometheus rules"]
    PRO --> AM["Alertmanager"]
    SIEM --> AM
    AM --> SOC["On-call / Security triage"]
    SOC --> EV["Incident / finding / assurance evidence"]
```

**Requirement REQ-AUTHZ-01:** users in tenant A must not read, modify, or export tenant B's results.

**Requirement REQ-DET-01:** abnormal bursts of denied cross-tenant attempts must be detected and routed to the accountable team within approved operational limits.

**Requirement REQ-AUDIT-01:** critical events must be recorded completely, scrubbed of secrets, and traceable.

**Requirement REQ-OPS-01:** when collectors or routing lose capability, security operations must be alerted to the monitoring gap.

### 25.2. Risk Scenarios

| Risk ID | Risk Scenario | Detection Goal |
|---|---|---|
| R-01 | Teacher A repeatedly accesses tenant B objects | Detect burst of denied authz attempts |
| R-02 | Legacy API permits cross-tenant reads | Detect anomalous successful access where data exists, plus test preventive controls |
| R-03 | Worker exports file even when API returned deny | Detect side-effect inconsistency and inspect jobs/files |
| R-04 | Worker's cloud IAM role gets escalated | Alert on risky IAM changes lacking approval |
| R-05 | Rule/collector gets disabled | Alert on coverage loss; never equate “0 alerts” with safety |
| R-06 | Legitimate teacher exports own class reports repeatedly during exams | Distinguish expected surge from abuse |
| R-07 | Users locked out by overly aggressive automation | Prevent automated responses causing unintended DoS |

### 25.3. Selecting Two Primary Alert Rules

**DET-AUTHZ-001:** Denial bursts by `service/environment` in a short window; illustrative condition `>10 denials/5m` with persistence. Alerts are investigation candidates, not automatic proof of compromise.

**DET-IAM-002:** Successful privileged IAM changes outside approved workflows; attaches account, actor, resource, action, and change record. Alerts tiered by asset risk.

**Companion controls:** collector heartbeats, rule evaluation health, route delivery checks, periodic access-control regression tests, and audit coverage inventories.

### 25.4. Test Matrix

| Test | Scenario | Expected API / Control | Expected Alert |
|---|---|---|---|
| T-01 | Teacher A reads valid object A | `ALLOW` | No denial burst |
| T-02 | Teacher A reads one dummy object B | `DENY`, no data leaked | Event logged; alert not yet needed |
| T-03 | Synthetic sequence exceeds threshold | All requests denied | DET-AUTHZ-001 fires, delivered properly |
| T-04 | Teacher A exports valid class A repeatedly within approved bounds | Allow per policy | Not misclassified as cross-tenant attack |
| T-05 | API returns deny yet worker still creates job B | Preventive control finding | Side-effect inconsistency test fails; separate alert if configured |
| T-06 | Approved test IAM change in staging | Per change policy | Rule annotates/excludes legitimately |
| T-07 | Synthetic privileged change lacking approval in fixture | Per test setup | DET-IAM-002 candidate alert |
| T-08 | Collector stopped in controlled lab | API still enforces permissions | Gap alert / monitoring evidence |
| T-09 | SIEM parser fails to recognize new schema | Events not counted properly | Pipeline/tests must report ERROR |
| T-10 | Alert rule fires while receiver temporarily unreachable | Detection fires | Delivery failure/retry evidenced |
| T-11 | Service restart resets counter | Authz unaffected | No spurious false alert on reset |
| T-12 | Maintenance window expires | Rule keeps observing | Notifications resume per routing policy |

### 25.5. A Complete Evidence Journey

```text
1. Synthetic teacher-A requests synthetic result-B.
2. Application verifies actor/tenant/object and returns DENY.
3. Security event is emitted with verified reason_code.
4. Metric counter increments; no userId or resultId is metric label.
5. Collector receives event and scrape succeeds.
6. Rule evaluates within configured window; alert becomes FIRING.
7. Alertmanager groups and delivers message to AppSec receiver.
8. On-call acknowledges test alert and follows runbook.
9. Test artifacts record expected/actual, timestamps and limitations.
10. Assurance reviewer accepts claim only for tested scope.
```

**Limitation:** this path does not prove the API is free of BOLA—it proves denied attempts are detected when rule conditions hold. Proving access control requires separate security tests and side-effect assertions.

### 25.6. A Real Technical Failure

Suppose event logs for T-03 still contain all requests, yet the `reason` metric tag changed from `cross_tenant` to `tenant_mismatch` in a new release. The rule filtering the old tag stops matching; dashboards show 0 alerts.

This is a **schema/metric contract regression**. Remediation:

1. Identify which build introduced the schema change.
2. Determine why rule-as-code tests missed it.
3. Fix instrumentation/rule per an approved, versioned contract.
4. Add negative/positive tests and collector contract tests.
5. Deploy via controlled rollout and test end-to-end alert delivery.
6. Assess the blind-spot timeframe and whether historical events need review.
7. Document findings/evidence for the detection gap and close after retest.

### 25.7. A False-Conclusion Case

If a rule fires no alerts because zero denied requests occurred, yet legacy API v1 allows unauthorized reads, “no firing alerts” **does not prove the API is secure**. Test business authorization, inspect unusual `allow` events if signals exist, and investigate alternate API paths.

### 25.8. Scoped Assurance Conclusion

> “On staging release R, using tenant A/B test identities, rule DET-AUTHZ-001 detected synthetic bursts of authorization denials, Alertmanager delivered notifications to the designated receiver, and acknowledgement occurred within the test window. The DR cloud account, API v1, and production traffic were not evaluated; this conclusion does not prove every cross-tenant access attempt is detected.”

This is superior to “Monitoring is secure” because it specifies **subject, evidence, timing, control outcome, and limitations**.

## 26. Triaging Findings and Remediating Alert Rules

### 26.1. Issue Classification

| Observation | Issue Category |
|---|---|
| Events not emitted | Producer instrumentation defect |
| Events emitted but not ingested | Pipeline/collector defect |
| Events ingested but filter misses | Rule logic/schema defect |
| Rule fires too often on valid behavior | Tuning/false-positive issue |
| Rule misses defined scenario | Detection coverage/false-negative issue |
| Rule fires without a receiver | Routing/delivery defect |
| Receiver gets alert without owner/triage | Operational response defect |
| Rule silenced past expiration | Exception/governance defect |
| Cloud region lacks logs/collectors | Evidence/coverage gap |
| API permits unauthorized action while rule runs | Separate preventive control failure |

### 26.2. Handling Workflow

1. **Validate:** verify test harness, event sources, observations, and expected conditions.
2. **Scope:** which services, environments, rules, versions, and resources are affected?
3. **Risk:** does the detection gap blind a critical control or invalidate a conditional exception?
4. **Containment:** if needed, enable fallback rules, tighten monitoring, and restrict exposure within authority.
5. **Root cause:** instrumentation, schema, query, data lag, routing, or response workflow?
6. **Remediation:** fix at the authoritative source, review, and deploy through proper release channels.
7. **Retest:** synthetic end-to-end events, negative cases, and delivery evidence.
8. **Closure:** risk owner/assurance reviewer verifies exact scope and records residual gaps.
9. **Prevention:** contract tests, drift monitoring, and periodic rule quality reviews.

### 26.3. When a Rule May Need Rollback

If a threshold update causes nonstop paging during exams, quickly evaluate impact on SOC/on-call. Temporarily curb noise by adjusting grouping/routing while documenting reason, scope, duration, and substitute monitoring. Never turn off all alerting without analyzing residual risk.

### 26.4. Distinguishing Alert Receipt from Incident Confirmation

An alert may close after triage with an outcome such as:

- `CONFIRMED_INCIDENT`.
- `CONFIRMED_SECURITY_FINDING`.
- `BENIGN_APPROVED_ACTIVITY`.
- `EXPECTED_TEST`.
- `CLIENT_OR_CONFIGURATION_DEFECT`.
- `FALSE_POSITIVE_RULE_LOGIC`.
- `INCONCLUSIVE_MISSING_DATA`.

Each outcome needs rationale and evidence links where appropriate. “Dismissed” without justification creates future blind spots.

### 26.5. Exceptions for Detective Controls

If an alert rule must be disabled while fixing a pipeline, document **risk owner, scope, expiration, rationale, compensating controls, and retest plan**. Particularly when a rule serves as a compensating control for an unfixed finding, disabling it can invalidate the prior exception and require escalated risk review.

## 27. Governance, Responsibilities, and Rule Review Triggers

| Role | Responsibilities |
|---|---|
| **Security architect/AppSec** | Risk scenarios, detection objectives, requirement and control mappings |
| **Application team** | Emit standardized security events, instrumentation, and regression tests |
| **Platform/SRE** | Telemetry collectors, Prometheus/Alertmanager, pipeline reliability |
| **SOC/Security operations** | Rule triage, runbooks, escalation, and incident classification |
| **Cloud/IAM team** | Cloud audit sources, identity change semantics, resource ownership |
| **Data/privacy owner** | Data minimization, legal/contractual retention, and sharing rules |
| **Detection engineering owner** | Rule logic, thresholds, tests, tuning, and versioning |
| **Risk owner** | Exceptions and residual risk within authority |
| **Release/change approver** | Activate/rollback decisions grounded in risk and tests |
| **Assurance/audit reviewer** | Evaluate claims, evidence coverage, freshness, and limitations |

### 27.1. Mandatory Review Triggers

- API changes status/reason codes or security event schemas.
- Changes to authentication providers, token validation, or authorization architecture.
- Adding new tenants, regions, accounts, clusters, or environments.
- Services shifting from synchronous paths to queue/worker paths.
- Changing logging agents, SIEM query engines, scrape intervals, or metric names.
- High alert noise, false positives, missed detections, or new findings.
- An IAM/security control is altered, disabled, rolled back, or changes ownership.
- Changing release conditions, threat intelligence, or data sensitivity levels.
- Expiring exceptions/silences or changing on-call receivers.
- Drills or incidents revealing flawed runbooks or delivery paths.

### 27.2. There Is No Universal Threshold

Rules for a learning platform experiencing exam-hour traffic spikes behave differently from an internal admin API handling a few calls a day. Thresholds, windows, and paging policies need **baselines + review history + test evidence**, rather than copying community rules blindly and assuming accuracy.

### 27.3. Governing the Source of Truth

Manage rule definitions, labels, routing, and runbook references in a versioned source supporting reviews/rollbacks, with reconciliation against live runtime rules. Direct UI edits in production cause code and runtime drift; audit and reconcile via change management.

### 27.4. Independence and Auditing

For critical detective controls, independent testing or security reviewer sign-off may be required, at least on major changes. Still, **independent approval does not replace end-to-end evidence**; reviewers must still see that the pipeline ran and notifications arrived where intended.

## 28. Operational Metrics and Common Pitfalls

### 28.1. Metrics to Track

| Metric | Use | Interpretation Pitfall |
|---|---|---|
| **Detection rule coverage** | Do critical risk scenarios have rules/tests? | Having rules does not mean effective detection |
| **Signal/source coverage** | How many services/accounts/regions emit schema-valid logs? | Resources lacking data cannot count as compliant |
| **Rule test pass rate** | How many logic and end-to-end tests pass? | Separate skipped/errored tests |
| **False positive review rate** | Identifies noisy sources needing tuning | Never silence noise by disabling all rules |
| **Estimated recall on labeled test set** | How many labeled scenarios are caught? | Do not extrapolate to absolute production recall |
| **Alert volume per on-call shift** | Responder workload | High alert counts may reflect real incidents |
| **Duplicate/grouping ratio** | Are duplicate alerts controlled effectively? | Overbroad grouping can mask distinct incidents |
| **Time to detect/notify/acknowledge** | End-to-end latency | Synchronize timestamp definitions |
| **Rule evaluation failures** | Query/timeout/evaluation errors | Alerts fail to fire when the engine errors |
| **Collector lag/drop rate** | Signal reliability | Zero drops from a dead collector is meaningless |
| **Notification delivery success** | Do receivers actually receive messages? | Delivery receipts are not human acknowledgements |
| **Alert-to-finding/incident quality** | Triage and feedback quality | Labels depend on review discipline |
| **Suppression/exception age** | Are temporary blind spots reviewed? | Unbounded silences create lasting risk |
| **Schema/version drift** | Do rules still match post-release events? | Requires contract tests and live checks |
| **Evidence completeness** | Do claims carry scope/test/response evidence? | Many links do not ensure relevance |

### 28.2. Mistakes and Better Approaches

| Mistake | Consequence | Better Approach |
|---|---|---|
| Turning on logs and assuming monitoring is done | No detection conditions exist | Detection hypotheses + alerts + tests |
| Copying thresholds from another service | Noise or misses under real traffic | Baselines and risk-based tuning |
| Alerting on every `401` | Alert fatigue, risk of wrongful lockouts | Windows, correlation, priority |
| Counting only `deny` to detect all BOLA | Unauthorized successes emit no deny | Access tests and supplementary signals |
| Missing actor/tenant context | Cannot triage exact scope | Structured events and trusted fields |
| Putting raw tokens/user PII in metrics | Data leakage, high cardinality | Redaction, bounded labels |
| Treating `up=1` as a healthy audit pipeline | Event sources/parsers can still fail | Synthetic events and source coverage |
| Testing only query expressions | Does not prove delivery/response | End-to-end synthetic tests |
| Routing alerts to unstaffed channels | Firing yet unhandled | On-call owners, ACK/escalation tests |
| Silencing all alerts during deploys | Masks real incidents | Scoped/expiring maintenance silences |
| Auto-locking accounts on rule fire | DoS / impacts legitimate learners | Human-approved responses, guardrails |
| Failing to separate lack of events from missing data | False “healthy” assessments | Collector errors/heartbeats |
| Using high-cardinality labels | Cost, slow queries, potential leaks | Bounded dimensions and event-store lookups |
| Ignoring late/duplicate events | Wrong windows, false alerts, or misses | Time/ID handling and pipeline tests |
| Tagging ATT&CK and claiming sufficient coverage | Hides telemetry blind spots | Test observable behavior |
| Closing alerts as “false positive” with no reason | Fails to improve rules or learn from incidents | Triage outcomes with rationale |
| Testing only staging and claiming production | Wrong scope/version/routes | Runtime verification and limitations |
| Omitting rule versions from evidence | Hard to reproduce and audit | Git commits, active rule revisions |
| Editing rules in UI without reconciliation | Drift and skipped reviews | Rule-as-code + change management |

## 29. Practical Checklists and Exercise

### 29.1. Design Checklist

- [ ] Defined security objectives, risk scenarios, and detection hypotheses?
- [ ] Clearly specified which events are noteworthy and why?
- [ ] Assigned owners, rule IDs, and risk/control/requirement IDs?
- [ ] Defined logs/metrics/audits/traces, scope, and mandatory fields?
- [ ] Documented trusted sources for identity, tenant, and source context?
- [ ] Excluded secrets/PII from notifications and high-cardinality labels?
- [ ] Clarified filter/aggregation/window/threshold/grouping logic?
- [ ] Distinguished event time, ingest time, and evaluation time?
- [ ] Accounted for traffic baselines, seasonality, and legitimate bursts?
- [ ] Explicitly defined missing-data handling?
- [ ] Aligned severity/confidence/priority and routing with policy?
- [ ] Provided runbooks, escalation, stop conditions, and on-call owners?

### 29.2. Testing Checklist

- [ ] Linted and unit-tested rule syntax/queries?
- [ ] Tested at, below, and above thresholds?
- [ ] Tested windows, counter resets, missing labels, and delayed events?
- [ ] Verified normal cases do not trigger unwanted pages?
- [ ] Verified synthetic events from real producers pass collectors/parsers?
- [ ] Confirmed rules load, evaluate, and fire accurately?
- [ ] Confirmed grouping/dedup/silence/inhibition respect scope?
- [ ] Verified alerts reach receivers with delivery receipts?
- [ ] Tested acknowledgements/runbooks where required by claims?
- [ ] Confirmed collector downtime, missing metrics, or schema drift are caught?
- [ ] Verified automation causes no destructive impact to learners/services?
- [ ] Used dummy accounts/data with proper authorization?

### 29.3. Evidence and Operations Checklist

- [ ] Retained rule source commits, active versions, scope, and engine versions?
- [ ] Retained expected/observed results, timestamps, alert status, and delivery evidence?
- [ ] Documented limitations for untested services, tenants, accounts, and regions?
- [ ] Separated PASS/FAIL/ERROR/INCONCLUSIVE/SKIPPED?
- [ ] Assigned owners/priorities/remediation plans to detection gaps?
- [ ] Enforced redaction, retention, access control, and integrity on evidence?
- [ ] Recorded approvals, reasons, and expirations for exceptions/silences?
- [ ] Triggered re-reviews upon schema, policy, or telemetry changes?
- [ ] Measured alert quality with feedback from triage/incidents?
- [ ] Turned critical findings into regression tests?

### 29.4. Scenario Exercise

The `learning-platform` system has two tenants, A and B. When exams conclude, grade-viewing requests multiply. Some classes have over 1,000 learners sharing one campus network. The system emits `authorization_decision` events with `service`, `decision`, `reason_code`, minimized `actor_ref`, `tenant_ref`, and `event_time`. Metrics carry only `service`, `environment`, `decision`, and `reason`.

The Security team aims to detect **cross-tenant access bursts** and **out-of-workflow IAM privilege changes**, while curbing false alerts during student login surges. The project has Prometheus/Alertmanager, a cloud audit pipeline, and a SIEM. Currently:

1. `result-service` has a denial counter, yet some pods create time series only after the first denial.
2. One rule evaluates `sum(counter_total) > 10` without using `rate` or `increase`.
3. Receiver `appsec-triage` exists only in a staging config file; production lacks a configured channel.
4. All admin IAM changes are silenced during general maintenance windows.
5. The backup region's collector occasionally drops 15 minutes of logs.
6. The test suite asserts only HTTP `403`, without checking DB/queue/file side effects.
7. Application `reason_code` recently changed from `cross_tenant` to `tenant_mismatch` in a new release.
8. Dashboards still read “100% security alerts healthy” because zero alerts are firing.

**Tasks:**

1. Write clear detection hypotheses for both risk areas.
2. Define security requirements and claims to prove across prevention and detection layers.
3. Fix the counter-based rule to detect bursts within a time window; explain its semantics.
4. Design boundary and missing-series tests for Prometheus.
5. Propose schema contracts/versioning and tests to catch `reason_code` changes.
6. Distinguish “no alerts” from “collector missing data” in the backup region.
7. Design production routing, grouping, dedup, acknowledgement, and fallback receivers.
8. Propose a narrow maintenance silence policy instead of ignoring all IAM changes.
9. Design at least five positive/negative tests, one delivery test, and one failure-mode test.
10. Explain how to control false positives when thousands of learners share NAT/IPs.
11. Write a minimal runbook for cross-tenant denial alerts, including escalation criteria.
12. Define evidence to preserve so “detected and notified accurately” is auditable.
13. Explain why asserting HTTP `403` is insufficient to prove tenant isolation with async workers.
14. Build a table mapping `finding → root cause → owner → remediation → retest → residual risk`.
15. Write a properly scoped assurance conclusion for a release candidate after tests finish.

**Self-assessment guidance:** Fix the counter query, assess missing data, add event schema contract tests, configure real receivers, and test end-to-end. Never treat `up=1` or “0 firing alerts” as proof of complete event sources. Never send raw PII or tokens to public channels. Detection rules do not replace backend authorization.

## 30. Self-Study Questions, Key Takeaways, and References

### 30.1. Self-Study Questions

1. What is an alert rule? How does it differ from an event, log record, and incident?
2. Why does “logging enabled” not prove a detective control works?
3. What elements must a detection hypothesis describe?
4. Should alert rules be chosen from available logs or from risk scenarios? Why?
5. What fields should a structured security event contain for triage?
6. Why avoid putting user IDs, request IDs, or bearer tokens into metric labels?
7. Is a client-sent `X-Tenant-ID` field trustworthy for identifying tenants?
8. When is a single-event match rule more suitable than a burst threshold?
9. What roles do time windows and `for` play?
10. How do `rate` and `increase` in PromQL differ in units?
11. If a metric series does not exist, does a non-firing rule mean no security event occurred?
12. Why does `up=1` not prove the entire audit pipeline is healthy?
13. Why can a rule counting only authorization denials miss BOLA?
14. How can an exam-period traffic surge trigger false positives?
15. What information can overly broad grouping/dedup hide?
16. How do silence and inhibition differ from fixing rule logic?
17. What information must a runbook contain?
18. What risks come with auto-disabling accounts based on alerts?
19. How are precision, recall, and false positive rate computed on a labeled test set?
20. Why can precision/recall measured on fixtures not be treated as absolute production coverage?
21. How do event, ingestion, firing, delivery, and acknowledgement timestamps aid latency evaluation?
22. Which evidence is still missing from a passing rule unit test to prove notifications reach the right responder?
23. How does a collector outage differ from a confirmed security control failure?
24. What data sources and approval context should a privileged cloud IAM change rule use?
25. Why must rules-as-code be versioned and reviewed like security policies?
26. When an application changes `reason_code`, which tests should trigger?
27. What owner, authority, and expiration does an alert-disabling exception require?
28. What events render an alert assurance claim stale?
29. If tests check only HTTP `403`, what side effects could be missed?
30. How do you turn an alert finding into continuous improvement for security assurance?

### 30.2. Key Takeaways

- **An alert rule is a detective security control** converting observable data into signals for investigation and response, not automatic proof of an incident.
- Effective rules start from **risk → detection hypothesis → data source → logic → routing → tests → evidence**, not merely a query expression.
- **Event coverage, schemas, trusted context, and pipeline health** determine input quality; absent events do not imply absent risk.
- **Thresholds, windows, aggregations, and correlations** must be tested against real traffic and known scenarios; no single threshold fits every application.
- **Both false positives and false negatives** matter. Cutting noise by disabling rules excessively destroys critical detection coverage.
- **Having Prometheus/SIEM rules in source control is insufficient**: verify rule loading, evaluation, notification, acknowledgement, and runbooks in scope.
- **Authentication, object authorization, and detection are distinct controls**. Alerts on denied cross-tenant requests do not prove APIs block all unauthorized successes or side effects.
- **Evidence requires provenance, scope, freshness, integrity, test outcomes, timings, and limitations**; collector failures cannot be marked PASS.
- **Silences, exceptions, and automated responses** must enforce restricted permissions, owners, approvals, and expirations so incidents are not masked or operations harmed.
- Rules-as-code, CI tests, event schema contracts, operational feedback, and monitoring gap detection sustain **continuous security assurance** across releases.

### 30.3. Reference Materials

- **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** controls for auditing, logging, monitoring, incident response, access, and change management.
- **NIST SP 800-53A — Assessing Security and Privacy Controls:** evaluating evidence via examine, interview, and test.
- **NIST SP 800-137 — Information Security Continuous Monitoring:** organizing risk-driven continuous monitoring.
- **NIST SP 800-61 — Computer Security Incident Handling Guide and related updates:** organizing incident handling and escalation per applicable standards/versions.
- **MITRE ATT&CK:** systematizing adversary behaviors to build detection hypotheses; mappings do not guarantee coverage.
- **Prometheus Documentation — Alerting Rules, PromQL Functions, and Recording Rules:** semantics of expressions, range vectors, rates/counters, and alert evaluation.
- **Prometheus Operator Documentation — PrometheusRule CRD:** managing rule definitions on Kubernetes.
- **Alertmanager Documentation — Routing, Grouping, Inhibition, Silences:** managing notifications and noise control.
- **Grafana/Micrometer/Spring Boot Documentation:** metric naming, instrumentation, and Java application observability.
- **OWASP Logging Cheat Sheet:** designing application security events, data minimization, log protection, and verification.
- **Cloud Provider Audit Logging/IAM/Monitoring Documentation:** coverage and semantics of management/data-plane events on AWS, Azure, Google Cloud, or the active provider.
- **Kubernetes Documentation — Audit, RBAC, Admission, and NetworkPolicy:** evidence sources for cluster activity and security boundaries.

In real implementations, reconcile against your organization's tool versions, data schemas, cloud services, privacy policies, and runbooks. **An alert rule delivers assurance value only with evidence that it observes the right signals, evaluates the right conditions, notifies accountable responders, and remains effective as applications or environments change.**
