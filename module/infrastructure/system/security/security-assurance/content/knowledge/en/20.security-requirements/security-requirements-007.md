# Logging Requirements

**Logging requirements** are a verifiable set of specifications defining **what events the system must record, when, with which data fields, how logs are protected and shipped, who may access them, how long they are retained, how incidents are detected, and what evidence proves the control works**. For security assurance, logging is not merely calling `logger.info(...)` in a few places in code. It is the chain linking security objectives to **detection, investigation, action traceability, control conformance checks, and operational proof**.

For example, an online learning platform lets instructors export gradebooks. A log line `Export completed` fails to answer *who requested it, which class gradebook was exported, which tenant it belonged to, whether they were authorized, which job ran, where results were stored, whether the export was replayed, and who downloaded the file*. Yet logging **the entire gradebook contents, access tokens, or private keys** leaks data. Thus, logging requirements must balance **investigability, integrity, availability, utility, and data minimization**.

This lesson belongs to the **Security requirements** chapter of **SECURITY_SECURITY_ASSURANCE**, whose objective is: *Build an evidence-based approach to evaluating whether a system meets security objectives, from risk analysis, requirements, and security controls to testing, auditing, and finding remediation; learn to organize continuous security assurance across development and operations.* Accordingly, the lesson builds requirements along the structure **risk → requirement → control → test/evidence → assessment → finding/remediation → reassessment**.

**Core message:** logs support security decisions only when they capture the **right events, right semantics, right sources, sufficient context, right timestamps, tamper protection, timely queryability, and without introducing new security or privacy vulnerabilities**.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish application logs, security events, audit trails, access logs, infrastructure logs, traces, metrics, and alerts.
2. Derive logging requirements from risk scenarios and security objectives instead of logging everything and hoping to catch incidents.
3. Classify critical security events: authentication, authorization, privilege changes, sensitive data access, configuration changes, key/secret lifecycles, control failures, and anomalous behavior.
4. Design **event schemas** with actor, action, resource, tenant, outcome, event time, source, correlation, and version.
5. Write requirements with clear scope, triggers, expected behavior, acceptance criteria, owners, retention, failure behavior, and tests.
6. Design pipelines for collecting, normalizing, transporting, storing, searching, and monitoring logs, including reliability and lost/delayed/duplicate events.
7. Protect confidentiality, integrity, and availability of logs; mitigate log forging/injection, overly broad access, and trail erasure.
8. Balance observability with privacy, data minimization, pseudonymization, retention, and legal holds per applicable policies/laws.
9. Apply secure logging in Java/Spring and across API, queue, worker, database, cloud, CI/CD, and vendor flows.
10. Build matrices of positive/negative/failure-mode tests, including tests when collectors disconnect.
11. Author Claim–Argument–Evidence and distinguish design, implementation, and operating effectiveness.
12. Manage findings, evidence gaps, exceptions, remediation/retests, and continuous logging assurance programs.

## 2. How do logging requirements differ from log statements?

### 2.1. Logger statements, events, and security requirements

These three levels are not equivalent:

| Level | Example | Limitation |
|---|---|---|
| **Code line** | `logger.info("Login failed")` | Unclear actor, reason, source, time, collector, retention |
| **Event contract** | `auth.login.failed` with `actor_id`, `client_context`, `reason_code`, `outcome` | Does not define coverage, when mandatory, loss handling, recipients |
| **Security requirement** | "Every denied login across in-scope APIs must emit an event matching schema X, shipped to central platform under condition Y; on pipeline failure, the system alerts per policy Z" | Enables concrete tests/evidence for evaluation |

A good requirement describes **observable conditions and outcomes**, not just technology. "Must use ELK/SIEM" is a technical choice; it does not state what must be detected or investigated.

### 2.2. Logging is not a standalone security control

Logging can:

- Provide evidence for **detection** and incident response.
- Support **accountability** and reviews of privileged actions.
- Confirm events of security controls such as deny/allow, key rotation, and policy changes.
- Indicate system state, errors, and drift.

Yet logging **does not itself prevent unauthorized access**; authentication, authorization, isolation, and preventive controls are still required. Having an access log does not prove that access was permitted.

### 2.3. "Complete logging" is always scoped

You cannot record and keep every request payload, every row read, or every memory event indefinitely. Specify:

- **Protected targets:** accounts, grade data, secrets, privileged controls.
- **Meaningful events:** grants/revocations, login failures, unauthorized exports, policy changes.
- **Required detail:** metadata, identifiers, results, and reason codes.
- **Sensitivity:** personal information and secret data.
- **Volume, timing, and retention:** matched to risk and operational capacity.
- **Coverage:** endpoints, environments, data flows, third parties.
- **Exceptions:** paths intentionally omitted for data minimization, with rationale.

## 3. Classifying telemetry

| Type | Objective | Example | Does not prove alone |
|---|---|---|---|
| **Application log** | Operational diagnostics | Request timeout, cache miss, business exception | Complete security event coverage |
| **Security event** | Identify security-relevant actions/conditions | `authz.denied`, `secret.accessed` | That the event was alerted/triaged |
| **Audit log/trail** | Trace "who did what, to what, when, outcome" | Role changed, grade edited | Cannot be forged, if protections lack |
| **Access log** | Observe network/API access | Source, method, status, route | Object-level permissions verified |
| **Infrastructure/cloud log** | Infrastructure and control-plane activity | IAM changes, object store access | Application business logic covered |
| **Distributed trace** | Follow requests across services | Traces/spans, service calls | Usable as a substitute for audit trails |
| **Metric** | Quantify over time | auth failures/sec, queue lag | Individual action details for investigation |
| **Alert/detection** | Signal actionable conditions | Multiple 403s from one identity | Incident was handled |
| **Evidence record** | Tie checks/controls to proof | Run ID, test result, config hash | Raw logs alone suffice for assurance |

One event can serve multiple purposes, yet must be **defined by need**. Never treat distributed traces (which may sample and carry payloads) as a reliable audit trail for all privileged actions.

### 3.1. Audit events vs. diagnostic messages

Audit events need **structure, stable schemas, and sufficient attribution**, whereas diagnostic logs may evolve across versions to aid debugging. When upgrading versions, log text may change, yet never break event contracts relied upon by detections and audit workflows.

### 3.2. Events vs. alerts

One `login.failed` is an **event**. A rule "same principal denied repeatedly within an evaluation window" may raise an **alert**. Alerts also need owners, severity, runbooks, deduplication, escalation, and feedback; never emit one event and claim attack detection is operational.

## 4. Starting from risks and security objectives

### 4.1. Running scenario: exporting gradebooks

Suppose instructors may export grades only for assigned classes. Threat scenarios:

1. A valid instructor alters `classId` to access another class (BOLA).
2. API denies properly yet emits no audit event; investigators miss ID probing.
3. Worker reads `tenantId` from a forged message and exports the wrong tenant's data.
4. An operator changes policy to disable auditing or allow direct-path bypasses.
5. Logs record tokens or gradebook contents, turning the log viewer into a leak vector.
6. The collector stops ingesting events while dashboards report "0 violations".
7. Timestamps skew across API, queue, and worker, breaking investigation timelines.
8. An actor with log access deletes events recording their own actions.

Each threat yields **distinct requirements**, not all solved by `logger.info()`.

### 4.2. Connecting threats, requirements, and evidence

| Risk | Logging/security requirement | Control | Verification |
|---|---|---|---|
| BOLA bypassed | Every export endpoint denial emits event with actor, class, tenant, outcome | Server-side authorization + audit | Cross-tenant negative tests and audit assertions |
| Forged/replayed jobs | Worker logs job accepted/rejected/completed tied to job ID/producer | Queue identity, schema, idempotency | Forged/duplicate/stale message tests |
| Silent permission edits | Role/permission changes log actor, subject, old/new role, approval ref | Privileged audit events | Authorized/unauthorized role-change tests |
| Logs contain secrets | Sensitive fields stripped/redacted per event contract | Allowlist DTOs, safe logging | Synthetic secret canary tests |
| Log deletion/tampering | Audit stream enforces access controls and retention/integrity controls | Restricted append/log service, tamper checks | IAM negative tests, integrity/reconciliation |
| Collector outage | Pipeline health monitored and alerted on lag/source loss | Heartbeats, backlog/lag metrics | Simulated collector outage |
| Broken timelines | Event timestamps and clock synchronization verified | Time sync + timestamp schema | Clock skew and ordering tests |
| Unauthorized log access | Only approved roles view/export logs | RBAC/ABAC and audited access | Unauthorized analyst/read/export tests |
| Tenant A views B's logs | Log queries/exports restricted by tenant when required | Tenant isolation and index policies | Cross-tenant log access tests |

### 4.3. Security logging vs. product analytics logging

Being able to trace a sensitive action does not authorize reusing those logs to profile learner behavior or run ads. **Purpose, access, retention, and recipients** must be defined separately. Privacy reviews may be required if logs contain personal information, including IPs, user IDs, or device identifiers.

## 5. Event categories to evaluate

The list below is **risk-based guidance**; not every system must log every event at the same granularity.

### 5.1. Authentication and session lifecycle

- Security-relevant login successes/failures.
- MFA challenges, successes/failures, enrollment, resets, disablement.
- Password resets/recovery, credential changes.
- Account lock/unlock, disable/enable.
- Session creation, renewal, revocation, suspicious refreshes.
- Meaningful token validation errors: invalid issuer/audience/signature, expired, revoked.
- Service account/key authentication failures.
- Risk signals: logins from anomalous contexts, detected brute-force patterns.

**Never log passwords, OTPs, raw access/refresh tokens, full Authorization headers, or recovery codes.** Usually only a protected token ID/scope metadata is needed per policy, never raw credentials.

### 5.2. Authorization and data access

- Denied operations on sensitive assets.
- Granted access for high-impact actions: exports, bulk downloads, grade edits, role grants.
- Data sharing, external downloads/signed URL issuance where appropriate.
- User/service/tenant/object permission adjustments.
- Break-glass/impersonation/support access.
- Privileged API usage, secret access, controlled data edits.
- Unauthorized direct-path or cross-tenant attempts.

**Do not log every single row read by default** if it creates massive volume and privacy risks; define meaningful events by asset value and investigative needs.

### 5.3. Administrative/security configuration changes

- IAM role, policy, group, and service identity changes.
- Authentication, authorization, network, and TLS/trust anchor config changes.
- Key, certificate, or secret creation/rotation/revocation; never log secret values.
- Enabling/disabling audit settings, collectors, alerts, and retention rules.
- Critical feature flags or security exceptions changes.
- Creating/deleting privileged API keys and credentials.
- CI/CD release approvals, artifact signing, deployments, rollbacks.
- Backup, retention, or data-sharing configuration edits.

For major changes, capture **who, what, scope, controlled before/after, approval/change reference, time, outcome, and affected services**.

### 5.4. Sensitive data and business workflows

For a learning platform:

| Activity | What to trace | What to exclude from logs |
|---|---|---|
| Teacher edits grades | Actor, submission/grade ID, class/tenant, action, result, reason/change ref | Raw submission contents or unrelated data |
| Gradebook export | Requester, class/tenant, job ID, approval/authz outcome, file ref | Raw score lists, full file content |
| Report download | Actor/service, object ref, authorization outcome | Signed URLs containing bearer secrets or file bytes |
| Change teacher assignment | Grant/revoke, actor, subject, resource, old/new scope | Credentials and unnecessary sensitive payloads |
| View sensitive support case | Actor, case reference, access purpose, result | Private counseling/support narratives |
| Change consent/data sharing | Actor, purpose/category, before/after, request reference | Excessive tracking details beyond purpose |
| Deletion/retention job | Scope, job ID, outcome, exceptions, downstream state | Dumping all deleted data |
| Report worker failure | Job/tenant scope, error category, retry state | Files, tokens, PII inside exceptions |

### 5.5. System, security-control, and operational failures

- Rate limit/quota triggers, in-scope WAF rule hits.
- Policy decision point unavailable, fail-closed/degraded transitions.
- Meaningful TLS/mTLS certificate validation failures.
- Container/security policy violations, unexpected admin port access.
- Database privilege failures, storage access denials.
- Log collector/agent disconnections, queue backlogs, ingestion errors.
- Integrity verification failures, unauthorized deletion attempts.
- Significant configuration drift and monitoring blind spots.

**Failure events also require schemas and owners**; "monitoring shows no errors" means nothing if the collector dropped offline.

## 6. Event schemas: designing sufficient information

### 6.1. Commonly required fields

| Field | Meaning | Verification question |
|---|---|---|
| `event_id` | Unique event identifier in scope | Can it deduplicate/replay and trace? |
| `event_type` | Stable taxonomy event name | Do alerts/parsers interpret it reliably? |
| `schema_version` | Contract version | Do consumers handle differing versions? |
| `event_time` | When the event occurred | Clear UTC/offset and trusted clock source? |
| `observed_at` / `ingested_at` | When the collector received it | Are late arrivals/lag detectable? |
| `service`, `env`, `instance` | Source and runtime | Linkable to build/version? |
| `actor_id`, `actor_type` | Acting subject (user/service/unknown) | Obtained from verified context? |
| `actor_tenant_id` | Actor's scope where applicable | Never trusting raw client headers? |
| `action` | Performed action | Matches business policy? |
| `resource_type`, `resource_id` | Asset/target object | Searchable without leaking data? |
| `resource_tenant_id` | Tenant owning the asset | Helps detect cross-tenant attempts? |
| `outcome` | Success, denied, error, pending | Distinguishes denial from system error? |
| `reason_code` | Non-sensitive reason code | Avoids exposing internal policies/secrets? |
| `request_id`, `trace_id`, `job_id` | Correlation across steps | Protected against client spoofing/forging? |
| `authn_method`, `policy_id` | Auth method, applied policy | Uses versions/IDs instead of secrets? |
| `source_context` | IP/device/network when needed for investigation | Clear privacy/classification and trustworthiness? |
| `change_reference` | Ticket, approval, incident when applicable | Linked to the exact change? |
| `data_classification` | Log protection tier | Matches RBAC/retention? |

Not every event needs every field; define **required/optional per event type**. For instance, a failed login lacking a verified actor can log `actor_type=unknown` and a safe external identifier if policy allows, without falsely claiming `actor_id` was authenticated.

### 6.2. Distinguishing actor, subject, and executor

A support workflow might involve:

- **Actor:** administrator executing the request.
- **Subject:** learner account whose permissions are modified.
- **Executor:** backend service or batch worker performing the action.
- **Delegation:** "service X acting on behalf of user Y" with scope/expiry.

Logging only `actor=report-worker` hides who requested the export. Yet never trust `requestedBy` from a raw queue message unless verified against job records/tokens.

### 6.3. Outcomes must carry consistent semantics

Suggested states:

- `SUCCEEDED`: operation completed per business criteria.
- `DENIED`: policy denied.
- `FAILED`: permitted to attempt, yet failed during processing.
- `PENDING`: accepted, not yet finished.
- `CANCELLED`: cancelled.
- `UNKNOWN`: insufficient basis to determine outcome.

An API returning 202 Accepted **does not mean** the export finished; emit events when the worker completes/fails, correlated by job ID.

## 7. Event taxonomy and naming conventions

### 7.1. Stable names decoupled from message strings

Use machine-readable event types such as:

```text
auth.login.succeeded
auth.login.failed
auth.mfa.challenge.failed
auth.session.revoked
authz.resource_access.denied
data.grade.updated
data.report_export.requested
data.report_export.completed
data.report_export.failed
data.report_download.denied
identity.role.granted
identity.role.revoked
security.policy.changed
security.secret.rotated
security.audit_pipeline.unhealthy
deployment.production.approved
```

These names are **illustrative organizational conventions**. Existing standard taxonomies may be used if chosen; what matters is consistency, versioning, ownership, and schema documentation.

### 7.2. Event schema versioning

When renaming fields or changing types, outcomes, or taxonomies:

1. Identify dependent producers/consumers.
2. Provide versioning or backward-compatibility strategies.
3. Test parsers, SIEM rules, alerts, reports, and retention/search.
4. Roll out while monitoring lag, drops, or parse errors.
5. Record cutover times and version mappings.
6. Never drop critical security fields merely to cut logging costs without risk review.

### 7.3. Severity is metadata, not a substitute for event type

`ERROR` does not automatically mean a security incident. A `DENIED` event may be normal policy enforcement, whereas a burst of denials in an anomalous pattern may trigger an alert. Use event types and severity/alert classifications properly; never label every 403 a "critical breach".

## 8. Timing accuracy and event ordering

### 8.1. Event time differs from ingest time

In distributed systems:

- API emits an event at `T1`.
- Message queues and worker processes at `T2`.
- Collector receives the log at `T3`.
- SIEM index becomes queryable at `T4`.

These points differ. Requirements must specify **timestamps, lag, and query availability**. Never assume ingestion order guarantees exact execution order.

### 8.2. Timestamp rules

- Use easily parseable formats with explicit timezone/offset, typically UTC.
- Specify required precision (milliseconds/microseconds for correlation) without assuming absolute accuracy.
- Synchronize system clocks per baseline.
- Monitor clock drift/skew across nodes, containers, managed services, and vendors where needed.
- Record `event_time` and `ingested_at` separately.
- Use monotonic clocks for **measuring durations** within a process where suitable; wall clocks for event timestamps.
- When clocks are suspect, flag time quality/uncertainty rather than asserting timeline certainty.

### 8.3. Event ordering and idempotency

Distributed systems can deliver events late, duplicated, or out of order. Requirements should specify:

- `event_id` for deduplication within appropriate bounds.
- `request_id`/`job_id` to group action sequences.
- `sequence` or version if business needs demand strict per-resource ordering.
- Logic to detect stream gaps/out-of-order arrivals.
- Never rely solely on timestamps to establish absolute ordering across unsynchronized systems.
- Protect against client-supplied correlation IDs causing tenant collisions or log forging.

## 9. Privacy and data minimization for logs

### 9.1. "Log everything" can become a risk

Logs can contain identifiers, learning activity, IPs, device identifiers, access histories, request parameters, submissions, and behavioral inferences. Multi-year audit streams can accumulate greater sensitivity than primary tables by enabling longitudinal linkage.

Requirements must distinguish **security, operational, audit, and legal/contractual needs** from secondary uses. Permission to emit security logs **does not authorize** profiling, advertising, or unrestricted employee surveillance.

### 9.2. Fields to exclude in raw form

| Category | Do not log raw without special basis | Replace with |
|---|---|---|
| Authentication secrets | Passwords, OTPs, recovery codes, raw tokens, session cookies | Protected token ID/credential ref if needed |
| Cryptographic material | Private keys, seeds, KEKs, signing secrets | Key reference/version/action/outcome |
| Financial/health/education details | Full card data, health records, submission text, bulk grades | Resource ID, event type, redacted/summarized metadata |
| Request/response bodies | JSON containing PII or secrets | Structured allowlisted audit fields |
| Sensitive URLs | Signed URLs, query API tokens, pre-signed download links | Endpoint template, object reference, no bearer query parts |
| Identity documents | Raw passport/ID scans | Case/record reference and action |
| Headers | Authorization, Cookie, Set-Cookie | Header class or validated principal ID if needed |
| Stack traces | Exception messages containing SQL/credentials/raw data | Safe error code, bounded redacted internal trace |

When security teams need deep forensic capture during an incident, enforce separate **procedures, authority, time bounds, access controls, and retention**. Never leave full payload logging running across production just "in case we need to investigate".

### 9.3. Masking, redaction, and pseudonymization

- **Masking:** partially obscure values when full values are unnecessary.
- **Redaction:** strip sensitive values from output.
- **Pseudonymization:** substitute identifiers with pseudonyms per purpose with separate mapping governance.
- **Aggregation:** summarize event metrics when individual records are unnecessary.
- **Hashing:** can aid matching in some designs yet does not automatically yield anonymity; small/predictable domains can be reversed via brute force or linkage.

Prefer **allowlisting at event creation** over relying solely on regex filters at collectors to catch secrets in raw payloads. Downstream defense-in-depth helps, yet should never be the only layer.

### 9.4. Data subject/privacy obligations

Retention/deletion, access, transparency, and purpose limitation depend on applicable laws, contracts, and processing contexts. These obligations can collide with immutable audit logs or legal holds. In such cases, **Privacy/Legal/Data Owners** must define explicit policies, valid exceptions, authorized readers, and handling workflows. Never assert universally that all logs "must be kept forever" or "must be deleted instantly".

## 10. Log injection and event authenticity

### 10.1. Log forging/injection

User input may contain newlines, control characters, or logger-format lookalikes. Concatenating directly:

```java
// Anti-pattern: raw user input can create line breaks/fake events.
logger.info("Login rejected for username=" + request.username());
```

Control characters can break text log formats or trick downstream parsers into splitting fake events. Yet stripping newlines alone fails to address Unicode, structured parsers, or field-injection cases.

### 10.2. Structured logging and typed event contracts

Prefer:

- Event objects with `event_type`, `schema_version`, and typed fields.
- Field allowlists and size/length limits.
- Encoding/escaping per output format (JSON/log sink) instead of manual text concatenation.
- Preventing clients from directly setting authoritative `actor_id`, `tenant_id`, or `outcome`.
- Server-generated `event_id`; client correlation IDs validated/sanitized if accepted.
- Protected sources/transport and producer identities.
- Collector-side parser/schema validation.
- Denying event producers rights to modify/delete historical data.

Structured JSON reduces parsing bugs, yet **does not prove events are genuine**. A compromised workload permitted to emit audit events can still fabricate or suppress events; define the trust model and use independent sources where valuable.

### 10.3. Event source trust

Events must identify **who emitted them and which system authenticated them**. Actor identity comes from a validated IdP/JWT; source IP from a gateway verifying proxy chains; timestamps from server clocks. Never assign `actor_id` from an unvalidated client-sent `X-User-Id` header.

### 10.4. Repudiation and evidence limits

Audit trails support accountability, yet **signed logs do not yield absolute non-repudiation**. Attribution depends on credential custody, identity proofing, log generation, tamper resistance, clocks, shared accounts, and investigation. If multiple admins share one account, logs holding only the account ID cannot prove which individual acted.

## 11. Log pipeline architecture and trust boundaries

### 11.1. Typical data flow

```mermaid
flowchart LR
    A["Java API / Workers"] -->|"Security events"| L["Local buffer / agent"]
    C["Cloud / IAM events"] -->|"Provider event feed"| K["Collector"]
    L --> K
    K --> V["Schema validation + redaction + routing"]
    V --> S[("Protected log storage")]
    S --> X["Search / SIEM / detection"]
    X --> D["Alert / analyst / incident workflow"]
    K --> H["Ingest health + lag metrics"]
    H --> D
    S --> E["Assurance evidence / review"]
```

In practice, collectors/agents may be managed logging services, message brokers, event buses, or sidecars. Clarify **responsibilities, permissions, failure modes, timestamps, data classifications, and reconcilability**.

### 11.2. Trust boundaries

| Boundary | Risk | Controls and checks |
|---|---|---|
| App → local agent | Compromised app, forged payloads, lost stdout | Typed events, process identities, buffering/permissions |
| Agent → collector | MITM, dropped events, unauthorized producers | Authenticated transport, receiver auth, retries, and health |
| Collector → parser | Schema drift, log injection, parse failures | Validation, quarantine, parse-error metrics |
| Parser → storage | Unauthorized writes/deletes, PII exposure | Restricted ingest role, encryption, ACLs, retention |
| Storage → SIEM | Incomplete log queries, delayed arrival | Completeness/lag checks, index versions |
| SIEM → alerts | Broken or disabled rules | Synthetic detections, rule approvals, change logs |
| Analyst → log query/export | Insider access/tenant leakage | RBAC, JIT/approvals, audit of log access |
| Log storage → evidence | Altered copies, missing source/scope | Provenance, integrity verification, controlled exports |

### 11.3. A "running" pipeline does not guarantee coverage

SIEM may show green while:

- One pod lacks an agent.
- One route bypasses the gateway and emits no access/security events.
- Workers use a different logger or old schema.
- Full queues drop events during load spikes.
- Index rules skip an event type post-migration.
- Vendors rename API fields or stop sending audit records.
- During an incident, an attacker toggles off audit flags silently.

Coverage must rely on **inventories, synthetic events, reconciliation, and pipeline health**, not just a green SIEM icon.

## 12. Reliability: generated logs differ from received logs

### 12.1. Points where events can be lost

An API may call its audit logger successfully in code while the event never reaches final storage:

1. Process crashes before flushing buffers.
2. Agent/sidecar stops running or cannot read files/stdout.
3. Network outages cause retries and queue overflows.
4. Brokers fill up, expire short TTLs, or suffer consumer lag.
5. Schema parsers reject new fields lacking dead-letter/quarantine queues.
6. Storage ingestion hits throttling/quotas/permission errors.
7. Log rotation or container restarts wipe unshipped logs.
8. Sampling/filtering accidentally applies to mandatory security events.
9. Collector receives events yet index/query layers lag behind.
10. Analysts hold access to only partial indices and fail to notice missing scopes.

Requirements must distinguish **event emission**, **delivery/acknowledgment**, **durable storage**, **query availability**, and **alert processing**; these are distinct stages.

### 12.2. Guarantee levels and semantics

| Model | Description | Issues to handle |
|---|---|---|
| **Best effort** | Send without delivery guarantees | Fits some debug logs; weak for privileged audits needing accountability |
| **At-most-once** | No retries; may drop on errors | Must assess risk of losing evidence |
| **At-least-once** | Retry until acknowledged; may duplicate | Needs event IDs/deduplication and side-effect protection |
| **Effectively-once within design scope** | Consumer/storage manages dedup/idempotency | Must not extrapolate absolute exactly-once across all systems |
| **Transactional audit/outbox** | Business write and audit/outbox record share one transaction where feasible | Still requires publisher, consumer, retention, and monitoring |
| **Synchronous durable audit** | Action depends on audit write result | Increases latency/availability impact; requires failure policy |

No single delivery semantic fits all logs. **High-impact audit events** typically require higher reliability than diagnostic INFO messages. Definitions must state **confirmation points and guarantee bounds**.

### 12.3. Correlation/reconciliation

Check completeness by comparing:
- Number of privileged operations in authoritative business records.
- Number of matching audit events for the same period, scope, and event type.
- Duplicate IDs, missing IDs, parse failures, ingestion gaps, and delayed events.
- Role/IAM changes from sources of truth against audit feeds.
- Deployments/permission changes with tickets vs. audit events.

Equal counts **do not prove events are accurate** if missing events are masked by duplicates or spoofed events; reconcile using **stable IDs and resource/action mappings** whenever possible.

### 12.4. Testing failure modes with synthetic events

In authorized test environments:
- Disconnect the collector to verify buffering/retries and alerts.
- Fill the broker or make the pipeline return controlled errors.
- Emit an incompatible schema and check parser errors/quarantine.
- Restart the app immediately after emitting an un-flushed event.
- Inject duplicate deliveries and check deduplication.
- Verify logs remain searchable by event ID post-recovery.
- Inspect telemetry for lag, drops, backlogs, and active source counts.

Tests that slow down or drop logs should not run in production without safe, authorized procedures.

## 13. Failure behavior and security-sensitive operations

### 13.1. "Audit unavailable" must be designed

When the audit channel is unavailable, options include:
- **Fail closed:** reject sensitive actions since required policy evidence cannot be recorded.
- **Durable local/outbox:** proceed if events persist durably at the source with recovery shipping plans.
- **Degraded mode:** allow a restricted action subset with limits and alerts.
- **Best-effort continuation:** accept bounded log loss within risk appetite for low-criticality events.

Do not force one choice across all services. Requirements must define **event criticality, business impact, tolerance, failure mode, recovery, and approvers**.

### 13.2. Example: protecting administrative privilege grants

If `grant_admin` is highly sensitive, a requirement may state: *Do not complete privilege grants unless a durable audit record containing actor, subject, action, scope, and change reference is created*.

This **does not mean** a business DB and external log store magically share an atomic distributed transaction. Use a local DB transaction/outbox to record both the privileged action and audit intent, then ship to a monitored audit store. Distinguish **evidence durable at source** from **centrally indexed**.

### 13.3. Dangerous fail-open code

Anti-pattern:

~~~java
try {
    auditService.recordGrant(...);
} catch (Exception e) {
    // swallow everything: still grants privilege without audit
}
roleService.grantAdmin(...);
~~~

If policy mandates guaranteed auditing before completing grants, silently swallowing exceptions violates the control. Yet merely moving "throw before grant" does not fix crash windows/concurrency. Proper transaction/outbox/ack and recovery design is needed.

### 13.4. Preventing auditing from becoming a DoS amplifier

Attackers can flood events like invalid logins to exhaust storage or choke APIs. Requirements should cover:
- Risk-based rate limiting/throttling without dropping policy-mandated high-impact events.
- Backpressure/quotas/partitioning.
- Capacity planning and log amplification controls.
- Volume spike and ingestion health detection.
- Event payload size limits and schema validation.
- Application resilience when the logging subsystem fails.

**Sampling and aggregation** can suit high-volume diagnostics, yet rules must be documented and **critical audit classes** must not be unexpectedly dropped.

## 14. Confidentiality of logs

### 14.1. Logs are a separate data store

Log repositories aggregate data across services and tenants; log access can expose user activities, network topology, transaction timing, and security posture. Protect them as **classified assets**, not harmless text files.

### 14.2. Logging access control requirements

- Only approved identities/roles may read/query/export logs.
- Separate **ingest**, **read**, **search**, **delete**, **change retention**, **manage alerts**, and **admin** rights where appropriate.
- Enforce user/tenant isolation on queries/exports in multi-tenant logging.
- Require risk-based approvals/audits for privileged, break-glass, and support access.
- Deny service producers rights to delete/edit historical logs.
- Enforce authorization, reviews, and change histories for SIEM rule admins and storage admins.
- Assign owners and lifecycles to encryption secrets/key references.
- Enforce scope, purpose, timing, and recipient controls on bulk log exports.
- Prevent public dashboards or exposed log indices from misconfiguration.
- Log accesses to logs without triggering infinite recursion.

### 14.3. Protecting transit and storage

Depending on threat model:
- Encryption in transit across app/agent/collector/storage links.
- Authenticated producers/receivers via mTLS or suitable credentials.
- Encryption at rest and key management aligned with data classification.
- Storage access policies, backups, replication, and disaster recovery.
- Network segmentation and egress/export restrictions.
- Verify vendor log handling per contracts, responsibilities, and locations where applicable.

**Encryption does not replace authorization**. An encrypted log store readable by every developer still violates security/privacy requirements.

### 14.4. Privacy controls on linkable identifiers

Even pseudonymous user IDs, IPs, or session refs can identify individuals via auxiliary data. When granting analyst access, consider:
- Are identifying fields needed in every case?
- Can summary events be separated from raw restricted events?
- Can query layers enforce scoped/timed access or masking?
- Who may de-pseudonymize under what conditions?
- Are exports/mass queries of log data audited?

## 15. Integrity, tamper resistance, and chain of custody

### 15.1. Threats to integrity

- Attackers deleting events recording their actions.
- Insiders altering timestamps, actors, or outcomes.
- Compromised workloads emitting forged logs or disabling logging.
- Collectors/parsers unintentionally altering fields.
- Storage admins shortening retention prior to investigations.
- Evidence exports edited after collection.
- Ingestion bugs leaving records inconsistent with sources.
- Clock skew distorting timelines.

### 15.2. Protection layers

| Layer | Example | What must be proven |
|---|---|---|
| **Source control** | Restricted audit logger/config, privileged change audit | Who can disable/alter logging? |
| **Identity and transport** | Authenticated producers, protected channels | Do events originate from policy-compliant sources? |
| **Storage permissions** | Append-only design, restricted deletion, separate admins | Can producers alter history unauthorized? |
| **Retention/immutability** | WORM/immutable retention or equivalent controls where suitable | Are deletion/overwrites blocked during required windows? |
| **Integrity verification** | Digests/signatures/hash chains, periodic checks | Within what scope are modifications detectable? |
| **Offsite/independent copy** | Replication to a separate administrative domain | Can an attacker compromising one domain wipe all copies? |
| **Audit of log administration** | Trace retention/delete/export/config changes | Who administers logs and when? |
| **Evidence custody** | Export metadata, original sources, hashes, reviewers | Usable in assessments/investigations? |

### 15.3. Limitations of hash chains

Hash chains link records to help detect subsequent tampering **provided** keys/checkpoints/source roots are protected and validators run regularly. However:
- A record hash does not prove its initial content was truthful.
- Compromised producers can emit forged events or omit events.
- Reordering/partitioning/rotation complicates verification.
- An attacker controlling both chain and anchors can rebuild the chain.
- Not all systems need hash chains; weigh impact, cost, and maintainability.

### 15.4. Evidence exports and chain of custody

When extracting logs as evidence:
1. Record source, query, filters, period, tenant/service, and collector identity.
2. Record timestamp/clock basis, timezone, and log schema/version.
3. Store originals and metadata in controlled repositories.
4. Compute digests to verify **exported artifact** integrity where suitable.
5. Record transfers, access rights, copies, and transformations.
6. Separate originals from redacted copies shared externally.
7. Document missing/late logs and uncertainty.
8. Apply retention/legal hold policies under proper authority.

Never rely solely on an undated screenshot with unknown queries or an un-provenanced CSV to assert who performed a privileged action.

## 16. Availability, throughput, and capacity requirements

### 16.1. Logging has a resource budget

Log pipelines compete for network, CPU, memory, disk, and storage. Designs should estimate:

- Normal/peak events per second.
- Average/max event size per schema.
- Ingest/parse/index throughput.
- Buffer/queue capacity and outage survival duration.
- Search/query latency for security investigations.
- Storage/retention/replication costs.
- High-cardinality fields and indexing choices.
- Disaster recovery/replay and failover.
- Vendor/platform quotas.
- Growth with tenants/services.

Never pick retention and "real-time" intuitively without checking data volumes and operational limits.

### 16.2. Measurable SLIs/SLOs

Illustrative requirements should carry real organization-chosen thresholds:

| Signal | Meaning | Distinction to keep |
|---|---|---|
| **Event emission coverage** | % critical actions emitting events at source | Not equal to successful delivery |
| **Delivery success/lag** | % events reaching collector within expected bounds | May not yet be indexed/searchable |
| **Query availability lag** | From event time to searchable | Differs from alert latency |
| **Alert detection latency** | From condition to alert creation | Differs from triage/containment time |
| **Dropped events** | Measurable events lost from pipeline | Reporting 0 without trustworthy instrumentation is vague |
| **Parser/schema errors** | Events failing normalization | Needs quarantine/repair |
| **Source heartbeat coverage** | Critical sources reporting health | Heartbeats do not prove full event capture |
| **Storage integrity verification** | Share of records/partitions verified | Does not prove producers never dropped events |
| **Retention policy compliance** | Records kept/deleted per policy | Must account for legal holds/exceptions |
| **Access review coverage** | Privileged readers/exporters reviewed | Reviewers must inspect effective grants |

### 16.3. Example thresholds, not mandatory standards

An organization might set an illustrative target: *for high-impact admin events, 99.9% searchable within 5 minutes with no unhandled policy losses; alert when lag exceeds thresholds*. These figures **are not universal standards**; real requirements must reflect risk, capacity, applicable laws/contracts, and control owner decisions.

If targeting "zero lost events", specify **where guaranteed** (durable source record, collector ack, protected storage) and how failure modes are tested; never assert absolutes from a dashboard alone.

## 17. Retention, deletion, backups, and legal holds

### 17.1. Retention must match log type and purpose

No single day count fits all apps and jurisdictions. Build a **retention matrix** across:
- Security audit logs and privileged activities.
- High-volume access logs.
- Debug/diagnostic logs.
- Authentication events.
- Incident evidence/forensic exports.
- CI/CD/build/deployment audits.
- Data access/privacy request records.
- Vendor/cloud provider logs.

Each category needs an owner, purpose, classification, access rules, primary/archive storage, period, deletion policy, and exceptions/legal holds.

### 17.2. Illustrative retention matrix

| Log class | Purpose | Retention decision | Evidence |
|---|---|---|---|
| Privileged IAM changes | Investigation/admin accountability | Per risk and internal/legal requirements | Config, immutability, search/retrieval tests |
| API access metadata | Availability/abuse investigations | Matched to volume and purpose | Retention rules, sampling disclosures |
| Debug logs | Short-term troubleshooting | Minimal as needed, limit PII | TTL validation and access reviews |
| Export audits | Grade confidentiality/accountability | Tied to business/audit obligations | Job/event reconciliation |
| Security incident evidence | Investigations/legal needs | Per case, legal hold if active | Case refs, custody, and hold records |
| Build/deploy audits | Supply-chain and change tracking | Per release/operating obligations | Provenance, deploy event retention |
| Vendor audit feeds | Third-party security assurance | Depends on contracts/source availability | Provider settings, extraction tests |

### 17.3. Do not resolve delete/hold conflicts by default

Immutable storage may require holding logs for a term while data rights and deletion requests may also apply depending on context. When they conflict, **Privacy/Legal and Data Owners** must define authority, retention basis, access policies, copy handling, and end-of-hold cleanup. Never delete evidence under legal hold or hoard personal data indefinitely.

### 17.4. Backups and archives are also in scope

Deleting from hot indices does not guarantee archived logs, snapshots, cold storage, vendor copies, and exported evidence follow policy. Maintain data lineage and tests:
- Do archives/restores work?
- During incidents, can the right period be retrieved within investigation windows?
- Does expired data linger in backups under valid exceptions?
- Who may restore and read?
- Does integrity/metadata survive tier transitions?

## 18. Detection rules and alert response

### 18.1. From events to detection

A security logging requirement demands recording events; a **detection requirement** adds logic to catch meaningful conditions. Example:

| Detection scenario | Events/sources | Questions |
|---|---|---|
| Brute-force/credential stuffing | Failed logins + user/network context | Thresholds, windows, and false positives? |
| Suspected account takeover | New device/session, MFA edits, sensitive actions | Are context sources trustworthy? |
| Privilege escalation | Role/permission edits, approval feed | Are there out-of-process grants? |
| Mass data export | Export requested/completed, volume metadata | Unusual for actor/tenant? |
| Cross-tenant enumeration | Denied object access patterns | Repeated denials across IDs/resources? |
| Logging tampering | Audit disabled, policy edits, missing heartbeats | Distinguished from planned maintenance? |
| Secret misuse | Secret reads + role/identity changes | Matches expected schedule/context? |
| Supply-chain changes | Build signer/deploy events | Do artifacts match approvals/provenance? |

Never hardcode "5 failed logins = attacker" across every system; calibrate thresholds with baselines, attack models, and response capacity.

### 18.2. Alert quality

Alerts need:
- Rule ID/version, event IDs, and source coverage.
- Impact-based severity/prioritization.
- Permitted actor/resource/tenant context.
- Links to searches/cases/runbooks.
- Scoped/timed deduplication and suppression.
- Owners/on-call/escalation.
- Lifecycle tracking: created, acknowledged, triaged, resolved, and feedback.
- Safeguards preventing security alerts from leaking PII/secrets via email/chat.

### 18.3. False positives and false negatives

Detection rules can misfire or miss. Assurance requires:
- Synthetic attack-like events in authorized environments.
- Rule test datasets including legitimate traffic patterns.
- Triage feedback loops.
- Coverage maps showing missing event sources or attack scenarios.
- Alert noise/capacity tracking.
- Monitoring when rules are edited/disabled or data sources vanish.

Never conclude "no attacks" simply because SIEM emitted no alerts.

## 19. Access reviews, segregation of duties, and log administration

### 19.1. Readers, producers, and administrators do not share permissions

- **Producer:** emits schema-compliant events only; cannot modify historical records.
- **Collector:** ingests/routes and manages bounded retries/quarantine.
- **Log platform admin:** manages storage/indices/rules under controls.
- **Security analyst:** reads/searches per duty and data classification.
- **Auditor/assessor:** accesses scoped evidence, potentially requiring independence.
- **Privacy/Legal:** reviews purpose/retention/access per authority.
- **Incident responder:** receives temporary elevated access for approved cases.

In small teams, individuals may wear multiple hats, yet **permission conflicts** must be examined: can a person under investigation erase their own logs? Can log platform admins tweak rules to hide deletions?

### 19.2. Break-glass and privileged access

When out-of-band sensitive log access is needed, apply:
- Approvals/incident references.
- Time-limited/JIT access.
- MFA/step-up where needed.
- Bounded query/export scopes.
- Auditing both grantors and users.
- Periodic reviews/recertification.
- Revocation upon task completion.

### 19.3. Evaluating effective access

Do not merely read documented policies. Test practically:
- Users without audit roles cannot read events.
- Tenant analysts cannot query another tenant's events.
- Producer accounts cannot delete/modify logs.
- High-privilege exports are audited.
- Disabled employees or revoked credentials lose access.
- Vendor/support access is bound by scope/time.

## 20. Multi-system log sources and shared responsibility

### 20.1. Java application logs

Applications may emit structured audit events via loggers, domain event publishers, or audit services. Verify:
- Events emit at the **exact decision point** (allow/deny/after commit).
- Actor/resource/action derive from verified contexts.
- `response.status` is not misused as a proxy for business outcomes.
- Exception paths, filters, async workers, and scheduled jobs are covered.
- Raw request bodies or bearer tokens are never logged.
- Event schemas/versions have contract tests.

### 20.2. Database logs

Database audits, query logs, and access logs capture activity app events miss, notably DBA/admin paths. Yet:
- Query logs can capture PII/secrets/SQL parameters.
- Database users are often shared app roles, failing to identify end users.
- With connection pools, design correlation and app context passing carefully.
- DB audit logs do not prove app-level business authorization.
- Read/delete permissions on DB audit records need proper separation.

### 20.3. Cloud/control-plane logs

IAM, network policies, object storage, secret access, and managed service changes often have cloud-provider-managed logging. Ensure:
- Correct event types and account/project/region scopes are enabled/collected.
- Configs are verified across **all relevant accounts/regions**.
- Log delivery/storage and logging settings permissions are protected.
- Resource IDs map to service owners.
- Retention and cost/volume match policies.
- Unauthorized changes and actual event visibility are tested.

A managed cloud service supporting auditing does not mean tenants enabled it properly or data events are collected.

### 20.4. Kubernetes/containers

Container stdout/stderr is often shipped via node agents/sidecars. Examine:
- Pod/node restarts and buffer losses.
- Multi-line stack traces, JSON parsing, and namespace labels.
- Service account identities and pod/build versions.
- Separate scheduler/control-plane audits.
- Log rotation and retention.
- Secret leaks via env dumps.
- Dynamic pods missing from static source lists.

### 20.5. CI/CD and supply chain

Security-relevant events:
- Source/branch permission edits, protected branch bypasses.
- CI runner identities, build/dependency changes.
- Secret access and certificate/signing-key usage.
- Artifact digests/signatures and registry permissions.
- Deployment approvals, rejected deploys, and rollbacks.
- Emergency exceptions/break-glass.

A "green" pipeline does not prove source/build/artifact/runtime provenance. Logs must link to revisions, artifacts, and deployment IDs.

### 20.6. Vendors, SaaS, and managed logging

When third parties supply audit feeds:
- Which event types and metadata are supported?
- What API/export/historical availability and rate limits exist?
- Clocks, time zones, schema versions, and event loss behavior?
- Vendor vs. customer audit permissions?
- Retention/access/incident notification per contracts and applicable requirements?
- Do provider reports cover the exact service/period/functions?
- Have extraction, ingestion, and buyer triage been tested?

A vendor compliance report **does not prove** your organization configured the integration and log access controls properly.

## 21. How to write testable logging requirements

### 21.1. Template for a requirement

Instead of "the system must have audit logs", use this template:

> **When** [condition/event] occurs within [system/environment/scope], **component** [owner/producer] must emit [event type/schema] containing [required fields] using [trusted identity/time sources] and write/deliver to [durable point/collector] within [operational target or policy]; excluding [prohibited data]. Upon [failure mode], the system must [deny/persist durably/alert/restrict] per [risk decision]. **Evidence:** [positive/negative/failure-mode tests, configs, and operating records].

Requirements must state **WHY** (risk/control objective), **WHAT** (event), **WHEN** (trigger and state), **WHERE** (source/destination), **WHO** (actor/owner), **HOW VERIFIED** (tests), and **LIMITS** (data minimization, retention, failure modes).

### 21.2. Requirement quality

High-quality requirements are:

- **Atomic:** never pack dozens of independent clauses into one unassessable requirement.
- **Unambiguous:** event classes, required fields, scopes, and outcomes clearly defined.
- **Necessary:** linked to risks, threats, security objectives, or obligations.
- **Feasible:** implementable/testable within reasonable infrastructure and cost.
- **Verifiable:** clear test oracles and acceptance criteria.
- **Traceable:** links risks/controls/code owners/tests/evidence.
- **Consistent:** does not conflict with privacy, retention, access, or failure modes.
- **Versioned:** changes carry rationale, impact, and approval.
- **Owned:** has an accountable owner and review cycle.

### 21.3. Anti-patterns

- "Log all user actions" without defining *action* and data minimization.
- "Never lose logs" without specifying source/destination/ack, recovery, and trade-offs.
- "Log details for debugging" while dumping credentials into payloads.
- "Send logs to SIEM" lacking parsers, coverage, alerts, or tests.
- "Record timestamps" without timezone and clock synchronization.
- "Logs must be immutable" while producers hold storage modify/delete permissions.
- "Retain logs long-term" without purpose, policy, retention owner, or privacy assessment.
- "Critical alerts must be handled quickly" without scales, recipients, or failure reporting.

## 22. Reference logging requirement catalog

Codes **LOG-REQ-001…LOG-REQ-030** are internal lesson examples, not control codes from external standards. SLOs, durations, and scopes must be chosen by risk/control owners; never cite these items as confirmation a system is compliant.

| ID | Verifiable security requirement | Core acceptance criteria |
|---|---|---|
| **LOG-REQ-001** | Every denied login in scope emits a structured auth event | Type/outcome/time/source/reason present; no passwords/tokens logged |
| **LOG-REQ-002** | MFA enrollment/reset/disable and sensitive recovery actions are audited | Actor, subject, method, outcome, approval where applicable |
| **LOG-REQ-003** | Role/permission/tenant membership changes produce audit records | Old/new scope, initiator, subject, resource, outcome, reference |
| **LOG-REQ-004** | Denied access on sensitive objects/data emits events | Principal, resource ref, tenant/action, policy decision |
| **LOG-REQ-005** | Data exports/bulk downloads have lifecycle auditing | Requested, authorized/denied, completed/failed, download events as appropriate |
| **LOG-REQ-006** | Critical grade/assessment changes are audited | Actor, resource, authorized action, outcome; no raw sensitive payloads |
| **LOG-REQ-007** | Privileged/admin/config changes leave trails | Old/new approved metadata, ticket/ref, service, actor, outcome |
| **LOG-REQ-008** | Key/secret/certificate lifecycles are logged safely | Key reference/version/action/outcome; no secret material |
| **LOG-REQ-009** | Log records maintain stable schemas/versions | Parser/consumer contract tests pass; drift alerts |
| **LOG-REQ-010** | Events include IDs/time/correlation per design | Event/source timestamps, event ID, service, request/job IDs |
| **LOG-REQ-011** | Actor identities derive from verified sources | Synthetic forged headers do not create privileged spoofed actors |
| **LOG-REQ-012** | Credentials and unnecessary data are excluded | Synthetic secret tests absent across in-scope sinks |
| **LOG-REQ-013** | Log inputs cannot break formats or forge events | CRLF/control chars encoded/validated, schema parses cleanly |
| **LOG-REQ-014** | Critical audit events meet defined delivery semantics | Outage/retry/duplicate tests match policy and event IDs |
| **LOG-REQ-015** | Ingest pipelines have health/lag/drop monitoring | Collector down, parser errors, and missing sources emit signals |
| **LOG-REQ-016** | High-impact audits follow pre-decided failure behavior | Sensitive actions do not bypass policy when audit is unavailable |
| **LOG-REQ-017** | Log producers cannot edit/delete protected history | Negative IAM/delete/overwrite tests deny |
| **LOG-REQ-018** | Log storage/access is protected per classification | Read/export/admin rights; unauthorized actors denied |
| **LOG-REQ-019** | Security log admin actions are also audited | Access, retention/rule edits, export/delete attempts recorded |
| **LOG-REQ-020** | Log retention/deletion/holds follow policy versions | TTL/archival/backup/hold tests, owners & exceptions |
| **LOG-REQ-021** | Time quality supports forensic investigation | Event/ingest times, timezones, and clock skew monitoring |
| **LOG-REQ-022** | High-risk alert rules are tested | Synthetic detection triggers, routing/runbooks/escalation |
| **LOG-REQ-023** | Security control failure events are observable | Policy engine, TLS/identity/authorization failures within scope |
| **LOG-REQ-024** | Cloud/control-plane audit feeds enabled across scope | Accounts/regions/event-type inventory reconciliation |
| **LOG-REQ-025** | Queue/worker jobs correlate events with requesters | Request→job→worker→file/download traces tied to trusted IDs |
| **LOG-REQ-026** | No cross-tenant log queries/exports | Negative tenant-scoped read/export tests |
| **LOG-REQ-027** | Incident evidence maintains provenance and custody | Source/filter/period/digest/transfer records and access controls |
| **LOG-REQ-028** | Logger/schema/rule changes are reviewed | Config changes, PR/approvals, post-deploy checks |
| **LOG-REQ-029** | Monitor/collector failures do not report false greens | Unavailable tools/sources show Gap/Unhealthy, never Zero Findings |
| **LOG-REQ-030** | Logging scope and effectiveness reviewed periodically/on triggers | Coverage, findings, retests, and residual risk reports |

### 22.1. Avoid applying identical requirements across all sensitivity tiers

For example:
- Login denial events matter for brute-force detection.
- Grade export logs need strong actor–tenant–resource–job traceability.
- Debug cache misses are mostly operational and can be sampled.
- CA signing operations may demand higher custody/integrity controls than ordinary apps.
- Vendor telemetry requires contracts, data transfer/privacy, and distinct reader access.

Programs should tier events/controls by **risk tier** instead of forcing identical retention and latency on all data.

### 22.2. Separating functional and nonfunctional requirements

**Functional requirements:** which events are emitted and which fields they carry upon business/security actions.

**Nonfunctional requirements:** consistency, reliability, latency, capacity, confidentiality, integrity, retention, availability, and operational support.

For example, `grade.export.completed` (functional) and making events searchable within an approved timeframe (nonfunctional) can be tested separately. Never pass both from a single console screenshot.

## 23. Detailed requirement examples with acceptance criteria

### 23.1. LOG-REQ-005 — Auditing gradebook exports

**Risk:** unauthorized exports or inability to investigate learner grade disclosures.

**Scope:** public/private export APIs, queues, report workers, and download endpoints across inventoried versions/tenants.

**Statement:** Every export request must emit `data.report_export.requested` or `data.report_export.denied` with verified actor ID (or `unknown` if unauthenticated), tenant/resource reference, request ID, authorization decision, policy ID/version, and event time. Accepted jobs must emit `completed`/`failed` or `cancelled` events per job state, bound to the same job ID. Report issuance/downloads require events per data-access policy. Never log gradebook contents, raw bearer tokens, or signed URL secrets.

**Acceptance tests:**
1. Assigned teacher creates job; `requested` event contains actor, tenant, class, outcome, job ID.
2. Out-of-scope teacher is denied; `denied` event exists, no unauthorized job/file created.
3. Worker success/failure emits events with the same job ID.
4. Queue duplicates/replays do not trigger infinite audit loops or out-of-policy side effects; event IDs preserve traceability.
5. Spoofed tokens/headers do not become verified actors.
6. Log pipeline failure: operations and audit delivery follow reliability/failure requirements.
7. End-to-end event retrieval from log store by authorized reviewer; out-of-scope readers denied.

**Evidence:** API/worker integration tests, request/job/object records, synthetic event payloads, collector ingestion, queries, IAM policies, build/deploy mappings, error logs, reviewer sign-off.

### 23.2. LOG-REQ-012 — Excluding credentials

**Risk:** log repositories leaking tokens, passwords, or keys.

**Statement:** In-scope loggers/audit events emit only approved fields. User inputs, raw headers, secrets, and exception details must not be logged automatically. Sensitive values are stripped/redacted before leaving the source trust boundary. Any special diagnostic capture requires separate scope/duration/access/retention.

**Acceptance tests:**
1. Use recognizable synthetic canary tokens/passwords/keys.
2. Trigger failures across logins, APIs, file uploads, vendor calls, and exceptions.
3. Query logs across app, agent, collector, SIEM, error tracker, and tracing platforms.
4. No secret canaries appear in any in-scope sink.
5. Structured fields remain sufficient to investigate actions/outcomes without secrets.
6. Dependency and HTTP client logs/traces are also reviewed, not just the dedicated audit logger.
7. Explicitly note uninspected sources rather than claiming global compliance despite gaps.

### 23.3. LOG-REQ-015 — Detecting source loss

**Risk:** broken audit sources blind detection and investigation while dashboards stay green.

**Statement:** For all sources marked critical, the system must expose freshness/heartbeats, lag, and error visibility. When a source drops or coverage degrades past approved thresholds, health transitions to Unhealthy/Unknown, alerts route to owners, and the state is recorded.

**Acceptance tests:**
1. Stop test agent/collector as planned; verify alert and routing.
2. Feed a hypothetical bad schema event to parser; verify quarantine/error metrics.
3. Build controlled backlog; measure lag/drops.
4. Restore source; verify catch-up/dedup per policy.
5. Dashboard does not report "0 security incidents" as a trustworthy conclusion while sources are missing.

### 23.4. LOG-REQ-017 — Protecting audit history from edits/deletes

**Risk:** attackers or privileged users erasing trails.

**Statement:** Producer identities may only emit events; they hold no rights to modify/delete events durably stored in the protected audit store. Retention/deletion administration requires approval and policy-compliant auditing/monitoring.

**Acceptance tests:**
- Producer accounts attempting deletes/overwrites are denied.
- Non-admin readers cannot modify retention policies.
- Approved admin changes emit audit events with actor/time/scope.
- Integrity/immutability verification per storage design.
- Recovery from copies/backups per requirements if primary is lost.
- Distinguish durably stored records from unprotected buffered records.

## 24. Building a logging responsibility matrix

### 24.1. Why clear ownership matters

If events miss SIEM, the fault could lie in API emission, broken agents, parser errors, storage quotas, bad detection rules, or analyst permissions. Each step belongs to a different team; without owners, fixes stall in finger-pointing.

| Component / decision | Illustrative accountable role | Responsible roles |
|---|---|---|
| Risk and critical event scope | Security/Data Risk Owner | Product, AppSec, SOC |
| Event semantics/schema | Application/Domain Owner | Backend, Security Engineering |
| Source instrumentation | Engineering Tech Lead | Developers |
| Audit delivery/reliability | Platform/Observability Owner | SRE, Messaging Team |
| Collector/storage protection | Log Platform Owner | Cloud/Platform/SecOps |
| Detection content/rules | SOC/Detection Lead | Security Analysts/Detection Engineers |
| Reader/access governance | Security Data Owner | IAM/Platform |
| Data minimization/retention | Data Owner + Privacy/Legal per authority | Security, Engineering |
| Evidence collection/assessment | Security Assurance Lead | Control owners, independent reviewers |
| Incident triage/response | Incident Commander/IR Lead | SOC, Service Owner, Legal/Privacy as needed |
| Residual risk acceptance | Authorized Risk Owner | Consult Security, Legal, Product |

Actual organizations may assign roles differently. The essential point is naming **who is ultimately accountable and who executes**, not just a mailing list of notified teams.

### 24.2. Separation of duties

For critical logs, consider:
- Developers cannot unilaterally delete evidence proving their own service's behavior without review.
- Log admins cannot self-approve all their own retention/rule changes.
- Analysts view logs under least privilege.
- Risk owners decide exceptions rather than altering test results.
- Audited individuals are not the sole parties able to edit/delete audit trails.

Practical separation depends on team size, impact, and operations; small groups can compensate with approvals, audits, and periodic independent reviews.

## 25. Java/Spring: designing structured security audit events

### 25.1. Separating audit events from diagnostic loggers

**Anti-pattern:**

~~~java
log.info("User " + request.userId()
        + " exported grades: " + report.toString());
~~~

This trusts client-asserted user IDs and dumps raw reports holding learner data. Scattering `info` calls everywhere also breaks consistent event semantics.

**Suggested design:** route typed-field events into a dedicated audit interface permitting only approved fields.

~~~java
public enum AuditOutcome {
    SUCCEEDED,
    DENIED,
    FAILED,
    PENDING,
    CANCELLED
}

public record SecurityAuditEvent(
        String eventId,
        String eventType,
        int schemaVersion,
        java.time.Instant eventTime,
        String service,
        String environment,
        String actorId,
        String actorType,
        String action,
        String resourceType,
        String resourceId,
        String tenantId,
        AuditOutcome outcome,
        String reasonCode,
        String requestId,
        String jobId
) {}

public interface SecurityAuditSink {
    void record(SecurityAuditEvent event);
}
~~~

This is an **illustrative contract**; real projects also need field validation, truncation/bounds, authenticated sources, delivery semantics, secret redaction, versioning, and null/optional policies. Java's `record` keyword does not itself persist durably or enforce integrity.

### 25.2. Do not trust principals declared in request bodies

Conceptual service method example:

~~~java
public ExportReceipt requestExport(
        AuthenticatedPrincipal actor,
        long classId) {

    ClassEntity courseClass = classRepository.findById(classId)
            .orElseThrow(NotFoundException::new);

    boolean permitted = classPolicy.canExport(actor, courseClass);

    if (!permitted) {
        audit.record(auditFactory.exportDenied(
                actor, courseClass, "CLASS_SCOPE_DENIED"));
        throw new AccessDeniedException("Export not permitted");
    }

    // Production requires proper transaction/outbox to keep
    // job records and audit events consistent.
    ExportJob job = exportJobService.create(
            actor.subjectId(), courseClass.tenantId(),
            courseClass.id());

    audit.record(auditFactory.exportRequested(
            actor, courseClass, job.id()));

    return new ExportReceipt(job.id());
}
~~~

**Atomicity warning:** placing `audit.record` after `create` leaves a crash window where the job exists without an audit event. When requirements mandate durable auditing coupled to business writes, use a **transactional outbox, persisted audit intent, or equivalent**; never copy this pattern straight to production as a complete reliability solution.

### 25.3. Audit events differ from error notification logs

A diagnostic log on a database timeout might log a safely handled stack trace and request ID. A `data.report_export.failed` audit event should record **job ID, actor/resource scope, failure category, outcome, and timestamp**. Both can link via correlation without dumping full exceptions or request bodies into audit events.

### 25.4. Structured logging with SLF4J/Logback

When using general loggers for diagnostic/security-supporting logs:

~~~java
// Structured key/value fields (exact API varies by logging stack version).
log.atInfo()
   .addKeyValue("event_type", "authz.resource_access.denied")
   .addKeyValue("request_id", safeRequestId)
   .addKeyValue("resource_type", "grade_report")
   .addKeyValue("reason_code", "CLASS_SCOPE_DENIED")
   .log("Access denied");
~~~

This requires compatible logging API/backend versions and properly configured JSON appenders/encoders. **Logging key/value pairs alone does not prove trustworthy producer identity, field redaction, event durability, or collector schemas**.

### 25.5. Avoiding free-form exception text carrying sensitive data

~~~java
try {
    reportService.createReport(job);
} catch (KnownReportException ex) {
    audit.record(auditFactory.reportFailed(
            job, mapToSafeReasonCode(ex)));
    // Diagnostic log keeps request ID and controlled exception type.
    log.warn("Report generation failed for jobId={}",
             job.id());
    throw ex;
}
~~~

Explicitly design exception classification rather than assuming `ex.getMessage()` is safe, since many libraries embed raw SQL, headers, tokens, or PII inside exception messages.

## 26. Transactional outbox and audit consistency

### 26.1. The dual-write problem

A role-change operation:
1. Commits the role change to the business DB.
2. Sends an audit event over the network to a collector.

If the process crashes between steps, the role changed yet the audit event may vanish. Reversing the order emits "role granted" even if the DB rolls back. Without a shared transaction, **two separate operations do not guarantee strict consistency**.

### 26.2. Outbox pattern

One design:

~~~mermaid
flowchart LR
    U["Approved role change"] --> T["DB transaction"]
    T --> B[("Role state update")]
    T --> O[("Audit outbox record")]
    O --> P["Publisher retry + event ID"]
    P --> C["Collector / broker"]
    C --> S[("Protected audit storage")]
    P --> H["Lag/error monitoring"]
    C --> H
~~~

Inside the business DB transaction, write both **business changes and audit intent/outbox rows** atomically. An out-of-transaction publisher ships records with retries. Consumers deduplicate by event ID when needed. This improves consistency at the source yet still requires:
- Restricted DB/outbox permissions.
- Monitoring unpublished items, lag, retries, and recovery.
- Handling duplicate delivery.
- Rules when the outbox fills or DB is unavailable.
- Accurate mapping of event time, effective actor, and business outcome.
- Retention and privacy within the outbox.
- Reconciling source events against downstream stores.

### 26.3. Illustrative pseudocode

~~~java
@Transactional
public void grantCourseAdmin(
        AuthenticatedPrincipal actor,
        long targetUserId,
        long tenantId) {

    permissionPolicy.requireCanGrantAdmin(
            actor, targetUserId, tenantId);

    roleRepository.grantAdmin(targetUserId, tenantId);

    // Written in the same transaction as the role change.
    // Production needs unique event ID, schema validation,
    // actor context, and outbox processing.
    auditOutboxRepository.save(
            auditFactory.roleGranted(
                    actor, targetUserId, tenantId));
}
~~~

`@Transactional` is effective only when both business writes and outbox writes share the configured transaction manager/database. If the role service makes a remote API call, this annotation **does not create a distributed transaction**; design appropriate orchestration, idempotency, and compensation/confirmation.

### 26.4. Retests when outboxes misbehave

- Business writes and outbox writes commit or roll back together within design scope.
- Publisher crashes/restarts do not lose committed outbox records.
- Retries may create network duplicates without corrupting audit semantics.
- Workers quarantine malformed records rather than silently dropping them.
- Lag/backlog metrics and alerts fire.
- Source event IDs reconcile with protected audit storage.
- Privileged users lack uncontrolled rights to edit/delete outbox rows.
- When the outbox is full, high-impact actions obey approved failure modes.

## 27. Security events for HTTP requests and authorization

### 27.1. Do not log every request body in filters

An HTTP logging filter can aid debugging, yet capturing `Authorization`, cookies, request bodies, or uploaded files increases leak risk. Designs should:

- Log route templates like `/classes/{id}/grades` where suitable, not raw URLs with query tokens.
- Record authenticated actors from server security context, not raw headers.
- Log resource IDs only when needed and per data classification.
- Record outcomes per security decisions; distinguish HTTP status from business state.
- Avoid reading/copying bodies solely for logging when large or secret-bearing.
- Restrict loggers inside third-party HTTP clients and proxies.
- Emit audit events at policy/business control points for security-impacting actions.

### 27.2. 401 vs. 403 and business denials

- **401** usually reflects unauthenticated/invalid credential paths; no verified actor may exist.
- **403** usually reflects authenticated (or policy) denials; attach principal when verified.
- **404** may conceal object existence externally while still needing internal audit events with safe resource refs.
- **5xx** signals errors/availability; not always authorization failures.
- **202** means accepted async work, not completed jobs.
- One HTTP status does not capture all side effects; audits must follow logical outcomes.

### 27.3. Avoid turning logs into an asset-existence disclosure channel

Unauthorized users might probe object IDs. Apps may return consistent 404s externally to hide existence while internal audit events protect data for authorized investigators. Never let log search/export for tenant A leak tenant B resource IDs against policy.

## 28. Async jobs and end-to-end correlation

### 28.1. Request → queue → worker → storage → download

A gradebook export flow might cover:

| Step | Event | Correlation |
|---|---|---|
| Request received | `data.report_export.requested` | request ID, actor, class/tenant |
| Authorization denied | `data.report_export.denied` | request ID, reason code |
| Job accepted | `data.report_export.queued` | job ID, request ID, principal ref |
| Worker starts | `data.report_export.processing` | job ID, worker identity |
| Job finished | `data.report_export.completed` | job ID, output object ref, result metadata |
| Job failed | `data.report_export.failed` | job ID, safe error reason |
| Download authorized | `data.report_download.allowed` | actor, object ref, decision |
| Download denied | `data.report_download.denied` | actor, object ref, reason |
| File retired | `data.report_export.retired` | object ref, retention/job ID |

Not every system needs these exact event names. What matters is an **audit trail sufficient to conclude business/security outcomes** without logging raw reports.

### 28.2. Distinguishing trace context from authority

Trace IDs/request IDs assist correlation; they are **not proof of authorization**. Client-supplied trace-ID HTTP headers must never be trusted as actor IDs or scopes. When propagating across queues, sanitize and bound lengths, deriving actor/action event metadata from controlled sources.

### 28.3. Retention and cardinality

Unique job IDs aid traceability, yet dumping arbitrary user IDs/object IDs into high-cardinality metric labels causes cost/DoS spikes and data leaks via metric dashboards. Keep IDs inside restricted policy-governed logs; aggregate metrics along approved dimensions.

## 29. Detection coverage across logins, exports, and IAM

### 29.1. Do not test rule logic alone

To prove a "repeated auth failures" detection:
1. IdP/APIs actually emit the right events.
2. Collectors ingest and normalize completely.
3. SIEM indices and rules query the exact event types.
4. Rule windows/thresholds follow approved time semantics.
5. Alerts route to owners with an incident workflow.
6. Analysts get sufficient context without secret exposure.
7. Feedback/false-positive tuning has an accountable owner.
8. Monitoring alerts if any step drops or is disabled.

A unit test feeding mock data directly into a rule proves only **rule logic**, not end-to-end detection.

### 29.2. Minimum verification paths

| Threat scenario | Synthetic test | Evidence |
|---|---|---|
| Credential stuffing | Controlled sequence of login failures | Event ingestion, rule, alert, routing |
| Out-of-process privilege grant | Role grant lacking approval reference | IAM/change events and detection |
| Anomalous bulk export | Multiple export requests by tenant/actor | Job audits + threshold/alerts |
| Auditing disabled | Attempt toggling audit settings in test | Change events + missing-source signals |
| Out-of-role secret access | Unprivileged access test | Deny events, IAM/secret store logs |
| Cross-tenant enumeration | Actor probes out-of-scope IDs | Denied authz event aggregation |
| Pipeline schema drift | Producer emits altered test event schema | Parser errors, quarantine, owner alert |

### 29.3. Context-aware detection tuning

Thresholds must factor in:
- User/tenant/client counts and workload patterns.
- NATs/shared IPs/mobile networks.
- Automated tests, retries, and expected admin jobs.
- Clock skew and event arrival lag.
- Peak hours and seasonality.
- Privacy/access constraints.
- Analyst triage capacity.

Do not auto-lock thousands of learners because many logins fail behind one shared campus IP; detections need risk-based responses and false-positive checks.

## 30. Logging requirement test matrix

These tests serve as a **risk-selectable test catalog**, not a rigid checklist to copy blindly onto every system. Bind tests to releases/configs/source identities, expected event schemas, ingest paths, and queries.

| Test ID | Requirement/risk | Scenario | Expected result |
|---|---|---|---|
| **LOG-T01** | LOGIN / auth failures | Login with invalid credentials | Failed event with safe reason, no passwords/tokens |
| **LOG-T02** | Session/auth lifecycle | Policy-compliant session/token revocation | Event with subject, action, outcome, time |
| **LOG-T03** | MFA | Create/delete or reset MFA with valid role | Event with actor/subject and policy/change ref |
| **LOG-T04** | Access control | User A reads tenant B object | Denied and logged; no body/cache/file leaks |
| **LOG-T05** | Privileged changes | Admin grants/revokes role | Event with old/new scope, actor, target, outcome |
| **LOG-T06** | Admin without privilege | Regular user attempts role edit | Denied, audited, no role mutation |
| **LOG-T07** | Export lifecycle | Request→queue→worker→download | Events correlate via trusted IDs |
| **LOG-T08** | Worker failure | Job fails/retries | Accurate outcome event, safe reason, no bad double-counting |
| **LOG-T09** | Duplicate/replay | Queue redelivers job event | Event ID/dedup and side-effect policy enforced |
| **LOG-T10** | Sensitive data | Synthetic token in Authorization/headers | Absent across in-scope app/agent/SIEM/traces |
| **LOG-T11** | Log injection | Username with newlines/control chars | No forged events or broken JSON parsers |
| **LOG-T12** | Actor authenticity | Client spoofs X-User-Id/X-Role | Events do not claim spoofed identity as verified |
| **LOG-T13** | Timestamps | Clock skew and delayed event arrival | Event/ingest times distinguished, drift observed |
| **LOG-T14** | Schema evolution | Producer sends new/missing required field | Parser handles version or quarantines/alerts |
| **LOG-T15** | Collector outage | Disconnect collector in test | Retries/buffer or fail mode, health alert fires |
| **LOG-T16** | Storage outage | Collector fails to store | Error/backlog/drop signal, no false greens |
| **LOG-T17** | High-impact audit | Audit sink unavailable during role grant | Operation follows fail-closed/outbox policy |
| **LOG-T18** | Outbox atomicity | DB transaction rolls back | No business change lacking audit intent against semantics |
| **LOG-T19** | Outbox recovery | Crash post-commit pre-publish | Durable record retried, traceable, no silent loss |
| **LOG-T20** | Retention | Time-bound logs reach expiry | Archived/deleted/held per policy and event class |
| **LOG-T21** | Log access | User without log-reader role | Read/query/export denied |
| **LOG-T22** | Tenant isolation | Tenant A analyst queries tenant B logs | No out-of-scope events returned |
| **LOG-T23** | Producer permissions | App identity attempts editing/deleting audit history | Denied and evidenced |
| **LOG-T24** | Log admin governance | Modify alert/retention policy | Approval/audit and effective config diff recorded |
| **LOG-T25** | Integrity | Modify a test audit artifact | Verification detects modification per design |
| **LOG-T26** | Detection | Synthetic brute-force/privilege anomaly | Rule fires accurate alert routed to owner |
| **LOG-T27** | Detection gap | Disable rule or drop test source | Health/change alert fires; never marked Pass |
| **LOG-T28** | Cloud coverage | In-scope account/region IAM action | Provider log ingested/queryable |
| **LOG-T29** | Kubernetes coverage | Restart pod or change replicas | Event/agent coverage and gaps clear |
| **LOG-T30** | Vendor events | Feed drops or schema changes | Health/parser errors, escalation |
| **LOG-T31** | Log access audit | Analyst exports large log set | Actor, scope, purpose/change ref logged per policy |
| **LOG-T32** | Privacy minimization | Query/body contains PII canary | Raw PII excluded from in-scope sinks |
| **LOG-T33** | Post-remediation audit | Logging regression fix deployed | Runtime events match build/config; finding retested |
| **LOG-T34** | Evidence chain | Export forensic logs | Provenance, filters, time, custody, digest per policy |
| **LOG-T35** | False-green monitor | Pipeline cut while dashboard shows 0 incidents | Dashboard shows unavailable/incomplete |
| **LOG-T36** | Performance/abuse | High load emits event bursts | Bounded resources, risk-tier preservation, drop metrics |
| **LOG-T37** | Async authorization | User revoked before worker exports | Audit reflects policy decision and job outcome |
| **LOG-T38** | Sensitive admin op | Break-glass access | Event captures actor, reason, scope, time, and review ref |
| **LOG-T39** | Client context | Forged request ID/oversized header | Correlation does not break schema or alter actor |
| **LOG-T40** | Decommission | Service retired and audit source removed | Inventory/collector/rules updated without bogus missing-source alerts |

### 30.1. Testing event generation and delivery independently

For instance, `LOG-T04` splits into:
1. API denies out-of-scope actor properly.
2. Audit event is created at the exact point.
3. Event matches schema without leaking data.
4. Event traverses pipeline and persists durably per requirement.
5. Authorized reviewers can query by ID/time within retention.
6. Detector reacts if patterns qualify.
7. Source health/reconciliation confirms no missing events.

Never assume steps 3–7 pass just because step 1 returned HTTP 403.

### 30.2. Expected/actual, evidence, and reviewers

Each test should record:
- **Trigger:** actor, action, resource, test fixture, and preconditions.
- **Expected security decision:** allow/deny/failed per control.
- **Expected event:** event type, fields, time semantics, sensitive-field exclusions.
- **Expected delivery:** durable source point, collector/storage, lag/SLO where applicable.
- **Expected negative behavior:** no extra bogus events or leaked secrets.
- **Actual:** safely handled event payload, search results, side effects, health signals.
- **Build/config/time:** commit/digest, environment, policy/schema versions.
- **Owner/reviewer/status:** pass/fail/evidence gap and linked findings.

## 31. Illustrative YAML evidence catalog

The template below is an **educational dossier with placeholders**, not evidence that a production system passes.

~~~yaml
evidence_id: EVD-LOG-LEARNING-EXPORT-001
claim_id: CLAIM-LOG-EXPORT-ASSURANCE
control_ids:
  - LOG-REQ-004
  - LOG-REQ-005
  - LOG-REQ-010
  - LOG-REQ-014
  - LOG-REQ-015
scope:
  service: "learning-api"
  environment: "production-equivalent-test"
  routes:
    - "/api/v1/classes/{classId}/export"
  components:
    - "learning-api"
    - "export-queue"
    - "report-worker"
    - "security-audit-collector"
  tenants:
    - "synthetic-tenant-a"
    - "synthetic-tenant-b"
  exclusions:
    - "Legacy batch export awaiting separate review"
event_contract:
  schema_version: 1
  event_types:
    - "data.report_export.requested"
    - "data.report_export.denied"
    - "data.report_export.completed"
    - "data.report_export.failed"
  required_fields:
    - "event_id"
    - "event_time"
    - "service"
    - "actor_id"
    - "action"
    - "resource_id"
    - "tenant_id"
    - "outcome"
    - "request_id"
  forbidden_fields:
    - "password"
    - "raw_access_token"
    - "grade_report_content"
    - "signed_url_secret"
source:
  commit: "Populate actual source revision"
  build_digest: "Populate actual artifact digest"
  logging_schema: "Populate actual schema version"
  collector_config: "Populate version and approved destination"
tests:
  - id: "LOG-T07"
    expected: "Export lifecycle events correlate by request/job ID"
    actual: "Pending actual test"
  - id: "LOG-T10"
    expected: "Synthetic token is absent from app and centralized sinks"
    actual: "Pending actual test"
  - id: "LOG-T15"
    expected: "Collector outage detected with approved failure behavior"
    actual: "Pending actual test"
assurance:
  status: "INSUFFICIENT_EVIDENCE"
  reviewer: "Assigned assessor"
  period: "Populate actual assessment period"
  limitations:
    - "No assertion about legacy batch worker until tested"
review_triggers:
  - "New event schema or collector"
  - "Change in authorization/export workflow"
  - "IAM, retention or log routing change"
  - "Security incident or missing source event"
~~~

Never put raw logs containing sensitive data into evidence files without protection boundaries. Link to access-controlled evidence stores and use synthetic identifiers in examples.

## 32. Case study: audit trail for learner data exports

### 32.1. System and objectives

A learning platform includes:
- Learner and instructor browsers/mobiles.
- Java Learning API.
- Gateway verifying authentication and certain request properties.
- PostgreSQL managing assignments and grades.
- Queue and report worker.
- Private object storage for report files.
- Email notification/analytics vendors.
- Cloud IAM, centralized log platform, and security detection.

Business requirement: instructors may export grades only for assigned classes. Logging security objectives:
- Answer **who requested, who was permitted, who was denied**.
- Track **job creation, worker execution, and file downloads**.
- Detect **cross-tenant enumeration, anomalous exports, privileged policy changes**.
- Prove collectors run, events maintain integrity, and log access is controlled.
- Avoid exposing raw grades, credentials, or signed URLs in logs.

### 32.2. DFD and log boundaries

~~~mermaid
flowchart LR
    U["Teacher Browser"] -->|"Request + token"| G["Gateway"]
    G --> A["Java API"]
    A --> D[("Grades DB")]
    A --> Q[["Export Queue"]]
    Q --> W["Report Worker"]
    W --> S[("Private Object Storage")]
    A -->|"Approved metadata"| V["Vendor Notification"]
    A -->|"Audit events"| C["Collector"]
    W -->|"Audit events"| C
    G -->|"Access/security events"| C
    I["Cloud IAM / Policy Changes"] --> C
    C --> P[("Protected Log Store")]
    P --> R["SIEM / Detection"]
    R --> O["SOC + IR"]
    P --> E["Assurance Reviewer"]
~~~

A logging architecture diagram does not prove all app/worker instances actually emit events; runtime inventories and delivery tests are needed.

### 32.3. Risk scenarios

| Risk | Required logging requirement | Related controls |
|---|---|---|
| Instructor queries another class | Denied event with verified actor, class/tenant, outcome | Object-level authorization |
| Worker replays job | Job accepted/rejected/completed and idempotency ref | Queue producer validation |
| Worker uses stale authority | Job decision, policy version, timestamp | Recheck/delegated authorization |
| Unauthorized file download | Download allow/deny events with object ref | Storage authorization and signed URL scope |
| Admin changes roles to cover tracks | Privileged role/policy change audits | IAM, separation of duties |
| Logs hold grades/tokens | Event allowlists, secret canary tests | Safe logging, privacy protection |
| Collector drops events | Heartbeats, lag, reconciliation | Buffers/outboxes, monitoring |
| Tenant log reads leaked | Reader ACLs, tenant-scoped query tests | Log platform isolation |

### 32.4. Desired audit flow

1. API verifies principal, tenant, and instructor–class relationship.
2. If denied, emit `data.report_export.denied` with safe reason code; create no job/file.
3. If permitted, create job record and durable audit intent per consistency model.
4. Queue accepts scoped job reference from an authorized producer identity.
5. Worker verifies schema, identity/scope, and authorization state per policy, logging outcome.
6. Worker writes file with private storage key; audit logs file reference, never contents.
7. When user downloads, endpoint/storage checks permissions/signed URL policy and audits allow/deny per approved scope.
8. Collector receives, validates schema, stores securely, and emits monitoring signals.
9. SIEM detects suspicious patterns per rules.
10. Reviewers reconcile sources/jobs/files/privileged changes against log store events, documenting exceptions/gaps.

### 32.5. Collected evidence table

| Step | Evidence | What it proves / limits |
|---|---|---|
| Authentication | Token validation/config, synthetic requests | Actor verified within test scope |
| Authorization | Teacher/class relation, allow/deny tests | Policy decides accurately |
| Audit emission | Structured event schema/output | Events created at source |
| Durable intent | DB+outbox transaction tests | Business write and audit intent consistency in scope |
| Queue/worker | Job ID and outcome event correlation | Async lifecycle traceability |
| Log ingest | Collector queries by event ID | Events reach protected store in tests |
| Privacy | Synthetic PII/secret canary tests | Forbidden fields absent across tested sinks |
| Access control | Unauthorized log reader tests | Effective log store permissions |
| Availability | Collector outage/drift alert tests | Outages detected on audit pipeline |
| Detection | Synthetic cross-tenant denial bursts | Detection rules and alert workflows tested |
| Operating | Multi-period/release event reconciliation | Controls operate over assessed timeframe |

### 32.6. Failure case

Suppose an API properly denied cross-tenant access, yet the collector failed to receive `authz.resource_access.denied` for several hours. Conclusion:
- **Authorization prevention:** may pass for tested requests.
- **Logging coverage/delivery:** unconfirmed; may be a control failure or evidence gap depending on facts.
- **Detection:** cannot be declared passing merely because SIEM emitted no alerts.
- **Incident response:** must inspect source emission, buffers, parsers, storage, and triage missing events.
- **Risk:** losing visibility into probing attempts lowers investigative/assurance confidence.

Separating **preventive controls** from **detective/audit controls** avoids equating "no data leaked" with "sufficient operational evidence".

### 32.7. Bounded assurance conclusion

> **Claim:** Within the identified scope of Java Learning API, export queue, report worker, and log pipeline for the specified release/assessment period, export and denied authorization events are generated with approved schema/identity correlation, shipped to the protected log store, and queryable by authorized roles. Negative and failure-mode tests confirmed event controls across selected cases.
>
> **Limitations:** Legacy batch exports and vendor audit feeds lack sufficient evidence to conclude and are excluded from the current claim.
>
> **Actions:** Complete inventory, address tests/gaps, evaluate corresponding release runtime, and reassess after logging pipeline or access policy changes.

Without real test results, this is a **writing template**, not confirmation that a production system complies.

## 33. Findings: missing, inaccurate, and excessive logs

### 33.1. Status classification

| Status | Meaning | Example |
|---|---|---|
| **Pass/Supported** | Evidence proves requirement met within scope/period | Export denied event queryable with right actor/scope |
| **Fail/Unsupported** | Deviation from acceptance criteria | Grant admin API succeeds yet lacks durable audit record |
| **Insufficient evidence** | Insufficient sources/coverage/time to conclude | Vendor audit feed untested |
| **Not applicable** | Justified non-applicability | A service lacking any export feature |
| **Exception/risk acceptance** | Deviation governed within authority with conditions | Legacy audit pipeline has improvement plan and compensating controls |

A `status=Pass` must state **what passed**: event generation, delivery, retention, integrity, detection, or end-to-end. Missing evidence does not prove Fail, yet cannot be counted as Pass.

### 33.2. Finding: secret inside request logs

**Observation:** HTTP client debug logger writes raw Authorization headers into the centralized log store.

**Evidence:** synthetic token canary appears in logs, source code/config, deployment version, sink, access roles, and retention settings.

**Impact:** actors with log read access can harvest tokens/credentials depending on type and status; blast radius depends on token validity, access history, and other controls.

**Containment:** restrict log access, disable unsafe logging, assess active tokens, and rotate/revoke affected credentials as needed; preserve incident evidence.

**Remediation:** source-side field allowlists/redaction, remove raw header logging in HTTP stack, safe exception handling, log access reviews, inspect archived/exported copies per policy.

**Retest:** send synthetic canaries through logins, API errors, vendor calls, and traces; inspect source/collector/SIEM/error trackers; verify deployed config/build and verify audit remains usable.

**Uncertainty:** no abnormal access logs **does not prove** tokens were never read if reader auditing lacks coverage.

### 33.3. Finding: alert rule loses source

**Observation:** Collector stopped ingesting audit events from a Java worker after a rolling deployment, yet the dashboard showed "0 suspicious exports".

**Root-cause hypotheses:** missing agent, pod selector mismatch, schema version incompatibility, queue backlog, expired collector credentials, or filters dropping events.

**Required remediation:** restore source, monitor parser errors and source heartbeats, replay buffered events if any, add synthetic event checks, fix dashboard to display Unknown/Unhealthy when sources drop.

**Retest:** verify source→collector→storage→query→detection and alert thresholds across both test and control intervals.

### 33.4. Finding: privileged log deletion

**Observation:** Application service account holds rights to delete logging storage or alter retention despite needing only event emission.

**Risk:** compromised workloads or malicious insiders can erase trails and degrade integrity.

**Remediation:** separate ingest identity from delete/admin; review effective roles, protected retention, and logging of admin edits; consider independent copies when impact is high.

**Retest:** producer account cannot delete/overwrite; retention changes require approval/auditing; integrity verification matches scope.

## 34. Root-cause remediation and retesting

### 34.1. Do not stop at adding one log line

A finding "no event when export fails" might be patched with `logger.warn`, yet the root cause could be **an event taxonomy lacking FAILED state** or logging called in the controller instead of workflow state transitions. Root fixes may include:

1. Define event schema and ownership.
2. Move audit emission to exact decision/state transition points.
3. Ensure DB/queue consistency where needed.
4. Cover exception/retry/cancel paths.
5. Add integration tests and event contract tests.
6. Verify pipeline/collector alert rules.
7. Bind release/build mappings and runtime verification.
8. Reconcile gaps over the affected period.
9. Review analogous event categories.
10. Add change triggers/monitoring to prevent recurrence.

### 34.2. Closure criteria

Findings should close only when:
- Approved fixes/compensating controls exist.
- Risk-aligned positive/negative/failure-mode tests pass.
- Events reach protected destinations per policy.
- Production/deployed artifacts are verified or runtime-evidence limitations are explicit.
- No new sensitive field exposure is introduced by the fix.
- Monitoring/alerts/routing are updated and tested.
- Residual risk/remaining gaps are reported to owners.
- Reviewers confirm sufficient evidence.

A merged PR or a screenshot showing a log line does not prove operational control effectiveness over a period.

### 34.3. Risk acceptance

Risk owners may accept certain **internal residual risks** within authority, provided decisions include scope, impact, time limit, compensating controls, review triggers, and mandatory obligations. Never use exceptions to turn Failed tests into Pass or waive legal/contractual obligations.

## 35. Continuous logging assurance in SDLC and operations

### 35.1. Logging requirements have their own lifecycle

Logging is not a one-time config. As apps change identities, APIs, schemas, routing, workloads, or data classifications, requirements and coverage can invalidate.

Illustrative lifecycle:

~~~mermaid
flowchart TD
    R["Risk / security objective"] --> Q["Logging requirement + acceptance criteria"]
    Q --> D["Event design + taxonomy + owner"]
    D --> I["Code/instrumentation + pipeline"]
    I --> T["Contract + negative + failure-mode tests"]
    T --> E["Evidence collection + assurance"]
    E --> F{"Gap / Finding?"}
    F -->|"Yes"| M["Remediation + retest"]
    M --> T
    F -->|"No"| O["Monitor coverage, access, retention, detection"]
    O --> C{"System / risk change?"}
    C -->|"Yes"| R
    C -->|"No"| O
~~~

**Continuous assurance** does not require running every test constantly. Combine event-driven reviews, release gates, scheduled integrity checks, source heartbeats, and periodic independent assessments.

### 35.2. Reassessment triggers

- Adding APIs, admin actions, bulk exports, workers, or sensitive workflows.
- Changing authentication providers, token/session lifecycles, role/tenant models.
- Changing event taxonomies, schema versions, or logging libraries.
- Changing proxies/gateways, collectors, parsers, SIEM, or alert routing.
- Editing IAM/log-reader/retention/immutability settings.
- Changing cloud accounts, regions, Kubernetes namespaces, or container runtimes.
- Enabling debug logging, feature flags, or increasing log verbosity.
- Adding vendors or routing logs to new stores/recipients.
- Changing data classification, privacy policies, retention, or incident holds.
- New threat scenarios, incidents, audit findings, or log volume spikes.
- Security source going silent, rising data latency, or failed reconciliations.
- Rotating keys/certificates/secrets affecting loggers/transport.

### 35.3. Checklist by SDLC phase

| Phase | Tasks | Evidence |
|---|---|---|
| **Discovery** | Assets, risk scenarios, required event classes, and data classification | Scope/risk/event inventory |
| **Architecture** | Trust boundaries, log pipeline, failure modes, access/retention design | DFD, design decisions, responsibility map |
| **Implementation** | Typed audit events, safe fields, correlation, source authentication | Code reviews, schema contracts |
| **CI** | Unit/integration logging tests, synthetic secret checks | Test artifacts linked to commit/build |
| **Release** | Verify configs, destinations, collectors/rules, deployment mappings | Release and config evidence |
| **Operations** | Monitor source health, lag, retention, access, alert routing | Dashboards, review history, alert tests |
| **Incident** | Preserve evidence, investigate gaps, contain log leaks/tampering | Incident records and custody |
| **Periodic review** | Validate coverage, integrity, retention, rights, and findings | Assurance report |
| **Decommission** | Revoke producer access, update collectors/rules, archive/retire logs | Exit and inventory evidence |

### 35.4. Change management for log schemas

Renaming `actorId` to `principal` can break alerts and audit searches even while the app emits valid JSON. Change requirements:
1. Inventory consumers and detection rules.
2. Maintain backward compatibility or migration.
3. Test schema parsing and queries.
4. Verify critical events on canary.
5. Monitor parser errors and coverage post-rollout.
6. Record scope/version, rollback, and retirement dates.

### 35.5. When attackers could disable logging

Logging can be disabled via config edits, chmod/ACLs, IAM edits, sidecar removal, or disk exhaustion. Implement:
- Restricted permissions for changing source/collector configs.
- Auditing every edit to audit settings.
- Independent sources or external forwarding when risk is high.
- Heartbeat/freshness monitoring catching missing sources.
- Segmentation so one compromised workload cannot alter the whole logging store.
- Incident runbooks and supplementary forensic evidence from other sources.

Do not trust a repository config file saying `audit.enabled=true` alone; prove effective runtime and health.

## 36. Metrics and dashboards for logging requirements

### 36.1. Useful measurements

| Metric | Meaning | Misinterpretation to avoid |
|---|---|---|
| **% critical actions with audit requirements** | Design coverage | Omitting actions from inventory inflates % |
| **% required event classes instrumented/tested** | Implementation coverage | Having a logger in code is insufficient |
| **% healthy source agents/streams** | Active source visibility | One heartbeat does not prove complete events |
| **Event delivery success / drop rate** | Reliability | Unmeasured drops make 0 untrustworthy |
| **P95/P99 ingest/query lag** | Search/response timeliness | Ingest differs from alert/detection time |
| **Parser/quarantine error rate** | Contract/schema health | Low errors may mean no events arriving |
| **Critical event reconciliation gaps** | Completeness | Must use IDs, not just counts |
| **Policy/admin changes lacking audits** | Control failures | Needs independent business/IAM source to compare |
| **% privileged log readers reviewed** | Access governance | Reviewing lists does not ensure effective rights |
| **Unauthorized log read attempts** | Access detection | Zero attempts does not prove narrow permissions |
| **% log retention/hold classes verified** | Lifecycle effectiveness | Config retention differs from actual archives/backups |
| **Synthetic secret canaries found in logs** | Data leakage signal | Zero findings may reflect weak coverage |
| **% critical detections tested end-to-end** | Alert/control operation | Offline rule tests are insufficient |
| **MTTA/MTTR for alerts or logging outages** | Response capability | Fast is not necessarily accurate without triage |
| **Overdue evidence gaps** | Unresolved uncertainty | Never count gaps as passes |
| **% findings retested on deployed version** | Remediation quality | Closed tickets do not prove fixes |

### 36.2. Dashboards must display confidence

A good dashboard distinguishes:
- **Healthy and assessed:** active sources, scoped tests/evidence.
- **Unhealthy:** missing sources, lag, schema errors, storage outages.
- **Unknown/not assessed:** missing evidence or incomplete inventory.
- **Policy exception:** active deviation with valid risk decision.
- **Actual security events/incidents:** never mixed with sensor health.

If a source disconnects, display **unable to conclude** rather than reporting "no anomalous events".

### 36.3. Defining the denominator

A 95% coverage figure is meaningful only with a known **population**: total critical endpoints, deployment instances, cloud accounts/regions, queues, producer identities, and event types. Discovery and registry reconciliation must be part of assurance. Missing a source from the inventory produces misleadingly high compliance scores.

## 37. Common mistakes

**"More logs equal better security."** Excessive raw payloads expose PII/secrets, drive costs, and create noise. Quality and purpose outweigh volume.

**"A log line is a security requirement."** Code lines lack scope, schema, delivery, retention, tests, and owners.

**"HTTP 403 means auditing worked."** Response status proves neither event creation/delivery nor absence of side effects.

**"Role TEACHER logged in means all export events are valid."** Logging does not replace object/tenant authorization and business policies.

**"Failed login logs can record passwords for investigation."** No. Logging raw credentials creates severe leaks; use safe event metadata.

**"Using JSON eliminates log injection."** Structured formats help yet do not prove safe field values, source identities, and parsers.

**"Source IP is definitely the actor."** IPs may be proxies/NATs/shared networks; require verified identities, context, and trust boundaries.

**"Trace ID proves who acted."** Trace IDs assist correlation only, may be client-supplied, and need validation.

**"Hashed log records guarantee content is accurate."** Hashes support threat-model-scoped integrity; events could be wrong at creation.

**"No logs means no activity."** Collectors may fail, logging may be off, parsers may drop, or sampling/coverage may miss events.

**"Collector Success means events are immediately searchable."** Delivery/ack, indexing, querying, and alert processing are separate stages.

**"SIEM did not alert means no attack occurred."** Rules/sources may miss, or the attack pattern may be undefined.

**"Audit logs provide absolute non-repudiation."** Attribution depends on identity proofing, shared accounts, key custody, tamper resistance, and coverage.

**"Longer retention is always better."** Unbounded retention increases privacy/cost risks and may violate policy/law; set by purpose and obligations.

**"Every log must be immutable forever."** Immutability/retention must align with risk, data protection, and legal holds, never applied blindly.

**"App accounts need log admin rights to write easily."** Producers usually need ingest/write scope only, never history modification/deletion.

**"An audit setting screenshot proves production audits."** Verify effective runtime, sources, and events.

**"Changed log schema, yet security rules probably still work."** Consumers/parsers/detections can break; run contract tests and rollout checks.

**"Passing a SIEM rule unit test proves alert routing."** Run synthetic end-to-end tests across source, collector, rule, alert, and on-call.

**"At-least-once means no duplicates."** Retries can duplicate events; need IDs/dedup and explicit semantics.

**"`@Transactional` makes an external audit store commit atomically with the DB."** Annotations do not create distributed atomic transactions; design outboxes/consistency.

**"Authz denial logs must record the entire object."** Object ref/action/actor usually suffice; full payloads risk leaks.

**"Risk acceptance turns a failed logging control into Pass."** Acceptance replaces neither evidence nor obligations.

**"Logging is purely the SOC's job."** Product/Data, Developers, Platform, Security Engineering, Privacy, and risk owners all participate.

## 38. Practice exercises

### Exercise A — Writing security logging requirements

A Learning API handles login, password resets, grade exports, and role administration. Write **at least 8 requirements** using Trigger–Fields–Destination–Failure–Privacy–Test. Each needs an ID, threat/risk, owner, acceptance criteria, and evidence. Avoid "log all requests completely".

### Exercise B — Audit event schema

Design a JSON schema for `data.report_export.denied` with event ID, schema version, verified actor identity, resource/tenant, policy decision, event time, request ID, and safe reason code. Separate required/optional fields. List fields **never logged**. Write three test events: valid, unauthenticated missing actor, and spoofed `X-User-Id`.

### Exercise C — Loss and duplicates

A service emits audit events to a queue with at-least-once delivery; collector crashes and retries duplicate some events and leave minutes unsearchable. Design event IDs, buffers/retries, idempotent consumption, reconciliation, lag SLOs, and tests. State what can/cannot be concluded from "publisher success".

### Exercise D — Logging downtime during sensitive actions

The system grants admin rights successfully while the audit service is disconnected. Compare fail-closed, local durable outbox, and best-effort continuation; choose per risk, availability, recovery, and owner. Write tests verifying state consistency and incident alerts.

### Exercise E — Java safe logging

Existing Java code prints raw Authorization headers, request bodies, stack traces, and URLs containing signed tokens. Refactor to typed event contracts, safe reason codes, redaction, source-controlled actors, and log access policies. Design synthetic canary tests across app logs, collector, and SIEM.

### Exercise F — Authenticating actors in logs

A gateway forwards `X-User-Id` from the browser to the API. Backend uses that header as the audit actor. Analyze trust boundaries and how attackers spoof attribution. Propose principal derivation, gateway header stripping/overwriting, service identities, and negative tests.

### Exercise G — Log injection

A username contains CR/LF and text mimicking an audit entry. Text loggers concatenate usernames directly. Explain the risk, design structured logging/escaping/size bounds, and parser validation. Check whether a producer could forge `outcome=SUCCEEDED` against reality.

### Exercise H — Retention and privacy

Security wants to keep all request bodies for 5 years; Product/Data owners object due to learner data. Build a risk–purpose–event classification–retention matrix. Identify minimal investigative fields, private/restricted tiers, privacy/legal reviews, backup/hold handling, and retention policy evidence.

### Exercise I — Log store access control

A developer service account has both ingest and delete rights; a tenant A analyst can query tenant B records; admins edit retention unaudited. Write requirements and negative tests for producer/read/admin/tenant/retention roles, separation of duties, and break-glass.

### Exercise J — End-to-end detection

SOC has a rule "multiple denied accesses to other classes' grades" tested only with mock unit data. Design tests from API denial → event → collector → schema → SIEM rule → alert → on-call. Describe how to test lost sources, parser errors, and disabled rules.

### Exercise K — Cloud and vendor feeds

A learning platform uses managed IAM, object storage, and an email provider. Only app logs reach SIEM. Identify coverage gaps, risk-driven candidate audit feeds, shared responsibilities, vendor permissions/retention/tests, and reporting limitations.

### Exercise L — Security assurance report

A hypothetical assessment observes:
- 60 critical actions in inventory; 48 have event contracts.
- 44/60 have negative tests proving event emission.
- 2 services lost heartbeats post-deployment.
- One API logs access tokens on error paths.
- 100% endpoints use HTTPS, yet shipping during collector outages is untested.
- Cloud audits IAM role changes, yet events are not ingested into the central log store.
- SIEM dashboard shows "0 incidents" during the week a source dropped.
- Some records were deleted prior to retention policy for unknown reasons.

Classify **control failures, design/coverage gaps, evidence gaps, incident suspicions, and accepted exceptions**. Draft a scoped/timed claim, next steps for containment, investigation, remediation/retests, and residual risk decisions. Explain why "100% HTTPS" does not prove the audit pipeline passes.

### Exercise M — Tracing exports end-to-end

Create an event table from teacher request → authorize/deny → queue → worker → file storage → download. Distinguish actor, subject, executor, and job ID; explain preventing stale authorization and duplicates/replays; identify where logs must exclude raw grades or signed URL secrets.

### Exercise N — Evidence forensics

You receive a CSV export from SIEM lacking the query, timestamp, source list, or collector identity. State what cannot yet be concluded, procedures to re-collect evidence with provenance, integrity, custody, and redaction, and how to document missing-data uncertainty.

### Exercise O — Designing a 90-day program

Propose a logging requirement rollout roadmap for a small Java team:
1. First week: inventory critical actions, owners, and security objectives.
2. Prioritize auth, admin changes, grade exports, secrets/configs, and pipeline health.
3. Build schemas/versions, safe logging libraries, and acceptance tests.
4. Deploy centralized storage with policy-compliant access/retention.
5. Add end-to-end delivery/detection and synthetic missing-source tests.
6. Reconcile audit trails against business/privileged changes.
7. Open findings, fix, retest, and track time-bound exceptions.
8. Publish evidence catalogs and dashboards with scope/limitations.

Evaluation criteria: risk-based prioritization, testable requirements, clear owners, zero data leakage, monitoring quality, and honest assurance conclusions.

## 39. Logging requirement implementation checklist

This checklist evaluates **program completeness** and does not itself prove every control is effective.

- [ ] Defined security objectives, risk scenarios, assets, and scope.
- [ ] Distinguished diagnostic logs, security events, audit trails, traces, metrics, and alerts.
- [ ] Inventoried critical actions, services, APIs, workers, databases, cloud accounts, and vendors.
- [ ] Assigned owner, purpose, required/forbidden fields, and data classification per event class.
- [ ] Requirements include IDs, triggers, sources, schemas, destinations, outcomes, failure modes, and acceptance criteria.
- [ ] Schemas include event IDs, event types/versions, timestamps, sources, and actor/action/resource/outcome as needed.
- [ ] Actor identities come from verified sources, never trusting raw client headers.
- [ ] Event times and ingest times are separated; timezones/clock skew are managed.
- [ ] Request/job/trace IDs correlate without serving as proof of authorization.
- [ ] Audit events emit at exact decision/state-transition points, not just HTTP statuses.
- [ ] Denied, failed, retry, rollback, async, and cancelled paths are addressed.
- [ ] Never log passwords, OTPs, raw tokens, private keys, signed URL secrets, or out-of-policy raw PII.
- [ ] Structured logging, field bounds, and log-injection protections are tested.
- [ ] Event schema versioning and backward compatibility have plans/tests.
- [ ] App/agent/collector/storage/search/detection pipelines have identity/transport/integrity controls.
- [ ] Delivery semantics, durable points, retries, duplicate handling, and buffer limits are defined.
- [ ] High-impact audits have pre-decided, tested consistency/failure behavior.
- [ ] Missing collectors/sources, parser errors, storage lag/drops, and backlogs emit health/alert signals.
- [ ] Reader, producer, exporter, admin, and retention roles are separated by least privilege.
- [ ] Log access, privileged exports, and logging configuration changes are also audited.
- [ ] Producer accounts cannot unauthorizedly edit/delete protected audit records.
- [ ] Integrity/immutability/custody controls align with the threat model, not inferred from product names.
- [ ] Retention, archiving, deletion, backups, legal holds, and vendor copies have policies, owners, and evidence.
- [ ] Detection rules have event sources, tests, alert routing, runbooks, and failure monitoring.
- [ ] Synthetic/negative/failure-mode tests cover important logging requirements.
- [ ] Test results capture commit/build/config, environment, actor, resource, event ID, expected/actual.
- [ ] Evidence has provenance, freshness, completeness, reliability, and limitations.
- [ ] Design, implementation, and operating effectiveness are distinguished.
- [ ] Missing events/sources/scan failures show Unhealthy/Unknown, never bogus zero incidents.
- [ ] Findings have impact, owners, containment, root-cause remediation, retests, and reviewers.
- [ ] Exceptions/risk acceptances never convert failures into Pass or waive mandatory obligations.
- [ ] Reassessment triggers exist when identity/schemas/collectors/cloud/vendors/retention change.
- [ ] Leadership reports clearly state **what is proven, what is unproven, remaining risks, and required decisions**.

## 40. Key takeaways

- **Logging requirements are verifiable security requirements**, not just logger calls or SIEM selection.
- Start from **assets, risks, security objectives, trust boundaries, and meaningful events** instead of logging all requests unboundedly.
- Good events have **trusted sources and actors, actions, resources, outcomes, event times, schemas, correlation**, and purpose-driven data minimization.
- **Event generation, durable delivery, query availability, detection, and response are distinct stages**, each requiring evidence for claims.
- **Logging supports accountability/detection yet never replaces preventive controls** like authentication, authorization, least privilege, and tenant isolation.
- Never log raw passwords/tokens/private keys/unnecessary PII; the log store itself is an **asset requiring protection and privacy governance**.
- **Structured logging reduces log injection**, yet still requires protecting source identities, parsers, producer privileges, and tamper resistance.
- **At-least-once delivery can duplicate events**; reliability requires retries/buffers/dedup/reconciliation and policy-aligned failure behavior.
- Immutable storage, hashes, or signatures support only part of **integrity**, never proving events were accurate at source or free of omissions.
- When collectors or detection rules fail, **"no alerts" does not mean no anomalous activity**; coverage gaps must be detected.
- Retention, legal holds, log access, and third-party processing must follow **risk, purpose, policies, and applicable laws/contracts**.
- Logging assurance demands **Claim–Argument–Evidence**, linking requirements to code/configs, tests, deployed versions, operating evidence, findings, and limitations.
- **Control failures differ from evidence gaps**; exceptions/risk acceptance never turn Failed tests into Pass.
- Mature programs sustain the loop **risk → logging requirements → event contracts/controls → tests/evidence → assessment → remediation → continuous monitoring/reassessment** across development and operations.
