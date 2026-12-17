# How Observability Supports Security

> **Chapter:** Observability  
> **Topic:** How Observability Supports Security  
> **Context:** Security Design — Secure Design Principles. Designing secure systems with least privilege, secure by default, defense in depth, trust boundaries, attack surface reduction, and fail-secure error handling.

## Learning Objectives

After this lesson, learners can:

1. Explain why **observability** helps detect, investigate, and validate security mechanisms starting from the design phase.
2. Distinguish **logs, metrics, traces, security events, and audit records** by purpose, granularity, trustworthiness, and retention policy.
3. Select meaningful signals at trust boundaries such as authentication, authorization, APIs, queues, databases, background services, and storage systems.
4. Design identity context and cross-service correlation IDs without trusting client-declared data.
5. Use telemetry for early detection of attack behavior, policy drift, abnormal access permissions, and signs of monitoring gaps.
6. Protect the observability pipeline itself against secret leakage, log injection, spoofing, log tampering/deletion, flooding, and event stream disruption.
7. Propose telemetry contracts, quality metrics, alerts, fault tests, and architecture review checklists aligned with risk levels.

## 1. Why Do Secure Systems Need Observability?

A system can implement authentication, authorization, and encryption as designed yet remain hard to keep secure in practice if it cannot see **when controls are operating, when they are bypassed, and what the actual consequences are**.

Consider a multi-tenant SaaS application. An API lets authorized users download reports; a background worker generates files; a policy change was just deployed. Shortly after, thousands of data export requests arrive within a few minutes. If the system only sees CPU rising or the API returning HTTP 200, the operations team still does not know:

- Which principals, tenants, and permission scopes issued the requests?
- Did the authorization denial rate rise, or did it drop abnormally?
- Did one account access far more objects than its historical baseline?
- Did the worker merely generate the file, or did a user actually download it externally?
- Did security event volume spike due to legitimate traffic, account abuse, or a faulty collector?
- After the policy update, are all execution paths enforcing the new rules?

**Observability** is the ability to understand a system's internal state and behavior from the signals it emits. When applied to security, observability helps:

- **Detect:** spot anomalous behavior, attacks, policy violations, and failures in protective mechanisms.
- **Investigate:** connect steps across multiple services to reconstruct root cause and blast radius.
- **Validate:** verify security controls behave properly after changes, rollouts, incidents, and recovery.
- **Respond:** supply data quickly enough to isolate, contain impact, and evaluate remediation effectiveness.
- **Improve:** uncover monitoring blind spots, overly broad permissions, bypass paths, or new attack surfaces in the design.

Key takeaway: **having observability data does not mean the system is already secure**. Observability provides evidence and feedback. Authentication, authorization, network controls, encryption, and preventive defenses must still be enforced independently.

## 2. Distinguishing Basic Signals

### 2.1. Logs, Metrics, and Traces

| Signal | Typical Content | Security Questions Supported | Limitations to Remember |
|---|---|---|---|
| **Logs** | Event records with timestamp, actor, action, outcome, reason. | Who attempted access? Why was it denied? Which service hit an error? | Can be wrong, missing, forged, or leak data; not immutable evidence by default. |
| **Metrics** | Aggregated numerical values over time: counters, gauges, histograms. | Are login failures rising? Is a tenant hitting many authz errors? | Usually lack full per-action context; labels must have low cardinality. |
| **Traces** | Chain of spans representing request/job steps across services. | Which gateway, policy engine, queue, and worker did a request pass through? | Traces are often sampled; trace IDs do not verify identity or validity. |
| **Security events** | Security-semantic events such as `access.denied`, `credential.changed`. | Were permissions changed, privileges used, or unusual access attempted? | Require clear schema, emission points, and durability policies. |
| **Audit records** | Managed records for accountability over critical decisions and actions. | Who performed a sensitive operation, under which authority, with what outcome? | Require completeness guarantees, tamper protection, and separate retention; distinct from debug logs. |

These signal types **complement but do not replace one another**. For example, a metric shows the authorization denial rate increased 15x, logs show the involved resource types, a trace shows the policy engine slowed down due to a dependency, and an audit record enables reconstructing the committed permission-change action.

### 2.2. Example Flow and Signals

When U42 requests to download document D7:

1. The API authenticates the session and checks read permission for D7 in tenant T9.
2. The system increments allow/deny counters by route, decision, and resource type.
3. Tracing creates spans: gateway → API → policy service → storage.
4. Structured logs record technical error reasons if any, linked with `request_id` and `trace_id`.
5. If the operation is exporting a sensitive document, the system emits a security/audit event with a trusted actor, resource, outcome, and `operation_id`.

You can check via traces that a request ran fast without proving the user had permission. You can see a metric spike without pinpointing a specific request. Sound design selects **each signal for its specific security question**, rather than dumping everything into one log stream.

## 3. How Observability Relates to Secure Design Principles

Within the secure design module, observability supports core principles in verifiable ways:

| Principle | Role of Observability | Verification Question |
|---|---|---|
| **Least privilege** | Records administrative privilege usage, escalations, service accounts, and rarely used permissions. | Is any account using permissions beyond business need? |
| **Secure by default** | Tracks configuration state, default policies, and denied requests. | Did a new deployment expose unexpected features or permissions? |
| **Defense in depth** | Correlates signals across identity, gateway, application, data, and infrastructure. | If one defense layer is bypassed, can another layer detect it? |
| **Fail secure** | Measures authentication/authorization errors and how the system behaves when dependencies are unavailable. | When the policy engine times out, are requests denied or allowed through? |
| **Complete mediation** | Checks coverage across API paths, batch jobs, workers, and admin tools. | Is there any operation path skipping authorization checks? |
| **Trust boundary** | Marks where identity is verified, permissions are decided, and data leaves the system. | After each boundary, which information is trusted and based on what mechanism? |
| **Reduce attack surface** | Identifies rarely used endpoints, features, or admin paths receiving unusual access. | Which exposure points can be closed or restricted? |

Observability helps **prove that the running design matches expectations**. It must never be used as an excuse to accept architectural vulnerabilities—such as allowing by default and merely monitoring afterward.

## 4. Designing Security Telemetry from the Threat Model

Start from assets, data flows, trust boundaries, and behaviors to prevent. Then ask: **when an attacker attempts this behavior, what signal does the system emit so we know?**

Example for a multi-tenant application:

| Asset / Area | Risky Behavior | Required Signal | Trusted Emission Point |
|---|---|---|---|
| Identity | Brute-force password attempts, credential stuffing. | Authentication outcomes, challenge outcomes, risk flags, and source rates. | Identity provider / auth service. |
| Access control | Cross-tenant resource access, role escalation. | Authorization denied, role changes, tenant/resource mismatches. | Policy enforcement point / IAM service. |
| Session | Abnormal token usage, continuous refreshes, revoked sessions. | Session lifecycle, token validation failure codes, device/risk changes. | Authentication/session service. |
| Data | Bulk exports, abnormal downloads, mass deletions. | Export requested/authorized/completed, bytes, object type, and actor. | Resource-owning service, worker, storage. |
| Infrastructure | Changes to network policies, security groups, IAM, or secrets. | Configuration changes, privileged access, deployment identity. | Control plane and infrastructure management. |
| Services | SSRF, injection, malformed request spikes, internal endpoint calls. | Request rejection reasons, outbound connection violations, WAF signals. | Gateway, application, egress control. |
| Audit pipeline | Collector stops, events dropped, viewer permissions altered. | Source heartbeats, dropped events, delivery lag, integrity failures. | Collector, storage, and independent control plane. |

A useful threat model also considers **adversaries targeting telemetry itself**. Attackers can send payloads to pollute logs, flood collectors, spoof trace headers, emit false events via a compromised service account, or disable agents.

### 4.1. Define Questions Before Defining Events

Do not start with "log every request." Define:

1. **Which actions are dangerous?** E.g., granting privileges, exporting data, changing recovery email.
2. **What distinguishes legitimate from suspicious?** Tenant, permissions, timing, volume, action sequence, risk context.
3. **Where must the signal be emitted?** At the service enforcing permissions or changing state, not only in the browser.
4. **What level of assurance is required?** Debug logs may be sampled; permission-change audit events require durable storage.
5. **Who will act on it?** Alert recipients, runbook, incident closure criteria, verification method.

Clarifying these five questions avoids generating massive log volumes that cannot actually support concrete incident investigations.

## 5. Observing at Trust Boundaries

Trust boundaries are where data or requests cross between domains with different levels of control. These boundaries are also the most important places to emit security signals.

### 5.1. Client → Gateway

Clients can control URLs, bodies, portions of headers, cookies, User-Agent, and self-declared identifiers. The gateway should observe:

- TLS check results and authentication enforced at the gateway.
- Route / method / response class, request size, and safe rejection reasons.
- Rate-limit signals, WAF hits, syntax error types, request frequency.
- Indicators of missing tokens, invalid tokens, or access restrictions.

Never use a client-sent `actor_id` to assign identity. Never trust `X-Forwarded-For` or `traceparent` by default without controlling proxies and origins. When source IP is needed, determine it via trusted proxy chains and privacy policies.

### 5.2. Gateway → Business API

After authentication succeeds, the service needs principal, tenant, scopes, and authentication assurance from a **protected context**. The most important security signals are usually emitted when the service makes decisions against the actual resource.

For example, the gateway allows a valid request to reach the API, but the policy engine denies it because the principal does not belong to the document's tenant. Observing only HTTP 200 at the gateway misses the cause. The service must emit `authorization.denied` with action, resource type, trusted-context tenant, and policy reason.

### 5.3. API → Database and Storage

This is where actual impact is recorded:

- Did the permission change commit, or did the transaction roll back?
- Was the export merely queued, or was the file actually generated?
- Was the file only generated, or was it actually downloaded?
- Did a storage policy deny an invalid operation?
- Is there direct access bypassing the business API?

When accountability for sensitive actions is needed, emit appropriate audit events and reconcile them against business state. DB telemetry and storage access logs are supplementary sources; on their own they do not fully confirm who requested the action.

### 5.4. API → Queue → Worker

In asynchronous flows, the initiating principal and executing service can differ. Link `request_id`/`operation_id`/`job_id` and store the verified initiator info from the originating system.

The worker must not trust a payload claiming perpetual authorization. It must authenticate the message/capability or re-check permissions per policy. Traces and events should reflect:

- Job created, queued, started, retried, cancelled, and completed.
- Executing service identity; delegated principal/tenant.
- Permissions at execution time, if reauthorization is required.
- Reconcilable output results and resources.

### 5.5. Service → Observability System

The telemetry infrastructure itself is a trust boundary. Collectors must authenticate sources, restrict write permissions, validate schemas and payload sizes, stamp `received_at` in the trusted zone, and protect storage. A producer's ability to write `"severity=critical"`, `"actor=admin"`, or `"trusted=true"` does not mean those fields are verified.

## 6. Reference Architecture for Security Observability

~~~mermaid
flowchart LR
    U["Client / user"] --> G["Gateway"]
    G --> ID["Identity service"]
    G --> API["Business API"]
    API --> P["Policy enforcement"]
    API --> DB[("Business DB")]
    API --> Q["Queue"]
    Q --> W["Worker"]
    W --> ST[("Storage")]

    ID --> T["Telemetry instrumentation"]
    G --> T
    API --> T
    P --> T
    W --> T
    ST --> T

    T --> C["Authenticated collector"]
    C --> F["Validate / redact / enrich"]
    F --> O[("Observability store")]
    F --> D["Detection and alerting"]
    D --> IR["Incident response"]

    API --> AX[("Durable security audit outbox")]
    AX --> AL[("Protected audit store")]
    AL --> IR
    O --> IR
~~~

The diagram illustrates two distinct requirements:

- **Telemetry for observation and diagnostics:** logs, metrics, and traces can use sampling, aggregation, shorter retention, and query optimization.
- **Audit of sensitive actions:** requires durability policies, tamper resistance, reconciliation, and independent access control. Some infrastructure components may be shared if requirements are met, but debug logs must never be treated as durable audits by default.

Data paths must be protected via network controls, workload identity, encryption in transit, and proper authorization. The collector, processor, and log store need not share a single vendor; what matters is the **trust path and data contract**.

### 6.1. Defense-in-Depth Layering

Observing across multiple layers enables cross-verification:

| Layer | Example Sources | Value |
|---|---|---|
| Identity | Login, MFA, session, token validation. | Detects identity-related risks. |
| Edge | Rate limit, WAF, routing, mTLS failures. | Detects scanning, abuse, malformed requests. |
| Application | Policy decisions, operation results, domain events. | Understands business semantics and resource permissions. |
| Data | Database access, query audit, object access. | Verifies impact on data and paths bypassing the application. |
| Platform | Deployments, IAM, control plane, container runtime. | Ties incidents to infrastructure, operator permission, or workload changes. |
| Telemetry control plane | Collector health, retention, ingest drops, log access. | Knows whether the observability system remains reliable and active. |

With only one layer, events can be missed or misinterpreted. For instance, the gateway sees a request allowed, while the application denies it due to tenant policy. Investigation connects them via correlation rather than relying on a single source.

## 7. Designing Standardized Security Events

A useful security event must describe **what happened**, its trusted source, target object, decision, and outcome. Event names should be stable, with schema versioning and taxonomy rules.

### 7.1. Recommended Fields

| Group | Example Fields | Safe Usage |
|---|---|---|
| Identity | `event_id`, `schema_version` | Unique event ID; schema version supports non-breaking query evolution. |
| Time | `occurred_at`, `received_at` | UTC timestamps at source and collector; do not infer absolute ordering solely from clocks. |
| Semantics | `event_type`, `action`, `decision`, `outcome` | Distinguishes authentication, authorization, execution, and actual impact. |
| Actor | `actor_id`, `actor_type`, `executor_id` | Taken from trusted auth/workload identity; mark unknown when unauthenticated. |
| Scope | `tenant_id`, `resource_type`, `resource_id` | Ensures tenant binding without leaking resource contents. |
| Correlation | `request_id`, `trace_id`, `operation_id`, `job_id` | Joins logs/metrics/traces/events without treating correlation IDs as identity proof. |
| Policy | `policy_id`, `policy_version`, `reason_code` | Identifies decision basis without exposing sensitive rules or data. |
| Source | `service`, `environment`, `workload_identity` | Distinguishes producers and trust levels. |
| Risk | `severity`, `rule_id`, `detection_version` | Supports alerting; labels defined by authoritative systems. |

### 7.2. Example Structured Security Event

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-6312f",
  "occurred_at": "2026-11-06T03:20:18.109Z",
  "event_type": "authorization.denied",
  "action": "report.export",
  "decision": "deny",
  "outcome": "not_executed",
  "reason_code": "TENANT_POLICY_DENIED",
  "actor": {
    "id": "U42",
    "type": "human",
    "verified": true
  },
  "executor": {
    "id": "report-api",
    "type": "service"
  },
  "tenant_id": "T9",
  "resource": {
    "type": "financial_report",
    "id": "R77"
  },
  "policy": {
    "id": "financial-export",
    "version": "v23"
  },
  "request_id": "req-927a",
  "trace_id": "b4e03f926a9b47cda09a83f278dec981",
  "source": {
    "service": "report-api",
    "environment": "production"
  }
}
~~~

This is synthetic data. `actor_verified` is only meaningful when verified by a trusted component; client-sent `"verified=true"` carries no value. `reason_code` uses a controlled code catalog so free-form payloads do not leak secrets or restricted information.

### 7.3. Outcomes Must Reflect Exact Timing

One export operation may emit multiple events:

~~~text
report.export.requested
report.export.authorization.allowed
report.export.job.queued
report.export.job.started
report.export.file.created
report.export.downloaded
report.export.job.failed
~~~

Not every request emits all events. **requested** does not prove data was exported; **file.created** does not prove the user downloaded it; **downloaded** must come from appropriate storage/proxy access signals. Tracking states and `operation_id` prevents confusing timing with actual consequences.

## 8. Safe Logs: Structure First, Content Second

Application logs greatly aid root-cause analysis when writers avoid arbitrary data and describe state clearly.

### 8.1. Selecting Purpose-Built Log Data

Example of a request denied due to tenant policy:

**Unsuitable:**

~~~text
ERROR access denied; headers={Authorization: Bearer eyJ...};
body={name, personal_details, password}; user=U42
~~~

This log risks exposing tokens, passwords, and business data. A leaked token may grant access even though the business logic denied the prior request.

**More suitable:**

~~~json
{
  "level": "WARN",
  "event": "authorization.denied",
  "request_id": "req-927a",
  "service": "report-api",
  "route_template": "/v1/reports/{report_id}/exports",
  "method": "POST",
  "tenant_id": "T9",
  "actor_id": "U42",
  "resource_type": "financial_report",
  "reason_code": "TENANT_POLICY_DENIED"
}
~~~

Logs must be stored in systems with appropriate access controls; `actor_id` and `tenant_id` can also be sensitive in many contexts and should not be exposed on shared general dashboards.

### 8.2. Rules Against Log Injection and Data Leakage

- Emit structured fields through a logger that escapes properly; never concatenate raw requests into a log line.
- Avoid logging full headers, cookies, bodies, authorization tokens, API keys, private keys, secrets, and connection strings.
- Normalize and bound lengths of user-controlled fields; strip control characters and oversized data at the emission point.
- For SQL errors, log only error class, operation/statement template, and correlation ID; never log parameters containing personal data or secrets.
- Define a field allowlist; review every addition of a new field to security telemetry.
- Define distinct sensitivity tiers across debug, operational, and security events.
- Protect log streams against unauthorized reading, modification, or deletion by users or other services.

Logs may contain attacker-controlled data, so downstream systems must treat those fields strictly as data—never interpreting them as queries, HTML, shell commands, or execution directives.

## 9. Metrics Reveal Attack Patterns and Control Quality

Metrics are well suited for spotting aggregate shifts, tracking control health, and generating rapid alert signals.

### 9.1. Examples of Useful Metrics

| Metric | Recommended Labels | Question |
|---|---|---|
| `auth_attempts_total` | `outcome`, `auth_method`, `client_class` | Are login failures rising by client type or method? |
| `authorization_decisions_total` | `action`, `decision`, `resource_type` | Has the allow/deny ratio changed for sensitive actions? |
| `security_policy_errors_total` | `policy_id`, `error_type` | Is the policy engine timing out or failing decisions? |
| `privileged_actions_total` | `action`, `outcome` | Is there a short-term spike in privileged activity? |
| `sensitive_exports_total` | `resource_type`, `outcome` | What is the rate of sensitive data exports? |
| `telemetry_dropped_events_total` | `source`, `reason` | Are events being dropped due to quota or invalid schema? |
| `audit_delivery_lag_seconds` | `source`, `priority_class` | Is mandatory evidence experiencing delivery delays? |
| `workload_identity_failures_total` | `service`, `failure_class` | Are service-to-service connections failing abnormally? |

Metric labels must have **controlled cardinality**. Never use `user_id`, `request_id`, `trace_id`, or `resource_id` as labels on per-request counters because time-series counts can explode. Instead, put IDs into events/logs/traces with appropriate retention and join them during investigation.

### 9.2. From Numbers to Suspicious Indicators

A single signal usually has multiple explanations. For example, a spike in `authorization denied` could indicate an attacker scanning resource IDs, or a newly deployed frontend bug.

Reasonable workflow:

1. Track the deny ratio against total decisions, segmented by route/action/resource type.
2. Correlate timing against deployments, policy changes, load, and dependency health.
3. Use logs/events to identify actor/tenant and specific error codes under authorized access.
4. Combine volume, source address, or risk signals to triage.
5. Trigger automated blocking only when conditions have sufficient confidence, bounded blast radius, and a recovery path.

Metrics reflect **only part** of the signal. Using error rates without knowing the denominator can mislead; 1 denied request out of 1 total request is 100%, yet hardly proves an attack.

### 9.3. Using Histograms Properly

p95/p99 latency of the policy engine, authentication, or collector helps uncover risk zones. If the policy engine slows down, timeouts may follow; fail-open behavior on error paths creates severe risk. Metrics must be paired with events confirming whether the service **denied** or **allowed** when dependencies failed, rather than looking at latency alone.

## 10. Distributed Tracing for Security Flows

Traces help trace request paths across components. In security design, they are especially valuable when suspicious behavior spans multiple steps.

### 10.1. Tracing Permission Changes and Data Exports

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Export API
    participant P as Policy engine
    participant Q as Queue
    participant W as Worker
    participant S as Storage

    C->>G: Request export
    G->>A: Authenticated request
    A->>P: Check principal, resource, tenant
    P-->>A: allow / deny
    alt allowed
        A->>Q: Create job with operation_id
        Q-->>A: job_id
        A-->>C: Accepted
        Q->>W: Deliver job
        W->>P: Reauthorize if required
        W->>S: Write export object
        W-->>A: Completion event
    else denied
        A-->>C: Forbidden
    end
~~~

The corresponding trace may include spans for auth verification, authorization decision, queue publish, worker job, and storage operation. For asynchronous flows, use **span links**, `operation_id`, or `job_id` to connect work rather than assuming everything fits a single parent-child trace.

### 10.2. Valuable Trace Fields

- `service.name`, `span.name`, and normalized route template.
- `operation_id` and `job_id` when available, linking to domain events.
- `authorization.decision`, policy identifier, or safe `reason_code`.
- Error type, retry count, and dependency status.
- Normalized network/zone/endpoint names, never raw URIs containing tokens.

Never place access tokens, cookies, request bodies, passwords, raw sensitive SQL statements, or customer data into span attributes.

### 10.3. Trace Context Does Not Prove Origin

A client can send `traceparent` or `baggage` headers. That is **correlation context**, not verified identity. The design must:

- Validate types and lengths of accepted headers and baggage.
- Never trust attributes like `user_role`, `is_admin`, `tenant`, or `auth_status` passed from clients.
- Generate or normalize correlation IDs in the trusted zone when needed.
- Prevent baggage from leaking personal data across domains, downstream services, or third parties.
- Check permissions against principal/resource independently of span metadata.

Never use `trace_id` as a security key, access grant key, or proof that "this user performed the action."

### 10.4. Sampling and Investigation Gaps

Distributed tracing often uses head-based or tail-based sampling to reduce volume. Therefore, you cannot assume every sensitive operation has a complete trace. Principles:

- Mandatory audit/security events must have their own durable path, independent of trace sampling.
- Traces with auth failures, authz failures, abnormal latency, or risk signals can be prioritized for retention; consider flooding risk if driven solely by adversary-controlled behavior.
- When traces are sampled out, still preserve required event IDs and operation IDs for investigation.
- Explicitly define what **cannot be inferred** when traces are missing: an absent span does not mean an action did not occur.

## 11. Building Actionable Detections and Alerts

Good observability must lead to concrete decisions: inspect, block, investigate, reduce permissions, or fix configurations.

### 11.1. Detection Patterns

| Pattern | Combined Signals | Actions to Consider |
|---|---|---|
| Credential stuffing | Rising authentication failures, many target accounts, unusual access sources. | Rate limiting, adaptive challenge, source investigation, account protection. |
| Enumeration | High 403/404 counts on sequential IDs, high request rate, sensitive `resource_type`. | Reduce surface, restrict access, inspect for IDOR/BOLA. |
| Privilege escalation | Role/permission changes followed by data exports or privileged access. | Review approvals, verify principal, revoke permissions if needed. |
| Data exfiltration | High export/download volume, sensitive resources, unusual destinations or hours. | Verify authority and purpose, block per policy, preserve evidence. |
| Service credential abuse | Workload identity calling out-of-pattern actions, privilege changes. | Check rotation, restrict permissions, investigate secret exposure. |
| Security control regression | Sudden drop in denies, rising policy errors, configuration changes. | Inspect rollout, safe rollback, evaluate fail-secure paths. |
| Telemetry tampering | Source goes silent, odd collector restarts, retention changes, integrity alerts. | Assess evidence trustworthiness, activate corroborating sources. |

These patterns are **hypotheses to verify**, not automatic proof of an attacker. For example, rising downloads might come from a legitimate month-end job, or falling denies from a UI stopping invalid requests.

### 11.2. Anatomy of a Good Alert

A usable security alert requires:

1. **Name and trigger condition:** what exceeded baseline or violated policy.
2. **Priority and confidence:** what basis makes the event noteworthy.
3. **Blast radius:** tenant, principal class, service, region, resource type.
4. **Evidence links:** event IDs, trace ID, dashboard, and time window, scoped to the investigator's permissions.
5. **Owner:** receiving team, response SLA, and escalation path.
6. **Runbook:** verification steps before locking accounts, blocking traffic, or changing policies.
7. **Closure criteria:** evidence confirming a false positive, legitimate activity, or resolved incident.

If every denied request triggers a high-priority alert, operations will burn out and miss real signals. Use aggregation, controlled suppression, baselines, rate-of-change, and business context to reduce noise.

## 12. Handling Observability Failures Safely

Collectors, queues, agents, or storage can fail at the exact moment the system is under attack. The design must specify **when observability is lost, which business actions may proceed and which risks are unacceptable**.

### 12.1. Tiering Durability by Action

| Data / Operation Class | Recommended Behavior When Telemetry Is Unavailable | Rationale |
|---|---|---|
| Debug traces and routine logs | May reduce verbosity or drop in a controlled way, with missing-telemetry metrics. | Prevents the observability pipeline from taking down core functionality. |
| Operational metrics | Buffer/aggregate within resource limits; alert on missing source. | Preserves service availability while flagging data gaps. |
| High-priority security signals | Durable queue/buffer, retries, backpressure, monitor backlog age. | Reduces silent loss of critical data. |
| Audits of permission changes or high-risk actions | Record durably in transaction/outbox or defer/deny per policy. | Sensitive actions require reliable evidence. |
| Authorization decisions | If permissions cannot be verified due to policy engine failure, default deny per policy. | Observability must never turn timeouts into access grants. |

**Fail secure** means security control decisions continue enforcing safely when auxiliary components fail. Not every metrics failure must halt the service; choices must reflect action criticality and risk policy.

### 12.2. The Dual-Write Problem

If a service updates a database and then sends a log to a collector via an HTTP call, the database commit can succeed while the HTTP call fails. For critical permission changes, in-memory records or best-effort logs are insufficient.

The transactional outbox pattern fits when business data and outbox events reside in the same database transaction:

~~~text
BEGIN TRANSACTION
  UPDATE member_role ...
  INSERT INTO security_event_outbox(event_id, payload, created_at) ...
COMMIT

Outbox relay:
  read pending event
  publish event -> protected store
  acknowledge durable receipt
  mark event delivered
~~~

This pattern ensures the business change and outbox record commit or roll back atomically in that database. Events may still be delivered late or duplicated, requiring retries, deduplication by `event_id`, and backlog alerts. It **does not guarantee exactly-once delivery across all systems** without additional protocol support.

### 12.3. When Telemetry Must Be Shed

If log volume spikes unexpectedly, the system can prioritize:

1. Never drop mandatory audit data without an approved handling mechanism and alert.
2. Reduce debug verbosity, sample routine traces, and limit heavy enrichment.
3. Keep metrics on accepted events, dropped events, latency, and unreachable sources.
4. Protect the application against unbounded backpressure; define clear thresholds for deferring/denying high-risk operations.
5. Upon recovery, reconcile events against business state and produce a gap report.

Do not assume "collector errors stopped" is enough; also determine **which data was lost** and whether it can be reconstructed from other sources.

## 13. Protecting the Telemetry Pipeline Itself

Observability can become an attack surface: sensitive data funnels into one place, many services have write access, dashboards allow broad queries, and alerts can trigger automated responses.

### 13.1. Threat Model for the Observability System

| Threat | How It Happens | Controls to Consider |
|---|---|---|
| Log injection | Input contains newlines, fake JSON, or control sequences misleading readers. | Structured logging, escaping/validation, length caps, and schema enforcement. |
| Secret leakage | Logs accidentally capture tokens, cookies, passwords, or PII payloads. | Field allowlists, source-side redaction, DLP checks, access control, and retention. |
| Telemetry spoofing | Unauthenticated producer sends `"admin approved"` events. | Producer authentication, signed transport/mTLS, workload identity, and trusted metadata. |
| Tampering / deletion | Authorized user deletes or edits history after an incident. | Separate-privilege store, appropriate immutable retention, integrity verification, admin auditing. |
| Flooding / cardinality attack | Generating high-cardinality metric labels, huge logs, or abnormal trace baggage. | Quotas, rate limits, cardinality budgets, payload size limits, and filtering. |
| Collector outage | Disk full, network loss, misconfiguration. | Durable queues, retries, health checks, missing-source alerts, recovery runbooks. |
| Alert manipulation | Sending payloads that trigger dangerous automated actions. | Combine trusted signals, verification conditions, limit automation permissions. |
| Query abuse | Dashboard viewer retrieves another tenant's data. | RBAC/ABAC for observability, data scoping, auditing queries and exports. |
| Supply-chain compromise | Agent/plugin/SDK is altered or misconfigured. | Version pinning, release controls, integrity checks, least-privilege collectors. |

### 13.2. Restricting Privileges

- Service producers only need permission to emit authorized signals, not to delete or query full history.
- Collectors only access needed sources and destinations; restrict destinations, credentials, and network access.
- Dashboard operators only see tenants, systems, or data within their scope of responsibility.
- Audit store admins, application admins, and retention-deletion approvers should have separated privileges where appropriate.
- Alert-handling automation requires scoped, time-bound permissions, dry-run modes, or approval gates for high-risk actions.

Apply **defense in depth** across the telemetry path: protect ingestion, transport, processing, storage, querying, and alert-triggered actions.

## 14. Privacy and Data Minimization in Observability

Observability can record user activity, document access patterns, IP addresses, and account-related details. A security system should not create a massive, poorly controlled sensitive-data warehouse.

### 14.1. Per-Field Decision Model

For every field proposed for logs, metrics, or traces, ask:

1. **Purpose:** which investigative, operational, or control question does this field answer?
2. **Origin:** where is it verified, and can a client spoof it?
3. **Sensitivity:** does it reveal identity, customer content, or operational secrets?
4. **Substitutability:** can reference IDs, data types, or outcome codes replace raw content?
5. **Audience:** who can view it—developers, SRE, security, auditors, or individual tenants?
6. **Retention and deletion:** what lifetime is necessary, and are there specific legal/contractual requirements?
7. **Recipients:** does telemetry flow to third parties or other geographic regions?

### 14.2. Data Classification

| Data Type | Handling Guidance |
|---|---|
| Tokens, secrets, private keys, passwords | Never place in logs, metrics, spans, crash dumps, or alert payloads. |
| Payloads containing personal/business data | Avoid logging verbatim; use event types and reference IDs when sufficient. |
| User ID, tenant ID, resource ID | Include only in appropriately access-controlled security logs/events; avoid as metric labels. |
| Request URL | Use route templates; strip query strings carrying tokens or sensitive identifiers. |
| IP, User-Agent, device fingerprint | Collect for specific purposes under protection and retention policies. |
| Trace ID, request ID | Use for correlation; cap length and exclude sensitive info embedded inside IDs. |
| Error codes / policy reasons | Standardize and avoid exposing sensitive internal logic to external clients. |

Collector-side redaction is a supporting layer; **do not rely solely on downstream redaction** because secrets may already have passed through agents, network buffers, or queues before removal.

### 14.3. Access to the Observability Store Must Also Be Observed

For sensitive data, record dashboard/query/export access, viewer permission changes, retention changes, and collector disablement. Observability logs must have appropriate storage paths and access controls to prevent an administrator from deleting the evidence of having deleted logs.

## 15. Sampling, Latency, and Retention

A high-traffic system cannot keep every debug trace and payload indefinitely by default. Design **risk-based coverage**.

### 15.1. Per-Signal Policies

| Signal | Typical Completeness Needed | Explanation |
|---|---|---|
| Aggregated metrics | High coverage, bounded labels. | Detects trends and system health at controlled cost. |
| Debug traces | Can be sampled. | Aids request diagnostics; data volume can be massive. |
| Error traces | Can prioritize higher sampling rates. | Improves investigation of errors and abnormal execution paths. |
| Security detection events | Per risk policy; some types require full capture. | Avoids losing critical signals to random sampling. |
| Mandatory audit records | Per dedicated durability/completeness requirements. | Independent of whether traces are sampled. |
| Raw request payloads | Usually unnecessary to store; exceptional cases controlled. | Limits leaks, cost, and data stewardship liability. |

### 15.2. Observation Bias

Sampling, ingestion lag, deduplication, clock drift, event drops, and parser errors can make data "look different" from actual behavior. When analyzing an attack, check:

- How many total requests occurred vs. how many traces were kept?
- Were any event types dropped due to quotas or schema validation?
- Were there periods when collectors lost connectivity?
- How much do source timestamps and `received_at` diverge?
- Are there duplicate records from retries or unacknowledged events?
- Does a dashboard measure success inside one service or across the whole business flow?

**Absence of alerts does not prove absence of incidents.** The assurance value of a "quiet" period depends on coverage and the trustworthiness of signal sources.

## 16. Implementation Example: Sensitive Report Export API

Scenario: a user requests to export a financial report. The service must authenticate, authorize based on tenant/resource, enqueue a job, and emit signals. The pseudocode below focuses on **where to emit signals and how to preserve security semantics**.

~~~python
# Illustrative pseudocode; replace placeholder functions with implementations
# matching your framework, transaction manager, and auth provider.

def request_sensitive_export(request):
    request_id = new_server_request_id()
    route = "/reports/{report_id}/exports"

    # Never trust actor_id, role, or tenant declared in body/headers.
    try:
        principal = authenticate_and_verify(request)
    except AuthenticationError as exc:
        metrics.increment(
            "auth_attempts_total",
            labels={"outcome": "failed", "auth_method": "session"},
        )
        emit_auth_security_event(
            event_type="authentication.failed",
            request_id=request_id,
            reason_code=exc.safe_reason_code,
            actor_id=None,                 # identity unverified
        )
        raise Unauthorized()

    report = load_report_scoped_to_tenant(
        report_id=request.path_report_id,
        tenant_id=principal.tenant_id,
    )
    if report is None:
        metrics.increment(
            "resource_access_total",
            labels={"outcome": "not_found", "resource_type": "report"},
        )
        raise NotFound()

    decision = authorize(
        principal=principal,
        resource=report,
        action="report.export",
    )

    metrics.increment(
        "authorization_decisions_total",
        labels={
            "decision": "allow" if decision.allowed else "deny",
            "action": "report.export",
            "resource_type": "report",
        },
    )

    security_context = {
        "actor_id": principal.id,          # verified identity
        "tenant_id": principal.tenant_id,
        "resource_type": "report",
        "resource_id": report.id,
        "request_id": request_id,
        "policy_version": decision.policy_version,
    }

    if not decision.allowed:
        emit_required_security_event({
            **security_context,
            "event_type": "authorization.denied",
            "reason_code": decision.safe_reason_code,
            "outcome": "not_executed",
        })
        raise Forbidden()

    operation_id = new_operation_id()
    with database.transaction() as tx:
        job_id = tx.create_export_job(
            actor_id=principal.id,
            tenant_id=principal.tenant_id,
            report_id=report.id,
            operation_id=operation_id,
            status="queued",
        )
        tx.insert_security_outbox({
            **security_context,
            "event_id": new_event_id(),
            "event_type": "report.export.requested",
            "operation_id": operation_id,
            "job_id": job_id,
            "outcome": "queued",
            "policy_version": decision.policy_version,
        })

    # Debug telemetry only; does not replace the event outbox.
    logger.info(
        "Export request queued",
        extra={
            "request_id": request_id,
            "operation_id": operation_id,
            "event": "report.export.queued",
        },
    )
    metrics.increment(
        "export_jobs_total",
        labels={"result": "queued", "resource_type": "report"},
    )
    return {"status": "queued", "job_id": job_id}
~~~

### 16.1. Reading the Design Pattern

- Failed authentication signals are emitted at the authentication layer, where no trusted identity exists to assign to `actor`.
- Metrics use finite-cardinality labels; `actor_id` and `report.id` live in security events under separate access control.
- Authorization is evaluated against the real tenant-scoped resource, independent of the logger.
- The allowed path writes the outbox event in the same transaction that creates the job; `queued` is **not** a completed export.
- The worker must later emit `job.started`/`job.completed`/`job.failed` and preserve initiator/executor via `operation_id`.
- Define explicit error handling when mandatory denial events cannot be recorded, when the database rolls back, or when systems are temporarily degraded.
- Observability helpers must avoid emitting exception messages containing tokens, query parameters, or sensitive data.

### 16.2. Do Failure Paths Need Observability?

Yes. Security failures are meaningful behavior:

- Expired tokens are not equivalent to forged tokens, yet both should be counted under accurate error codes.
- Permission denials should be distinguished from service timeouts or nonexistent resources where appropriate.
- Policy engine timeouts must produce error metrics and fail-secure outcomes, never silently dropping the trail.
- If the collector fails, an independent health path or missing-source signal must exist outside that collector.

## 17. Investigation Scenario: Data Export After Permission Change

**Simulated context:** at 09:02, account U42 is granted document admin permissions in tenant T9. At 09:05, the system receives many export requests. The worker generates files, and object storage records accesses.

### 17.1. Collected Data

| Source | Observation | Reliability / Limitations |
|---|---|---|
| IAM event | `member.role.changed`: U77 changed U42's role, policy v19. | Shows permission change; requires verifying approval and actor. |
| API metrics | `sensitive_exports_total` spiked in 5 minutes. | Detects volume shift; does not identify individual actions. |
| Application security event | `report.export.requested` by U42, tenant T9, operation J8. | Shows authenticated request; does not prove download occurred. |
| Trace | API → policy → queue → worker; worker retried once. | Helps analyze flow and errors; may be incomplete due to sampling. |
| Worker event | `report.export.file.created`, J8, object O21. | Confirms file generation. |
| Storage access event | `GET` object O21 via a valid session. | Indicates object access; requires cross-checking session and identity. |
| Collector health | Delivery lag rose by 90 seconds in one region. | Warns that timeline may not reflect true order by ingest time. |

### 17.2. From Signals to Conclusion

1. Cross-check the IAM event against tickets/approvals: was U42's role granted properly?
2. Inspect request/security events for action, tenant, resource type, verified principal, and policy decision.
3. Use `operation_id` to connect the API request, worker, and object storage.
4. Verify which data source generated the file, which accesses actually occurred, and whether ingest gaps exist.
5. Distinguish legitimate period-end activity from account abuse using purpose, frequency, volume, and policy.
6. If anomalies are confirmed, reduce privileges / revoke sessions via controlled procedures; preserve events and access trails as required for investigation.

Do not conclude "U42 exfiltrated data" solely from an export metric spike, nor conclude "no data was downloaded" simply because a trace lacks a download span. Conclusions must match **verified evidence and remaining blind spots**.

## 18. Testing Security Observability

Testing should run from **business events** to signals and actions usable by operations, including failures of the pipeline itself.

| Scenario | How to Simulate | Expected Outcome |
|---|---|---|
| Failed login | Send invalid session/token in test environment. | Clear outcome/violation logged; no token logged; no false verified actor attached. |
| Cross-tenant attempt | Principal T1 requests report belonging to T2. | Denied without data leakage; event/metric reflects accurate reason. |
| Policy timeout | Inject controlled failure into authn/authz dependency. | Fail secure; error metric and final decision trail accurate. |
| Sensitive grant | Change role through permitted API. | Commit event links actor, resource, policy version, and operation ID. |
| Transaction rollback | Trigger failure right before commit. | No audit success event; failure signal emitted per policy. |
| Worker retry | Redeliver the same job in test environment. | Preserves `operation_id`, avoids double-counting impact; clear event/outcome. |
| Trace sampling | Lower trace retention rate in test. | Mandatory security events still exist. |
| Header spoofing | Client spoofs trace/baggage, tenant, and actor. | Does not alter principal/permissions; input IDs validated/normalized. |
| Log injection | Send newlines, fake JSON, oversized payloads. | Structured logs intact, no forged records injected, size bounded. |
| Secret in payload | Use token-like test marker in failed requests. | No secret appears in logs, traces, metrics, or alert payloads. |
| Collector outage | Cut network to collector after business flow starts. | Retry/buffer or drops measured; high-risk operations follow policy. |
| Metric cardinality | Send many distinct resource IDs. | Time-series count remains bounded; resource ID not used as a label. |
| Disabled source | Disable a test source that has heartbeats. | Missing-source alert fires accurately, distinct from "no traffic." |
| Audit access abuse | Attempt to query another tenant or delete events using app privileges. | Access blocked and logged; stored records protected. |

A test is meaningful when it checks **actual signal content and processing paths**, rather than merely mocking a logger call or verifying an HTTP status code.

### 18.1. End-to-End Detection Testing

Example for testing the rule "multiple authorization denies within 5 minutes":

1. Use synthetic test data with a defined actor, tenant, timeframe, and `reason_code` catalog.
2. Emit events with accurate timestamps, unique `event_id`s, and valid schemas.
3. Verify the rule receives signals, groups properly, and avoids duplicate alert storms.
4. Verify alerts contain evidence lookup links, priority, and owner.
5. Verify alerts do not leak sensitive data to unauthorized recipients.
6. Inject late-arriving or duplicate events to evaluate deduplication and windowing limits.
7. Verify the runbook guides operators to the right verification questions and data.

## 19. Quality Metrics for Security Observability

Do not measure log volume alone. Measure **coverage**, **latency**, **usability**, **reliability**, and **data cost/risk**.

### 19.1. Metric Categories

| Metric | How to Evaluate |
|---|---|
| **Detection coverage** | Out of defined attack/control scenarios, how many emit signals and have detectable rules? |
| **Required-event coverage** | Out of committed sensitive operations, how many have corresponding mandatory events? |
| **Ingest latency** | Delay from `occurred_at` to durable receipt, measured at p50/p95/p99 and backlog age. |
| **Missing-source duration** | Time from when a source stops emitting until an alert appears. |
| **Dropped event rate** | Percentage of events dropped due to schema errors, overload, quota, or timeout, by signal type. |
| **Schema quality** | Percentage of valid events, complete required fields, and consistent `reason_code`s. |
| **Alert usefulness** | Percentage of verified alerts, triage time, duplicates, alerts lacking runbooks. |
| **Investigation readiness** | Can events be queried by `operation_id`, tenant/action, trace link, and policy version? |
| **Sensitive-data leakage** | Number of inappropriate secrets/PII found in telemetry via periodic scans. |
| **Pipeline reliability** | Health of collectors, queues, storage, publish failure counts, and recovery times. |

### 19.2. Illustrative Targets

A team might set internal targets such as:

- 100% of committed administrative role changes have a corresponding security outbox record.
- 99.9% of high-priority security events reach storage within 60 seconds during normal operation.
- Critical sources missing heartbeats for over 3 minutes must trigger an alert.
- Zero tokens/secrets in periodic telemetry sample checks.
- Every high-severity alert has an owner, runbook, and link to retrieve related events.

**These numbers are examples**, not mandatory standards. Targets must be tailored to architecture, risk requirements, traffic, and operational capacity; document measurement methods, exclusions, and data-loss behavior.

## 20. Data Ownership and Incident Operations

Security observability spans multiple teams. A complete pipeline can still fail if nobody owns schemas, handles alerts, or maintains collectors.

| Team / Role | Typical Responsibilities |
|---|---|
| Product owner | Defines sensitive actions, business impact, and risk tolerance. |
| Security architect | Sets observability requirements from threat models, trust boundaries, and control goals. |
| Application team | Instruments decision points, ensures event semantics, and filters sensitive data. |
| Platform/SRE | Manages agents/collectors, queues, storage, performance, technical retention, and telemetry outages. |
| Detection/SOC | Authors detection rules, triages alerts, maintains runbooks, and investigates incidents. |
| Privacy/compliance | Reviews personal data, viewing rights, retention, sharing, and evidentiary procedures. |

### 20.1. Runbook When a Monitoring Gap Is Detected

A minimal runbook may include:

1. Identify the affected service/source, outage start time, and impacted signal types.
2. Check agent, collector, queue, and storage health plus recent configuration changes.
3. Identify sensitive operations that occurred during the gap via DB transactions, outbox, storage access, and independent sources.
4. If mandatory audit policies cannot be upheld, apply temporary controls to high-risk operations.
5. Restore the pipeline, process backlog/dedup, and mark which data was recovered vs. unrecoverable.
6. Document the incident timeline, impact, root cause, and preventive actions.

Investigating a failed observability system requires independent verification sources and infrastructure data. Never rely solely on a dashboard that may itself be losing data.

## 21. Common Architectural Mistakes

**"Just monitor HTTP status codes."** HTTP 200 may only mean a request was accepted while export has not finished; HTTP 403 does not identify the identity source, policy type, or trust boundary.

**"All application logs are audit logs."** Debug logs may be sampled, reformatted, and purged on short retention. Audit evidence requires dedicated durability, completeness, and access controls.

**"Trace ID proves who did it."** A Trace ID only links execution steps. Identity must be authenticated and permissions enforced via trusted sources.

**"Log the entire request so investigations have enough data."** This typically creates an unnecessary trove of tokens, PII, and sensitive payloads. Select purposeful fields, use reference IDs, and enforce access policies.

**"More metric labels mean richer detail."** Labels containing `user_id` or `request_id` can trigger cardinality explosions, drive up costs, and create denial-of-service vectors.

**"Having a deny metric catches all authorization flaws."** If an API path skips policy and returns success, the deny metric stays zero. Coverage testing and state-change reconciliation are essential.

**"No events means no attacks."** Silence may stem from sampling, disabled sources, parser bugs, or compromised collectors. Missing-source detection is required.

**"When the collector fails, drop all events to stay stable."** Dropping debug telemetry differs from losing evidence of permission changes or sensitive access. Risk-tiered policies are needed.

**"Security dashboards enforce security themselves."** Dashboards and alerts do not replace authorization, tenant isolation, network controls, encryption, or fail-secure behavior.

**"Add observability only after production launch."** Without instrumenting authentication, authorization, and state transitions from the start, reliable post-incident reconstruction may become impossible.

## 22. Observability Review Checklist for Secure Design

Use this checklist when evaluating designs before deployment:

- [ ] Security questions are derived from the threat model and assets to protect.
- [ ] Mandatory signals are chosen for authentication, authorization, data access, admin changes, and break-glass where applicable.
- [ ] Signals are emitted at **trusted enforcement/decision points**, never based on client self-declarations.
- [ ] Event schemas include versioning, action, outcome, source, timestamp, and sound correlation IDs.
- [ ] Mechanisms distinguish requested / allowed / denied / queued / committed / completed / failed.
- [ ] Actor, executor, tenant, resource, and policy version can be linked across APIs, queues, and workers.
- [ ] Trace context and client fields are normalized and never used to grant permissions.
- [ ] Metrics use low-cardinality labels; detailed IDs reside in properly access-controlled events/logs/traces.
- [ ] Debug logs/traces use appropriate sampling; mandatory events have separate durability and coverage.
- [ ] Thresholds, alert recipients, runbooks, and false-positive evaluation are defined.
- [ ] Log injection, secret leakage, producer spoofing, and query abuse are controlled.
- [ ] Service producers, collectors, viewers, and audit admins have properly separated privileges.
- [ ] Policies exist for retention, data residency, masking, encryption, and tenant-scoped viewing.
- [ ] Retries, buffers, backpressure, dropped-event measurement, and source heartbeats are designed.
- [ ] Behavior is defined when evidence for high-risk actions cannot be saved.
- [ ] Rollbacks, collector outages, retries, cardinality attacks, spoofing, and privacy are tested.
- [ ] Criteria measure telemetry coverage, event quality, and incident readiness.
- [ ] Core security controls continue functioning when observability is unavailable.

### 22.1. Sample Architecture Decision Record

~~~text
Decision: Add security observability for export API and worker.
Asset: Sensitive tenant financial reports.
Risks: Cross-tenant access, abnormal data exports, audit event loss.
Instrumentation points:
  - identity: authentication outcome
  - policy: allow / deny / error + policy version
  - API: export requested + operation_id
  - worker: job started / completed / failed
  - storage: object access events and volume
Required data: Trusted actor, tenant, resource type, action, outcome.
Correlation: request_id, operation_id, job_id, trace link.
Metrics: Counters by decision, action, and resource type;
         never use arbitrary user_id/tenant_id as metric labels.
Durability: Transactional outbox for committed export requests.
Sampling: Debug traces may be sampled; security events follow policy.
Fail secure: Never bypass authorization when policy dependencies fail.
Pipeline: Authenticated collector, durable queue, RBAC, missing-source alerts.
Privacy: Never log tokens, report payloads, cookies, or file contents.
Detection: Export volume spikes, permission changes near export time.
Investigation: Link identity events, export jobs, and storage accesses.
Testing: Spoofed actor, rollback, collector down, retry, leak tests.
Owner: Application + Security + SRE, shared runbook.
~~~

This is a review template; each system must explicitly specify retention, latency targets, data residency, mandatory evidence types, and accountable roles per its own policies.

## 23. Hands-On Exercise

**Scenario:** An internal learning platform has a login service, a course management API, a learning-progress export worker, and an instructor dashboard. Users belong to multiple organizations. An update adds the ability to export learner rosters. After rollout, requests to the export endpoint spike sharply, and operations wants to know whether data has leaked across organizations.

Propose a design for:

1. The **trust boundaries** from browser to storage and where security events must be emitted.
2. At least three types of logs, metrics, and traces to determine the cause of the traffic spike.
3. How to identify actor, tenant, resource, and worker executor without relying on client-sent fields.
4. An event taxonomy distinguishing export requested, authorized, worker completed, and user downloaded.
5. Detection rules for high-volume exports combined with permission changes and tenant isolation errors.
6. System behavior when the policy engine fails or the mandatory audit path is unavailable.
7. Metric label limits to avoid high cardinality and fields excluded for privacy.
8. How to test a hypothetical vulnerability where the API skips authorization yet still returns 200.

### 23.1. Solution Hints

- Place signals at the identity service, gateway, policy engine, API, queue, worker, storage, and collector health. Each emission point reports only what it can reliably know.
- Use `authorization_decisions_total` and `export_jobs_total` metrics by outcome/action/resource_type; use structured security events with `actor_id`, `tenant_id`, `operation_id`, and policy version; use traces to connect call paths and diagnose latency.
- Emit `requested`, `authorization.allowed/denied`, `queued`, `completed/failed`, and `downloaded` events from appropriate sources; never infer `downloaded` from `completed`.
- When the policy engine fails, default to deny if permissions cannot be verified. For sensitive exports, consider deferring/denying if mandatory events cannot be durably stored per policy.
- Build rules combining rising export volume, recently granted privileges, multiple sensitive resources, and tenant mismatch indicators. Investigate using events and storage sources without blindly blocking legitimate bulk exports.
- Test policy bypass by introducing a faulty path in a controlled environment: reconciliation between DB/storage changes and security events must detect the coverage gap even when the deny metric does not rise.
- Protect telemetry with authenticated collectors, quotas, RBAC, retention, and missing-source detection; never log learner rosters or access tokens.

## 24. Academic Conclusion

Observability supports security by making **actual system behavior and protective control effectiveness verifiable**. Logs explain events, metrics detect trends, traces link processing chains, and security/audit events provide semantics and evidence suited for high-risk actions.

A sound design places instrumentation at trust boundaries, verifies identity before attaching it to events, distinguishes permission decisions from execution outcomes, and protects the telemetry pipeline as a sensitive asset. Detection, investigation, and recovery capabilities must be designed into the architecture from the start alongside **least privilege, secure defaults, defense in depth, and fail secure**.

When reviewing a system, pick a concrete attack scenario and ask: **If this happens tomorrow, which signals will appear, where do they come from, how trustworthy are they, how long will detection take, and who will act?** If you cannot answer, that is a gap to close before putting the system into operation.
