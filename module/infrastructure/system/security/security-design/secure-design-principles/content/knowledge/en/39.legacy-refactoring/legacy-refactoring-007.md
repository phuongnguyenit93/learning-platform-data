# Adding Audit and Observability

A legacy system can run reliably for years, yet when an incident happens, operations cannot answer crucial questions: **who changed a user's permissions**, **which request created a transaction**, **whose tenant data was read or exported**, **whether the operation actually committed**, **where in the processing chain a failure occurred**, and **how many actions were denied**. Merely adding a few log lines does not create trustworthy investigative capability. Conversely, bolting on a poorly designed synchronous audit system can slow down the legacy app, lose events when the collector fails, or inadvertently write sensitive data into logs.

**Adding audit and observability** during legacy refactoring means creating **security-action evidence with clear semantics** and **visibility into operational state** while preserving business behavior, trust boundaries, least privilege, and resilience. The approach requires a risk-controlled roadmap, not just swapping logging libraries.

This lesson belongs to the **Legacy refactoring** chapter in the **Security Design – Secure Design Principles** module. Its overarching goal is applying **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, **trust boundary identification**, **attack surface reduction**, and **pre-implementation architectural decision evaluation**.

> Auditing proves that a security-significant event was requested, denied, or actually occurred. Observability helps understand system-wide state, latency, errors, and trends. The two capabilities complement each other yet **do not replace each other**.

Running example: a legacy online learning platform consisting of a web monolith, relational database, several cron jobs, a newly added queue, and an email integration. The app has multiple tenants and roles. Currently it has only string logs, lacking actor IDs, request IDs, and any distinction between "clicked a button," "was authorized," and "committed." The team must add auditing and telemetry incrementally without modifying the entire system at once.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **audit events**, **application logs**, **metrics**, **traces**, and **security alerts** by purpose, reliability, and lifecycle.
2. Inventory business actions, assets, and trust boundaries requiring evidence.
3. Design an audit schema capturing actor, executor, tenant, action, resource, decision, outcome, policy version, and correlation.
4. Determine **semantically accurate audit emission points**, especially when requests fail, transactions roll back, or tasks run asynchronously.
5. Add minimally invasive instrumentation via middleware, adapters, commit boundaries, transactional outboxes, or appropriate reconciliation mechanisms.
6. Evaluate limitations of database triggers, CDC, log parsing, and dual-writes in legacy systems.
7. Protect telemetry against personal-data leaks, secrets, spoofing, tampering, deletion, and unauthorized access.
8. Design fail-safe behaviors when audit collectors, message brokers, or metrics backends are unavailable.
9. Build negative, end-to-end, fault-injection, and reconciliation tests to verify audit completeness.
10. Roll out incrementally with baselines, canaries, compatibility, rollbacks, and verifiable metrics.

## 2. Why Do Legacy Systems Lack Evidence?

Older systems typically evolve around immediate feature demands. Early on, a log line like "Updated user 42" might suffice for debugging. Once the product grows multi-tenant, adds background jobs, third-party integrations, and higher security requirements, that log line can no longer answer **who initiated it**, **what privilege was used**, **who owned the resource**, **whether the change committed**, or **whether unauthorized access occurred**.

Typical root causes:

- Authorization logic scattered across controllers, services, and stored procedures.
- Operators modifying data directly via scripts bypassing the UI.
- Sessions or user IDs stored in globals, hard to pass across workers.
- A single DB account shared across functions so DB audits see only one principal.
- Cron jobs mutating data without an immediate human initiator.
- Requests executing multiple transactions or calling providers after responding.
- Unstructured logs missing correlation IDs and containing raw request payloads.
- Collectors logging only while the app stays alive, losing data on crashes.
- No dedicated retention or query access controls for audits.
- Big-bang changes risking breaking obscure processing paths.

The issue is not merely a missing dashboard. **Observability blind spots** prevent designers from knowing whether controls actually operate properly or are being silently bypassed.

## 3. Distinguishing Audits, Logs, Metrics, Traces, and Alerts

| Type | Primary Question | Example | Limitations to Remember |
|---|---|---|---|
| **Audit event** | Who requested or executed what action; with what outcome? | User's admin role changed | Events can still be missing if producers fail to emit |
| **Application log** | Which code branch ran, what error happened? | DB timeout in Export Service | Logs do not prove transaction commit |
| **Metric** | What are rates, latencies, resource usage? | `authz.denied/min` count | Aggregated metrics do not identify all actors |
| **Trace** | Which services and spans did a request cross? | Web → API → Worker → Storage | Trace IDs are not proof of identity |
| **Security alert** | Which signal crossed an investigation threshold? | Spike in cross-tenant exports | Alerts do not replace access controls |
| **Health signal** | Are components and pipelines still running? | High queue consumer lag | Process alive does not prove complete auditing |
| **Reconciliation result** | Do authoritative sources match? | Export committed yet audit event missing | Requires a clear ground-truth source |

### 3.1. Audits Are Not Just Any Log

A `DEBUG` line saying a function ran is not necessarily a business action. Conversely, changing roles, minting tokens, downloading sensitive data, or invoking break-glass are actions requiring audits even when zero errors occur.

Audits need **controlled event types and semantics**, independent of developer phrasing. "No errors found in logs" never implies "no unauthorized actions occurred."

### 3.2. Observability Does Not Mean Recording Everything

Collecting full bodies, tokens, headers, and database rows creates a new sensitive data store while increasing cost and security risk. Good design prioritizes **signals sufficient for verification and investigation**, with clear classification, redaction, access control, and retention.

## 4. Starting from Assets and Investigative Questions

Before picking logging libraries or telemetry vendors, list **assets, critical actions, and investigative questions**.

| Asset | Actions to Observe | Investigative Questions |
|---|---|---|
| User identity | Login, logout, password reset, session revoke | Who authenticated, what outcome, which session? |
| Roles/permissions | Grant, revoke, privilege escalation | Who approved and who executed the permission change? |
| Student data | Read/export/update/delete | Who viewed or exported which tenant's data? |
| Tenant configuration | Create/update/delete, ownership transfer | Which settings changed and why? |
| API keys/secrets | Issue, rotate, revoke, access | Which principal used or rotated the key? |
| Jobs/queues | Enqueue, execute, retry, cancel | Was the command authorized and committed? |
| Object exports | Create, download, expire, revoke | Which file got a link and who downloaded it? |
| IAM/policy | Policy/config changes | Which controls changed? |
| CI/CD artifacts | Build, approve, deploy, rollback | Which version is running and who approved it? |
| Audit pipeline | Event emitted/ingested, gaps detected | Were signals lost during an incident? |
| Backup/restore | Backup, restore, key access | Who ran it and is post-restore data accurate? |

**Do not start with "log every operation."** Identify events with significant security consequences, business obligations, or investigative need.

### 4.1. Actions to Prioritize in Legacy Systems

Early on, prioritize **privileged operations and sensitive data**: role changes, policy edits, data exports, credential resets, notable failed logins, customer support access, tenant transfers, break-glass usage, and security config changes.

You do not need the same audit budget for every public image fetch. Still, specific compliance or risk needs may require auditing certain reads; choices must reflect data classification, risk, and organizational requirements.

## 5. Identifying Trust Boundaries and Identity Sources

Even a single large legacy app crosses multiple boundaries: client → web, web → stored procedure, cron → DB, support portal → admin API, app → email provider, app → audit collector.

~~~mermaid
flowchart LR
    U[Learner/Admin] --> W[Legacy Web Monolith]
    S[Support Agent] --> W
    W --> P[Legacy AuthZ Logic]
    W --> D[(Primary DB)]
    W --> Q[(Job Queue)]
    Q --> J[Background Job Worker]
    J --> D
    J --> O[(Export Storage)]
    W --> E[Email Provider]
    W --> A[(Audit Outbox)]
    J --> A
    A --> C[Audit Collector]
    W --> T[Logs/Metrics/Traces]
    J --> T
    C --> R[Audit Store / Detection]
    T --> M[Observability Backend]
~~~

### 5.1. One Request Involves Multiple Identities

- **Initiator:** human or automation initiating the action.
- **Authenticated principal:** identity verified at the boundary.
- **Executor:** workload/service executing at a specific step.
- **Delegated actor:** acting-on-behalf relationship per verified grant.
- **Subject:** person or resource acted upon.
- **Tenant:** ownership and policy boundary.
- **Reviewer/approver:** approving subject when two-person control is required.

A worker running jobs under a service account does not make every audit event's actor "system." Conversely, never record a client-typed user ID as a verified initiator.

### 5.2. Authoritative Sources

Audits are trustworthy only to the extent their fields have clear provenance: verified sessions, workload identities, verified token claims, provenance-tracked command stores, policy decisions, and committed transactions. **Correlation IDs, trace IDs, or client-supplied request headers must never serve as authorization proof.**

### 5.3. Trust Classification of Fields

| Field | Trusted Source to Use | Never Blindly Trust |
|---|---|---|
| `initiator_id` | Verified session/delegation | Request body `user_id` |
| `executor_id` | Workload identity | Unverified self-declared `service_name` |
| `tenant_id` | Authorized resource context | Unverified URL/path |
| `action` | Normalized business command | Free-text client action |
| `authorization` | PDP/PEP decision | UI boolean flag |
| `resource_id` | Resolved resource | Raw input ID if ownership can change |
| `outcome` | Commit/result authority | HTTP status alone |
| `event_time` | Producer with clear semantics | Client clock |
| `correlation_id` | Tracing identifier | Proof of actor/transaction |

## 6. Designing an Audit Event Catalog Before Instrumenting

An **event catalog** is the unified contract across application code, audit stores, dashboards, and investigators.

| Illustrative Event Type | When Recorded | Outcome |
|---|---|---|
| `auth.login.attempted` | Login requested | `attempted` |
| `auth.login.succeeded` | Session auth succeeded | `succeeded` |
| `auth.login.denied` | Rejected | `denied` |
| `role.change.requested` | Role change proposed | `requested` |
| `role.change.denied` | Authorization denied | `denied` |
| `role.change.committed` | Role change transaction committed | `committed` |
| `report.export.requested` | User submits export request | `requested` |
| `report.export.accepted` | Command durably persisted | `accepted` |
| `report.export.completed` | Export output meets contract | `completed` |
| `report.export.failed` | Export did not finish | `failed` |
| `report.download.denied` | Unauthorized download attempt | `denied` |
| `report.download.completed` | Download verified per semantics | `completed` |
| `api_key.rotated` | Key rotation record committed | `committed` |
| `security_policy.changed` | Security policy/config altered | `committed` |
| `break_glass.access.used` | Emergency privileges exercised | `committed`/`denied` |
| `audit.pipeline.gap_detected` | Reconciliation detected missing data | `detected` |

### 6.1. Never Conflate `requested` with `committed`

Clicking "Save" does not prove the database updated. An API returning 202 means accepted under defined semantics, not that a background worker finished. Enqueuing an email does not prove the recipient received it.

Every event needs an **emission point and state-transition criterion**. Without knowing which event proves commit, auditors can misinterpret the entire chain.

### 6.2. Distinguishing `denied` from `failed`

- **Denied:** action forbidden by policy or security checks.
- **Failed:** system error while processing a potentially valid action.
- **Cancelled:** request aborted before or during execution.
- **Unknown:** final outcome not yet evidenced, e.g., timeout after external side effect.
- **Committed/completed:** evidenced according to defined semantics.

Never collapse all non-success cases into a single "error"; even within one event type, standardize `outcome` and `reason` categories.

## 7. Designing a Structured Audit Schema

Every event needs enough context without carrying out-of-purpose data.

~~~json
{
  "schema_version": 2,
  "event_id": "evt-demo-00042",
  "event_type": "role.change.committed",
  "occurred_at": "2026-12-03T05:20:00Z",
  "recorded_at": "2026-12-03T05:20:01Z",
  "producer": {
    "service": "legacy-admin-app",
    "workload_identity": "workload/admin-web",
    "environment": "staging"
  },
  "initiator": {
    "principal_type": "human",
    "principal_id": "synthetic-admin-A",
    "tenant_id": "tenant-A"
  },
  "executor": {
    "principal_type": "workload",
    "principal_id": "workload/admin-web"
  },
  "action": "role.grant",
  "resource": {
    "type": "tenant_user_role",
    "id": "synthetic-user-31",
    "tenant_id": "tenant-A"
  },
  "decision": {
    "outcome": "allow",
    "policy_id": "tenant-role-management",
    "policy_version": "p17"
  },
  "outcome": "committed",
  "transaction_ref": "tx-01823",
  "request_id": "req-demo-091",
  "correlation_id": "corr-demo-44",
  "reason_code": "APPROVED_ROLE_CHANGE",
  "change_summary": {
    "old_role_class": "viewer",
    "new_role_class": "report_manager"
  }
}
~~~

This is an **illustrative** record, not real data or a mandatory universal standard. Some fields may be replaced by references pointing to a tighter-controlled vault.

### 7.1. Core Field Groups

| Group | Purpose |
|---|---|
| `event_id`, `type`, `schema_version` | Distinguish events and evolve schemas |
| `occurred_at`, `recorded_at` | Separate occurrence time from ingestion time |
| `producer`, `environment`, `source` | Identify emitting origin |
| `initiator`, `executor`, `delegation` | Preserve original actor across background jobs |
| `action`, `resource`, `tenant` | Know what happened to which object |
| `decision`, `policy_version` | Trace authorization decision |
| `outcome`, `reason_code` | Distinguish deny, fail, commit |
| `command_id` / `transaction_ref` | Reconcile with authoritative state |
| `request_id`, `correlation_id` | Link the full flow |
| `data_classification` | Constrain handling, querying, retention |
| `evidence_ref` | Point to extra evidence without duplicating all data |

### 7.2. Stable Field Names and Enums

An event named `UpdateUser` is ambiguous: did it change a display name, email, admin role, or revoke an account? Establish a domain/action/outcome taxonomy or equivalent structure, with schema versioning, unknown-enum handling, and clear compatibility contracts.

### 7.3. Timestamps Do Not Establish Total Ordering

In distributed systems, clock drift and queue lag make `occurred_at` differ from `recorded_at`. When strict ordering matters, rely on transaction IDs, authoritative sequence/version numbers, or causal links—not timestamps alone.

## 8. Capturing Actor and Executor When Refactoring Legacy Code

Legacy apps frequently call repositories across layers while reading global sessions. A safe refactoring step introduces a **request security context** at request admission and passes it down to responsible boundaries.

### 8.1. Minimal Context Example

~~~text
VerifiedSecurityContext {
    initiator_id
    initiator_type
    verified_tenant_id
    session_or_workflow_ref
    delegated_grant_ref_if_any
    workload_executor_id
    request_id
    correlation_id
    authenticated_at
}
~~~

This context must be constructed from verified sources, never deserialized directly from a client-sent object and treated as trusted.

### 8.2. Avoid Casual Thread-Locals in Async Code

Thread-locals or globals easily lose context across threads, queues, or callbacks. For background jobs, persist a **command record with a verified initiator** and pass a reference to it, never recovering the actor by reading arbitrary body fields.

### 8.3. Never Let Service Credentials Mask the Initiator

A legacy worker holding a broad DB account must not turn every user request into an unqualified system action. Audits should record both initiator and executor; API/worker authorization must check resource/tenant per contract.

### 8.4. When the Actor Is Genuinely Unknown

For historical records or direct DB edits lacking a source, record `actor_status=unknown` and the detection source. **Never fabricate `actor=admin` or `actor=system`** just to make events look neat. Treat it as a gap to resolve through process changes and access restrictions.

## 9. Placing Audit Emission at Business-Meaningful Points

### 9.1. Auditing at Request Boundaries

Requests denied by authentication/authorization should be logged where the decision is made. A `DENIED` record can be emitted right at the Policy Enforcement Point—avoiding logging sensitive payloads or full tokens just to aid debugging.

### 9.2. Auditing at Transaction Commit

For data mutations, a `COMMITTED` event must reflect an actually committed transaction. Emitting "completed" before DB commit risks false evidence; emitting after commit via a bare network call risks losing the event on process crash.

### 9.3. Auditing External Actions

For file exports, emails, and external providers, distinguish:
- `requested`/`accepted`;
- `started`;
- `committed locally`;
- `provider accepted`;
- `provider completed` when evidenced;
- `failed`/`unknown`;
- `compensation`/`revocation`.

A successful HTTP call does not guarantee final business completion at the provider.

### 9.4. Auditing Data Reads

Not every `SELECT` needs a per-row event. For sensitive reads or exports, audit at the **action boundary** capturing actor, dataset/resource, scope, and outcome. Do not rely solely on database access logs if the DB only sees one shared service account.

## 10. Transactional Outbox for Committed Mutations

When a durable audit event must stay coupled to a data update, a common pattern is the **transactional outbox**: write the domain mutation and audit event record inside the same database transaction.

~~~mermaid
sequenceDiagram
    participant U as Admin
    participant A as Legacy App
    participant D as Transactional DB
    participant R as Outbox Relay
    participant C as Audit Collector
    U->>A: Grant role
    A->>A: Verify identity and authorization
    A->>D: BEGIN
    A->>D: UPDATE role
    A->>D: INSERT audit outbox event
    A->>D: COMMIT
    A-->>U: Committed
    R->>D: Read pending outbox
    D-->>R: Event
    R->>C: Deliver with event ID
    C-->>R: Acknowledge
    R->>D: Mark delivered / checkpoint
~~~

### 10.1. What an Outbox Guarantees

Inside a single transaction, domain record and outbox **commit or roll back together** per database semantics, eliminating "change happened but event was never recorded."

However, an outbox **does not guarantee exactly-once delivery**, prevent producers from skipping outbox writes elsewhere, or prove the collector ingested it. Relays may redeliver; consumers must be idempotent by `event_id` and backed by reconciliation.

### 10.2. Illustrative Pseudocode

~~~text
function grantTenantRole(request, verifiedContext):
    resource = loadTenantUser(request.userId, verifiedContext.tenantId)
    decision = authorize(
        verifiedContext.initiator,
        "role.grant",
        resource,
        request.newRole
    )

    if decision != ALLOW:
        emitSecurityDecision("role.change.denied", verifiedContext, resource)
        return DENIED

    beginDatabaseTransaction()
    try:
        oldRole = loadRoleForUpdate(resource)
        updateRole(resource, request.newRole)

        event = buildMinimalAuditEvent(
            eventType="role.change.committed",
            initiator=verifiedContext.initiator,
            executor=verifiedContext.workload,
            resource=resource,
            oldRole=oldRole,
            newRole=request.newRole,
            policyDecision=decision,
            outcome="committed"
        )
        insertAuditOutbox(event)
        commitDatabaseTransaction()
        return SUCCESS
    catch error:
        rollbackDatabaseTransaction()
        recordOperationalFailureWithoutSecrets(error, verifiedContext)
        return SAFE_FAILURE
~~~

This pseudocode illustrates check and emission placement. Production code must handle concurrency, DB isolation, command idempotency, resource ownership, migrations, and safe error recording when commits fail.

### 10.3. If the Legacy System Cannot Easily Change Transactions

Start with an outbox on critical operations that already share a stable transaction, then expand. Do not rewrite every DB path in one pull request. Where stored procedures or multiple databases exist, map commit boundaries and reconciliation separately rather than claiming a local outbox makes everything atomic.

## 11. When an Outbox Is Not Possible: Evaluating Alternatives

Legacy systems may span multiple databases, forbid schema edits, or lack centralized write paths. No single mechanism fits all cases.

| Option | Benefits | Limitations / Risks |
|---|---|---|
| Request/response middleware | Minimal code change, carries request context | Does not prove DB commit or cover cron actors |
| Service-layer audit adapter | Carries business semantics and actor | Misses paths bypassing the service |
| Transactional outbox | Atomic with single-DB commit | Requires transaction/schema changes and relay |
| DB triggers | Captures direct mutations | May lack verified initiator/purpose |
| Change Data Capture (CDC) | Detects changes via DB log | Usually sees row diffs only, lacks business intent |
| Database access audit | Sees DB principal/queries | Blind to end users under shared app account |
| Proxy/gateway telemetry | Captures traffic and latency minimally | Blind to async job domain outcomes |
| Log parsing from old strings | Fast baseline start | Brittle to format shifts, lacks semantics, unsafe as sole audit |
| Scheduled reconciliation | Finds gaps and drift | Late detection; needs authoritative sources |

### 11.1. DB Triggers Do Not Automatically Know the Real User

Triggers usually see the app's DB account. When users share that account, triggers cannot infer who acted. Passing verified session context from the app helps yet requires anti-spoofing protection and clean connection-pool handling. Never trust client-declared fields as audit principals.

### 11.2. CDC Requires Careful Enrichment

CDC can detect a role change in the DB, yet **cannot tell whether it was authorized**. CDC events work well for reconciliation against business audits and catching direct-DB edits, not as a complete replacement for authorization decision evidence.

### 11.3. Dual-Write Easily Creates Gaps

If code `UPDATE`s the DB and calls an Audit API outside the transaction, crashing in between loses the audit. Calling the Audit API before `UPDATE` can record "changed" even if the DB rolls back. If temporary dual-write is unavoidable, document the risk, add durable retries, reconciliation, and an upgrade path.

## 12. Structured Logging: Low-Invasion Improvement

Structured logs support querying instead of free-text searching. Each record should include:

- standardized timestamp and timezone;
- consistent severity;
- service, instance, environment, and version;
- operation and request/command ID;
- correlation/trace ID;
- error category and dependency;
- outcome and latency;
- tenant classification or permitted opaque reference;
- zero secrets or excessive personal data.

~~~json
{
  "timestamp": "2026-12-03T05:21:15Z",
  "severity": "ERROR",
  "service": "legacy-report-exporter",
  "environment": "staging",
  "operation": "report.export",
  "request_id": "req-demo-130",
  "command_id": "cmd-demo-022",
  "correlation_id": "corr-demo-88",
  "dependency": "object-storage",
  "error_category": "STORAGE_TIMEOUT",
  "retryable": true,
  "outcome": "pending_reconciliation",
  "duration_ms": 2500
}
~~~

### 12.1. Do Not Log Raw Exception Objects by Default

Exceptions can hold connection strings, request bodies, tokens, or raw SQL. Use safe exception mapping and field allowlists; where stack traces are needed for debugging, store them in access-restricted, time-bounded channels.

### 12.2. Meaningful Log Levels

- `DEBUG`: developer diagnostics, disabled by default in production.
- `INFO`: selected operational milestones, not an audit substitute.
- `WARN`: anomaly not necessarily fatal.
- `ERROR`: failure needing handling; clarify retryability.
- `SECURITY` event: dedicated event types and semantics, never relying solely on `WARN`/`ERROR`.

Exact keywords vary across tools; what matters is consistent taxonomy and purpose per level.

## 13. Metrics: Measuring Security and Operational State

Legacy systems often monitor only CPU and memory. To support security-design verification, add metrics for **decisions, throughput, errors, saturation, and lag**.

### 13.1. Recommended Metric Groups

| Group | Example Metric | Question |
|---|---|---|
| Authentication | `authn_attempts_total` by outcome | How are failure rates shifting? |
| Authorization | `authz_decisions_total` by action/outcome | Are DENYs spiking anomalously? |
| API | `request_duration_seconds` | Did an endpoint suddenly slow down? |
| Queue | `consumer_lag_seconds`, `dead_letter_total` | Are jobs stuck? |
| Export | `export_jobs_total` by final outcome | Are false completions or failures rising? |
| Audit | `audit_outbox_pending`, `audit_ingestion_lag` | Are events flowing out? |
| Audit completeness | `audit_reconciliation_gaps_total` | Which sources are missing events? |
| Storage | `forbidden_object_access_total` | Are out-of-scope accesses occurring? |
| Credentials | `credential_rotation_failures_total` | Are keys failing to rotate before expiry? |
| Config | `security_policy_change_total` | Did policies change unexpectedly? |
| Recovery | `restore_verification_failures_total` | Can copies restore safely? |

### 13.2. Avoid Unbounded High-Cardinality Labels

Never place `user_id`, email, `request_id`, token, raw URL, or `object_id` directly as metric labels in shared time-series stores; series cardinality explodes and leaks data. Use bounded labels like service, operation, decision category, environment, and error type; keep granular correlation in controlled logs/traces/audits.

### 13.3. Metrics Do Not Prove Event Completeness

An increasing `authz_denied` counter does not prove every denial was recorded. Cross-check against authoritative sources and test real producers rather than trusting dashboards alone.

## 14. Distributed Tracing in Legacy Applications

Traces describe how a request spans multiple hops, especially valuable while extracting services, workers, and integrations from a monolith.

### 14.1. Start with Entry Points and Dependencies

Instrument trace spans first at:
- HTTP ingress or job schedulers;
- authentication/authorization evaluations;
- database operations at a safe granularity;
- external APIs / queue producers;
- worker consumers;
- object storage;
- semantic audit/outbox writes.

Prioritize **trust boundaries and high-latency hops** rather than every internal function.

### 14.2. Trace Context Is Not Security Context

Client-supplied trace IDs or baggage can be tampered with. Never use them for user identity or authorization. When propagating trace context across services, bound sizes, allowlist fields, and keep verified security context strictly separate.

### 14.3. Async Propagation

An HTTP request may return immediately while a worker executes minutes later. Attach command IDs and causal links between producer and consumer spans. Never assume an entire job fits inside one synchronous span or shares an expired session/token.

### 14.4. Sampling and Audits

Traces may be sampled to control cost; **critical audit events must never depend on trace sampling**. If tracing samples 1% of flows, it cannot serve as the sole proof for privilege changes.

## 15. Correlation, Causality, and Time

Piecing together a legacy incident requires at least three relationship types:

1. **Request correlation:** logs/spans belonging to one request.
2. **Command causation:** which command or transaction spawned a job/event.
3. **Business identity:** actor, action, resource, tenant, and outcome.

### 15.1. Do Not Conflate Identifiers

| ID | Purpose | Proves Authorization? |
|---|---|---|
| `request_id` | Track one request | No |
| `trace_id` | Connect spans | No |
| `command_id` | Identify one business command | No, unless bound to an authoritative record |
| `event_id` | Dedup and look up events | Does not prove correctness |
| `transaction_ref` | Reconcile commits | Only within the authoritative store |
| `principal_id` | Identity reference | Requires verified source |
| `tenant_id` | Data scope | Requires authorization/ownership check |
| `policy_version` | Evaluated policy | Does not show outcome without decision |

### 15.2. Unsynchronized Clocks

Components may have skewed clocks; `occurred_at` and `ingested_at` diverge under queue lag. Investigating whether a revoked role was reused may require policy versions or monotonic sequences rather than comparing wall-clock timestamps alone.

### 15.3. Event Ordering and Duplicates

Audit collectors may receive events out of emission order. Never impose a fake global order using ingestion timestamps. Separate attempts from committed results; use `event_id` and sequence/causal references for controlled deduplication.

## 16. Protecting Audits Against Modification, Deletion, and Unauthorized Access

A system with audits where the same operator can alter roles, delete logs, and disable detectors untraceably still has a major gap.

### 16.1. Least Privilege for Audits

- Producers have scoped write-only access, never broad read/delete.
- Readers follow role and investigative need; scope by tenant, data, and purpose.
- Application administrators do not automatically hold audit-deletion rights.
- Retention and audit-config changes require separated privileges and emit dedicated events.
- Signing keys, bucket policies, and collector credentials have owners and rotation.
- Sensitive audit queries by investigators may themselves require auditing per policy.

### 16.2. Append-Only and Tamper Evidence

Append-only storage, immutable retention policies, or hash chains hinder tampering with stored records; design integrity and authenticity around the threat model. **Hash chains do not prove events dropped prior to writing ever existed.** Verify completeness from sources outside the audit store.

### 16.3. Preventing Producer Spoofing

Audit collectors must authenticate workload/producer identities, validate schemas, restrict which sources may emit which event types, rate limit, and dedup by `event_id`. Signed events from a compromised producer still do not guarantee business truth; reconcile against transaction stores and control planes.

### 16.4. The Audit Store Is Also a Sensitive Asset

Audits can hold usernames, IPs, roles, resources, tenant IDs, and activity histories. Review access control, encryption, retention, locality, backups, and policy-driven deletion just like any sensitive dataset.

## 17. Sensitive Data and Privacy in Telemetry

Increasing observability must never needlessly expand attack surface.

### 17.1. Classify Before Emitting

| Data Type | Include in Logs/Audits? | How to Handle |
|---|---|---|
| Event type, outcome, error code | Usually yes | Standardized enums |
| Correlation/command IDs | Usually helpful | Never use as authorization |
| Tenant/resource references | Conditionally | Scope, pseudonymize where appropriate |
| Full HTTP body | Usually no | Only safe allowlisted fields |
| Access/refresh tokens | No | Never log plaintext |
| Passwords, API keys, private keys | No | Key references and rotation events only |
| Email/phone | Restricted | Reference or mask if appropriate |
| Raw billing/personal records | Avoid without clear basis | Data minimization, restricted evidence |
| Security decision/policy version | Useful | Do not expose policy internals to clients |
| Client IP/device | Depends on purpose/policy | Classification, retention, access controls |
| Stack traces/SQL params | Carefully | Safe exception mapping/redaction |

### 17.2. Allowlist-Based Redaction

Define explicitly allowed fields in telemetry schemas. Regexes scrubbing "password" easily miss tokens under other names. Emit **structured fields**, never serializing full user objects or exceptions.

### 17.3. Leak Testing with Canary Markers

In test environments, inject synthetic secret and PII markers into requests, triggering parse errors, DB timeouts, policy DENYs, and exceptions. Inspect responses, logs, traces, metric labels, audit stores, crash dumps, and external sinks. Never use production data or credentials as fixtures.

### 17.4. Retention and Deletion

Debug logs have different lifecycles from audit records. Never lump all data into the longest retention out of convenience. Document copies, backups, and SaaS vendors in the data lifecycle; retention and access policies must fit context.

## 18. Fail-Safe Behavior When Audit Pipelines Are Unavailable

This is a key design choice: **no single fail-open/fail-closed rule fits the whole system**, yet every action must have an approved failure behavior.

### 18.1. Classify by Action Sensitivity

| Action | When Collector Fails | Control Direction |
|---|---|---|
| Change admin role | Needs durable evidence or hold per policy | Transactional outbox |
| Sensitive data export | Do not report completed if mandatory evidence fails | Durable state + gap alert |
| View public catalog | May continue with degraded telemetry | Does not impair required security controls |
| Download private data | Still enforce AuthZ properly | Never bypass due to log failure |
| Optional marketing send | Follow purpose/consent policy | Never use audit outage to bypass |
| Login/refresh | Never permit invalid tokens | Independent identity enforcement |
| Break-glass | Requires designed audit/compensating control | Narrow scope, TTL, and review |

### 18.2. Fire-and-Forget Is Not Durable Auditing

Calling `sendEvent()` and ignoring errors loses critical evidence. When buffering, define durability, capacity limits, overflow behavior, retries, dead-letters, retention, and loss detection.

### 18.3. Design Options

- Transactional outbox when domain mutations share an appropriate transaction.
- Bounded durable local queues with drain/retry where permitted.
- Hold sensitive operations if mandatory evidence cannot be guaranteed.
- Allow low-risk features to proceed while marking telemetry degraded.
- Independent reconciliation to catch gaps.
- Alert on missing heartbeats, high lag, and transaction-to-audit mismatches.

### 18.4. Never Create Broad Privileges to "Fix Logs"

If a collector fails with permission denied, the app must not switch to root credentials or write audits to a public bucket. Telemetry errors must never weaken least privilege.

## 19. Preserving Emission Order, Retries, and Idempotency

Audit events may be emitted multiple times on retry; systems must never double-count retries as two role changes.

### 19.1. IDs and States

- **`event_id`:** one logical event, stable across redeliveries.
- **`attempt_id`:** per delivery attempt to the collector.
- **`command_id`:** business command triggering the event.
- **`aggregate_id + version`:** supports per-resource ordering.
- **`outbox_status/sequence`:** checkpoint to resume after restarts.
- **`collector_ack`:** sink receipt per protocol, not a domain commit.

### 19.2. At-Least-Once Delivery and Deduplication

A relay may deliver an event and crash before marking delivered, then re-send on restart. Sinks should deduplicate by `event_id` or appropriate unique keys, while flagging **duplicate `event_id` with differing payloads** as anomalies rather than silently overwriting.

### 19.3. Never Merge Two Distinct Valid Actions

Two real role changes by a user may carry identical content yet represent two separate business commands. Deduplicating by payload equality loses history. Use authoritative source IDs and distinguish command, attempt, and event semantics.

## 20. Reconciliation: Verifying Completeness

An audit store can preserve every received record intact yet still miss events a producer failed to emit or a relay failed to deliver. **Reconciling against authoritative sources** is an essential supplementary control.

### 20.1. Role-Change Reconciliation Example

If the role table tracks transaction history/versions, each committed role-change transaction requires a matching committed audit event per policy. If auditors see only `role.change.requested` without `committed`, verify whether the transaction actually finished.

### 20.2. Pseudocode Example

~~~text
for each committedRoleChange in authoritativeRoleChanges:
    audit = auditStore.find(
        eventType="role.change.committed",
        transactionRef=committedRoleChange.transactionRef
    )
    if audit is missing after allowedIngestionLag:
        reportAuditGap(committedRoleChange.transactionRef)

for each committedAuditEvent in auditStore:
    transaction = authoritativeDatabase.find(event.transactionRef)
    if transaction is missing or transaction.didNotCommit:
        reportOutcomeMismatch(event.eventId)
~~~

In practice, complete change history may not exist for perfect reconciliation. Clearly document **what is proven**, potentially leveraging CDC/transaction logs, snapshot diffs, command stores, or a controlled rewrite boundary.

### 20.3. Lag and Detection Budgets

Avoid false-positive alerts for every event still in transit; use an observation window matching retry/ingestion budgets with a clear deadline. Still, never stretch deadlines indefinitely so lost events go undetected.

### 20.4. An Uncommitted Event Is Not Automatically Fraud

A producer might emit `requested` before the transaction rolls back. The catalog must define outcomes and expected sources cleanly so reconciliation does not mislabel rollbacks. The goal is **semantic consistency**, not merely matching raw record counts.

## 21. Adding Audits to a Legacy Web Monolith

### 21.1. Low-Risk Step: Ingress Instrumentation

Add middleware logging request ID, authenticated principal reference, route/action category, latency, and outcome at the HTTP layer with redaction. This middleware aids visibility yet **does not prove business commits**.

### 21.2. High-Value Step: Business Command Wrapper

When a sensitive action spans multiple controllers, consolidate decision and mutation into a single contracted interface/application service rather than scattering audit calls everywhere. For example, `ChangeTenantRoleService` should:

1. Accept a verified security context.
2. Resolve resource and tenant.
3. Evaluate AuthZ.
4. Execute transaction.
5. Write outbox event in the same transaction.
6. Return outcome and correlation.
7. Include deny and rollback tests.

### 21.3. Bypass Paths May Still Exist

Stored procedures, cron jobs, admin SQL, and legacy APIs can modify the same tables outside the wrapper. **Inventory writers**: which entry points still mutate data? Use DB access audits/CDC to detect missing paths, gradually closing direct write privileges or adding equivalent controls.

### 21.4. No "Big-Bang Rewrite"

Add auditing to a high-risk action group first, prove semantics, migration/rollback, and overhead, then expand. Rewriting everything simultaneously risks breaking both business correctness and investigative capability during incidents.

## 22. Legacy Cron Jobs and Workers

Cron jobs can mutate data without an immediate human initiator.

### 22.1. Attributing Valid Initiators

For scheduled jobs, `initiator_type` can be `scheduled_automation` with owner, schedule definition, deployment version, and service principal; **never fabricate a human user** as initiator. If a job executes a user command created earlier, retain the verified initiator and command provenance.

### 22.2. Job State Machine

| State | Meaning | Audit Potentially Needed |
|---|---|---|
| `requested` | Command created | command requested |
| `accepted` | Command durably persisted | command accepted |
| `running` | Worker started | attempt started |
| `committed` | Effect committed | business committed |
| `retrying` | Transient error, retrying | attempt failed / next retry |
| `denied` | Rejected by AuthZ/guard | denied |
| `cancelled` | Command cancelled | cancellation outcome |
| `failed` | Did not finish per contract | failed |
| `unknown` | Needs reconciliation | reconciliation required |

### 22.3. Never Treat Queue Ack as Domain Success

Queue ack proves the broker handled the message per protocol, not that a file was written, a role changed, or a provider succeeded. `completed` events must bind to authoritative domain outcomes.

## 23. Auditing Data Access and Exports

Export features are frequent leak vectors, yet many legacy apps log only "download succeeded."

### 23.1. Checkpoints to Record

1. Which resource did the user/requester ask for?
2. What did the AuthZ policy decide (`allow`/`deny`) in which tenant?
3. Was the export job accepted or denied?
4. Which worker executed it and under which verified command?
5. Which data classes/field groups were exported?
6. Within what scope and retention was the object created?
7. Which principal received the download link/grant?
8. Was the download authorized at fetch time?
9. When did the object/link expire, get revoked, or get deleted?
10. Can audits reconcile against command/object states?

### 23.2. Never Copy Full Exported Data into Audits

Record resource references, data classifications, row counts where appropriate, schema versions, field categories, object references/hashes, or lineage metadata; avoid copying entire student tables into audits. Audits are **evidence of actions**, not a second warehouse of exported data.

### 23.3. Signed URLs

A signed URL can act as a session-independent bearer capability. Auditing "URL issued" differs from "file downloaded"; when URLs get shared, the real downloader may be unknown without a download gateway. Where strong attribution is required, prefer download architectures checking permissions at access time rather than assuming URLs won't be forwarded.

## 24. Auditing Privilege Changes and Customer Support Actions

Privileged actions demand stronger evidence than routine operational logs.

### 24.1. Role Changes

A record should allow tracing:
- verified actor;
- target user, tenant, and role;
- action type (`grant`/`revoke`);
- decision and policy version;
- approval/delegation where required;
- transaction ref and real outcome;
- effective timestamp;
- revocation propagation events across consumers if applicable.

### 24.2. Support Impersonation or Delegated Access

If support agents assist users, audits must distinguish **support agent as actor**, **user as subject**, and **application service as executor**. Never log as though the customer performed the action themselves. Support grants need scope, ticket/reason, TTL, approval, and revocation capability.

### 24.3. Break-Glass

Emergency privileges need dedicated events, owners, expiration, purpose, post-use review, and independent monitoring where appropriate. Never use shared super-admin accounts lacking individual attribution merely because actions occur internally.

## 25. Events from Third Parties and Providers

Legacy systems often integrate SMTP, payment processors, analytics vendors, or CRMs, each with asynchronous states and external events.

### 25.1. Avoid Over-Interpreting Signals

- HTTP `202` from a provider: may only mean accepted.
- Email `send()` success: does not prove mailbox delivery.
- Callback received: does not prove the callback is authentic.
- Local timeout: does not prove the provider failed to commit.
- Retry succeeded: does not prove the action happened only once.

### 25.2. Auditing Callbacks

Verify identity/signature, event ID, freshness/replay, schema version, tenant mapping, and current state. Log `accepted`/`denied`/`reconciled` events with provider references. Never dump entire partner payloads containing sensitive data into logs.

### 25.3. Compensation

If wrong data was sent to a partner or emailed, external effects may be irreversible. Audits must record compensation attempted and confirmed/failed based on ground truth; never alter original events or erase history to "clean up."

## 26. Detection: Turning Signals into Operational Controls

Adding telemetry does not automatically create security detection. Detection requires **rules, ground truth, and alert routing**.

### 26.1. Example Use Cases

| Use Case | Signal Source | Illustrative Rule |
|---|---|---|
| Cross-tenant access attempt | AuthZ denied events | Anomalous spike in cross-tenant denials |
| Privilege escalation | Role change committed | Sensitive role granted outside process |
| Service credential misuse | Workload identity logs | Principal calling APIs outside allowlist |
| Token validation anomaly | AuthN errors | Surge in wrong audience/issuer |
| Sensitive export anomaly | Export accepted/completed | Unusually high exports per principal |
| Silent audit producer | Heartbeat/outbox metrics | Zero events despite committed transactions |
| Audit lag | Outbox pending / collector lag | Backlog exceeds budget |
| Config drift | Control-plane audits | Policy/retention modified outside review |
| Data deletion gap | Deletion workflow reconciliation | Objects persist past required expiry |
| Break-glass misuse | Emergency access events | Used outside time window or scope |

### 26.2. Separating Controls, Events, and Alerts

An unauthorized request blocked by DENY is a **control**. The record capturing DENY is **telemetry**. The rule flagging suspicious trends is **detection**. Paging the right owner is **routing**. Never collapse all four into a single PASS status.

### 26.3. Never Use Alerts to Fix Authorization Bugs

If authorization fails and the detector fires, data may already have leaked. Detection is supplementary defense, never a substitute for enforcement points.

## 27. Testing Audit Semantics and Real Data

### 27.1. Minimum Matrix

| Scenario | Expected Audit | Oracle |
|---|---|---|
| Authorized user changes role | `committed` with right actor/tenant | DB transaction |
| Unauthorized user changes role | `denied`, not committed | AuthZ + DB unchanged |
| Validation-failing request | `rejected` with proper reason | Input guard, zero mutation |
| DB rollback after update attempt | No false `committed` | Transaction state |
| HTTP timeout after commit | `committed` appears once per semantics | DB + outbox |
| Worker crash after object upload | Attempt + reconciled final result | Object + job state |
| Queue redelivery | No inflated logical committed events | `event_id` + command |
| Collector offline | Outbox pending + gap signal | Outbox/collector reconciliation |
| Tenant A requests export of B | `denied`, zero B disclosure | AuthZ/object/file |
| Event contains secret marker | Zero raw markers in out-of-scope sinks | Log/trace/audit scan |
| New event schema hits old consumer | Defined reject/handling behavior | Contract test |
| Admin changes audit retention | Control-plane audit with right actor | Config change authority |

### 27.2. Negative Testing

Do not merely execute one valid grant and check an audit appears. Deliberately test insufficient privileges, wrong tenants, expired sessions, wrong-audience tokens, forged headers, revoked roles, replayed events, and commands from untrusted producers.

### 27.3. E2E and Sources of Truth

A role-change test must verify API decision, DB state, outbox, audit collector, and investigability together. Seeing an event at the collector is insufficient if the DB rolled back or never committed.

## 28. Fault Injection When Adding Observability

Run faults in synthetic environments with owners, scope bounds, rollbacks, and stop timers.

| Injected Fault | Safe Behavior | Evidence |
|---|---|---|
| Audit collector timeout | Event durable or sensitive action held | Outbox/command |
| Collector errors then recovers | Retries with deduplication | Event ID and sink |
| Outbox relay crashes post-send | Zero event loss, duplicates handled | Relay state + collector |
| DB transaction rollback | Zero false committed events | DB and outbox |
| Queue full | Never drop AuthZ, no fake completions | Command state + backlog |
| Log backend down | Unrelated services do not crash per policy | Error/degraded metrics |
| Metrics backend slow | No unbounded latency amplification | Resource/time budgets |
| Tracing exporter fails | Security context/principals remain intact | Negative AuthZ tests |
| PII marker in exception | Marker never leaks to logs/traces | Sink inspection |
| Policy service error | Never fail-open on sensitive actions | Deny/hold + zero side effects |
| Workload token expired | Producer properly rejected | Transport AuthN |
| Old consumer gets new event | Version handled safely | Compatibility test |
| Audit storage exceeds quota/retention | Clear gap/degraded alert | Storage/health state |
| Service restarts between commit and ack | Reconciliation preserves outcome | Transaction/outbox |

### 28.1. Do Not Break Production to Test Detectors

Use authorized staging, namespaces, or scoped canaries. Never disable customer auditing or halt shared queues just to prove an alert rule. Fault injection requires kill switches and restoration verification.

### 28.2. Post-Recovery Testing

If an exporter recovers without replaying the outbox, dashboards turn green while older events vanish. Tests must confirm backlogs drained, duplicates handled, and gaps resolved or explicitly recorded.

## 29. Legacy Baselines and Gaps to Prioritize

Before building, measure current state rather than assuming zero evidence exists.

### 29.1. AS-IS Assessment Table

| Question | Observed Example | Gap |
|---|---|---|
| Who granted a role? | Log shows only `account_name` | Missing verified actor |
| Did the transaction commit? | Logged before DB commit | False `completed` |
| Are tenants separated? | No `tenant` field | Cannot investigate cross-tenant |
| Jobs run via cron? | Only timestamp logged | Missing owner and command |
| What if collector goes offline? | Fire-and-forget | Event loss |
| Are sensitive data fields labeled? | Full request body logged | PII/token leak |
| Are audit query policies enforced? | All devs read logs | Overbroad access |
| Is reconciliation running? | No | Missing events undetected |
| Is retention defined? | Infinite or arbitrary deletion | Privacy/forensics gap |
| Is pipeline health observed? | Process alive only | Blind spots |
| Are events/schemas versioned? | Free-form text | Brittle during refactoring |

### 29.2. Never Mark Green Without Evidence

`UNKNOWN` status needs an owner and verification action. A dashboard with zero alerts does not prove zero unauthorized access. A log pipeline never validated for accuracy cannot be equated with an audit trail.

## 30. Incremental Refactoring Roadmap

Instead of converting the whole monolith to event-driven at once, deliver valuable vertical slices.

~~~mermaid
flowchart TD
    A[Survey assets, flows, and writers] --> B[Lock event catalog + semantics]
    B --> C[Add request IDs and safe structured logs]
    C --> D[Instrument privileged actions first]
    D --> E[Transactional outbox / durable evidence source]
    E --> F[Collector, storage access, and retention]
    F --> G[Reconciliation + alerts]
    G --> H[Negative/E2E/fault tests]
    H --> I[Canary, measure overhead and coverage]
    I --> J[Expand to jobs, exports, admin scripts]
~~~

### 30.1. Phase 0: Inventory and Baseline

List entry points, data flows, privileged actions, direct DB writers, existing logs, and platform constraints. Identify business/security owners, privacy classifications, and trust boundaries.

### 30.2. Phase 1: Standardize Observability Foundations

Add request/command IDs, minimal structured logs, metric categories, and default redaction. Never emit full payloads; test performance and regressions.

### 30.3. Phase 2: Audit High-Risk Mutations

Prioritize roles, credentials, policies, exports, and operator access. Define the event catalog and commit points; verify actor, tenant, and outcome.

### 30.4. Phase 3: Protect Completeness

Move critical events into durable outboxes/buffers, idempotent relays, collector access controls, and reconciliation. Monitor queue lag and missing events.

### 30.5. Phase 4: Expand and Investigate

Cover background jobs, provider callbacks, read/export accesses, cross-boundary traces, and detection rules. Review data retention/PII and integrate security tests into CI/CD.

### 30.6. Phase 5: Reduce Legacy Dependencies

Migrate direct writers behind controlled boundaries or add reconciliation audits. Retire unneeded sensitive logs and revoke overly broad read privileges.

## 31. Strangler/Adapter Without Breaking Legacy Systems

### 31.1. Controlled Adapters

An `AuditEventPort` or instrumentation adapter lets legacy code call a stable interface while the backend transitions from log collectors to an outbox without touching every feature. Still, **adapters do not alter semantics**: `committed` events must still be written at the commit boundary, not merely invoked in controllers.

### 31.2. Feature Flag Rollouts

You may enable structured telemetry on a slice of traffic or tenants initially. Once critical auditing is a mandatory security requirement, never leave flags to turn it off arbitrarily in production. Distinguish **observability enrichment** flags from mandatory controls.

### 31.3. Shadow Audits

Early on, emit new events alongside old mechanisms to measure coverage and compare. Shadow events need distinct namespaces/types and states so they aren't confused with official records; never let two pipelines create duplicate official audits implying two actions occurred.

### 31.4. Rollback Paths

Rolling back instrumentation must never drop old event schemas, lose pending outbox rows, or leave role actions unaudited once auditing is mandatory. Maintain mixed-version compatibility and event preservation/reconciliation across rollback windows.

## 32. Event Schema Evolution and Compatibility

A legacy system refactored release by release typically runs multiple producer/consumer versions concurrently.

### 32.1. Schema Principles

- Maintain stable `schema_version` and `event_type`.
- Distinguish required fields from optional fields.
- Never change field meaning without bumping versions.
- Handle unknown critical fields or event types safely with telemetry.
- Never default `actor=admin` or `tenant=all` when new fields are missing.
- Maintain a producer/consumer compatibility matrix during rollouts.
- Record consumer version and parse timestamp if needed for investigations.

### 32.2. Mixed-Version Matrix

| Producer | Collector/Consumer | What to Verify |
|---|---|---|
| Monolith v1 | Audit reader v2 | Reader understands legacy events or marks unknown cleanly |
| Monolith v2 | Audit reader v2 | New event schema accurate |
| Worker v1 | Collector v2 | No misattributed actor/tenant |
| Worker v2 | Collector v1 | Safe compatibility fallback or explicit reject |
| Replayed old event | New consumer | Never re-interprets privileges using new fields |
| Rollback new → old | Outbox holds new events | Zero lost events or broken audit trails |

### 32.3. Never Turn Schema Errors into Missing Events

If a collector receives an unsupported event, quarantine/dead-letter it with minimal metadata, alert, and define remediation—never silently drop it or parse it into a wrong action meaning.

## 33. Protecting Performance and Instrumentation Cost

Legacy systems often operate under tight resource budgets. Auditing and observability must be engineered not to cause outages.

### 33.1. Defining Budgets

- P95/p99 latency of critical APIs before and after.
- CPU/memory and disk overhead for instrumentation.
- Outbox growth, relay throughput, and maximum lag.
- Collector write latency and backpressure.
- Events/sec, event sizes, and retention storage.
- Log ingestion costs and high-cardinality impact.
- Queue/DLQ growth during provider unavailability.
- Recovery time to drain backlogs.

### 33.2. Avoid Blocking Exporters on the Hot Path

Do not wait synchronously on external collectors for ordinary requests unless required. For critical audits, write to an outbox inside the transaction and relay asynchronously. Still define behavior if the outbox DB fills up: a transaction cannot claim success if a mandatory critical event cannot persist.

### 33.3. Sampling Must Separate Data Classes

Operational traces can be sampled; debug logs can be tuned situationally. **Critical audits must never be probabilistically sampled away.** Alert sampling/dedup must preserve verifiability of critical actions.

### 33.4. Backpressure Is a Security Decision

When audit backlogs spike, certain sensitive actions may need to hold or degrade per policy. Never open permissions, disable redaction, or write to world-readable files to shed load.

## 34. Securing the Telemetry Pipeline and Vendors

Telemetry leaves the originating service for collectors, message brokers, storage, and dashboards. Each hop is a trust boundary.

### 34.1. Illustrative Data Flow

~~~mermaid
flowchart LR
    APP[Legacy App] --> COL[Local Collector / Agent]
    COL --> BROKER[(Telemetry Queue)]
    BROKER --> STORE[(Audit / Log Store)]
    STORE --> UI[Restricted Query UI]
    STORE --> DET[Detection Rules]
    DET --> ON[On-call / Response]
    APP --> OUT[(Transactional Outbox)]
    OUT --> RELAY[Audit Relay]
    RELAY --> STORE
~~~

### 34.2. Required Controls

- Workload identities for producers and collectors.
- Encryption in transit with peer/server identity verification.
- Write-only access for producers; role-scoped read access.
- Data classification/redaction at both producer and sink.
- Schema validation, size limits, event provenance, and duplicate checks.
- Retention, key rotation, backups, and policy-driven deletion.
- Query access logging and export controls on telemetry stores.
- Decouple ingestion health from domain controls to avoid outage coupling.
- For SaaS vendors, review data locality, processing terms, API credentials, and vendor access under contract.

### 34.3. Never Send Secrets Through Baggage/Tracing

Trace baggage propagates across services and vendors. Never place tokens, emails, or full user objects in baggage. Pass only permitted correlation references with size bounds and privacy controls.

## 35. End-to-End Scenario: Role Change in a Monolith

### 35.1. Context

Admin A is permitted to grant `report_manager` to a user in tenant A. User B without admin privileges tries to do the same. The legacy monolith uses one database and session-based login.

### 35.2. Happy Path

1. Gateway/app verifies admin A's session.
2. Tenant A resource is resolved from the DB.
3. PEP/PDP evaluates `role.grant` on the resource.
4. Domain service opens a transaction.
5. Role updates; audit outbox records actor/executor/resource/decision.
6. Transaction commits; API returns outcome.
7. Relay delivers event with stable event ID.
8. Audit store ingests; detection monitors sensitive role grants.

### 35.3. Negative Path

User B requests an unauthorized role grant. Expected: DENY, zero `UPDATE`, zero committed outbox rows, denial event emitted at the right boundary, and zero tenant A info leaked in the response.

### 35.4. Partial Failure

If the transaction rolls back after an `UPDATE` attempt, zero `role.change.committed` events may exist. If the relay is offline post-commit, the event stays pending, raises lag/backlog alerts, and replays upon recovery. If the collector receives two copies with the same event ID, it must never interpret them as two grants.

### 35.5. Test Evidence

| What to Prove | Source |
|---|---|
| Real principal and tenant scope | Session/IdP and resolved resource |
| Authorization decision | Policy evaluation record |
| Whether role changed | DB record/transaction |
| Event properly committed | Outbox state |
| Event ingested | Collector/audit store |
| Zero duplicate logical actions | Command/transaction/event IDs |
| Detection routing | Synthetic alert test sink |
| Zero secret leaks | Response/log/trace inspection |

## 36. End-to-End Scenario: Worker-Based Report Export

### 36.1. Flow

~~~mermaid
sequenceDiagram
    participant U as Admin A
    participant API as Legacy Report API
    participant DB as Command DB / Outbox
    participant Q as Queue
    participant W as Worker
    participant O as Object Storage
    participant A as Audit Store
    U->>API: Request export tenant A
    API->>API: Verify identity and authorization
    API->>DB: Commit command and requested event
    DB->>Q: Publish via outbox relay
    Q->>W: Deliver export command
    W->>W: Verify provenance and current scope
    W->>O: Write private report
    W->>DB: Commit result and audit outbox
    DB->>A: Relay completed event
    API-->>U: Status and authorized download path
~~~

### 36.2. How Many Milestones to Audit?

At minimum distinguish `requested`/`denied`, `accepted`, `started` where needed, `completed`/`failed`, and download access if required by policy. Retries need not emit multiple logical `completed` events; attempt events can be distinct and linked by command ID.

### 36.3. Failure Scenarios

- Client submits unauthorized request.
- Message sent by unapproved producer.
- Role revoked while job sits queued.
- Worker crashes after uploading object.
- Object ACL misconfigured as public.
- Audit collector times out after job commits.
- Download URL forwarded to out-of-scope actor.
- Temporary file outlives retention.
- `completed` event reaches collector before `accepted`.
- New schema field misunderstood by old consumer.

E2E tests must read ground truth from the command DB, object metadata/contents in test scope, policy decisions, and the audit store; HTTP responses alone are insufficient.

## 37. Measuring Quality with Concrete Metrics

| Metric | Useful Definition | Limitation |
|---|---|---|
| Critical action audit coverage | % of defined actions emitting accurate outcome events | Not just counting log lines |
| Actor attribution coverage | % of events with verified initiator or explicit unknown reason | Never backfill `system` artificially |
| Commit-to-audit consistency | % of reconciled transactions with matching audits | Needs authoritative source |
| Audit ingestion lag | Time from committed outbox to sink | Measure percentiles, not just averages |
| Missing event / gap rate | % mismatched past deadline | Never exclude edge cases |
| Duplicate logical events | Deduplicated events never multiply actions | Distinguish retries from new commands |
| Sensitive-data leakage rate | Canary markers/fields written out of scope | Check all sinks |
| AuthZ denial telemetry coverage | % of DENYs logged with required context | Not every DENY merits an alert |
| Detection end-to-end success | Ground truth → event → rule → route | Rule firing does not prove routing works |
| Outbox age/backlog | Delay and drain capacity | Sustained growth needs alerting |
| Telemetry resource overhead | P95/p99, CPU/memory, storage | Never optimize by disabling controls |
| Audit query access compliance | Queries restricted by role/tenant/purpose | Audit who views audits |
| Schema compatibility pass rate | Mixed-version producer/consumer passes | Include semantic security tests |

### 37.1. Quality Over Quantity

A system with millions of `INFO` logs is not necessarily better than one with a few hundred audit events carrying accurate actor, resource, policy decision, commit reference, and reconciliation. Measure **the ability to answer security questions with evidence**, not raw log volume.

## 38. Pre-Deployment Design Review Checklist

### 38.1. Inventory and Semantics

- [ ] Inventoried critical assets, flows, and security-relevant actions.
- [ ] Event catalog defines owners, versions, emission points, and outcome semantics.
- [ ] Distinguishes `requested`, `accepted`, `denied`, `committed`, `failed`, and `unknown`.
- [ ] Events include verified initiator, executor, resource, tenant, and policy where needed.
- [ ] Reviewed all direct DB writers, cron jobs, support actions, and async jobs.
- [ ] Tracing context is never assumed to be security context.
- [ ] Authoritative sources exist to reconcile critical events.

### 38.2. Durability and Integrity

- [ ] Critical transactions persist evidence durably as appropriate.
- [ ] Tested relay retries, dedup, late delivery, and schema evolution.
- [ ] Never emit `completed` before commit per semantics.
- [ ] Collector outages have explicit fail-safe/degraded designs.
- [ ] Reconciliation detects missing events and outcome mismatches.
- [ ] Audit store separates write, read, and delete privileges.
- [ ] Mechanisms exist to detect silent producers and config drift.
- [ ] Retention, backups, and integrity align with policy.

### 38.3. Data Protection

- [ ] Allowlist-based schemas, never serializing raw requests/exceptions.
- [ ] Zero plaintext passwords, tokens, or private keys in any sink.
- [ ] PII/tenant/resource references carry appropriate classification and view permissions.
- [ ] Metric labels exclude high-cardinality user/request IDs.
- [ ] Tracing baggage carries no sensitive data.
- [ ] Vendor/SaaS telemetry and copies define clear retention and purpose.
- [ ] Tested synthetic secret/PII markers across error paths.
- [ ] Support/dev/admin audit read access restricted on a need-to-know basis.

### 38.4. Legacy Changes and Releases

- [ ] Measured AS-IS baseline and prioritized critical vertical slices.
- [ ] Compatibility matrix and artifact/config/policy versions tracked.
- [ ] Instrumentation opens no extra network paths or out-of-scope roles.
- [ ] Performance budgets and backpressure monitoring in place.
- [ ] Negative, integration, E2E, and fault-injection tests implemented.
- [ ] Canary, stop conditions, and non-losing-audit rollbacks defined.
- [ ] Owners assigned for gaps, alerts, and incidents.
- [ ] Test cleanup and post-deployment verification completed.

## 39. Common Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Solution |
|---|---|---|
| Logging "success" before DB commit | False outcome evidence | Commit-boundary event/outbox |
| Using HTTP status as business audit | 202/500 does not reflect real effect | Transaction/job state reconciliation |
| Logging raw request bodies | Leaks tokens/PII | Structured allowlists |
| Setting `actor=system` on all events | Loses user/delegation trace | Separate initiator and executor |
| Trusting `X-User-Id` headers | Actor spoofing | Verified security context |
| Seeing only the DB service account | Blind to real users | Domain audit at PEP/service |
| Replacing all AuthZ audits with CDC | Lacks decision/purpose | CDC + business audit/enrichment |
| Uncompensated dual-write | Lost/wrong events after crashes | Outbox or bounded reconciliation |
| Generating new event IDs on retry | Duplicated logical events | Stable event ID + attempt ID |
| Sampling audits like traces | Drops critical actions | Decouple audits from sampling |
| Emails/user IDs in metric labels | Cardinality explosion and privacy risk | Bounded labels |
| Disabling audits indefinitely on collector error | Zero evidence | Durable buffers / degraded policies |
| Treating hash chains as completeness proof | Misses events dropped before storage | Reconcile against authoritative sources |
| All devs reading production audits | Data exposure and abuse | Least-privilege query roles |
| Marking `completed` on provider `accepted` | Misrepresents external state | Callback/ack semantics |
| Changing every component at once | Hard to roll back and isolate regressions | Vertical slices, canaries |
| Rolling back to schema-blind versions | Drops/mis-parses events | Versioned compatibility tests |
| Treating HTTP 200 health as healthy auditing | Sinks/backlogs may be dead | End-to-end audit health and gaps |
| Leaving test logs/data behind | Lingering credentials/PII | Synthetic fixtures and cleanup |

## 40. Exercises and Self-Check Questions

### Exercise A — Auditing "Role Granted" Despite DB Rollback

A legacy controller logs `role.granted` before starting the transaction, after which the DB throws a constraint violation.

**Task:** identify the semantic flaw and propose a solution guaranteeing accurate outcomes.

**Hint:** separate `requested` from `committed`; emit `committed` only via a shared-transaction outbox or equivalent authoritative mechanism. Rollback tests must produce zero `committed` events.

### Exercise B — One DB Account for All Users

Database audits show only `app_user`, making it impossible to identify who exported tenant B's data.

**Task:** what audit layer must be added and how should verified actors be handled?

**Hint:** business-level auditing at API/workers with identity provenance, tenant scope, and workload executor; never rely on request-declared `user_id`. DB access audits remain useful for reconciliation.

### Exercise C — Collector Down for 20 Minutes

While the audit collector was offline, 40 role changes committed, yet the app only made fire-and-forget HTTP logging calls without retries.

**Task:** identify the threat, improvement mechanism, and tests.

**Hint:** missing critical evidence; use a transactional outbox, durable retries, reconciliation, and lag/gap alerts; test crashes/restarts and reconcile all 40 transactions.

### Exercise D — Trace Carrying Access Tokens

A developer puts `Authorization` headers into span attributes to debug 401s; traces are shipped to an external vendor.

**Task:** identify the data flow and remediation.

**Hint:** runtime→collector→vendor is a new trust boundary; strip tokens, use safe error fields, redaction, retention, incident response, and regression marker tests.

### Exercise E — Cron Modifying Roles Periodically

An old job locks inactive accounts while audits only say `system`, omitting job version and reason.

**Task:** define the minimum event structure.

**Hint:** `initiator_type=scheduled_automation`, job definition/owner, workload executor, target tenant/user, rule/policy version, action, transaction, outcome, and correlation.

### Exercise F — CDC Shows Data Change Missing from Business Audits

CDC detects a new role, yet no `role.change.committed` event exists. A DBA ran a direct script against the table.

**Task:** analyze detection capability, inference limits, and risk mitigation.

**Hint:** CDC supports reconciliation/detection yet cannot infer a verified human actor or approval. Restrict direct DB writes, govern privileged workflows, audit control planes, and monitor DB activity by role.

### Exercise G — Worker Crashes After Writing File

Export Worker uploads an object and crashes before committing the result. The queue retries, and the audit collector records two `completed` events.

**Task:** propose command/event IDs, idempotency, object cleanup, and tests.

**Hint:** stable command IDs, event IDs, deduplication, command store, object reconciliation, `committed` semantics, and verifying signed URLs stay within scope.

### Exercise H — Debug Logs Containing Student Emails

A team adds `logger.dump(userEntity)` while debugging, accidentally writing emails, phones, and grades to a widely readable log backend.

**Task:** refactor logging safely and design verification.

**Hint:** structured field allowlists, data classification, synthetic PII markers, role-based queries, and retention; never auto-serialize entities.

### Exercise I — Metric Labels Crash Observability

Metric `export_errors_total` attaches `request_id` and `user_email` labels, creating massive time-series cardinality.

**Task:** fix the metric while preserving detailed investigative capability.

**Hint:** bounded metric labels, granular correlation in separate logs/audits, error-category dashboards, sampled tracing where appropriate; never expose raw emails.

### Exercise J — Incompatible Rollback

Collector v2 understands `role.change.committed` v3, whereas rolled-back collector v1 drops tenant scope and misreads outcome.

**Task:** propose compatibility tests and rollback decisions.

**Hint:** mixed-version matrix, unknown-schema quarantine, never downgrade security semantics; fix-forward or maintain consumer compatibility.

### Exercise K — Green Dashboard with Zero Audits

The outbox relay stops sending while both app and collector report health 200; no alert fires because the collector tracks only HTTP errors.

**Task:** design end-to-end detection.

**Hint:** monitor outbox pending age, producer heartbeats, authoritative transaction-to-event reconciliation, ingest lag, and alert-routing tests.

### Exercise L — Overly Broad Audit Viewer Role

Every developer can query all customer audits for debugging, including IPs and activity histories.

**Task:** design least-privilege querying.

**Hint:** role-based filtered views, tenant/project scopes, access approvals, masking, querying audits, retention, and restricted forensic channels.

## 41. Conclusion

**Adding audit and observability** is integral to security refactoring, not decorative dashboarding. A legacy system becomes truly verifiable only when it answers **who acted**, **on which resource**, **under what authorization**, **what committed**, **what external effects occurred**, and **whether missing or inaccurate evidence gets caught**.

A solid roadmap begins with **assets, trust boundaries, critical actions, and an event catalog**, then standardizes structured logs/metrics/traces, places audits at semantically sound points, and adds durable storage and reconciliation where appropriate. Audit data itself requires authorization, retention, minimization, and integrity controls; traces or logs never replace authorization or domain auditing.

By improving in vertical slices and testing happy paths, denials, transaction rollbacks, queue retries, collector outages, and rollbacks, engineering teams can **raise visibility and accountability without destabilizing a running system**. That is how least privilege, defense in depth, and fail-safe design become evidenced commitments during legacy modernization.
