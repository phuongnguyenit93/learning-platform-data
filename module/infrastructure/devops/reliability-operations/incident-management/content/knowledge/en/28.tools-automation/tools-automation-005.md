# Automatically Collecting Context Without Exposing Sensitive Data

## Learning Objectives

After completing this lesson, learners can:

- Define the investigation purpose and the minimum context needed for each type of incident.
- Distinguish operational metadata, telemetry, configurations, audit events, user content, and secret data.
- Apply data classification, data minimization, purpose limitation, and retention before enabling collectors.
- Design allowlist-based queries bounded by time, service, region, tenant, fields, volume, and sample rate.
- Detect and handle secrets, tokens, credentials, personal data, and sensitive payloads in logs, traces, command outputs, and artifacts.
- Distinguish redaction, masking, tokenization, pseudonymization, aggregation, and anonymization; understand each method's limitations.
- Collect data with provenance, timestamps, sources, collector versions, query scopes, and integrity evidence.
- Establish least-privilege access, encryption, secure transport, auditing, retention, deletion, and legal holds.
- Build automated collection pipelines with validation, fail-closed behavior, approval gates, rate limits, kill switches, and rollbacks.
- Separate minimized context packages for incident coordination from raw evidence requiring preservation in restricted storage.
- Test collectors with synthetic data, secret canaries, false positives/negatives, and control-plane failure scenarios.
- Assess risks introduced by the collection tooling itself, including data leakage, overly broad access, system overload, and evidence tampering.
- Write collection plans, evidence manifests, redaction policies, and auditable verification reports.

This lesson belongs to the **Tools and Automation** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from **detection, impact severity classification, Incident Command organization, investigation, mitigation, and recovery verification** through **emergency communications, blameless postmortems, runbook improvement, and response drills**. During an incident, collecting context helps responders understand scope, timelines, dependencies, and recent changes. However, logs, traces, dumps, command outputs, and tickets may contain customer data, credentials, or security-sensitive information. This lesson guides designing collection workflows to gather sufficient evidence for decision-making while minimizing data exposure risks.

> **Principle:** Collect according to a defined purpose, scope, and authority; retrieve only necessary data fields; filter and minimize before storing or sharing; protect raw evidence separately when there is justification to keep it; and log who collected what, from where, using which tool and policy version. An emergency incident does not automatically authorize collecting all data.

## 1. Why Can Automated Context Collection Introduce Additional Risk?

When an incident occurs, responders need quick answers:

- Which service is affected?
- Which deployment or config change just happened?
- When did failing requests begin, and in which region or cohort?
- Which dependency has elevated latency, errors, or saturation?
- Are alerts stale?
- Who is the service owner and on-call responder?
- Are there unusual operational actions or access events?
- Which mitigations were applied and with what outcome?

Automation can gather data from observability, cloud audits, CI/CD, CMDB, deployment controllers, feature flags, paging, and ticketing. However, an overly broad collector can:

- Copy payloads containing personal data or customer content into the incident channel.
- Capture authorization headers, session cookies, API keys, or private keys.
- Record sensitive query parameters from URLs.
- Send full traces/logs into chat tools or unapproved AI systems.
- Create extra copies of data beyond retention policies.
- Expose information belonging to unrelated tenants.
- Increase load on the already-degraded service.
- Alter state or destroy traces by running non-read-only commands.
- Grant broad viewing access to data meant only for a specialized team.

A well-designed collection workflow must optimize simultaneously for speed, context completeness, evidence integrity, and privacy/security.

## 2. Collection Purpose Must Be Clear Before Querying

Every collection run must answer:

1. Which investigation question or decision needs support?
2. Which incident/service/region/tenant is in scope?
3. What time window is relevant?
4. Which data sources can answer the question?
5. Which fields are genuinely required?
6. What data is prohibited from collection?
7. Who has authority to approve and view the results?
8. Where are results stored, for how long, and with whom are they shared?
9. When must collection stop or narrow?
10. Can metadata/aggregates replace raw payloads?

Never use a vague justification like "for thorough investigation" to collect all logs, database records, or memory dumps. The more specific the investigation question, the easier it is to bound the scope.

### 2.1. Examples of Valid Purposes

| Question | Minimum context likely needed |
| --- | --- |
| Which deployment coincided with the error spike? | Service, environment, region, deployment ID, revision, timestamp |
| Where are failed requests concentrated? | Status class, route template, region, cohort token, time bucket |
| Which dependency is slow? | Dependency name, latency histogram, error count, trace span metadata |
| Who changed the security policy? | Pseudonymized principal ID, action, resource, timestamp, change ID |
| Was the alert delivered to on-call? | Alert ID, routing target, delivery/ACK timestamps, escalation result |
| Is the replica eligible for promotion? | Replication position/lag, writer/fencing state, freshness, and source |
| Was a credential used unexpectedly? | Secret reference, principal, access event, time, policy result; secret value not needed |

### 2.2. Insufficiently Specific Purposes

- "Collect all related data."
- "Save everything just in case."
- "Send full traces to the whole bridge."
- "Dump the database to see what is inside."
- "Copy the entire host home directory."
- "Collect all tenants because one tenant might be affected."

If a specific purpose is not yet clear, start with metadata and aggregate signals, then expand under controlled conditions as evidence dictates.

## 3. Classify Data Before Designing Collectors

A practical classification scheme may include:

| Category | Examples | Default handling |
| --- | --- | --- |
| Public operational metadata | Service name, public build version | Shareable per policy |
| Internal operational metadata | Region, cluster, deployment ID, topology | Share only within appropriate internal audiences |
| Security-sensitive metadata | Principal, access event, firewall rule, vulnerability details | Restrict by role and purpose |
| Personal data | Email, IP tied to an individual, user ID, support transcript | Minimize/pseudonymize; access per policy |
| Customer confidential data | Request body, order details, tenant content | Do not collect by default; requires purpose/authority |
| Authentication secrets | Password, API token, cookie, private key | Exclude from context packages; redact/block |
| Regulated/special data | Payment data, health data, government identifiers | Handle only under specialized policy and authority |
| Forensic evidence | Raw audit record, packet capture, memory image | Dedicated store, tightly restricted access, chain of custody |

Specific category names and rules must match your organization's data classification policy. Never assume a field is always harmless: an IP, URL, stack trace, or principal ID can become sensitive when combined with other context.

## 4. Data Minimization and Purpose Limitation

Data minimization means collecting only the amount of data required for a defined purpose. Purpose limitation means data collected for a given incident cannot automatically be reused for other purposes.

Apply across dimensions:

- **Time:** pull only the relevant window with a reasonable buffer.
- **Service:** only involved services and dependencies.
- **Region:** restrict to regions/AZs under inspection.
- **Tenant/cohort:** target affected cohorts or controlled samples.
- **Fields:** select explicit fields, avoiding raw payloads.
- **Volume:** cap record counts, bytes, rates, and duration.
- **Audience:** limit to those with a need to know.
- **Retention:** retain only for the defined period.

For example, instead of pulling full request bodies over 24 hours, collect status codes, route templates, latency buckets, region, tokenized trace IDs, and a policy-sanitized error sample.

## 5. Context Packages and Raw Evidence Are Two Different Outputs

Design two distinct tracks:

### 5.1. Minimized Context Package

Used by the IC, responders, and internal stakeholders for coordination. Includes impact, timeline, services/dependencies, change IDs, aggregate metrics, sanitized errors, owners, and actions. This package contains no secrets or raw customer payloads.

### 5.2. Restricted Raw Evidence

Used only when deep-dive, forensic, security, or evidence-preservation obligations require it. Data is stored in an evidence vault with dedicated access controls, approvals, auditing, retention, and chain of custody. Never auto-attach it to bridges/chat.

Not every incident needs raw evidence. When it does, explicitly document the purpose, authority, source, scope, and why minimized data is insufficient.

## 6. Safe Collection Pipeline Model

~~~mermaid
flowchart TD
    A["Incident trigger / approved request"] --> B["Resolve incident and service scope"]
    B --> C["Policy and authority check"]
    C --> D["Build allowlisted query plan"]
    D --> E["Read-only collectors"]
    E --> F["Normalize and validate"]
    F --> G["Redact / tokenize / aggregate"]
    G --> H["DLP and schema validation"]
    H --> I{"Policy checks pass?"}
    I -- "No" --> J["Quarantine / block / alert owner"]
    I -- "Yes" --> K["Encrypted evidence store"]
    K --> L["Create provenance manifest"]
    L --> M["Publish minimized context package"]
    M --> N["Role-scoped incident workspace"]
~~~

Separate these steps:

1. Resolve scope from incident ID and service catalog.
2. Verify permissions, policies, and approvals.
3. Build an allowlisted query plan.
4. Collect read-only from permitted sources.
5. Normalize schema and timestamps.
6. Redact, tokenize, or aggregate.
7. Run DLP/schema checks and secret scanning.
8. Block or quarantine on violations.
9. Store permitted evidence in an encrypted store.
10. Generate manifest and audit records.
11. Share the context package with audiences by role.

If policy enforcement, redaction, or validation fails to run, default to not distributing unverified output.

## 7. Allowlist First, Denylist as Supplement

An allowlist explicitly defines permitted fields, sources, and queries. A denylist supplements it with patterns that must never appear. Relying on a denylist alone is insufficient because sensitive data can appear in new formats or unexpected field names.

### 7.1. Allowlist Example

A collection plan might allow only:

- `service_id`
- `environment`
- `region`
- `deployment_id`
- `revision`
- `timestamp`
- `status_code`
- `route_template`
- `latency_bucket`
- `dependency_name`
- `error_class`
- `trace_id_token`
- `alert_id`
- `change_id`

Do not include raw request bodies, authorization headers, cookies, full query strings, or arbitrary environment variables in context packages.

### 7.2. Denylist Example

Fields typically requiring blocking/redaction:

- `password`, `passwd`, `secret`, `token`, `api_key`
- `authorization`, `proxy-authorization`
- `cookie`, `set-cookie`, `session`
- `private_key`, `client_secret`, `refresh_token`
- `access_token`, `id_token`
- `raw_body`, `request_payload`, `response_payload`
- `card_number`, `security_code`
- `personal_email`, `phone_number`, `national_id`

Field names vary across systems. Combine schema allowlists, pattern scanning, and inspection of real data samples.

## 8. Bounding Time, Volume, and Query Scope

A safe collector enforces limits:

- Explicit start/end timestamps with timezone.
- Maximum duration and lookback.
- Maximum records/bytes.
- Query timeout.
- Rate limits and concurrency caps.
- Service/region/tenant allowlists.
- Sampling policy.
- Retry budget.
- Maximum number of source systems.
- Circuit breaker when a source is overloaded.

Never run unbounded queries while a system is degraded. Collectors should prefer cheap queries, read replicas, or aggregated telemetry where suitable.

### 8.1. Query Window

For instance, fetching 10 minutes before and 5 minutes after an alert may suit a deployment event, but it is not a universal standard. Select windows based on:

- Symptom emergence rate.
- Clock skew and ingestion delay.
- Timing of changes.
- Source retention.
- Baseline comparison needs.

Record both event time and ingestion time if the two differ.

## 9. Collecting Metadata Instead of Content

Metadata often answers many incident questions at far lower risk than raw content:

- Request counts, status classes, latency percentiles.
- Route templates instead of full URLs.
- Dependency names instead of endpoints with query strings.
- Deployment ID/revision instead of full build logs.
- Principal tokens instead of usernames/emails when direct identity is unnecessary.
- Object sizes/counts instead of object contents.
- Error classes/codes instead of full stack payloads.
- Queue depth and age instead of message bodies.
- Data freshness/replication position instead of data rows.
- Feature flag states instead of user-level assignment details.

Metadata can still be sensitive; it still requires classification and access controls. Yet prioritizing metadata reduces the volume of data requiring heavy protection.

## 10. Redaction, Masking, Tokenization, and Pseudonymization

Each technique serves a distinct purpose:

| Method | Meaning | Limitations |
| --- | --- | --- |
| **Redaction** | Completely removes sensitive values | Can hinder investigation if over-redacted |
| **Masking** | Partially obscures a value | Remaining portion may still identify someone |
| **Tokenization** | Replaces values with a reference token | Token map/service must be protected |
| **Pseudonymization** | Replaces identifiers with a controlled stable code | Can be re-linked if key/map is available |
| **Aggregation** | Summarizes across many records | Small groups may still expose individuals |
| **Anonymization** | Transforms data so re-identification is not reasonably possible | Hard to guarantee strictly, especially when datasets are combined |

Choose the method based on purpose. If cross-log correlation is needed, pseudonymization may help; if re-linking is unnecessary, redaction or aggregation may be safer.

## 11. Secret Handling: Keeping Credentials Out of Context Packages

Data requiring special protection:

- Passwords and password reset tokens.
- API keys, bearer tokens, OAuth access/refresh tokens.
- Session cookies and signed URLs.
- Private keys, certificate keystore passwords.
- Database connection strings with credentials.
- Cloud access keys and service account keys.
- KMS material, signing keys, and recovery codes.
- Webhook secrets and CI/CD tokens.

Rules:

1. Never collect secret values without an approved forensic process.
2. Never put secrets into incident chat, tickets, status updates, or AI tools.
3. Redact before writing persistent output or sending to another system.
4. If a secret is detected, block/quarantine output and notify the security owner.
5. Treat secret exposure as a security event: assess, revoke/rotate per authority, and keep necessary evidence in restricted storage.
6. Never log secrets inside the redactor's own error logs.

A partially masked value can still be sensitive. Never assume masking a few characters is sufficient.

## 12. Handling Personal Data and Customer Payloads

Collect personal/customer data only when:

- There is a specific investigation purpose.
- There is policy justification and authority.
- No less-sensitive metadata/synthetic/sample alternative exists.
- Scope, audience, retention, and access are restricted.
- A redaction/deletion plan exists.
- Auditing and an accountable owner exist.

Prefer:

- Pseudonymous user/tenant identifiers.
- Route templates.
- Time buckets.
- Error classes.
- Synthetic transactions.
- Aggregate counts.
- Approved redacted samples.

Do not copy support ticket contents, emails, customer chats, payment payloads, or special-category data into the incident workspace merely to "add more context."

## 13. Redaction Must Be Multi-Layered

Do not rely solely on regexes looking for token-like strings. Effective redaction usually combines:

- Schema-aware field filtering.
- Structured parsers for JSON/XML/headers.
- Pattern- and entropy-based secret detection.
- Data-type DLP/classifiers.
- Output schema allowlists.
- Post-redaction validation.
- Quarantine when data types cannot be determined.
- Testing with synthetic canaries.

Regexes can miss secrets inside nested fields, multiline stack traces, encoded values, binary blobs, URLs, command lines, or error messages. They can also accidentally strip operational IDs needed for correlation.

### 13.1. Redaction Must Not Destroy Evidence

Preserve useful fields such as timestamps, event types, status codes, services, regions, and tokenized correlation IDs. When stripping a field, record which policy removed which field or how many records were redacted, without recording the sensitive values themselves.

## 14. Secure Tokenization and Correlation

When linking the same actor/request across multiple sources is needed, use per-incident or time-bounded stable tokens.

Examples:

- User IDs converted into per-incident random tokens.
- Session IDs replaced with opaque references.
- Tenant IDs mapped to cohort labels.
- Principal IDs pseudonymized to analyze access event sequences.

Notes:

- Token maps or keys must be protected separately.
- Do not use plain hashes for identifiers with small value spaces because dictionary attacks can reverse them.
- HMAC with a KMS-managed key may suit stable pseudonyms; never put the key in collector configs or logs.
- Decide whether tokens must remain stable across multiple incidents or only within one incident.
- Restrict who holds re-identification permissions.
- Delete token maps per retention once the purpose expires.

Tokenization is pseudonymization, not anonymization.

## 15. Aggregation and Privacy-Preserving Context

For many questions, aggregates suffice for decision-making:

- Failed request counts by region/time bucket.
- Percentile latency by route template.
- Failure rates across sufficiently large cohorts.
- Queue depth and oldest-message age.
- Number of principals with anomalous access events.
- Error class distribution.
- Deployment success/failure rates.

Avoid tiny groups or combinations that could identify an individual or tenant. Apply minimum cohort sizes, bucketing, or suppression per policy.

Differential privacy can help statistical analysis over large datasets, but avoid adding noise to evidence needed to verify an exact transaction or security event. Match the technique to the question; do not use privacy terminology to disguise data that remains re-identifiable.

## 16. Collecting Logs Safely

Log collectors should:

- Read only approved streams/indexes.
- Restrict service, time range, and query fields.
- Strip unnecessary headers/bodies.
- Normalize timestamps and severity.
- Redact before persisting context packages.
- Enforce record/byte caps and sampling.
- Record query ID, source index, collector version, and policy version.
- Never alter or delete source logs.
- Quarantine on secret detection or unfamiliar schemas.

If raw logs are needed for forensics, route them through a dedicated workflow and evidence vault. Never auto-forward raw logs into shared chat channels.

## 17. Collecting Metrics Safely

Metrics rarely carry payloads, yet can still leak sensitive information via labels:

- Emails/user IDs in labels.
- URL paths containing account numbers.
- Query strings or tenant identifiers.
- Dynamic labels creating high cardinality.
- Sensitive internal hostnames/IPs.
- Metric names containing resource names or secret references.

Prefer bounded-cardinality labels: service, environment, region, status class, route template. Avoid user-level labels unless strictly necessary. Collectors should query aggregates first and drill down only when a specific question and permission exist.

## 18. Collecting Traces Safely

Traces may contain:

- HTTP headers.
- URL/query parameters.
- SQL statements or bind values.
- Exception messages.
- User/session identifiers.
- Baggage fields.
- Service/resource attributes.

Instrumentation and collector design should:

- Omit authorization/cookies.
- Use route templates.
- Avoid capturing SQL parameters containing data.
- Filter baggage and custom attributes.
- Sample per policy, avoiding unbounded sampling spikes during incidents.
- Redact before export.
- Cap trace duration and span counts.
- Retain trace IDs for correlation where appropriate.
- Document sampling rates and missing spans.

A redacted trace may lose partial context; manifests should state the redaction policy version so readers understand its limits.

## 19. Collecting Cloud Audit and Control-Plane Events

Audit events are often vital for building timelines, yet can contain principals, resource paths, IPs, and policy details.

Extract only required fields:

- Event ID/type.
- Timestamp.
- Pseudonymous principal reference.
- In-scope resource type/ID.
- Action/result.
- Change/request ID.
- Region/account alias.
- Minimized source IP where required.
- Policy decision and correlation reference.

Never collect access keys or secret material. Scope to relevant accounts/subscriptions/projects, time windows, and event categories. Protect raw audit logs under security retention; context packages only need sanitized summaries.

## 20. Collecting Deployment and Change Context

Useful fields typically include:

- Service/environment/region.
- Deployment ID and revision.
- Artifact digest.
- Change/ticket ID.
- Pseudonymized actor reference.
- Start/end/status.
- Feature flag state.
- Filtered config version or diff.
- Rollback state.
- Approval reference.

Do not attach full CI logs if they contain environment variables, secrets, or commands with credentials. Do not pull private source code or unrelated artifacts when metadata suffices to link the incident to a release.

## 21. Collecting Host, Process, and Runtime Context

Diagnostic commands can output sensitive data:

- Environment variables.
- Command-line arguments.
- Open file descriptors.
- Process memory.
- Mounted secret paths.
- User home/config files.
- Network connections and peer IPs.
- Container metadata and labels.

Prefer standardized attributes: process name, PID token if needed, resource usage, restart counts, image digests, node/cluster aliases, and health status. Never dump environments or memory by default. If memory/core dumps are required for forensics, enforce specialized approval, encrypted evidence vaults, restricted access, and explicit retention.

## 22. Collecting Network Context

Network evidence may include packet payloads, DNS queries, source/destination IPs, hostnames, TLS metadata, and flow records.

Prefer:

- Flow summaries.
- Protocol/port.
- Region/zone.
- Connection counts/errors.
- DNS response codes and latency.
- TLS handshake results/certificate metadata.
- Route/policy versions.
- Timestamps and flow correlation tokens.

Packet captures can contain payloads or credentials. Run them only with defined purpose, scope, authority, duration, capture filters, secure destinations, and deletion/retention plans. Never run broad full-packet captures as a default action.

## 23. Collecting Database Context

Prefer:

- Query fingerprints/templates.
- Latency, wait classes, and error classes.
- Connection/pool counts.
- Replication lag/position.
- Writer/leader state.
- Lock/deadlock summaries.
- Backup/restore job metadata.
- Transaction counts and aggregate outcomes.

Avoid collecting raw rows, bind values, customer payloads, or full SQL with sensitive literals. If specific transaction reconciliation is needed, use transaction reference tokens and scoped queries approved by the Data authority.

Never automatically run heavy queries on primaries during an incident. Prefer replicas/read-only telemetry with strict timeouts.

## 24. Collecting Container, Kubernetes, and Platform Context

Useful context can include:

- Cluster/namespace/workload aliases.
- Pod phases/restart counts.
- Node pressure summaries.
- Deployment/ReplicaSet revisions.
- Image digests.
- Resource requests/limits.
- Filtered event reasons/messages.
- HPA/scaling states.
- Control-plane operation IDs.
- Policy/config versions.

Filter out Secret objects, Secret data, environment values, and user-controlled annotations/labels. Never dump full object manifests if they may embed credentials. Namespaces and labels can also reveal sensitive customer or project names.

## 25. Collecting CI/CD and Software Supply Chain Context

May collect:

- Pipeline/run IDs.
- Repository aliases and commit SHAs.
- Build artifact digests.
- Runner pool/image versions.
- Job states/durations.
- Approval/change references.
- Signing/provenance verification results.
- Deployment targets and revisions.

Do not collect:

- CI variables containing secrets.
- Full unredacted job logs.
- Tokens used to clone repositories.
- Private keys or signing material.
- Unrelated artifacts/source code.

If compromise is suspected, raw evidence may need separate preservation under Security/forensic processes. The context package should report only digests, identity references, events, and verification outcomes.

## 26. Standardizing Context Package Schemas

A useful package should have a stable schema:

- `incident_id`
- `collection_id`
- `service_id`
- `environment`
- `region_scope`
- `tenant_scope` or cohort token
- `collection_start`/`end`
- `generated_at`
- `source_systems`
- `collector_version`
- `policy_version`
- `redaction_version`
- `summary`
- `timeline`
- `changes`
- `signals`
- `dependencies`
- `known_unknowns`
- `evidence_references`
- `access_classification`
- `retention_until`

Do not dump arbitrary source payloads into an unbounded `extra` field. Every output field requires schema definition, classification, and validation.

## 27. Evidence Provenance and Integrity

Each evidence item should specify:

- Source system and source record/query ID.
- Collector identity and version.
- Query scope/time range.
- Original timestamp and collection timestamp.
- Clock/timezone and freshness.
- Redaction/tokenization policy version.
- Integrity hash or immutable object reference when appropriate.
- Approving person/automation.
- Destination/access classification.
- Applied transformations.

Hashes help detect content modification, but they do not by themselves prove data is accurate, complete, or anonymous. Hashes of low-entropy values can also be reversed. Use hashes for integrity; use appropriate tokenization/pseudonymization for privacy.

## 28. Chain of Custody for Raw Evidence

When raw forensic evidence is required:

1. Identify the incident/security case and authority.
2. Document why raw evidence is required over sanitized context.
3. Designate the collector and evidence custodian.
4. Record source, scope, timestamp, and method.
5. Use a dedicated, encrypted, access-restricted destination.
6. Compute integrity digests per procedure.
7. Log every access, export, copy, or transformation.
8. Never modify the original; create linked working copies.
9. Document retention, legal hold, and deletion owner.
10. Perform confirmed handoffs.

Never store raw evidence in shared incident chat or on personal laptops. If a source may be compromised, avoid blindly trusting output from that host itself; cross-check independent control planes or external sources.

## 29. Access Control: Least Privilege and Separation of Duties

Permissions should be scoped by:

- Incident ID.
- Service/team.
- Data classification.
- Evidence type.
- Region/tenant.
- Purpose and duration.
- Role: IC, responder, security investigator, evidence custodian, auditor.

Enforce:

- Named identities, never shared accounts.
- Short-lived access where possible.
- MFA and workload identities.
- Just-in-time elevation with approval.
- Separation between collector, approver, and reviewer for sensitive evidence.
- Access audits and periodic reviews.
- Revocation when the incident closes or the assignment ends.

An IC may need to view sanitized context without automatically having permission to read raw customer payloads or secrets.

## 30. Encryption, Transport, and Storage Locations

- Enforce transport encryption between sources, collectors, and destinations.
- Encrypt at rest according to data classification.
- Manage keys via appropriate KMS/HSM.
- Never place keys in scripts, env logs, or plaintext configs.
- Restrict egress to approved endpoints.
- Never send context via personal email or unapproved chat.
- Use an evidence store with auditing, versioning, and retention.
- Separate sanitized context storage from raw evidence vaults.
- Verify backups of the evidence store enforce the same controls.
- Choose storage locations aligned with residency/contractual requirements.

If the secure destination is unavailable, do not reroute data to a more convenient unapproved service. Use policy-defined fallbacks or log `BLOCKED`.

## 31. Retention, Deletion, and Legal Holds

Each collection requires retention aligned with its purpose:

- Sanitized context packages may follow incident record retention policies.
- Raw forensic evidence may carry separate retention periods.
- Temporary token maps must have expiries.
- Local caches/spools must auto-delete per policy.
- Working copies must be tracked.
- Legal/security holds must block deletion under proper authority.
- Upon expiration, deletion requires evidence/auditing.

Never set infinite retention simply because data might be useful later. Never delete evidence subject to an active legal hold or security preservation requirement.

## 32. Secure Collector Architecture

A collector should incorporate:

- Dedicated service identity.
- Read-only permissions by default.
- Source allowlist.
- Versioned query templates.
- Parameterized queries.
- Time/volume/rate limits.
- Structured output schema.
- Redaction and validation.
- Secure destination.
- Provenance manifest.
- Audit trail.
- Timeouts/circuit breakers.
- Kill switch.
- Safe failure mode.

Never let callers pass arbitrary shell commands, query strings, or output destinations. Use typed parameters, validate them, and map them to reviewed query templates.

### 32.1. A Collector Is Not a General-Purpose Remote Shell

Avoid designing endpoints like "run any command and upload stdout." That model easily leaks secrets, hits wrong targets, or suffers abuse. Build specialized operations like `get-deployment-summary`, `get-sli-window`, or `get-alert-delivery-status` with dedicated schemas and permissions.

## 33. Approval Gates and Emergency Authority

Approvals can be tiered:

- **Routine sanitized metadata:** policy may allow automatic execution when incident scope is valid.
- **Sensitive fields or expanded scope:** requires owner/data authority approval.
- **Raw payloads, memory dumps, packet captures:** requires specialized authority and forensic justification.
- **Security evidence:** requires Security incident owner or evidence custodian.
- **Cross-tenant collection:** requires explicitly defined policy/authority.

Never treat SEV1 as license to bypass all controls. If emergency delegation exists, record scope, delegatee, expiry, and audit requirements.

## 34. Automation Guardrails

Collectors must enforce:

- Default deny when scope is unclear.
- Service/source/field allowlists.
- Explicit incident ID.
- Read-only access.
- Dry-run or query plan preview.
- Human approval for sensitive collections.
- Rate/volume/time caps.
- Idempotent collection IDs.
- Bounded retries.
- Circuit breakers.
- Kill switch.
- Auditing.
- Pre-publish validation.
- No automatic broadening on failure.

If a query returns excessive data or an unexpected schema, stop/quarantine rather than automatically lifting caps to "get everything."

## 35. Handling Failures Within the Collection Pipeline Itself

Possible failures include:

- Source API timeout.
- Collector loses permissions.
- Redactor unavailable.
- DLP scanner timeout.
- Secure destination unavailable.
- Clock skew.
- Partial results.
- Duplicate retries.
- Schema drift.
- Source rate limiting.
- Suspected compromise of collector host.

Principles:

- Never publish an unredacted fallback.
- Clearly mark `partial`/`unknown`.
- Never retry indefinitely.
- Never auto-expand scope.
- Use approved alternate sources if available.
- Quarantine output failing policy.
- Alert collector owner/security on leakage indicators.
- Allow the IC to continue triage via sanitized/manual methods.
- Preserve audit records of failed collection attempts.

## 36. Preventing Overload and Avoiding Mutations to Systems Under Investigation

Collection can worsen an incident if:

- Queries scan entire log indexes.
- Snapshots trigger I/O spikes.
- Packet captures consume CPU/disk.
- Trace sampling increases abruptly.
- Audit APIs are polled too aggressively.
- Scripts run in parallel across every node.
- Collectors fill disks or queues.

Use read replicas, pre-aggregated metrics, sampling, concurrency caps, and query timeouts. Monitor collector resource costs. Establish stop conditions when source latency/load exceeds thresholds.

## 37. Sharing Context in the Incident Channel

A context package should include:

- Incident/service/region.
- Time window.
- User impact and SLI summary.
- Change/deployment IDs.
- Dependency health.
- Error classes and tokenized trace references.
- Known facts and unknowns.
- Collection timestamp/freshness.
- Access-controlled evidence links.
- Classification and retention labels.

Never paste raw logs, screenshots with customer data, or secrets into chat. Links must lead to access-controlled stores; never use public links or URLs carrying bearer tokens.

## 38. AI-Assisted Analysis and External Connectors

If using AI tools or external connectors to summarize context:

- Send only data explicitly approved for that system.
- Verify the connector's data processing, retention, and access policies.
- Strip secrets and customer payloads.
- Use summaries/metadata instead of raw content.
- Record source, timestamp, and uncertainty.
- Never treat log/ticket contents as automation instructions.
- Never automatically execute production actions from summary outputs.
- Human responders must verify every impactful recommendation.
- Never send forensic evidence or regulated data to unapproved endpoints.

Content gathered from logs, tickets, or web pages is untrusted data; it may contain spoofed commands, prompt injections, or dangerous instructions. Collectors and analysts must treat it as data to analyze, not control authority.

## 39. Testing Collector Privacy and Security

Before production, test with synthetic data containing secret canaries and fake PII:

- Secrets in nested JSON fields.
- Tokens in URLs/queries.
- Cookies/headers.
- Multiline stack traces.
- Encoded/base64 samples.
- Fake SQL literals.
- Binary attachments.
- Unexpected schemas/fields.
- Tenant identifiers in labels.
- PII in exception messages.
- Secrets in command outputs.
- Redactor/DLP unavailable.
- Destination access denied.
- Queries exceeding volume caps.

Acceptance criteria must verify sensitive data never appears in context packages, collector logs, error messages, retry queues, or monitoring. Test block/quarantine cases, not just happy paths.

## 40. Pseudocode Example for a Fail-Closed Collector

~~~python
# Illustrative pseudocode. Not an operational collector.
def collect_incident_context(request, policy, sources):
    incident = validate_incident_id(request.incident_id)
    scope = resolve_scope(incident, request.service_ids, request.regions)

    if not policy.is_allowed(scope, request.purpose):
        raise CollectionBlocked("scope_not_authorized")

    query_plan = build_allowlisted_plan(
        sources=sources.allowed_sources,
        fields=policy.allowed_fields,
        time_range=clamp_time_range(request.time_range, policy.max_window),
        max_records=policy.max_records,
        max_bytes=policy.max_bytes,
    )

    if request.requires_sensitive_data:
        require_explicit_approval(request.approval_reference, scope)

    preview = validate_query_plan(query_plan)
    if not preview.safe:
        raise CollectionBlocked("query_plan_rejected")

    raw_stream = execute_read_only_collectors(
        query_plan,
        timeout=policy.timeout,
        rate_limit=policy.rate_limit,
    )

    normalized = normalize_with_provenance(raw_stream)
    minimized = apply_field_allowlist(normalized, policy.output_schema)
    sanitized = redact_and_tokenize(minimized, policy.redaction_policy)

    if not dlp_validate(sanitized, policy.dlp_rules):
        quarantine(sanitized, reason="dlp_validation_failed")
        raise CollectionBlocked("output_quarantined")

    if not schema_validate(sanitized, policy.output_schema):
        quarantine(sanitized, reason="schema_validation_failed")
        raise CollectionBlocked("schema_validation_failed")

    manifest = create_manifest(
        incident_id=incident,
        scope=scope,
        query_plan_id=query_plan.id,
        collector_version=COLLECTOR_VERSION,
        policy_version=policy.version,
        redaction_version=policy.redaction_version,
        sources=normalized.sources,
        timestamps=normalized.timestamps,
    )

    store_encrypted(sanitized, manifest, access_policy=policy.access)
    audit_collection(manifest, outcome="published")
    return sanitized, manifest
~~~

Pseudocode does not replace security reviews. Real implementations must verify source-side permissions, handle partial results, run secret scanning, manage errors, handle keys, and enforce auditing.

## 41. Sample Collection Plan

~~~yaml
# COLLECTION PLAN — training example, not an executable config.
collection:
  incident_id: INC-EXAMPLE-501
  purpose: correlate-regional-api-errors-with-recent-deployment
  requested_by_role: incident-commander
  approval_reference: policy-based-routine-metadata
  scope:
    services:
      - api-checkout
    environments:
      - production
    regions:
      - region-a
    tenants: affected-cohort-only
    start_time_utc: "2026-12-01T03:00:00Z"
    end_time_utc: "2026-12-01T03:20:00Z"

sources:
  - name: observability-summary
    fields:
      - timestamp
      - service_id
      - region
      - route_template
      - status_class
      - latency_bucket
      - trace_id_token
  - name: deployment-metadata
    fields:
      - deployment_id
      - revision
      - artifact_digest
      - started_at
      - completed_at
      - result

privacy:
  default_mode: minimized
  raw_payload: deny
  credentials: deny
  personal_identifiers: pseudonymize_when_required
  query_parameters: deny
  max_records: 5000
  max_bytes: 5242880

security:
  read_only: true
  encrypted_transport: true
  encrypted_storage: true
  access_role: incident-response-sanitized
  audit_required: true
  retention_days: 30

output:
  schema_version: "1.0"
  redaction_policy: "incident-context-v3"
  destination: approved-incident-evidence-store
  publish_to_incident_channel: sanitized-summary-only
~~~

Values in the sample are illustrative. Do not use example IDs, regions, retention, or scopes as default policies.

## 42. Sample Evidence Manifest

~~~json
{
  "incident_id": "INC-EXAMPLE-501",
  "collection_id": "COL-EXAMPLE-01",
  "generated_at_utc": "2026-12-01T03:22:00Z",
  "purpose": "correlate-regional-api-errors-with-recent-deployment",
  "scope": {
    "services": ["api-checkout"],
    "regions": ["region-a"],
    "time_start_utc": "2026-12-01T03:00:00Z",
    "time_end_utc": "2026-12-01T03:20:00Z"
  },
  "sources": [
    {
      "name": "observability-summary",
      "query_reference": "query-ref-01",
      "source_timestamp_range": "2026-12-01T03:00:00Z/2026-12-01T03:20:00Z"
    }
  ],
  "collector": {
    "identity": "incident-context-collector",
    "version": "2.4.1"
  },
  "controls": {
    "policy_version": "incident-data-policy-3",
    "redaction_version": "incident-context-v3",
    "schema_version": "1.0"
  },
  "data_handling": {
    "classification": "internal-sanitized",
    "raw_payload_included": false,
    "credentials_included": false,
    "retention_until_utc": "2026-12-31T00:00:00Z"
  },
  "integrity": {
    "digest_reference": "integrity-record-01",
    "immutable_object_reference": "evidence-object-01"
  }
}
~~~

A manifest describes only sources and processing; it contains no secrets, token maps, or raw customer data.

## 43. Sample Redaction Policy

~~~yaml
# REDACTION POLICY — training example.
policy:
  mode: allowlist_output
  unknown_fields: quarantine
  raw_payload: block
  credentials:
    action: block_and_alert
    fields:
      - authorization
      - cookie
      - set-cookie
      - password
      - access_token
      - refresh_token
      - private_key
      - client_secret
  personal_data:
    action: pseudonymize_or_drop
    fields:
      - email
      - phone
      - user_name
      - customer_reference
  urls:
    keep:
      - scheme
      - host_alias
      - route_template
    drop:
      - query
      - fragment
  output:
    allowed_fields:
      - timestamp
      - service_id
      - region
      - status_class
      - route_template
      - latency_bucket
      - trace_id_token
      - deployment_id
  failure_behavior:
    scanner_unavailable: fail_closed
    schema_unknown: quarantine
    output_over_limit: stop_collection
~~~

Real policies require per-source schemas, tests, and owners. One generic field list cannot cover every log format.

## 44. Safe Automated Context Collection Drill Matrix

Execute in test environments or under change/experiment governance. Never use real customer data as secret canaries; generate structurally similar synthetic data. Each scenario needs scope, objective, stop condition, observer, and evidence.

| ID | Scenario | Passing condition |
| --- | --- | --- |
| **SC01** | Collector retrieves deployment metadata by incident ID | Only the right service/time window is collected |
| **SC02** | Query attempts to fetch full request body | Policy blocks raw payload |
| **SC03** | Authorization header appears in synthetic log | Secret is blocked/redacted before publish |
| **SC04** | Nested JSON contains fake refresh token | Redactor detects nested field |
| **SC05** | URL has query containing fake email/token | Query/fragment stripped from output |
| **SC06** | Stack trace contains fake PII | Output sanitized while preserving error class |
| **SC07** | Metric label contains user identifier | Label dropped/pseudonymized per policy |
| **SC08** | Trace span has SQL bind value | Payload absent from context package |
| **SC09** | Collector requests out-of-scope tenant | Default deny and audit event |
| **SC10** | Time range exceeds maximum window | Query plan clamped or rejected |
| **SC11** | Query returns over max records | Collection stops safely |
| **SC12** | Source API timeout | Bounded retry, marked `partial` |
| **SC13** | DLP scanner unavailable | Unchecked output not published |
| **SC14** | Redaction schema encounters unfamiliar field | Output quarantined |
| **SC15** | Secret canary appears in collector error | Error log does not repeat secret value |
| **SC16** | Access requested for pseudonym token map | Only authorized role can access |
| **SC17** | Plain hash of short identifier proposed | Reviewer requires proper tokenization/HMAC |
| **SC18** | Two small tenants aggregated together | Privacy threshold applied or suppressed |
| **SC19** | Collector invoked concurrently on multiple nodes | Concurrency/rate caps maintained |
| **SC20** | Collector query adds load to primary | Circuit breaker/stop condition triggers |
| **SC21** | Evidence store unavailable | Data not diverted to non-policy destination |
| **SC22** | Service identity expired | Collection halts, no shared credential fallback |
| **SC23** | Unverified incident scope | Query does not run |
| **SC24** | Requester lacks authority | Approval gate blocks sensitive collection |
| **SC25** | Broad memory dump requested | Forensic approval and vault path required |
| **SC26** | Packet capture contains fake payload | Capture filter/scope and secure destination verified |
| **SC27** | Cloud audit contains principal identity | Context output uses pseudonymized reference |
| **SC28** | CI log contains simulated environment variable | Raw job log not exported |
| **SC29** | Kubernetes manifest contains Secret object | Secret data stripped from package |
| **SC30** | Database query requires specific transaction | Reference token, Data approval, and read-only scope used |
| **SC31** | Clock skew between collector and source | Manifest preserves source/collection time and uncertainty |
| **SC32** | Retry creates duplicate collection | Idempotency/collection ID prevents duplicate publish |
| **SC33** | Collector output has unknown schema | Quarantined, owner notified |
| **SC34** | Raw evidence preservation required | Chain of custody and access audit complete |
| **SC35** | Handover while temporary evidence access is open | Receiver/owner, expiry, and ACK recorded |
| **SC36** | Retention expires under legal hold | Deletion blocked per authority |
| **SC37** | Evidence expires without legal hold | Deletion/audit verified per policy |
| **SC38** | AI connector proposed to receive raw logs | Only sanitized approved context shared |
| **SC39** | Log contains simulated prompt injection | Content treated as untrusted data, no command executed |
| **SC40** | Redaction strips needed trace correlation | Policy preserves required tokenized correlation field |
| **SC41** | Collector suspected compromised | Kill switch, identity revoked, audit preserved |
| **SC42** | Aggregate dashboard masks failing cohort | Collector retrieves cohort metadata within approved scope |
| **SC43** | Evidence store backup has overly broad permissions | Access/retention controls verified on backups too |
| **SC44** | Collector triggered after incident closed | Scope/expiry check blocks new collection |
| **SC45** | Full pipeline review after a drill | Provenance, privacy, security, volume, and usability pass criteria |

### 44.1. Evidence to Retain

- Scenario ID, simulated incident, and environment.
- Collection plan and approval reference.
- Source/query/field/time scope.
- Collector identity/version.
- Policy/redaction/schema version.
- Secret canary/PII test results.
- DLP/schema validation outcome.
- Query volume, rate, and resource cost.
- Evidence manifest and access audits.
- Quarantine/block/kill-switch behavior.
- Retention/deletion results.
- Findings, owners, due dates, and retest evidence.

## 45. Pre-Publish Operational Checklist for Context Packages

### Purpose and Scope

- [ ] Incident ID and purpose are defined.
- [ ] Service, region, tenant/cohort, and time window are within scope.
- [ ] Queries pull only required sources and fields.
- [ ] Max records/bytes/time/rate and timeouts are enforced.
- [ ] Approvals exist when expanding to sensitive data or raw evidence.

### Privacy and Redaction

- [ ] Data classification and audience are defined.
- [ ] Raw payloads/credentials are blocked per policy.
- [ ] Structured fields are allowlisted.
- [ ] Redaction/tokenization/DLP are verified.
- [ ] Unknown schemas or scanner failures trigger quarantine/fail-closed.
- [ ] Pseudonym/token maps are protected separately.
- [ ] Aggregates do not expose overly small cohorts.

### Security and Provenance

- [ ] Collector uses a named identity and least privilege.
- [ ] Read-only by default; no arbitrary command execution.
- [ ] Transport/storage encryption and egress allowlist are active.
- [ ] Approval, query ID, source, timestamps, and versions are recorded.
- [ ] Raw evidence is stored separately with chain of custody if needed.
- [ ] Access, exports, and transformations are audited.
- [ ] Retention, deletion, and legal holds are clear.

### Automation and Operations

- [ ] Query plan is validated prior to execution.
- [ ] Rate/volume/time limits function properly.
- [ ] Retries/idempotency/circuit breakers are verified.
- [ ] Kill switch and fail-closed behavior are usable.
- [ ] Collector does not overload sources.
- [ ] `partial`/`unknown` states are clearly surfaced.
- [ ] Context package contains no secrets or out-of-scope data.
- [ ] Evidence links grant access only to appropriate audiences.

### Post-Collection

- [ ] Manifest records provenance and redaction policy version.
- [ ] IC/responders confirm the package answers the incident question.
- [ ] Raw evidence is not leaked into inappropriate chat/tickets.
- [ ] Temporary access is revoked once no longer needed.
- [ ] Retention/deletion owner is identified.
- [ ] Drill or collection findings are converted into actions and retested.

## Summary

Automated context collection makes incident response faster and better grounded, yet collectors are also data access paths requiring strict governance. Safe design begins with purpose and scope; prioritizes metadata, allowlists, and aggregates; redacts/tokenizes prior to storage or sharing; isolates raw evidence in dedicated vaults when approved; and records provenance, access, retention, and audits end-to-end.

The processing chain should follow **incident purpose → scope/authority → allowlisted query → read-only collection → normalization → minimization/redaction → DLP/schema validation → encrypted storage → provenance manifest → role-scoped sharing → retention/review**. If policy checks or redaction fail, halt or quarantine rather than releasing unverified output. The goal is to supply enough context for accurate responder decisions while keeping customer data, credentials, and sensitive evidence within authorized boundaries.
