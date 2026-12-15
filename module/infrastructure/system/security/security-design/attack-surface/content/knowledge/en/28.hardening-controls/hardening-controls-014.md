# Audit Logging

## Lesson Objectives

After this lesson, you can design audit logging to record critical actions across identity, data, configuration, and infrastructure; distinguish audit events from application logs, debug logs, and metrics; specify actor, action, target, outcome, and context fields; protect evidence integrity, accessibility, and retention; and mitigate log injection, secret leakage, and event loss. You will also learn how to verify collection pipelines, detect anomalies, investigate incidents, and maintain audit trails in multi-service/multi-tenant environments.

## 1. What Is Audit Logging?

**Audit logging** is the structured recording of significant actions, decisions, and changes so investigators can determine who or what component performed what action, on which resource, at what time, in what context, and with what outcome.

Audit logs support:

- Investigating unauthorized access and unintended changes.
- Tracing administrative actions, privilege grants, and configuration modifications.
- Identifying which data or tenants may have been read, modified, deleted, or exported.
- Verifying compliance and contractual obligations.
- Detecting anomalous behavior or privilege abuse.
- Confirming remediations and changes were executed accurately.
- Reconstructing timelines during incidents.

Audit logging is part of security controls and attack-surface management. Without recording sensitive actions, an organization may never know an entry point was abused, fail to identify affected assets, or be unable to prove who modified a trust policy.

## 2. Distinguishing Audit Logs, Application Logs, Debug Logs, and Metrics

Telemetry types serve different purposes and may live in separate systems.

| Type | Purpose | Examples |
|---|---|---|
| Audit log | Record security- or business-significant actions/decisions | User role changed, admin exported data, service generated key |
| Application log | Record processing status and application errors | Request timeout, validation failure, retry |
| Debug log | Diagnostics for development/troubleshooting | Stack traces, variables, SQL details |
| Metric | Aggregated counts/values over time | Request rate, error count, latency |
| Trace | Relationships and timings of spans across a request | Gateway → service → database |

A single event may appear across multiple telemetry types, yet audit records require schemas and integrity suited for investigation. Never treat application logs as complete audit trails if they lack actor, target, outcome, and key modifications.

Debug logs frequently contain sensitive data and are toggled by environment. Audit logs need dedicated retention, access control, and integrity policies; they should never be purged alongside temporary debug logs.

## 3. Identifying Events to Audit

You do not need to log every line of code. Prioritize events affecting identity, permissions, data, configuration, availability, or investigative evidence.

Event categories:

- **Authentication:** login success/failure, MFA, token issuance/revocation, session creation/termination.
- **Authorization:** allow/deny for sensitive actions, permission changes, role assignments, anomalous policy evaluations.
- **Identity lifecycle:** account creation/disabling/deletion, group memberships, service accounts, workload identities, and key rotation.
- **Data access:** reads/exports/downloads/updates/deletes on sensitive data or bulk operations.
- **Administrative actions:** configuration, feature flag, firewall, IAM, network, database, or tenant setting changes.
- **Security controls:** enabling/disabling logging, debug interfaces, WAF, policies, admission control, or detection rules.
- **Cloud/control plane:** assume-role, resource creation, resource policy changes, KMS/secret access.
- **CI/CD and supply chain:** workflow triggers, approvals, artifact publishing/signing, deployments, and rollbacks.
- **Operational recovery:** backup/restore, break-glass, failover, and incident containment.
- **Tenant lifecycle:** provisioning, suspension, deletion, tenant switching, and delegated support access.

Select events based on risk assessment, data classification, and applicable obligations. One system may audit every medical record read, while another audits only bulk exports and admin operations.

## 4. Audit Event Schema

An event needs enough context to reconstruct actions without storing excessive data.

| Field | Meaning |
|---|---|
| `event_id` | Unique identifier for deduplication and reference |
| `event_type` | Versioned and namespaced event name |
| `occurred_at` | Timestamp when the action occurred |
| `recorded_at` | Timestamp when the collector ingested the event |
| `actor` | Verified user, service identity, or workload |
| `actor_type` | Human, service, system, or delegated actor |
| `tenant_id` | Verified tenant context if applicable |
| `action` | Operation performed or requested |
| `target` | Resource type and ID per policy |
| `outcome` | Success, denied, failed, or partial |
| `reason_code` | Standardized reason/decision code |
| `source` | Service, host, IP/proxy context, or client app as appropriate |
| `auth_context` | Redacted authentication method, MFA/session/token reference |
| `request_id` | Correlation/request ID |
| `trace_id` | Distributed trace reference if available |
| `change_reference` | Ticket, approval, deployment, or incident ID |
| `before/after` | Minimal diff for auditable changes |
| `schema_version` | Event schema version |

Not every field applies to every event. For instance, a failed authentication event may lack a target resource; a batch export event may record record count and export job ID rather than listing every record.

### 4.1. Actor and delegated identity

When a service acts on behalf of a user, record both the service identity and the end-user/delegated identity where present. Logging only the service account obscures who initiated the action; logging only the user misses which intermediary service executed it.

### 4.2. Outcome

Explicitly record `success`, `denied`, `failed`, or `partial`. An HTTP 200 request where some batch items were rejected must indicate `partial` and accurate counts. Never log `success` merely because execution entered a handler.

### 4.3. Before/after data

For role, policy, or configuration changes, diffs can be vital for investigations. Record only necessary fields, redact secrets/PII, and avoid copying entire objects. For large payloads, store a reference to a separately access-controlled versioned change record.

## 5. Time, Ordering, and Correlation

Audit trails need reliable timelines as events cross services, queues, and regions.

Controls:

- Synchronize clocks using managed time sources.
- Store UTC timestamps with appropriate precision.
- Separate `occurred_at` and `recorded_at` to spot delayed events.
- Use unique event IDs and sequences/versions when per-aggregate ordering is needed.
- Propagate correlation IDs/trace IDs across service boundaries.
- Never trust client-supplied timestamps as authoritative event times.
- Record source service and region to distinguish clocks/collectors.
- Monitor clock skew and anomalous event ordering.

Distributed systems lack a strict global ordering. When sequence must be proven, use sequences, transaction IDs, or event versions from an authoritative source rather than sorting solely by timestamp when clock skew is significant.

## 6. Auditing Authentication and Sessions

Key events:

- Login success/failure and reason codes.
- MFA enrollment, challenges, success/failure, and recovery.
- Password resets or credential changes.
- Token issuance, refresh, revocation, and invalid audience/issuer rejections.
- Session creation, rotation, expiration, logout, and forced termination.
- Account lockouts, disabling, recovery, and suspicious logins.
- API key/service credential creation, rotation, revocation, and anomalous use.

Never log passwords, bearer tokens, refresh tokens, session cookies, private keys, or full `Authorization` headers. Use credential IDs/fingerprints or redacted references to link events.

## 7. Auditing Authorization and Data Access

Record decisions for sensitive operations and high-risk access.

Useful details:

- Verified principal and tenant context.
- Action, resource type/ID, and applied permission/scope.
- Allow/deny decision and policy version/reason code.
- Bulk read/export counts or job references.
- Object ownership/tenant check outcomes as needed.
- Delegation/support case reference if applicable.
- Request/correlation ID.

It is not always necessary to audit every low-sensitivity metadata read if volume is huge; sampling or aggregation may suit operational telemetry, yet mandatory policy/compliance events must never be sampled. Sampling decisions require security/data owner approval and documented coverage.

### 7.1. Denied actions

Denied actions help detect probing, privilege abuse, and policy drift. Record actor, target reference, reason code, and appropriate rate/volume. Never log raw input containing passwords/tokens or sensitive payloads.

### 7.2. Batches and partial success

For batches, record batch ID, principal, tenant, operation, total/accepted/denied/failed counts, and needed references. Avoid stuffing thousands of IDs into one event when a controlled manifest can be stored. Individual sensitive items must remain traceable where business/compliance rules require.

## 8. Auditing Privileged and Administrative Actions

The following actions require high-priority auditing:

- Role/permission assignments and removals.
- IAM policies, trust relationships, and service account changes.
- Firewall, security group, route, ingress, and DNS changes.
- Secret/key creation, reads, rotation, disabling, and deletion.
- Enabling/disabling debug interfaces, audit logging, or security controls.
- Tenant configurations, data exports, and support impersonation.
- Production deployments, rollbacks, and artifact promotion.
- Backup deletions, restores, and recovery configuration changes.
- Break-glass access and emergency overrides.

Record actor, target, action, before/after summary, approval/ticket, outcome, and source. For privileged actions, audit records should be shipped to a system where the actor cannot modify/delete them using the same credentials.

## 9. Integrity and Tamper Resistance

Audit logs are useful only when you can trust events have not been silently altered or deleted.

Measures:

- Ship logs near real-time to a central collector over authenticated channels.
- Separate log-write permissions from read, admin, and delete permissions.
- Use immutable/WORM storage or retention locks where appropriate.
- Encrypt data in transit and at rest.
- Use hash chains, signed batches, or integrity manifests when tampering detection is required.
- Store signing keys separately from event-producing workloads.
- Audit changes to retention, bucket policies, collectors, and alert rules.
- Replicate logs to a security account/project with separate permissions.
- Monitor for gaps, sequence breaks, dropped events, and collector lag.

Hash chains or signatures do not guarantee completeness on their own. If a producer is compromised before emitting an event, events can be omitted or forged. Protect sources, collectors, keys, and pipelines, and cross-check against independent control-plane logs whenever possible.

## 10. Centralization and Pipelines

A typical pipeline runs: source → local buffer/agent → transport → collector → normalize/enrich → storage → SIEM/alerting.

Design considerations:

- Durable buffering when collectors are temporarily unavailable.
- Bounded retries and backpressure.
- Event IDs for deduplication.
- Schema validation and version compatibility.
- Dead-letter queues for malformed events.
- Encryption/TLS and workload identity.
- Authoritative tenant/source tagging.
- Monitoring drop rates, lag, queue depth, and storage capacity.
- Access controls and retention at each tier.

Do not let the logging pipeline deadlock the entire application if a collector fails. For critical audit events, use durable local queues/outboxes or appropriate synchronous mechanisms; if mandatory auditing cannot be written, explicitly define which actions must fail closed or move to a pending state.

## 11. Audit Event Reliability

Dropped events create investigative blind spots. Controls:

- Emit events only after determining the actual outcome.
- Use transactional outboxes when business transactions and audit events must stay consistent.
- When transactions roll back, log denied/failed events through a channel not rolled back alongside business data if policy requires.
- Handle duplicate deliveries via event IDs.
- Monitor sequence gaps and event loss.
- Detect disabled or misconfigured log sources/agents.
- Test collector outages and full-storage conditions.
- Record `recorded_at` to distinguish late arrivals from missing events.

Never claim an audit trail is complete simply because the log agent is running. Measure source coverage, delivery success, and integrity.

## 12. Privacy and Data Minimization in Logs

Audit logs can contain personal information and sensitive data. Over-logging turns logging infrastructure into a high-risk data store.

Principles:

- Log metadata needed for accountability, not full copies of requests/responses.
- Redact passwords, tokens, cookies, API keys, private keys, and secrets.
- Mask/pseudonymize PII when raw values are unneeded.
- Exclude file contents, payment data, or health data unless backed by explicit purpose/approval.
- Limit high-cardinality fields and payload sizes.
- Enforce role- and purpose-based access controls.
- Maintain retention, deletion, legal hold, and data residency policies.
- Verify whether log sinks/third-party APMs are authorized to receive those data types.

Redaction should occur at the source or before data leaves the trust boundary. Do not rely solely on dashboard filters, because raw secrets may persist in storage, backups, or exports.

## 13. Log Injection and Input Normalization

Values sent by users/partners can contain newlines, delimiters, control characters, or sequences mimicking log fields. Direct string concatenation into log text enables attackers to forge entries or mislead investigations.

Controls:

- Use structured logging with standard serializers.
- Escape control characters and normalize fields per schema.
- Limit field lengths and sizes.
- Never let user input determine event type, severity, or trusted identity.
- Separate verified `actor_id` from `claimed_user_id` in payloads.
- Do not render HTML/terminal control sequences raw in viewers.
- Preserve raw evidence separately if needed, with strict access controls and explicit content types.

Do not blindly strip special characters if they are needed for forensics. Keep data safe via encoding and schema, while preserving evidence in appropriate repositories.

## 14. Retention, Access, and Lifecycle

Retention depends on event type, legal/contractual requirements, investigation timelines, and cost.

Design:

- Classify audit streams by sensitivity and purpose.
- Define retention periods per approved policy.
- Separate hot searchable storage from immutable archives if needed.
- Control read/search/export/delete/restore permissions.
- Require approvals for bulk exports and retention changes.
- Support legal holds and incident preservation.
- Delete upon expiration per lifecycle policy, including replicas/backups where required.
- Audit all access and modifications to the audit logs themselves.

Do not retain all logs indefinitely "just in case." Overly long retention increases privacy risk, costs, and blast radius if log stores are breached.

## 15. Time Synchronization and Source Identity

Audit events must accurately identify their origin.

Record:

- Service/workload ID and environment.
- Host/container/cluster/region reference per policy.
- Collector/source agent identity.
- Event timestamp and ingest timestamp.
- Schema version and event producer version.
- Correlation/trace/request ID.
- Clock skew or source health where available.

Never trust client-declared hostnames or IPs as source identity. Rely on workload identities, mTLS, or metadata from authenticated collectors.

## 16. Audit Logging in Multi-Tenant Environments

Tenant context must be verified and logged consistently to investigate cross-tenant access.

Controls:

- Attach canonical tenant IDs from server-side context.
- Record both actor and delegated/support identities when present.
- Never pull tenant from unverified headers/bodies.
- Scope log-viewing permissions by tenant or security function.
- Prevent tenant admins from reading another tenant's audit logs.
- Separate platform audits from tenant audits when needed.
- Log tenant switches, membership changes, and cross-tenant support access.
- Verify events do not lose tenant context across queues/workers.

For platform operators, cross-tenant access must be separately audited with tickets/approvals, expirations, and post-review.

## 17. Alerting and Detection Use Cases

Audit events feed detection. Common use cases:

- Multiple login or MFA failures against a principal.
- Successful login from an unusual context following a failure streak.
- Unexpected role/permission escalation or admin account creation.
- Service account accessing out-of-baseline resources.
- Bulk reads/exports or multi-tenant data access.
- Secret/key reads or rotations outside change windows.
- Disabled audit logging, collector lag, or storage policy changes.
- Expanded public access or firewall/IAM policies.
- Anomalous Kubernetes `exec`, privileged pods, or cloud console sessions.
- CI workflows/deployments from unapproved refs or artifacts.
- Deleted backups, shortened retention, or anomalous restore-role usage.

Alerts need severity, owner, thresholds, suppression, and runbooks. Do not alert on every individual denied request at high volume; combine rates, context, and sequences to curb false positives.

## 18. Audit Logging and Incident Response

During incidents, audit logs help build timelines and impact scope.

Procedure:

1. Identify relevant log sources and coverage across services/identities/data.
2. Preserve logs, integrity manifests, sequences, and collector metadata.
3. Normalize timestamps and correlation IDs across systems.
4. Identify actors, service identities, tenants, and used credentials.
5. Trace actions, targets, outcomes, and downstream effects.
6. Cross-reference control-plane audits, application audits, and network telemetry.
7. Identify log gaps, clock skew, or event loss.
8. Clearly separate confirmed facts from hypotheses.
9. Retain evidence under incident/legal-hold policies.
10. Post-incident, close missing event coverage and detection rules.

Never conclude no unauthorized access occurred simply because no event was found. Verify source coverage, pipeline health, and whether logs could have been altered or disabled.

## 19. Audit Logging for Cloud and Control Planes

Cloud control planes execute many sensitive actions outside applications.

Audits must cover:

- IAM role/policy/trust changes.
- Public access and network rule changes.
- Resource creation/deletion/modification.
- KMS key usage and key policy changes.
- Secret access and rotation.
- Storage bucket/object policy changes.
- Kubernetes cluster/RBAC/admission changes.
- Cloud console, API calls, and assume-role events.
- Backup, restore, and DR configuration changes.
- Logging/monitoring configuration changes.

Ship control-plane logs to a storage account/project with separate permissions. Protect logging configs via policies and drift detection; never allow workload admins to delete evidence of their own changes.

## 20. Audit Logging in CI/CD and Supply Chain

Record:

- Repository, branch/ref, commit, and actor.
- Workflow triggers and runner identity.
- Approvals/reviews and bypasses.
- Secret/token access via appropriate events without logging values.
- Build artifact digests, SBOMs, provenance, and signer identities.
- Registry pushes/pulls/deletes and tag mutations.
- Deployment targets, environments, approvers, and outcomes.
- Rollbacks, emergency deploys, and exceptions.

Link commit → build run → artifact digest → deployment so investigators can identify exactly which version is running during a supply-chain incident.

## 21. Controlled Testing of Audit Logging

Testing must specify events, sources, collectors, storage, retention, and read permissions. Use test identities, synthetic data, and staging; never generate real transactions or log real secrets.

Reference procedure:

1. **Confirm scope:** list services, IdP, gateway, databases, cloud control plane, queues, and CI/CD.
2. **Test event coverage:** execute synthetic logins, denied access, permission changes, and mock data exports.
3. **Test schema:** verify actor, action, target, outcome, tenant, timestamp, and correlation ID.
4. **Test identity:** simulate service/delegated actors and verify origins are logged accurately.
5. **Test redaction:** use fake markers for tokens/PII and confirm none appear raw in logs.
6. **Test integrity:** verify application identities cannot modify/delete stored events.
7. **Test delivery:** simulate collector unavailability, retries, duplicates, and recovery in test.
8. **Test ordering/time:** verify event timestamps, ingest times, sequences, and clock skew.
9. **Test retention/access:** verify read/export/delete roles and expiration policies.
10. **Test alerts:** generate synthetic patterns for privilege changes or bulk access.
11. **Test incident retrieval:** trace a test request across gateway/service/worker.
12. **Retest:** verify events are not dropped after deployments or schema migrations.

Never disable production logging, modify real audit records, or emit real credentials for testing. Use test namespaces and harmless markers.

## 22. Recording Findings and Prioritizing Remediation

An audit logging finding should document event type, source, coverage gap, missing schema fields, delivery/integrity issues, retention/access policies, evidence, and owner.

| Finding | Potential Impact | Remediation |
|---|---|---|
| Privileged action unaudited | Cannot trace permission/config changes | Add events at control plane and application |
| Missing actor/delegated identity | Unknown who initiated action | Log principal and on-behalf-of context |
| Logs contain tokens/PII | Credential/privacy exposure | Redact at source and minimize payloads |
| Application can delete audits | Evidence destroyed on compromise | Separate permissions and immutable storage |
| Collector drops events | Timeline blind spots | Durable buffers, retries, gap monitoring |
| Unsynchronized timestamps | Inaccurate timelines | NTP/time services and ingest timestamps |
| Lost tenant context | Cannot scope cross-tenant impact | Propagate canonical tenant references |
| No retention policy | Evidence too brief or privacy risk | Retention classes, expiry, and legal holds |
| Audit access unaudited | Unknown who reads evidence | Audit all search/export/admin actions |

Prioritize based on event sensitivity, attacker's ability to erase evidence, protected assets, and investigative obligations. Missing audits for IAM changes or secret access are typically far more severe than missing debug logs on a low-risk endpoint.

## 23. Example: Audit Trail for Permission Changes

A SaaS platform lets tenant admins invite users, assign roles, and revoke memberships. The platform also has support operators with delegated cross-tenant access.

Audit design:

- Log `membership.invite`, `membership.role_changed`, `membership.revoked`, and `support.access_started/ended`.
- Events include verified actor, target user reference, canonical tenant ID, before/after roles, outcome, approval/ticket, and correlation ID.
- Never log invite tokens, passwords, or session cookies.
- Events ship via a durable outbox to the central collector.
- Audit storage enforces immutable retention; application roles have append-only access with no delete rights.
- Support access requires a ticket, approver, expiry, and termination event.
- Alert when one actor modifies many admin roles or initiates off-hours support access.
- Incident response can trace who granted permissions, who approved, and which service executed the change.

In testing, the team creates a synthetic membership, elevates a role, and revokes it. They verify events contain before/after roles, tenant context, and outcome; collectors deduplicate without creating duplicate business records; dashboards omit raw tokens or unnecessary PII.

## 24. Common Misconceptions

- **"Application logs are audit logs."** Application logs often lack actor, target, outcome, and integrity.
- **"Logging logins is enough."** Permissions, data access, admin actions, deployments, and control-plane changes are equally critical.
- **"More logging is always better."** Over-logging increases privacy risk and makes investigations harder.
- **"A running collector means no lost events."** Measure delivery, sequence gaps, and source coverage.
- **"Logs on the same server are enough."** Attackers with host access can wipe both the application and logs.
- **"Log hashing guarantees completeness."** Integrity does not prove producers emitted every event.
- **"Client timestamps are trustworthy."** Require source time, ingest time, and clock synchronization.
- **"No events means the action didn't happen."** Sources may lack instrumentation or pipelines may be broken.
- **"No need to audit who reads logs."** Audit searches/exports can expose sensitive data too.
- **"Keeping logs forever is safe."** Indefinite retention raises privacy and exposure risks.
- **"Dashboard redaction is enough."** Raw secrets can still linger in storage and backups.
- **"Sampling every event saves cost."** Mandatory compliance/security events require full coverage per policy.

## 25. Audit Logging Review Checklist

- [ ] Are auditable events defined across identity, data, admin, cloud, CI/CD, and incidents?
- [ ] Are audit events separated from application/debug logs and metrics?
- [ ] Does the schema include event ID, actor, action, target, outcome, time, source, and correlation ID?
- [ ] Are delegated/service identities and tenant contexts accurately recorded?
- [ ] Are privileged actions, permission changes, and data exports audited?
- [ ] Do before/after diffs include only necessary fields with secrets/PII redacted?
- [ ] Are clock sync, event ordering, sequences, and ingest times controlled?
- [ ] Do structured logging and input normalization prevent log injection?
- [ ] Are logs shipped over authenticated/encrypted channels with durable buffering/retries?
- [ ] Are application identities prevented from modifying/deleting stored audit records?
- [ ] Are immutable storage/hashes/signatures/integrity controls appropriate?
- [ ] Do retention, legal holds, deletion, and access controls have owners?
- [ ] Are all searches/exports/admin actions on audit logs themselves audited?
- [ ] Do alerts cover privilege escalation, bulk exports, policy changes, and disabled logging?
- [ ] Are pipeline drops/lag/sequence gaps monitored?
- [ ] Do tests cover redaction, duplicates, outages, retrieval, and schema migrations?
- [ ] Do incident runbooks preserve evidence and check for coverage gaps?

## Conclusion

Audit logging creates traceable evidence of actor, action, resource, outcome, and context. Sound design requires consistent event schemas, reliable identity and tenant contexts, proper timestamps and correlation, redaction of sensitive data, resilient pipelines, tamper-resistant storage, and controlled retention. When auditing spans applications, identities, data, cloud, CI/CD, and the logging system itself, organizations can spot anomalous changes, scope incidents, and prove how critical actions were carried out.
