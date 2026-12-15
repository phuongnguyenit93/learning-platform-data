# Logging Review: Examining Logging Design for Security, Operations, and Trustworthy Evidence

## 1. What Problem Does Logging Review Solve?

An API that updates a payroll payout account may return success, yet later the customer reports unauthorized changes. Investigators need to know who performed the action, from which session and device, which record/tenant was affected, which policy permitted it, and whether the transaction committed. If the application merely prints `Update success`, or the needed data sits scattered across container logs purged after a few hours, tracing becomes nearly impossible.

Conversely, logging too much does not equal greater security. Enabling full-payload debug logging can send bank account numbers, HR profiles, tokens, API keys, or sensitive contents into a centralized store readable by many people. Complete logs that can be modified or deleted by the very compromised account are likewise untrustworthy. Logs generated yet dropped by pipelines, stripped by parsers, or unsearchable during investigations also fail the objective.

**Logging review** evaluates a design before and during system changes to determine:

1. Which actions and signals **must be logged**, at which points in data/control flows, and to answer which questions?
2. Do events/logs have reliable **semantics, actors, resources, timestamps, and correlation**?
3. Is log data exposed to **over-logging, secret leaks, forging, or misleading injection**?
4. Do transport, storage, indexing, and retrieval pipelines provide adequate **durability, timeliness, permissions, and failure detection**?
5. Can the design be **verified via tests, runtime evidence, findings, and residual-risk decisions**?

Within the **Security design review** chapter of the **SECURITY_SECURITY_ASSURANCE** service, logging review is an evidence-backed design assessment step: turning risk analysis, requirements, and security controls into trackable architectural decisions, tests, audits, and remediation plans across development and operations.

### Learning Outcomes

After this lesson, learners will be able to:

- Prepare input dossiers and facilitate a logging design review with clear decision criteria.
- Map logging flows across applications, identity, workloads, cloud, and external recipients.
- Review event catalogs, data minimization, trustworthy sources, correlation, and time semantics.
- Spot common flaws: secret/PII leakage, log injection, log forging, dropped events, overly broad access, and audit tampering.
- Propose resilient logging architectures that protect originals and monitor pipeline health.
- Design test matrices, evidence requirements, finding severities, and review decisions.
- Clearly distinguish **good design**, **implemented**, and **proven operating properly**.

> **Scope:** this lesson presents a risk-based review methodology. Frequency, retention periods, mandatory event types, and preservation obligations vary by law, contract, industry, and organizational policy. Schemas/IDs/durations in examples are illustrative, not mandatory standards or real customer data.

## 2. Distinguishing Design Review from Logging, Monitoring, and Audit Assessment

**Logging** is generating/recording event data. **Design review** questions whether that design meets security and operational objectives—from pre-deployment through architectural changes. **Operating assurance** verifies the deployed state through operational evidence, not diagrams or documents alone.

| Activity | Subject | Primary Question | Outcome |
| --- | --- | --- | --- |
| **Logging implementation** | Producer/collector code and config | Which events emit, in what format, and where? | Running code, schemas, agents, and pipelines. |
| **Security design review** | Threat model, architecture, event catalog, policies | Is the design sufficient, accurate, safe, and verifiable? | Review record, decisions, gaps, actions, and test criteria. |
| **Monitoring/detection review** | Rules, alert routing, and response | Do logs translate into actionable signals when risks materialize? | Detection logic, alert-to-response tests. |
| **Operational audit/assurance** | Effective runtime state and behavior | Are real events captured accurately, durably stored, searchable, and protected? | Test results, runtime evidence, findings, and residual risk. |
| **Compliance/legal review** | Applicable obligations within scope | Do log types, periods, access, protections, and retention meet obligations? | Authoritative legal/privacy determinations. |

### 2.1. Four Log Categories Not to Conflate

- **Application/diagnostic logs:** details for diagnosing program bugs, dependencies, retries, timeouts.
- **Security/audit events:** critical actions requiring accountability: authentication, resource access, privilege changes, exports, config changes.
- **Infrastructure/control-plane logs:** IAM modifications, KMS grants, deployments, resource policies, network connections.
- **Metrics/traces:** performance, error, and correlation telemetry, which may be sampled.

One event can serve multiple purposes; however, **sampled traces do not automatically replace mandatory audit trails**, and debug logs are not trustworthy proof of a committed transaction.

### 2.2. Design Review Looks Beyond Whether a Logger Exists

Compare two designs:

**Design A:** every request calls `logger.info(request.toString())`; collectors gather stdout, and the SIEM dashboard shows green. Yet the design risks leaking tokens/PII, misattributing actors, losing events on crashes, enabling log injection, and lacking transaction semantics.

**Design B:** event catalog derived from risk scenarios; actors taken from authenticated context; sensitive transactions written to an outbox inside the same transaction; error logs strip secrets; pipelines authenticate producers and isolate store permissions; failures are monitored; tests and retention are defined. Design B has a much stronger basis for verification, yet **effectiveness can only be concluded after implementation and scoped testing**.

## 3. When Should a Logging Review Be Performed?

Embed reviews at design gates and meaningful change points:

1. Building a new service/API, job, integration, or environment holding sensitive data.
2. Changing **authentication/authorization**, tenant isolation, admin privileges, or business-critical workflows.
3. Opening **export, bulk read, data sharing, backup/restore, or delete** features.
4. Switching log collectors, queues, SIEMs, retention, accounts/regions, or vendors.
5. Changing loggers/frameworks, schema versions, exception handling, debug settings, or distributed tracing.
6. Updating security policies, data inventories, or contractual/legal obligations.
7. Incidents/findings revealing missing, inaccurate, data-leaking, or tampered logs.
8. Onboarding legacy systems, SaaS, service identities, or new cloud control planes.

Reviews can occur in architecture reviews, pull requests, security gates, readiness reviews, or periodic cycles. Long meetings are unnecessary for minor edits, yet **an impact triage mechanism must exist** so high-risk logging changes never ship unexamined into production.

### 3.1. Entry Criteria

Before the review session, gather at minimum:

- Business purpose and data classification descriptions.
- Component diagrams, data/control flows, and trust boundaries.
- Entry points, user/workload identities, tenants, and downstream recipients.
- Relevant risk scenarios and security/privacy requirements.
- Event catalog and proposed formats/schemas, or a gap list to build them.
- Pipeline, storage, access policy, retention, and failure behavior designs.
- Unknowns: legacy services, provider capabilities, log sources lacking visibility.

If key data is missing, reviewers may return **Needs information**, specifying owners and deadlines rather than assuming the design is safe.

### 3.2. Exit Criteria

A review qualifies for closure when: decisions are recorded and approved by proper authority; risks/requirements map to controls and tests; findings have owners; missing evidence is explicitly documented; release-blocking actions (if any) are defined; and re-evaluation triggers exist post-fix/deployment.

## 4. Review Scope: Follow Data Paths, Not System Names

A logging design review looking only at "application → SIEM" misses **background jobs, databases, object storage, identity providers, control planes, browsers/mobiles, backups, caches, and partners**. One action can emit events across multiple layers, and no single layer observes the entire truth.

### 4.1. Source-to-Destination Inventory

| Inventory Field | What to Record | HR SaaS Example |
| --- | --- | --- |
| **Asset/source ID** | Event emitter and ingress/egress path. | `SRC-PAYROLL-API`, `SRC-EXPORT-WORKER`. |
| **Classification** | Sensitivity of source data and log contents. | Restricted for payroll actions. |
| **Tenant/environment** | Data and request scope. | Tenant A/B, production/staging. |
| **Event categories** | Authentication, authorization, data changes, exports, admin. | `payroll.destination.changed`. |
| **Actor/workload identity** | Human or service authorized to emit the event. | Human operator / payroll job. |
| **Producer mechanism** | Logger, audit outbox, cloud event, access log. | Structured audit + app diagnostic logs. |
| **Transport** | Agent, broker, OTLP, API, batch export per design. | Collector over authenticated connection. |
| **Destination** | Store, index, SIEM, cold archive, partner. | Protected audit store + alerting. |
| **Owner** | Accountable for coverage, schemas, and error handling. | Engineering, Platform, SOC. |
| **Retention/deletion** | Rules by category and copies. | Approved schedule. |
| **Verification** | How source-to-store and access are proven. | Synthetic events + queries + deny tests. |

### 4.2. Illustrative Flow Diagram

```mermaid
flowchart LR
    USER["User / device"] --> EDGE["Edge / API gateway"]
    EDGE --> API["HR / Payroll API"]
    API --> DB[("Business DB")]
    API --> OUT[("Audit outbox")]
    API --> LOG["Diagnostic structured logger"]
    OUT --> PUBLISH["Outbox publisher"]
    PUBLISH --> BROKER["Event broker"]
    LOG --> AGENT["Host / container collector"]
    BROKER --> VALID["Authenticated validation / routing"]
    AGENT --> VALID
    IDP["IdP / cloud IAM / KMS events"] --> VALID
    WORKER["Export worker / object storage events"] --> VALID
    VALID --> STORE[("Protected log / audit store")]
    STORE --> SEARCH["Authorized search / investigation"]
    STORE --> DETECT["Detection / SIEM"]
    VALID --> HEALTH["Pipeline health / DLQ / lag"]
    HEALTH --> DETECT
    STORE --> ARCHIVE[("Archive + lifecycle")]
```

**Trust boundaries to mark:** client → gateway, app → DB, producer → broker, control plane → collector, collector → store, store → index/SIEM, investigator → query/export, and store → backup/archive. At each boundary ask **who authenticates whom, what permissions apply, where data can be altered, who observes failures, and what evidence survives if a component is compromised**.

### 4.3. Overlooked Flows to Inspect

Even when primary APIs already log, inspect:

- Batch/cron jobs and queue consumers lacking HTTP requests.
- Direct file downloads from object storage via signed URLs.
- Database admins, warehouse queries, partner exports.
- Guest/vendor identities and expired accounts.
- Backups, DR restores, data retention/deletion jobs.
- Cloud IAM, KMS grants, secrets, CI/CD deployments, and policy edits.
- Health logs of the logging platform itself.
- Traces/exporters, crash dumps, exception monitoring, and external copies.

**Never mark "Not applicable" merely because a source lacks a diagram.** Classify it as **Unknown/Unverified** with a clarification plan.

## 5. Reviewing Event Coverage Against Risk Objectives

Not every action needs forensic/audit-grade events. Reviews must classify **critical audit events**, **security events**, **application diagnostics**, and **performance telemetry**, deciding which must never be sampled, which may be sampled, and which need only short retention.

### 5.1. Threat-to-Event Matrix

| Threat / Risk ID | Scenario | Investigation Question | Events / Sources to Review |
| --- | --- | --- | --- |
| **R-LOG-01** | BOLA: Tenant A calls API to read Tenant B profile. | Who called, which object/tenant, how was access decided? | API `resource.access.denied` with trusted resource tenant. |
| **R-LOG-02** | Payroll destination altered unlawfully. | Who modified, who approved, what changed safely, did it commit? | `payroll.destination.change.requested/committed/denied`. |
| **R-LOG-03** | Bulk payroll export. | Who requested, which worker built file, who downloaded/sent? | `export.requested/completed`, `download.authorized/delivered`. |
| **R-LOG-04** | Privileged user escalates own rights. | Who granted whom, what scope, valid change/approval? | IAM/PAM `privilege.granted`, admin session events. |
| **R-LOG-05** | Workload key misused out of scope. | Which service identity called KMS, for which resource, outcome? | KMS key-use/grant events where platform provides. |
| **R-LOG-06** | Attacker disables logging before exfiltration. | Who changed config, when did health drop, independent alert? | `logging.config.changed`, control-plane audit, collector health. |
| **R-LOG-07** | Logs modified/deleted post-incident. | Who holds privileges, how are edits prevented or detected? | Storage IAM, delete/retention actions, integrity checks. |
| **R-LOG-08** | Debug logs leak tokens or personal data. | Which routes log raw payloads, who can read, copy lifetime? | Sanitization tests, log export policies, leakage scans. |
| **R-LOG-09** | Collector failure drops financial events. | How many committed transactions vs. stored events? | Business source/outbox, broker lag, store reconciliation. |
| **R-LOG-10** | SIEM fails to detect bursts of denials. | Do events reach rules, who triages, how fast? | Event-to-alert-to-response evidence. |

### 5.2. Event Coverage Review Questions

1. Which events are **mandatory prerequisites** to answer investigation/risk questions?
2. Are events emitted where **real outcomes are known**, or merely on UI clicks?
3. Are **allow/deny, success/failure, requested/committed** all captured where needed?
4. How are bulk operations, async jobs, retries, and background tasks tracked?
5. Are permission changes, config edits, retention edits, and **disabling logging** captured in an adequately independent domain?
6. Which events risk high volume: are sampling/rate limits paired with criteria never dropping critical events?
7. Do direct access paths outside UI/API have corresponding event sources?
8. Who owns each event type and approves semantic changes?

### 5.3. Mistake: Measuring Coverage by Log Volume

A service emitting one million debug lines per day can still miss `admin.role.changed`. Reviews must measure coverage across **critical actions and entry points**, not line counts. Conversely, logging repetitive errors excessively can choke collectors and drown out high-value signals.

## 6. Reviewing Semantics and Schemas: Are Events Actually Trustworthy?

A valid event must answer **who, did what, to which resource, when, with what outcome, tied to which request/transaction**, from a trusted source and without unnecessary sensitive data.

### 6.1. Foundational Fields

| Field | Review Objective | Source to Use |
| --- | --- | --- |
| `event_id` | Unique logical event to check retries/dedup. | Producer/outbox guaranteeing ID generation. |
| `event_type`, `schema_version` | Governable meaning and contract. | Versioned event catalog. |
| `occurred_at` | Action time at source with explicit timezone. | Trusted server/transaction clock. |
| `ingested_at` | Collector receipt time to measure lag. | Collector; never overwrite source time. |
| `actor_ref` / `workload_ref` | Principal performing the action. | Verified identity/security context. |
| `initiator_ref` / `on_behalf_of_ref` | Job initiator when delegated. | Trusted workflow/job metadata. |
| `tenant_ref`, `resource_ref` | Actual affected object/tenant. | Resource repository/authorization service. |
| `action`, `outcome` | Read/update/approve/export; allow/deny/commit/fail. | Policy decision and business transaction outcome. |
| `request_ref`, `trace_ref`, `transaction_ref` | Stitch distributed steps together. | Controlled server-generated context propagation. |
| `source_service`, `source_version` | Provenance of producer and build. | Deployment metadata, workload identity. |
| `policy_ref`, `approval_ref` | Explains authorization/approval for sensitive actions. | Verified policy/change management service. |
| `error_code` | Diagnostics per standard error catalog. | Server-side mapping, avoiding raw exceptions. |

Depending on the event, some fields do not apply. Schema contracts must distinguish **required, conditional, optional, and forbidden fields**; never force background jobs to fake device IDs or sign-in events to invent resource IDs.

### 6.2. Requested, Allowed, Committed, Delivered Are Not Equivalent

Consider an export workflow:

1. API receives request → `export.requested`.
2. Policy permits → `export.authorized`.
3. Worker builds file → `export.completed` or `export.failed`.
4. Link issued → `export.link_issued` if applicable.
5. User downloads successfully per storage semantics → `export.download_completed` only if genuinely verifiable.

HTTP 202 does not prove a file was created. A "download URL generated" log does not prove a file was downloaded. A rolled-back transaction must never emit `change.committed`. Reviews must inspect **trigger definitions and sources of truth**, not just formats.

### 6.3. Versioning to Avoid Silently Breaking Consumers

Schema/version changes can cause parsers, detection rules, reports, or search queries to misread fields. Ask:

- Is there a compatibility policy between producers and collectors?
- Do field additions/renames/removals trigger schema reviews and regression tests?
- Are old event names ever reused with different meanings?
- How do older consumers handle unknown versions: DLQ and alert, or silent drop?
- Can historical records remain queryable across the retention period?

## 7. Trustworthiness: Sources of Actor, Tenant, Timestamp, and Correlation

### 7.1. Never Trust Caller-Asserted Information

Never take `actor=admin` from `X-User` or `tenant=A` from an unverified parameter and record it as audit truth. Actors must derive from **verified security principals**; tenants and resources must derive from authoritative business records/memberships. For batch jobs, distinguish **executing workload identity** from **human initiator** when applicable.

### 7.2. Time and Ordering

Producers should emit timestamps with explicit timezones (usually normalized UTC), synchronize clocks, and monitor clock drift against approved thresholds. Collectors append ingest timestamps to observe lag rather than overwriting source times and obscuring origins. In microservices, recording order may differ from execution order; transaction IDs, aggregate sequences/versions, and correlation aid investigations.

**Never infer causality solely from timestamps or trace IDs.** If an approval event precedes a data export, verify matching permissions, resources, approval scopes, and effective times rather than assuming sequence proves causation.

### 7.3. Correlation Must Never Become a Credential

Request/trace/correlation IDs may propagate across services to link events, yet must never embed emails, account numbers, or secrets. Never use correlation IDs as proof of authentication or authorization. If clients can supply trace IDs, backends must define sanitization/context generation and prevent cross-tenant mixing.

## 8. Reviewing Secret and Personal Data Leakage Risks via Logs

Logging is a **data-replication path** from business systems to platforms often having broader read access: loggers, agents, collectors, brokers, indexes, SIEMs, dashboards, alert notifications, exports, tickets, and archives. Reviews must inspect every copy, not just the logging line in source code.

### 8.1. Data Hazardous to Log

| Category | Examples | Consequence |
| --- | --- | --- |
| **Credentials** | Passwords, password reset tokens, OTPs, API keys, OAuth access/refresh tokens, session cookies. | Account takeover or API calls with victim's privileges. |
| **Cryptographic material** | Private keys, plaintext DEKs/KEKs, seeds, recovery phrases. | Decryption or identity/signature forgery. |
| **Sensitive personal data** | Salary figures, bank accounts, health info, identity documents. | Privacy exposure, harm to individuals, regulatory obligations. |
| **Secrets in URLs/headers** | Authorization headers, signed URLs with tokens, query strings holding credentials. | Proxies, traces, and error reports inadvertently persist them. |
| **Other tenants' data** | Records/payloads from Tenant B appearing in Tenant A query logs. | Cross-tenant disclosure via observability tools. |
| **Sensitive operational info** | Internal tokens, secret paths, unnecessary infrastructure/policy details. | Aids attacker reconnaissance and lateral movement. |

### 8.2. Prevent at the Source Before Redaction

Typical priority order:

1. **Keep prohibited data out of logs from the start.** Log event types and investigation-sufficient references.
2. **Use structured logging and field allowlists** per schema; avoid serializing whole objects.
3. **Redact/mask/tokenize** fields logged in restricted form only when justified.
4. **Verify across multiple layers**—SDKs, middleware, exception handlers, collectors, and exporters—since data takes side paths.
5. **Protect still-sensitive elements** with IAM, encryption, retention, and access audits.

Collector regex redaction is a fallback layer, **never an excuse for applications to emit raw tokens upstream**. When redaction fails or parsers miss new formats, sensitive data may already have passed through brokers or landed in dead-letter queues.

### 8.3. Reviewing Exception Paths and Debug Toggles

Inspect designs for:

- HTTP client/server libraries enabling wire logging or full request/response bodies.
- ORMs or SQL debug printing parameters and queries containing secrets.
- Exception messages holding raw requests or credentials.
- Crash dumps, profilers, and APM agents capturing headers or environment variables.
- Logging webhook payloads for debugging when payloads contain PII/tokens.
- CI/CD build logs printing secret environment variables, CLI flags, or deploy credentials.
- "Temporary debug mode" switches lacking expiration/owners/change approval.

**Review question:** if a developer turns on debug logging in production, what control prevents sensitive payloads from flooding log sinks, for how long, who can enable it, and where is the configuration change logged?

### 8.4. Logging Is a Data Processing Activity

For personal data, examine processing purpose/basis for logging, notices where applicable, rights, storage locations, partners/regions, retention, and deletion under valid requests/exceptions. Designs must never assume that because logs serve security, all PII can be kept indefinitely.

## 9. Log Injection, Log Forging, and Untrusted Input Behavior

Beyond data leaks, loggers can let attackers **inject control characters, formatting, or forged entries** to mislead human readers, parsers, SIEMs, or automated log pipelines.

### 9.1. Log Forging Example

Suppose code concatenates strings:

```text
logger.info("Login failed for username: " + username);
```

If `username` contains newlines, carriage returns, or control characters, plain-text logs can render as multiple lines. A crafted value like `\nINFO admin login success` can trick investigators into seeing a separate successful login if viewers/parsers fail to separate boundaries.

**Never treat a free-text log line as a trust boundary.** Use structured logging, proper escaping/serialization, length/character bounds, and schema validation. Never construct JSON via string concatenation of client-supplied inputs.

### 9.2. Additional Cases to Threat-Model

- **Control characters/terminal escapes:** can hide, alter, or obfuscate content in console viewers.
- **CSV/formula injection on log export:** untrusted fields starting with formula prefixes can execute risky formulas in spreadsheets unless handled per format and context.
- **HTML/script injection in log viewers:** if dashboards render user-controlled fields unencoded, XSS can occur.
- **Parser confusion:** producers using mismatched timezones, locales, JSON dialects, or multiline stack traces break field extraction.
- **Oversized payloads/log flooding:** attackers exhaust memory, choke collectors, or obscure critical events.
- **Fake producers/replays:** unauthenticated sources emit events mimicking trusted systems or replay stale events.
- **Confused context:** client-supplied trace IDs stitch events from different subjects together incorrectly.

### 9.3. Review Controls and Expected Outcomes

| Review Question | Appropriate Design Requirement |
| --- | --- |
| Can untrusted strings forge lines? | Structured/escaped serializers, field length limits, and newline/control-char tests. |
| Can log viewers execute untrusted content? | Output encoding/escaping, safe rendering, CSP where appropriate, XSS tests. |
| Are CSV log exports safe? | Formula-safe export rules, permissions, and negative tests with formula prefixes. |
| Do collectors authenticate sources? | Producer/workload identities, transport protection, permissions, and replay handling. |
| Can attackers flood unlimited events? | Resource budgets, backpressure, rate controls that never silently drop critical audits. |
| What do parsers do on errors? | Quarantine/DLQ, reject counters, alerts, and schema remediation workflows. |

Design review must evaluate **display/extraction paths**, not just logger inputs: an event safe inside a JSON sink can turn dangerous when exported to CSV or rendered improperly in HTML.

## 10. Reviewing Application SDKs, Frameworks, and Logging APIs

### 10.1. Avoid Default Full-Object Logging

Calls like `logger.info("Request {}", request)`, entity `toString()` methods, or full DTO serialization routinely leak fields outside the event catalog. Reviewers should inspect **log call sites**, interceptors, exception handlers, ORM logging, HTTP clients, and APM instrumentation along sensitive data flows.

Prefer **typed event builders or controlled structured fields**, such as event type, resource ref, action, outcome, correlation ref, and reason code. Code still requires review because a generic `context` field can accidentally carry raw payloads.

### 10.2. Logging Levels Must Have Clear Boundaries

| Level / Category | Purpose | Review Concern |
| --- | --- | --- |
| **Error** | Impactful functional/operational errors. | Never log stacks/raw requests with secrets; include error codes/correlation. |
| **Warn** | Abnormal conditions needing attention. | Avoid alarm floods or calling every user typo a security incident. |
| **Info** | Useful operational/state-change events. | Avoid unnecessary PII; clear semantics. |
| **Debug/Trace** | Detailed diagnostics in permitted environments. | Never spill payloads/credentials when enabled; requires expiry/owner. |
| **Security/audit event** | Policy-mandated accountability trails. | Must never depend on debug levels or sampling. |

Libraries define levels differently; the core rule is **mandatory security events must never vanish when log levels change** if requirements demand their retention.

### 10.3. Performance, Overhead, and Backpressure

Analyze logging impact on latency, CPU, I/O, storage, and cost. Synchronous loggers can stall requests; asynchronous loggers can drop events during crashes if buffered solely in memory. Batching, queues, bounded buffers, and separate audit/diagnostic prioritization can help. Reviews must define **which paths may drop, which may never drop, what happens when buffers fill**, and how drops are detected.

### 10.4. Do Not Rely on Code Review Instead of Runtime Verification

A well-reviewed wrapper can be bypassed by another library, framework upgrade, or new code. Designs need tests and scans covering exception paths, request instrumentation, and production-equivalent environments.

## 11. Reviewing Transport and Storage Architecture

### 11.1. Pipeline Questions to Ask

- Does `producer → collector` enforce authentication, encryption, trust anchors, and scoped send rights?
- Can one service impersonate another source or emit events with a spoofed tenant ID?
- Are there event validation, schema registries/versioning, DLQs, and rejection alerts?
- Do brokers/agents have suitable retention, quotas, retries, and ordering/idempotency?
- Can runtime services or developers modify/delete records in the log store?
- Are replication/backups and restores operable with managed keys and permissions?
- Do search indexes/previews/exports enforce equivalent protection and lifecycles?
- When logs forward to a SIEM/vendor, which account/region/recipient receives them?
- Who owns **producer-side → stored → queryable** reconciliation?

### 11.2. Differentiating Data Types and Transport Paths

Critical audit events may require durable persistence before returning success. Diagnostic logs may use bounded asynchronous buffers with drop policies and alerts. Distributed traces may use controlled sampling. Reviewers must examine those choices explicitly rather than allowing "all logs share one default queue" without a failure model.

### 11.3. Original Events vs. Transformed Events

Collectors sometimes normalize, redact, enrich, or reformat events. Determine:

1. Which fields were transformed and by which rule/version?
2. Where are original events stored, are they protected, and must they be retained?
3. Does sensitive data traverse intermediate hops prior to redaction?
4. How are missing/malformed fields identified?
5. Within what scope can investigators reconcile normalized results against originals?

Do not assume raw logs must be saved at all costs: for secrets/PII, sound design **avoids collecting raw data at the producer upfront**. When originals are needed for approved purposes, separate protections and retention must apply.

## 12. Durability and Failure Semantics: Dropped Events Are a Design Risk

### 12.1. Classic Failure Windows

| Failure Timing | If Using Async App Logger Only | Control Direction |
| --- | --- | --- |
| After DB commit, before logging | Business state mutates, event lost. | Transactional outbox or appropriate atomicity. |
| After publisher sends, before ack | Retries may duplicate events. | Stable event IDs and idempotent consumers/dedup. |
| Collector receives, parser rejects | Event never appears in search. | Schema validation, quarantine/DLQ, alerts. |
| Broker backlog exceeds retention | Events expire before processing. | Capacity/lag monitoring, retention, catch-up plan. |
| Search index fails while store has data | Unsearchable within target SLA. | Stored-vs-indexed reconciliation and recovery tests. |
| KMS or storage outage | Encrypted logs unreadable/unwritable. | Availability/DR design and restore drills. |
| Attacker-induced log flood | Critical events dropped or service degraded. | Quotas, priority, bounded buffers, overload tests. |

### 12.2. Transactional Outbox: When Is It Worth Considering?

For critical business changes (e.g., changing payroll bank accounts), a service can write **both the business record and audit outbox record inside the same DB transaction**. A separate publisher reads the outbox, sends with retries, and consumers deduplicate by event ID. This closes the window where business commits yet crashes erase trails.

Still, outboxes require reviewing **access controls, storage growth, schedulers, cleanup, replays, integrity, DLQs, sink lag, and query completeness**. Nor can the same transaction write an `authorization.denied` event when business work rolls back before touching the outbox; denials require their own appropriate durable path.

### 12.3. "Exactly Once" Requires Scoping

In distributed systems, never accept "exactly once" without clarifying whether it applies to **producer, broker, consumer, or business outcome**. Typically, physical duplicates can arrive while maintaining **one logical event** via IDs/deduplication; what matters is dropping no real events, counting no fake events, and maintaining reconciliation evidence.

### 12.4. Criticality-Based Failure Behavior

If the audit store is unavailable, ultra-sensitive operations may refuse to commit without a durable outbox record; lower-criticality events may accept buffering/retries per SLO. Clearly record:

- Which actions **block**, **degrade**, or **continue with durable queuing**.
- Bounded buffers/quotas, retry policies, timeouts, and circuit breakers.
- Alerts/escalation when lag, drops, or backpressure spike.
- Recovery procedures avoiding fake or duplicate events.
- Who approves availability vs. audit-completeness trade-offs.

Never automatically block every operation whenever the SIEM hiccups; nor silently drop logs on actions carrying mandatory audit requirements.

## 13. Protecting Log Integrity and Provenance

### 13.1. Threat-to-Integrity Controls

| Threat | Review Question | Target Control |
| --- | --- | --- |
| Spoofed producer | Who is permitted to emit `source_service=X`? | Authenticated producer identity, schema-bound source metadata. |
| In-transit tampering | Does transport protect integrity and peer identity? | Secure transport and broker/collector access policies. |
| Collector drops events | Are rejected/dropped counters monitored? | Pipeline health, DLQs, reconciliation. |
| App admin erases trails | Does the runtime role have delete on the audit store? | Privilege separation, protected store, append-oriented controls. |
| Cloud admin alters retention | Do policy edits require approval/independent audit? | Change control, tamper alerts, protected control-plane events. |
| Exported report tampered | Are provenance and chain-of-custody tracked? | Authorized exports, integrity digests/signatures where suited. |

### 13.2. Immutability Does Not Prove Event Truthfulness

Write-once/read-many (WORM), object locks, append-only ledgers, or hash chains resist tampering/deletion depending on configuration and threat models. Yet **an event with a spoofed actor written immutably remains a false event**; an event never emitted by the producer never enters the immutable store. Therefore, design reviews must address **source authenticity, semantic accuracy, completeness, tamper resistance, and retrieval**.

### 13.3. Separation of Duties

Application administrators should not by default hold rights to delete their own application's security logs; record readers must not alter retention; ingest services need not query all stored data. In small teams where person separation is impossible, define peer reviewers, approvals, independent audits, or evidenced compensating controls.

### 13.4. Auditing the Auditors

Queries/exports of sensitive audit data, privilege changes, retention edits, disabling logging, deletion attempts, and key policy changes require appropriate trails. When someone able to alter the logging platform could also erase change records, collect administrative events into an independently controlled domain.

## 14. Reviewing Access Control, Multi-Tenancy, and Privacy

### 14.1. Separating Log Read Access from Log Emission Access

A log-emitting service should not automatically query all tenants' logs; an analyst investigating incidents needs no edit/delete privileges; a collector admin need not read all PII. Review effective IAM, inherited grants, wildcard roles, API keys, third-party integrations, debug access, break-glass, and access reviews.

### 14.2. Tenant Boundaries in the Logging Platform

SaaS platforms often centralize multi-tenant logs. Inspect **query filters, resource ACLs, index partitions, field-level access, export APIs, saved searches, SIEM alerts, and support dashboards**. Do not check only the UI; direct APIs or report exports can bypass tenant scoping.

| Subject | Action | Expected Result |
| --- | --- | --- |
| Tenant A Admin | Queries Tenant A events within granted scope. | Permits only Tenant A data/fields. |
| Tenant A Admin | Calls search API targeting Tenant B. | Denied or scoped safely, leaking no Tenant B metadata. |
| Support with Ticket A | Looks up events needed for Ticket A. | Conditional, scoped/time-bounded, and audited. |
| Application writer | Emits events for its own service. | Cannot read/delete all stored events. |
| SOC responder | Queries multiple tenants within incident scope. | Per approved privileges, JIT if needed, and audited-the-auditor. |

### 14.3. Storage Locations and Copies

Inventories must include collector buffers, brokers/DLQs, hot indexes, cold archives, backups, SIEM vendors, dashboard caches, email/chat-style notifications, and evidence exports. Each destination needs data classification, region/recipient, retention, key/access policies, and owners. For third-party flows, verify contractual/legal obligations and log-delivery responsibilities.

### 14.4. Privacy by Design in Logging

Every event needs a defined purpose, data categories, and retention per policy; masking, aliasing, aggregation, minimization, and role-based access may apply. Never equate pseudonymization with anonymization: given lookup tables or metadata combinations, data subjects may still be re-identified.

## 15. Retention, Archiving, and Legal Hold: Reviewing Log Lifecycles

Retention is more than a day count on a bucket. Design reviews must know which log categories must stay, why, when they can be deleted, where copies sit, and what conditions mandate preserving them.

### 15.1. Layers to Inspect

| Location | Review Concern | Corresponding Evidence / Verification |
| --- | --- | --- |
| Producer buffer / local disk | Sensitive logs kept too long locally or purged prematurely. | Buffer/rotation configs, crash/disk-full tests. |
| Broker / queue / DLQ | Rejected events linger in DLQ beyond policy. | Retention configs, DLQ permissions, lifecycle tests. |
| Hot search index | Overly broad query permissions; indexes retained too long. | Effective search permissions and expiry tests. |
| Cold archive | Unretrievable or missing decryption keys when needed. | Restore/retrieval drills, index/catalog metadata. |
| Backups / replicas | Copies persist after primary expiration. | Backup inventory, retention dependencies, and tests. |
| SIEM / vendor | Copies/correlations/alerts sit outside primary store. | Data-sharing agreements, regions, vendor evidence. |
| Reports / exports / cases | Files generated during investigations have distinct lifecycles. | Authorized exports, access logs, deletion/hold verification. |

### 15.2. Reviewing Questions Against Applicable Obligations

- Does policy specify **event category, classification, basis, owner, retention/triggers**?
- Is retention measured from `occurred_at`, `ingested_at`, or another event?
- Upon expiration, how are primary stores, indexes, DLQs, backups, and exports handled?
- Is there an authorized legal/investigation hold mechanism with scope and review dates?
- When immutable backups cannot delete immediately, how are retention states and access restricted?
- Who can shorten retention, disable lifecycles, or relocate stores? Are edits audited?
- When data subjects or authorities submit data requests, which team assesses obligations and exemptions?

Never apply an arbitrary "30/90/365 days" across every organization. **Requirement sources and data/privacy/legal owner decisions** must be documented; reviewers verify enforceability and verifiability rather than inventing legal retention periods.

### 15.3. Restorability for Investigations

If logs must reside in cold archives for years yet no one knows how to restore them, keys are missing, or metadata is gone, audit objectives fail. Test **restoration, integrity, indexing/querying, permissions, and retrieval latency** against approved thresholds.

## 16. Detection, Monitoring, and Response: Are Logs Usable?

Although logging review focuses on design, always ask **whether consumers can actually detect and investigate events** in priority threat scenarios.

### 16.1. Event-to-Response Path

```mermaid
flowchart LR
    A["Critical action / security signal"] --> B["Authenticated producer"]
    B --> C["Durable capture + validation"]
    C --> D["Protected searchable store"]
    D --> E["Detection / correlation rules"]
    E --> F["Alert routing"]
    F --> G["Triage + incident decision"]
    G --> H["Containment / investigation / retest"]
    C --> MON["Lag / loss / DLQ / source health"]
    MON --> F
```

### 16.2. Reviewing Detection Use Cases

| Detection Use Case | Minimum Data | Design Review Questions |
| --- | --- | --- |
| Repeated cross-tenant denials | Actor/session ref, resource tenant, timestamp, outcome/reason. | Are backend denials logged? Rate/aggregation against floods? |
| Large or anomalous exports | Actor, scope, record count/band, tenant, action/outcome. | Do worker completed events exist, not just API requested? |
| Out-of-band privilege escalation | Grantor, grantee, role, approval, effective time. | Are control-plane events collected and immutable by admins? |
| Anomalous KMS grants | Principal/key ref, operation, resource, policy context. | Does platform emit sufficient detail? How are missing fields handled? |
| Logging disabled | Source ID, config change, who, before/after refs. | Independent alert if primary source is disabled? |
| Collector ingestion outage | Ingest counts, lag, canaries, DLQ, source heartbeats. | Is false green health detected when zero events arrive? |
| Suspicious secret logging | Synthetic secret marker, field/path, and collector rejection. | Detection mechanism avoids exposing real secrets? |

### 16.3. Pipeline Health Telemetry

Signals to inspect include producer heartbeats/canaries, outbox backlog age, broker lag, rejected/dropped events, DLQ depth, ingestion/indexing latency, clock drift, storage capacity, schema compatibility, replication status, access-denied anomalies, and alert routing. **A collector showing zero errors in its own logs does not prove it receives all events**; reconcile sources and synthetic canaries.

### 16.4. Separating "Rule Exists" from "Threat Detected"

A SIEM rule sitting in a repository is **design/implementation evidence**. To prove effectiveness, run an authorized synthetic scenario, confirm the event reaches the rule, an alert fires, reaches the right responder, gets triaged, and triggers action. Measure event → alert → triage latency against targets, and check false positives/false negatives across defined scenarios.

## 17. Reviewing Cloud/SaaS Services and Provider Responsibilities

Many critical log sources sit outside the application: identity providers, managed databases, object storage, CI/CD, KMS, CDNs, firewalls, backup platforms, or monitoring vendors. Reviewers must identify **who emits logs, who enables them, who can read/delete them, who manages retention, and which events the service does not provide**.

### 17.1. Shared Responsibility Matrix

| Component | What Providers Typically Offer | What Organizations Must Verify |
| --- | --- | --- |
| Cloud control plane | API/permission change events per capability. | Enabled on right accounts/regions/services, destinations, effective grants. |
| Identity provider | Authentication/lifecycle/privilege events. | Sources, schemas, coverage, forwarding, access/retention, revoke tests. |
| Managed database | Audit/connection/query settings per service. | Business actions cannot be inferred from SQL logs alone; review DB grants. |
| Object storage | Access/control-plane logs per config. | Export/download semantics, signed URLs, tenant authz, retention. |
| KMS/HSM service | Key state/grant/use events per capability. | Logging enabled and observing right keys/ops; admin rights and anti-tamper. |
| Observability vendor | Ingest/search/alert/retention capabilities. | Exclude extra secrets/PII, check data residency, access/backups/exports. |

A vendor "logging supported" label or audit report **does not prove the organization's sources/components are configured properly**. Verify the scope, valid timeframe, version, and shared responsibility of vendor artifacts.

### 17.2. Vendor Integrations Can Become Leakage Points

Agents/SDKs may auto-capture request bodies or environment variables; SaaS tools may mirror logs for support; alerts may dispatch sensitive data via email/webhooks. Review **data processing/retention, default fields, export permissions, regions, onward transfers, and credential lifecycles** of integrations. Never attach secrets to vendor support tickets for debugging.

## 18. Design Review Checklist: What to Require, What Evidence Grounds Conclusions

Checklists must be answered per resource/flow with **owners, risks, and verification criteria**—never just system-wide "Yes" ticks. Key questions:

| Review ID | Review Question | Design Evidence to Inspect | Acceptance / Negative Check |
| --- | --- | --- | --- |
| **LOG-R01** | Is scope of assets, identities, and flows complete? | Inventory, DFD, integrations, trust boundaries. | Mapped entry points and unknown list. |
| **LOG-R02** | Do critical actions have dedicated event catalogs? | Risk-to-event mapping and owners. | Every high-risk action has trigger/source. |
| **LOG-R03** | Do producers emit accurate event semantics? | Transaction/job design, schema contracts. | Requested/denied/committed/failed distinct. |
| **LOG-R04** | Do actor/resource/tenant come from trusted sources? | Auth/context architecture, authoritative DB. | Forged headers do not alter audit actor/tenant. |
| **LOG-R05** | Are event IDs, times, versions/correlation clear? | Schema and timestamp specifications. | Cross-service + duplicate/out-of-order tests. |
| **LOG-R06** | Excluded unnecessary secrets/PII? | Field allowlists, redaction design, log call inventory. | Marker scans on success/error/debug/traces. |
| **LOG-R07** | Protected against log injection/forging? | Structured serializers, source auth, viewer/export design. | Newline/HTML/CSV marker tests. |
| **LOG-R08** | Do critical events have durable capture? | Outbox/transaction/queue design. | Crashes/retries drop no logical events. |
| **LOG-R09** | Are collector and schema errors monitored? | DLQs, metrics, alert rules, health runbooks. | Parser failures and lag never go silent. |
| **LOG-R10** | Are events retrievable within SLO? | Storage/index architecture, query model. | Source-to-sink retrieval and latency. |
| **LOG-R11** | Do IAM, tenancy, and exports protect logs? | Roles, grants, resource/access policies. | Negative query/export tests by tenant/role. |
| **LOG-R12** | Are original logs resistant to unlawful edits/deletion? | Append/WORM/tamper architecture and key policies. | Unauthorized modify/delete and config change tests. |
| **LOG-R13** | Are log access and config edits audited? | Admin/control-plane event mapping. | Audit-the-auditor, alerts on disabling logging. |
| **LOG-R14** | Do retention and copies have approved sources? | Schedules, legal holds, backup/archive inventories. | Expiry/hold/recovery tests per category. |
| **LOG-R15** | Are encryption, keys, and DR assessed? | Storage/transport/key management, restore design. | Key outages and restore drills. |
| **LOG-R16** | Do logs support detection/response? | Use cases, rule/alert routing, SOC runbooks. | Event-to-alert-to-triage drills. |
| **LOG-R17** | Are dependencies and failure modes clear? | FMEA, overload/backpressure/fallback design. | Collector/PIP/SIEM failure tests. |
| **LOG-R18** | Are provider and third-party scopes reconciled? | Vendor capabilities, data flows, sharing records. | Source coverage and provider evidence. |
| **LOG-R19** | Do schema/logging configs have change gates? | ADRs, PR templates, schema registries, CI checks. | Compatibility/negative tests on schema edits. |
| **LOG-R20** | Are review conclusions bounded with owners? | Findings, risk decisions, release gates. | No Pass on unverified paths. |

### 18.1. Using the Checklist Effectively

For every row:

1. Specify the exact **asset/flow**, not the system generically.
2. State the **claim** to prove and risk severity.
3. Identify existing **artifacts** and version/time.
4. Assess whether the design satisfies logically.
5. Record **post-implementation tests/evidence needed**, never equating design pass with operating pass.
6. When information is missing, mark **Unverified/Needs information** with owner/deadline.
7. When requirements fail, create findings, owners, priorities, and gates.

### 18.2. Never Use One "OK" Across All Layers

A system can have **valid event schemas** yet **lose events on crashes**; have **encrypted storage** yet **let support roles query all tenants**; have **SIEM rules** yet **drop events at collectors**. Record statuses per control and scope rather than collapsing into a single "logging secure" label.

## 19. Artifacts Required After a Review Session

A security design review package may include:

- **Scope sheet:** assets/tenants/environments, flows, assumptions, exclusions/unknowns.
- **DFD/trust-boundary diagram:** producers, collectors, stores, search, consumers, and admin planes.
- **Event catalog:** event types, triggers, actor/resource/outcome semantics, schema versions, classified fields.
- **Control mapping:** requirements, threats, mitigations, and owners.
- **Threat review notes:** abuse cases, attacker capabilities, bypass/failure scenarios.
- **Access/retention design:** IAM, security controls, storage/keys/backups, privacy/legal determinations.
- **Architecture Decision Record (ADR):** options, chosen design, trade-offs, and rationale.
- **Test/evidence plan:** test IDs, environments/builds, expected results, source-to-sink evidence.
- **Findings/action register:** severities, current/target residual risks, remediation, reviewers, and release gates.
- **Review decision:** Approved, Approved with conditions, Rework required, or Needs information per policy.

### 19.1. Distinguishing Evidence Categories

| Level | Examples | What Cannot Yet Be Concluded |
| --- | --- | --- |
| **Design evidence** | DFDs, ADRs, schemas, policy specifications. | Runtime applies it accurately or all entry points are covered. |
| **Implementation evidence** | Java code, IaC, collector configs, dashboards, detection rules. | No drift, no bypasses, no crash losses. |
| **Operating evidence** | Test events/queries, effective IAM, ingestion counters, alert drills. | Out-of-scope environments/timeframes are safe. |
| **Remediation evidence** | Before/after configs, PRs, deployments, negative retests, reviewers. | Closed ticket means zero risk. |

### 19.2. Writing Conclusions Within Evidence Limits

A sound report states: "In build X on staging, change events carry verified actor/resource/outcome without tokens; collector crash paths remain untested and production effective IAM uninspected, leaving durability and query isolation unverified." This is far more useful than claiming "logging is secure."

## 20. Design Decisions: Selecting Solutions and Trade-Offs

### 20.1. Decisions Commonly Requiring Evaluation

| Decision | Option A | Option B | Selection Criteria |
| --- | --- | --- | --- |
| Critical event capture | Async app logger | Transactional outbox/event store | Atomicity with business commit, RPO, complexity, recovery. |
| Log format | Free-text | Structured events + schemas | Queryability, parser safety, cross-service consistency. |
| Storage | Local logs | Protected centralized/segmented store | Tamper/loss risk, admin separation, cost, availability. |
| Ingestion | Best-effort | At-least-once + dedup | Criticality, duplicate handling, backlog bounds. |
| Confidentiality | Log raw requests | Field allowlist/minimization + sanitization | Investigation needs, privacy, secret-leak risk. |
| Access | Broad developer access | Purpose/role/tenant-restricted queries | Operational needs, insider risk, and investigation scope. |
| Retention | Uniform retention everywhere | Per-category schedules + holds | Obligations, data classification, cost, and recovery. |
| Error handling | Fail open silently | Durable buffers, bounded fallback, or block critical actions | Security vs. availability by action risk. |

### 20.2. Sample Decision Rationale

"Selected transactional outbox for `payroll.destination.changed` because the risk of lost auditability post-commit exceeds tolerance. Accepted added publisher, outbox storage, and monitoring costs. Excluded business transaction outboxes for denial events since nothing commits; designed a separate denial path with bounded durable capture. Success will be measured by source-to-store reconciliation and fault-injection tests; remaining dependencies are tracked in the risk register."

An ADR is valuable when recording **why**, assumptions, trade-offs, failure modes, rejected alternatives, and review triggers—not just archiving diagrams.

## 21. Case Study: Reviewing Logging for a Multi-Tenant HR SaaS

### 21.1. Architecture and Requirements

An HR SaaS serves multiple enterprise clients. Components include web/mobile apps, API gateway, identity provider, employee profile service, payroll service, CSV export jobs, object storage, analytics pipeline, support portal, cloud IAM/KMS, databases, brokers, backups, log collectors, SIEM, and archives.

The design team requires logging that supports debugging while enabling investigations into **cross-tenant access, payout changes, data exports, and admin privilege changes**. The system must curb leaks of salary/credentials via logs, protect original events, detect collector outages, and support recovery.

### 21.2. Hypothetical Findings

| Finding ID | Design Observation | Impact | Review Status |
| --- | --- | --- | --- |
| **F-LOG-01** | Middleware prints full Authorization header on API 500s. | Tokens can leak to log stores, dashboards, or vendors. | **Design fail – High**. |
| **F-LOG-02** | Controller logs `payroll.destination.changed` before DB commit. | False successes on rollbacks; untrustworthy forensics. | **Design fail – High**. |
| **F-LOG-03** | Export logs only `export.requested`; worker/storage emit no completion/download events. | Cannot reconstruct whether data was actually generated/delivered. | **Design gap – High/Medium by impact**. |
| **F-LOG-04** | Support portal filters tenants in UI while query API accepts client-sent `tenant_id`. | Cross-tenant reading of sensitive logs. | **Design fail – High**. |
| **F-LOG-05** | Container logs buffer in memory; collector outage triggers no alerts. | Critical events can vanish silently. | **Design fail – High** if mandatory. |
| **F-LOG-06** | Log storage encrypted yet app admin role has delete/retention edit rights. | Trails can be erased post-compromise. | **Design fail – High**. |
| **F-LOG-07** | Bulk export SIEM rule relies on sampled traces. | High-risk events may never reach detection. | **Design gap – High** for critical coverage. |
| **F-LOG-08** | Audit backups exist without key dependency/restore design. | Post-DR retrieval unproven. | **Partial/unverified**. |
| **F-LOG-09** | Log viewer renders untrusted usernames as unescaped HTML. | Dashboard injection risks. | **Design fail – by exploitability**. |
| **F-LOG-10** | Third-party APM captures raw request bodies with no inventory. | Payroll data may flow to out-of-scope recipients. | **Needs investigation**. |

**Severity:** High/Medium here are educational assumptions. Real severities depend on classification, reachability, exploitability, consequences, blast radius, and existing controls.

### 21.3. Reviewing Specific Flows

**Flow A — Payout account change:** review call sites, transaction boundaries, auth context, approvals, minimization, outbox, parsers, and stores. `changed` events reflect commits only; deny/failure paths carry separate semantics. Never store raw bank account numbers.

**Flow B — CSV Export:** API 202 proves only job acceptance. Requires worker outcomes, export object metadata, and download events where capabilities allow. Signed URLs can be shared; download request logs alone do not prove the human recipient if identity binding is missing.

**Flow C — Audit querying:** review principals, ticket scopes, backend tenant filters, query/export APIs, field-level limits, and audit-of-audit. UI filters are insufficient.

**Flow D — IAM/KMS/logging config edits:** events may originate in the cloud control plane rather than the app. Identify sources, toggle permissions, and alert in an independent domain where warranted.

**Flow E — Outages:** collector/broker unavailable, outbox backlogs, parser errors, missing canaries, and restores. Failure behavior needs owners, bounds, monitoring, and test plans.

### 21.4. Sample Review Decision

**Conclusion:** **Rework required** for critical logging and access controls. Releases carrying cross-tenant log reading or logging Authorization headers cannot be approved until fixed and verified per approved gates.

**Blocking closure conditions:** strip raw headers/payloads from producers and side paths; bind commit events to transactions; lock down cross-tenant query APIs; separate audit deletion rights; add export event coverage; design durable capture and collector failure alerts; ensure log viewers encode outputs.

**Parallel tasks:** complete cold archive restore testing, APM provider inventory, SIEM mapping, and retention reviews, with owners and deadlines.

### 21.5. Avoiding False Conclusions

When engineers merge new logging code, that is only **implementation evidence**. Post-deployment requires runtime event tests, query/export permission checks, pipeline loss/injection tests, effective IAM verification, and detection drills. A design review marked **Approved with conditions** is not system-wide assurance certification.

## 22. Java Example: Safe Structured Logging and Audit Context

The Java snippet below illustrates **separating diagnostic logs from auditable business events**, using trusted reference IDs and keeping raw bank accounts/tokens out of logs. It is conceptual; real interfaces/middleware require proper implementation and testing.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

record VerifiedActor(String subjectRef, String actorType) {}
record TrustedResource(UUID id, String tenantRef) {}
record AuditEvent(
    UUID eventId,
    String eventType,
    int schemaVersion,
    Instant occurredAt,
    String actorRef,
    String actorType,
    String tenantRef,
    String resourceRef,
    String action,
    String outcome,
    String requestRef
) {}

interface AuditOutbox {
    // A production implementation must persist atomically with
    // the related business transaction when required.
    void save(AuditEvent event);
}

final class PayrollChangeHandler {
    private static final Logger log =
        LoggerFactory.getLogger(PayrollChangeHandler.class);
    private final AuditOutbox outbox;
    private final Clock clock;

    PayrollChangeHandler(AuditOutbox outbox, Clock clock) {
        this.outbox = outbox;
        this.clock = clock;
    }

    // Invoked inside an approved business transaction boundary.
    void recordCommittedChange(
        VerifiedActor actor,
        TrustedResource employee,
        String serverRequestRef
    ) {
        AuditEvent event = new AuditEvent(
            UUID.randomUUID(),
            "payroll.destination.changed",
            1,
            Instant.now(clock),
            actor.subjectRef(),
            actor.actorType(),
            employee.tenantRef(),
            employee.id().toString(),
            "payroll.destination.change",
            "committed",
            serverRequestRef
        );
        outbox.save(event);

        // Diagnostics: IDs only, never raw bank account or credentials.
        log.info("payroll_change_recorded event_id={} request_ref={}",
            event.eventId(), serverRequestRef);
    }
}
```

### 22.1. Assumptions Reviewers Must Document

- `VerifiedActor` and `TrustedResource` must be constructed by trusted middleware/DB/authority, **never passed straight from client headers**.
- `committed` events are accurate only if **outbox and business updates share a transaction with verified commit semantics**. Method names alone do not guarantee atomicity; production code must enforce proper transaction boundaries.
- An outbox is not yet an event inside a protected store: publishers, retries, dedup, metrics, and query retrieval are still required.
- Actor/tenant/request refs still need validation, classification, length bounds, and log-injection controls.
- When authorization fails before a transaction, never emit `changed`; denials need their own appropriate path.
- Wrapper loggers do not replace reviewing exception handlers, HTTP libraries, framework instrumentation, or APMs.

### 22.2. Anti-Pattern

```java
// Anti-pattern: DO NOT use in production.
log.error("Request failed. Headers: {} Body: {}",
    request.getHeaders(), request.getBody());
```

This snippet can ship tokens, session cookies, and salary details into log stores. Replace with **standardized error codes, operation/resource references, correlation IDs, and safe diagnostics**; sensitive data should only be viewed through authorized business workflows. Collector regex redaction is never a sufficient sole defense once raw payloads leave the application.

## 23. Sample YAML Security Design Review Record

The template below documents **scope, review decision, risks, findings, requirements, and test/evidence plans**. This is an educational sample, not a mandatory vendor/framework schema. Identifiers and timestamps are hypothetical.

```yaml
review_id: "SDR-LOG-HR-008"
service: "SECURITY_SECURITY_ASSURANCE"
chapter: "Security design review"
topic: "Review logging"
decision_status: "rework_required"
reviewed_at: "2026-11-28T10:30:00+07:00"
scope:
  system: "HR SaaS multi-tenant example"
  environments: ["production-design", "staging-verification"]
  tenants: ["tenant-A", "tenant-B"]
  components:
    - "payroll-api"
    - "export-worker"
    - "cloud-iam"
    - "audit-collector"
    - "protected-audit-store"
  entry_points:
    - "web-api"
    - "direct-export-download"
    - "background-job"
    - "admin-control-plane"
  open_unknowns:
    - "Legacy APM raw request capture scope"
requirements:
  - id: "LOG-REQ-01"
    objective: "Sensitive actions have correct event semantics"
    risk_refs: ["R-LOG-02", "R-LOG-03"]
    review_checks: ["LOG-R02", "LOG-R03", "LOG-R08"]
    test_refs: ["LOG-T01", "LOG-T02", "LOG-T08"]
  - id: "LOG-REQ-02"
    objective: "Secrets and sensitive payloads are excluded"
    risk_refs: ["R-LOG-08"]
    review_checks: ["LOG-R06", "LOG-R07"]
    test_refs: ["LOG-T04", "LOG-T05"]
  - id: "LOG-REQ-03"
    objective: "Audit access is scoped, tampering resisted or detected"
    risk_refs: ["R-LOG-06", "R-LOG-07"]
    review_checks: ["LOG-R11", "LOG-R12", "LOG-R13"]
    test_refs: ["LOG-T11", "LOG-T12"]
artifacts:
  data_flow_ref: "DFD-HR-LOG-04"
  event_catalog_ref: "CAT-HR-AUD-03"
  access_design_ref: "POL-AUD-ACCESS-02"
  retention_review_ref: "RET-HR-LOG-01"
  architecture_decision_ref: "ADR-LOG-09"
findings:
  - id: "F-LOG-01"
    severity: "high"
    issue: "Raw Authorization header in error logs"
    owner_role: "Application engineering lead"
    action: "Field allowlist and exception logging remediation"
    required_tests: ["LOG-T04", "LOG-T05"]
    status: "open"
  - id: "F-LOG-04"
    severity: "high"
    issue: "Support API trusts caller-provided tenant"
    owner_role: "Support API engineering lead"
    action: "Enforce authoritative tenant in backend query"
    required_tests: ["LOG-T11"]
    status: "open"
  - id: "F-LOG-05"
    severity: "high"
    issue: "Collector outage silently loses critical events"
    owner_role: "Platform observability lead"
    action: "Durable outbox, bounded retry and alerting"
    required_tests: ["LOG-T08", "LOG-T09"]
    status: "open"
gates:
  before_release:
    - "High-risk findings resolved and independently retested"
    - "Critical event retrieval and access checks pass"
  post_release:
    - "Pipeline health and detection drill reviewed"
    - "Unverified provider source inventory closed"
review:
  facilitator_role: "Security design reviewer"
  business_risk_owner_role: "HR product owner"
  verifier_role: "Security QA"
  approval_ref: "PENDING-DESIGN-DECISION"
  next_review_triggers:
    - "New entry point or event type"
    - "Collector/storage/retention change"
    - "Security incident or logging failure"
```

**Note:** `decision_status: rework_required` is a design decision, not a runtime outcome. `approval_ref: PENDING-DESIGN-DECISION` does not represent approval. Independent assessors must be able to open the underlying artifacts per permissions, rather than trusting a manifest containing links alone.

## 24. Post-Design-Review Test Plan: From Claims to Actual Behavior

Reviews must define upfront which tests must execute once the design is implemented. Cases below use **synthetic accounts, data, and tenants**; expected results are verification criteria, not assertions that a real system passes.

| Test ID | Scenario | Expected | Evidence |
| --- | --- | --- | --- |
| **LOG-T01** | Salary payout update transaction succeeds. | Committed event carries verified actor/tenant/resource and transaction ref; no raw account. | DB state, outbox, store query, and source version. |
| **LOG-T02** | Transaction rolls back / validation fails. | No false committed event; failed/denied event matches catalog. | Business outcome, event comparison. |
| **LOG-T03** | Client sends forged actor/tenant/request IDs. | Event ignores unverified inputs; accurate attribution. | Forged test headers and security context. |
| **LOG-T04** | Error path carries simulated token/PII marker. | No sensitive markers across app logs, APM, broker, SIEM, DLQ. | Controlled marker scans, source/sink results. |
| **LOG-T05** | Debug mode and exception handlers. | No raw bodies, credentials, KMS keys/secrets logged. | Configs, synthetic fixtures, log scans. |
| **LOG-T06** | Username contains newline/control characters. | Does not forge log entries or break parsers. | Structured events, viewer/query outputs. |
| **LOG-T07** | Username carries HTML/CSV formula markers. | Viewers/exports render safely without executing content. | Authorized viewer/export tests. |
| **LOG-T08** | Crash after business commit before publisher ack. | No event lost; retries create no duplicate logical events. | Outbox/event IDs, sink reconciliation. |
| **LOG-T09** | Collector/broker/storage outage or full backlog. | Durable/failure behavior matches design, alerts, recovery. | Fault drills, lag/drop/DLQ, post-recovery queries. |
| **LOG-T10** | Parser receives incompatible schema. | Reject/quarantine/alert without silent drops. | Schema diffs, DLQs, owner actions. |
| **LOG-T11** | Tenant A support queries/exports Tenant B logs. | Denied or returns A only, leaking no B metadata. | IAM, API/query negative tests. |
| **LOG-T12** | App admin attempts modifying/deleting critical audit events. | Prevented or detected per threat model; independent alert. | Policies, tamper tests, change audits. |
| **LOG-T13** | Retention expires while one case holds valid legal hold. | Expiry/hold honors category/scope; held evidence preserved. | Lifecycle rules, verification, approvals. |
| **LOG-T14** | Restoring audit archives/backups. | Data readable/searchable within SLO with right permissions. | Restore drills, key dependencies, query evidence. |
| **LOG-T15** | Request traverses API, queue, worker, and storage. | Accurate correlation/source semantics, clear actor delegation. | End-to-end event IDs and transaction refs. |
| **LOG-T16** | N known-ID source actions executed. | N logical critical events retrievable; duplicates/gaps classified. | Source-to-sink reconciliation. |
| **LOG-T17** | Export builds file, issues link, user downloads. | Accurate stage events without false delivery events. | Worker jobs, object access, event queries. |
| **LOG-T18** | Cloud admin alters IAM/KMS/logging policies. | Control-plane events collected and alerted within scope. | Cloud events, change records, alerts. |
| **LOG-T19** | Synthetic suspicious export. | Event → rule → alert → triage meets approved thresholds. | Detector version, response timeline. |
| **LOG-T20** | New service/region lacks event source mapping. | Inventory review detects gap; action gets owner/deadline. | Resource vs. log-source reconciliation. |
| **LOG-T21** | High load with oversized untrusted inputs. | Critical events never silently dropped or budgets breached. | Buffer/CPU/storage metrics, failure outcomes. |
| **LOG-T22** | Investigator exports audit report. | Scoped export with access audit/provenance and lifecycle. | Queries/filters, export events, protected artifacts. |

### 24.1. Every Test Must Carry Provenance

Record **environment, build, policy/schema version, resource/tenant, synthetic identity, timestamp, preconditions, expected/actual, runner, evidence source, limitations, and finding ref**. Use synthetic fixtures and access-controlled evidence repositories. A dashboard screenshot cannot replace source-to-sink queries with timestamps, filters, and reproducibility.

### 24.2. Sampling and Conclusion Limits

Passing tests in staging does not prove production IAM/collectors match identically. One simulated outage does not cover all outages. When sampling, record population, timeframe, and sampling method. For critical resources, exhaustive checks of all key paths/permissions may be required.

### 24.3. Safety During Testing

Never deliberately cripple production collectors, test injections on unauthorized systems, delete live audits, or exfiltrate real tokens/PII to prove an issue. Use authorized environments, synthetic data, approvals, rollbacks, and monitoring. If real data exposure is discovered, evaluate triggering incident response per authority.

## 25. Traceability and Evidence Packages for Design Review

### 25.1. From Risk to Controls and Conclusions

A review is inadequate if it only notes "needs more logs." Connect the objects:

**Asset/flow → threat/risk → security requirement → design control/decision → implementation → test → evidence → finding/action → residual risk → authorized decision.**

Example for actor spoofing in logs:

| Step | Illustrative ID | Content |
| --- | --- | --- |
| Asset | `DA-HR-LOG-01` | Multi-tenant payroll access audit events. |
| Threat | `R-LOG-01` | User spoofs actor/tenant via headers to conceal unauthorized access. |
| Requirement | `LOG-REQ-ATTRIB-01` | Events must use verified principals and authoritative resource tenants. |
| Design control | `CTRL-LOG-SOURCE-01` | Separate trusted context from caller inputs and validate at producers. |
| Review check | `LOG-R04` | Review actor/resource/tenant provenance and trust boundaries. |
| Test | `LOG-T03` | Forged headers never alter actual actor/tenant. |
| Evidence | `EV-LOG-03` | Request fixtures, runtime auth context, queried events, build version. |
| Finding | `F-LOG-11` if failed | Wrong logged actor, risk owner, and specific action. |
| Decision | `DEC-LOG-04` | Reviewer/risk owner makes gate decision based on evidence. |

### 25.2. Design Evidence vs. Operating Evidence

| Evidence Type | Examples | Value and Limitations |
| --- | --- | --- |
| **Design** | DFDs, event catalogs, schemas, ADRs, IAM/retention designs. | Shows intended objectives and architecture; does not prove runtime. |
| **Implementation** | Logging call sites in code, IaC, collector pipelines, dashboards, detection rules. | Shows it was built, yet may be undeployed or drifted. |
| **Operating** | Source/sink reconciliation, negative IAM, event retrieval, tamper tests, and alert drills. | Proves accurate behavior in tested environment, timeframe, and version. |
| **Remediation** | Before/after configs, PRs, deployment evidence, retest results, reviewers. | Supports closing findings; merged PR alone is insufficient. |

### 25.3. Seven Factors Determining Evidence Quality

1. **Coverage:** are entry points, asset classes, tenants, services, background jobs, and control planes complete?
2. **Accuracy:** are event semantics, actors, outcomes, timestamps, and data origins verified?
3. **Completeness:** are there independent sources to detect lost events rather than merely counting sink arrivals?
4. **Freshness:** does evidence remain valid after releases, policy/collector edits, or config drift?
5. **Provenance:** who collected it, from which system, via which query/filter, on which build/schema version, and when?
6. **Integrity:** are artifacts protected against unauthorized alteration/deletion, with hashes/chain of custody where appropriate?
7. **Privacy and independence:** are secrets/PII protected, reviewer access scoped, and independent assessment duties proportional to risk?

Never cite a log file hash as proof that **every action was completely logged**; hashes only verify files were not altered relative to a trusted baseline. Reconcile against business or control-plane sources using verifiable investigative procedures.

### 25.4. Example Evidence Manifest

```yaml
manifest_id: "EVM-SDR-LOG-008"
design_review_ref: "SDR-LOG-HR-008"
assessment_scope:
  environment: "staging"
  build_ref: "HR-BUILD-124"
  resources: ["payroll-api", "export-worker", "audit-store"]
  tenants: ["tenant-test-A", "tenant-test-B"]
  reviewed_at: "2026-11-28T11:10:00+07:00"
artifacts:
  - id: "EV-LOG-ARCH-01"
    category: "design"
    source: "Architecture decision and data-flow diagram"
    control_ref: "LOG-R01"
    result: "design_documented"
    storage_ref: "protected-evidence-store:EV-LOG-ARCH-01"
  - id: "EV-LOG-TEST-02"
    category: "operating"
    source: "Synthetic token marker test"
    test_ref: "LOG-T04"
    expected: "No token-like marker in captured sinks"
    actual: "Marker found in APM error record"
    result: "failed"
    finding_ref: "F-LOG-01"
    storage_ref: "protected-evidence-store:EV-LOG-TEST-02"
  - id: "EV-LOG-TEST-03"
    category: "operating"
    source: "Cross-tenant support query negative test"
    test_ref: "LOG-T11"
    expected: "Tenant-A user cannot read Tenant-B events"
    actual: "Export API returned Tenant-B metadata"
    result: "failed"
    finding_ref: "F-LOG-04"
    storage_ref: "protected-evidence-store:EV-LOG-TEST-03"
  - id: "EV-LOG-IAM-04"
    category: "implementation"
    source: "Audit store role/resource policies"
    control_ref: "LOG-R12"
    result: "implemented_unverified"
    limitation: "Production effective policy test pending"
    storage_ref: "protected-evidence-store:EV-LOG-IAM-04"
review:
  reviewer_role: "Security design reviewer"
  verifier_role: "Security QA"
  risk_owner_role: "HR product risk owner"
  decision_ref: "DEC-LOG-04"
  outstanding_actions: ["ACT-LOG-01", "ACT-LOG-04"]
protection:
  classification: "restricted"
  access: "Need-to-know review/audit"
  retention: "Per approved evidence policy"
```

The manifest records **references to protected artifacts**, never storing real tokens or sensitive payloads. Values like `failed` and `implemented_unverified` are sample outcomes, not representative of a live system.

## 26. Findings, Severity, and Release Gate Conditions

### 26.1. Anatomy of a Good Finding

| Field | Required Content |
| --- | --- |
| `finding_id` / date | Identifier, review/test timestamp, and reviewer. |
| Asset, flow, tenant, environment | Location, data, and affected entities. |
| Requirement/control refs | Expected criteria and related decision/trust boundary. |
| Observed design flaw | Specific broken diagram, code path, policy, or behavior. |
| Evidence, confidence, limitations | Source artifacts and open unknowns. |
| Exploitability/impact | Consequences, blast radius, exposure, and attacker prerequisites. |
| Current mitigation | Immediate interim limits within authority. |
| Root cause/action owner | Root flaw to fix and accountable person. |
| Acceptance/retest | Required positive/negative/runtime tests that must pass. |
| Due date, review gate | Deadline, priority, and release conditions. |
| Residual risk decision | Authorized authority and acceptance/rejection status. |

### 26.2. Accurate Status Classification

| Conclusion | When to Use |
| --- | --- |
| **Design approved** | Design meets criteria in scope with recorded assumptions; runtime verification still required upon deployment. |
| **Approved with conditions** | Remaining conditions have owners, deadlines, gates, and proper authority; does not auto-clear release. |
| **Rework required** | Architectural flaw or critical unmet requirement exists. |
| **Needs information / Unverified** | Insufficient data to conclude; discovery actions assigned. |
| **Implementation verified in scope** | Code/configs reconciled against specific scope/version. |
| **Operating pass in scope** | Runtime tests/evidence satisfy defined criteria within scope. |
| **Failed** | Evidence violates conditions; never mask with N/A. |
| **N/A with reason** | Proven, reviewed justification that control does not apply. |

If someone says "review approved" yet the record states only design approved, never infer production log retention, IAM, or source-to-sink tests passed.

### 26.3. Current Residual vs. Target Residual Risk

**Current residual** is the risk remaining under controls actually operating in the real environment with valid evidence. **Target residual** is the expected level once new safeguards are implemented and verified.

Example: migrating from in-memory async logging to an outbox has only a merged PR. **Current residual risk has not yet dropped** because production can still drop events. Only after deployment, crash/retry/reconciliation tests, and verifying log stores/alerts can the risk owner re-evaluate.

### 26.4. Closing the Finding Loop

1. Confirm affected scope: sources, entry points, data classes, tenants, and consumers.
2. Assess containment if live exposure/incidents are indicated.
3. Fix root causes rather than masking a single log line.
4. Check for the same defect across other sources/SDKs/agents.
5. Deploy to the proper environment and test against approved expected/actual criteria.
6. Collect fresh evidence, record limitations, and reassess risk.
7. Independent reviewer or authorized party verifies; only then close finding/update gate.

An exception must have an owner, scope, rationale, compensating controls, expiration, review triggers, and approval authority. It cannot waive mandatory obligations or erase an evidenced finding.

## 27. RACI and Accountable Review Cadences

**R** = Responsible (executes), **A** = Accountable (final ownership), **C** = Consulted, **I** = Informed. Each row in the example has **one A**; organizations must tailor to actual authority.

| Activity | Leadership (LD) | Data/Product Owner (PO) | Engineering (ENG) | Platform/Observability (PLAT) | Security/GRC (SEC) | QA/Assessor (QA) | Privacy/Legal (PRIV) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Define risks and business investigation questions | I | **A/R** | C | C | R | C | C |
| Determine privacy/retention obligations | I | C | C | C | R | C | **A/R** |
| Approve business event catalog | I | **A** | R | C | R | C | C |
| Design producers/schemas and safe logging | I | C | **A/R** | R | C | C | C |
| Design collectors/storage/IAM/DR | I | C | R | **A/R** | C | C | C |
| Facilitate security design review | I | C | R | R | **A/R** | R | C |
| Write test plans and verify runtime | I | C | R | R | C | **A/R** | C |
| Operate detection/alerting/response | I | C | C | **R** | **A** | C | C |
| Remediate application defects | I | C | **A/R** | C | C | R | C |
| Remediate collector/IAM/log storage defects | I | C | C | **A/R** | C | R | C |
| Compile evidence and report gaps | I | C | R | R | **A** | **R** | C |
| Accept residual risk within authority | I | **A** | C | C | R | C | C |
| Risks exceeding authority | **A** | R | C | C | R | C | C |
| Periodic program and major-change reviews | **A** | R | R | R | R | C | C |

### 27.1. Who Must Attend Reviews?

At minimum: system/data owners, someone knowledgeable in producer code, the log pipeline owner, and a security reviewer. For PII/retention or vendor-shared events, include Privacy/Legal; for detection/response, include SOC/incident teams; for control plane/KMS, include platform/key owners.

### 27.2. Avoiding Rubber-Stamp Reviews

Ensure reviewers have **standing to challenge assumptions and halt releases when gates fail** per process. When the design author is also the primary approver and can delete evidence, require peer review or compensating controls. Records should capture key debates/trade-offs, not signatures alone.

## 28. Metrics Measuring Logging Design and Assurance Quality

| KPI/KRI | Definition with Denominator | Limitations |
| --- | --- | --- |
| **Design review coverage** | Reviewed flows/critical assets / total reconciled flows/assets. | Incomplete inventory inflates percentage. |
| **Event catalog completeness** | Risk-critical actions with event trigger/schema/owner / total scoped actions. | Documentation alone does not prove runtime. |
| **Critical event source-to-sink coverage** | Event types with capture/retrieval tests / total critical event types. | Staging tests do not automatically represent production. |
| **Attribution quality** | Events with verified actor/tenant/resource in test sample / total needing attribution. | Populated fields do not guarantee accuracy. |
| **Sensitive-field leakage** | Call sites/sinks leaking token/PII markers above policy, by severity. | Marker tests cover only tested fixtures and paths. |
| **Schema rejection & DLQ age** | Rejected/quarantined events and unprocessed age, by source/version. | Data never reaching collectors is absent from denominator. |
| **Durability/reconciliation** | Retrievable logical events vs. known source actions, per window. | Needs independent source reconciliation and dedup handling. |
| **Ingestion/search latency** | Occurred→ingested→searchable percentiles by event class. | Averages hide high-tail delays/late events. |
| **Audit access isolation** | Query/export paths with negative IAM/tenant tests / total high-risk paths. | Dashboard pass does not cover export APIs. |
| **Tamper/change control coverage** | Stores/configs with grant reviews and tamper tests / total high-risk targets. | WORM enabled does not prove source authenticity. |
| **Retention & recovery verification** | Categories/copies tested for expiry/hold/restore / total in scope. | Backup success is not restore pass. |
| **Detection-to-response** | Test scenarios producing triaged/acted alerts / total planned scenarios. | Does not prove all attacks will be caught. |
| **Finding aging** | Unverified High/Critical findings by age and blast radius. | Closed tickets do not replace retests. |
| **Stale design evidence** | Design artifacts overdue post-trigger or mismatched with deployed versions. | Cannot count as Pass. |

### 28.1. Dashboards That Avoid Hiding Risk

A dashboard displaying "98% of sources sending logs" can still fail catastrophically if the missing 2% are **the payment destination API or KMS admin plane**. Report by asset criticality and failure type: **Missing, Incorrect, Unprotected, Unsearchable, Unverified**. Growing log volume does not indicate better review quality.

### 28.2. Trigger-Based Reviews Over Fixed Schedules Alone

Approved designs must be revisited when: adding APIs/jobs/tenants, changing classification or processing purpose, switching logging frameworks, enabling production debug, changing outboxes/brokers/collectors, switching indexes/SIEMs/vendors, changing keys/IAM/retention, or encountering log leaks, outages, or incidents. These triggers often matter more than periodic calendar schedules.

## 29. Common Anti-Patterns in Logging Design Reviews

| Anti-Pattern | Why Is It Hazardous? | How to Review and Remediate |
| --- | --- | --- |
| Asking only whether logging is enabled. | Unknown which events are needed, who the actor is, or if searchable. | Risk-to-event mapping, schemas, and source-to-sink tests. |
| Logging full request/response bodies. | Can persist tokens, PII, raw payroll data. | Field allowlists, classification, redaction, and marker tests. |
| Treating Info/Debug logs as audit trails. | Critical audit records vanish when levels/sampling change. | Dedicated event contracts/durable paths for critical actions. |
| Using client headers for actor/tenant. | Attackers can forge attribution trails. | Verified security context and authoritative resource mappings. |
| Logging "success" before transaction commit. | False successes or lost trails after rollbacks. | Separate request/commit; atomic outboxes where required. |
| Omitting denial events. | Loses evidence of unauthorized access/probing. | Define triggers, rate/priority limits, and flood protection. |
| Using trace IDs as identity evidence. | Correlation proves neither identity nor privileges. | Verified actors, decision refs, tenant/resource attribution. |
| Skipping log-injection checks. | Untrusted strings can forge lines, break parsers, or XSS viewers. | Structured serialization, escaping, and output/export tests. |
| Keeping logs only on hosts/apps. | Host compromise can erase forensic evidence. | Protected stores, independent access, tamper detection. |
| Assuming KMS/encrypted storage makes logs safe. | Query/delete rights may be broad; events can still spoof origin. | Effective IAM, least privilege, source authenticity tests. |
| Trusting vendor "log supported" claims for coverage. | May not be enabled on target regions/resources/events. | Shared responsibility and runtime source inventories. |
| Omitting direct downloads and background jobs. | Misses real effects occurring after 202 responses. | Map `API → queue → worker → storage` and job events. |
| Counting events at collector without source reconciliation. | Events dropped before collectors stay invisible. | Business source-to-sink reconciliation, canaries. |
| Claiming "exactly once" without scope. | Retries/drops/duplicates may still occur. | Event IDs, semantics, dedup, and fault tests. |
| Dropping events on parser errors. | Logging platform loses forensic trails silently. | DLQs/quarantines, alerts, schema compatibility tests. |
| Using one arbitrary retention period everywhere. | May breach privacy/obligations or lose evidence. | Approved per-category retention, legal holds, copy inventory. |
| Checking only dashboard UI permissions. | Query/export APIs may return cross-tenant data. | Negative tests across all search/export paths. |
| Allowing audit admins to delete logs and deletion trails. | Hard to detect tampering by privileged actors. | Separation, protected control-plane events, alerts. |
| Treating existing SIEM rules as proven detection. | Events might not reach rules or alerts go untriaged. | Event-to-alert-to-response drills. |
| Treating merged PRs as resolved findings. | Runtime, IAM, collectors, and indexes may still differ. | Deployment evidence, effective state, retests, independent reviews. |
| Marking legacy unknowns as N/A. | Conceals high-risk blind spots. | Unknown/unverified, owners, deadlines, compensating controls. |
| Treating every alert as an incident. | High noise causes responders to ignore true signals. | Detection tuning, severities, and documented triage. |

### 29.1. Three Scenarios That Easily Fool Reviewers

**(1) "All JSON fields present" from the wrong source:** `actor_ref` appears in every event, yet is pulled from a client-controlled request body. Passing schema validation does not mean trustworthy attribution.

**(2) "Zero tokens found in logs" with incomplete coverage:** scanned only one hot index while ignoring APM, DLQs, traces, backups, or vendor exports. One negative scan does not prove the entire pipeline is secret-free.

**(3) "100% of events arrived at the collector" without tracking missing source events:** 100% covers only what reached the collector. Independent sources, transaction/job IDs, and reconciliation are needed to spot events that never arrived.

## 30. Practice Exercise: Logging Review for a Healthcare Appointment Platform

**Context:** a multi-tenant SaaS appointment platform for clinics storing contact details, schedules, visit notes within approved functional scope, email/SMS notifications, and a support portal. Components include API gateway, identity provider, application services, message queue, workers, databases, object storage, analytics warehouse, error monitoring SaaS, audit store, SIEM, and backups.

During the review, the team observes:

- An interceptor can log `Authorization` headers when APIs error.
- An appointment update API logs only `update success`, lacking resource/tenant or transaction ID.
- The SMS worker pulls queue events without knowing which API user initiated them.
- The error-monitoring SDK automatically captures request bodies in production.
- Support portal log filters check tenant only in the frontend UI.
- A shared service account exports logs and alters retention.
- The collector buffers in memory without drop alerts; SIEM stays green from other services' logs.
- An event schema renames `userId` to `actorId`; old detection rules are left unupdated.
- Cold archives are encrypted yet keys/restore remain untested.
- An SMS provider retains payloads and delivery metadata with no data-flow or retention mapping.

### 30.1. Learning Tasks

1. **Scope review:** identify data assets, classifications, business risks, identities, roles, tenants, and recipients; document assumptions and unknowns.
2. **Draw DFD and trust boundaries:** map every path from API/job/cloud/provider to collectors, stores, dashboards, and archives; mark bypass entry points.
3. **Risk-to-event matrix:** at least 8 threat scenarios (wrong-tenant reads, impersonation, sensitive payload leaks, privilege tampering, log loss, injection, retention drift, provider failures).
4. **Event catalog:** at least 12 event types with triggers, sources of truth, actor/resource/tenant, action/outcome, version, and required/forbidden fields.
5. **Design decisions:** compare app logger vs. outbox for schedule updates, source events for SMS delivery, collector outage handling, and access/retention.
6. **Review logging call sites:** pinpoint 5 places capable of logging secrets or wrong actors; propose structured logging/allowlists and marker tests.
7. **Log injection threat model:** analyze newlines/control characters, HTML viewers, CSV exports, and spoofed producers; specify protective designs.
8. **Review IAM/tenant separation:** which principals write, read, query, export, delete, and manage logging configurations; is separation enforced?
9. **Privacy and retention:** identify which events need personal data, copies across APM/SMS vendors/backups/notifications, and who confirms obligations.
10. **Test plan:** select at least 15 tests from LOG-T01 to LOG-T22 covering positive/negative, commit/rollback, crash/retry, lost events, tenant queries, DLQs, detection, and restores.
11. **Evidence manifest:** record design/implementation/operating artifacts, sources, builds, environments, timestamps, expected/actuals, limitations, protected storage, and reviewers.
12. **Findings and gates:** classify at least 6 findings by severity, owner, containment, remediation, retest, and review decision; identify pre-release blockers.
13. **Metrics:** design a dashboard beyond log volume covering source-to-sink coverage, secret leakage, rejects/drops, query isolation, stale evidence, and aging findings.
14. **Change scenario:** a new release adds physician notes to events; describe triggers reviewing privacy, schemas, logs, collectors, consumers, and retention before deployment.

### 30.2. What Submissions Should Contain

A minimum review package includes DFD/flow inventory, event catalog, 20 checklist questions evaluated within scope, an ADR on critical event capture, a risk-control-test table, review findings, an evidence plan, a RACI, and release gate decisions. Unverified items require owners and deadlines rather than Pass marks.

**Passing criterion:** another reviewer can trace **business events and actions → investigation questions → sources/flows → event schemas/controls → threats/tests → evidence → findings → retests → decisions**, clearly seeing which data remains unverified. All experiments use synthetic data in authorized environments; never inspect live logs or real patient records.

## 31. Self-Check Questions

**1. How does logging review differ from checking whether logging is turned on?**  
Reviews verify what must be logged, where, whether sources/semantics are right, whether logs are safe/durable/searchable, and how to prove it. An enabled flag shows only intended config or one source's status.

**2. Why are data-flow diagrams and trust boundaries needed?**  
To reveal where logs are emitted, tampered with, leaked, or dropped, who holds access, and which copies sit outside the primary pipeline.

**3. Does an event containing actor/resource/outcome fields prove accuracy?**  
No. Authoritative origins, transaction semantics, and emission timing must be checked; populated fields can still be spoofed by clients.

**4. Why avoid logging full request bodies for "complete evidence"?**  
Because they easily capture secrets/PII, widen exposure, and may exceed processing purposes. Use minimal event fields, trusted IDs, and fetch supplementary details through authorized workflows.

**5. Why inspect exception handlers and APMs as well?**  
They may capture headers, query parameters, environment variables, or raw payloads stripped by business loggers.

**6. How does log injection differ from SQL injection?**  
Log injection targets log record boundaries, parsers, viewers, or exports; it can forge events or execute rendered payloads. Mitigate with structured serialization, validation, and output encoding.

**7. When is a transactional outbox useful?**  
When critical events must persist durably alongside business transaction commits. It narrows the lost-trail window, yet still requires publisher, retry, dedup, sink, and retrieval tests.

**8. Why does an event ID differ from a correlation ID?**  
Event IDs identify logical events for deduplication/reconciliation; correlation IDs link steps across requests/jobs without proving identity, permissions, or transaction outcomes.

**9. Does a WORM/immutable store prove events are always accurate?**  
No. It helps resist edits/deletion within scope, without proving producers emitted everything or actors were authentic.

**10. Why run negative tests against dashboards, search APIs, and exports?**  
Because UIs may hide Tenant B logs while APIs or saved queries still leak out-of-scope data.

**11. Does having a SIEM rule mean threats are detected?**  
No. You must prove events reach the rule, alerts fire, responders receive/triage them, and responses meet targets.

**12. Is checking hot-index retention configs sufficient for retention review?**  
No. Reconcile brokers, DLQs, cold archives, backups, vendors, alerts, and evidence exports, plus legal holds where applicable.

**13. Does counting all events at the collector prove no logs are lost?**  
No. Events dropped prior to the collector stay invisible. Reconcile against known source events/transactions.

**14. During a collector outage, should business operations always continue and drop logs?**  
No. Failure behavior depends on criticality and approved thresholds; critical mutations may demand durable outboxes/blocking, while minor logs allow fallbacks/buffers.

**15. Does a design review pass equal an operating assurance pass?**  
No. Design pass proves the proposed architecture is sound within scope; runtime demands deployment, testing, and evidence for the exact environment/version.

**16. When may current residual risk be lowered?**  
Only when controls take effect and are verified by valid evidence, followed by risk-owner/authority evaluation. Merging PRs or drafting policies is insufficient.

**17. If a log source lacks visibility for inspection, should it be marked N/A?**  
No. Mark Unknown/Unverified with owner, deadline, and risk/compensating controls if needed.

**18. What must trigger re-reviewing a logging design?**  
New data paths/APIs, schema/SDK/collector/provider swaps, IAM/retention edits, secret leaks, outages, incidents, or changed obligations.

## 32. Summary

**Logging review evaluates the architecture and design of log sources, transport flows, storage, access permissions, data protection, and usability as evidence.** It asks not merely "are there logs?" but challenges **whether events carry accurate semantics, whether actors/tenants/resources have trusted origins, whether secrets leak, whether log injection/forging is prevented, whether critical events survive failures, whether logs resist tampering/deletion, and whether they can be retrieved on time and turned into detection/response**.

In **SECURITY_SECURITY_ASSURANCE**, the assurance chain connects **asset/flow inventories → threat models → logging requirements → event catalogs → security design reviews/ADRs → controls and implementation → positive/negative/failure tests → provenance & runtime evidence → findings/remediation/retests → residual risks → authorized decisions → continuous assurance**. Only by separating **what is designed, what is implemented, and what is proven operating within defined scope** can organizations produce honest, auditable logging conclusions useful to both engineering and operations.
