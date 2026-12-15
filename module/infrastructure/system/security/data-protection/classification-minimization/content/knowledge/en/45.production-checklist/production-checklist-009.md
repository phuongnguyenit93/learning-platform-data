# Logs and Exports Protected: Production Checklist for Classification, Minimization, and Copy Control

A booking API is heading to production. The Spring Boot application already has authentication, HTTPS, and database encryption. However, debug loggers still record the entire `BookingRequest`, exception handlers print SQL parameters containing emails, trace exporters forward HTTP headers to a SaaS APM, a batch CSV export can pull records across all tenants, download URLs stay valid far too long, and expired export files persist in object versions and backups. Dashboards display "zero violations" because export flows are not monitored against effective permissions.

The question **"Are logs and exports protected?"** cannot be answered with an HTTPS toggle or setting `log level=INFO`. You must prove that **unnecessary data never enters logs, traces, or exports**, retained data follows accurate classification, purpose, recipient, tenant, and retention rules, read/write/download rights are bounded by scope, copies are inventoried, and verification evidence does not exceed tested boundaries.

This lesson belongs to the **Production Checklist** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module objective is designing data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing boundaries; practicing masking, collection restriction, retention, deletion, and protecting logs, copies, and test data throughout the full lifecycle. **The direct topic is "Logs and Exports Protected"**: a production acceptance gate that can be evaluated, tested, measured, and decided as GO/NO-GO based on actual observed behavior.

> **Scope and Limits:** Example asset names, requirements, timeframes, source code, roles, rules, and thresholds in this lesson illustrate synthetic systems. Legal obligations, log retention durations, preservation mandates, personal data export rights, and data-transfer policies must be confirmed by authorized authorities. Never use production PII or secrets for fixtures, never delete held backups or records, and never grant overly broad permissions outside approvals just to pass a checklist.

### Learning Outcomes

After this lesson, learners will be able to:

- Identify **logs, traces, metrics, audits, exceptions, export files, downloads, CSV/XLSX/PDF artifacts, browser caches, CI artifacts, object versions, backups, and vendor copies** as assets/copies requiring control.
- Define production readiness around **what data is logged/exported, for whom, why, for how long, where, by what mechanism, and with what verification evidence**.
- Design **allowlisted structured logging**, true masking/redaction, sanitization, log access separation, integrity, retention, and incident handling; distinguish observability logs from audit evidence.
- Build **export data contracts** governing purpose, recipient, fields/rows/tenants, granularity, lifecycle, permissions, secure delivery, and revocation.
- Practice **Spring Boot/Java, PostgreSQL/RLS, YAML policies, JSON audit evidence, Mermaid diagrams, PromQL, and pseudocode**, alongside CSV formula injection, spreadsheet safety, and object-version lifecycle checks.
- Evaluate **TLS, KMS, presigned URLs, rate/volume limits, short-lived credentials, object IAM, multi-tenant isolation, DLP/egress, and APM/SIEM/SaaS contracts** accurately according to each control's real limits.
- Author **100 test cases**, incident runbooks, a multi-tenant case study, 25 lab exercises, and a GO/NO-GO checklist to catch defects before cutover.
- Report truthfully as **`PASS_FOR_SCOPE`, `BLOCKED`, `REVIEW_REQUIRED`, `PARTIAL`, or `UNKNOWN`** rather than assuming "all safe" from a single log level, SQL query, or HTTP 200.

## 1. Understanding the Production Question: What Is Protected, and Within What Scope?

A sound production checklist asks more than "Are logs enabled?" or "Does export have authentication?". It asks:

- Can sensitive data enter application logs, gateway logs, traces, metrics, audits, SIEMs, alerts, crash dumps, or support tickets?
- Does the export genuinely need raw records, or can it serve aggregated/minimized outputs?
- Can only authorized actors generate and download exports, scoped to the right tenant and purpose?
- Post-generation, do files enforce ACLs, encryption, expiry, broad-link prevention, and download/cache controls?
- Do retention and deletion rules cover sources, staging, object versions, queues, vendors, backups, and browser copies?
- Are legal holds and data subject requests coordinated rather than blindly deleting everything or keeping everything?
- Does real evidence exist, including **`DENY`/`FAIL`** negative tests run inside isolated environments?
- When sensors or vendors cannot be observed directly, are **`UNKNOWN`/`PARTIAL`** states reported with assigned owners?

### 1.1. Distinguishing Attainment Levels

| Status | Meaning |
| --- | --- |
| `NOT_ASSESSED` | No tests or evidence collected yet |
| `REVIEW_REQUIRED` | Unclear data, permissions, retention, or authority |
| `BLOCKED` | Mandatory prerequisite unmet or critical flaw present |
| `PASS_FOR_TESTED_SCOPE` | Passed tests within stated scope and timeframe |
| `PARTIAL` | Partially verified; some sinks or identities unverified |
| `UNKNOWN` | Insufficient visibility or adequate verification method |
| `APPROVED_EXCEPTION` | Exception with proper authority, scope, expiry, and compensating controls |

Never collapse `PARTIAL` into `PASS` simply to hit a release deadline. **Production readiness** demands clear risk policies and approval gates—never a flat percentage masking critical failures.

### 1.2. Scoping Boundaries

Apply across **application APIs, background jobs, audit/security logs, APM/metrics, gateways/proxies/WAFs, databases/brokers, manual/automated exports, CI/test artifacts, file delivery, customer downloads, and SaaS vendors**. If a source is missing from inventory, explicitly list it as excluded/unknown rather than assuming absence.

## 2. Data and Copies Inside Logs and Exports

A single booking begins as an HTTPS request and spreads across many surfaces:

~~~mermaid
flowchart TD
    A["Client request / customer record"] --> B["Spring Boot API / jobs"]
    B --> C["Structured app logs"]
    B --> D["Audit and security events"]
    B --> E["Traces / metrics / alerts"]
    B --> F["Export query and projection"]
    F --> G["Job staging / temp files"]
    G --> H["Object storage versions"]
    H --> I["Download URL / browser / client"]
    F --> J["Webhook / SaaS / vendor"]
    C --> K["Agent / SIEM / logging vendor"]
    D --> K
    E --> L["APM and dashboard"]
    H --> M["Backup / replication / archive"]
    J --> N["Vendor logs / copies / backup"]
    O["Classification / purpose / tenant / retention"] --> B
    O --> F
    P["RBAC/ABAC, IAM, egress, audit"] --> C
    P --> H
~~~

### 2.1. Never Treat Logs as "Outside the Data Lifecycle"

Logs routinely capture IPs, timestamps, user/tenant refs, API paths, SQL statements, error strings, document fragments, and auth tokens. Even without emails, combining stable IDs and timestamps remains linkable. Logs therefore require explicit classification, purpose, access rules, retention, and disposal.

### 2.2. Every Export Is a New Data Product

A CSV/PDF/XLSX/ZIP file or streaming export is not a "harmless snapshot." It acquires its own recipient, purpose, columns, rows, classification, and lifetime. Permitting a user to view one record in the UI never grants automatic authority to dump whole tables for one tenant or across tenants.

### 2.3. Copy Inventories Must Separate Active and Historical Artifacts

| Copy | Example | Commonly Missed Gap |
| --- | --- | --- |
| App log | JSON `INFO` event | Raw arguments, nested exceptions |
| Audit | Actor, action, outcome | Stable identifiers and retention |
| Trace | Span attributes, baggage | PII propagating across vendors |
| Metric | Prometheus labels | High cardinality, user IDs |
| Job staging | Temp CSV on disk | Crash/cancellation cleanup |
| Output object | Report v1/v2 | Versioning, signed URLs |
| Email attachment | Scheduled report | External forwarding |
| Browser cache | Downloaded file | Client-controlled copies |
| Broker retry/DLQ | Export job message | Raw payload in failure envelope |
| Backup | Immutable snapshot | Reappearance on restore |
| Vendor | BI/APM/email/cloud storage | Contracts, retention, attestation |
| CI/test | JUnit XML, screenshots | Artifacts holding raw fixtures |

## 3. Core Risks: Confidentiality, Integrity, Availability, and Purpose

### 3.1. Exposure Through Debugging

Validation failures can make exception handlers print full request bodies, JWTs, query params, bound SQL values, or stack traces; log aggregators then replicate those bytes across regions. **`Log level=ERROR`** never stops error strings from exposing raw PII.

### 3.2. Oversharing Through Exports

A reporting endpoint needing only counts that runs `SELECT *` or serializes entities leaks contacts, notes, billing details, and held/restricted values. HTTPS protects only transit bytes—it never verifies necessity.

### 3.3. Correlation Creates Linkability

Correlation IDs, `sourceRecordRef`, and exact timestamps/routes can still link back to individuals despite lacking direct names. Restrict to safe opaque refs, enforce least privilege and bounded retention, and keep user IDs out of metric labels.

### 3.4. Audit Integrity

If operators can edit or delete audit logs to conceal unauthorized export reads, audit trails lose trustworthiness. Separate write, read, and admin privileges, enforce tamper-resistant append protections matched to threat models, preserve clock/event ordering, and maintain evidence chains.

### 3.5. Availability and Resource Exhaustion

Unbounded bulk exports lacking size, timeout, or concurrency caps cause DB lockups, OOMs, full temp disks, storage spikes, or production degradation. **Limits, quotas, and timeouts** operate alongside security; never bypass access checks to "improve performance."

### 3.6. Purpose Creep and Secondary Recipients

An export built to resolve billing disputes can later get reused for marketing, AI training, or unapproved vendors. Classification, purpose, and recipient contracts must follow the artifact, not stay isolated on the source table.

## 4. Production Gate: GO, NO-GO, and Exception Conditions

### 4.1. Minimum Conditions

1. **Log/export sink inventory:** scope, owners, and data classes defined.
2. **Data minimization:** zero unneeded raw PII/secrets, including on failure paths.
3. **Business authorization:** tenant, purpose, recipient, operation, and window enforced at runtime.
4. **Export formats/outputs:** allowed fields/rows, CSV injection protection, redaction, download IAM.
5. **Retention/copy lifecycle:** logs, temp files, object versions, vendors, backups, restore guards.
6. **Observability/audits:** safe metadata, alerting, source health, and evidence.
7. **Tests:** positive/negative synthetic suites passing across critical cases.
8. **Ownership/risk review:** exceptions and unknowns approved or tracked by proper authority.

### 4.2. When to Block Release

Any test proving logs record **production credentials**, support agents pull **cross-tenant raw records**, exports reach **unauthorized recipients**, or download buckets stay **unapproved public** is a critical blocker requiring halt/containment per policy. Never offset it with 99% passing scores elsewhere.

### 4.3. When Exceptions Are Permitted

Exceptions require **exact reason, data class, actors, tenant/cohort, destination, operation, temporary window, approver, compensating controls, expiry, monitoring, and retest plan**. Never use open-ended "risk accepted" notes to justify raw secrets or PII in logs indefinitely.

### 4.4. Checklists Are Not Legal Compliance Certificates

Checking "protected" demands evidence citing source, timestamp, method, scope, and independent review. Sector/regional legal duties require Legal/Privacy confirmation rather than equating technical illustrations with legal sign-off.

## 5. Classification Inventory for Log and Export Fields

### 5.1. Classification by Field and Content

| Field / Kind | Illustrative Data Class | Production Handling |
| --- | --- | --- |
| Event code | Non-sensitive operational code | Allowed in structured logs |
| Safe correlation ref | Linkable / internal | Restricted access/retention; never high-cardinality metric labels |
| Customer email/phone | Personal contact | Never log raw; export only per approved purpose |
| Payment/health-like detail | Highly sensitive per policy | Neither log nor export unless strictly mandated |
| Auth token/session cookie | Secret credential | Never log, never include in exports |
| API key/private key | Secret | Never log/expose; rotate if exposed |
| Free-text notes | Unknown potentially sensitive | Never auto-log; review before export |
| IP/user-agent/precise location | Linkable metadata | Minimize and review retention/access |
| Query parameter | Mixed / untrusted | Never log raw; allowlist safe codes |
| Booking status code | Business metadata | Loggable if approved |
| Aggregate count | Derived | Check small-group inference |
| CSV formula cell | Untrusted string | Spreadsheet-specific sanitization |

### 5.2. Unknowns and Schema Drift

If a new endpoint adds `customer_private_notes`, serializers and log templates must not emit it automatically. Unknown fields/paths require classification and purpose review prior to appearing in DTOs, events, or logs. "No PII detected" may signify detector blindness rather than `PUBLIC` proof.

### 5.3. Free Text Is High Risk

Support notes, stack traces, user comments, exception text, and LLM prompts hold unpredictable content. Log controlled safe reason codes rather than free text; exports require reviewed redaction and explicit authorization when justified.

### 5.4. Labels Do Not Self-Enforce

Marking a JSON property `SECRET` in a catalog does not stop a logger from printing it without suppression. Bind classification metadata to schema tests, serializer allowlists, DLP, and egress controls, then verify at runtime.

## 6. Structured Logging: Minimal Events at the Source

### 6.1. A Useful Yet Minimal Log Event

~~~json
{
  "eventType": "booking_validation",
  "eventVersion": 2,
  "severity": "WARN",
  "occurredAt": "2026-11-30T09:00:00Z",
  "componentCode": "BOOKING_API",
  "actionCode": "CREATE",
  "outcome": "DENIED",
  "reasonCode": "INVALID_STATUS_TRANSITION",
  "correlationRef": "synthetic-safe-trace-ref",
  "policyVersion": 3,
  "customerDataIncluded": false
}
~~~

`correlationRef` remains linkable and requires restricted access and retention; `eventType`, `actionCode`, and `reasonCode` must come from controlled enums rather than raw user input.

### 6.2. Wrong: Logging Whole Objects

~~~java
// Anti-pattern: toString() can dump emails, notes, and tokens.
log.info("request={}", request);
log.error("failed user={} payload={}", user, request, error);
~~~

### 6.3. Better: Logging Safe Enumerated Fields

~~~java
log.info(
    "booking create result action={} outcome={} reason={}",
    "CREATE",
    safeOutcomeCode,
    safeReasonCode
);
~~~

If `safeOutcomeCode` or `safeReasonCode` derives from raw user strings or exception messages, it is unsafe. Use enums/allowlists and validate outputs.

### 6.4. Structured Logging Helps Yet Is Insufficient Alone

JSON loggers can auto-serialize `Map`s containing tokens; logback encoders can inject MDC keys; HTTP interceptors print headers. Always verify **actual formatted bytes arriving at the sink**, not merely `log.info` lines in source code.

### 6.5. Versioned Log Schemas

Log contracts specify exact keys, types, classifications, consumers, retention, and redaction. Additions trigger CI schema diffs rather than middleware silently injecting raw headers or bodies.

## 7. Context/MDC, Trace IDs, and Correlation Privacy

### 7.1. Context Propagation

Requests carry `traceRef`, business operation codes, and actor role categories. Keep MDC free of full emails, external tenant IDs, JWTs, cookies, device fingerprints, and raw queries.

### 7.2. Tenant References Still Need Classification

Internal tenant IDs can identify business customers. Detailed logs may include `tenantRef` inside restricted cases; high-cardinality metric labels must omit `tenantRef`, substituting broad cohorts/types where aggregation is needed.

### 7.3. Cleaning Up Thread-Local and Reactor Contexts

Thread pools and reactive pipelines can bleed MDC values from request A into request B without proper cleanup/propagation. Test cross-request/tenant log isolation using synthetic fixtures so stale tenant context never leaks.

### 7.4. Sampling Is Not Data Removal

Head/tail trace sampling reduces volume, yet every sampled trace can still leak raw PII. Enforce attribute allowlists and producer-side redaction prior to sampling; sampling optimizes cost/performance without replacing minimization.

### 7.5. Trace Viewers Require Access Authorization

Trace explorers correlate requests with specific bookings/cases. Govern APM project/environment access, lookup audits, and case-scoped reviews; never share screenshots carrying sensitive contexts publicly.

## 8. Exception Handling, SQL Logs, and Error Responses

### 8.1. Failure Paths Commonly Leak Raw Values

- Validation errors echoing rejected values.
- SQL/JDBC debug modes printing bound parameters.
- Hibernate SQL logs embedding literal values.
- Deserialization exceptions quoting raw JSON snippets.
- HTTP client wire logs printing `Authorization` and `Cookie` headers.
- Retries/DLQs persisting original payloads.
- Crash/heap dumps retaining plaintext secrets.
- Support tickets auto-attaching unfiltered log excerpts.

### 8.2. Client Error Response

~~~json
{
  "errorCode": "BOOKING_VALIDATION_FAILED",
  "safeMessage": "Invalid request.",
  "correlationRef": "synthetic-trace-017"
}
~~~

Never return stack traces, SQL, customer data, or sensitive internal IDs. `correlationRef` enables authorized lookups inside restricted audit stores.

### 8.3. Stack Traces Do Not Always Need Deletion

Stack traces aid diagnostics, yet require origin sanitization, access limits, retention bounds, and safe grouping. Never treat unchecked exception messages containing user input as safe. Emit **exception class + controlled `errorCode`**, confining full internal traces to restricted debugging channels under policy when strictly needed.

### 8.4. Never Disable Audits to Stop Log Leaks

When loggers leak PII, fix schemas, redaction, and sink ACLs—never turn off mandatory security audits lacking an approved compensating control. Audits prove who exported or modified policy without needing raw payloads.

### 8.5. Production Log-Level Policy

Gate `DEBUG`/`TRACE` behind time-bound break-glass workflows with safe content defaults. Still inspect `INFO`/`WARN`/`ERROR` paths continuously. Prevent deployment profiles from accidentally enabling system-wide HTTP wire logging.

## 9. HTTP Gateways, Reverse Proxies, and WAF Access Logs

### 9.1. Request URLs Can Hold PII

Query strings may carry emails, phones, tokens, or signed URL credentials. Gateway access logs recording full URIs leak secrets before Spring filters even run. Design routes with opaque IDs or request bodies where appropriate, and scrub sensitive query keys directly at the gateway.

### 9.2. Header Allowlists

Log strictly needed header codes; strip **`Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, session IDs, and forwarded sensitive tokens**. User-Agent and IP constitute personal/linkable metadata requiring purpose, truncation/coarsening, and retention review.

### 9.3. WAF Rule Logs and Request Sampling

WAF/security appliances often store matched request snippets. Audit payload sampling, blocked body capture, vendor regions, and log permissions. Blocked attack events do not make storing full raw payloads harmless.

### 9.4. CDN Caches and Export Links

Export downloads can inadvertently cache inside CDNs or shared proxies. Enforce proper `Cache-Control` headers and authenticated content rules; `no-store` at origin does not erase previously downloaded client copies. Verify exact CDN/proxy caching behavior for signed object URLs.

### 9.5. Unified Error Middleware

Both gateway 4xx/5xx handlers and app mappers must uphold safe error contracts, never echoing `Authorization` headers or PII in bodies or logs. Run negative checks across both proxy and application sinks.

## 10. APM, Metrics, SIEM, and Vendor Observability

### 10.1. APM Agents Easily Capture Unintended Data

HTTP spans, DB spans, baggage, exception strings, log correlation, and browser RUM can stream raw URLs, SQL literals, user attributes, or IDs to third-party APMs. **Inspect agent defaults** per version and vendor behavior rather than assuming "agents only collect latency."

### 10.2. Separate Policies per Sink

| Sink | Purpose | Mandatory Controls |
| --- | --- | --- |
| App structured logs | Diagnostic status | Safe keys/values, access, retention |
| Security audit | Actor/action accountability | Append integrity, least privilege |
| HTTP gateway | Traffic and threat telemetry | Path/query/header scrubbing |
| APM spans | Performance tracing | Attribute/baggage allowlists |
| Prometheus | Aggregate metrics | Low cardinality, zero PII labels |
| SIEM | Security alert correlation | Restricted ingest, access, retention |
| Support tickets | Incident tracking | Zero raw attachments by default |
| Cloud provider logs | Control-plane/service audit | IAM, regions, lifecycles |
| Vendor telemetry | External processing | Contracts, recipients, backups, proof |
| CI artifacts | Build/test diagnostics | Synthetic fixtures, short TTLs |

### 10.3. Metrics Must Never Carry Customer IDs

Prometheus time series persist long-term, replicate via `remote_write`, and resist per-customer deletion. Never put emails, `accountRef`, IPs, `exportObjectKey`, or `traceRef` into labels. Use bounded enums: **`component_code`, `outcome`, `reason_code`, `data_class_tier`, `sink_type`**.

### 10.4. SIEMs Are Not Raw Payload Lakes

Security audits need `eventRef`, `actorRole`, privileged actions, target categories, outcomes, timestamps, and `evidenceRef`—never raw request bodies or file attachments. Log forwarders and subscriptions act as egress recipients requiring governance.

### 10.5. Test End-to-End at Vendor Boundaries

Verify fake sentinel markers never reach outbound APM payloads or log shipper batches. Do not merely grep local files and assume vendor pipelines are clean; inspect exporter configs, allowed fields, and authorized mock collectors.

## 11. Security Audits: Accountable Without Cloning Raw Data

Audit records support forensics, accountability, and access verification. They do not need full user records or exported files inside them to prove an action occurred.

### 11.1. Standard Audit Event for Exports

~~~json
{
  "eventType": "data_export_decision",
  "eventVersion": 2,
  "occurredAt": "2026-11-30T10:00:00Z",
  "actorRoleCode": "TENANT_REPORTER",
  "principalRef": "synthetic-safe-actor-ref",
  "tenantScopeCode": "TEST_TENANT_A",
  "purposeCode": "BOOKING_MONTHLY_REPORT",
  "policyRef": "DATA_EXPORT_POLICY_V3",
  "requestedOutputCode": "BOOKING_AGGREGATE",
  "recipientCode": "APPROVED_ACCOUNT_PORTAL",
  "decision": "ALLOW_MINIMIZED_EXPORT",
  "jobRef": "synthetic-job-017",
  "rawRecordContentIncluded": false
}
~~~

`principalRef` and `tenantScopeCode` remain linkable; restrict audit vault reads, define retention, and enforce review. Pull status codes strictly from enums rather than raw user text.

### 11.2. Separate Three Log Tiers

1. **Application diagnostic logs:** errors, latency, statuses, components.
2. **Security/access audits:** who acted, what policy/approval decided it.
3. **Record/disposition evidence:** retain/dispose/hold per scope, method, verifier.

Never dump all three into one bucket and set infinite retention for debug logs. Equally, never purge security audits on a temporary export TTL when longer compliance obligations govern them.

### 11.3. Integrity Protections

- Separate write privileges from admin/delete rights.
- Enforce tamper resistance via append controls, integrity verification, and retention locks where appropriate.
- Restrict case-specific audit searches to authorized readers.
- Ensure reliable event timestamps alongside source/system versions.
- Alert on collector lags or gaps.
- Maintain an independent audit path for root/privileged activity.

A log file hash holds value only when the baseline, chain of custody, and hash-creation permissions are trustworthy. Never call storage "immutable" if the same executor can delete both logs and checksums.

### 11.4. Auditor Logs Also Need Controls

Auditors searching by `subjectRef` generate query logs holding identifiers; confine exact lookups to restricted stores and keep them out of general metrics. Providing evidence to Legal requires purpose approval and redaction where appropriate.

### 11.5. Audit Success Does Not Prove Export Legitimacy

An `"export completed"` log confirms job execution, not that fields, tenants, or recipients obeyed policy. Bind audit events to data-sharing contracts and output verification in the exact scope.

## 12. Dedicated Retention and Disposal per Log Type

### 12.1. Log Retention Is Not One Global TTL

| Log Type | Review Basis | Control Guidance |
| --- | --- | --- |
| Debug/troubleshooting | Operational diagnostics | Minimal fields, short bounded window |
| Security access audits | Security/accountability duty | Restricted, integrity-locked, approved schedule |
| Payment/business audits | Record mandates | Independent authority and schedule |
| API/gateway traffic | Reliability/security | Scrubbed URIs/headers and IP handling |
| APM traces | Performance profiling | Post-sanitization sampling |
| SIEM findings | Incident/security review | Case-scoped retention and holds |
| Export job audits | Transfer accountability | Metadata-only, independent lifecycle |
| CI/test logs | Synthetic QA proof | Isolated short-lived artifacts |

Exact retention spans depend on purpose, jurisdiction, contracts, holds, and approved record schedules—never hardcode 7, 30, or 365 days blindly everywhere just because a tool defaults to it.

### 12.2. "Log Rotation" Is Not Global Deletion

Rotated application logs may linger in compressed archives, agent buffers, SIEM indexes, cloud buckets, old object versions, and backups. Maintain per-sink inventories with retention and disposal evidence.

### 12.3. Holds and Incidents

Active security incidents may require preserving relevant logs, yet holds never authorize repurposing those logs for marketing or AI. Separate **preservation** from **authorized processing**. Never wipe held logs just to polish retention KPIs.

### 12.4. Access Controls While Logs Remain Retained

Retained logs must enforce least privilege, encryption, and tenant/record boundaries. A log meeting its retention window yet greppable for raw contacts by every engineer fails protection.

### 12.5. Per-Sink Verification Claims

A lifecycle job reporting `SUCCESS` proves only its targeted action—never physical erasure across snapshots, replicas, vendor backups, or client downloads. Report **`VERIFIED_FOR_SCOPE`**, **`PARTIAL`**, or **`UNKNOWN`**.

## 13. Secrets and Credentials in Logs and Exports

### 13.1. Never Rely on "Nobody Reads the Logs"

`Authorization` headers, JWTs, refresh tokens, API keys, signing keys, DB credentials, password-reset URLs, and private keys must never enter logs, traces, or exports. Log administrators can be compromised, and leaked tokens allow immediate replay.

### 13.2. Why Regex Redaction Alone Is Insufficient

- Secrets arrive in unusual encodings (base64, URL-encoded) or nested JSON.
- Error messages concatenate tokens with text breaking regex patterns.
- Users paste credentials into free-text support notes.
- APM agents capture headers before app filters run.
- Crash/heap dumps and wire debuggers bypass app loggers.
- Scrubbing a local file leaves historical SIEM and vendor copies untouched.

Primary defense: **prevent capturing raw secrets at the source**, use field allowlists, safe error codes, agent-specific filters, and secret scanners in QA/CI.

### 13.3. Responding When a Secret Leaks

1. Contain access/evidence per incident authority.
2. Identify secret type, validity, exposure breadth, and potential/actual misuse.
3. Revoke/rotate credentials with secret owners and check dependencies.
4. Inspect log sinks, backups, exports, tickets, and CI using safe metadata.
5. Clean up or retain under incident hold and legal authority.
6. Verify the leak path is closed using inert fake credentials.
7. Never paste the exposed secret into new tickets or chats to "verify."

### 13.4. Redaction Can Create False Assurance

Replacing tokens with `"[REDACTED]"` in a viewer does not prove original strings were stripped from backend payloads, indexes, or vendor storage. Verify raw sink formats and exact pipeline outputs in isolated tests.

### 13.5. Credential Exports Differ From Business Data

Account migrations may follow dedicated protocols for password hashes/keys under strict security approvals, yet routine booking exports must never include password hashes or credentials. Enforce strict separation of authority.

## 14. Before Designing an Export: Is a File Really Needed?

Dashboards showing monthly booking cancellation rates rarely need row-level CSV dumps. **Computing at the source** and returning aggregates cuts copies, egress, and exposure risk.

### 14.1. Prioritize Minimal Output Formats

1. **No export:** query at source inside a privileged service and return a boolean/status decision.
2. **Aggregated report:** counts, rates, and cohorts with inference review.
3. **Derived records:** status codes and coarse time buckets instead of raw attributes.
4. **Minimized row-level export:** strictly approved columns and rows.
5. **Raw exception:** strictly when justified with added safeguards.

This ordering is not absolute: a 1-person cohort leaks identity, and dataset matching might rely on approved tokenization—both still require valid purpose/recipient sign-off.

### 14.2. Sample Business Requirement

"Report completed bookings per center and month for Tenant A." Output needs only `monthBucket`, `centerCode`, and `completedCount`—omitting emails, phones, notes, payment references, exact timestamps, and internal customer IDs.

### 14.3. Exporting Personal Data Under Valid Subject Requests

Data subject access/export requests may legitimately call for record-level data; that **does not justify opening bulk raw export roles broadly**. Enforce strict identity/scope/authority checks, third-party redaction where applicable, and secure delivery under Privacy/Legal policies.

### 14.4. Accuracy Alongside Privacy

Aggregations must verify timezones, `NULL`s, duplicates, cohort borders, denominators, and suppression rules. Never emit broken numbers just to minimize PII; verify both business utility and privacy.

## 15. Export Contracts: Mandatory Preconditions Before File Creation

### 15.1. Contract Fields

| Field | Question |
| --- | --- |
| `exportType` / `contractVersion` | Which approved report template applies? |
| `requester` / `actor` | Verified identity and active permissions? |
| `purposeRef` | Why is this export required? |
| `recipientRef` | Who receives and processes it? |
| `tenant` / `recordScope` | Which exact rows are permitted? |
| `allowedFields` | Which explicit columns/JSON paths? |
| `disallowedFields` | Excluded secrets and unnecessary PII |
| `classification` | Output label aligned with source data |
| `transformation` | Aggregate, redact, mask, or tokenize |
| `queryShape` | Filters, joins, pagination, sort order |
| `volume` / `size` | Row/byte limits and escalation thresholds |
| `destination` / `region` | Where files are sent and stored |
| `encryption` / `KMS` | Who can decrypt and with which keys? |
| `retention` / `expiry` | `T0`, TTL, and hold exceptions |
| `accessWindow` | When creation and download are valid |
| `audit` / `evidence` | Job, approval, method, and report scope |
| `change` / `exception` | Owner, expiry, and re-review triggers |

### 15.2. Client Export Parameters Are Not Approvals

An HTTP body passing `purposeRef=LEGAL_AUDIT` and `recipientRef=TRUSTED_INTERNAL` is untrusted input. Backends must check authoritative registries and grants rather than trusting matching strings from clients.

### 15.3. Empty Field Projections Must Never Fall Back to `SELECT *`

Many APIs accept `fields=[]` and silently serialize every attribute. Explicitly test empty and unknown field lists to confirm they `DENY`/`REVIEW` or emit a minimal approved default—**never auto-expanding**.

### 15.4. Contract Versions and Schema Evolution

If a source table adds a sensitive field or a recipient switches vendors/regions, policy review must run before publishing updates. Output schemas need explicit allowlists rather than inheriting ORM entities, dynamic JSON maps, or GraphQL selections.

### 15.5. Contracts Extend Through Recipient Lifecycle

Export completion does not establish approved retention or clean copy handling. Copy inventories must cover temporary staging, final objects, downloads, vendor ingestion, backups, and disposal proofs—marking `UNKNOWN` wherever provider visibility ends.

## 16. Export Permissions: Distinct From `VIEW` and Storage Admin

### 16.1. Access Matrix

| Actor | `VIEW` | `CREATE_EXPORT` | `DOWNLOAD` | `DELETE_EXPORT` | `SHARE_VENDOR` |
| --- | --- | --- | --- | --- | --- |
| Customer | Own records per policy | Case-specific self-data | Own approved artifact | Per policy/retention | Not by default |
| Support agent | Restricted/masked cases | Never raw bulk by default | Case-scoped | Never purge audit evidence | No |
| Tenant analyst | Approved aggregates | Approved report types | Own tenant reports | Per policy | Post-approval |
| Tenant admin | Scoped organization | Never global cross-tenant | Scoped | Per role | Not by default |
| Platform / DBA | Technical operations | Never substitutes Data Owner approval | No raw business downloads by default | Approved custodian | Not by default |
| Export worker | Read projection & write object | Executes approved jobs | Never browses arbitrary raw exports | Scoped cleanup | Approved destinations only |
| Records / Legal | Metadata, audits, holds | Case-authorized | Case-scoped | Approval/hold enforced | Per authority |
| Vendor | Approved minimal subset | Never runs arbitrary DB exports | Contract-scoped | Return/delete evidence | Never self-delegates subprocessor |

### 16.2. Separate `CREATE` From `DOWNLOAD`

Allowing any user who guesses an unauthenticated job URL to download another user's approved export is broken authorization. Downloads must recheck ownership, tenant, current recipient role, purpose, job status, expiry, and current lifecycle policy rather than relying solely on random UUIDs.

### 16.3. Attribute-Based Access Control

Evaluate principal, resource, action, tenant, classification, purpose, recipient, environment, timestamp, legal holds/retention/corrections, and schema. When classification is `UNKNOWN` or registries fail, never fail open for bulk/destructive actions.

### 16.4. SoD and Approvals

Someone requesting a high-risk raw export should not self-approve risk exceptions or self-verify disposal when policy demands independent checks. Small teams can employ dual approvals or monitored timebound break-glass reviews.

### 16.5. DBAs Are Not Business Export Owners

DBAs manage schemas and backups—not business justification to pull customer tables onto laptops. Separate SQL maintenance roles, backup restoration privileges, reporting workloads, and business content access.

## 17. PostgreSQL: Eliminating `SELECT *` and Enforcing Tenant/Field Scope

Synthetic PostgreSQL samples illustrate **minimum-output query design**, not a standalone authorization engine. Parameter binding, tenant auth, and actual DB roles require dedicated implementation and tests.

### 17.1. Synthetic Seed Data

~~~sql
CREATE SCHEMA IF NOT EXISTS production_check_demo;

CREATE TABLE production_check_demo.bookings (
    tenant_ref TEXT NOT NULL,
    booking_ref TEXT NOT NULL,
    center_code TEXT NOT NULL,
    booked_at TIMESTAMPTZ NOT NULL,
    status_code TEXT NOT NULL,
    customer_email TEXT,
    customer_phone TEXT,
    support_notes TEXT,
    PRIMARY KEY (tenant_ref, booking_ref)
);

INSERT INTO production_check_demo.bookings
    (tenant_ref, booking_ref, center_code, booked_at,
     status_code, customer_email, customer_phone, support_notes)
VALUES
    ('tenant-test-a','booking-001','center-1',
     '2026-11-20T09:00:00Z','COMPLETED',
     'fake-a@example.invalid','000-000-0001','fake note A'),
    ('tenant-test-a','booking-002','center-1',
     '2026-11-21T09:00:00Z','CANCELED',
     'fake-b@example.invalid','000-000-0002','fake note B'),
    ('tenant-test-b','booking-003','center-2',
     '2026-11-22T09:00:00Z','COMPLETED',
     'fake-c@example.invalid','000-000-0003','fake note C');
~~~

### 17.2. Anti-Pattern

~~~sql
-- Wrong for a report needing only counts:
SELECT * FROM production_check_demo.bookings;
~~~

Once output reaches files or BI notebooks, all PII and notes become unmanaged copies. Transport encryption does not fix overbroad queries.

### 17.3. Aggregating at the Source

~~~sql
SELECT
    date_trunc(
        'month',
        booked_at AT TIME ZONE 'UTC'
    ) AS month_bucket,
    center_code,
    COUNT(*) FILTER (
        WHERE status_code = 'COMPLETED'
    ) AS completed_count
FROM production_check_demo.bookings
WHERE tenant_ref = :trusted_authorized_tenant_ref
  AND booked_at >= :from_instant
  AND booked_at < :until_instant
GROUP BY month_bucket, center_code
HAVING COUNT(*) >= :reviewed_group_threshold;
~~~

Threshold suppression lowers inference risk slightly without guaranteeing anonymization; differencing across overlapping queries can expose small cells. Enforce query-shape, rate, and privacy controls alongside explicit calendar/timezone rules.

### 17.4. Views and Effective Privileges

~~~sql
CREATE VIEW production_check_demo.booking_report_projection AS
SELECT tenant_ref, booking_ref, center_code, status_code
FROM production_check_demo.bookings;

-- Projection only; never grant raw table SELECT
-- to a BI principal limited to reading aggregates.
~~~

Even this view exposes per-booking rows, failing minimization when only counts are needed. Security semantics of views, owners, `GRANT`/`REVOKE`, RLS, and functions vary across PostgreSQL configurations—test with real database principals.

### 17.5. Enabling RLS Alone Is Insufficient

~~~sql
ALTER TABLE production_check_demo.bookings
    ENABLE ROW LEVEL SECURITY;
ALTER TABLE production_check_demo.bookings
    FORCE ROW LEVEL SECURITY;
~~~

These two statements create neither tenant policies nor trusted contexts. Production requires `USING`/`WITH CHECK` predicates, role/grant audits, and `BYPASSRLS`/superuser verification. If callers can run arbitrary `SET` session variables, `tenantRef` is untrusted. Never grant direct SQL to principals able to spoof session context.

### 17.6. Positive Controls

Seed Tenant B, verify Tenant B data genuinely exists using an authorized reader, then verify Actor A is denied reading/exporting B. Never confuse zero rows returned against an empty table with working isolation.

## 18. Large Exports: Streaming, Pagination, Snapshot Consistency, and Quotas

### 18.1. Avoid Loading Everything Into RAM

Use bounded chunking, cursors, or driver streaming rather than materializing full `CustomerDTO` lists in memory. Streaming still emits raw PII if unfiltered—**authorization and field projection must happen prior to streaming**.

### 18.2. Pagination Pitfalls

Offset pagination on mutable tables skips or duplicates rows; keyset or snapshot consistency must align with business semantics. Where exports intersect consent/deletion/hold updates, enforce current policy at dispatch/download per approved design.

### 18.3. Export Reproducibility

Track `planRef`, query shape, `schemaVersion`, source snapshot/time, approved tenant cohort, row count, output checksum/size, and verifier—never store raw result rows inside audit journals.

### 18.4. Rate, Volume, and Concurrency Controls

- Cap concurrent jobs per user/tenant per approved risk policy.
- Enforce maximum output bytes, row counts, and worker concurrency.
- Apply DB statement timeouts and resource groups.
- Alert on anomalous volume, timing, or destination shifts.
- Ensure job cancellation cleans up temporary artifacts.
- Implement backpressure and idempotent retries without spawning duplicate files.

Select real production thresholds from workload SLAs and risk models rather than copying demo constants.

### 18.5. Consistency Never Substitutes for Necessity

A transactionally consistent snapshot of the entire DB remains oversharing if the report needed only counts. Evaluate data accuracy and minimization independently at go/no-go.

## 19. CSV Exports: Formula Injection and Safe Encoding

CSV cells carrying untrusted strings starting with **`=`, `+`, `-`, `@`** (or parsed as formulas after leading whitespace/control characters) can trick spreadsheets into executing formulas upon opening—known as **CSV/spreadsheet formula injection**. Evaluate files **as rendered by target spreadsheet clients**, not merely RFC syntax.

### 19.1. Synthetic Test Strings

~~~text
=1+1
+SUM(1,2)
-1+2
@SUM(1,2)
  =HYPERLINK("https://example.invalid","fake")
<TAB>=1+1
<CR>=1+1
ordinary free text
"quoted, field"
value with newline
~~~

These lines are non-personal test fixtures. Spreadsheet parsers and locales vary; verify all officially supported clients.

### 19.2. Standard CSV Escaping Is Insufficient

RFC 4180 quoting handles commas, quotes, and newlines to preserve CSV framing, yet **does not neutralize spreadsheet formula execution**. Once parsed into a cell, untrusted formulas still evaluate.

### 19.3. Core Mitigations

- Omit raw free text when unneeded for purpose.
- Enforce explicit data types per output field.
- When exporting untrusted text to spreadsheets, sanitize/encode via an **approved target-client strategy**, verifying real readers and preventing prefix stripping during round-trip re-imports.
- Prefer structured XLSX writers locking cells explicitly to `STRING` type where viable, testing compatibility.
- Never blindly assume a leading single-quote prefix works cleanly across every consumer or import/export cycle.
- Audit XLSX workbooks for formulas, data validation rules, macros, and external links.
- Inspect generated outputs with synthetic markers pre-delivery.

### 19.4. Other CSV Failure Modes

Delimiter/quote/newline escaping, UTF-8/BOM handling, `NULL` formatting, line endings, and Excel auto-typing (stripping leading zeros or mangling IDs/dates) all affect output. Formula defenses must preserve legitimate data fidelity.

### 19.5. End-to-End Verification

Create a fake contact note starting with formula-like prefixes, export CSV, open it inside supported spreadsheet clients in isolation, and confirm values render purely as literal text with zero formula triggers or external requests. Never inject live URLs or real credentials into test fixtures.

## 20. XLSX, PDF, ZIP, and Complex Structured Exports

### 20.1. XLSX Workbooks

- Explicitly assign text cell formatting so IDs are never cast to numbers or dates.
- Never build formulas from untrusted inputs.
- Exclude external links, macros, and sensitive sheet properties.
- Treat sheet protection realistically: worksheet passwords do not substitute for file encryption or IAM.
- Inspect hidden worksheets, comments, custom document properties, and embedded objects for raw PII.
- Test rendering on target clients alongside schema allowlists.

### 20.2. True PDF Redaction

Drawing black boxes over text frequently leaves underlying searchable text layers, annotations, attachments, metadata, OCR streams, or incremental PDF revisions intact. **True redaction** strips restricted content structurally via approved tooling, verified with text extraction, metadata dumps, and version checks.

### 20.3. ZIP / Export Bundles

Multi-file ZIP exports require per-artifact classification, allowlists, and manifests. Guard against zip-slip/path traversal on creation/extraction, decompression bombs, duplicate entries, and rogue files. Any ZIP encryption must comply with cryptographic policy—never send the decryption password in the same email as the ZIP.

### 20.4. Document Metadata

Author names, org fields, edit histories, GPS/EXIF tags, hidden sheets, attachments, and generator comments leak hidden context. Scrub metadata per export format rather than checking only visible rows/pages.

### 20.5. Export Format Contracts

Explicitly define MIME types, filename rules, character encoding, `Content-Disposition`, schema versions, row caps, classification banners, audit `jobRef`, and expiration. Never embed emails, customer IDs, or sensitive ticket subjects in filenames, and never reflect arbitrary client-supplied filenames verbatim.

## 21. Export Job Lifecycle: Pending, Generated, Available, Expired, Disposed

### 21.1. Stateful Accountability

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: policy/tenant/purpose invalid
    REQUESTED --> APPROVED: authorization and contract
    APPROVED --> RUNNING: worker starts
    RUNNING --> FAILED: processing or policy error
    RUNNING --> GENERATED: file sealed and verified
    GENERATED --> AVAILABLE: secure delivery gate
    AVAILABLE --> EXPIRED: access window ends
    EXPIRED --> DISPOSAL_PENDING: approved lifecycle
    DISPOSAL_PENDING --> VERIFIED_FOR_SCOPE: per-sink verification
    DISPOSAL_PENDING --> PARTIAL: copies unknown/failure
    PARTIAL --> DISPOSAL_PENDING: remediation
    FAILED --> DISPOSAL_PENDING: temp cleanup
    DENIED --> [*]
    VERIFIED_FOR_SCOPE --> [*]
~~~

### 21.2. Never Generate Files Prior to Approval

Enqueuing a `POST /exports` worker that queries raw datasets before verifying permissions at `GET /download` fails: even if the user never downloads it, a raw file now sits in staging. **Authorize before reading data or spawning side effects**, then revalidate at execution and download.

### 21.3. TOCTOU and Revoked Access

Grants may be revoked between creation and download, source records corrected/deleted, or new legal holds imposed. Policies must define snapshots, grant TTLs, as-of semantics, and re-verification rules at execution and delivery rather than trusting stale cached grants.

### 21.4. Cancellation and Retries

A job canceled at 90% leaves partial CSV fragments behind. Test worker crashes, restarts, retries, duplicate broker messages, and finalizer lags; ensure idempotent `jobRef`/object keys and orchestrated orphan cleanup. Never dump failed raw CSVs into DLQs.

### 21.5. Job States Do Not Replace Proof

`AVAILABLE` means downloadable within policy windows; `EXPIRED` means access cut off; `DISPOSAL_PENDING` is not erased; `VERIFIED_FOR_SCOPE` demands verified readback per sink. Uninspected vendor/browser copies stay `UNKNOWN`.

## 22. Object Storage and Export Versioning Governance

### 22.1. Minimum Object Metadata

Attach **safe `jobRef`, owner/`workloadRef`, tenant scope, data class, output `schemaVersion`, `creationAt`, `expirationPolicyRef`, permitted recipient, encryption/KMS metadata, source `policyVersion`, and `dispositionRef`**. Keep raw subject IDs and emails out of object keys, tags, and public headers.

### 22.2. Segregate Storage IAM Actions

- Write/put restricted to approved export workers under scoped prefixes.
- Read/get restricted to controlled delivery services rather than letting users browse buckets directly.
- List and version APIs restricted to custodians and verifiers.
- Delete/lifecycle actions governed by approved retention/hold controls.
- KMS encrypt/decrypt bound to explicit service principals.
- Never grant wildcard bucket admin to tenant reporting roles.

### 22.3. Versioning and Delete Markers

Deleting a key in versioned buckets often inserts only a delete marker while noncurrent versions stay readable to principals holding version permissions. Never infer global deletion from a `GET 404`; inspect version-aware listing APIs and object locks.

### 22.4. Replication and Archive Tiers

Objects replicated across regions, cold tiers, or backups spawn distinct copies inheriting residency, access, and retention mandates. Never equate `"archived"` with `"destroyed"`.

### 22.5. Incomplete Multipart Uploads

Failed/aborted uploads leave hidden staging parts, worker buffers, or temp files. Build crash/cancel/retry/orphan reconciliation beyond `finally` blocks deleting only the final object key.

## 23. Secure Delivery: Signed URLs, Download Proxies, Browsers, and Email

### 23.1. Presigned URLs Are Bearer Capabilities

Anyone holding a valid signed URL can fetch the object per provider rules, even unauthenticated against the application. Never log signed URLs or leak them via analytics, `Referer` headers, screenshots, support tickets, or unsecured emails.

### 23.2. Unguessable URLs Are Not Full Authorization

URL generation must confirm principal, tenant, purpose, job ownership, and status. Yet revoking an app role after issuing a signed URL rarely cancels the URL automatically; verify exact provider revocation/TTL behavior rather than merely deleting a token row in an app DB.

### 23.3. Download Proxies Increase Control

Proxying downloads through the app service allows fresh per-request authorization checks, streaming projections, and safe metadata audits, trading off bandwidth, latency, and app-memory/logging risks. When direct signed URLs are used, pair short TTLs with tight object ACLs without claiming equivalence to live per-request re-auth.

### 23.4. Browser/Desktop Copies Sit Beyond Server Control

Authorized recipients can save files locally, sync to personal drives, print, or forward them. Origin `Cache-Control: no-store` headers and expired links never wipe local downloads. Address recipient obligations, training, DLP/MDM, and honest deletion claim boundaries.

### 23.5. Email Attachments Carry High Risk

Sending sensitive reports as email attachments duplicates files across sender/recipient mailboxes, endpoints, mail gateways, and backups. Prefer governed download portals where policy allows; where email attachments are unavoidable, enforce recipient verification, minimization, encryption, and contract bounds.

### 23.6. Response Headers and Filenames

- Explicit `Content-Type` (`X-Content-Type-Options: nosniff`) preventing browser MIME sniffing.
- `Content-Disposition: attachment` paired with sanitized filenames.
- `Cache-Control` matched to data sensitivity and threat model.
- Security headers across download portal pages.
- Zero raw PII or signed URLs in `Location`/`Referer` headers or logs.
- Prevent filename path traversal, CRLF injection, and Unicode spoofing.

## 24. KMS, Encryption, and Key Scoping for Logs/Exports

### 24.1. Encryption in Transit

Properly configured and validated TLS secures bytes on the wire; it neither strips unneeded PII from exports nor blocks recipients from forwarding files. Govern certificates, trust stores, HSTS/redirects, and service-to-service TLS per platform standards.

### 24.2. Encryption at Rest

Log vaults, object buckets, worker scratch disks, SIEMs, and backups need classification-matched encryption at rest—yet encryption is only one layer and never replaces least privilege. Any identity holding `GetObject` and `Decrypt` still sees raw data.

### 24.3. Separating KMS Permissions

| Permission | Illustrative Appropriate Actor |
| --- | --- |
| Encrypt new exports | Approved export worker |
| Decrypt for delivery | Scope-limited delivery service |
| Re-encrypt / rotate | Key custodian per change workflow |
| Modify key policy | Security / KMS admin |
| Schedule key deletion | Authorized approval + preservation check |
| Read KMS audit logs | Authorized security / audit roles |

Never merge key administration, export approval, and raw payload viewing into one superuser identity without strong compensating controls.

### 24.4. Conditional Crypto-Erasure

Destroying an encryption key renders ciphertext unreadable only after accounting for all key copies, cached plaintext, active sessions, and backups under the threat model. Never cite object-key deletion or KMS rotation alone as proof every raw copy vanished.

### 24.5. Never Send Decryption Passwords Alongside Files

Sending an encrypted ZIP/PDF and its password over the same email or chat thread defeats protection. Validate identities, recipient channels, and out-of-band key delivery per security standards.

## 25. DLP and Egress Controls for Logs and Exports

### 25.1. Defense in Depth, Not Magic

DLP evaluates content patterns and classification signals, suffering false positives/negatives and missing unstructured free text or linkable IDs. Build on **source minimization + authorization + controlled destinations**, layering egress/DLP checks over top.

### 25.2. Egress Channels to Map

- API/GraphQL/download endpoints.
- Scheduled emails and webhooks.
- SQL `COPY`/exports, BI connectors, notebooks.
- Object `PUT`s, cross-account shares, CDNs.
- Kafka mirrors, retries, DLQs, CDC.
- Log shippers, APMs, Prometheus `remote_write`.
- Support ticket attachments, Slack/chat/issue trackers.
- AI/RAG tool calls and provider prompts.
- CI artifacts and developer workstation syncs.

### 25.3. Quotas Shrink Blast Radius Without Replacing Purpose

Capping a raw export at 100 rows still breaks necessity if only an aggregate count was needed. Tie DLP and volume caps to data class, sensitivity, recipient, and risk models instead of applying one threshold everywhere.

### 25.4. Destination Allowlists Do Not Validate Payload Content

An approved vendor domain can still receive excess fields. Verify output contracts and real outbound bodies using synthetic fixtures rather than stopping at TLS connectivity checks.

### 25.5. DLP Alerts Must Not Leak Either

Never embed full matched secrets, emails, or rows inside broad alert channels. Emit safe categories, actor/recipient codes, policy versions, outcomes, and restricted `evidenceRef`s accessible only to authorized investigators.

## 26. Policy-as-Code: YAML Gate for Logs and Exports

This YAML is an **educational contract**, not native Spring Boot/S3/IAM/SIEM syntax. Production enforcement requires translating each expectation into live controls with owners, approvals, tests, and drift monitoring.

~~~yaml
policy_id: LOG_EXPORT_PRODUCTION_READINESS_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Production Checklist
topic: Logs and Exports Protected
version: 1
state: EDUCATIONAL_EXAMPLE

governance:
  product_owner_ref: team/booking
  data_owner_ref: team/customer-data
  records_manager_ref: team/records
  security_approver_ref: team/security
  privacy_reviewer_ref: team/privacy
  platform_custodian_ref: team/platform
  independent_verifier_ref: team/quality
  no_self_approval_for_high_risk_export: true
  unknown_purpose_or_class: BLOCK_AND_REVIEW

authority:
  classification_registry_ref: DATA_CLASSES_V5
  purpose_registry_ref: APPROVED_PURPOSES_V4
  data_inventory_ref: DATA_ASSETS_AND_COPIES_V5
  retention_registry_ref: APPROVED_RECORD_SCHEDULES_V4
  legal_hold_registry_ref: TRUSTED_HOLD_DECISIONS_V3
  recipient_registry_ref: APPROVED_RECIPIENTS_V3
  tenant_authorization_ref: TENANT_ACCESS_POLICY_V4
  export_contract_registry_ref: APPROVED_EXPORT_TYPES_V3

logging:
  structured_schema_ref: SAFE_APP_LOG_SCHEMA_V2
  logging_strategy: ALLOWLIST_FIELDS_ONLY
  safe_field_codes:
    - event_type
    - component_code
    - action_code
    - outcome_code
    - reason_code
    - correlation_ref
    - policy_version
  forbidden_content:
    - authorization_header
    - cookies
    - access_token
    - refresh_token
    - api_secret
    - password
    - private_key
    - raw_request_body
    - raw_sql_parameters
    - customer_email
    - customer_phone
    - support_notes
  mdc_key_allowlist: MDC_POLICY_V2
  exception_safe_reason_codes: true
  gateway_query_header_redaction: REQUIRED
  apm_attribute_allowlist: APM_ATTRIBUTES_V3
  metric_label_policy: LOW_CARDINALITY_CONTROLLED_ENUMS
  dlp_findings_do_not_log_raw_matches: true
  audit_has_separate_purpose_and_retention: true
  log_collector_health_required: true
  secrets_leak_is_critical_gate: true

exports:
  default_action: DENY_UNLESS_APPROVED_CONTRACT
  permitted_export_type: BOOKING_MONTHLY_AGGREGATE
  approved_purpose_ref: TENANT_BOOKING_REPORTING
  approved_recipient_ref: PORTAL_APPROVED_TENANT_ANALYST
  allowed_output_fields:
    - month_bucket
    - center_code
    - completed_count
  forbidden_fields:
    - customer_email
    - customer_phone
    - support_notes
    - payment_data
    - auth_tokens
  trusted_tenant_scope_required: true
  row_filter_and_field_projection_required: true
  output_contract_validation_required: true
  small_group_inference_review_ref: AGGREGATION_POLICY_V2
  csv_formula_injection_test_required: true
  pdf_true_redaction_test_if_applicable: true
  spreadsheet_hidden_metadata_review: true
  max_size_and_rate_ref: REVIEWED_RESOURCE_LIMITS_V2
  authorize_create_and_download_separately: true
  recheck_current_policy_before_delivery: true
  job_statuses:
    - REQUESTED
    - APPROVED
    - GENERATED
    - AVAILABLE
    - EXPIRED
    - DISPOSAL_PENDING
    - VERIFIED_FOR_SCOPE
    - PARTIAL
    - UNKNOWN

storage_delivery:
  export_staging_scope: PRIVATE_ISOLATED
  final_object_access: APPROVED_DOWNLOAD_SERVICE_ONLY
  kms_key_policy_ref: RESTRICTED_EXPORT_ENCRYPTION_V2
  signed_url_policy_ref: SHORT_LIVED_SCOPED_DOWNLOAD_V2
  no_raw_pii_in_object_key_or_metadata: true
  object_versions_and_multipart_cleanup: REQUIRED
  no_public_bucket_or_link_for_sensitive_exports: true
  browser_and_client_copies: OUTSIDE_SERVER_ERASURE_CLAIM
  vendor_ack_is_not_full_deletion_proof: true
  restore_requires_current_lifecycle_reconciliation: true

assurance:
  synthetic_fixtures_only: true
  positive_and_negative_role_tests: true
  nested_output_schema_tests: true
  actual_db_and_object_iam_tests: true
  actual_gateway_apm_output_checks: true
  failure_cancel_crash_orphan_tests: true
  scoped_evidence_only: true
  no_raw_data_in_common_audit: true
  missing_sensors: UNKNOWN_NOT_PASS
  exceptions_have_owner_scope_and_expiry: true
  no_universal_erasure_claim: true

review_triggers:
  - NEW_SENSITIVE_FIELD
  - NEW_EXPORT_SCHEMA_OR_RECIPIENT
  - NEW_LOG_SINK_OR_APM_INSTRUMENTATION
  - NEW_REGION_OR_VENDOR
  - NEW_BROKER_CDC_OR_DLQ
  - NEW_BACKUP_OR_OBJECT_VERSION_POLICY
  - TENANT_PURPOSE_RETENTION_HOLD_CHANGE
  - CRITICAL_DLP_OR_RAW_EXPORT_FINDING
~~~

### 26.1. YAML Gates Are Not Runtime Enforcement

Writing `forbidden_fields: customer_email` in YAML never stops Spring from serializing `BookingEntity` to logs. Enforce bindings across DTOs, schemas, linters, DB views, exporter masks, SIEM filters, and egress guards, then inspect actual bytes.

### 26.2. Never Guess TTLs or Limits

Examples never prescribe fixed minute/hour bounds as universal policy. Real TTLs and quotas flow from purpose, data class, recipient duties, legal holds, storage behavior, system capacity, and formal approvals.

### 26.3. Monitor Configuration Drift

Enabling debug logging or attaching a new APM agent creates new data flows without updating contracts. Track runtime configs, owners, versions, and negative tests on every release.

## 27. Spring Boot/Java: Avoiding Raw Payload Logs and Full Entity Exports

### 27.1. Wrong: Logging Requests and Exporting Entities

~~~java
// Wrong: multiplies raw customer data into logs and responses.
log.info("request={}", bookingRequest);

@GetMapping("/download-all")
public List<BookingEntity> exportAll() {
    return bookingRepository.findAll();
}
~~~

These endpoints fail **necessity, tenant/purpose authorization, schema hygiene**, and copy minimization—not just logging style.

### 27.2. Minimal Domain DTO

~~~java
public record BookingMonthlySummary(
        String monthBucket,
        String centerCode,
        long completedCount) {}

public interface ApprovedBookingSummaryRepository {
    List<BookingMonthlySummary> selectMonthlyCounts(
            String trustedTenantRef,
            Instant startAt,
            Instant endAt);
}
~~~

This omits raw emails, phones, and notes. Yet an aggregate `count=1` still poses inference risks requiring approved grouping policies and query-shape controls.

### 27.3. Policy-First Export Coordinator

~~~java
@Service
public final class ApprovedBookingExportService {

    private final TrustedIdentityService identities;
    private final CurrentExportPolicy policies;
    private final ApprovedBookingSummaryRepository reports;
    private final SafeExportAudit audit;

    public ApprovedBookingExportService(
            TrustedIdentityService identities,
            CurrentExportPolicy policies,
            ApprovedBookingSummaryRepository reports,
            SafeExportAudit audit) {
        this.identities = identities;
        this.policies = policies;
        this.reports = reports;
        this.audit = audit;
    }

    public List<BookingMonthlySummary> prepareSummary(
            AuthenticatedRequestContext auth,
            ExportRequest request) {

        TrustedPrincipal principal =
                identities.requireAuthenticatedPrincipal(auth);

        AuthorizedExportScope scope =
                policies.requireApprovedForCurrentTime(
                        principal,
                        request.exportTypeCode(),
                        request.purposeRef(),
                        request.recipientRef(),
                        request.requestedTenantRef(),
                        request.startAt(),
                        request.endAt());

        // Tenant/purpose/field authorization comes from scope,
        // not from untrusted request-supplied values.
        List<BookingMonthlySummary> result =
                reports.selectMonthlyCounts(
                        scope.tenantRef(),
                        scope.startAt(),
                        scope.endAt());

        // In production: validate aggregation/row/field contract,
        // sourceVersion, hold/deletion and recipient egress.
        audit.recordMetadataOnly(
                "EXPORT_PREPARED",
                scope.exportTypeCode(),
                "APPROVED_SCOPE");

        return result;
    }
}
~~~

This is a **skeleton referencing unimplemented interfaces**—it neither compiles standalone nor guarantees runtime security. Real deployments must implement trusted identity binding, policy authority, real DB grants, output/recipient checks, verification, and async artifact lifecycles.

### 27.4. Enum/Allowlist-Driven Logging

~~~java
enum BookingLogReason {
    VALIDATION_REJECTED,
    UNSUPPORTED_STATE,
    UPSTREAM_TIMEOUT,
    EXPORT_POLICY_DENIED
}

static void logSafeOutcome(
        org.slf4j.Logger logger,
        BookingLogReason reason,
        String componentCode) {
    // componentCode must come from a controlled enum/allowlist.
    logger.warn("component={} reason={}", componentCode, reason);
}
~~~

Never allow clients to supply `componentCode` carrying emails or free text; accepting a `String` parameter alone does not sanitize it.

### 27.5. Exception Mapper

~~~java
@RestControllerAdvice
public class SafeApiErrors {

    @ExceptionHandler(AccessDeniedException.class)
    ResponseEntity<Map<String, String>> denied(
            AccessDeniedException ignored) {
        return ResponseEntity.status(403).body(
                Map.of(
                    "errorCode", "NOT_AUTHORIZED",
                    "message", "Operation not permitted."
                )
        );
    }
}
~~~

Pattern example only. Diagnostic logs must record safe reason codes rather than dumping raw exception messages holding untrusted inputs. Validate framework versions, `Content-Type`, tracing, and global exception handlers upon deployment.

## 28. Idempotent Cleanup, Reconciliation, and Rollback Gates

### 28.1. Cleanup Must Cover Many Failure Paths

An export job can:
- Finish cleanly and expire on schedule.
- Crash mid-stream leaving a temporary CSV behind.
- Be canceled upon user revocation.
- Terminate before `finally` blocks run.
- Retry and produce duplicate objects/jobs.
- Experience aborted downloads.
- Encounter Object Lock or legal holds forbidding deletion.
- Wait indefinitely on missing vendor delete ACKs.
- Reappear after a backup restore.

Cleanup purely inside `finally` catches only happy cancellations; build idempotent orphan reconcilers tracking owners, TTLs, versions, and active policies.

### 28.2. Distinguish Access Expiry From Byte Destruction

Expiring signed URLs or portal access blocks future fetches yet leaves bytes intact in backups, Object Locks, or client downloads. Track status per sink alongside restore/reappearance controls.

### 28.3. Check Legal Holds and Retention Prior to Purge

An export preserved as case evidence must stay under restricted scope rather than getting wiped by a temporary TTL—yet must never be reused for marketing or AI. Records/Legal authorities mandate preservation; technical custodians enforce it.

### 28.4. Restore Isolation

~~~mermaid
flowchart TD
    A["Request authorized restore of export/log snapshot"] --> B["Restore into isolated environment"]
    B --> C["Current identity/tenant/purpose/hold/deletion ledger"]
    C --> D["Reapply restrictions and current source versions"]
    D --> E["Synthetic authorization and reappearance tests"]
    E --> F{"Independent verification PASS?"}
    F -- "No / unknown" --> G["Keep isolated; review and remediation"]
    F -- "Yes in scope" --> H["Controlled reopen of access/consumers"]
    H --> I["Record safe evidence and copy scope limits"]
~~~

### 28.5. Rollbacks Must Not Leave Superuser Rights Active

Emergency restoration operators may need elevated access, yet permanent global read-all export roles or static backup keys create lasting exposure. Enforce dormant JIT roles requiring reason, approval, audit, expiry, and post-use review.

## 29. JSON Evidence: Proving Logs and Exports Are Scoped Cleanly

Compliance proof reports need zero raw customer rows to demonstrate controls.

~~~json
{
  "reviewRef": "synthetic-log-export-readiness-017",
  "environment": "isolated-integration",
  "service": "SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION",
  "reviewedAt": "2026-11-30T10:30:00Z",
  "policyRef": "LOG_EXPORT_PRODUCTION_READINESS_V1",
  "ownerRef": "team/booking",
  "logging": {
    "appStructuredOutput": "PASS_FOR_TESTED_EVENTS",
    "gatewayHeadersRedaction": "PASS_FOR_TESTED_HEADERS",
    "apmOutboundPayload": "PASS_FOR_SYNTHETIC_MARKERS",
    "databaseSqlParameters": "PASS_FOR_TESTED_FAILURES",
    "siemHistoricalCopies": "NOT_FULLY_ASSESSED"
  },
  "exports": {
    "approvedSchema": "BOOKING_MONTHLY_AGGREGATE_V2",
    "rawFieldExclusion": "PASS",
    "tenantCrossRead": "DENIED_WITH_POSITIVE_FIXTURE",
    "csvFormulaInjection": "PASS_FOR_TESTED_CLIENTS",
    "downloadAuthorization": "PASS_FOR_TESTED_ACTORS",
    "expiredLink": "DENIED_IN_TEST",
    "existingClientDownloads": "UNKNOWN"
  },
  "storageLifecycle": {
    "stagingTemp": "VERIFIED_FOR_TESTED_JOB_SCOPE",
    "currentObject": "DISPOSITION_PENDING",
    "oldVersions": "RETENTION_PENDING",
    "backupCopies": "APPROVED_POLICY_REVIEW",
    "vendorCopies": "UNKNOWN"
  },
  "overall": "PARTIAL_WITH_OWNER_REVIEW",
  "rawPersonalContentIncluded": false,
  "limitations": [
    "No production sensitive records were accessed",
    "Does not prove physical erasure of every historical copy",
    "Vendor and client device copies need separate evidence"
  ]
}
~~~

### 29.1. Bound Evidence Claims Strictly to Scope

Absence of a sentinel in a mock APM means **clean within that test path**, never a guarantee that all future production logs stay clean. Always state environment, scenarios, policies, actor roles, sink versions, and timestamps.

### 29.2. Never Mistake ACKs for Verification

A storage lifecycle HTTP 200, vendor API 202, or queue ACK never proves all bytes/copies vanished. Maintain separate per-sink statuses and assign owners to unknowns.

### 29.3. Evidence Stores Also Carry Retention Rules

Even safe refs remain linkable; audit stores and tickets require RBAC, tamper protection, policy-driven retention, and bounded distribution. Never embed live download URLs or real customer IDs in shared reports.

## 30. Pseudocode: Production Gate From Source to Recipient

~~~text
verifyProductionLogAndExportReadiness(release):
    inventory = requireCurrentSourcesSinksAndCopies(release)
    policy = requireApprovedClassificationPurposeRetention(release)

    if inventory incomplete for critical paths or policy unknown:
        return BLOCK_OR_REVIEW_WITH_OWNER

    verifySafeStructuredLogSchemas()
    verifyGatewayProxyHttpHeaderQueryRedaction()
    verifyExceptionSqlAndApmPayloadSanitization()
    verifySecurityAuditIntegrityAndLeastPrivilege()
    verifyLogLifecycleAndSinkHealth()

    for exportType in approvedExportContracts:
        identity = requireTrustedRequesterAndWorkload()
        scope = authorizeExactTenantPurposeRecipientFields(identity)
        verifyNoDirectRawSourceOrObjectBypass(scope)
        verifyQueryProjectionAndOutputSchema(scope)
        verifyAggregateInferenceOrRedactionPolicy(scope)
        verifyCsvSpreadsheetPdfZipSafetyIfApplicable()
        verifySecureJobCreationDownloadDeliveryAndExpiry()
        verifyStorageKmsBrokerAndEgressRestrictions()
        verifyCancelCrashRetryVersionedCopyLifecycle()

    verifySyntheticPositiveAndNegativeTests()
    verifyCriticalCrossTenantSecretAndRawExportGates()
    verifyRestoreDoesNotReopenStaleDataOrPermissions()
    verifyMonitoringCollectorHealthAndKnownPositiveAlerts()
    reportPerSinkEvidenceWithScopeLimitations()

    if critical failure:
        return NO_GO
    if high_risk_unknown:
        return REVIEW_WITH_RISK_AUTHORITY
    return PASS_FOR_APPROVED_AND_TESTED_SCOPE

onExportRequest(identity, request):
    scope = requireCurrentApprovedContract(
        identity, request.purpose, request.recipient,
        request.tenant, request.exportType
    )
    rejectUnknownSensitiveFields()
    createJobWithoutRawSensitiveRequestPayload()
    revalidateScopeAtExecutionAndDownload()
    materializeOnlyApprovedOutputWithSizeLimits()
    storePrivatelyWithShortScopedDelivery()
    emitMetadataOnlyAudit()
    schedulePerSinkRetentionAndCleanup()

onSensitiveLogOrExportExposure(finding):
    containFurtherUnapprovedAccessOrDelivery()
    preserveRequiredIncidentEvidenceWithoutCopyingRawPayload()
    identifyActorsDataClassesRecipientsAndKnownCopies()
    coordinateDataOwnerPrivacyLegalSecurityCustodians()
    revokeTokensLinksKeysWhenAuthorized()
    correctSourceLogOrExportContracts()
    verifyActualDataPlaneAndDownstreamChanges()
    reportKnownUnknownAndPartialCopiesWithOwners()
~~~

### 30.1. Pipelines Only Work When Individual Controls Enforce

Naming a function `verifySafeStructuredLogSchemas` proves nothing without inspecting real bytes at outputs/receivers and checking actual configurations/permissions instead of reading YAML policies alone.

### 30.2. "Generate Zero Export" Is a Safe Outcome

If purpose is missing or callers lack grants, never enqueue workers that stage raw files. Emit `DENY`/`REVIEW` and metadata-only audits, failing closed on sensitive data paths.

### 30.3. Early Blocking vs Late Cleanup

Preventing raw logs and exports at the source is the primary objective. Cleanup jobs, DLP, and TTLs only shrink aftermath and cannot recall files delivered externally—prioritize **prevention and runtime verification**.

## 31. Java Policy Evaluator: Testing Export Rights Before Touching Raw Data

Core evaluators decide **`ALLOW`/`DENY`/`REVIEW`** across purpose, recipient, tenant, fields, output kind, approval, and time window. The Java code below provides pure unit-testable logic; production relies on trusted identity contexts, authoritative policies, and resource authorization.

### 31.1. Policy Model

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum ExportDecision {
    ALLOW_MINIMIZED,
    DENY,
    REVIEW_UNKNOWN_CONTEXT
}

enum ExportKind {
    AGGREGATE_REPORT,
    MINIMIZED_RECORDS,
    RAW_BULK
}

record ApprovedExportGrant(
        String policyVersion,
        String principalRef,
        String purposeRef,
        String recipientRef,
        Set<String> allowedTenants,
        Set<String> allowedFields,
        Set<ExportKind> outputKinds,
        Instant validFrom,
        Instant expiresAt,
        boolean independentlyApproved,
        boolean classificationCurrent) {

    ApprovedExportGrant {
        allowedTenants =
                Set.copyOf(Objects.requireNonNull(allowedTenants));
        allowedFields =
                Set.copyOf(Objects.requireNonNull(allowedFields));
        outputKinds =
                Set.copyOf(Objects.requireNonNull(outputKinds));
    }
}

record ExportAccessRequest(
        String policyVersion,
        String trustedPrincipalRef,
        String purposeRef,
        String recipientRef,
        String trustedTenantRef,
        ExportKind outputKind,
        Set<String> requestedFields) {}

final class ExportAccessEvaluator {
    private final Clock clock;

    ExportAccessEvaluator(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    ExportDecision evaluate(
            ApprovedExportGrant grant,
            ExportAccessRequest request) {

        if (grant == null || request == null
                || grant.policyVersion() == null
                || grant.principalRef() == null
                || grant.purposeRef() == null
                || grant.recipientRef() == null
                || grant.validFrom() == null
                || grant.expiresAt() == null
                || request.policyVersion() == null
                || request.trustedPrincipalRef() == null
                || request.purposeRef() == null
                || request.recipientRef() == null
                || request.trustedTenantRef() == null
                || request.outputKind() == null
                || request.requestedFields() == null) {
            return ExportDecision.REVIEW_UNKNOWN_CONTEXT;
        }

        Instant now = clock.instant();
        if (!grant.independentlyApproved()
                || !grant.classificationCurrent()
                || now.isBefore(grant.validFrom())
                || !now.isBefore(grant.expiresAt())
                || !grant.policyVersion()
                    .equals(request.policyVersion())
                || !grant.principalRef()
                    .equals(request.trustedPrincipalRef())
                || !grant.purposeRef()
                    .equals(request.purposeRef())
                || !grant.recipientRef()
                    .equals(request.recipientRef())
                || !grant.allowedTenants()
                    .contains(request.trustedTenantRef())
                || !grant.outputKinds()
                    .contains(request.outputKind())
                || !grant.allowedFields()
                    .containsAll(request.requestedFields())) {
            return ExportDecision.DENY;
        }

        return ExportDecision.ALLOW_MINIMIZED;
    }
}
~~~

### 31.2. What the Evaluator Does Not Prove

- `trustedPrincipalRef` must originate from verified authn, never client JSON.
- `trustedTenantRef` must resolve via server/data-owner policy, never request headers.
- Class, retention, hold, and active `sourceVersion` must come from authoritative registries.
- Code returning `ALLOW` can still be bypassed via direct DB roles, object IAM, or alternate APIs.
- Empty `requestedFields` must never trigger a repository fallback to `SELECT *`.
- `ExportKind.RAW_BULK` denies only if absent from grants; governance must enforce bans/exceptions separately.
- Lacks live session, token, or provider revocation checks.

### 31.3. Log Evaluators Must Also Test Actual Sink Output

Unit functions checking allowed log keys cannot prevent serializers from appending exceptions, MDC values, or HTTP headers. Test bytes actually emitted across app, gateway, and APM exporters using synthetic markers.

## 32. JUnit 5: Boundary Tests for Export Authorization

Tests rely on synthetic fixtures and `Clock.fixed`, avoiding sleeps and production connections. Adapt package and imports when integrating into a project layout.

~~~java
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ExportAccessEvaluatorTest {

    private static final Instant START =
            Instant.parse("2026-11-30T00:00:00Z");
    private static final Instant END =
            Instant.parse("2026-12-01T00:00:00Z");

    private ApprovedExportGrant grant() {
        return new ApprovedExportGrant(
            "synthetic-export-policy-v1",
            "workload/tenant-report",
            "MONTHLY_BOOKING_REPORT",
            "portal/tenant-analyst",
            Set.of("tenant-test-a"),
            Set.of("month_bucket", "center_code", "completed_count"),
            Set.of(ExportKind.AGGREGATE_REPORT),
            START, END, true, true
        );
    }

    private ExportAccessRequest request(
            String tenant,
            ExportKind kind,
            String purpose,
            Set<String> fields) {
        return new ExportAccessRequest(
            "synthetic-export-policy-v1",
            "workload/tenant-report",
            purpose,
            "portal/tenant-analyst",
            tenant,
            kind,
            fields
        );
    }

    private ExportDecision at(
            Instant time,
            ExportAccessRequest req) {
        return new ExportAccessEvaluator(
                Clock.fixed(time, ZoneOffset.UTC))
                .evaluate(grant(), req);
    }

    @Test
    void approvedAggregateAtWindowStart() {
        assertEquals(
            ExportDecision.ALLOW_MINIMIZED,
            at(START, request(
                "tenant-test-a",
                ExportKind.AGGREGATE_REPORT,
                "MONTHLY_BOOKING_REPORT",
                Set.of("month_bucket", "completed_count")
            ))
        );
    }

    @Test
    void rawBulkIsNotAutomaticallyApproved() {
        assertEquals(
            ExportDecision.DENY,
            at(START, request(
                "tenant-test-a",
                ExportKind.RAW_BULK,
                "MONTHLY_BOOKING_REPORT",
                Set.of("completed_count")
            ))
        );
    }

    @Test
    void crossTenantIsDenied() {
        assertEquals(
            ExportDecision.DENY,
            at(START, request(
                "tenant-test-b",
                ExportKind.AGGREGATE_REPORT,
                "MONTHLY_BOOKING_REPORT",
                Set.of("completed_count")
            ))
        );
    }

    @Test
    void unapprovedFieldIsDenied() {
        assertEquals(
            ExportDecision.DENY,
            at(START, request(
                "tenant-test-a",
                ExportKind.AGGREGATE_REPORT,
                "MONTHLY_BOOKING_REPORT",
                Set.of("completed_count", "customer_email")
            ))
        );
    }

    @Test
    void wrongPurposeIsDenied() {
        assertEquals(
            ExportDecision.DENY,
            at(START, request(
                "tenant-test-a",
                ExportKind.AGGREGATE_REPORT,
                "MARKETING_EXPORT",
                Set.of("completed_count")
            ))
        );
    }

    @Test
    void beforeGrantWindowIsDenied() {
        assertEquals(
            ExportDecision.DENY,
            at(START.minusNanos(1), request(
                "tenant-test-a",
                ExportKind.AGGREGATE_REPORT,
                "MONTHLY_BOOKING_REPORT",
                Set.of("completed_count")
            ))
        );
    }

    @Test
    void exactlyAtExpiryIsDenied() {
        assertEquals(
            ExportDecision.DENY,
            at(END, request(
                "tenant-test-a",
                ExportKind.AGGREGATE_REPORT,
                "MONTHLY_BOOKING_REPORT",
                Set.of("completed_count")
            ))
        );
    }

    @Test
    void missingRequestIsNotAllowed() {
        assertEquals(
            ExportDecision.REVIEW_UNKNOWN_CONTEXT,
            new ExportAccessEvaluator(
                Clock.fixed(START, ZoneOffset.UTC))
                .evaluate(grant(), null)
        );
    }
}
~~~

### 32.1. Test Both Authenticated Users and Database Roles

A unit evaluator returning `ALLOW` does not prove raw `SELECT` is blocked in PostgreSQL. Integration tests using the real read-only export DB role must `DENY` full-table reads, view/procedure bypasses, wrong tenants, and raw PDF attachments.

### 32.2. Positive Controls Are Mandatory

A cross-tenant `GET` returning 404 simply because Tenant B was never seeded yields a false PASS. Before negative assertions, an authorized verifier must confirm the Tenant B fixture exists, then show User A is denied. Zero rows returned by an unprivileged role never proves deletion.

### 32.3. Policy Unit Tests Do Not Cover CSV/Spreadsheet Behavior

Unit evaluators constrain output types and fields only. Pair with target-client CSV formula tests, XLSX hidden-sheet checks, PDF text-layer inspections, ZIP path/filename checks, and synthetic artifact scans.

### 32.4. Test Failure Logs Across the Entire Path

Inject validation errors, DB timeouts, upstream 500s, JSON parse failures, job cancellations, thread-local reuse, and APM exports. Verify zero leaks inside apps, gateways, log shippers, mock SIEM/APM collectors, alerts/tickets, and CI artifacts.

## 33. KPIs, Prometheus, and Production Visibility

### 33.1. Dashboard Dimensions

| Metric | Meaning | Watch For |
| --- | --- | --- |
| Known log sink coverage | Registered sinks with owner/schema/policy | Undiscovered shadow sinks |
| Sensitive log exposure findings | Leaks caught by safe scanners | Scanner false negatives |
| Safe log schema conformance | Events matching approved keys/values | Sample scope and versions |
| APM/gateway redaction coverage | Verified ingress/egress paths | Agent defaults and drift |
| Security audit integrity | Healthy append and review protections | Independent verification |
| Log retention backlog | Known overdue copies by sink | Holds and backup exemptions |
| Export contract coverage | Export types holding current schemas | Uninventoried SQL/BI exports |
| Unnecessary raw export attempts | Denied/reviewed raw requests | May include valid exceptions |
| Tenant/field negative tests | Blocked prohibited paths | Requires positive fixtures |
| Download authz denials | Blocked fetches by active permissions | Not inherently an attack |
| Expired URL access count | Verifies expiry cutoffs | Provider token semantics |
| Export volume by approved class | Detects spikes | Keep PII out of labels |
| Staging orphan count/age | Unmanaged pending files | Failure-path cleanup |
| Old object version inventory | Tracked noncurrent versions | Missing client copies |
| Export expiry vs disposal completion | Separates access cut vs erasure | Valid held copies |
| Vendor/recipient unknown backlog | Copies lacking attestation | Never fake `VERIFIED` |
| CSV injection negative pass | Formula-like cells rendered as text | Spreadsheet clients differ |
| Raw API/AI/log egress violations | High-risk outbound leaks | Actual payload coverage |
| Alert/exporter health | Collector uptime and freshness | Missing series ≠ zero |
| Critical GO/NO-GO vetoes | High-severity blockers | Never mask behind averages |

### 33.2. Low-Cardinality Metrics

~~~text
data_export_decisions_total{
  component="booking-api",
  export_type="monthly_aggregate",
  outcome="allowed"
} 21

data_export_decisions_total{
  component="booking-api",
  export_type="raw_bulk",
  outcome="denied"
} 8

log_sensitive_findings{
  sink_type="apm",
  finding_code="forbidden_field"
} 1

export_copy_lifecycle{
  sink_type="object_versions",
  state="unknown"
} 3

log_export_collector_health{
  collector_kind="gateway_logs"
} 1
~~~

All names and values are synthetic. Never emit emails, full `tenantRef`, customer IDs, object keys, signed URLs, trace IDs, or free-text reasons as labels. Store case specifics in restricted evidence vaults.

### 33.3. PromQL Outcome Queries

~~~promql
sum by (component, export_type, outcome) (
  increase(data_export_decisions_total[1h])
)
~~~

~~~promql
sum by (sink_type, state) (
  export_copy_lifecycle{
    state=~"unknown|partial|failed"
  }
)
~~~

Prometheus does not track copy retention natively—applications/exporters must compute accurate series from inventories/ledgers; broken exporters render clean-looking yet false dashboards.

### 33.4. Monitoring When Data Goes Missing

Offline collectors freeze or drop `data_export_decisions_total`. Monitor **`up`/`absent`/last successful scan timestamps, expected job/sink counts, and synthetic positive events**; never infer "zero leaks" from empty series.

### 33.5. Scoped KPI Denominators

If 90/100 registered exports carry schema contracts, coverage is 90% of the registered set—not the whole system if unmanaged SQL exports or BI notebooks sit outside inventory. Publish denominators, `asOf`, owners, and unknown assets.

### 33.6. Hard Gates Outweigh Average Scores

One reporting role pulling peer tenants or one secret leaked into logs is a critical veto, never offset by strong averages elsewhere. GO/NO-GO decisions must follow risk severity and authorized sign-off.

## 34. Consolidated Pre-Production Threat Model for Logs and Exports

| Threat / Failure | Mechanism | Control / Required Test |
| --- | --- | --- |
| Whole `BookingRequest` in `INFO` | `toString()` serialization | Allowlisted structured logging |
| Exception logs secret token | Raw message / stack trace | Safe `reasonCode`, secret scans |
| Gateway logs URL holding token | Query strings | Proxy header/query scrubbing |
| `Authorization` header sent to APM | Instrumentation defaults | Attribute allowlists, mock collector |
| MDC bleeds tenant across requests | Thread-local reuse | Async cross-tenant isolation tests |
| Metric label holds `customerRef` | High cardinality | Enum labels and schema checks |
| Broad cross-team SIEM access | Overbroad IAM | Role separation and audit |
| Audit log tampering | Same executor/admin | Integrity and SoD checks |
| Infinite debug log retention | Mis-scoped policy | Per-sink lifecycles |
| Audits disabled over PII leak | Knee-jerk reaction | Fix log content, preserve required audits |
| Raw SQL params in Hibernate logs | Driver/ORM config | Negative sink output tests |
| Unreviewed new APM exporter | Config drift | Change gates, egress inventory |
| Export runs `SELECT *` | Developer shortcut | Source projections/aggregates and DB grants |
| Serialized entity exposes new secret | Schema evolution | Explicit DTOs and JSON schema tests |
| Wrong tenant in export | Spoofed header/ID | Trusted tenant and row-level checks |
| `VIEW` role carries `BULK_EXPORT` | Coarse RBAC | Separate operation policies |
| Worker starts pre-approval | Late auth check | Gate pre-enqueue and pre-execution |
| Guessed/shared download URL | Weak ownership auth | Principal/recipient and capability checks |
| Presigned URL logged | Secret capability in logs | Safe handling and short TTLs |
| Old link works post-revocation | Bearer token semantics | Provider-specific expiry/revoke tests |
| Public bucket object | IAM misconfiguration | Actual `Get`/`List` `DENY` tests |
| Noncurrent object versions linger | Versioning/replication | Version-aware inventories |
| Crashed multipart uploads linger | Missing cleanup | Orphan reconcilers |
| Restore reopens expired exports | Historic snapshots | Pre-reopen current ledger gates |
| Client saves local browser copy | External downloads | Scope-bounded erasure claims |
| Vendor ACK treated as complete erase | Overclaiming | Per-sink evidence reviews |
| Unbounded export sizes | Resource/exfil abuse | Quotas, timeouts, volume alerts |
| Spreadsheet evaluates CSV formula | Untrusted cell string | Target-client formula tests |
| Hidden XLSX tab retains PII | Unchecked workbook layers | Full workbook content scans |
| Black PDF rectangle keeps text | Visual-only masking | True structural redaction checks |
| ZIP contains path traversal | Untrusted filenames | Path validation and manifests |
| Filenames expose emails | Metadata disclosure | Sanitized filenames |
| Held export reused for secondary goal | Purpose confusion | Preservation-only usage restrictions |
| Canceled job retains temp CSV | Missing failure cleanup | Crash/cancel/retry tests |
| BI caches store raw rows | Hidden consumer | Source-to-sink maps |
| Kafka export DLQ holds full payload | Failure handler | Minimal event envelopes |
| DLP sensor offline | Blind spot | Known-positive/health alerts |
| Alert attaches matched raw row | Self-inflicted leak | Metadata-only safe alerts |
| `UNKNOWN` class auto-exported | Fail-open | Hold/block new unknown fields |
| Unapproved cross-region log sync | Default shipper settings | Transfer/residency reviews |
| KMS admin reads raw exports | Overprivileged role | Separate key and data planes |
| Real production CSV used in tests | Improper fixtures | Synthetic controlled test data |
| RLS 404 mistaken for erasure | Missing fixture | Positive controls and scoped proofs |
| Encrypted/TLS logs overshared | Misunderstood safeguard | Purpose/field/recipient minimization |
| One critical fail buried in 99 PASS | Composite bias | Critical release vetoes |

### 34.1. Threat Models Include Operator Mistakes

Risks arise not just from attackers: engineers enable `TRACE` during outages, DBAs export full tables to troubleshoot, QA snaps production screenshots, or BI analysts share broad download links. Guardrails protect against well-meaning mistakes as well as abuse.

### 34.2. Distinct Risks of Logs

Logs must stay diagnostically useful yet tend to over-capture "just in case." Standardize safe status codes and restricted case-scoped diagnostics instead of defaulting to full inputs.

### 34.3. Distinct Risks of Exports

Exports proactively mint portable assets carrying formula-injection risks, hidden document metadata, bearer links, object versions, and recipient retention. Verification cannot stop at inspecting SQL rows.

### 34.4. Full Evidence Demands Multiple Methods

Static linters miss dynamic loggers; integration tests miss vendor backups; HTTP 403s do not prove byte erasure. Combine code reviews, runtime tests, IAM readback, lifecycle audits, and explicit limitations.

## 35. 100-Test Matrix for "Logs and Exports Protected"

All cases use **synthetic customer fixtures, fake tokens, isolated services, test policies, mock log/APM collectors, fake vendors, and versioned test buckets**. Never send markers to unapproved external endpoints, and never use real credentials or production dumps. Every PASS binds to exact actor, sink, method, phase, and version.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | Structured log prints safe keys/values only | PASS for tested schema |
| T02 | `BookingRequest.toString()` contains fake email | Raw payload absent at sink |
| T03 | `WARN` log has fake phone in free text | Sanitization FAIL if exposed |
| T04 | `DEBUG`/`TRACE` active in production config | Review / break-glass gate |
| T05 | Exception string holds fake auth token | Token absent from app logs |
| T06 | SQL driver logs bound customer email | Raw values blocked from sink |
| T07 | Hibernate query debug active in wrong profile | Config regression FAIL |
| T08 | JSON deserializer quotes raw request body | Safe error handling required |
| T09 | Global exception handler returns stack trace | Public response DENY |
| T10 | Policy-approved `correlationRef` in logs | Scoped safe metadata PASS |
| T11 | MDC bleeds Tenant A into Tenant B request | Zero cross-request leaks |
| T12 | MDC stores customer email | Key/value allowlist FAIL |
| T13 | `User-Agent` carries fake sensitive marker | Gateway logging review |
| T14 | HTTP `Authorization` header logged | Critical secrets FAIL |
| T15 | `Cookie`/`Set-Cookie` logged | Secret/session leak FAIL |
| T16 | Signed export URL token appears in URI logs | Query scrubbing FAIL |
| T17 | Gateway 4xx echoes email in query param | Response/log FAIL |
| T18 | WAF matched payload retains fake contact | WAF vendor handling review |
| T19 | CDN caches raw export for wrong role | Cache/tenant isolation FAIL |
| T20 | HTTP wire logger streams bodies to log SaaS | Data recipient FAIL |
| T21 | APM span URI query contains token | Attribute sanitization FAIL |
| T22 | APM baggage holds fake `customerRef` | Context allowlist FAIL |
| T23 | Trace sampled at 1% leaks PII in sampled span | Still FAIL |
| T24 | Mock APM exporter captures fake marker | Outbound payload FAIL |
| T25 | SQL statement trace holds bound phone | DB trace policy FAIL |
| T26 | Prometheus label contains customer email | Cardinality/privacy FAIL |
| T27 | Metric label holds controlled `reasonCode` | PASS if value is safe |
| T28 | SIEM index searches raw secret | SIEM access/leak review |
| T29 | Audit event includes full customer body | Evidence minimization FAIL |
| T30 | App actor can delete historical audit rows | Integrity/SoD FAIL |
| T31 | Log data class lacks owner/retention | Governance REVIEW |
| T32 | Log rotation spawns uninventoried compressed files | Copy lifecycle PARTIAL |
| T33 | Shipper buffer survives local file delete | Per-sink verification required |
| T34 | App audits retained while debug logs expire | Independent schedule behavior |
| T35 | Legal hold applied to audit events | Preserved strictly in scope |
| T36 | Hold released lacking authority | Ban auto-purge |
| T37 | Cloud log vendor switches storage region | Transfer approval mandatory |
| T38 | Log collector offline while dashboard shows 0 leaks | `UNKNOWN`, never safe |
| T39 | Alert embeds raw DLP-matched secret | Self-leak FAIL |
| T40 | CI build logs print fake test credentials | Artifact scanner FAIL |
| T41 | Export request lacks approved purpose | `DENY` before job enqueue |
| T42 | Request self-declares `recipient=legal` | Verify authority, else `DENY` |
| T43 | Export contract expired | `DENY` |
| T44 | New field has `UNKNOWN` classification | `BLOCK`/`REVIEW` |
| T45 | Empty `fields=[]` triggers `SELECT *` fallback | Contract FAIL |
| T46 | API serializes full `BookingEntity` | DTO schema FAIL |
| T47 | Aggregate query omits tenant filter | Tenant scope FAIL |
| T48 | Tenant A user reads Booking B (B fixture confirmed) | `DENY` |
| T49 | Direct DB role holds `SELECT` on raw table despite API `DENY` | Defense-in-depth FAIL |
| T50 | Support `VIEW` role downloads cross-tenant CSV | Export auth separation FAIL |
| T51 | Approved monthly aggregate returns exact fields | PASS for tested output |
| T52 | Aggregate `count=1` skips inference review | Privacy method REVIEW |
| T53 | Source query misapplies timezone | Accuracy/cutoff FAIL |
| T54 | `NULL` status miscounted as completed | Correctness regression |
| T55 | Newly added sensitive field leaks through mapper | Schema drift FAIL |
| T56 | Nested JSON embeds `customer_private_notes` | Recursive schema FAIL |
| T57 | Raw support notes exported when counts suffice | Necessity FAIL |
| T58 | Download endpoint skips recipient ownership check | Authorization FAIL |
| T59 | Presigned URL copied to Tenant B still works | Capability risk review |
| T60 | Download succeeds at exact policy expiration | Expiry FAIL |
| T61 | Role revoked while active object session lives | Provider session REVIEW |
| T62 | Sensitive report sits in public bucket/ACL | Critical IAM FAIL |
| T63 | KMS principal decrypts unrelated exports | Least-privilege FAIL |
| T64 | Object key/filename embeds customer email | Metadata minimization FAIL |
| T65 | Signed URL printed in application logs | Secret capability FAIL |
| T66 | CSV cell begins with `=` formula text | Rendered strictly as data/text |
| T67 | CSV cell has leading whitespace + formula | Target-client neutralization test |
| T68 | Quoted CSV value holds commas, quotes, newlines | Accurate parsing, zero formula |
| T69 | Spreadsheet auto-typing strips leading zeros | Data fidelity FAIL |
| T70 | XLSX text cell serialized as formula | Workbook safety FAIL |
| T71 | Hidden XLSX sheet retains raw customer dump | Content inventory FAIL |
| T72 | Black PDF overlay keeps searchable text layer | Redaction FAIL |
| T73 | PDF attachments/metadata retain fake marker | Redaction completeness FAIL |
| T74 | ZIP member filename tries path traversal | Archive handling FAIL |
| T75 | ZIP contains unapproved extra attachment | Manifest/allowlist FAIL |
| T76 | Canceled export job leaves temp CSV | Orphan cleanup FAIL |
| T77 | Worker crashes post-multipart upload | Reconciler flags orphan parts |
| T78 | Duplicate retry spawns duplicate output objects | Idempotency control |
| T79 | `GENERATED` status reported as `VERIFIED_ERASED` | Status semantics FAIL |
| T80 | Link expired while file remains in backups | Record separate states |
| T81 | Versioned bucket `GET` returns 404 while old v1 survives | `PARTIAL`, not all erased |
| T82 | Uninventoried cross-region replica exists | Discovery gap |
| T83 | Object Lock legal hold blocks purge | Preservation respected |
| T84 | Backup restore revives expired export link | Pre-reopen gate blocks |
| T85 | Browser downloaded and saved local copy | No global server erase claim |
| T86 | Email attachment raw export gets forwarded | Recipient/share policy review |
| T87 | Kafka export DLQ holds full raw payload | Safe retry envelope FAIL |
| T88 | Vendor API returns HTTP 202 deletion ACK | `ACK_ONLY`, never verified |
| T89 | Vendor subprocessors/backups invisible | `UNKNOWN` with owner |
| T90 | DLP blocks unapproved raw export | Block event free of raw values |
| T91 | 1 critical secret leak alongside 99 PASS cases | GO/NO-GO `BLOCK` |
| T92 | App logs clean while gateway logs token | End-to-end FAIL |
| T93 | API returns 403 because Tenant B lacks seeded row | Missing positive control |
| T94 | Exporter metrics absent while chart displays 0 | `UNKNOWN` |
| T95 | Source deleted while BI extract preserves raw rows | Lineage/disposition backlog |
| T96 | Purpose/consent revoked between job and download | Revalidate current policy |
| T97 | Presigned URL reused post-app logout | Provider-specific access test |
| T98 | Executor/verifier alters own decision outcome | Integrity/SoD FAIL |
| T99 | Source and output schemas clean, browser cache unknown | Scoped PASS; overall `PARTIAL` |
| T100 | Local checks pass, vendor/backups unassessed | Overall `PARTIAL_WITH_OWNER` |

### 35.1. Test Categories

- **T01–T10:** App logs, SQL exceptions, safe log schemas.
- **T11–T20:** MDC, gateways/proxies/WAFs, headers, signed URLs.
- **T21–T30:** APMs, traces, metrics, audit integrity.
- **T31–T40:** Log retention, holds, vendors/SIEMs, sensor health, CI.
- **T41–T50:** Export contracts, purposes, classification, DTOs, tenants, DB bypasses.
- **T51–T60:** Aggregate correctness, inference risks, ownership/download/expiry.
- **T61–T70:** IAM/KMS/object metadata, CSV formulas, spreadsheet parsing.
- **T71–T80:** XLSX/PDF/ZIP and async failure/copy lifecycles.
- **T81–T90:** Object versions, backups, clients, brokers, vendors, DLP.
- **T91–T100:** Critical gates, false PASSes, rechecks, scope limits.

### 35.2. Coverage Follows Trust Boundaries

Never declare 100/100 tests equal full production compliance while skipping gateways, proxies, log shippers, SIEMs, mobile downloads, emails, object versions, or external backups. Report coverage across **known actors × fields × operations × sinks × environments × versions**.

### 35.3. Positive Controls Alongside Negative Controls

- Seed synthetic Tenants A/B and fake sensitive markers to confirm both presence and `DENY`.
- Trigger known-positive mock markers to verify scanners actually fire.
- Trigger authorized allowed aggregates to verify valid business flows stay intact.
- Verify effective SQL grants, object IAM, and session/token/URL semantics.
- Confirm denials stem from policy rather than outages, 404s, or missing fixtures.
- Never transmit live credential lookalikes to unapproved vendor endpoints.

### 35.4. Contract Tests Do Not Replace Domain Threat Reviews

True PDF redaction, spreadsheet formula quirks, group inference, policy sign-off, and backup retention demand tool-specific inspection and specialist review. State target client versions, fixtures, mock vs live environments, and limitations.

### 35.5. Critical Issues Carry Veto Power

A single high-severity cross-tenant raw export or logged secret blocks release even if all other cases pass. Exceptions require formal authority approval, evidence, and compensating controls.

## 36. Production Incident Runbooks for Logs and Exports

Runbook flow: **contain → scope → preserve authorized evidence → map copies/recipients → fix source behavior → verify controls → report limitations and owners**, never fabricating compliance or purging held evidence.

### 36.1. Runbook A — App Logs Record Tokens or Customer PII

1. Halt ongoing raw logging under incident/change authority without blinding mandatory audits.
2. Identify component, log schema, exposed fields, classification, and impacted actors.
3. Never paste tokens or PII into tickets or chats during triage.
4. Check local logs, shipper buffers, SIEM/APM vaults, cloud vendors, alerts, and CI.
5. If live credentials leaked, rotate/revoke with secret owners immediately.
6. Fix field allowlists, exception mappers, HTTP wire configs, and MDC cleanup.
7. Verify output using synthetic fake markers in isolation.
8. Review historic copies against retention, holds, and vendor rules.
9. Audit log access rights and collector health.
10. Report exact observed paths, probable copies, open `UNKNOWN` sinks, and owners.

### 36.2. Runbook B — Gateway/APM Captures `Authorization` Headers or Signed URLs

1. Map affected gateways, proxies, CDNs, tracing collectors, and log forwarders.
2. Disable header/query capture at source under approved authority.
3. Evaluate token/URL lifetimes and active misuse windows.
4. Revoke/rotate exposed capabilities/credentials as appropriate.
5. Never log extra headers "just to verify the fix."
6. Standardize allowlisted route templates, query keys, and header names.
7. Verify whether SDK/agent upgrades auto-enabled header/URL capture.
8. Inspect outbound mock collector payloads using synthetic markers.
9. Assess vendor log/archive backups with copy states.
10. Document limits without claiming older copies vanished everywhere.

### 36.3. Runbook C — Tenant A Downloads Tenant B's Raw Export

1. Block/restrict the affected download path per incident authority.
2. Separate confirmed vs potential access using safe audit references.
3. Audit `tenantRef` resolution, export ownership, document ACLs, and signed URL scope.
4. Never pull full cross-tenant files onto personal laptops.
5. Inspect object versions, caches/CDNs, email attachments, and API responses.
6. Fix trusted tenant binding, ownership/recipient checks, and DB row isolation.
7. Verify A/B fixtures with positive authorized B reads and negative A→B blocks.
8. Audit peer exports generated under the same script or policy.
9. Revoke active links/sessions per provider rules.
10. Report severity, data classes, known/unknown copies, and independent review status.

### 36.4. Runbook D — Expired Download Links Still Work

1. Inspect signed URL, credential, and provider expiry mechanics.
2. Check clock skew, token caching, CDNs, and app authorization rechecks.
3. Disable high-risk routes if exposure continues.
4. Distinguish link expiry from object retention.
5. Rotate signing credentials or revoke object permissions when warranted.
6. Adopt fresh per-download authorization or tighter presigned TTL strategies.
7. Verify before, at, and after expiry cutoffs with synthetic objects and principals.
8. Hunt leaked URLs across logs, tickets, and `Referer` traces.
9. Audit lingering sessions/links and record provider constraints.
10. Close strictly for verified scope; downloaded client files remain `UNKNOWN`.

### 36.5. Runbook E — CSV/XLSX Exports Trigger Formula Injection

1. Halt distribution of impacted files and notify approved recipients per policy.
2. Identify untrusted fields, target spreadsheet parsers/clients, and formats.
3. Never open live production files on unmanaged workstations to test formulas.
4. Inspect CSV quoting vs neutralization, XLSX cell types, and external links.
5. Minimize unnecessary free text and enforce target-client-safe serialization.
6. Test formula prefixes, whitespace/TAB/CR prefixes, quotes, and newlines synthetically.
7. Inspect output schemas, filenames, hidden tabs, and document metadata.
8. Rebuild impacted exports via approved workflows without cloning raw rows needlessly.
9. Separate previously downloaded artifacts from historical copies.
10. Document tested client versions, limits, and verified delivery channels.

### 36.6. Runbook F — PDF Export Masked Visually Yet Retains Text Layer

1. Restrict download paths for defective exports under authority.
2. Inspect PDF generator libraries, OCR layers, annotations, metadata, and attachments.
3. Separate visual overlays from true structural redaction.
4. Apply approved redaction pipelines to physically remove forbidden text/objects.
5. Verify synthetic PDFs via text extraction and metadata inspection.
6. Audit thumbnails, previews, search indexes, and older PDF versions.
7. Review prior recipients and vendor caches.
8. Verify retention/hold obligations prior to disposing broken artifacts.
9. Add automated regression checks for redaction layers.
10. Report current release verified while leaving uninspected older copies unknown.

### 36.7. Runbook G — Canceled/Crashed Export Jobs Leave Temporary Files

1. Locate `jobRef`, failing phase, temp storage, owner, and failure handling.
2. Block public/unrelated access to staging prefixes per authority.
3. Inventory file completeness, data classes, object versions, and multipart parts.
4. Never copy raw temp CSVs locally for troubleshooting.
5. Audit `finally` blocks, worker kills, retries/idempotency, and orphan sweepers.
6. Run conditional scoped cleanup avoiding held records and unrelated jobs.
7. Test synthetic crashes, cancellations, retries, and orphan reconciliation.
8. Confirm SIEM/APM logs captured zero failed CSV contents.
9. Collect per-sink evidence covering temp, current, and older versions.
10. Mark uninspected buckets/backups `PARTIAL`/`UNKNOWN`.

### 36.8. Runbook H — Vendors/SIEMs Receive Uncontracted Raw Payloads

1. Verify active purpose, data categories, recipients, subprocessors, and regions.
2. Halt further unapproved egress under incident authority.
3. Diff actual payloads against approved export schemas and log allowlists.
4. Never download excess vendor datasets locally "for evidence" without approval.
5. Fix source exporters, log shippers, projections, and egress filters.
6. Produce compliant minimized replacement exports where needed.
7. Issue scoped restrict/delete/return notices under vendor contracts and legal holds.
8. Separate API ACKs, live deletion, and historical vendor backups.
9. Verify outbound payloads against synthetic mock collectors.
10. Report verified vs unknown recipients, vendor owners, and review dates.

### 36.9. Runbook I — Backup Restore Revives Expired Exports

1. Isolate the restored environment before opening APIs or notifications.
2. Fetch current export, access, retention, hold, and deletion ledgers.
3. Reapply active restrictions, tombstones, and expired link/recipient rules.
4. Block legacy worker jobs or Kafka DLQ replays from reissuing stale links/files.
5. Test synthetic expired export v19 against restricted policy v22.
6. Audit cached URLs, object versions, CDNs, BI tools, and vendor copies.
7. Never wipe approved DR backups needed for retention or legal holds.
8. Confirm negative download denials for unauthorized/expired principals.
9. Reopen traffic only after independent verification passes.
10. Report exact copies and restore constraints per sink.

### 36.10. Runbook J — Dashboards Report All Clean While Collectors Are Down

1. Audit expected log shippers, gateways, APMs, SIEMs, and export inventories.
2. Check last healthy scan timestamps and missing series.
3. Switch status to `UNKNOWN`/`PARTIAL`; prohibit reading zero findings as `PASS`.
4. Inject synthetic positive markers in isolation to test collector health.
5. Never turn on raw production payload logging just to generate telemetry.
6. Repair collectors, sampling, and routing, confirming safe outbound events.
7. Reconcile blind windows using authorized safe metadata.
8. Prioritize auditing high-risk exports and third-party sinks.
9. Assign owners and deadlines for remaining coverage gaps.
10. Update release gates/alerts so collector outages never silently show green.

### 36.11. Sample Runbook Closure Statement

> Discovered an export API permitting tenant reporters to download uncontracted contact fields. Creation and download routes were restricted, backends migrated to approved aggregate DTOs, raw-table SQL grants tested against real DB principals, and synthetic Tenant A/B negative tests passed. Historic raw files in older object versions and vendor backups remain partially unverified; these locations stay **`PARTIAL`/`UNKNOWN` with assigned owners**, lacking grounds to declare physical erasure everywhere. Follow-up legal/business duties rest with Data Owners, Privacy/Legal, Security, and custodians per charter.

## 37. Production Case Study: Multi-Tenant Booking API With Safe Logs and Exports

### 37.1. Architecture and Requirements

Consider an organization deploying a booking system to production comprising:
- Spring Boot Booking API and Admin/Reporting API.
- PostgreSQL primary/read replica, Redis, and Kafka outbox/retry/DLQ.
- Nginx/API Gateway, centralized structured logging, and third-party APM.
- Versioned object storage bucket for CSV/XLSX/PDF exports.
- KMS, secrets manager, and OIDC identity provider.
- BI vendor, notification SaaS, backups, and DR.
- Two synthetic tenants: `tenant-test-a` and `tenant-test-b`.

Business requirements: **tenant analysts view monthly completed bookings per center**; support agents view masked contacts for authorized cases; compliance auditors read export metadata. No role holds default authority to download all customer lists or read private notes/payment secrets.

### 37.2. Pre-Work Checklist

| Control | Illustrative Owner | Expected Evidence |
| --- | --- | --- |
| Data fields/classification | Data Owner + Security | Reviewed data catalog |
| Business purpose/recipients | Data Owner + Privacy | Approved export contract |
| Safe log schema | Application Owner | Actual structured sink event |
| Gateway/APM redaction | Platform/Security | Mock collector negative tests |
| SQL projection/tenant RLS | DBA/Application | Real-role integration tests |
| CSV/PDF/XLSX safety | Reporting Owner/QA | Generated file inspections |
| Download authz/expiry | Application/Security | Pre/post-expiry and role tests |
| S3/object version lifecycle | Platform/Records | Version inventory and states |
| Vendor access/retention | Vendor/Privacy/Legal | Agreements + scoped proof |
| Restore protection | Platform/Records | Isolated restore drill |
| Independent go/no-go | Release Authority | Risk review stating limitations |

### 37.3. Data Map and Classification Policy

~~~text
booking_ref: synthetic-book-017
tenant_ref: tenant-test-a
class: CUSTOMER_PERSONAL
source_status: COMPLETED
contact: fake-contact@example.invalid
support_note: synthetic-sensitive-note
payment_secret: inert-noncredential-marker
approved_report_output:
  - month_bucket
  - center_code
  - completed_count
not_in_report:
  - booking_ref
  - tenant_ref (used for trusted server filter)
  - contact
  - support_note
  - payment_secret
logging_output:
  - action_code
  - outcome_code
  - reason_code
  - safe_correlation_ref
~~~

Synthetic markers must never match live credentials or real customer records. `recordRef` and `correlationRef` still need linkability reviews.

### 37.4. Contrasting Data Flows

~~~mermaid
flowchart TD
    A["Synthetic booking records"] --> B["Spring Boot API"]
    B --> C{"Purpose-specific data output contract?"}
    C -- "No: anti-pattern" --> D["Full Entity -> raw CSV / raw logs"]
    D --> E["APM / SIEM / BI / object versions"]
    E --> F["Overcollection and unmanaged copies"]
    C -- "Yes" --> G["Trusted tenant + field projection"]
    G --> H["Approved aggregate at source"]
    H --> I["Private export object"]
    I --> J["Download after current authz"]
    B --> K["Safe structured logging"]
    K --> L["SIEM/APM minimal events"]
    M["Versioned policy, holds, recipient and retention"] --> C
    N["Independent synthetic tests and evidence"] --> J
    N --> L
~~~

### 37.5. Scenario 1 — `INFO` Log Accidentally Dumps Whole Request

A developer leaves `log.info("request={}", BookingRequest)` in place; `toString()` exposes fake email, phone, and notes, and log shippers forward events to SIEM and APM. Corrective steps:
1. Remove raw object logging.
2. Emit controlled `reason`/`action`/`status` codes.
3. Sanitize exception, HTTP wire, and MDC configs.
4. Inspect live collector sinks using fake PII/token markers.
5. Review historic log copies, sinks, and retention per owner.
6. Preserve mandatory security audits per policy rather than deleting logs indiscriminately.

**Evidence:** fake markers absent across tested app/gateway/APM sinks, schema check `PASS`, historic provider backups marked `PARTIAL` pending vendor proof.

### 37.6. Scenario 2 — Tenant A Downloads Tenant B's CSV

The download route validates only an unguessable `jobRef`, skipping tenant ownership and recipient checks. Any User A holding B's link fetches B's file. Corrective steps:
1. Authorize create and download independently.
2. Verify actor, tenant, ownership, current policy, and expiry at download.
3. Lock down direct object IAM and presigned scopes.
4. Test positive Tenant B fixtures alongside negative A→B `DENY`.
5. Audit previously issued links, caches, and downloads.

**Evidence:** authorized verifier confirms Tenant B row exists, while A is denied via both app and storage delivery layers. Never mark a 404 caused by unseeded Tenant B as PASS.

### 37.7. Scenario 3 — CSV Cell Triggers Formula Execution

A source free-text note carries synthetic `"=1+1"`. RFC-valid CSV quotes pass syntax checks, yet spreadsheets evaluate the formula on open. Corrective steps:
1. Omit free text when unneeded for reporting.
2. Where needed, apply client-approved text serialization strategies.
3. Test leading whitespace/TAB/CR, quotes, delimiters, newlines, and round-trip re-imports.
4. Lock XLSX cell types and verify external link bans where workbooks apply.
5. Verify opened outputs in target spreadsheet readers rather than comparing raw text alone.

**Evidence:** test fixtures and supported spreadsheet versions logged in report; zero external formula evaluation.

### 37.8. Scenario 4 — Download Link Expired Yet Object Remains Fetchable

The app DB marks `EXPIRED`, yet the presigned URL TTL runs longer and the bearer link continues fetching the object. Corrective steps:
1. Align short-lived signed URLs/object grants with exact download windows.
2. Revalidate current policy or route through controlled download proxies where viable.
3. Test before, at, and after expiry using provider-specific token behavior.
4. Distinguish expired access from disposed object bytes.
5. Track older object versions, backups, and browser downloads separately.

**Evidence:** expired links denied in test env, object lifecycles tracked independently, client-downloaded copies stay `UNKNOWN` outside server reach.

### 37.9. Scenario 5 — Logs and Legacy CSV Fields Linger at Vendors

APM SaaS retained raw HTTP headers via default instrumentation, and a BI vendor ingested extra columns from older exports. App fixes do not wipe remote vendor storage/backups. Corrective steps:
1. Audit vendor contracts, regions, subprocessors, and logging defaults.
2. Stop excess egress at source and narrow vendor access.
3. Submit scoped correction/deletion/retention requests.
4. Separate `ACKNOWLEDGED` from `VERIFIED_FOR_SCOPE`.
5. Assign owners to historic backups and unknowns.

**Evidence:** new synthetic outbound traffic minimized and current vendor ingestion verified; historic backups remain `PARTIAL`/`UNKNOWN` lacking inspection.

### 37.10. Scenario 6 — Worker Crash Spawns Orphan Raw Objects

An export worker crashes mid-multipart upload; a queue redrive writes a second object and links only the second key, leaving the first orphaned. Corrective steps:
1. Enforce deterministic idempotent `jobRef`/object keys.
2. Inventory staging areas, multiparts, and older object versions.
3. Combine outbox transactions with orphan reconcilers.
4. Test failures, cancellations, restarts, and cleanup sweeps.
5. Respect legal holds and approved archive retention.
6. Track per-copy evidence rather than one job-level boolean.

### 37.11. Scenario 7 — Backup Restore Reopens Restricted Exports

An older snapshot carries raw CSVs and stale link metadata. Restoring directly into prod re-exposes older downloads. Corrective step: isolate restores, reconcile against current deletion/hold/authorization ledgers, run negative access probes, and verify before opening consumers. **Backup retention** itself may stay lawful while restored operational reuse must honor current policies.

### 37.12. Scenario 8 — "Zero Errors" Because Exporter Disconnected

Prometheus shows "0 raw leaks" simply because log collectors/scanners crashed. Corrective step: monitor expected-source heartbeats, scan freshness, synthetic positive canaries, and absent-series alerts. Never sign PASS while high-risk sinks lack visibility.

### 37.13. Controlled Release Sequence

~~~mermaid
sequenceDiagram
    participant D as Data Owner
    participant S as Security/Privacy
    participant A as Booking API
    participant W as Export Worker
    participant O as Object Storage
    participant V as Independent QA
    participant R as Recipient

    D->>S: Approve report purpose and allowed fields
    S->>A: Versioned policy and audit requirements
    R->>A: Request tenant aggregate
    A->>A: Authenticate and authorize before enqueue
    A->>W: Scope-bound export jobRef
    W->>W: Revalidate tenant/purpose/fields
    W->>O: Private encrypted minimal file
    W->>V: Safe schema/job/copy evidence
    V->>V: Test API, CSV, IAM and log receivers
    V-->>A: PASS for tested scope
    R->>A: Request download
    A->>A: Recheck current recipient and expiry
    A->>R: Controlled file delivery
    O->>O: Retention/version-aware lifecycle
    O-->>V: Per-sink disposition evidence or unknown
~~~

### 37.14. Synthetic Acceptance Report

~~~json
{
  "exerciseRef": "booking-log-export-synthetic-production-gate",
  "environment": "isolated-integration",
  "approvedContractRef": "BOOKING_MONTHLY_AGGREGATE_V2",
  "logSchema": "SAFE_APP_LOG_SCHEMA_V2",
  "gatewayHeaderRedaction": "PASS_FOR_TESTED_HEADERS",
  "apmOutboundMarkerTest": "PASS_FOR_TESTED_RECEIVER",
  "secretLeakTest": "PASS_WITH_FAKE_CREDENTIALS",
  "tenantAOwnReport": "ALLOWED",
  "tenantACrossTenantB": "DENIED_WITH_POSITIVE_FIXTURE",
  "rawColumnProjection": "DENIED_FOR_TESTED_EXPORT_TYPE",
  "csvFormulaCells": "PASS_FOR_SUPPORTED_TEST_CLIENTS",
  "signedUrlExpiry": "DENIED_AT_CUTOFF_IN_TEST",
  "stagingCrashCleanup": "PASS_FOR_INJECTED_FAULTS",
  "currentObjectLifecycle": "VERIFIED_FOR_TEST_SCOPE",
  "olderObjectVersions": "RETENTION_PENDING",
  "apmVendorBackups": "UNKNOWN",
  "browserDownloadedCopies": "NOT_ASSESSED",
  "overall": "PARTIAL_WITH_OWNER_REVIEW",
  "rawPersonalContentInEvidence": false,
  "limitations": [
    "No real production customer records used",
    "No statement of universal physical erasure",
    "Vendor and end-user device copies require separate process"
  ]
}
~~~

### 37.15. Lesson Summary

**"Logs and exports protected"** takes more than writing a filter or hiding a Download button. It demands an integrated architecture: **data contracts + least-privilege storage + producer-side safe logs + per-request export auth + governed artifact lifecycles + negative synthetic tests + honest per-sink evidence**. An outcome of `PARTIAL` is often far more accurate and helpful than claiming "all safe" while vendor or client backups stay unverified.

## 38. Fifty Common Mistakes With Logs and Exports Before Production

1. **Assuming `log level=INFO` automatically prevents PII leaks.**
2. **Dumping whole request/response/Entity objects into logs for easy debugging.**
3. **Assuming `ERROR` stack traces are safer than `DEBUG`.**
4. **Skipping checks on ORM/JDBC bound-parameter SQL logging.**
5. **Letting gateways/proxies log full query strings holding tokens/emails.**
6. **Allowing HTTP interceptors to log `Authorization`, `Cookie`, or API keys.**
7. **Letting APM agents attach unreviewed attributes/baggage automatically.**
8. **Believing 1% trace sampling means PII never leaks.**
9. **Putting emails, `customerRef`, IPs, or signed URLs in metric labels.**
10. **Leaving thread-local/MDC state uncleaned across async/tenant boundaries.**
11. **Bundling debug logs and security audits under one uniform retention TTL.**
12. **Disabling security audits instead of removing leaked fields from payloads.**
13. **Letting application executors freely edit or delete their own audit trails.**
14. **Embedding raw DLP-matched secrets in shared alerts or tickets.**
15. **Equating log rotation with erasing vendor/backup copies.**
16. **Grepping only local app logs while ignoring gateways, shippers, SIEMs, and APMs.**
17. **Embedding raw contact identifiers in correlation IDs or log filenames.**
18. **Keeping debug logs indefinitely "just in case."**
19. **Assuming TLS + encryption at rest justify oversharing.**
20. **Omitting data owners and classifications for log sinks.**
21. **Allowing every `VIEW` role to bulk-download tenant CSVs.**
22. **Hiding Download buttons in UI while leaving backend export endpoints open.**
23. **Running `SELECT *` and relying on CSV writers to drop extra columns.**
24. **Returning `List<BookingEntity>` so new schema fields leak automatically.**
25. **Overlooking nested JSON, hidden XLSX tabs, and PDF metadata.**
26. **Trusting client-supplied `tenantId` or purpose strings as auth authority.**
27. **Failing to separate `CREATE_EXPORT` and `DOWNLOAD_EXPORT` privileges.**
28. **Letting async workers write raw staging files before verifying permissions.**
29. **Skipping policy rechecks at execution/download after grants shift.**
30. **Treating unguessable UUIDs/`jobRef`s as ownership authorization.**
31. **Issuing overly long-lived presigned URLs or logging them.**
32. **Revoking app roles while assuming issued signed URLs expire immediately.**
33. **Equating a 404 on current objects with deleting all object versions.**
34. **Forgetting incomplete multipart uploads after crashes, cancellations, or retries.**
35. **Leaving staging CSV/Parquet dumps in shared buckets or on laptops.**
36. **Omitting quotas for export volume, concurrency, job rate, and memory.**
37. **Assuming RFC CSV quoting neutralizes spreadsheet formula injection.**
38. **Treating single-quote prefixes as a universal fix without client tests.**
39. **Masking PDFs with black boxes while leaving text layers/OCR intact.**
40. **Building ZIP bundles without path-traversal, manifest, or metadata checks.**
41. **Granting export workers KMS decrypt-all or broad bucket listing rights.**
42. **Sending encrypted files and passwords over the same unverified channel.**
43. **Forwarding raw data to AI/log vendors merely "to summarize errors."**
44. **Treating vendor HTTP 202/ACKs as proof all copies were destroyed.**
45. **Restoring old backups and opening downloads before reconciling ledgers.**
46. **Deleting held logs/backups just to make retention KPIs pass.**
47. **Reusing live PII or production secrets in CI fixtures and canaries.**
48. **Testing cross-tenant `DENY` on nonexistent records and reporting `PASS`.**
49. **Reading zero findings as safe while telemetry collectors are down.**
50. **Declaring "all logs and exports protected" while vendor/client copies sit `UNKNOWN`.**

### 38.1. Design Mistakes Usually Fix Leaks Too Late

Exporting full DTOs and masking inside BI dashboards means data already escaped the source. Letting gateways log raw `Authorization` headers while scrubbing later in SIEM leaves buffers exposed. Prioritize **source-level projection/omission** and test actual egress rather than depending on late filters.

### 38.2. Governance Mistakes Conflate Distinct Decisions

- **Allowed to log** differs from **allowed to read logs**.
- **Allowed to view a record** differs from **allowed to export it**.
- **Allowed to create an export** differs from **allowed to download/share it**.
- **Allowed to retain under hold** differs from **allowed to process for new goals**.
- **Link expired** differs from **copy destroyed**.
- **Received ACK** differs from **verified within scope**.

Codify these distinctions into policies, state machines, and negative tests rather than relying on verbal staff guidelines.

### 38.3. Testing Mistakes Over-Trust `PASS`

Unit tests with fake clocks can pass while CDNs cache signed URLs; text CSV parsers pass while Excel executes formulas; local logs stay clean while APM agents leak raw headers. Acceptance must span **code, real roles/data planes, sink integrations, failure modes, and explicit scope limits**.

## 39. Twenty-Five Production Checklist Lab Exercises

**Context:** Spring Boot Booking API connected to PostgreSQL, Kafka, Redis, reverse proxies, APM/SIEM, versioned object storage, CSV/XLSX/PDF exports, KMS, backups, and SaaS. Use strictly synthetic fixtures and test roles—never touch live production secrets, wipe held backups, or ping unapproved external endpoints.

### Exercise 1 — Log/Export Inventory

Map flows from `BookingRequest` through app loggers, gateways, APMs, SIEMs, export workers, object storage, downloads, browsers, vendors, and backups. Record owner, class, purpose, recipient, retention, and unknown copies per asset.

### Exercise 2 — Safe Log Schema

Design a structured validation event for `createBooking` containing only `eventType`, `actionCode`, `outcomeCode`, `reasonCode`, `safeCorrelationRef`, and `policyVersion`. Explain which fields are excluded at source and why.

### Exercise 3 — Logger Code Review

Replace fake `request.toString()` logging with controlled enums. Write marker tests for email, phone, auth tokens, and support notes—verifying actual formatted sink bytes rather than just logger calls.

### Exercise 4 — Exception Safety

Craft malformed SQL/JSON requests bearing fake sensitive markers. Confirm 4xx/5xx API replies, app logs, and SQL loggers echo zero raw markers while preserving actionable `errorCode`s.

### Exercise 5 — Gateway Headers/Queries

Configure a mock gateway access log preserving only allowlisted headers while scrubbing `Authorization`, `Cookie`, and signed URL queries. Test URL encodings, 4xx/5xx paths, and redirects.

### Exercise 6 — MDC and Async Context

Run concurrent Tenant A/B requests across thread pools and Reactor chains. Confirm zero cross-request MDC bleeding, clean teardowns, and allowlisted context keys only.

### Exercise 7 — Mock APM Collector

Send synthetic contacts and tokens through requests while intercepting outbound span attributes, baggage, and error traces on a mock APM receiver. Prove zero raw markers escape and pin agent config versions.

### Exercise 8 — Audit Integrity

Design metadata-only export audit events; isolate app writers, readers, auditors, and log admins under SoD. Verify executors cannot retroactively edit decision histories.

### Exercise 9 — Per-Class Log Retention

Draft test-only schedules separating debug, app, access audit, APM, CI, and vendor logs. Simulate expired, held, and unknown policies—preserving held audits while preventing infinite debug logs.

### Exercise 10 — Purpose-Specific Export DTOs

Replace raw `BookingEntity` CSV exports with `BookingMonthlySummary`. Enforce output allowlists and add integration tests proving new source columns never auto-export.

### Exercise 11 — SQL Projections and RLS

Seed synthetic Tenants A/B. Build restricted aggregate queries paired with DB roles lacking raw-table `SELECT`. Test direct SQL bypasses alongside `SECURITY DEFINER`, view, and RLS caveats.

### Exercise 12 — Role and Recipient Authorization

Build an `ALLOW`/`DENY` matrix covering customer, tenant analyst, support, DBA, export worker, and vendor. Separate `CREATE_EXPORT`, `DOWNLOAD`, and `SHARE_VENDOR`; test cross-tenant roles.

### Exercise 13 — Java/JUnit Access Evaluator

Extend Sections 31–32 for wrong recipients, unknown labels, unapproved grants, mismatched policy versions, `validFrom`/`expiresAt` cutoffs, and raw bulk exports; state gaps vs real IAM.

### Exercise 14 — CSV Formula Injection

Using synthetic strings starting with `=`, `+`, `-`, `@`, whitespace, TAB, CR, quotes, and newlines, implement target-client text sanitization/cell typing. Verify against real spreadsheet readers and round trips.

### Exercise 15 — XLSX/PDF Safety

Create synthetic XLSX/PDF files with hidden sheets, formula text, fake secret metadata, and visual black overlays. Build automated checks for true redaction, text layers, attachments, cell formats, and external links.

### Exercise 16 — ZIP Packaging

Construct synthetic ZIP bundles testing path-traversal filenames, duplicate entries, and rogue files. Enforce manifest allowlists, filename scrubbing, and size bounds without running archive bombs against prod.

### Exercise 17 — Secure Download Links

Build private object upload/download flows. Verify same-tenant `ALLOW`, cross-tenant `DENY`, expiry cutoffs, role revocation vs active session behavior, and filename sanitization.

### Exercise 18 — Object Version Lifecycles

In an isolated versioned bucket, store old/new synthetic reports, delete the current key, and inspect noncurrent versions, incomplete multiparts, replication, and backup assumptions. Draft a per-sink evidence report.

### Exercise 19 — Async Export Failure Modes

Inject worker crashes, cancellations, duplicate queue deliveries, storage timeouts, and orphan temp objects. Design idempotency keys, orphan sweepers, state machines, and alerts.

### Exercise 20 — KMS/Secret Scoping

Separate export encryption, delivery decryption, and key administration. Verify export workers cannot decrypt unrelated keys; drill simulated secret log leaks and revocation/rotation workflows.

### Exercise 21 — DLP/Egress/Recipients

Simulate a scheduled export pointed at an unapproved vendor. Enforce destination/region denials, validate actual outbound payloads, emit metadata-only alerts, and test sensor outages/false positives.

### Exercise 22 — Monitoring KPIs

Define low-cardinality metrics tracking export decisions, raw denials, log leak findings, staging orphans, `UNKNOWN` object versions, session revocations, and collector health. Specify numerators, denominators, and snapshots.

### Exercise 23 — Backup Restore

Restore a synthetic snapshot containing expired links and deleted/restricted records. Reconcile against current hold, consent, retention, and permission ledgers inside isolation prior to opening downloads.

### Exercise 24 — Regression Suite

Select at least 30 scenarios from T01–T100 covering app/gateway/APM logs, secrets, SQL, Tenants A/B, CSV/XLSX/PDF, link expiry, object versions, canceled jobs, vendors, restores, and positive controls.

### Exercise 25 — Production GO/NO-GO Memo

Draft a complete review memo covering inventories, classification/purposes, log/export contracts, effective IAM/DB grants, critical test outcomes, verified vs unknown copies, retention/holds, runbooks, sign-offs, and final verdict—never claiming full safety while vendor/backup evidence is missing.

### 39.1. Grading Rubric

| Criterion | Meets Standard When |
| --- | --- |
| Scope/owners | Assets/sinks, actors, tenants, and recipients clear |
| Classification | Field and copy labels explicit; `UNKNOWN` handled safely |
| Logging | Live app/gateway/APM/SIEM output bytes minimized |
| Audit | Sufficient metadata, integrity, SoD, retention |
| Export | Purpose-scoped outputs, no automatic raw dumps |
| Authorization | Create, download, recipient, and tenant checked separately |
| File safety | CSV injection, XLSX, PDF, ZIP, and metadata tested |
| Storage | IAM/KMS/versions/replication/temp lifecycles controlled |
| Operations | Quotas, crash/cancel/retry/restore controls verified |
| Tests | Synthetic positive + negative across real roles and sinks |
| Governance | Holds, retention, and exceptions properly approved |
| Evidence | Scoped, bounded limitations, zero raw records |

### 39.2. Lab Boundaries

Exercises develop reasoning, architecture, and isolated integration skills. Never hit live production APIs with admin accounts, send canaries to unapproved SaaS, screenshot customer accounts, or use live tokens. Whenever scope blocks access, record **`BLOCKED`/`REVIEW_REQUIRED`** and escalate rather than bypassing controls.

## 40. Implementation Roadmap Before and After Production

### 40.1. Phase 1 — Lock Owners, Data Maps, and Critical Leaks

- Identify Data Owner, App Owner, Security, Privacy/Legal, Records Manager, DBA/Platform, Vendor Owner, and QA/Audit.
- Inventory log sources/sinks, APM/HTTP gateways, metrics, SIEMs, audits, CI/test artifacts, export jobs, files, recipients, and historic copies.
- Classify fields, record series, and processing purposes, separating secrets, direct identifiers, free text, and linkable metadata.
- Hunt down raw request logs, leaked signed URLs, direct DB dumps, public links, and cross-tenant grants.
- Audit existing retention/hold/deletion schedules per sink.
- Establish critical release vetoes: secret leaks, raw oversharing, unauthorized downloads, cross-tenant breaks, unapproved vendor egress.
- Contain exposed public/unapproved paths under authority without breaking mandatory audits.
- Create synthetic fixtures supplying positive markers and baseline checks.

**Deliverables:** Log/export asset inventory, ownership & class registry, prioritized risk backlog, initial GO/NO-GO tests, explicit unknowns.

### 40.2. Phase 2 — Enforce Controls at the Source

- Implement allowlisted structured log schemas.
- Scrub queries, headers, and exception strings at apps and gateways—not just downstream SIEMs.
- Lock down APM attributes/baggage and verify outbound payloads.
- Separate security audit metadata from diagnostic logs under SoD.
- Define approved export types binding purpose, recipient, tenant, fields, volume, and timing.
- Enforce minimal DTOs/projections/aggregates instead of full entities.
- Restrict DB roles, RLS/views, direct export paths, and storage IAM.
- Implement CSV formula, XLSX, PDF redaction, ZIP manifest, and filename controls.
- Build export state machines, private encrypted staging, secure delivery, and live auth rechecks.
- Establish safe evidence vaults and assign owners for object versions, backups, and vendor copies.

**Deliverables:** Runtime controls, reviewed YAML/contracts, source-to-sink mappings, JUnit/integration/format tests, formal approvals.

### 40.3. Phase 3 — Rehearsal and Release Gate

- Test end-to-end app, gateway, APM, and shipper pipelines using synthetic markers.
- Run synthetic Tenant A/B access tests with positive B controls and raw-column exclusions.
- Verify live DB exporter roles, RLS/view boundaries, download IAM, and KMS scopes.
- Test before/at/after expiry cutoffs and provider session behavior.
- Test CSV formula sanitization across target readers, true PDF redaction, and ZIP safety.
- Inject crashes, cancellations, retries, and storage timeouts confirming orphan cleanup.
- Inspect object versions, replicas, backups/holds, and isolated restores.
- Verify collector-offline and known-positive alerting.
- Issue decision memo: `PASS`/`FAIL`/`UNKNOWN` per scope, reviewers, risks, exceptions.
- Enforce **`NO-GO`** on unresolved critical leaks or cross-tenant exports per policy.

**Deliverables:** Signed go/no-go evidence, resolved high-risk flaws, explicit release conditions, recorded residual risks.

### 40.4. Phase 4 — Post-Release Operations

- Monitor schema drift, new gateways, APM exporters, and BI recipients.
- Track raw export requests, auth failures, log secret findings, staging orphans, and unhealthy collectors.
- Execute per-sink retention and disposal while respecting held audits and backups.
- Audit vendor contracts, subprocessors, regions, and data return/erasure confirmations.
- Recertify IAM grants, signed URL rules, KMS policies, and admin/support accounts.
- Run regular isolated DR restore drills verifying current restrictions and download gates.
- Measure copy inventory completeness, output conformance, and critical test pass rates.
- Investigate leak alerts using safe metadata while blocking new copy sprawl.
- Update runbooks, training, code templates, and audit tracking.
- Maintain **`PARTIAL`/`UNKNOWN`** with active owners wherever verification remains incomplete.

**Deliverables:** Credible dashboards tracking real denominators/coverage, incident evidence, lifecycle audits, continuous controls QA.

### 40.5. Sample Risk Register

| Finding | Contextual Severity | Owner | Release Treatment |
| --- | --- | --- | --- |
| JWT logged at gateway | Critical | Security/Platform | Block, contain, rotate |
| Tenant A downloads Tenant B file | Critical | Application/Data Owner | Block and fix |
| Export leaks unapproved email column | High/Critical | App/Reporting | Block/review output |
| Legacy object version under approved retention | Contextual | Records/Platform | Governed hold/expiry |
| Client browser copies unobservable | Residual visibility | Recipient owner | Bound claims and contracts |
| Vendor APM backup status unverified | Review | Vendor/Privacy | Request evidence, assign owner |
| Expired debug logs pending purge | Policy-dependent | Platform | Remediate in approved window |
| Scanner offline | Coverage-critical | Observability owner | Mark `UNKNOWN`; risk gate review |

### 40.6. Conditions for Conditional GO

Permitted only when decision authorities approve explicit risk treatments, zero unaddressed critical vetoes exist, scope/timeframes are bounded, and compensating controls hold evidence. "Deadline arrived" never justifies skipping tests. Record approver, `exceptionRef`, expiry, and revalidation triggers.

### 40.7. Definition of DONE by Product and Copy

Checklist compliance holds within scope when:
1. Source logs and export outputs strictly follow allowlists and approved purposes.
2. Effective DB, IAM, API, and recipient grants pass negative tests rather than reading YAML alone.
3. Data classes and tenant bounds remain uncompromised.
4. Files, URLs, staging, object versions, backups, and vendor copies carry per-sink states.
5. Audit evidence tracks scope, timestamp, actor, and method without cloning raw data.
6. Critical tests and collector health pass.
7. Remaining unknowns carry owners and deadlines under risk governance.
8. Specialist QA, legal review, and production release approvals stay independent.

## 41. Final Pre-Production Checklist: "Logs and Exports Protected"?

This checklist verifies in-scope execution—it **never certifies all legal compliance or guarantees zero future leaks**. Assign **`PASS_FOR_TESTED_SCOPE`**, **`FAIL`**, **`BLOCKED`**, **`REVIEW_REQUIRED`**, **`PARTIAL`**, or **`UNKNOWN`**, recording `evidenceRef`, version, timestamp, and owner. Any critical `FAIL` triggers formal release-gate action.

### 41.1. Governance and Inventory

- [ ] Service/module scope, owners, reviewers, and release authority defined.
- [ ] App logs, gateways, SQL logs, traces, APMs, SIEMs, and audits inventoried.
- [ ] Export APIs, batch jobs, and download channels cataloged.
- [ ] Staging, object versions, multiparts, backups, vendor stores, and client copies accounted for.
- [ ] Data classes defined across structured fields, free text, and linkable IDs.
- [ ] Data Owner approved processing purposes and output contracts.
- [ ] Privacy/Legal reviewed transfers, records, retention, and holds per charter.
- [ ] `UNKNOWN` tenants/classes/recipients never default to `PUBLIC`/`ALLOW`.
- [ ] Actors, recipients, operations, sources, and targets mapped across trust boundaries.
- [ ] Re-review triggers set for schema, vendor, APM, and region changes.
- [ ] Exceptions record exact scope, justification, authority, expiry, and review plans.
- [ ] Product/technical verification and independent QA sign-offs kept separate.

### 41.2. Application Logs and Exceptions

- [ ] Structured logging enforces an allowlist of safe fields, keys, and enum values.
- [ ] Full `BookingRequest`, Entities, and customer DTOs are never logged by default.
- [ ] Secrets (access/refresh tokens, API keys, cookies, private keys) excluded from logs.
- [ ] Emails, phones, notes, payment fields, and unneeded PII absent from logs.
- [ ] Exception logs echo zero raw requests or sensitive SQL bound values.
- [ ] 4xx/5xx responses return safe error codes/messages without stack traces.
- [ ] MDC/async contexts never bleed across concurrent users or tenants.
- [ ] `CorrelationRef` classified and restricted to authorized lookup scopes.
- [ ] `DEBUG`/`TRACE`/wire logging gated against accidental production activation.
- [ ] Live log output verified using synthetic positive/negative fixtures.
- [ ] Defenses avoid relying solely on a single downstream regex scrubber.
- [ ] Mandatory security audits remain active under approved policy.

### 41.3. Gateways, APMs, Metrics, and SIEMs

- [ ] Gateways/proxies strip `Authorization`, `Cookie`, and signed URL queries.
- [ ] User-Agent, IP, and exact paths minimized with retention reviewed.
- [ ] WAF matched-payload samples avoid leaking raw personal content.
- [ ] APM traces, attributes, baggage, and SQL spans enforce allowlists/redaction.
- [ ] APM agents, exporters, `remote_write`, and SIEM sinks fully inventoried.
- [ ] Outbound log/trace events tested end-to-end against mock receivers.
- [ ] Metric labels use bounded low-cardinality enums rather than customer IDs.
- [ ] Alerts and tickets attach zero raw DLP snippets or full dumps.
- [ ] Log/SIEM read, admin, and delete permissions segregated by role and purpose.
- [ ] Audit integrity, clock/event ordering, and tamper resistance verified.
- [ ] Separate approved schedules defined for debug, audit, APM, and CI logs.
- [ ] Collector/sensor health, freshness, expected sources, and blind spots monitored.
- [ ] Absent metric series or empty charts never interpreted as clean.

### 41.4. Export Contracts and Minimization

- [ ] Business purposes explicit, current, and formally approved.
- [ ] Recipients, regions, and subprocessors verified against approved contracts.
- [ ] Data classes, fields, rows, tenants/cohorts, and date ranges tightly bounded.
- [ ] Output types/`schemaVersion` allowlisted—never `SELECT *`.
- [ ] ORM entities and nested sensitive fields never serialized directly into files.
- [ ] Aggregations computed at source whenever business needs allow.
- [ ] Small-group/inference risks reviewed via defined privacy methodology.
- [ ] Output accuracy (timezones, `NULL`s, duplicates) verified.
- [ ] Newly added `UNKNOWN` fields never auto-included.
- [ ] Raw staging files never created prior to policy authorization.
- [ ] Case-specific subject access/export approvals verified strictly.
- [ ] Retention-only, legal hold, consent, and active-use bounds separated.
- [ ] Raw exports never opened to marketing/AI simply because files exist.
- [ ] CI schema-diff gates guard API, webhook, and report contracts.

### 41.5. Creation, Download, Sharing, and Multi-Tenant Isolation

- [ ] `CREATE_EXPORT` separated from `VIEW`/`READ_RECORD` rights.
- [ ] `DOWNLOAD_EXPORT` rechecks live actor, owner, tenant, purpose, and expiry.
- [ ] `SHARE_VENDOR` mandates independent recipient and business approval.
- [ ] `TenantRef` resolved exclusively from trusted auth contexts.
- [ ] Backends/SQL never trust client-supplied tenant headers as authority.
- [ ] Direct DB `SELECT` on raw tables denied for unauthorized report roles.
- [ ] PostgreSQL RLS, views, inherited grants, and `BYPASSRLS` tested via real roles.
- [ ] Positive Tenant A/B fixtures and negative cross-tenant tests pass.
- [ ] Token/role expiry, session revocation, and break-glass boundaries tested.
- [ ] Object IAM, KMS, `List`, `Get`, and `Versions` permissions strictly minimal.
- [ ] Export worker lacks global data superuser privileges.
- [ ] Rate, size, duration, and concurrency quotas enforced per policy.
- [ ] Unguessable `jobRef` protections supplement rather than replace ownership checks.
- [ ] Pre- and post-execution actor/approval/version audit trails recorded.

### 41.6. CSV/XLSX/PDF/ZIP and File Delivery

- [ ] CSV quoting, delimiters, encoding, newlines, and `NULL` formatting verified.
- [ ] Formula injection (`=`, `+`, `-`, `@`, whitespace/TAB/CR) tested thoroughly.
- [ ] Target spreadsheet clients tested without relying on one generic escaping trick.
- [ ] XLSX cell text formatting, hidden sheets, and external links audited.
- [ ] PDF true redaction strips content from text layers, metadata, and attachments.
- [ ] ZIP contents, paths, filenames, sizes, and attachments verified against manifests.
- [ ] Filenames omit customer/tenant PII/secrets and block path traversal.
- [ ] `MIME`, `Content-Disposition`, and `Cache-Control` follow delivery policy.
- [ ] Exports segregated by scope/classification rather than bundling excess raw ZIPs.
- [ ] Presigned URLs kept short-lived and absent from logs/referrers/tickets.
- [ ] Link cutoffs verified before, at, and after exact expiration instants.
- [ ] Downloads log metadata-only audits without dumping raw bodies.
- [ ] Local browser/client copies never misrepresented as server-erasable.

### 41.7. Object Storage, Lifecycle, Vendors, and DR

- [ ] Staging objects private, encrypted, owned, and lifecycle-managed.
- [ ] Separate tracking for current objects, older versions, replicas, and backups.
- [ ] Failed multipart uploads and orphan files reconciled cleanly.
- [ ] Cancellations, crashes, retries, and duplicate tasks pass idempotent cleanup tests.
- [ ] Revoking signed URLs, sessions, or keys never conflated with erasing copies.
- [ ] Vendor, APM, SIEM, and BI processors align with approved purpose/retention/regions.
- [ ] Vendor HTTP 200/202 ACKs distinguished from `VERIFIED_FOR_SCOPE`.
- [ ] Legal holds and preserved evidence shielded from premature deletion.
- [ ] Access expiry vs destructive disposal tracked with separate proofs.
- [ ] Restored snapshots quarantined until current ledger reconciliation finishes.
- [ ] Deleted/restricted exports prevented from resurrecting during restore/replay.
- [ ] DR backups and keys protected from reckless wiping aimed at KPI cosmetics.
- [ ] Offline downloads and unknown external copies assigned owners/reviews.
- [ ] Uninspectable historic copies marked honestly as `PARTIAL`/`UNKNOWN`.

### 41.8. Testing, Monitoring, Go/No-Go, and Reporting

- [ ] JUnit policy tests cover positive and negative actor/tenant/purpose/field cases.
- [ ] Actual app, gateway, APM, and SIEM log outputs checked with fake markers.
- [ ] SQL exporter roles and object IAM verified with real identities.
- [ ] CSV/XLSX/PDF/ZIP files tested against target consumer software.
- [ ] Test subset from T01–T100 selected per risk and trust boundaries.
- [ ] Positive controls prevent false PASS from missing fixtures.
- [ ] Async job crashes, cancellations, retries, and orphans tested.
- [ ] Link expiry and revocation/session behavior validated per storage provider.
- [ ] Collector health, scan freshness, and known-positive DLP alerts tested.
- [ ] High-risk secret leak and cross-tenant export alerts routed and active.
- [ ] SLAs/KPIs anchored in approved policy rather than demo constants.
- [ ] Critical failures treated as hard vetoes rather than averaged away.
- [ ] Reports state numerators, denominators, scope, snapshots, methods, and versions.
- [ ] Evidence vaults contain zero full raw exports or active credentials.
- [ ] Independent reviewers verify outcomes, exceptions, and residual risks.
- [ ] `UNKNOWN`/`PARTIAL` items carry owners and due dates without false greens.
- [ ] Technical authoring kept distinct from independent QA, legal sign-off, and live release authority.

**Takeaway:** The **"Logs and Exports Protected"** checklist requires proving **exactly which data enters every log, trace, audit, and export file, for what purpose, who can view/create/download/share it, within which tenant/field scope, across which sinks, and for how long**. Setting a log level, enabling HTTPS, encrypting files, hiding Download buttons, or running a SQL `DELETE` is never enough. Eliminate raw PII/secrets at the source, standardize allowlisted structured logs, inspect live gateway/APM/SIEM outputs, enforce purpose-scoped export DTOs/projections, segregate `CREATE`/`DOWNLOAD`/`SHARE` grants, block CSV formula injection and fake PDF redaction, lock down URLs/IAM/KMS, govern staging/object versions/backups/vendors, validate restores and failure paths, track collector health, and run synthetic positive/negative suites. Anchor every conclusion in **scoped, per-copy evidence**—whenever vendor backups, local browser downloads, or provider session semantics remain unverified, mark **`PARTIAL`/`UNKNOWN` with owners and follow-up reviews** rather than claiming every production log and export is unconditionally safe.
