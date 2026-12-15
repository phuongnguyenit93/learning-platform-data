# Audit Requirements: Specifying, Verifying, and Maintaining Evidence-Backed Security Trails

## 1. Why must auditing become a security requirement?

Suppose an enterprise uses a multi-tenant HR system. An employee reports their payroll bank account was changed; the security team needs to know **which user or workload made the change, on which record, when, with what privileges, what the outcome was, and which login session or approval it linked to**. If the system records only `request completed in 43 ms`, investigators cannot determine whether a sensitive modification happened legitimately.

Conversely, if the application logs every full request/response, bearer token, and payroll table to "ensure complete auditing", the audit store itself becomes a severe data-leak vector. If administrators can edit or delete events recording their own actions, the remaining trail cannot be trusted. If logs stay solely on a compromised host, having logs still does not guarantee post-incident investigation.

An **audit requirement** is a security requirement specifying **which events a system must record, what attributes they must include, how accuracy, integrity, confidentiality, availability, retention, and searchability are guaranteed, and verification criteria**. It turns "need audit logs" into conditions that **can be tested and concluded with evidence**.

In the **Security requirements** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely having logs, but **building an evidence-based evaluation that the system meets security objectives**, from identifying risks and control objectives to designing requirements, implementing, testing, auditing, remediating findings, and maintaining continuous security assurance in development and operations.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish audit trails, security event logs, application logs, telemetry, and audit reports.
2. Build an **event catalog** by asset, risk, action, and sensitivity, avoiding under-logging or over-logging.
3. Write requirements with IDs, scopes, trigger conditions, minimal fields, pass/fail criteria, owners, and evidence.
4. Design trails with trustworthy actor/resource/tenant/action/outcome/context, time synchronization, and correlation.
5. Verify collection, integrity, access controls, retention, search, monitoring, and resilience of audit systems.
6. Distinguish "an event was emitted" from "the event is durably stored, retrievable, and usable in investigations".
7. Evaluate findings, remediation, retests, and residual risks using evidence bound to versions/environments.

> **Obligation scope:** how long records are kept, which event classes are mandatory, access and disclosure rights, and evidence preservation levels can vary by law, contract, policy, and domain. Quantitative figures/quotas in this lesson are **examples for practicing requirement authoring**, not mandatory durations or standards for every organization. In real usage, record the legal/policy basis and the confirming authority.

## 2. Distinguishing audit, logging, observability, and monitoring

| Component | Primary purpose | Example | Why it does not replace the others |
| --- | --- | --- | --- |
| **Audit trail** | Trace critical activities and accountability on resources. | Who changed payroll permissions; safe before/after state values. | Does not automatically detect and respond to anomalies. |
| **Security event log** | Record security-significant events. | Failed logins, privilege elevation, rejected tokens, key policy changes. | Insufficient to prove all business changes without an event catalog. |
| **Application/diagnostic log** | Explain program behavior and errors. | Exception types, request IDs, retry counts. | Debug lines often lack trustworthy actor, resource, and outcome. |
| **Metrics/traces** | Measure performance and diagnose operational causes. | API latency, inter-service traces, error rates. | Technical telemetry may be sampled and omit critical audit actions. |
| **Monitoring/detection** | Analyze signals to detect and alert. | Unusual burst of sensitive exports in a short window. | Needs trustworthy log sources; an alert does not prove all events are stored. |
| **Audit/assessment report** | Conclude control effectiveness from evidence. | Cross-tenant access tests emit deny events and are searchable. | Report documents do not prove long-term runtime state. |

**Audit trails are event evidence; security assurance evaluates whether audit controls work properly.** One event can serve multiple purposes: incident response, fraud analysis, approval proof, unauthorized access detection, or entitlement reviews. Yet **development debug logs** should not be mixed indiscriminately into **protected audit data** without policy.

### 2.1. Auditing does not mean unlimited workforce surveillance

Record only the fields and events needed for defined objectives/risks or obligations; obey applicable access, notice, classification, and retention rules. "Collect everything everyone does forever" is poor audit practice: it increases privacy risk, costs, and exposure if the log store is breached.

### 2.2. Auditing requires both successes and failures

A **denied** sensitive access event can be crucial for detecting scanning, BOLA/IDOR, or misuse, yet a **successful** state-changing operation also requires auditing for accountability. Logging only failures hides who changed the payroll destination. Logging only successes hides repeated authorization probing.

## 3. Starting from the threat model and assets requiring accountability

Before listing hundreds of events, answer:

- **Which assets/data** need protection: payroll, employee records, exports, keys, IAM configs, audit stores?
- **Which actions** cause harm: sensitive reads, bulk exports, payment destination edits, privilege grants, record deletion, policy changes?
- **Who or what** can execute them: users, admins, vendors, applications, service accounts, jobs/automation?
- **Which trust boundaries** require observation: API gateway, backend, queue, database, cloud IAM, storage, third parties?
- **Which investigative questions** must be answered post-incident: who requested, who approved, was it committed, did resources change, where was data sent?
- **What retention period** and evidence protection levels are required, and from which authoritative basis?
- **Which failure modes** could blind the trail: disabled agents, broken queues, clock skew, overflow, parser errors, network outages, forged actors, log deletion?

### 3.1. Threat-to-audit mapping

| Risk ID | Scenario | Investigative question audit must answer | Candidate event/control |
| --- | --- | --- | --- |
| **R-AUD-01** | Tenant A user tries downloading tenant B records. | Who called, which resource/tenant, what was the authz decision? | `data.access.denied`, check authoritative tenant. |
| **R-AUD-02** | Privileged user exports payroll in bulk. | Who initiated, which dataset/volume, was it approved? | `data.export.requested/completed/failed`. |
| **R-AUD-03** | Payout account changed without authorization. | Who modified, when, committed outcome, approval, and safe old/new refs? | `payroll.destination.changed`. |
| **R-AUD-04** | Admin grants themselves sensitive read rights. | Who granted, to whom, what role/scope, why, when effective? | `privilege.grant.changed` and approval ref. |
| **R-AUD-05** | Service credential/KMS key used anomalously. | Which identity used the key, what operation, outcome, and origin? | `credential.used`, `key.policy.changed` per integration. |
| **R-AUD-06** | Data objects deleted or improperly restored. | Who requested, which job ran, which objects affected, final state? | `data.delete.requested/completed`, `backup.restore.executed`. |
| **R-AUD-07** | Attacker deletes or disrupts auditing. | Were collectors disabled, policies altered, retention cut, audit exported? | `audit.config.changed`, collector health, access audit. |
| **R-AUD-08** | Background job sends data to a new recipient. | Which job/workload, approved destination, outcome, release? | `integration.transfer.completed/denied`. |

### 3.2. Do not invent events just because names sound security-related

Logging `user_clicked_button` may not help investigations: clicks can happen before requests reach the backend, lack authoritative resources, or omit committed outcomes. For sensitive business changes, emit events at **trust boundaries observing actual outcomes**, not just in UIs.

At the same time, **there is no need to audit every read of a public static file** if it serves no defined objective or requirement. Granularity must derive from classification and risk.

## 4. Building an event catalog with stable semantics

An **event catalog** defines which event types must be emitted, their behavioral triggers, sources of truth, minimal fields, and verification criteria. Each event needs a name/version and schema owner so teams do not arbitrarily change meanings.

### 4.1. Common event categories

| Category | Example events | Distinctions to preserve |
| --- | --- | --- |
| **Identity/authentication** | Login success/failure, MFA challenge, recovery, credential revocation. | Authentication success does not equal authorization success. |
| **Authorization/access** | Sensitive read/export allow/deny, object-level policy denial. | Accurate principal, tenant, and resource; avoid logging entire payloads. |
| **Privilege/lifecycle** | Add/remove roles, admin elevation, service permission change, leaver disable. | Actor changing rights and principal receiving rights are two separate entities. |
| **Data change** | Update payment destination, change classification, delete/restore. | Requested vs. committed vs. failed/reverted. |
| **Export/sharing** | Report generated, file downloaded, partner transfer completed/failed. | Creating an export differs from downloading it; issuing a link differs from actual download. |
| **Configuration/control plane** | Policy changed, logging disabled, retention changed, KMS key grant changed. | Who actually changed effective policy/config and whether approved. |
| **Security operations** | Detection alerts, containment, quarantine, incident actions. | An alert does not prove an incident is confirmed or contained. |
| **Reliability/audit service** | Collector down, ingest lag, rejected events, retention job failed. | Proves the audit system remains observable. |

### 4.2. Specifying one event: `payroll.destination.changed`

| Attribute | Illustrative specification |
| --- | --- |
| Trigger | Transaction modifying payroll destination account **has committed**. |
| Source of truth | Backend business transaction/service; never client-asserted success. |
| Actor | Authenticated principal; if executed by a service, log workload and initiating source. |
| Target | Normalized employee/account reference; tenant from authoritative data. |
| Action/outcome | `payroll.destination.change` / `success`; error/denied events use separate types. |
| Context | Commit timestamp, request/correlation ID, approval/change ID where needed. |
| Data minimization | Never log raw account numbers; use references/tokens and changed-field indicators. |
| Delivery | Durable strategy across crashes/retries and missing-event detection. |
| Consumer | Access-controlled audit store; fraud monitoring rules if applicable. |
| Retention | Per approved retention schedule/basis for this audit data. |
| Acceptance | Test success/rollback/concurrent updates and retrieve events by transaction ref. |

### 4.3. Designing event names and schema versions

Choose clear business-meaningful names like `access.denied`, `payroll.destination.changed`, `privileged.session.activated`. Avoid vague names like `event42`, `task_done`, or `audit_success`.

Version schemas so consumers recognize changes to required fields, enums, and semantics. Distinguish **formatting changes** from **semantic changes**; never reuse an old name for a different action and break multi-year audit queries.

## 5. Mandatory data fields of an audit event

An event with investigative value must answer **who, did what, to what, where, when, with what outcome, and why the system trusts that information**.

| Illustrative field | Trusted source and role | Security note |
| --- | --- | --- |
| `event_id` | Unique ID from event producer or outbox. | Useful for idempotency/dedup on retries. |
| `event_type`, `schema_version` | Event catalog and release. | Never alter semantics without versioning. |
| `occurred_at` | Business event timestamp at source, normalized timezone. | May differ from ingestion time. |
| `observed_at` / `ingested_at` | Timestamp collector received/stored event. | Measures delay and detects late events. |
| `actor_id`, `actor_type` | Authenticated identity or workload identity. | Never trust unverified caller-sent claims. |
| `initiator_id` / `on_behalf_of` | Person/system initiating job chain/delegation. | Separates requester from executing service. |
| `tenant_id` | Authoritative membership/resource context. | Never rely solely on client tenant headers. |
| `resource_type`, `resource_id` | Specific affected object. | Avoid embedding full sensitive data inside IDs. |
| `action` | Operation such as read/export/approve/update/delete. | Must reflect the evaluated action. |
| `outcome` | `allowed`, `denied`, `committed`, `failed`, `rolled_back` per semantics. | Never log "success" if transaction has not committed. |
| `reason_code` / `policy_ref` | Backend/policy engine decision. | Informative for investigation without leaking secrets. |
| `request_id`, `correlation_id` | Context linking steps from API to jobs and storage. | Cross-service investigation; do not confuse with identity. |
| `session_ref` / `device_ref` | Controlled reference when needed. | Avoid storing raw tokens/session cookies. |
| `approval_ref` / `change_ref` | Proof for actions requiring approval. | Never assume a ticket ID implies valid approval. |
| `source_service`, `source_version` | Producer and build/version. | Supports verifying event origin and drift. |
| `integrity_ref` / `delivery_status` | Storage metadata, signatures/digests, or pipeline state where suitable. | Digest alone does not prove original event accuracy. |

### 5.1. Not every field is mandatory for every event

For instance, `device_ref` may not exist for batch tasks; `approval_ref` is unnecessary for routine reads. The **event catalog** must define **required/optional/forbidden fields per event type**. Unapplicable fields should have justification rather than forcing producers to emit dummy values just to "pass schema".

### 5.2. Data to exclude from auditing

Never log passwords, bearer/access/refresh tokens, private keys, plaintext DEKs/KEKs, OTP codes, session cookies, full card numbers, raw payroll/medical records, or full request bodies unless strictly justified with specialized controls. An event needs only a protected `employee_id` and `field_changed=payment_destination` rather than old/new bank account numbers.

If personal data is strictly required for investigations, apply **minimization, access controls, transit/storage protection, retention, and reviews**; use pseudonyms or controlled hashes where objectives allow, while considering re-identification risks.

### 5.3. Actors and resources require authoritative sources

Never log `actor=admin` from a client-sent `X-User` header. Actors must come from verified security contexts; resource tenants from trusted records, not merely path parameters. For a job acting on a user's behalf, record both the **executing service** and the **requesting user or workflow** where evidenced.

## 6. Event semantics: accuracy, timing, ordering, and correlation

### 6.1. Requested, authorized, committed, and delivered are four distinct states

A request to "change payroll bank account" can be:

1. **Requested** by the client.
2. **Identity/permission-verified** or denied by the backend.
3. Processed, **committed**, or rolled back by the database.
4. Emitted as an event, **received by the collector**, stored, and indexed.

Step 1 must never be called "succeeded" before Step 3 occurs. Similarly, HTTP 200 does not prove a batch job finished or a partner actually received a file. Event catalogs need clear vocabulary like `operation.requested`, `operation.denied`, `operation.committed`, `operation.failed`, `transfer.delivered`, tied to corresponding verification sources.

**Example:** a controller returns 202 Accepted because it enqueued an export job. `data.export.requested` is accurate; `data.export.completed` is valid only after the worker builds the file. `data.export.downloaded` fits only when actual file download is evidenced per system semantics, not merely because a link was issued.

### 6.2. Timestamps must be meaningful

Common timestamps include:

- `occurred_at`: when behavior occurred at the producer or transaction commit time.
- `recorded_at`: when the event was durably persisted at producer/outbox if used.
- `ingested_at`: when the collector received and processed it.
- `indexed_at`: when it became queryable in search systems.

Use unambiguous timezones, usually UTC, with suitable precision and monitored clock synchronization. Set specific latency/skew expectations **per approved SLO**. Never treat event timestamps as trustworthy if host clocks drift, users can spoof sources, or systems lack time correlation rules.

### 6.3. Ordering is not strictly guaranteed

In microservices, events across producers do not necessarily arrive in chronological order. Queue retries, network delays, clock skew, and ingestion lag can reorder events. Designs should use **transaction IDs, aggregate versions/sequences, correlation IDs, and event IDs** when exact ordering on an object matters.

Do not assume "row two in the dashboard happened after row one" without understanding timestamp and ordering semantics. When investigating privilege grant → export → revoke sequences, examine **source events, versions, and propagation lag**.

### 6.4. Correlation does not imply causation

A `correlation_id` links steps of one request or job; two events sharing an ID do not prove action B was authorized by A. You may also need **approval references, policy decisions, actor delegation, and transaction relationships**. Correlation IDs should not contain PII or secrets.

### 6.5. Stable error reason codes

`denied` outcomes should carry standardized reasons (e.g., `TENANT_MISMATCH`, `ROLE_MISSING`, or `DEVICE_UNTRUSTED`) without leaking internal logic to clients if risky. Internal events can retain reason codes under proper access controls; external API responses can return generic error codes. Never emit stack traces containing passwords/tokens into events.

## 7. How to write a verifiable audit requirement

A good requirement does not stop at "The system shall log all security events." Decompose it:

> **[In which scope] [which component] must record which event when which condition occurs, with which fields, from which trusted sources, within what timeframe, how protected/queried, and confirmed by which test.**

### 7.1. Standardized requirement template

| Field | Meaning |
| --- | --- |
| **Requirement ID/version** | Stable identifier avoiding silent semantic shifts. |
| **Risk/control objective refs** | Risks and security objectives addressed. |
| **Scope/assets/flows** | APIs, jobs, tenants, production, cloud control plane, specific data. |
| **Event triggers** | Success, deny, failure, role change, export, config change… |
| **Required/forbidden fields** | Actor/resource/action/outcome/correlation; exclude secrets. |
| **Trust source** | Whether fields come from auth context, DB, IdP, control plane, etc. |
| **Quality & delivery** | Maximum latency, completeness, duplicate/order semantics, failure behavior. |
| **Protection & retention** | IAM, encryption, anti-tamper, storage, lifecycle, reviews, exceptions. |
| **Verification** | Test IDs, expected/actual, and sufficient evidence to conclude. |
| **Owner & change triggers** | Accountability and reassessment conditions. |

### 7.2. From vague to testable requirement

**Vague:** "The application must log all important actions."

**Concrete:** "For every payroll destination modification request via APIs in release X, the backend must emit event `payroll.destination.changed` upon transaction commit; the event contains event ID, server timestamp, verified actor, DB-sourced tenant/resource references, request/transaction reference, action, outcome, source version, and approval reference where required. It must not contain full bank account numbers or tokens. Events must be delivered/stored via the approved durable mechanism and be retrievable by ID within the policy retention period."

**Acceptance:** use synthetic data to run success, denied, and rollback cases; verify content, durability, searchability, log access controls, and absence of forbidden fields. Confirm on the in-scope build/environment, not merely a unit test of an event builder function.

### 7.3. SLOs and thresholds require approval

Measurable indicators include commit-to-searchable latency, clock skew, emit/ingest success rates, collector outage detection time, search retention, or investigation turnaround. Do not impose one fixed threshold across all data/event groups: base them on **risk, system capacity, obligations, and urgency**. Once approved, embed exact figures into acceptance tests.

### 7.4. Separate requirements by nature

- **Functional audit requirements:** which events must be emitted and their schemas.
- **Security requirements for auditing:** who can read/edit/delete; integrity, confidentiality, source authenticity.
- **Reliability/nonfunctional requirements:** delivery, latency, availability, dedup, backups, and search.
- **Operational requirements:** pipeline monitoring, alerts, reviews, investigations, retention, and incident response.
- **Governance requirements:** owners, data classification, policy reviews, audit access approvals, and exceptions.

Separating categories prevents marking a requirement "passed" while an essential property still fails.

## 8. Sample requirement set for an application with sensitive data

The requirements below are **templates for tailoring and approval**, not a mandatory off-the-shelf checklist. Quantitative terms like "within approved bounds" must be concretized in the organization's baseline and test plan.

| Requirement ID | Requirement and scope | Acceptance criteria/evidence |
| --- | --- | --- |
| **AUD-REQ-01 Event coverage** | Every action in the approved event catalog must emit an event when triggered. | Reconcile catalog ↔ entry points; positive/negative/batch tests emit matching events. |
| **AUD-REQ-02 Trusted actor** | Actor, tenant, and resource references must originate from verified sources. | Test forged headers/tenants/actors; events still record authoritative sources. |
| **AUD-REQ-03 Event semantics** | Events distinguish requested, denied, committed, failed, and rolled back. | Test transaction success/rollback and async job completion; no false successes. |
| **AUD-REQ-04 Minimal schema** | Events must include ID, type/version, time, actor, action, resource, outcome, and correlation where applicable. | Schema contract tests and per-event required-field checks. |
| **AUD-REQ-05 No secrets** | Logs contain no secrets or out-of-purpose data. | Inject synthetic marker/test tokens; scan structured fields, exception paths, traces. |
| **AUD-REQ-06 Durable capture** | Critical events must be stored/delivered per design without silent loss on crashes/retries. | Outbox/queue tests, fault injection, source-to-sink reconciliation. |
| **AUD-REQ-07 Ingestion latency** | Events must be searchable within approved latency bounds by class. | Measure occurred/recorded/ingested/indexed, percentile stats, and exceptions. |
| **AUD-REQ-08 Time reliability** | Clocks/timestamp sources and event ordering must follow verified rules. | Clock sync monitoring, skew/out-of-order tests, and ordering refs. |
| **AUD-REQ-09 Access control** | Only authorized roles/personnel may query/export audit logs; separate admin from audit access. | Effective grants, negative access tests, privileged reviews. |
| **AUD-REQ-10 Tamper resistance** | Unauthorized event modification/deletion must be prevented or detectable per target assurance. | IAM/retention policies, integrity checks, unauthorized modify/delete tests. |
| **AUD-REQ-11 Source authenticity** | Audit events must identify emitting systems, and forged sources must not ingest as trusted. | Producer auth, credential rotation, spoof/replay tests. |
| **AUD-REQ-12 Resilience** | Collector/downstream failures must not silently drop critical events. | Queue/buffer limits, failure modes, retry/DLQ, alerts, and recovery tests. |
| **AUD-REQ-13 Retention** | Retain, restrict access, and delete/hold per retention schedule and applicable obligations. | Rule config, oldest/newest samples, expiry/hold/deletion verification. |
| **AUD-REQ-14 Search & retrieval** | Authorized users can search and extract accurate investigative data within scope. | Search by actor/resource/time/correlation, completeness checks, export audit. |
| **AUD-REQ-15 Audit the auditors** | Accessing, exporting, and modifying audit store configs must itself be audited per policy. | Admin/read/export/change event-to-store tests and alert rules. |
| **AUD-REQ-16 Health monitoring** | Log loss, lag, drops, parse errors, and storage saturation must be detected/escalated. | Synthetic canaries, alert-to-triage-to-response, and fault injection. |
| **AUD-REQ-17 Cross-service trace** | Critical events can link requests, jobs, storage, and policy decisions. | Cross-API/queue/worker correlation tests, actor delegation checks. |
| **AUD-REQ-18 Tenant isolation** | Tenants cannot read another tenant's logs; admin scopes are bounded. | API/dashboard/export negative tests and per-tenant queries. |
| **AUD-REQ-19 Release change** | Schema/event catalog changes must be versioned, reviewed, and regression tested. | Schema diffs, consumer compatibility tests, deployment/runtime verification. |
| **AUD-REQ-20 Evidence lifecycle** | Audit artifacts used for assessments have sources, timestamps, scopes, integrity, and reviewers. | Evidence manifest, protected storage, retests, and retention refs. |

### 8.1. Prioritizing by consequence

Not every event requires identical durability. **Changing a payout account** or **granting admin privileges** demands stricter transaction/delivery handling than debug logs. Performance telemetry may accept sampling, yet if the event catalog mandates auditing every sensitive data export, sampling could violate that requirement.

### 8.2. Two-way acceptance criteria

Besides verifying accurate events are emitted, verify **inaccurate events are not emitted**. For example, rolled-back transactions emit no `change.committed`; failed downloads log no `download.completed`; user A cannot emit an actor-B event by altering headers. False positives erode audit credibility just as badly as missing events.

## 9. Audit architecture: from business event to searchable evidence

An audit architecture may consist of **source service → local durable record/outbox → event broker/collector → validation/normalization → protected audit store/index → monitoring/search/evidence**. Depending on risk and infrastructure, not every system uses all pieces; what matters is clarifying commit points, retries, data-loss bounds, and integrity.

```mermaid
flowchart LR
    U["User / workload request"] --> API["API + authorization"]
    API --> DB[("Business DB transaction")]
    DB --> OUT[("Transactional audit outbox")]
    OUT --> PUB["Publisher / broker"]
    PUB --> VAL["Authenticated collector + schema validation"]
    VAL --> STORE[("Protected audit store")]
    STORE --> IDX["Search / investigation"]
    STORE --> DET["Detection / alerts"]
    IDX --> EVI["Assurance evidence package"]
    API --> DENY["Denied-request event path"]
    DENY --> VAL
    OUT --> HEALTH["Backlog / retry / DLQ monitoring"]
    PUB --> HEALTH
    VAL --> HEALTH
    HEALTH --> DET
```

The diagram depicts an **illustrative architecture**: committed transactions can use an outbox in the same transaction to avoid "business change succeeded, audit missed." Denied requests **lacking a business transaction** need a separate emission path with commensurate durability. Both paths require explicit event semantics and failure handling.

### 9.1. Why not just call a logger in the controller?

A controller might call `logger.info("updated")` and then the database commit fails, creating a false success. Or the database commits and the app crashes before shipping the log, losing the event. Logging post-commit improves accuracy yet still leaves a crash window. **Transactional outbox** reduces inconsistency by writing business data and the event record inside the same transaction.

Outboxes are not free: they require publishers, retries, delivery status, deduplication, backlog monitoring, retention, and preventing excess event bloat. Systems using event streaming/CDC must likewise inspect **sources of truth, filtering, authorization, and schema semantics**.

### 9.2. Separating audit operations from application privileges where appropriate

If an attacker compromising an app host can delete all local logs, the evidence chain is weak. Shipping events to a privilege-separated store with risk-appropriate access policies and anti-tamper controls improves forensic readiness. Yet the central store still needs **strict permissions, key management, source verification, access auditing, and backups/availability**.

### 9.3. Do not use sampled tracing as a mandatory audit source

Distributed tracing typically samples to cut costs; it helps correlation yet does not guarantee 100% capture of critical events. If `AUD-REQ-01` requires recording every privilege change, the audit source must satisfy that requirement **independently of tracing sampling decisions**.

## 10. Completeness: loss, duplicates, retries, and reconciliation

### 10.1. "Zero log loss" must be specified within a failure model

In distributed systems, promising "exactly once end-to-end" can hide difficult assumptions. Architectures often choose **at-least-once delivery** for critical events and use `event_id` to detect/deduplicate at the receiver. Verify behavior under producer crashes, queue retries, network partitions, collector restarts, and consumer lag.

An event delivered twice does not mean data was modified twice. Without event IDs and transaction correlation, reviewers may miscount changes. Conversely, overly aggressive deduplication based solely on same actor/resource within one minute could drop **two legitimate operations**.

### 10.2. Delivery states to monitor

| Point | How can it fail? | Evidence |
| --- | --- | --- |
| Business commit | Transaction rolls back yet event claims committed. | Atomicity/transaction tests. |
| Outbox write | Business record exists yet event record is missing. | Database transaction consistency test. |
| Publisher | Crashes after send before ack, emitting duplicate. | Retry/idempotency test, producer state. |
| Broker | Messages expire, backlog builds, or permission fails. | Metrics, DLQ, broker policy, and fault tests. |
| Collector/parser | Unknown schema, events dropped or fields stripped. | Reject counters, quarantine/DLQ, and alerts. |
| Storage/index | Persisted durably yet unindexed and unsearchable. | Stored-vs.-indexed reconciliation and latency. |
| Query/export | Wrong range/timezone/tenant query; exports miss events. | Query completeness tests against known event sets. |

### 10.3. Source-to-sink reconciliation

A strong verification generates **N actions with known IDs/transaction refs** and confirms **N expected logical events** are durably stored and retrievable; physical duplicates are identified accurately without dropping real events. At scale, reconcile via partitions, event sequences, source counts, or watermarks while disclosing bounds and observation windows.

Do not conclude "100% logging rate" from counts observed by the collector itself, since a collector cannot count events that never reached it. **Reconcile emitters with receivers**, use synthetic canaries, and monitor health metrics.

### 10.4. When the collector is unavailable

Depending on event type and impact, systems may **hold transactions**, **write to a durable outbox**, **block sensitive actions**, or use bounded buffering. Pre-define behavior by risk/availability, measure capacity/lag, alert near thresholds, and test recovery. Never fail open by default or buffer unboundedly in memory where process restarts silently wipe events.

## 11. Integrity, tamper resistance, and audit event provenance

An audit store helps investigators only when they have grounds to trust events were not modified, deleted, or forged outside authorized processes. No single "immutable" toggle guarantees the integrity of the **entire chain** from business action to evidence.

### 11.1. Integrity layers

| Layer | Threat | Control and verification |
| --- | --- | --- |
| **Event source** | Caller spoofs actor, alters outcome, or injects fake events. | Producer authentication, trusted metadata, schemas/allowlists, spoof tests. |
| **Transport** | Events altered, swapped, replayed, or misrouted. | Authenticated transport, producer identity, replay/dedup policies. |
| **Broker/collector** | Broad rights allow dropping, rewriting, or bypassing events. | Least privilege, monitoring, rejected-event queues, config change audits. |
| **Storage** | Admins/apps edit/delete logs to cover tracks. | Privilege separation, append-oriented/WORM/object lock where suitable, integrity verification. |
| **Search/index** | Indexing errs, filters hide events, or altered copies return. | Compare durable store vs. index, query tests, output restrictions. |
| **Export/evidence** | Excerpts altered post-export. | Provenance, timestamps, digests/signatures if suitable, chain of custody. |

### 11.2. Scope of append-only, immutable, and WORM

Append-only or write-once-read-many (WORM) controls make modifying/deleting persisted records difficult, especially when retention/locks are governed by an independent privilege domain. Still, ask:

- Was the event **accurately constructed** before immutable write?
- Who can change storage configs, retention periods, keys, clocks, and policies?
- Can anyone bypass the collector or inject fake events straight into the store?
- Can privileged roles turn off logging prior to sensitive events?
- Do index copies or exports share equivalent protection?
- Do lock durations align with deletion/retention obligations?

**"Immutable storage" does not mean "infallible truth".** An event recording the wrong actor is preserved wrongly forever. Combine **source authenticity, completeness, integrity, reconciliation, and governance**.

### 11.3. Hashes, signatures, and chain of custody

Digests, signatures, or hash chains can help detect tampering after a trusted evidence-creation milestone. They do not prove all events were emitted or accurate if the emitter itself was compromised. For credible investigations, record:

1. Source, collector, policy, and collection timestamp.
2. Event set, filters/queries, timeframe, and version.
3. Collector, recipient, handoff time, and processing purpose.
4. Protections on originals, analysis copies, and access history.
5. Appropriate integrity checksums and re-verification procedures.

When events span multiple stores, identify **which copy is the authoritative durable source**. Do not allow whoever can edit audit data to also unilaterally certify exported copies as "untampered" without independent controls when risk demands.

### 11.4. Auditing actions on the audit system itself

Bulk reads/exports, retention edits, disabling agents, modifying parsers, adding grants, deleting indices, or changing policies must generate audit trails and risk-appropriate alerts. If one admin can edit logs and erase the trail of editing logs within the same privilege domain, **separate responsibilities/write paths into another protection domain** or apply independent monitoring.

## 12. Protecting confidentiality and privacy of audit data

Audit stores often hold **highly sensitive data**: action histories, identities, existing resource IDs, network addresses, failed access patterns, personal associations, or incident indicators. Aggregating queries across events can expose workflows and user behavior even when individual events look sparse.

### 12.1. Minimization and redaction principles

- Record only data needed to reconstruct actions and conclude risks.
- Use opaque references instead of raw payloads; restrict access to mapping stores for re-linking.
- Never log passwords, tokens, session cookies, OTPs, keys, or raw financial/health records.
- Review exception stack traces, headers, query parameters, request-body logging, and crash dumps.
- Avoid putting PII in labels/metrics with different retention than audits.
- If IPs/device refs are needed, define purpose, source, access rights, and retention explicitly.

**Never trade personal data safety for audit "granularity".** A payout change event can log changed field type, transaction ref, and resource ref; if values must be compared during investigation, inspect business records through separate authorized workflows.

### 12.2. Audit read and export permissions

| Illustrative role | Necessary rights | Rights to avoid or restrict |
| --- | --- | --- |
| Security analyst | Search events within incident scope, view needed fields, open cases. | Exporting all tenants or reading unrelated data. |
| Application owner | View events related to owned services and operations. | Viewing all users' sensitive history or editing originals. |
| Authorized auditor | Query/extract per approved audit scope. | Modifying events or altering retention. |
| Platform operator | Operate pipeline, view health/status, manage permitted configs. | Reading plaintext audit payloads needlessly or deleting trails. |
| Incident responder | Emergency case-scoped access with ticket/expiry. | Long-lived unreviewed access post-incident. |
| Data/privacy steward | Review retention, purpose, rights, and audit data handling. | Not automatically granted full incident detail reads. |

Enforce **least privilege, tenant isolation, JIT/approvals when needed, access reviews, and audit-the-auditor**. Dashboards may mask fields while export APIs dump full records; test both.

### 12.3. Encryption and key management

In-scope audit data must be encrypted in transit and at rest per approved baselines. KMS/key permissions, rotation, backup/restore, and decryption rights require the same scrutiny as other sensitive assets. Encryption **does not replace query authorization or anomalous audit-access detection**.

### 12.4. Balancing personal data rights and obligations

Retention, access/correction/deletion requests, or processing restrictions for audit data may require balancing **legal obligations, investigations, evidence preservation, security, and privacy** within applicable scope. Never assume audit logs must always be deleted immediately on request or retained forever. Make justified, reviewed decisions while staying transparent about processing limits.

## 13. Resilience: what happens when the audit pipeline fails?

Practical audit requirements must specify **what happens when the logging service is unavailable**, not just normal operations.

### 13.1. Failure modes

| Incident | Consequence | Verification criteria |
| --- | --- | --- |
| Collector/broker disconnected | Events fail to reach sink, backlog grows. | Durable buffer/outbox, retries, lag/capacity alerts. |
| Collector restarts repeatedly | Reordering or duplicates. | Reconciliation by event ID; no logical event loss. |
| Parse/schema failure | Events silently dropped. | Quarantine/DLQ, reject counters, assigned owner. |
| Audit storage full | Cannot persist/index events. | Capacity alerts, retention/quota plan, failure behavior. |
| Clock skew/time source failure | Corrupted timelines and investigations. | Clock-health alerts, event-time semantics, correlation. |
| KMS/key access error | Cannot write/read or restore audit logs. | Recovery tests, key dependency inventory, valid fallbacks. |
| Privileged actor disables logging | Coverage lost after config change. | Config monitoring, independent control-plane alerts/audits. |
| SIEM disconnected | Events in store yet no detections. | Store-vs.-SIEM lag monitoring, detection recovery drills. |
| Event flood/DoS | Drops, producer bottlenecks, cost spikes. | Rate/priority controls, capacity, backpressure, threat-mode tests. |

### 13.2. Define failure behavior per transaction class

For high-consequence actions like **granting admin privileges, changing payout destinations, or deleting sensitive data**, organizations may require **aborting commits if durable audit trails cannot be written**. Transactional outboxes can implement this. Less critical events may tolerate durable local buffering with lag/capacity limits.

Every choice carries **availability vs. completeness** trade-offs. An API synchronously coupled to a remote audit service can halt during collector outages; designs must define conditions, thresholds, retries, degraded modes, and ownership. Avoid blindly mandating "always fail closed" for every action without assessing business safety, yet never let sensitive actions silently drop audit evidence.

### 13.3. Avoiding feedback loops during audit outages

If every failed audit send spawns a new audit event endlessly, the system can melt down. Use health metrics/counters, bounded operational logs, and separate collector alerting channels. Separate **durable business audit events** from **audit-system health signals** with appropriate fallback paths.

## 14. Retention, legal hold, and evidence retrieval

### 14.1. Retention requires an authoritative basis

Requirements must specify:

- **Event category** and storage purpose.
- **Data classification** of events/metadata.
- **Basis:** approved policy, obligation, or commitment.
- **Duration** or expiry conditions and start anchor.
- **Hot/warm/cold access** and query retrieval SLA when needed.
- **Encryption/key dependencies**, backups/replication, and permissions.
- **Deletion/expiry** across primaries, copies, indices, and exports.
- **Legal/investigation holds** where applicable, with owners, approvals, and release rules.

No single duration like "30 days", "90 days", or "7 years" fits every audit event and organization. Where exercises need numbers, label them **hypothetical internal examples** to be replaced by approved decisions before production.

### 14.2. Retention spans more than primary storage

Events may reside in collector buffers, brokers, hot indices, cold archives, SIEMs, export files, backups, and incident cases. Each copy has distinct purposes, permissions, and lifetimes. Data flows/inventories must identify **which copies persist after primary deletion**, why permitted, and how end-of-life is handled.

### 14.3. Legal holds and immutability

When valid preservation workflows apply, certain logs must be retained past normal expiration. Ensure:

1. Scope by event/time/tenant/case under authorized approval.
2. Protect originals, recording provenance and chain of custody.
3. Prevent unauthorized deletion, including automated lifecycle jobs.
4. Restrict access and track all exports/queries.
5. Re-evaluate hold release and return to normal retention rules.

Do not lock all audit data immutably forever if doing so violates policies or obligations; decisions must be justified and verifiable.

### 14.4. Searchability is a requirement property

Investigators need to query events by:

- Time window and time basis (`occurred_at` vs. `ingested_at`).
- Actor/subject or workload identity.
- Tenant, resource, action, outcome, event type.
- Request/transaction/correlation/approval ID.
- Source service, build/policy version.
- Finding, incident, or case reference where present.

A system storing logs that cannot retrieve the right events within business timeframes **does not fully meet audit objectives**. Test queries using synthetic datasets with **pre-defined expected results**, checking missing events, unexpected events, and cross-tenant leaks.

### 14.5. Audit exports require auditing too

Audit reports/exports can contain sensitive data. Apply authorization, masking, integrity/provenance, lifecycles, and export logging. Never email unencrypted dumps of raw audit records merely to prove logging works.

## 15. From logging to detection and response

Audit logs feed anomaly detection, yet **being stored does not mean being watched and acted upon**.

### 15.1. Verifiable detection chain

```mermaid
flowchart LR
    A["Security / business event"] --> B["Producer + durable capture"]
    B --> C["Collector + validated audit store"]
    C --> D["Rule / correlation / analytics"]
    D --> E["Alert + routed owner"]
    E --> F["Triage / case / incident"]
    F --> G["Containment + investigation"]
    G --> H["Review / tuning / retest"]
    C --> I["Protected evidence retrieval"]
    I --> F
```

### 15.2. Typical detection scenarios

| Scenario | Combined signals | Expected action |
| --- | --- | --- |
| Cross-tenant ID probing | Multiple cross-tenant `access.denied` events, same actor/session. | Risk-based alert, investigate object authorization and source. |
| Anomalous bulk export | Export far exceeding actor/tenant baseline or role norms. | Triage with owner, step-up/block/review per policy. |
| Privilege escalation | Sensitive role grant lacking valid approval. | Detect, check change records, and revoke if warranted. |
| Audit tampering | Logging disabled, retention shortened, store deletion attempt. | Independent alert and preserve evidence. |
| Credential compromise | Anomalous login + unusual token use/key grants. | Correlate identity/resource events and trigger incident response. |
| Unusual deletion or restore | Out-of-schedule bulk delete/restore or unusual actor. | Triage with business, isolate per playbook if needed. |

Rules should not rely solely on event names if producers might alter semantics unreviewed. Govern event catalog versions, sources, and trigger conditions alongside detection rules.

### 15.3. End-to-end testing

Emit **controlled test events**, confirm durable storage, rule firing, alert routing to the right team, responder triage capability, and response records. Measure **event → indexed → alert → triage → action** using trustworthy timestamps.

Also run negative tests: sub-threshold activity avoids unnecessary alert noise; sensitive fields are redacted; source outages do not show false "green". A successful alert test **does not prove all attacks will be caught**, only the tested chain within test scope.

### 15.4. Suspicious behavior may be an active incident

If audits reveal ongoing **unauthorized access, exfiltration, or privilege abuse**, responsible teams must evaluate triggering **incident response** and related obligations per approved workflows rather than waiting for periodic audits.

## 16. Auditing cloud, identity, keys, and configuration changes

Many high-risk actions happen outside application code: IAM edits, public bucket policies, KMS grants, IdP settings, or CI/CD pipelines. A requirement saying only "all APIs must audit" misses the **control plane**.

### 16.1. Cross-plane coverage

| Plane | Critical events | Evidence paths |
| --- | --- | --- |
| **Identity/IdP** | Account provision/disable, role/group edits, MFA resets, privileged auth. | IdP/admin audit APIs, event exports, and identity inventories. |
| **Cloud IAM** | Role grants/revokes, trust policy edits, service principal creation. | Cloud audit events, effective IAM policies, change records. |
| **KMS/HSM** | Key policy/grant edits, key disablement, usage anomalies where supported. | KMS event feeds and reconciled key-usage permissions. |
| **Storage** | Bucket public-policy edits, in-scope object access/export/deletion. | Storage access audits/resource policies/events, noting provider limits. |
| **Database** | Privileged access/grants, schema/security configs, sensitive access when required. | Database audits/configs and app resource events. |
| **CI/CD** | Pipeline definition edits, approvals, prod deploys, signing key usage. | VCS/change records, artifact provenance, and runner logs. |
| **Audit platform** | Logging config edits, retention edits, user log exports, storage ACL edits. | Audit-the-auditor, external protected events, reviews. |
| **Backup/DR** | Backup policy edits, restore starts/completions, vault permission edits. | Backup service events, approvals, and drill reports. |

### 16.2. Shared responsibility

Cloud providers emit control-plane audits yet **do not know business logic like "may tenant A read payroll record B?"**. Conversely, apps know object authorization yet may miss an admin granting public bucket access. Security assurance must reconcile **provider vs. customer responsibilities**, log sources, enablement controls, regions/scopes, retention, and actual evidence.

A vendor report saying "logging supported" does not prove logging is enabled across your tenants/accounts, all regions, all resource types, and all required actions.

### 16.3. Approvals and privilege changes

When events carry `approval_ref`, verify **genuine approval, matching scope, approver identity, timestamp, and active validity**. Tickets may exist while unapproved, expired, or scoped to another resource. Emergency/break-glass actions require activation events, bounds, post-review, and evidence.

## 17. Sample audit requirement and event contract in YAML

The YAML snippets below are **illustrative structures for learning requirements/evidence management**, not configurations directly endorsed by any external framework or standard. All IDs, service names, timestamps, quantitative targets, and evidence paths are hypothetical.

### 17.1. Verifiable requirement record

```yaml
requirement_id: "AUD-REQ-CHANGE-01"
version: "1.2"
title: "Audit committed payroll destination changes"
service: "SECURITY_SECURITY_ASSURANCE / HR SaaS example"
chapter: "Security requirements"
topic: "Audit requirements"
risk_refs: ["R-AUD-03", "R-AUD-07"]
control_refs: ["CTRL-AUD-EVENT-01", "CTRL-AUD-DURABLE-01"]
scope:
  environments: ["production", "staging-verification"]
  tenants: "All enabled tenants"
  entry_points: ["payroll-api", "payroll-admin-workflow"]
  data_classification: "restricted"
trigger:
  business_action: "change_payment_destination"
  event_when: "database_transaction_committed"
  event_type: "payroll.destination.changed"
  denied_event_type: "payroll.destination.change.denied"
  schema_version: "1"
fields:
  required:
    - "event_id"
    - "event_type"
    - "schema_version"
    - "occurred_at"
    - "actor_ref"
    - "actor_type"
    - "tenant_ref"
    - "resource_ref"
    - "action"
    - "outcome"
    - "transaction_ref"
    - "source_service"
    - "source_version"
  optional_when_applicable:
    - "approval_ref"
    - "correlation_ref"
    - "on_behalf_of_ref"
  forbidden:
    - "raw_bank_account"
    - "password"
    - "access_token"
    - "session_cookie"
trust_sources:
  actor: "server_verified_security_context"
  tenant: "authoritative_business_record"
  outcome: "transaction_commit_result"
delivery:
  method: "transactional_outbox_to_protected_store"
  at_least_once: true
  deduplication_key: "event_id"
  searchable_latency_slo_ref: "SLO-AUD-INGEST-HIGH"
security:
  access_policy_ref: "POL-AUD-ACCESS-01"
  retention_policy_ref: "RET-AUD-PAYROLL-01"
  tamper_control_ref: "CTRL-AUD-INTEGRITY-01"
acceptance:
  positive_tests: ["AUD-T01", "AUD-T04", "AUD-T06"]
  negative_tests: ["AUD-T02", "AUD-T03", "AUD-T08"]
  resilience_tests: ["AUD-T09", "AUD-T10"]
  expected: "Committed transaction emits one logical event; rollback emits no false commit; no silent loss on retry"
governance:
  business_owner_role: "Payroll product owner"
  control_owner_role: "Application security owner"
  verifier_role: "Security QA / independent reviewer"
  approval_ref: "DEC-AUD-REQ-01"
  review_triggers:
    - "New payroll entry point"
    - "Authorization or schema change"
    - "Audit pipeline outage or security incident"
```

**Note:** `at_least_once: true` states a delivery goal, not proof of attainment. `expected` merely describes criteria; tests must verify actual behavior and retrievability. `SLO-AUD-INGEST-HIGH` is an unquantified reference; production must link to an approved SLO target.

### 17.2. Sample event without real payroll data

```json
{
  "event_id": "evt-test-000421",
  "event_type": "payroll.destination.changed",
  "schema_version": "1",
  "occurred_at": "2026-11-28T03:30:12Z",
  "actor_ref": "test-user-payroll-01",
  "actor_type": "human",
  "tenant_ref": "tenant-test-A",
  "resource_ref": "employee-test-034",
  "action": "payroll.destination.change",
  "outcome": "committed",
  "transaction_ref": "txn-test-00982",
  "correlation_ref": "req-test-00421",
  "approval_ref": "approval-test-022",
  "field_changed": "payment_destination",
  "source_service": "payroll-service",
  "source_version": "build-test-124"
}
```

Real systems may require stronger authenticity than string IDs. Synthetic IDs are illustrative only. Never infer from example timestamps that real events occurred.

### 17.3. Schema evolution

When renaming `actor_ref` to `principal_id`, adding `on_behalf_of_ref`, or splitting `outcome` into finer states, version and preserve compatibility across collectors, detection rules, indices, queries, and legacy audit records. Test un-upgraded consumers to catch parse errors and dropped events.

## 18. Java example: recording audits via transactional outbox

The example illustrates an **architectural Java/Spring pattern**, not a standalone compilable module: repositories/entities, authenticated principals, data layers, serializers, and publishers are provided by the host system. The focus is persisting business records and **outbox events inside one transaction**, rather than sending events over the network mid-transaction and treating that send as durable commit.

```java
@Service
public class PayrollChangeService {
    private final EmployeeRepository employees;
    private final AuditOutboxRepository auditOutbox;
    private final AuthorizationService authorization;

    @Transactional
    public void changePaymentDestination(
            VerifiedPrincipal actor,
            UUID employeeId,
            VerifiedPaymentDestination newDestination,
            UUID approvedChangeId) {

        Employee employee = employees.findByIdForUpdate(employeeId)
                .orElseThrow(() -> new NotFoundException("Not found"));

        // Authoritative tenant/resource and verified actor are server-side.
        authorization.requirePermission(
                actor,
                employee.tenantId(),
                employee.id(),
                "payroll.destination.change");

        employee.setPaymentDestination(newDestination);
        employees.save(employee);

        // Same database transaction as employee update.
        // Never store the raw account number or credentials in audit.
        auditOutbox.save(AuditOutboxEvent.create(
                UUID.randomUUID(),
                "payroll.destination.changed",
                1,
                Instant.now(),
                actor.subjectRef(),
                employee.tenantId(),
                employee.id(),
                "payroll.destination.change",
                "committed",
                approvedChangeId));
    }
}
```

**Semantics:** on transaction commit, both business data and the outbox record exist; on rollback, both roll back. A separate publisher reads the outbox and ships to the audit pipeline with **retries, deduplication, delivery status, and monitoring**. The `committed` label reflects expected state upon commit; the event is not deemed delivered to the store until delivery evidence exists. Avoid post-commit non-transactional callbacks that can fail and drop events silently.

### 18.1. Denial paths differ from commit paths

If authorization denies before a data-writing transaction, `payroll.destination.change.denied` cannot rely on the rolled-back business transaction's outbox. A dedicated denial audit path with commensurate reliability and protection is needed while keeping sensitive request payloads out of logs. Test floods of denied requests to verify backpressure and accurate recording.

### 18.2. Do not put real transaction data into test examples

Test fixtures use synthetic accounts/IDs and controlled test users. Evidence may include transaction refs, event IDs, query outputs, and masked traces; **never copy real bank account numbers into test outputs** just to prove audit completeness.

### 18.3. Beyond atomicity, runtime checks are required

Reading a record from the outbox post-commit is one evidence layer; it does not prove the publisher runs, events remain untampered, indices are complete, or investigators can query within permissions. End-to-end conclusions must reach the **protected audit store and retrieval** within defined scope.

## 19. Test plan: verifying auditing with pass/fail criteria

Each test must record **test ID, preconditions, synthetic identities and assets, environment, build/config, input, expected/actual, timestamps, evidence refs, and reviewer**. Tests in the table are suggestions; tailor to approved control objectives, schemas, and SLOs.

| Test ID | Scenario | Expected | Evidence |
| --- | --- | --- | --- |
| **AUD-T01** | Authorized user updates payment destination, commits. | `changed` event has right actor/tenant/resource/transaction, no raw account number. | Business state, outbox event, audit-store query, and event ID. |
| **AUD-T02** | Cross-tenant user sends change directly via API. | Backend denies, emits catalog deny event, no committed event. | Authorization response, security event, data unchanged. |
| **AUD-T03** | Forged actor/tenant in header/payload. | Event logs actor/tenant from verified source, ignoring spoofed data. | Synthetic request and resulting event fields. |
| **AUD-T04** | Transaction fails or rolls back. | No false `changed`; failure event per catalog if required. | Transaction result, outbox/query, event semantics. |
| **AUD-T05** | API returns 202 and export job runs async. | Separate `requested` and accurate `completed/failed` worker state. | Queue job ID, business result, and event correlation. |
| **AUD-T06** | Multiple sequential operations on same resource. | Event IDs/versions/order refs distinguish each action. | Known transaction set and query results. |
| **AUD-T07** | Simulated clock skew between producer and collector. | Timestamps/clock-health handled without false timeline inference. | Occurred vs. ingested, health metrics, policy. |
| **AUD-T08** | Payload carries synthetic token/PII canary strings. | Forbidden fields absent from audit store, traces, error logs. | Marker scan with synthetic data and schema report. |
| **AUD-T09** | Crash post-commit before publisher ack. | No event loss; duplicates resolved to exact logical event. | Fault injection, retry history, source-sink reconciliation. |
| **AUD-T10** | Collector/storage/index temporarily unavailable. | Retries/buffers/failure behavior per design, alerts, and recovery. | Outbox backlog, alerts, recovery, completeness. |
| **AUD-T11** | Consumer receives incompatible event schema. | No silent drops; reject/DLQ and owner alerted. | Parser reject metrics, DLQ, and incident/action. |
| **AUD-T12** | User lacks audit query/export permissions. | Denied on dashboard/API/export with appropriate audit access event. | Effective IAM and negative tests. |
| **AUD-T13** | Tenant A user queries tenant B logs. | Denied or scoped strictly to tenant A, no B metadata leaked. | Query/API tests and protected log evidence. |
| **AUD-T14** | Unauthorized actor edits/deletes events or retention. | Denied and/or tamper alert; no records erased. | IAM/resource policy, modify/delete tests. |
| **AUD-T15** | Admin updates audit policy via approved workflow. | Change versioned, audited, approved, and effective rights verified. | Before/after policy, approval, event query. |
| **AUD-T16** | Authorized user exports audit for incident case. | Scoped export with provenance, protection, and export itself audited. | Query definition, counts/digests if applicable, export event. |
| **AUD-T17** | Test records hit retention expiry/active legal hold. | Expiry and holds follow policy; valid held data is not deleted. | Retention configuration, lifecycle job, verification. |
| **AUD-T18** | Synthetic anomalous bulk export events. | Detection → alert → triage → action per approved thresholds. | Event ID, rule version, alert/case response. |
| **AUD-T19** | New cloud/job source lacks event mapping. | Coverage reconciliation catches gap and opens finding. | Runtime inventory, catalog diff, finding. |
| **AUD-T20** | Execute N known business transactions. | N logical audit events retrieved; duplicates/missing categorized. | Source counts, event IDs, store counts, sampling details. |
| **AUD-T21** | Audit store restored after outage. | In-scope records restored; integrity/search/rights meet targets. | DR drill, timestamps, measured RTO/RPO, and exceptions. |
| **AUD-T22** | Schema updated and new producer deployed. | Collectors/detection/search preserve semantics; legacy events stay queryable. | Contract/regression tests, version rollout. |

### 19.1. Criteria for evaluating results

Distinguish:

- **Pass in scope:** expected/actual match with suitable evidence for tested assets, environment, and version.
- **Failed:** evidence contradicts criteria, e.g., missing event or wrong actor.
- **Partial:** some paths pass while critical paths fail or lack coverage.
- **Implemented but unverified:** policy/code exists without runtime tests/retrieval.
- **Unknown:** lacking source access, missing records, or undefined scope.
- **Not applicable:** clear basis why control does not apply, never simply untested.

Never flip Failed to Pass just because "the code merged"; **retest the exact artifact/environment** and verify post-deployment state.

### 19.2. Testing in authorized environments

Never delete production logs, disable live collectors, inject real personal data, or attempt unauthorized access on unapproved systems to prove controls. Use staging/test tenants, synthetic data, approved fault injection, controlled canaries, and rollback plans. In production, use safe runtime config checks, sample queries, or policy-compliant restricted canaries.

## 20. Case study: audit requirements for a multi-tenant HR SaaS

### 20.1. Context

An HR SaaS product has tenants A/B, profile APIs, payroll workflows, CSV export jobs, object storage, an authorization service, authentication system, KMS, and data deletion backend. Users include HR operators, payroll operators, support, admins, and workload identities.

Risk owners demand answers to:

1. Who modified payroll bank accounts or profile access roles?
2. Who requested and actually downloaded which tenant's CSV?
3. Are cross-tenant access attempts detected?
4. When admins modify storage/KMS policies, can it be investigated?
5. If apps/collectors crash as a sensitive transaction commits, does the trail survive?
6. Who can view audit records, and are investigative exports protected?

### 20.2. Risk → requirement → evidence mapping table

| Risk | Key requirements | Hypothetical test status | Conclusion |
| --- | --- | --- | --- |
| **R-AUD-01** Cross-tenant API access | AUD-REQ-01/02/18 | Cross-tenant negative test emits deny event; accurate tenant source. | Pass for tested APIs. |
| **R-AUD-02** CSV export lacks completion trail | AUD-REQ-03/17 | Controller logs requested; successful worker emits no completed event. | **Failed** on export lifecycle. |
| **R-AUD-03** Payroll account change uninvestigable | AUD-REQ-03/06 | Backend commits then fires direct async log, no outbox. | **Failed/Unverified** on crash-loss protection. |
| **R-AUD-04** Admin grants rights then deletes logs | AUD-REQ-09/10/15 | Private audit store, yet IAM admin holds delete and retention-edit rights. | **Failed** on separation/tamper resistance. |
| **R-AUD-05** SIEM drops partial events | AUD-REQ-12/16 | Logs exist in store, yet rules do not alert when SIEM ingestion stops. | **Failed** on health monitoring/detection. |
| **R-AUD-06** Data deleted yet audit retention unclear | AUD-REQ-13 | Retention policy exists; audit backups lack lifecycle mapping. | **Partial/Unverified**. |
| **R-AUD-07** Cross-tenant log querying | AUD-REQ-09/18 | Dashboard filters tenants; audit export API untested. | **Implemented, unverified** for export API. |

**Do not conclude auditing is "5/7 passing"** when flaws in exports, data edits, and admin permissions could destroy or falsify critical evidence.

### 20.3. Analyzing the "CSV exported" bug

A valid user requests a payroll export. Gateway returns 202; worker builds the file, object storage issues a link, and the file is downloaded. If the system logs only `export.requested`, investigators cannot tell:

- Did the job finish or time out?
- Which CSV was created, for which tenant and owner?
- Which link was issued and who actually downloaded?
- Were there out-of-scope recipients or downloads?
- Did caches/retries produce extra copies?

**Additional requirement:** distinguish `export.requested`, `export.completed/failed`, `download.authorized/denied`, and `download.completed` when the platform holds suitable delivery proof. Attach job ID, resource/export ID, actor/on-behalf-of, tenant, correlation, and source version, while excluding CSV contents or salary figures from audits.

### 20.4. Remediation along the evidence chain

1. **Product owners** define mandatory investigative questions and risk consequences.
2. **Engineering** updates the event catalog, adds transactions/outboxes for sensitive changes, and adds worker events for exports.
3. **Platform** separates audit storage permissions from apps and unnecessary admins; establishes health monitoring.
4. **QA** builds tests covering commit, rollback, collector crashes, replays, tenants, and event retrieval.
5. **Security assessors** inspect effective IAM, store integrity, missing/duplicate reconciliation, and alert-to-response.
6. **Risk owners** review outcomes, uncovered paths, and residual risk before closing findings.
7. **Operations** periodically checks event coverage, schema changes, lag, retention, and query permissions.

### 20.5. Illustrative assurance conclusion

> The verification round confirmed several cross-tenant API access paths emit complete deny events in the tested build. However, the CSV export worker fails to log completion status; payroll destination modifications risk dropping events if the app crashes; audit administrative privileges are overly broad; and SIEM ingestion outages trigger no alerts. There is insufficient basis to conclude the system meets all audit requirements. Containment, root-cause fixes, and retesting are required, followed by residual risk reassessment.

This is a **bounded, evidence-based conclusion**, distinct from a generic "audit logging is enabled."

## 21. Evidence packages and requirement-to-test traceability

### 21.1. Proof chain

An audit requirement must connect:

**Asset/flow → threat/risk → audit objective → requirement → event catalog/schema → implementation/control → test → evidence → finding/remediation → residual risk → authorized decision.**

For modifying a payroll payout account:

| Step | Hypothetical reference | Function |
| --- | --- | --- |
| Asset | `DA-HR-PAYMENT-01` | Employee payment destination records. |
| Risk | `R-AUD-03` | Cannot prove whether changes were legitimate or unauthorized. |
| Requirement | `AUD-REQ-CHANGE-01` | Reliable commit event, minimal fields, and durability. |
| Control | `CTRL-AUD-DURABLE-01` | Transactional outbox + protected collector. |
| Tests | `AUD-T01`, `AUD-T04`, `AUD-T09` | Commit/rollback/crash/retry. |
| Evidence | `EV-AUD-01`, `EV-AUD-02` | Event source, store query, delivery reconciliation. |
| Finding | `FIND-AUD-02` | Events can be lost in crash window. |
| Remediation | `ACT-AUD-02` | Add outbox, monitoring, and retest. |
| Decision | `DEC-AUD-02` | Risk owner reviews evidence and residual risk. |

### 21.2. Sample evidence manifest

```yaml
assessment_id: "ASSURE-AUD-HR-2026-Q4"
service: "HR SaaS multi-tenant"
chapter: "Security requirements"
topic: "Audit requirements"
scope:
  environments: ["staging-test", "production-runtime-review"]
  tenants: ["tenant-test-A", "tenant-test-B"]
  services: ["payroll-api", "export-worker", "audit-collector"]
  data_classification: "restricted"
  assessed_period: "2026-Q4"
  exclusions:
    - "Legacy partner export audit lacks source log access"
traceability:
  risk_ref: "R-AUD-03"
  requirement_ref: "AUD-REQ-CHANGE-01"
  control_ref: "CTRL-AUD-DURABLE-01"
  test_refs: ["AUD-T01", "AUD-T04", "AUD-T09"]
evidence:
  - id: "EV-AUD-01"
    type: "transaction_outbox_and_store_reconciliation"
    source: "Test runner + application DB + protected audit store"
    environment: "staging"
    build_ref: "HR-BUILD-124"
    policy_schema_versions: ["AUD-SCHEMA-v1"]
    executed_at: "2026-11-28T10:00:00+07:00"
    expected: "All committed events retrievable; no rollback false success"
    actual: "Committed paths pass; crash-before-publish path missing"
    result: "failed"
    storage_ref: "protected-evidence-store:EV-AUD-01"
    finding_ref: "FIND-AUD-02"
  - id: "EV-AUD-02"
    type: "effective_audit_store_access_review"
    source: "Runtime IAM/resource policy"
    environment: "production"
    collected_at: "2026-11-28T10:45:00+07:00"
    result: "partial"
    limitation: "One privileged role still holds delete rights"
    storage_ref: "protected-evidence-store:EV-AUD-02"
  - id: "EV-AUD-03"
    type: "event_to_alert_response_drill"
    source: "Synthetic event + detection + incident workflow"
    environment: "staging"
    executed_at: "2026-11-28T11:30:00+07:00"
    result: "unverified"
    limitation: "Collector outage and alert routing not yet tested"
actions:
  - id: "ACT-AUD-02"
    finding_ref: "FIND-AUD-02"
    owner_role: "Payroll engineering lead"
    verifier_role: "Security QA"
    status: "open"
governance:
  assessment_owner_role: "Security assurance team"
  data_owner_role: "HR product/data owner"
  risk_decision_authority: "Authorized product risk owner"
  decision_ref: "DEC-AUD-02"
  next_review_trigger: "Release, policy, pipeline or incident change"
protection:
  evidence_access: "Need-to-know only"
  retention: "As approved by applicable policy and obligations"
```

This is a learning template only; `protected-evidence-store` is a **reference**, not a real URL. The manifest itself **does not replace raw artifacts** and cannot prove a "failed" result accurate or inaccurate if assessors lack authorized access to source evidence.

### 21.3. Six criteria for evaluating evidence

1. **Completeness:** do the event catalog and inventory cover all critical entry points/tenants/services? Was source-to-store reconciled?
2. **Accuracy:** do events record actor, resource, outcome, and time from trusted sources? Are there false successes/denials?
3. **Freshness:** does evidence remain representative after release, schema, storage, IAM, retention, or collector changes?
4. **Provenance:** how, from which source, by whom, when, and with what filters were events/tests collected?
5. **Integrity:** are artifacts/stores protected against modification/deletion and re-verifiable?
6. **Independence & protection:** is the reviewer appropriate, free of unnecessary keys/tokens/personal data, with access history?

### 21.4. Do not use logs as sole proof of their own completeness

If an event was never emitted, the audit store cannot tell you it is missing. Reconcile **source business transactions, job states, control-plane events, test fixtures, and audit sinks**. An all-"success" dashboard might simply mean failed events never reached the dashboard.

## 22. Findings, remediation, retesting, and residual risk

### 22.1. What should an audit finding contain?

| Field | Content |
| --- | --- |
| **Finding ID/date/owner** | Identifier, timestamp, remediation owner. |
| **Requirement/control refs** | Which condition was violated, which control failed. |
| **Asset/tenant/event scope** | Data sources, services, versions, environments, timeframe. |
| **Observed vs. expected** | Missing/wrong/unsearchable/modifiable events? |
| **Impact** | Which investigative questions cannot be answered, blast radius, and consequences. |
| **Evidence refs/confidence** | Sources, runtime states, queries, tests, and limitations. |
| **Immediate mitigation** | Restrict rights, enable alternate monitoring, pause sensitive flows if needed. |
| **Action/owner/due** | Root-cause fix plan, deadline, and owner. |
| **Retest criteria** | End-to-end source → store → query/alert on exact artifact. |
| **Risk decision** | Current/target residual risk, authority, review triggers, and valid exceptions. |

### 22.2. Example: personnel holding log-deletion permissions

**Observed:** an operational cloud role holds `delete` on the audit bucket and can alter retention. **Impact:** an actor assuming this role can erase trails of their own policy edits. **Containment:** narrow permissions or split policies under change control; check similar roles. **Remediation:** separate audit store admins, application operators, and audit reviewers; enable tamper detection/protected event feeds. **Retest:** negative IAM test for operational roles; verify config/runtime state and change-audit events. **Decision:** never close the finding upon opening a policy PR alone.

### 22.3. Current residual risk vs. target residual risk

- **Inherent risk:** risk prior to controls under stated assumptions.
- **Current residual risk:** remaining risk with **currently operating, appropriately evidenced controls**.
- **Target residual risk:** expected level after additional actions **if** implemented and verified.

| Condition | Current residual | Target |
| --- | --- | --- |
| Event missing in export job. | Audit gap persists, potentially lacking exfiltration proof. | Reduced once job emits properly and retrieval tests pass. |
| New event code merged, undeployed. | **Does not drop automatically.** | Expected post-deploy/retest target. |
| Deployed yet parser drops new event schema. | Failing evidence exists; risk may remain high. | Needs pipeline fix and end-to-end verification. |
| In-scope tests, IAM/store/alerts verified. | Reassessable within tested scope and time. | Out-of-scope portions still require plans. |

Do not count multiple "logging" layers as independent controls if all ship to **one collector with uncontrolled delete rights**. Assess common failure points and dependencies.

### 22.4. Bounded exceptions

A legacy system lacking an event catalog or a partner lacking an audit API may need a transitional exception. Exceptions require scope, risk, evidenced compensating controls, approver, expiration, review triggers, and replacement plan. Never use internal exceptions to bypass mandatory legal/contractual obligations.

## 23. RACI: who decides and who proves auditing passes?

**R** = Responsible; **A** = Accountable; **C** = Consulted; **I** = Informed. Each row has one A to prevent everyone being "responsible" while nobody decides. Customize this example matrix to your organization:

| Activity | Leadership (LD) | Product/Data Owner (PO) | Security/GRC (SEC) | Engineering (ENG) | Platform/SIEM (OPS) | QA/Assessor (QA) | Privacy/Legal (PRIV) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Define investigative questions, business risks | I | **A/R** | R | C | C | C | C |
| Define obligations, retention, audit purpose | I | C | R | C | C | C | **A/R** |
| Define event catalog/schema and coverage | I | **A** | R | **R** | C | C | C |
| Design durable event capture in apps | I | C | C | **A/R** | R | C | I |
| Operate collector, storage, rights, backups | I | C | C | R | **A/R** | C | C |
| Define detection and response playbooks | I | C | **A** | C | **R** | C | C |
| Build test plans and verify effectiveness | I | C | C | R | R | **A/R** | C |
| Reconcile inventory/coverage and gaps | I | C | **A** | R | R | **R** | C |
| Fix application event generation | I | C | C | **A/R** | R | R | I |
| Fix collector/retention/access bugs | I | C | C | C | **A/R** | R | C |
| Consolidate assurance conclusion | I | C | **A** | R | R | **R** | C |
| Accept residual risk within authority | I | **A** | **R** | C | C | C | C |
| Decide risks exceeding product authority | **A** | R | **R** | C | C | C | C |
| Periodic audit program review | **A** | R | **R** | C | R | C | R |

### 23.1. Privilege separation for high risk

Anyone able to alter audit settings, storage rights, or collectors should not unilaterally certify all evidence of their own actions when policy demands independence. Reading audit data can be sensitive, and exporting/destroying it needs approval. Small teams unable to separate staff can use peer reviewers, change management, independent monitoring, and verifiable compensating controls.

### 23.2. Vendor responsibilities

When using external SIEMs/cloud logging, clearly assign **what the vendor records, what the app must emit, who enables sources, verifies coverage, protects permissions, and manages retention**. Never use vendor certifications/contracts in place of your own event tests and policy reviews.

## 24. Metrics and KRIs: measuring audit quality instead of log lines

| Indicator | Measurement requiring denominator | Accurate interpretation |
| --- | --- | --- |
| **Event catalog coverage** | Risk-scoped actions/entry points with event design + runtime verification / total discovered actions/entry points. | Complete inventory is a prerequisite for the denominator. |
| **Critical event delivery completeness** | Retrievable logical events / committed actions or known events from independent sources in period. | Collector self-counts do not prove missing events arrived. |
| **Ingestion/index latency** | Latency percentiles source → store → searchable by event class. | Measure extremes, late events, and outages. |
| **Actor/resource attribution accuracy** | Events verified to carry authoritative actor/tenant/resource / verified sample. | Non-empty field does not equal accurate value. |
| **Schema rejection rate** | Events parser-rejected/DLQ'd / total received events, by version/source. | Spikes may indicate new producers or broken schemas. |
| **Drop/duplicate reconciliation** | Missing/duplicate logical events vs. source IDs. | Physical duplicates do not always mean lost integrity. |
| **Time synchronization health** | Producers/collectors meeting clock policy / total in-scope components. | Having an NTP client does not prove clocks are accurate. |
| **Audit access verification coverage** | Stores/queries with negative IAM/tenant isolation tests / total in scope. | Must cover both dashboards and export APIs. |
| **Tamper resistance verification** | High-risk stores with policy/negative modify-delete checks / total sensitive stores. | Enabling WORM does not prove accurate source events. |
| **Retention/hold conformance** | Stores/copies verified for expiry/holds/backups per policy / due stores/copies. | Do not substitute successful lifecycle job status for verification. |
| **Detection-to-response** | Event → alert → triage → action timing per scenario. | Does not reflect alerts that never fired. |
| **Audit pipeline health coverage** | Sources/brokers/collectors/stores with tested canaries/alerts / critical components. | Green health does not guarantee completeness. |
| **Stale/unverified evidence** | Requirements lacking current runtime evidence, by risk and age. | Unknown is not Pass. |
| **Finding aging** | High-severity findings awaiting authorized retest/closure, by days and impact. | Ticket status does not replace actual behavior. |

### 24.1. Why "10 million log lines/day" says nothing about assurance

A system emitting vast debug lines may still omit `privilege.grant.changed`, whereas a quieter system emitting accurate, protected, searchable events can satisfy investigations far better. **Log line count is operational volume, not proof of completeness or accountability**.

Suppose a dashboard shows "99% of event sources active", yet the missing 1% is the **key management service serving all tenants**. Reports must display resource criticality, missing sources, risks, owners, and exposure mitigations rather than hiding major findings behind high percentages.

### 24.2. Review triggers

Reassess requirements/evidence upon: new APIs/jobs, schema edits, new tenants/regions/recipients, IdP/IAM/KMS policy edits, broker/storage swaps, retention/legal obligation updates, threat model changes, incidents, log loss, drift, or unowned event sources.

## 25. Anti-patterns: seemingly good auditing that lacks evidence

| Mistake | Why wrong? | How to improve |
| --- | --- | --- |
| "Log everything" without an event catalog. | High noise, hard to investigate, leaks secrets. | Select by risk, actor/action/resource/outcome, and data minimization. |
| Logging only `request received`. | Hides authorization and business commits. | Distinguish requested/denied/committed/failed. |
| Logging only successful operations. | Misses probing and denied attempts. | Audit denials by risk and guard against floods. |
| Logging only failed operations. | Cannot trace who changed rights or exported data. | Emit success events for critical actions. |
| Taking actor from client headers. | Easily spoofed. | Derive identity from verified security context. |
| Taking tenant from query parameters. | Spoofs audit scope. | Bind authoritative resource tenants. |
| Logging raw payloads and tokens. | Turns audit store into a toxic secret trove. | Redaction, minimal event schemas, synthetic tests. |
| Logging post-commit via lossy async calls. | Crashes drop trails. | Durable outbox/approved delivery design and fault tests. |
| Treating duplicate events as duplicate transactions. | Retries can replay identical events. | Event IDs and dedup/reconciliation. |
| Assuming first line in SIEM happened first. | Clock skew, queue lag, or index order differ. | Source time, ingest time, transaction sequences, and correlation. |
| Keeping logs solely locally on compromised hosts. | Attackers can edit/delete them. | Protected stores, privilege separation, integrity monitoring. |
| Treating encryption as anti-deletion. | Users with storage access can still delete. | Access controls, append-only/tamper detection. |
| Treating hashes as proof of event truthfulness. | Hashes do not prove origin/completeness. | Provenance, authenticated producers, source-sink reconciliation. |
| Using sampled traces to prove all events. | Sampling drops mandatory actions. | Dedicated auditable capture paths for critical events. |
| Enabling SIEM without testing alerts. | Logs may go unanalyzed or untriaged. | End-to-end event-to-response drills. |
| Setting one arbitrary global retention period. | May violate obligations or create exposure. | Retention schedules by category/basis/owner. |
| Closing findings upon PR merge. | Runtime pipeline and queries unverified. | Retest exact environment/build, evidence, and risk decisions. |
| Marking N/A for uninspected legacy sources. | Hides scope gaps. | Mark unknown/unverified, assign owner, deadline, containment. |

## 26. Practice exercise: specifying auditing for a multi-tenant payment platform

**Context:** a platform processes transactions and payments for multiple enterprises. Data flows across web/mobile APIs, auth service, payment service, queues, workers, databases, payment-provider integrations, object storage, KMS, audit store, and SIEM. Some operations require dual approval; admins manage permissions and the system runs data recovery jobs.

Initial inspection finds:

- Logins are logged, yet MFA resets send only notification emails with no trusted audit events.
- Transfers log `submitted`; when workers fail after retries, no `failed` event exists.
- Support staff can view transaction histories across multiple tenants even though the UI filters one tenant.
- One service role can edit audit retention and delete objects in the audit store.
- Payment service commits then emits async audits; if the service crashes right after commit, events can be lost.
- SIEM failed to detect a collector ingestion outage during testing.
- Audit exports include full account numbers and are emailed to a wide distribution list.
- One event type was renamed without updating old parsers, silently dropping events from some sources.
- Audit backups succeed, yet no restore drills or backup retention reviews exist.

### Exercise tasks

1. **Map assets and trust boundaries:** cover business DB, queues, exports, audit store, SIEM, cloud control plane, KMS, and providers.
2. **Threat model:** at least eight risks covering fraud, cross-tenant access, missing events, tampering, secret logging, parser bugs, latency, and loss of recoverability.
3. **Write an event catalog:** at least 12 event types with triggers, sources, actor/resource/outcome, forbidden fields, and expected semantics.
4. **Specify requirements:** at least 10 requirement IDs following sections 7–8 templates with verification criteria/owners.
5. **Design capture:** choose durable outboxes, event brokers, stores, and protected access per event class; explain trade-offs on collector outages.
6. **Define schemas:** event ID, version, trusted actor, resource/tenant, transaction/correlation, event/ingest times, outcome, and masked fields.
7. **Test plan:** pick at least 15 cases from AUD-T01 through AUD-T22 covering commit/rollback, crash/retry, forged actors, tenants, tampering, retention, collector failures, alerts, and restores.
8. **Reconciliation:** design a test executing N synthetic business transactions and verifying N logical events in the audit store, handling duplicates/late arrivals.
9. **Draft an evidence manifest:** scope, environment, build, source method, timestamps, expected/actual, limitations, owners, and protected storage refs.
10. **Handle findings:** containment, root causes, remediation, retests, and risk decisions for missing transfer events, audit delete permissions, and raw accounts in audit exports.
11. **Manage retention:** state categories, owners, bases, legal holds where applicable, cold archives, backups, and deletion verification.
12. **Report to risk owners:** separate Pass, Failed, Partial, Unverified, current vs. target residual risk, and untested paths.

**Passing criteria:** an independent assessor can walk from **transaction/asset → risk → requirement → event/control → runtime test → protected audit evidence → finding → retest → residual risk → authorized decision**. Never use real customer data, tokens, keys, or destructive production actions in exercises.

## 27. Self-check questions

**1. How do audit logs and application debug logs differ?**  
Audits require events and attributes supporting accountability, outcomes, and resources from trusted sources; debug logs primarily diagnose software issues and may lack audit scope or retention.

**2. Does logging HTTP 200 upon receiving a request prove the transaction succeeded?**  
No. Understand 200/202, async jobs, and transaction commits; emit events matching actual behavior rather than assumptions.

**3. Why should actor/tenant not come straight from client headers?**  
Because clients can spoof them. Derive actors from verified security contexts and tenants/resources from authoritative business sources.

**4. How do event IDs and correlation IDs differ?**  
Event IDs identify single logical events for deduplication; correlation IDs link multiple steps of a request/job and do not prove approval or causation.

**5. What problem does transactional outbox solve?**  
It writes business state and audit records inside one transaction, reducing the risk of committing data yet losing audit records on process crashes; publishers, retries, dedup, and store verification remain required.

**6. Does an outbox protect audit events from admin edits after reaching storage?**  
No. Downstream IAM, privilege separation, integrity/tamper controls, and audit-the-auditor are required.

**7. Why record both `occurred_at` and `ingested_at`?**  
To separate when the action occurred at the source from when the collector received it, measure lag, spot late events, and reconstruct timelines with clock skew.

**8. Does hashing a log file prove all actions were accurately logged?**  
No. Hashes help detect file changes after a reference point, not missing events or inaccurate producer emissions.

**9. Can sampled distributed traces serve as primary auditing for all sensitive events?**  
Not by default. When requirements mandate recording every critical action, sampling drops events; use dedicated capture/coverage.

**10. Does "audit backup success" prove post-incident investigation will work?**  
No. Restore drills, permission checks, keys, integrity, schema/search, and target RTO/RPO are required.

**11. Should logs capturing bearer tokens be considered thorough auditing?**  
No. They create account-takeover exposure. Enforce forbidden fields, redaction, and negative tests across all log/trace/export paths.

**12. Is there one fixed log retention period for every organization?**  
No. Retention depends on purpose, event type, laws/contracts, approved policies, and investigative needs.

**13. How do you know a collector is not dropping events?**  
Reconcile sources with sinks via event/transaction IDs, synthetic canaries, lag/drop/DLQ/parser-error metrics, and failure tests.

**14. Why audit accesses to the audit store itself?**  
Because reading/exporting or modifying audit store configs can leak data or erase trails; those actions also demand accountability.

**15. When may a finding "events lost on crash" be closed?**  
Once fixes deploy to the right environment, fault/retry tests and source-to-store retrievals pass, evidence is reviewed, and risk owners review residual risk.

**16. Does a SIEM rule reporting "healthy" prove all audit controls pass?**  
No. Separate emitted, ingested, durably stored, retrievable, integrity, privacy, detection, and response.

## 28. Summary

**Audit requirements are not a generic demand that "the system must log".** They must precisely specify **which actions, from which sources, when, with which actor/resource/tenant/action/outcome, under which commit/deny/failed semantics, and with what durability, timing, integrity, confidentiality, retention, query rights, and response guarantees**. High-quality audits answer investigative questions and prove controls; poor auditing both misses sensitive actions and creates data-leak repositories.

In **SECURITY_SECURITY_ASSURANCE**, the verification path is **data/resource inventory → threats/risks → audit requirements → event contracts → secure capture/transport/storage → positive, negative, and failure tests → protected evidence → findings/remediation/retests → residual risk → decisions → continuous assurance**. Only when event sources, delivery paths, access rights, retrievability, and evidence bounds are clarified does an organization have an honest basis to conclude audit objectives are met in development and operations.
