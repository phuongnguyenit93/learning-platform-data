# Centralizing Logs and Protecting Them from Unauthorized Modification or Deletion

CI/CD pipelines generate evidence across many systems: source control platforms, workflow orchestrators, runners, scanners, registries, signing services, secret management systems, cloud control planes, and deployment controllers. If each place keeps its own logs, investigating a release wastes time stitching data together and risks missing events. If the principal operating the pipeline can edit or delete its own logs, an attacker compromising a runner or administrative account can erase traces after modifying artifacts or deployments.

Centralizing logs brings critical events into a collection and storage platform managed independently from the workloads that generate them. Protecting integrity and retention helps prove who performed which action, on which source and artifact, under which policy, and at what time. The goal is not merely collecting large volumes of logs, but maintaining evidence with clear provenance, context, access control, and retention periods.

This lesson explains how to identify log sources, collect and normalize events, transmit data securely, store centrally, prevent unauthorized modification/deletion, protect copies, and use logs in investigations. These principles apply to CI/CD, cloud, registries, signing services, and production deployment environments.

## 1. Objectives of Log Centralization

A centralized logging platform must support three objectives:

- **Operational visibility:** track workflow, runner, build, scan, publish, and deploy states.
- **Detection and response:** identify anomalous behavior such as privilege escalation, unauthorized secret access, artifact replacement, or out-of-process deployments.
- **Evidence preservation:** retain trustworthy events to reconstruct activities, determine impact, and support audits.

Centralized logs do not automatically create trustworthy evidence. If the log emitter is compromised, events may be falsified or omitted before leaving the source. If the collector has overwrite permissions or a storage administrator can delete any record, the system remains vulnerable to tampering. Defense must be designed across multiple layers: source, transport, ingest, storage, administrative permissions, and independent copies.

Do not dump all data into one place without classification. Logs can contain tokens, source snippets, personal data, or internal metadata. Define what data is collected, who may view it, retention periods, and redaction methods.

## 2. Identifying Critical Log Sources in the CI/CD Chain

Collection scope must cover the entire lifecycle from source changes to deployment. Common sources include:

| Source | Events to record |
|---|---|
| Source control | Commits, pushes, pull requests, reviews, branch protection, tags, and permission changes |
| CI orchestration | Workflow start/end, triggers, jobs, steps, actors, permissions, and approvals |
| Runner | Registration, allocation, image/version, command execution metadata, cleanup, and failures |
| Build system | Source revision, toolchain, dependencies, build parameters, and artifact outputs |
| Security scanner | Tool/ruleset version, scope, finding summary, exceptions, and gate decisions |
| Artifact registry | Uploads, downloads, overwrite attempts, deletions, promotions, and digests |
| Signing service | Sign requests, signer identity, key ID, digest, verification, and revocation |
| Secret manager | Credential access, issuance, rotation, revocation, and denied requests |
| Cloud control plane | IAM changes, role assumptions, resource modifications, and API activity |
| Deployment platform | Approvals, targets, artifact digests, rollouts, rollbacks, and outcomes |
| Kubernetes/runtime | Admission decisions, workload identities, deployment changes, and privileged operations |
| Exception/policy service | Exception creation, approval, renewal, expiration, revocation, and policy updates |

Do not collect logs only for successful steps. Denied attempts, failures, timeouts, cancellations, retries, and configuration changes are also vital evidence. In particular, record permission and policy changes because they can alter the meaning of subsequent events.

## 3. Defining Minimum Required Events

Each event should contain enough information to answer who did what, to which object, where, when, and with what outcome.

Common fields to consider:

- Unique event ID.
- Source-generated timestamp and collector-received timestamp.
- Source system, service, and environment.
- Principal or workload identity.
- Actor type: user, service account, runner, or controller.
- Action/operation.
- Target resource or object.
- Repository, commit SHA, workflow ID, and run ID if relevant.
- Artifact name, version, and digest if relevant.
- Request/correlation ID.
- Outcome: success, denied, failed, timeout, or cancelled.
- Reason/error code.
- Policy version and approval reference where applicable.
- Event schema version.

Not every source provides all fields. Explicitly indicate which fields are source-authenticated, which are collector-enriched, and which are unverified metadata. Do not fabricate actor identities from display names or strings passed in by jobs.

## 4. Normalizing Schemas While Preserving Source Context

Different platforms use different field names and representations. Normalization enables cross-system querying, but transformation must not discard original evidence.

Best practices:

- Use a shared versioned schema.
- Retain raw events or original payloads in an appropriate storage tier.
- Produce separate normalized events with managed mappings.
- Store source event IDs and collector IDs.
- Record parser/normalizer versions.
- Keep source timestamps and ingest timestamps separate.
- Normalize identities using stable IDs where available.
- Preserve raw fields whenever mapping might lose information.
- Do not overwrite raw events with normalized data.
- Validate schemas before admitting events into analytics systems.

Normalization does not mean trusting every field. For instance, branch names, commit messages, artifact labels, and error text can be contributor-controlled. When using them in dashboards, queries, or alerts, escape them and treat them as untrusted data.

## 5. Controlled Log Collection from Sources

You can use agents, collectors, webhooks, API pulls, event streams, or native integrations. Choose the mechanism based on each source's reliability and requirements.

Requirements:

- Authenticate senders with dedicated credentials or workload identities.
- Scope collectors to read only the required event types.
- Prefer push/pull over TLS; use mTLS where appropriate.
- Do not share a single write token across all sources.
- Record source identity and collector identity.
- Support controlled retries, deduplication, and backpressure.
- Monitor dropped events, delays, or parse failures.
- Enforce payload size limits and ingestion rate limits.
- Separate production ingestion channels from test data.
- Never grant untrusted runners permissions to delete or modify submitted events.

When using webhooks, verify signatures/request authentication, timestamps, and replay protection per platform mechanisms. When using API polling, manage cursors/checkpoints to avoid gaps or duplicate reads. Do not rely solely on IP addresses to authenticate sources.

## 6. Protecting Transport and Buffers

Logs often traverse queues, forwarders, or collectors before reaching storage. Each intermediate hop can drop, alter, or retain sensitive data.

Controls:

- Encrypt transport with appropriate TLS.
- Use mutual authentication where the architecture supports it.
- Use dedicated ingest credentials per source or tenant.
- Restrict permissions on queues/topics and consumers.
- Encrypt buffers and disk spool files.
- Set short retention for local buffers.
- Do not store raw secrets in retry queues.
- Monitor queue lag, dropped events, and retry counts.
- Implement replay protection and deduplication.
- Never allow CI jobs direct access to storage admin endpoints.

When a collector is offline, temporary buffering may be required. Ephemeral runners must not be the sole log store. If events cannot be delivered, record a telemetry gap and alert; never drop silently.

## 7. Separating Log Creation, Reading, and Administration Permissions

One of the most critical controls is separation of duties. A principal that generates events should not have permission to delete evidence; an analyst does not necessarily need permission to change retention or storage policies.

| Role | Appropriate permissions |
|---|---|
| Log producer | Send events to assigned endpoints/topics |
| Collector | Read sources, authenticate, and forward events |
| Analyst | Search and read data within scope |
| Security investigator | Read raw evidence and export per procedure |
| Retention administrator | Manage retention/holds with separate approval |
| Storage administrator | Manage infrastructure without arbitrary deletion of immutable evidence |
| Auditor | Read audit logs and verify chain of custody |
| Platform owner | Operate the ingestion pipeline and monitor health |

Do not share a single admin account for ingest, search, delete, and retention. Use separate identities, MFA for administrative actions, and short-lived privileges where possible. Sensitive actions like modifying retention, legal holds, or bulk exports require independent approval and audit.

## 8. Immutable Storage and WORM Mechanisms

WORM (Write Once, Read Many) is a storage model allowing data writes while restricting modification or deletion during a configured period. Object Lock or immutable storage retention can support this requirement if configured properly.

When designing immutable storage:

- Enable the retention mode matching legal and operational requirements.
- Define retention periods by log type.
- Protect permissions to change retention and legal holds.
- Separate object write permissions from bucket/container admin permissions.
- Enable versioning where appropriate.
- Prevent overwrites or deletions during the protection window.
- Monitor policy and lifecycle modification actions.
- Actively test that ordinary principals cannot modify/delete objects.
- Store storage control-plane audit logs in an independent domain.

WORM does not mean data can never be lost. Misconfiguration, retention expiry, compromised admin accounts, or deletion of encryption keys can cause loss of access. Control policies, key lifecycles, backups, and administrative accounts together.

## 9. Distinguishing Append-Only, Versioning, and Immutability

These mechanisms offer different levels of assurance:

| Mechanism | What it protects | Limitations |
|---|---|---|
| Append-only application | The application only appends events | Admins or the storage layer can modify/delete without other controls |
| Object versioning | Preserves object versions | High-privilege users can delete versions or alter policies |
| Retention lock/WORM | Prevents modification/deletion within a period | Depends on mode, configuration, permissions, and retention |
| Hash chain | Detects order/content changes if the chain is verified | Does not prevent deleting or regenerating the entire chain without an independent anchor |
| Digital signature | Binds events/batches to a signer | Does not itself prevent deletion or guarantee the signing source was secure |
| External transparency anchor | Allows comparing digests against an independent store | Requires protecting the anchor and retrieval mechanism |

Do not call an append-only system immutable if an administrator can still modify or delete data. Accurately describe the mechanism, threat model, and which privileges can bypass it.

## 10. Detecting Tampering with Hash Chains and Signatures

Tamper detection can be strengthened by computing digests for individual events or batches and linking digests into a hash chain. If an event is modified or deleted mid-chain, verification detects the discrepancy.

Conceptual example:

~~~text
H0 = trusted_initial_value
H1 = HASH(H0 || canonical_event_1)
H2 = HASH(H1 || canonical_event_2)
H3 = HASH(H2 || canonical_event_3)
...
~~~

For this mechanism to be useful, you need to:

- Define canonical serialization so the same event always produces the same bytes.
- Record the hash algorithm and version explicitly.
- Periodically sign or anchor digests using a separate identity.
- Store anchors in a system independent from where events are stored.
- Verify the chain periodically and when exporting evidence.
- Record sequence numbers, gaps, and event counts.
- Protect the private key signing the anchors.
- Handle batch retries and duplicate events explicitly.

Hash chains detect tampering given a trusted anchor, but do not prevent an attacker from deleting all logs or replacing both the chain and anchor if they control both. Independent anchor storage, WORM, and control-plane auditing are required.

## 11. Protecting Logs from Deletion by Compromised Accounts

Attackers may attempt to erase logs via cloud admin, CI admin, registry admin, or SIEM administrative privileges.

Measures:

- Isolate log archives into a separate account/project/subscription.
- Deny log deletion permissions to CI runners and release services.
- Use immutable retention with protected locks.
- Separate encryption key administration from storage administration.
- Require two-person approval for sensitive operations.
- Send control-plane audit logs to an independent domain.
- Alert on delete attempts, retention changes, or bucket policy changes.
- Maintain backups in another account/region.
- Restrict break-glass privileges and emit immutable audit logs on use.
- Regularly verify effective permissions via negative tests.

If an attacker compromises a pipeline account, they must not be able to delete that workflow's logs or alter central audit records. Review inherited permissions from groups, role bindings, and service accounts, not only direct policies.

## 12. Managing Time and Event Ordering

CI/CD investigations often require correlating events across multiple systems. Skewed clocks or unclear timezones can scramble event ordering.

Best practices:

- Synchronize hosts and services against managed time sources.
- Store UTC timestamps in a format carrying timezone information.
- Keep emitter timestamps separate from collector receive timestamps.
- Record clock offsets or sync status where possible.
- Do not assume ingest order equals occurrence order.
- Use event IDs, run IDs, and correlation IDs to link events.
- Handle late-arriving and replayed events.
- Record sequence gaps or checkpoints.
- Do not trust sender-supplied timestamps as the sole source of truth.

Source timestamps are useful, though inaccurate if a runner is compromised. Collector receipt timestamps provide an independent cross-check. For critical events, add sequence numbers, service-side audits, or trusted timestamps as needed.

## 13. Protecting Logs Containing Secrets and Sensitive Data

Logs can accidentally capture tokens, passwords, authorization headers, connection strings, source snippets, or personal data. Centralizing logs improves searchability but also concentrates exposure risk.

Controls:

- Never log secrets from applications or workflows.
- Apply redaction at the source and collector.
- Test masking with synthetic credentials.
- Restrict raw logs to authorized investigators only.
- Separate raw evidence from redacted views.
- Encrypt data in transit and at rest.
- Never use secrets or PII as index labels.
- Never paste raw logs into out-of-scope chats/tickets.
- Maintain a response procedure if a secret is found logged.
- Revoke/rotate exposed real credentials; redaction does not replace revocation.

Redaction must be tested because tokens can appear encoded, split across lines, or embedded in JSON/XML. Retain originals only when justified and under strict access control; if sensitive data is stored erroneously, follow incident and retention procedures.

## 14. Storage Encryption and Key Management

Encryption at rest protects logs if storage or media is accessed unintentionally, but its effectiveness depends on key management permissions.

Requirements:

- Use storage encryption at rest and TLS in transit.
- Manage keys in KMS/HSM or an approved service.
- Separate keys by environment or classification level when needed.
- Restrict principals permitted to decrypt.
- Audit key usage, rotation, disabling, and policy changes.
- Maintain key backup/recovery plans aligned with retention.
- Never allow runners to hold long-term archive decryption keys.
- Audit decrypt permissions independently from metadata read permissions.
- Define procedures for key compromise or expiration.

If a key is deleted or lost, log objects may still exist while becoming unreadable. Therefore, key lifecycle and backups are part of evidence preservation. Never let a single admin delete both logs and keys to erase traces.

## 15. Partitioning Storage by Log Type and Retention Period

Not all logs require the same retention. Classify them by investigative value, legal requirements, cost, and sensitivity.

Example partitions:

- Operational logs: short-term operations and troubleshooting.
- Security events: authentication, permissions, policies, and security detections.
- Release/deployment evidence: commits, artifact digests, approvals, signers, and deploy outcomes.
- Audit/control-plane logs: changes to permissions, storage, keys, retention, and configurations.
- Incident evidence: data isolated per case and legal hold.
- Debug/verbose logs: short retention requiring sensitive data controls.

Each tier needs an owner, retention period, access policy, encryption, backup, and expiration handling. Do not keep debug logs indefinitely; conversely, do not delete deployment evidence before required audit windows close.

Retention must be configured in the storage/policy engine, not merely written in documentation. Every retention change requires review and audit.

## 16. Legal Hold and Incident Evidence Preservation

During an incident, investigation, or legal request, certain logs must be kept longer than normal retention.

Procedure:

1. Create a case/incident ID and define the data scope.
2. Identify involved sources, timeframes, repositories, runs, artifacts, and principals.
3. Apply a legal hold or retention lock under proper authority.
4. Capture/export evidence via controlled procedures.
5. Compute digests and record source metadata.
6. Store copies in an isolated evidence vault with access controls.
7. Record who collected it, when, tools used, and actions taken.
8. Audit every access, copy, and handoff.
9. Release holds only with authorized approval.
10. After a hold ends, apply normal retention or new requirements.

Do not alter raw evidence for readability. If normalization or redaction is needed, create a separate derivative and retain a link to the original's digest. Never substitute derivatives for originals in the chain of custody.

## 17. Log Backup and Recovery

Immutable storage does not replace backups. Misconfiguration, account loss, region failure, key issues, or provider outages can cause loss of access.

Backup design needs to consider:

- Copies in an independent account or security boundary.
- Different regions or sites aligned with recovery objectives.
- Retention and immutability for backups.
- Encryption and key recovery.
- Backing up metadata, indexes, and schemas needed to read logs.
- Integrity verification after replication.
- Periodic restore testing.
- RPO/RTO aligned with investigative and operational goals.
- Recovery procedures if the central account is compromised.

Do not merely check whether backup jobs report success. Restore sample data, verify digests, confirm readability, and query metadata. A backup only has value when it can be restored and verified.

## 18. Searching, Exporting, and Sharing Evidence

Log centralization enables cross-system searching, yet queries and exports can leak data or strip context.

Controls:

- RBAC/ABAC scoped by repository, service, environment, and incident.
- Restrict raw log export permissions.
- Audit sensitive queries and bulk exports.
- Redact secrets in displayed results.
- Escape untrusted fields in dashboards.
- Prevent query parameters from executing commands or reaching external sources.
- Bound query time ranges, record counts, and export sizes.
- Tie exports to requester, case ID, and timestamp.
- Sign or compute digests for evidence bundles.
- Share through controlled repositories; never send raw files over public channels.

Someone authorized to view dashboards does not necessarily need permission to download all raw logs. Grant permissions on a need-to-know basis and audit retrieval actions.

## 19. Linking Logs to Source, Build, Artifact, and Deployment

To reconstruct a release, logs need cross-system correlation.

Identifiers to link:

- Repository ID and commit SHA.
- Pull request/review ID.
- Workflow ID/revision and run ID.
- Runner ID/image digest.
- Build invocation and toolchain version.
- Dependency snapshot or SBOM digest.
- Artifact digest and registry reference.
- Provenance/attestation digest.
- Signer identity and signing event ID.
- Approval/change record.
- Deployment ID, target environment, and runtime revision.

Use correlation IDs or release IDs end-to-end when supported by platforms. Never match solely on artifact names or proximate timestamps. If a system lacks correlation ID support, build provenance-backed mappings and document how mappings are derived.

The goal is to trace backward from a running workload to its digest, signer, builder, commit, and review; and forward from a commit to the artifacts and environments that received it.

## 20. Detecting Telemetry Gaps and Deletion/Modification Attempts

The logging platform must monitor itself. An absence of events could be normal or could signal a disabled collector, altered permissions, or blocked logs.

Monitor:

- Critical sources ceasing to emit events.
- Rising ingest latency or queue backlogs.
- Dropped events, parse errors, or sequence gaps.
- Collector configuration changes.
- Changes to retention, object lock, or bucket policies.
- Delete/overwrite attempts.
- Escalated IAM roles or service accounts.
- Disabled audit logging.
- Disabled/deleted encryption keys.
- Bulk exports or anomalous access.
- Runners or workflows attempting to write directly to the log archive.

Configure heartbeats from sources and collectors. Alert when no events arrive within an expected window, distinguishing low-traffic hours from telemetry failures. A system receiving no logs cannot be assumed to have had no events.

## 21. Investigation Workflow and Chain of Custody

When using logs as evidence, you must prove how the data was collected and handled.

A chain-of-custody record should log:

- Case ID and collection objective.
- Source system, account/tenant, and time range.
- Query/filter and executor.
- Export timestamp and timezone.
- Tool/version used for collection.
- Digest of the raw export and record count.
- Storage location, encryption/key reference, and retention/hold.
- Recipients/handoffs and timestamps.
- Every normalization, redaction, or analysis action.
- Digests of each derivative.
- Integrity verification results.

Keep raw exports read-only or immutable. Perform all analysis on copies. If evidence must be transferred externally, use secure channels and record the recipient, timestamp, digest, and purpose.

## 22. Controlling Logging Configuration Changes

Log configuration directly affects detection and investigative capability. Changes to source lists, filters, sampling, retention, or access policies must be managed as security changes.

Requirements:

- Configuration resides in a protected control plane/repository.
- Independent review for changes reducing log scope or retention.
- Configuration versioning and auditing.
- Testing that filters do not drop critical security events.
- Never allow untrusted pipelines to modify collector or storage policies.
- Alert on logging disabled or retention shortened.
- Controlled rollbacks.
- Periodic coverage checks against source inventories.
- Tracking schema and parser changes.

Sampling may suit high-volume operational telemetry, but should not arbitrarily discard audit or security events. If sampling is used, explicitly define which event types are sampled and which evidence must be kept in full.

## 23. Example Pipeline Log Centralization Architecture

Reference flow:

~~~mermaid
flowchart TD
    A["SCM, CI, runner, scanner"] --> D["Authenticated collectors"]
    B["Registry, signer, secret manager"] --> D
    C["Cloud audit, deploy, runtime"] --> D
    D --> E["Secure transport and buffer"]
    E --> F["Ingest validation and normalization"]
    F --> G["Central searchable store"]
    F --> H["Immutable evidence archive"]
    G --> I["Detection, dashboard and investigation"]
    H --> J["Retention lock and independent backup"]
    K["Storage/IAM/key audit"] --> H
    K --> I
~~~

Key principles:

- Collectors authenticate sources and record producer identities.
- Transport is encrypted with retries/monitoring.
- Normalizers validate schemas while preserving raw evidence.
- Search stores serve queries; immutable archives preserve evidence.
- Storage, key, and IAM audits go to an independent domain.
- Analysts have no edit/delete permissions on the archive.
- Backups are recoverable and regularly tested.

A single platform can serve both search and archival if it supports the required permission boundaries, retention, and immutability. Otherwise, separate the two storage tiers.

## 24. Testing Resistance to Modification and Deletion

Do not rely solely on product documentation or immutable labels. Test using principals with realistic permissions.

Test matrix:

| Test case | Expected outcome |
|---|---|
| Runner sends valid event | Collector accepts and attaches source identity |
| Runner attempts to delete ingested event | Denied and audited |
| CI role attempts to alter retention | Denied |
| Ordinary storage admin attempts to delete locked object | Denied per retention mode |
| Out-of-scope principal reads raw evidence | Denied |
| Collector loses connectivity | Buffers/retries and alerts without silent drops |
| Event resent | Deduplicated or explicitly recorded as replay |
| Skewed event timestamp | Source/ingest times kept and alert raised |
| Hash chain has modified event | Integrity verification fails |
| Independent anchor mismatch | Tampering alert raised |
| Backup restore | Digest and contents match original |
| Encryption key disabled | Alert raised and recovery process triggered |
| Logging disabled | Control-plane alert emitted from independent source |
| Anomalous bulk export | Audited and alerted per policy |

Perform tests in test environments or against test records; do not delete production evidence to test. Record the principal, policy, expected result, actual result, and audit event.

## 25. Operational and Coverage Metrics

Several metrics help evaluate system quality:

- Percentage of critical sources with logs collected.
- Percentage of events containing actor, timestamp, run ID, and resource ID.
- Ingest latency by source.
- Dropped events, duplicates, and parse failures.
- Queue lag and buffer utilization.
- Number of sources missing heartbeats.
- Count of denied delete/overwrite/retention-change attempts.
- Percentage of archive covered by immutable retention.
- Backup restore test pass rate.
- Percentage of key and storage policies reviewed.
- Time to trace from deployment back to commit/artifact.
- Count of detected logging-disabled events or audit gaps.

Do not measure only total log volume. Coverage and traceability matter more than collecting vast amounts of unschematized or ownerless data.

## 26. Common Mistakes

- **Storing logs only on runners:** runners can be deleted or recreated before investigation.
- **Granting delete permissions to producers:** a compromised principal can erase its own traces.
- **Calling append-only immutable:** storage admins can still modify/delete.
- **Relying on standalone hashes:** digests do not prevent deletion or replacing both data and checksums.
- **Lacking independent anchors:** attackers can regenerate chains if they control the entire store.
- **Unsynchronized clocks:** cross-system timelines cannot be reconciled.
- **Not storing denied events:** misses signals of attackers probing privileges.
- **Retaining logs indefinitely:** increases cost and data exposure risk.
- **No backups or no restore tests:** copies exist without proving recoverability.
- **Single person managing both storage and keys:** one principal can destroy both objects and decryption capability.
- **Ignoring ingest gaps:** logging is disabled without anyone noticing.
- **Sending raw logs to tickets/chats:** creates uncontrolled copies.
- **Failing to link events to artifact digests:** hard to prove precisely what was deployed.

## 27. Completion Criteria for Log Centralization and Protection

Pipeline logging is considered protected when:

1. Critical sources from SCM to runtime are inventoried.
2. Success, failure, denied, and permission-change events are collected.
3. Events have proper schemas, source identities, timestamps, and correlation IDs.
4. Collectors authenticate sources and transport is encrypted.
5. Buffers, queues, and retries do not silently lose data.
6. Create, read, admin, and delete permissions are separated.
7. Raw evidence is stored separately from normalized/presentation data.
8. Immutable retention/WORM is configured and actively tested.
9. Hashes/signatures/anchors are used properly with independent sources.
10. Storage, IAM, key, and retention changes are audited.
11. Secrets and sensitive data are redacted and access-controlled.
12. Retention, legal holds, backups, and key recovery are defined.
13. Restore tests prove data can be recovered and verified.
14. Telemetry gaps, delete attempts, and logging disablement trigger alerts.
15. Chain of custody is maintained for investigative evidence.
16. Logs link source, build, artifact, signer, approval, and deployment.
17. Negative tests prove pipeline principals cannot modify/delete evidence outside authority.

If a source cannot yet emit logs or storage does not yet support immutability, document the gap, risk level, owner, and compensating controls. Do not claim full audit coverage while critical sources lack evidence.

## 28. Frameworks and Reference Documents

The following resources support log centralization and protection:

- **NIST SP 800-92, Guide to Computer Security Log Management:** log architecture, collection, analysis, and storage.
- **NIST SP 800-53 Rev. 5:** audit controls, audit information protection, and retention.
- **NIST SP 800-207, Zero Trust Architecture:** contextual identity and access verification.
- **OWASP Logging Cheat Sheet:** log content, sensitive data handling, and log protection.
- **CIS Controls:** audit log management, monitoring, and data protection.
- **Cloud provider audit logging and immutable storage documentation:** configuring control-plane audits, object retention, and locks.
- **OpenTelemetry Logs Data Model:** schemas and context for log events.
- **RFC 5424, The Syslog Protocol:** syslog formatting and transport.

Feature names for retention locks, object locks, legal holds, and administrative permissions vary across providers. Verify actual protection modes, threat models, bypassable privileges, and recovery procedures. The objective is to centralize critical events, prevent log-emitting principals from tampering with or deleting evidence, and prove integrity during audits or investigations.
