# Logging Policy in Security Assurance

## 1. Why Does an Organization Need a Logging Policy?

Suppose a SaaS invoicing platform has deployed authentication, tenant-level authorization, encryption, and security alerts. One day, a customer reports that their account may have downloaded invoices belonging to another business. Operations opens the dashboard and sees the API running normally, yet the logs lack who performed the export, omit the associated tenant, do not record authorization decisions, and retain data for only two days. The organization struggles to answer **what happened, who was affected, and which control failed**.

Conversely, logging every full HTTP request and response to "avoid missing evidence" creates new risks: access tokens, passwords, customer details, and payment data get copied en masse into log stores accessible to many staff.

A **logging policy** is an approved rule set defining **which events must be recorded, which fields are allowed, who is accountable, how logs are collected, protected, retained, and accessed, and how enforcement is verified**. Policy must balance three needs:

1. **Observability and investigation:** enough trail to detect anomalous behavior, reconstruct event timelines, and support incident response.
2. **Safety and privacy:** preventing logs from becoming an exposed, tamper-prone, or misused repository of sensitive data.
3. **Assurance evidence:** a verifiable basis showing security controls and related workflows are designed and operating as required.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is evidence-backed evaluation of whether security objectives are met—from risk analysis, requirements, and controls through testing, audits, remediation, and continuous assurance. Logging policy connects all of these: logs act both as a **control supporting detection and traceability** and as an **evidence source** for evaluating other controls.

> **Having logs does not guarantee trustworthy evidence.** You must verify which events are covered, whether identity sources are trusted, whether timestamps are accurate, whether records can be altered/deleted, whether events are dropped under failure, and whether reviewers can retrieve the exact required scope.

## 2. Concepts and Objectives to Distinguish

| Term | Meaning | Common Confusion |
| --- | --- | --- |
| **Application log** | Record of application events, processing state, and errors. | A technical stack trace may not identify who performed a security action. |
| **Security event log** | Record of events meaningful for security detection, investigation, or evaluation. | Not every `ERROR` log is a security event; many key security events occur at `INFO`. |
| **Audit trail / audit log** | Chronological trail of critical actions, actors/objects, timestamps, resources, outcomes, and linkage. | Logs alone do not automatically prove legal *non-repudiation*. |
| **Access log** | Record of service/resource access requests or access to the logging system itself. | An HTTP 200 does not prove a business transaction succeeded or access was authorized. |
| **Telemetry / observability** | Logs, metrics, traces, and signals explaining system behavior. | Distributed traces aid debugging but do not replace properly designed business audit events. |
| **SIEM / log analytics** | Centralized aggregation, correlation, search, and analysis platform. | Buying a SIEM does not prove every critical source is integrated and sending complete logs. |
| **Detection rule / alert** | Condition identifying suspicious activity and notifying responders. | An alert existing does not mean it reaches the right responder or receives timely action. |

Logging supports multiple security objectives:

- **Confidentiality:** detect and trace improper reads or exports of sensitive data.
- **Integrity:** record critical changes, actors, reference values, and check outcomes to reconcile discrepancies.
- **Availability:** monitor failures, outages, and resource abuse; support root-cause investigation.
- **Accountability:** establish actor, action, and outcome to the extent provable.
- **Incident response and audit:** furnish artifacts supporting timeline reconstruction, incident scoping, and remediation verification.

No logging system can prove **no attack occurred**. Absence of traces may mean no event happened—or it may reflect coverage gaps, pipeline failures, short retention, or dropped logs.

## 3. Distinguishing Policy, Standard, Procedure, and Implementation Guide

Policy should set governance-level requirements rather than embedding every tool's configuration flags.

| Document Tier | Question Answered | Logging Example |
| --- | --- | --- |
| **Policy** | What **must the organization ensure**, who is accountable, and who approves exceptions? | Privileged actions, sensitive data access, and security control changes must maintain an appropriate audit trail. |
| **Standard** | What are the minimum requirements and uniform structure? | Event fields, timestamp format, source identity, retention tiers by data class, protection mandates. |
| **Procedure / runbook** | What must staff do and in what sequence? | How to respond to log pipeline failure alerts, extract investigation logs, verify stream recovery. |
| **Implementation guide** | How is it built with specific technology? | Spring Boot, API Gateway, Kubernetes audit, cloud audit trail, and log forwarding configs. |
| **Evidence / test plan** | How do we verify rules are enforced? | Security event generation tests, coverage reports, RBAC checks, collector fault tests, finding reports. |

Each tier needs an owner and version control. An overly vague policy ("all systems must log thoroughly") is unverifiable; a product-specific policy becomes brittle when architectures evolve.

### Accountability Starts with Systems and Data

Policy authors cannot independently know every critical business event. **Business/data owners** identify high-consequence actions; **security and risk owners** define detection/investigation scenarios; **service/control owners** translate these into requirements and configs; **operators** run pipelines; **assessors** verify evidence.

## 4. Defining Policy Scope and Log Sources

Before mandating a new event, the organization must know **which sources are in scope and which systems ingest from them**:

- Frontend/API applications and background workers executing business transactions.
- Identity Providers, IAM systems, administrative access, and permission grants/revocations.
- Operating systems, containers, orchestrators, API Gateways, WAFs, DNS, and relevant network infrastructure.
- Databases, object storage, message brokers, secrets managers, key management, and data-protection components.
- CI/CD systems, code repositories, artifact registries, config management, deployments, and infrastructure changes.
- SaaS platforms, cloud providers, and third-party services relied upon for controls.
- **The logging platform itself:** collectors, parsers, pipelines, storage indices, alert rules, log-access accounts, and configuration changes.

A **log source inventory** should track: source, owner, key data/events, environment, destination, sensitivity tier, retention class, health monitoring, reconciliation flow, and coverage status.

### Controlling Scope Blind Spots

Suppose core applications ship logs to a SIEM, yet an export job writes directly to object storage without emitting audit events. "100% of apps connected to SIEM" might be true against an incomplete inventory yet **fail to prove 100% coverage of sensitive actions**. Reconcile system inventories, data flows, and security requirements.

**Development, staging, and production** may apply different detailed thresholds, yet every environment must govern test data and credentials appropriately. Never exempt staging from all rules merely because it is non-production, especially if it touches real data or shared assets.

## 5. Which Security Events Must Be Logged?

Policy should define **minimum event categories aligned with risk and verifiability**, then standardize an event catalog per service. The table below is a starting point:

| Event Category | Examples to Evaluate for Logging | Assurance Objective |
| --- | --- | --- |
| **Authentication** | Login success/failure, MFA, rejected tokens/sessions, lockouts/unlocks, auth factor changes. | Detect identity abuse, verify authentication policy. |
| **Authorization** | Denied access to sensitive objects, role changes, privilege grants/revocations, tenant boundary violations. | Verify least privilege enforcement and detect privilege abuse. |
| **Sensitive data access** | Bulk downloads/exports, sensitive feature access, policy-defined anomalous reads. | Establish who read/exported what, when, and within what scope. |
| **Privileged actions** | Admin logins, IAM edits, key creation, firewall policy changes, storage configs, break-glass actions. | Accountability and detecting changes to critical controls. |
| **Critical business/data mutations** | Amount edits, payment status changes, cancellations, ownership transfers, payout-destination changes. | Investigate integrity and reconcile transactions. |
| **Configuration/deployment changes** | Releases, rollbacks, secret/cert rotations, disabling scanners, editing logging policy or retention. | Correlate changes to risk and operational evidence. |
| **Attack and control signals** | WAF rule triggers, rate limits, anomalies, malware alerts, failed integrity checks. | Support detection and response for threat scenarios. |
| **Availability and dependency incidents** | Lost dependencies, critical job failures, queue backlogs, restores/failovers, overloads. | Support outage investigation and recovery verification. |
| **Logging health** | Agent disconnects, full queues, parser errors, clock drift, backlogs, log edits/deletions, access errors. | Detect **loss of visibility** and protect evidence. |

### Logging Both Successes and Failures Selectively

Logging only errors hides **who successfully read data**. Logging only successes misses unauthorized attempts. Policy should define per event: whether success, denial, exceptions, or multiple states are logged; which fields are needed for investigation; acceptable volume; and related security controls.

You do not need to log every insensitive read at identical verbosity. Excessive log volume inflates cost, dilutes signal, and risks availability incidents. Choices must rest on **risk scenarios, verification goals, and mandatory obligations**, not "the more the better."

### What Is Insufficient for Assessment?

- A line reading `"authentication failed"` **without source, timestamp, or standardized reason** is hard to investigate.
- A line reading `"Invoice exported"` **without actor, tenant, and job ID** cannot trace an export file.
- A stack trace dumping full request payloads can simultaneously **leak secrets** and omit the authorization decision.
- A dashboard counting HTTP 403s cannot distinguish requests blocked by **proper authorization** from system misconfigurations.

## 6. Standardizing Security Event Schemas

To correlate events across services, policies/standards should establish **minimum fields and consistent semantics**. No single schema suits every organization; mapping to industry formats is fine as long as a clear field contract exists.

| Field | What Must It Answer? | Guidance |
| --- | --- | --- |
| **event_id / event_type** | What type of event is this? | Stable machine-readable name, e.g., `AUTHZ_DENIED`, `INVOICE_EXPORT_REQUESTED`. |
| **occurred_at** | When did the event actually happen? | UTC timestamp in uniform format; distinguish from ingestion time. |
| **observed_at / ingested_at** | When did the logging platform receive it? | Helps measure pipeline lag and detect disconnects. |
| **source_service / component** | Which system, version, and environment emitted it? | Service ID, environment, release, and source instance where helpful. |
| **actor / principal** | Which user or service performed it? | Stable ID from a trusted identity source; never trust arbitrary headers. |
| **action** | What operation was requested/executed? | `READ_INVOICE`, `EXPORT_REQUEST`, `ROLE_GRANTED`. |
| **resource_type / resource_id** | Which resource was affected? | Minimal internal identifier; avoid putting sensitive data in resource names. |
| **tenant / scope** | Which customer or permission boundary? | Trusted tenant ID if needed and permitted to log. |
| **outcome** | Did it succeed, get denied, or fail? | `SUCCESS`, `DENIED`, `FAILED`, `PENDING` per approved convention. |
| **reason_code** | Why did that outcome occur? | `AUTHZ_SCOPE_MISMATCH`, `TOKEN_EXPIRED`, `LIMIT_EXCEEDED`. |
| **request_id / trace_id / job_id** | How do processing steps link together? | Correlation IDs containing no tokens/PII, propagated safely. |
| **schema_version** | Which event structure version is used? | Supports schema evolution and parser/detection compatibility. |

The **actor** field represents an "authenticated user or service identity," distinct from a client-supplied username. On failed authentication, record only a sensitivity-controlled **claimed identity** separated from authenticated principals—never conflate the two.

### Example Approved Export Event

~~~json
{
  "event_type": "INVOICE_EXPORT_REQUESTED",
  "schema_version": "1",
  "occurred_at": "2026-11-28T02:00:00Z",
  "source_service": "invoice-service",
  "environment": "production",
  "release": "2.8",
  "actor_id": "user-482",
  "actor_type": "HUMAN",
  "tenant_id": "tenant-17",
  "action": "EXPORT_INVOICES",
  "resource_type": "EXPORT_JOB",
  "resource_id": "export-job-941",
  "outcome": "ACCEPTED",
  "request_id": "req-f1c5",
  "reason_code": "BUSINESS_EXPORT_AUTHORIZED"
}
~~~

This is **hypothetical data for learning**, not a real production log. For asynchronous jobs, `ACCEPTED` proves only that the request was accepted under those conditions; separate events like `EXPORT_COMPLETED`/`EXPORT_FAILED` linked by job ID are needed to confirm final outcome.

### Timestamps, Ordering, and Time Synchronization

Use explicit-offset or UTC timestamps backed by proper time synchronization. Centralized logs must distinguish **occurrence time**, **ingestion time**, and **processing time**; ingestion order does not always equal occurrence order, especially with queues or network delays. When reconstructing incident timelines, check clock skew and late-arriving events.

## 7. Excluding Secrets and Unnecessary Data

Logs are stored, searched, exported, shipped to vendors, and sometimes retained longer than operational business data. Hence, **logging policy is also data-protection policy**.

### 7.1. Data That Must Never Appear in Logs by Default

- Passwords, OTP codes, verification answers, PINs, private keys, signing keys, and application secrets.
- Access tokens, refresh tokens, session cookies, `Authorization` headers, API keys, client secrets, or account reset tokens.
- Full request/response bodies containing customer records, payment card numbers, health info, or other sensitive data.
- Database connection strings with passwords, URLs containing tokens, or secret query parameters.
- Full file copies or invoice contents logged to "illustrate" an access event.
- Personal data unnecessary for the defined logging purpose.

Attributes like IP addresses, emails, user identifiers, or locations can constitute **personal data** in specific contexts. Never assume unlimited logging and sharing are permitted; evaluate necessity, privacy policy, and applicable obligations.

### 7.2. Minimal Logging Still Sufficient for Investigation

For example, when a user is denied downloading an invoice:

**Log:** event ID, trusted actor ID, tenant ID, resource type, controlled internal invoice ID, action, `DENIED` outcome, reason code, timestamp, and request ID.

**Do not log:** full invoice contents, login tokens, passwords, customer names/addresses, or full request bodies.

When sensitive values need correlation, consider **references to access-controlled records**, masked/encrypted values, or well-designed one-way identifiers. Simple hashes do not protect low-entropy, guessable, or enumerable inputs against dictionary lookup.

### 7.3. Redaction, Validation, and Log Injection

Never rely solely on regex scrubbing at the end of a pipeline; the strongest rule is **never emitting secrets into events in the first place**. Client-controlled strings can inject newlines, control characters, forged JSON, or crafted payloads to mislead parsers and investigators (*log injection/log forging*).

Therefore:

- Use structured logging APIs with proper escaping/serialization and length caps on untrusted fields.
- Never concatenate raw requests, headers, or arbitrary exception messages into security log strings.
- Standardize enums and reason codes rather than logging verbose internal error descriptions.
- Validate and bound data entering telemetry, exception logs, trace baggage, and metadata.
- Test inputs containing newlines, brackets, oversized strings, and canary sensitive values to confirm **no forged events** or broken schemas occur.

## 8. Log Collection Architecture and Trust Boundaries

In distributed systems, a log event crosses several boundaries before reaching an auditor:

~~~mermaid
flowchart LR
    A["Application / API"] --> C["Agent / Collector"]
    B["IAM / Cloud / DB audit"] --> C
    C --> Q["Buffer / Transport"]
    Q --> N["Normalization / Filtering"]
    N --> S[("Protected log storage")]
    S --> D["Detection / SIEM"]
    S --> R["Authorized investigation / Audit"]
    D --> O["On-call / Incident response"]
    M["Pipeline health monitoring"] -. "Verify delivery, lag, drops" .-> C
    M -.-> Q
    M -.-> S
~~~

**Boundaries to identify:** application → collector; collector → transport; processor → log store; log store → searchers/vendors; alerts → responders. Every hop can **drop, alter, delay, duplicate, or expose** data.

### 8.1. Collection and Delivery

- Decouple event emission from request paths where possible so synchronous logging does not bottleneck or fail transactions unnecessarily.
- Protect transport between agents/collectors and receivers; authenticate senders and restrict write permissions.
- When using queues/buffers, define capacity, overflow behavior, retries, and duplicate risk; use event IDs/deduplication as needed.
- Monitor **log ingestion lag, queue depth, drop counts, agent heartbeats, parser errors, and data freshness**.
- Do not monitor only registered sources; maintain processes to spot **newly deployed unboarded sources**.

### 8.2. How Should Applications Behave When the Log Pipeline Fails?

Neither "fail-open" nor "fail-closed" fits every workload. If log storage is unreachable:

- For routine operational events, serving requests while buffering appropriately may continue, provided evidence-loss alerts fire.
- For privileged actions or mandatory-audit transactions, policy may require **blocking execution if minimum evidence cannot be reliably recorded**, or persisting durably at the source before proceeding.
- For safety-critical or life-safety systems, blocking functions on log failure may cause severe harm; assess risks, legal duties, and continuity before deciding.

**Crucially:** document this decision per event class/scenario, test collector outage behavior, and save evidence. Never write a blanket claim "logging is always asynchronous with zero app impact" and assume every audit event is durably saved.

## 9. Protecting Logs from Unauthorized Reading, Modification, Deletion, and Abuse

Logs contain security-sensitive insights: who uses the system, which data is accessed, authentication events, topology, admin accounts, and ongoing investigations. Unprotected centralized logs make high-value targets.

| Risk to Logs | Security Control | Evidence to Inspect |
| --- | --- | --- |
| Unauthorized reading of logs. | Appropriate RBAC/ABAC, isolated investigation roles, need-to-know access, encryption where needed. | Permission matrix, read/export tests, SIEM access logs. |
| Operators or attackers altering/deleting trails. | Separate write vs. delete permissions, retention locks, immutable storage where fitting, monitor edits/deletes. | IAM policies, delete-attempt tests, config-change audits, retention checks. |
| Logs tampered with in transit. | Authenticated, protected transport, source validation, corresponding integrity checks. | Agent/collector configs, source-spoofing tests, TLS/cert checks where applicable. |
| Secrets written into logs. | Data minimization, field allowlists, pre-write redaction, schema change reviews. | Canary/synthetic input tests, sample checks, authorized secret scans. |
| Log path abused for DoS. | Quotas, buffers, limits, event prioritization, capacity planning. | Stress tests, loss/lag telemetry, queue-full behavior. |
| Overly broad access to sensitive log queries. | Access approvals, time-bound JIT access, auditing query/export actions. | Access reviews, query/export audit trails, exception records. |
| Evidence cannot be traced to origin. | Standard time sync, source identity, event schemas, integrity controls, collection records. | Pipeline diagrams, source/destination logs, time-sync checks, correlation tests. |

### Immutability Does Not Equal Completeness

Append-only stores, immutable storage, signatures, or hash chains hinder altering logs **after they are written**, yet **do not prove events were generated and delivered completely**. If the app never emits an event or an agent stops before shipping, immutable storage remains empty.

A standalone checksum/hash detects modification only when paired with **trusted reference values and protected keys/sources**; it does not prove event origin or total completeness. High-assurance needs require combining source generation, privilege separation, independent forwarding, log-loss monitoring, and process audits.

### Chain of Custody

In serious investigations, document who collected logs, when, export method, scope, integrity verification, storage location, access history, and handoffs. Incident log exports should not be treated as ad-hoc dashboard queries lacking history and protection.

## 10. Retention, Access, and Deletion

Policy must specify **how long logs are kept, why, in which storage tier, and how timely deletion is ensured**. No single day count fits all log types or organizations.

### 10.1. Setting Retention by Purpose and Obligation

Factors to weigh:

- Time required for incident detection, investigation, audits, or reconciliation.
- Applicable legal, contractual, and record-keeping obligations; consult legal/privacy.
- Log sensitivity, protection requirements, cost, and risks of keeping data longer than needed.
- Fast search in **hot** tiers, investigation in **warm** tiers, or long-term **archive** storage.
- Authorized preservation requirements (*legal hold/incident hold*).

**Illustrative governance model only**; concrete retention periods must be organizationally approved:

| Log Group | Governance Rule to State | Basis for Choosing Duration |
| --- | --- | --- |
| Privileged action audits | High protection, restricted read access, periodic access audits. | Investigation needs and privileged-control obligations. |
| Sensitive data access logs | Minimal logging, protected identifiers, purpose-bound access. | Risk assessment and accountability requirements by data tier. |
| Detailed operational logs | Optimize volume; summarize before deletion per policy if useful. | Debugging/SLO needs while limiting data accumulation. |
| Infrastructure / IAM security logs | Provenance and correlation capability with apps. | Detection lead times, identity lifecycles, and incident scope. |
| Open incident or audit evidence | Retained and protected under a dedicated process with explicit end criteria/date. | Accountability, evidence preservation, and formal approval. |

### 10.2. Questions to Verify Upon Deletion

- Do logs reside in replicas, snapshots, archives, backups, or vendor systems?
- Is retention enforced across every storage location and copy as specified?
- Who can place a **hold**, who approves lifting a hold, and who can delete?
- Is there evidence of deletion jobs, expiration enforcement, and exceptions?
- Does deletion design remain feasible with immutable storage, requiring upfront retention/hold design?

**Never retain logs indefinitely "just in case."** Over-retention amplifies breach impact if logs leak and conflicts with applicable purpose- and storage-limitation principles.

## 11. From Logs to Detection and Incident Response

A sound logging policy does not stop at collection. For critical risk scenarios, specify **which signals trigger alerts and who is accountable for action**.

~~~mermaid
flowchart TD
    A["Risk scenario / Security requirement"] --> B["Security event contract"]
    B --> C["Source emission + protected pipeline"]
    C --> D["Normalization, storage, correlation"]
    D --> E{"Detection / alert condition?"}
    E -- "Yes" --> F["Triaging by on-call"]
    F --> G["Incident response / investigation"]
    G --> H["Findings + remediation + retest"]
    E -- "No" --> I["Retain for monitoring / audit"]
    H --> J["Update detection and assurance evidence"]
    J --> A
    I --> J
~~~

### What Must a Detection Use Case Document?

Suppose the goal is detecting cross-tenant invoice access:

- **Scenario and risk level:** tenant A user attempts to read tenant B resources.
- **Event source:** authorization check result inside Invoice Service, not solely the API Gateway.
- **Condition:** `AUTHZ_DENIED` events with `reason_code` `TENANT_SCOPE_MISMATCH`; thresholds/rates per actor and tenant tuned to curb false positives.
- **Correlation:** actor ID, resource ID, request ID, timestamp, release, and source service.
- **Responders:** security/on-call rotation, escalation path, impact verification steps, log data protection.
- **Evidence:** event-generation tests, alert-rule tests, notification records, response tickets, investigation outputs, and retests.

Not every `DENIED` event signals an attack—it may be a mistyped link, a permissions bug, or testing; detection rules require **context** and iterative tuning from false positives/negatives.

### Testing the Silent-Failure Case

Zero alerts might mean zero attacks—or an agent crashed, a parser broke, event fields changed, or dashboards stopped receiving data. Therefore, establish **dedicated alerts for logging pipeline health** and test end-to-end delivery from source to responder.

## 12. Enforcement Guidance for Java/Spring Boot

Java applications can emit structured security logs via SLF4J or dedicated audit mechanisms. The example below illustrates a **security event at an authorization denial**, showing business and security fields rather than merely logging an exception:

~~~java
// SLF4J 2.x illustration; IDs must originate from a verified context.
void recordInvoiceAccessDenied(
        String actorId,
        String tenantId,
        String invoiceId,
        String requestId) {

    securityLogger.atWarn()
        .addKeyValue("event_type", "AUTHZ_DENIED")
        .addKeyValue("schema_version", "1")
        .addKeyValue("action", "READ_INVOICE")
        .addKeyValue("actor_id", actorId)
        .addKeyValue("tenant_id", tenantId)
        .addKeyValue("resource_type", "INVOICE")
        .addKeyValue("resource_id", invoiceId)
        .addKeyValue("request_id", requestId)
        .addKeyValue("outcome", "DENIED")
        .addKeyValue("reason_code", "TENANT_SCOPE_MISMATCH")
        .log("Security authorization decision");
}
~~~

**Technical note:** This fluent API requires SLF4J 2.x and matching backend/encoder configuration; key-value pairs produce **proper structured JSON logs** only when encoders and pipelines are configured accordingly. The snippet omits full authentication, authorization, `SecurityContext` setup, and shipping mechanics.

Never take **actorId/tenantId** from client-controlled headers and log them as verified identity. Extract them from a verified principal/context. Resource IDs that might carry sensitive details also require policy review; never log request bodies, tokens, or full invoices.

### Defining Event Emission Points to Avoid False Conclusions

For operations like creating or exporting invoices, distinguish at least three stages:

1. **REQUESTED / ACCEPTED:** valid request received or background job created.
2. **COMPLETED / FAILED:** transaction or job ultimately committed or failed.
3. **SECURITY_DECISION:** authorization allow or deny at the decision point.

Logging `"SUCCESS"` **before** transaction commit when the transaction later rolls back corrupts the audit trail. Designs must specify emission points, transaction coupling, and failure durability. Where suitable, a **transactional outbox** links business state and emitted events; still verify retries, duplicate delivery, latency, and behavior when log ingestion fails.

### Rules for Exceptions and Debug Logging

Never enable global debug logging in production just for quick troubleshooting if it leaks tokens, headers, or payloads. Maintain a process for **time-bounded, approved, narrowly scoped, monitored, and reverted log-level elevation**, verifying what gets written. Send exception messages and stack traces only to properly restricted channels—never return them verbatim in user API responses.

## 13. Sample Organization-Wide Logging Policy Text

Policies should use **verifiable requirements** rather than product lists. The condensed draft below is for practice only; concrete retention periods, units, and roles are determined by each organization:

> **Scope:** all systems processing data or conducting operations within organizational security governance scope, including third-party services where event access rights or obligations apply.
>
> **Event requirements:** systems must record authentication, privilege changes, privileged usage, sensitive operations, and risk-mapped events per the event catalog. All coverage exceptions require formal documentation and authorized approval.
>
> **Accuracy:** events must include timestamp, source, trusted subject identifier when available, action, scope, outcome, and correlation ID suited to purpose.
>
> **Data protection:** exclude passwords, secret keys, tokens, and unnecessary sensitive payloads from logs. Restrict log viewing and export access by job need and audit log access.
>
> **Evidence protection:** transport and storage must protect against unauthorized reading, editing, and deletion; collection failures, dropped logs, and logging policy changes must be monitored.
>
> **Retention and deletion:** apply approved retention schedules by log class, obligations, and purpose, covering copies and authorized holds.
>
> **Verification:** owners must furnish evidence of coverage, configuration, effectiveness, pipeline monitoring, authorized access, and finding retests.
>
> **Exceptions and changes:** modifications affecting security events, retention, or access permissions must be assessed, approved, logged, and re-verified; exceptions must carry expiration dates and accountable owners.

To become an enforceable document, add **policy ID, approver, effective date, version, event catalog definition, retention table, procedures, and concrete authorities**, plus a review schedule.

## 14. Assigning Roles and Responsibilities

| Role | Typical Responsibilities |
| --- | --- |
| **Policy owner / security governance** | Draft, submit for approval, maintain policy/standards, coordinate compliance checks, and track exceptions. |
| **Data owner / business owner** | Identify high-consequence business events, sensitive data, allowed scope, and investigative needs. |
| **Service / control owner** | Ensure services emit mandatory events, supply evidence, and fix coverage gaps. |
| **Developer / service operator** | Implement schemas, emit events at accurate checkpoints, test, and monitor service logging. |
| **Logging platform / SIEM owner** | Secure pipelines, govern ingestion, retention, access controls, health monitoring, and searchability. |
| **SOC / incident response** | Design/operate detection use cases, triage alerts, investigate, and preserve incident evidence. |
| **Legal / privacy / compliance** | Advise on obligations, retention limits, purpose restrictions, access rights, and notifications where applicable. |
| **Risk owner** | Decide risk treatment or accept residual risk within delegated authority. |
| **Security assurance / auditor** | Assess design, coverage, operating effectiveness, and evidence; record findings. |

**Logging control owners cannot unilaterally accept the risk of missing logs.** If a critical API cannot emit events, the control owner coordinates remediation and discloses scope facts; the risk owner or delegated authority decides per policy, subject to non-waivable obligations.

### Illustrative RACI for Sensitive Data Access Logging

| Activity | Service Owner | Platform / SIEM | Security Governance | Assessor | Risk Owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Finalize API event contract per approved requirements | **A/R** | C | C | C | I |
| Emit security events at accurate application checkpoints | **A/R** | C | I | I | I |
| Ingest, protect, and maintain log infrastructure | C | **A/R** | C | I | I |
| Issue organization-wide logging policy | C | C | **A/R** | C | I |
| Independently verify coverage, integrity, and retrieval | C | C | I | **A/R** | I |
| Accept residual-risk exceptions within authority | C | C | C | C | **A/R** |

Adapt RACI matrices to real governance structures. Split activities where multi-tier approvals exist; avoid assigning multiple `A`s to a single decision without clear ultimate accountability.

## 15. Proving the Logging Policy Is Enforced

Policy must translate into testable **assurance claims**. Example using **Claim – Argument – Evidence (CAE)**:

**Claim:** "Invoice export actions in Invoice Service release 2.8 are logged with actor, tenant, job ID, outcome, and timestamp, delivered to protected log storage, and retrievable for investigation under applicable retention."

**Argument:** "The service emits security events at decision and completion checkpoints, collectors are managed, pipeline health is monitored, and storage enforces read/write/delete separation and retention."

**Evidence:** export-flow inventory, event schemas, integration tests, sanitized log samples, production forwarding/access configs, collector-failure test results, ingestion-lag reports, access reviews, retention tests, and open findings.

### Assurance Matrix for Logging Policy

| Sub-Claim | Evidence to Gather | Insufficient Result Example |
| --- | --- | --- |
| Every in-scope sensitive export path emits an audit event. | Endpoint/job inventory; test success, denial, error; reconcile events at source and destination. | One dashboard screenshot showing a few export events. |
| Security events carry accurate identity and correlation. | Trace samples across gateway → service → worker; test spoofed headers and missing request IDs. | A record containing only a client-submitted username. |
| Logs do not disclose secrets per standard. | Synthetic canary token/data tests inspecting pipeline and exports; logging code review. | Checking only one redaction regex on a single endpoint. |
| Unauthorized users cannot read/delete logs. | Permission matrix, negative read/delete/retention-edit tests, SIEM access audits. | Verbal assurance that "only admins have access." |
| Collector failures are detected and handled. | Drills for agent disconnect, queue full, parser failure; alert and incident timelines. | Agent showing `Running` during one point-in-time check. |
| Retention and disposal comply with policy. | Configs, authorized expiration/purge tests, archive/backup checks, hold records. | Day count on one dashboard ignoring copies. |
| Policy/schema changes are governed. | Version control, approved changes, rule regression tests, per-release evidence. | Merged pull request not yet deployed or SIEM parser un-updated. |

### Good Evidence Needs Metadata

- Verified **Claim/Control ID**, service scope, and data flows.
- Release version, configs, rules, schemas, and test timestamp.
- Executor, tools, environment, test cases, and actual results.
- Protected original artifacts, retrieval method, and sections redacted for secrecy.
- Findings, exceptions, test limitations, and remediation owners.

To verify operating effectiveness, running a single event test in staging is usually **insufficient** to prove production logs ship and persist properly across the assessed window. Combine pre-release tests with production observations/configs and periodic or event-driven checks.

## 16. Logging Policy Test Plan

Before concluding logging meets requirements, design a risk-based test suite:

| ID | Test Scenario | Expectations and Traces to Reconcile |
| --- | --- | --- |
| **LOG-01** | Successful and failed logins. | Event type, outcome, separated principal/claimed identity, accurate timestamp and source; no passwords/tokens. |
| **LOG-02** | Tenant A user requests Tenant B invoice. | `AUTHZ_DENIED` with scope, actor, reason code; no invoice content leaked. |
| **LOG-03** | Authorized user initiates export job; worker completes. | Both accepted and completed events linked via job/request ID. |
| **LOG-04** | Export fails or transaction rolls back. | Logged outcome reflects actual final state; no false `SUCCESS`. |
| **LOG-05** | Client sends newlines, malformed JSON, and oversized strings in input fields. | Event structure intact, no forged records, no excessive payload exposure. |
| **LOG-06** | Input carries synthetic canary tokens/secrets. | Secrets absent from source, collector, SIEM, traces, and exports in test scope. |
| **LOG-07** | Controlled interruption of agent, broker, or collector. | Measure dropped/delayed events, queuing, alerts, recovery behavior, and deduplication. |
| **LOG-08** | User lacking permission attempts log query/delete/export. | Access denied, log-admin event emitted, permissions verified. |
| **LOG-09** | Parser rule or event schema update. | Detections still match intended events or flag parsing failures; regression tests pass. |
| **LOG-10** | Logs reach retention expiry and active hold cases exist. | Processed per approved retention schedule and holds, evidenced across relevant stores. |

### Choosing Logging Health Metrics

| Metric | Interpretation | Pitfalls to Avoid |
| --- | --- | --- |
| **Source coverage** | Percentage of mandatory sources/flows with monitoring and confirmed event contracts. | Dividing by an incomplete inventory to claim 100%. |
| **Event delivery completeness** | Match between expected emitted events and delivered events via trusted reconciliation. | Using SIEM event count as its own denominator. |
| **Ingestion lag** | Delta between occurrence time and ingestion/processing time. | Ignoring clock skew or late-arriving events. |
| **Drop/error rate** | Count/rate of dropped events, parse errors, failed deliveries, or unexpected blocks. | Watching only pipeline errors while missing silent sources. |
| **Alert detection/response** | Time from event to alert, responder acknowledgment, and action. | Treating alert firing as effective incident response. |
| **Retention/access compliance** | Adherence to retention rules, access permissions, and exceptions. | Checking only primary storage while ignoring exports/backups. |

Internal **thresholds/SLOs** for logging must reflect business criticality and risk. A hypothetical threshold like "95% of events arrive within two minutes" applies only to a specific event class; immediate-audit operations may need tighter guarantees. Never treat illustrative numbers as universal policy.

## 17. Practice Scenario: Cross-Tenant Invoice Export Trail

A SaaS platform lets users request invoice exports and emails download links. Steps:

~~~text
User -> API Gateway -> Invoice Service -> Message Broker
                                         |
                                         v
                                    Export Worker
                                         |
                                         v
                                   Object Storage
                                         |
                                         v
                                    Download Link
~~~

Security objective: **only authorized principals within the right tenant may request or download that tenant's invoice data**. Threat modeling flags risks of wrong-tenant requests, over-privileged workers, and unauthorized sharing of download links.

### Step 1 — Define the Event Contract Along the Flow

| Checkpoint | Suggested Event | Key Attributes |
| --- | --- | --- |
| Request denied authorization. | `AUTHZ_DENIED` | Actor, tenant, object type, request ID, reason code, outcome. |
| Export request accepted. | `INVOICE_EXPORT_REQUESTED` | Actor, tenant, job ID, verified permissions, timestamp. |
| Worker begins job. | `INVOICE_EXPORT_STARTED` | Service principal, tenant/job ID, timestamp, correlation. |
| Worker finishes/fails. | `INVOICE_EXPORT_COMPLETED` / `FAILED` | Job ID, outcome, record count if needed and safe, non-sensitive error code. |
| Principal downloads file. | `INVOICE_EXPORT_DOWNLOADED` / `DENIED` | Principal, tenant, export ID, authorization outcome, timestamp. |

For actors without direct user identity (workers), record the **service principal** alongside job ID and maintain evidence linking back to the originating request. Never assume the original user request identity persists automatically on all internal operations.

### Step 2 — Separate Controls and Evidence

- **Application control:** enforce tenant/object authorization and emit decision events. Evidence: code reviews, cross-tenant tests, sample logs.
- **Pipeline control:** agents/collectors deliver events reliably over protected channels. Evidence: configs, delivery tests, lag/error metrics.
- **Storage control:** sensitive logs are non-public, read/delete separated, retention enforced. Evidence: IAM policies, negative access tests, retention results.
- **Detection control:** alert on repeated `AUTHZ_DENIED` or anomalous bulk downloads with assigned responders. Evidence: rule tests and tickets.
- **Assurance governance:** claim scope approved, findings owned and retested. Evidence: risk/control register, reports, decisions.

### Step 3 — Discovering a Gap

During an exercise, a tenant A user is blocked from downloading tenant B's file, yet **no `AUTHZ_DENIED` event appears from the download API** because object storage rejected the request directly. A dashboard showing 0 unauthorized downloads does not prove good enforcement, because **the denial went unrecorded in the examined source**.

Service and storage teams must establish **where audit events actually originate**, ensuring direct storage/CDN download paths are monitored per policy. Storage access logs can complement app events, provided principal, request/resource, and outcome correlate sufficiently; if storage records only a service principal rather than the end user, record that limitation and design proper correlation.

### Step 4 — Remediating and Re-Verifying

The team adds events at the decision point, integrates storage access logs, and updates correlation. The assessor re-runs authorized, cross-tenant, expired-link, and direct-download cases; reconciles source–destination events; and checks sensitive-field exclusions and role-restricted retrieval.

If audit trail completion cannot finish before release, log an **evidence/risk gap**, interim mitigations, an owner, and an authorized decision. Never automatically lower residual risk merely because the endpoint returned 403 or a fix ticket was assigned.

### Step 5 — Bounded Assurance Conclusion

An appropriate conclusion states: "For this release and tested download paths, cross-tenant access is denied; authorization events and access logs correlate to job/actor with all required fields. The new CDN path has not been independently assessed, so completeness across the full download path is not yet concluded." This explicitly presents **claim, evidence, and limitations**, avoiding "logging 100% secure."

## 18. Handling Exceptions, Changes, and Remediation

Legacy systems may lack common schema support; SaaS vendors may restrict full audit exports; verbose logging might degrade performance. Such cases require a **governed exception process**, never silent omission.

An exception record should document:

1. **Control/requirement ID** and non-compliant event source/flow.
2. Technical/business rationale and **risk scenario arising from missing logs**.
3. Substantiated data, service, user, duration, and consequence scope.
4. Compensating controls—for instance, logging at another trusted checkpoint or evidenced manual reviews.
5. Remediation owner, deadline, closure criteria, and review schedule.
6. Risk owner or authorized approver decision per policy; verify non-waivable obligations.
7. Retest evidence and updated residual-risk assessment after remediation.

Not every substitute control is equivalent: gateway access logs record incoming requests, yet cannot confirm whether a worker transaction committed, object-level authorization passed, or who downloaded the final file. Evaluate each **specific claim** before accepting a compensating control.

### Reviewing Logging Policy on System Changes

Examples: adding an export API, migrating from synchronous HTTP to event queues, introducing a CDN, switching Identity Providers, changing tenant delegation, onboarding cloud/SaaS providers, upgrading logger/parser versions, altering deletion rules, or expanding log-read permissions.

Every change can impact **event coverage, identity provenance, correlation, sensitivity tags, retention, or detection rules**. Update the event catalog, rerun relevant tests, and refresh assurance conclusions; unaffected areas need not repeat every test if non-impact is demonstrated.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Having logs means having complete evidence." | Verify coverage, event quality, provenance, integrity, retrievability, and retention. |
| "Log as much as possible." | Log by purpose, risk events, and minimal data; over-logging leaks secrets and causes overload. |
| "HTTP 200 and access logs equal a business audit trail." | Capture events at decision points and final commit/rollback outcomes. |
| "Buying a SIEM means every source is monitored." | Maintain inventories, reconcile source–destination delivery, parsers, and silent sources. |
| "Encrypting log storage prevents tampering." | Encryption does not replace write/delete privilege separation, immutability, or integrity checks. |
| "Immutable storage proves all events were recorded." | Protects only stored events; verify drops at sources and transport. |
| "No attack logs means no attacks." | Consider blind spots, retention limits, clock skew, and pipeline drops. |
| "Logging a username sufficiently identifies the actor." | Distinguish claimed identity from trusted authenticated principal. |
| "An alert firing means the risk is handled." | Needs an assignee, triage, investigation, remediation, and retest. |
| "Infinite retention serves audits best." | Base retention on need, risk, and obligations; over-retention creates separate risks. |
| "Debug mode is safe if enabled for just a few minutes." | Govern log levels, sensitive data, activation rights, time bounds, and reversion evidence. |
| "Closing the logging ticket means the control passes." | Verify on the target version/environment and retain retest outputs. |

## 20. Logging Policy Self-Assessment Checklist

Before reviews, audits, or new service launches, confirm:

1. **Scope:** Is there an inventory of critical systems, services, business flows, and log stores?
2. **Risk-based events:** Are required security actions mapped to threat scenarios/security requirements?
3. **Schema:** Do events carry ID, timestamps, source, trusted principal, action, resource, outcome, and correlation?
4. **Data protection:** Are no-secrets rules, PII minimization, and log-injection tests enforced?
5. **Delivery:** Are dropped logs, lag, parser errors, silent sources, and full queues monitored?
6. **Integrity and access:** Are read/write/delete permissions, access auditing, and artifact protections commensurate with risk?
7. **Retention:** Are durations, backups/archives, holds, and deletion approved and verified?
8. **Detection:** Do key use cases have rules, response owners, and end-to-end drills?
9. **Evidence:** Do tests and configs match the right version, environment, scope, and failure cases?
10. **Governance:** Are owners, exceptions, findings, and reassessment triggers tracked?

## 21. Applied Exercises

### Exercise A — Logging Full Request Bodies for Troubleshooting

Backend engineers propose logging every production request body to debug any error. Bodies contain access tokens, customer addresses, and order data.

**Guidance:** Do not log full bodies. Clarify diagnostic goals, design field allowlists, event IDs, request IDs, reason codes, and minimal metadata; verify zero secret leakage and sanitize client-controlled inputs. When deep diagnosis is needed, use time-bounded, authorized inspection tools rather than expanding default logs.

### Exercise B — Event Emitted at Source Yet Missing in SIEM

Unit tests confirm the app emits `AUTHZ_DENIED`, yet a misconfigured post-deploy collector keeps events out of central storage. Can we conclude the logging policy passes?

**Guidance:** Not yet. Source tests prove only one link. Verify transport, parsers, storage, searchability, health alerts, and pipeline-outage behavior; fix, retest end-to-end, and only then reassess the centralized logging claim.

### Exercise C — Invoice Export History Lacks End User

SIEM shows `EXPORT_COMPLETED` from a worker with a valid service account, yet lacks a job ID or originating request linking back to the user.

**Guidance:** Worker-only evidence cannot attribute who requested the export. Require request–job–worker correlation, trusted principals, tenant, and final outcome; test retry/duplicate and failed-job paths too.

### Exercise D — Evidence Breaks After Approval

An audit three months ago found logs complete; this week a team changed the parser and dropped `actor_id`. Dashboards still show normal total event counts.

**Guidance:** Prior claims may be invalidated by schema drift; enforce event contract tests, required-field/schema error alerts, release checks, and refreshed evidence. Never rely solely on total event volume to assert traceability.

### Exercise E — Immutable Logs Miss a Four-Hour Disconnect

Log storage enforces 90-day immutability; a collector stops shipping for four hours with no alert. The owner concludes "logs can never be altered, so we're covered."

**Guidance:** Immutability of **stored** records does not prove **completeness or timeliness**. Measure disconnects, heartbeats, drops/lag, buffering, silent-source detection, and investigate the unlogged data gap.

## Conclusion

A **logging policy** turns "we have logs" into an accountable, verifiable system: **recording the right events, trusted identities, and outcomes; providing investigative traceability without leaking secrets; protecting transport, storage, and access; and maintaining retention, detection, and failure handling**. In **SECURITY_SECURITY_ASSURANCE**, logs support detection, response, audits, and proving control effectiveness—but only within the scope whose sources, schemas, coverage, and integrity are verified. A trustworthy logging program pairs clear policies/standards and owners with end-to-end testing, operational evidence, remediation workflows, and re-evaluation after every significant change.
