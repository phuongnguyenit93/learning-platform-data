# Linking audits to incidents

Audit logs record what happened; incident records describe which security event requires investigation, what impact occurred, and how the organization responded. Linking these two sources lets security teams move from an anomalous indicator to verifiable evidence: who invoked the key operation, which keys and data were affected, which permissions changed, which events preceded or followed, and whether response actions actually blocked the risk.

In cryptographic key management, an incident may start from an anomalous decryption, a key export operation, a key policy change, an unauthorized destroy grant, a secret appearing in CI logs, or an HSM reporting physical tampering. If audit events lack consistent identifiers, trustworthy timestamps, and granular resource details, assembling events into a timeline becomes slow and error-prone. If logs contain key material, passwords, or plaintext, the investigative system itself becomes a source of secret leakage.

This lesson explains how to link audit events to the incident lifecycle in key management systems: event normalization, correlation identifiers, timelines, evidence integrity, chain of custody, SIEM/SOAR, key compromise scoping, response playbooks, protecting sensitive data, and end-to-end testing.

## 1. Objectives and scope

After this lesson, readers should be able to:

- Distinguish audit events, security alerts, incidents, and evidence records.
- Identify key audit sources across KMS/HSM, IAM, secret managers, PKI, applications, and infrastructure.
- Design an event schema with actor, action, resource, outcome, timestamps, request ID, and correlation ID.
- Link events across multiple systems while preserving original source provenance and contents.
- Build an incident timeline accounting for event time, ingest time, clock skew, and causal ordering.
- Analyze key lifecycle events, key usage anomalies, policy changes, and privileged actions.
- Identify affected keys, key versions, tenants, ciphertexts, DEKs, KEKs, and workloads.
- Preserve audit evidence, integrity, provenance, and chain of custody.
- Connect SIEM/SOAR with incident management without executing uncontrolled destructive actions.
- Design playbooks for key compromise, unauthorized decryption, key export, policy tampering, and secret leaks.
- Protect logs from containing secrets, key material, passwords, tokens, or plaintext.
- Test detection, correlation, escalation, containment, and post-incident review.

Scope centers on auditing and incidents tied to the key lifecycle, access, and usage. Specific integration mechanics depend on your deployed KMS/HSM, cloud provider, SIEM, log pipeline, and incident management platform.

## 2. How audit events, alerts, incidents, and evidence differ

These concepts are related yet serve distinct roles:

| Concept | Meaning | Example |
|---|---|---|
| Audit event | Record of an action or change that occurred | Principal invoked Decrypt on key version 7 |
| Security signal | Indicator potentially tied to risk | Sudden spike in decryption by a workload |
| Alert | Notification generated when signals meet detection criteria | 500 decryptions in 2 minutes |
| Incident | Security event managed under response procedures | Payment service credentials compromised |
| Evidence | Preserved data supporting investigation and conclusions | Signed original logs, IAM policy snapshot |
| Case/ticket | Record tracking work items and decisions | SEC-INC-2026-042 |

An audit event is not automatically an incident. An alert likewise does not prove compromise. An incident is opened when signals meet triage criteria or require coordinated response. Evidence must preserve provenance and integrity; a ticket tracks tasks and does not automatically replace an evidence vault.

### Example

A KMS records principal `service-A` calling `Decrypt` 20 times in one minute. That is an audit event. The SIEM detects the rate exceeds baseline and fires an alert. An analyst checks deployments, source IP, tenant, and key usage; upon discovering stolen credentials, responders open an incident. Raw audit logs, identity logs, deployment records, and network telemetry are preserved as evidence.

## 3. Why link audits to incidents?

If each system logs separately without correlation, investigators must stitch data manually. That slows down scoping and raises the chance of missing related activity.

Linking audits to incidents enables:

- Reconstructing the sequence of events before, during, and after the first indicator.
- Identifying the principal, session, workload, and origin that ran the operation.
- Identifying affected key IDs/versions, purposes, and tenants.
- Finding other encrypt/decrypt/sign/unwrap calls using the same credential or key.
- Identifying which policy/IAM change enabled the action.
- Assessing which data may have been read, altered, or forged with a signature.
- Verifying whether containment actually halted operations.
- Tracking rotation, revocation, rekeying, rewrapping, and recovery within the same incident.
- Proving decisions, approvals, and execution timestamps.
- Extracting lessons learned and updating detection rules.

In key management, a single event rarely suffices for assessment. One `Decrypt` call may be valid; yet if the same principal just received new permissions, logged in from an unusual region, and then decrypted across multiple tenants within a short span, that event sequence tells a different story.

## 4. Audit sources in key management systems

A key-related incident can span multiple control planes and data planes. Inventory log sources rather than collecting KMS audits alone.

| Source | Events to collect |
|---|---|
| KMS | Create, import, encrypt, decrypt, wrap, unwrap, sign, verify, disable, schedule deletion, destroy |
| HSM | Login, role changes, partition access, key generation, key usage, tamper alarms, backup/restore, operator ceremonies |
| IAM/Identity provider | Authentication, MFA, role assignments, policy changes, token issuance, session revocations |
| Secret manager | Secret reads, version creation, rotation, access denials, lease issue/renew/revoke |
| PKI/CA | Certificate issuance, renewal, revocation, CRL/OCSP status, CA policy changes |
| Application | Business requests, authorization decisions, key references, operation outcomes |
| Database/object store | Access to ciphertexts, metadata, exports, object versions, and restores |
| CI/CD | Build identities, secret injection, deployments, artifact provenance, pipeline permission changes |
| Network/host | Source IP, workload identity, processes, containers, endpoints, and egress |
| Incident platform | Alerts, case creation, assignments, severity, decisions, containment, and closure |

Not all sources carry equal trustworthiness. KMS audits can confirm the provider received an operation; application logs can describe business purpose; IAM logs can show when a principal received permissions. Preserve source identity and distinguish directly observed evidence from application self-assertions.

## 5. Event taxonomy for key management

A stable taxonomy keeps detection rules and dashboards independent of vendor-specific naming conventions.

Suggested event groups:

| Group | Representative events |
|---|---|
| Key lifecycle | `key.created`, `key.imported`, `key.enabled`, `key.disabled`, `key.rotated`, `key.destroy.scheduled`, `key.destroyed` |
| Key usage | `key.encrypt`, `key.decrypt`, `key.wrap`, `key.unwrap`, `key.sign`, `key.verify` |
| Access control | `key.policy.changed`, `key.grant.created`, `key.grant.revoked`, `role.assigned` |
| Authentication | `principal.authenticated`, `mfa.failed`, `session.created`, `session.revoked` |
| Secret lifecycle | `secret.read`, `secret.version.created`, `secret.rotated`, `secret.revoked` |
| Certificate/PKI | `certificate.issued`, `certificate.renewed`, `certificate.revoked` |
| HSM operations | `hsm.login`, `hsm.partition.changed`, `hsm.tamper.detected` |
| Recovery | `key.backup.created`, `key.restore.started`, `key.restore.completed` |
| Incident response | `incident.opened`, `incident.severity.changed`, `containment.applied`, `incident.closed` |

Normalized event names do not replace vendor event names. Keep both normalized event type and original event name so you can trace back to parsers, vendor semantics, and source records.

### Event categories and outcomes

Alongside event type, include category and outcome:

- Category: `identity`, `access`, `key_lifecycle`, `key_usage`, `policy`, `secret`, `certificate`, `hsm`, `recovery`.
- Outcome: `success`, `denied`, `failure`, `partial`, `unknown`.
- Reason: `policy_denied`, `invalid_state`, `provider_error`, `timeout`, `approval_missing`.
- Severity: `informational`, `low`, `medium`, `high`, `critical`.

Do not assign high severity simply because an event name contains `destroy`. Severity must depend on key type, environment, actor, context, and actual outcome.

## 6. Normalized audit event schema

An event useful for incident response must answer who, what, on which resource, when, where, under which request, and with what outcome.

Core fields:

| Field | Description |
|---|---|
| `event_id` | Unique ID of the source or normalized event |
| `event_type` | Normalized event name |
| `event_time` | Timestamp action occurred per source |
| `observed_time` | Timestamp collector observed event |
| `ingested_time` | Timestamp event was stored in pipeline |
| `source_system` | KMS, HSM, IAM, application, SIEM... |
| `source_event_id` | Vendor's original ID |
| `actor_id` | Authenticated principal/workload |
| `actor_type` | `human`, `service`, `workload`, `automation` |
| `action` | Executed operation |
| `resource_id` | Immutable key ID / secret ID / certificate ID |
| `resource_version` | Key/secret/certificate version |
| `tenant_id` | Tenant or namespace |
| `environment` | `dev`, `staging`, `production` |
| `request_id` | Service request ID |
| `trace_id` | Trace context if available |
| `correlation_id` | ID linking events of the same workflow |
| `outcome` | `success`, `denied`, `failure`, `unknown` |
| `reason_code` | Reason code |
| `source_ip` | Network origin if appropriate |
| `workload_id` | Service, pod, job, or device |
| `policy_version` | Policy version at decision time |
| `integrity_metadata` | Signature, hash, collector sequence, or provenance |

Not every source furnishes every field. Never fabricate missing values. Use `null`/`unknown` and retain raw source payloads so parsers can be improved later.

### Sample event

~~~~json
{
  "eventId": "evt-kms-9f21",
  "eventType": "key.decrypt",
  "eventTime": "2026-11-28T03:15:22.418Z",
  "observedTime": "2026-11-28T03:15:22.611Z",
  "sourceSystem": "kms-prod-eu",
  "sourceEventId": "provider-784120",
  "actor": {
    "id": "workload:payments-api",
    "type": "workload"
  },
  "resource": {
    "id": "key-payments-tenant-42",
    "version": "v7",
    "tenantId": "tenant-42",
    "environment": "production"
  },
  "action": "Decrypt",
  "requestId": "req-7b3a",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "correlationId": "rotation-job-2026-11-28-01",
  "outcome": "success",
  "reasonCode": null
}
~~~~

The sample event contains metadata only. Never add plaintext, key bytes, wrapped key blobs, passwords, access tokens, or full `Authorization` headers.

## 7. Correlation ID, request ID, trace ID, and incident ID

These IDs solve different problems:

| ID | Purpose | Scope |
|---|---|---|
| `event_id` | Identify one event | One record |
| `source_event_id` | Identify event at source system | One provider/source |
| `request_id` | Track one request or command | One request boundary |
| `trace_id` | Track distributed execution flow | One distributed trace |
| `correlation_id` | Link events of the same business workflow or operation | One workflow |
| `incident_id` | Link evidence, alerts, tasks, and response decisions | One incident |

Never use an incident ID as the correlation ID for every event. One incident can span thousands of workflows; workflows may occur before an incident is ever opened. Once an incident is created, the incident management platform can link discovered events/correlations to the `incident_id`.

### Correlation strategy

- Propagate `request_id` across service boundaries while semantics remain consistent.
- Propagate trace context via distributed tracing under your chosen standard.
- Generate dedicated `correlation_id` values for long-running workflows such as key rotation or destruction ceremonies.
- Preserve `source_event_id` for deduplication and traceability.
- When opening an incident, store the list of related event IDs, trace IDs, correlation IDs, and time ranges.
- Never allow callers to arbitrarily inject an `incident_id` into events without proper authority or workflow.
- Support many-to-many relationships: one event can relate to multiple incidents and one incident contains many events.

A correlation ID does not prove causal relationships among events. Still verify actor, resource, request context, and timing.

## 8. Timelines and time handling

Incident timelines typically combine events across systems with differing clocks. An event may have an `eventTime` of 10:00:05 while the collector receives it at 10:00:12; another system's clock may skew by 4 seconds.

Distinguish:

- Event time: when the source states the action happened.
- Observed time: when the collector received/observed it.
- Ingest time: when the pipeline stored the event.
- Processed time: when the detection engine evaluated the event.
- Decision time: when an analyst or automation took a decision.

Principles:

- Normalize timestamps to UTC for storage.
- Preserve original timestamps and timezone/source metadata.
- Synchronize clocks via NTP or trusted mechanisms.
- Measure and alert on clock skew.
- Never sort solely by ingest time.
- Use sequence numbers or provider operation IDs when needed.
- Flag timeline entries with untrustworthy timestamps.
- Never infer causality solely from adjacent timestamps.

An incident report should display both event time and ingest time when latency matters. For instance, HSM logs flushed after a device reconnects can reveal an observability gap during an outage.

## 9. Linking audit events to incident records

Incident records should reference original events/evidence rather than arbitrarily copying payloads and losing provenance.

An incident may store:

- Incident ID, title, severity, status, and owner.
- Detection rule or discovery source.
- First seen, last seen, and time range.
- Suspected actor/principal and workload.
- Related key/secret/certificate IDs.
- Tenant, environment, and business service.
- Event IDs and source event IDs.
- Trace/request/correlation IDs.
- Evidence object references and integrity hashes.
- Hypotheses, findings, and confidence.
- Containment/eradication/recovery actions.
- Approvals and change/incident decisions.
- Verification results and lessons learned.

The incident platform should store references into a separately access-controlled evidence store. Never turn tickets into dumping grounds for secrets, raw key material, memory dumps, or plaintext.

### Many-to-many relationships

A policy change event may pertain to both a compromise incident and a change-control incident. A compromise incident may involve multiple key versions and multiple services. Use an event-to-incident association table instead of mutating an immutable event after creation to stamp a single incident ID on it.

## 10. Incident lifecycle workflow

~~~~mermaid
flowchart TD
    A[Audit events from sources]
    B[Normalize and validate]
    C[Correlate and detect]
    D[Alert]
    E[Triage and open incident]
    F[Preserve evidence]
    G[Containment]
    H[Eradication and recovery]
    I[Validate and close]
    J[Lessons learned]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
~~~~

Stages:

1. **Prepare:** identify log sources, owners, access permissions, retention, and playbooks.
2. **Detect:** rules, anomalies, or reports produce signals.
3. **Triage:** verify context, false positives, severity, and scope.
4. **Preserve:** preserve raw logs, policy snapshots, and related evidence.
5. **Contain:** block affected credentials, sessions, key operations, or workloads.
6. **Eradicate:** remove persistence, compromised credentials, and malicious policies.
7. **Recover:** issue new keys/secrets, restore workloads, and verify data.
8. **Validate:** confirm detections, access controls, and key states have stabilized.
9. **Close:** document conclusions, impact, evidence, and remaining actions.
10. **Improve:** update policies, detection rules, inventory, and training.

Preservation and containment may proceed in parallel. When active exfiltration risk exists, containment may have to run immediately while collectors continue retaining evidence. Never delay urgent containment solely to finish a manual log export.

## 11. Detecting anomalies in key usage

An event becomes a meaningful signal only within baseline and context.

Patterns to detect:

- Sudden surge in decryption volume.
- Principal accessing multiple keys/tenants outside normal scope.
- Decryptions from new regions, IPs, or workloads.
- Encryption/decryption outside expected operating hours.
- Key used by a never-before-seen principal.
- Multiple consecutive access denials preceding a success.
- Unusual export/import or unwrap operations.
- Key usage rising after role grants or policy edits.
- Old key versions used after retirement.
- HSM logins or operator actions outside ceremonies.
- Secret read by multiple new workloads.
- Certificates or signing keys used outside owning service.

Baselines must account for deployments, batch schedules, seasonality, and business events. Never alert solely on absolute thresholds when workloads naturally have fluctuating traffic.

## 12. Detecting policy and privileged permission changes

Policy tampering can precede key usage by an attacker. Therefore, audits from IAM, KMS key policies, grants, and organizational guardrails must be correlated with key usage.

Sequences to correlate:

- Role assignment -> key policy change -> decrypt spike.
- Grant creation -> new principal -> key export attempt.
- MFA failure -> privileged session -> schedule deletion.
- CI/CD permission change -> secret read -> production deployment.
- HSM operator login -> partition policy change -> key operation.
- Break-glass activation -> destroy schedule -> cancel deletion.

Even legitimate policy changes require auditing actor, approval, change ticket, before/after diff, and rollout result. Never log only "policy updated"; retain a reference to the policy version or an integrity-protected canonical diff.

## 13. Analyzing key compromise incidents

When key compromise is suspected, the incident team must determine which keys were exposed, whether attackers could use them, and which data depends on them.

Classification:

| Compromise type | Primary investigation |
|---|---|
| API/KMS credential exposed | Principal, sessions, permissions, KMS calls, and token lifetimes |
| DEK exposed | Ciphertexts, objects, tenants, backups, and plaintext exposure |
| KEK exposed | Wrapped DEK inventory, unwrap operations, dependent DEKs, and rewrapping |
| Signing private key exposed | Signatures, certificates, tokens/JWTs, artifacts, and trust propagation |
| HMAC key exposed | Message authenticity, webhooks, replays, and shared consumers |
| HSM/KMS control plane compromised | Key policies, grants, admin actions, audit integrity, and key states |
| Recovery/escrow material exposed | Backups, recovery packages, trustee access, and restore activity |

### Dependency graph

~~~~mermaid
flowchart TD
    KMSCred[KMS credential]
    KEK[KEK version 4]
    DEK1[DEK tenant A]
    DEK2[DEK tenant B]
    C1[Ciphertext objects A]
    C2[Backup archive B]
    S[Signing key]
    T[Signed tokens]
    KMSCred --> KEK
    KEK --> DEK1 --> C1
    KEK --> DEK2 --> C2
    S --> T
~~~~

A compromised KMS credential does not automatically mean the raw KEK was exported. Check which operations the credential could call, whether policy allows export, whether the provider enforces non-exportability guarantees, and whether audits show unusual behavior. Distinguish ability to invoke operations from extraction of key material.

## 14. Evidence integrity and chain of custody

Evidence has investigative value only when you can explain where it came from, who collected it, when, whether it was altered, and who accessed it.

Controls:

- Keep original records immutable or append-only.
- Compute hashes at ingestion and verify at retrieval.
- Sign manifests or batch metadata with an independently protected signing key.
- Store source system, source event ID, collector identity, and ingest timestamp.
- Audit every export, read, copy, and transfer of evidence.
- Restrict delete/edit permissions on evidence.
- Separate SIEM operational permissions from evidence archive administration.
- Use WORM/immutable storage where aligned with retention.
- Protect evidence signing keys outside the blast radius of the investigated system.
- Document all log gaps or collector outages explicitly.

A hash proves data has not changed relative to the recorded digest; it does not prove the log-producing source is trustworthy. A signature likewise only proves data was signed by the corresponding key, not that the event itself is truthful. Authenticate sources, collectors, key custody, and ingestion paths.

### Chain of custody

An evidence transfer record should record:

- Evidence ID and incident ID.
- Source, source event range, and collection method.
- Collector/analyst identity.
- Collection start/end timestamps.
- Hash algorithm and digest.
- Storage location/reference.
- Handover party, recipient, and timestamp.
- Integrity verification outcome.
- Access purpose and authorization.

Never treat a CSV file sent over email as the sole evidence archive for a serious incident.

## 15. Protecting logs from leaking secrets

Audits must record enough detail for investigation without storing reusable secrets.

Never log:

- Raw DEKs, KEKs, private keys, or HSM PINs.
- Passwords, API keys, client secrets, and bearer tokens.
- Plaintext before/after decryption.
- Full `Authorization` headers.
- Secret manager response bodies.
- Wrapped key blobs if unnecessary and unassessed for sensitivity.
- Recovery shares or escrow packages.
- Unnecessary sensitive request contents.

May log:

- Immutable key ID/version.
- Secret ID/version without logging values.
- Operation name and outcome.
- Principal/workload ID.
- Tenant/resource ID per access policy.
- Provider operation ID.
- Policy version and reason code.
- Hashes or fingerprints specifically designed not to leak material and approved by policy.

Redaction must happen before events enter the log sink. Do not rely on dashboard masking if raw payloads were already stored elsewhere.

## 16. Detection rules and correlation logic

Detection rules should combine multiple sources rather than examining a single isolated event.

### Example: unusual decryption after privilege grant

~~~~text
WHEN
  IAM role assignment succeeds
AND
  the assigned role includes key.decrypt
AND
  a new principal uses that role on production keys
AND
  decrypt volume exceeds the principal baseline
WITHIN
  15 minutes
THEN
  create high-severity alert
  attach IAM event IDs and KMS decrypt event IDs
  include key IDs, principal ID, tenant IDs and source context
~~~~

### Example: destroy workflow bypassed

~~~~text
WHEN
  KMS reports ScheduleDeletion or Destroy
AND
  no matching approved destruction request exists
AND
  no authorized break-glass record exists
THEN
  create critical alert
  preserve KMS event, IAM policy snapshot and actor session
  notify key custodian and incident response
~~~~

### Example: key export attempt

~~~~text
WHEN
  key.export or private-key export is attempted
AND
  resource classification is non-exportable or production
THEN
  alert immediately
  correlate principal, role changes, source host and HSM/KMS audit
  preserve denied and successful attempts
~~~~

Event names are illustrative normalized labels. Production rules must match real event semantics and handle duplicates, late arrivals, and false positives. Denied operations must still be recorded because denied-then-success sequences can be highly significant.

## 17. SIEM and SOAR integration

SIEM centralizes collection, normalization, querying, correlation, and detection. SOAR orchestrates playbooks and response actions via connectors.

An integration flow:

~~~~mermaid
flowchart LR
    S1[KMS/HSM]
    S2[IAM/Secrets]
    S3[Application/CI]
    C[Collectors]
    N[Normalize and enrich]
    D[SIEM detection]
    I[Incident platform]
    O[SOAR playbook]
    A[Approved response]
    S1 --> C
    S2 --> C
    S3 --> C
    C --> N --> D --> I --> O --> A
~~~~

SIEM/SOAR can:

- Open incidents when detection rules trigger.
- Enrich principals with owner, workload, and environment.
- Enrich key IDs with purpose, tenant, key version, and dependencies.
- Build timelines and lists of related events.
- Open tasks for key owners or security approvers.
- Invoke approved containment actions.
- Track provider responses and verify post-action state.

Never let alerts autonomously destroy keys or delete evidence. Actions like disabling, revoking, rotating, or destroying can disrupt services or cause data loss; they require playbooks, scoping, approvals, and rollback policies. Read-only enrichment and evidence preservation can be automated first.

## 18. Playbook: unauthorized decrypt

When unauthorized or suspicious decryption is detected:

1. Open incident and attach KMS event IDs, principal, key ID/version, tenant, and request context.
2. Check whether actor is a user, service account, or workload; verify identity and session.
3. Correlate preceding IAM role/grant/policy changes.
4. Search for other decrypt operations by the same principal, key, and origin.
5. Inspect accessed objects/ciphertexts and business authorization.
6. Check whether plaintext could have left the trust boundary via application/network logs.
7. Preserve KMS, IAM, application, database, and network evidence.
8. Contain by revoking sessions/credentials or tightening operation permissions per incident decision.
9. If key material or credentials were compromised, create replacement keys/credentials and handle dependent data.
10. Verify the old principal/credential is denied and no active sessions remain.
11. Document scope, confidence, impact, and recovery decisions.

Do not conclude plaintext was exfiltrated from a single successful `Decrypt` call alone. Correlate with application, network egress, object access, and relevant telemetry.

## 19. Playbook: key policy or IAM tampering

When anomalous policy changes occur:

- Collect before/after policies, actor, session, and approval reference.
- Check change tickets and deployment pipelines.
- Identify newly granted action/resource scopes.
- Search for operations exercising the newly granted permissions.
- Compare policy version against approved baselines.
- Inspect grants, role inheritance, and organization guardrails.
- Preserve control-plane and identity-provider audits.
- Revert malicious policies through an approved change.
- Revoke potentially compromised sessions or credentials.
- Run access tests confirming unauthorized permissions are gone.
- Monitor to ensure attackers do not reinstate the policy.

Do not compare policy text superficially. Evaluate semantics of wildcards, conditions, inherited roles, grants, and explicit-deny precedence.

## 20. Playbook: secret leak in CI/CD

Secrets can leak via pipeline outputs, build artifacts, environment dumps, or compromised dependencies.

Investigate:

1. Identify pipeline run, commit, actor, and runner.
2. Identify injected secret ID/version without copying secret values into tickets.
3. Check log masking and artifact retention.
4. Determine whether the secret could have been downloaded or copied elsewhere.
5. Inspect downstream API usage after leak time.
6. Revoke the secret at its issuer per incident policy.
7. Issue a new version and update workloads.
8. Inspect tokens/sessions issued under the old secret.
9. Purge duplicate artifacts/caches/logs per retention and forensic policies.
10. Fix the pipeline to use workload identity or short-lived credentials.

Deleting a log line containing a secret does not replace revoking it. Assume a secret was copied if it appeared in output readable by unauthorized parties.

## 21. Containment, recovery, and the key lifecycle

Incident response may require multiple key lifecycle actions. Select actions based on compromise type and impact.

| Action | Purpose | What to verify |
|---|---|---|
| Revoke credential | Stop principal from authenticating further | Sessions, tokens, and consumers |
| Disable key | Prevent operations using the key | Impact on decrypt/unwrap and caches |
| Rotate secret | Replace API/database/client secret | Issuer and consumer rollout |
| Rekey | Generate new key material | Certificates, key registry, and consumers |
| Rewrap | Rewrap DEKs with a new KEK | All wrapped DEKs and backups |
| Re-encrypt | Re-encrypt data with new key/algorithm | Plaintext handling, integrity, and migration |
| Re-sign | Re-sign trusted data/artifacts | Content provenance and timestamps |
| Destroy | Destroy key material | Dependencies, retention, approval, and recovery |

Do not choose `destroy` merely because an incident is labeled "key compromise". Often you must disable/revoke first for containment, then preserve evidence and assess dependencies. If a raw DEK leaked, rewrapping the DEK is insufficient; generate a new DEK and re-encrypt data. If a KEK leaked, evaluate wrapped DEKs and unwrap permissions. If a signing key leaked, revoke certificate/token trust and inspect signatures created in the affected window.

## 22. Incident timeline and impact assessment

Timelines should distinguish verified events, hypotheses, and observability gaps.

Example:

| UTC time | Event | Source | Interpretation |
|---|---|---|---|
| 03:10:02 | Role granted Decrypt permission | IAM | New permission appeared |
| 03:12:18 | Workload logged in from new IP | Identity | Potentially anomalous session |
| 03:15:22 | Decrypt succeeded on key v7 | KMS | Operation requiring investigation |
| 03:15:24 | Object read | Storage | Potentially related payload |
| 03:16:01 | Egress increased | Network | Verify for exfiltration |
| 03:18:30 | Incident opened | Incident platform | Analyst began investigation |
| 03:20:10 | Session revoked | Identity | Containment |
| 03:22:45 | Decrypt denied | KMS | Evidence containment took effect |

Impact assessments must answer:

- Which keys and versions were impacted?
- Which operations succeeded and which were denied?
- How many tenants/objects/ciphertexts depend on them?
- Could data have been read or altered?
- Could keys have been exported or only invoked through provider APIs?
- Were backups, archives, replicas, and DR affected?
- Which certificates, tokens, signatures, or MACs require review?
- Which other credentials may have been compromised concurrently?
- Which time intervals have complete logs and which have gaps?

Clearly state confidence levels and telemetry limits. "No event seen" does not mean "did not happen" if log sources were interrupted.

## 23. Audit pipeline: reliability and failure handling

Audit pipelines can face log loss, duplicates, late events, out-of-order arrivals, schema drift, or collector compromise.

Design should incorporate:

- Durable buffering at collectors.
- At-least-once delivery and deduplication by source event ID.
- Sequence numbers or checkpoints to detect gaps.
- Backoff retries and dead-letter queues.
- Schema versioning and compatibility validation.
- Monitoring collector lag and ingestion gaps.
- Batch integrity verification.
- Backpressure and capacity planning.
- Quarantining unparseable events while preserving raw payloads.
- Reconciling provider event counts against SIEM ingest counts where APIs permit.

Exact-once end-to-end delivery is hard to guarantee. Practical designs handle at-least-once safely: duplicate arrivals neither open duplicate incidents nor re-run destructive actions.

### When the audit sink is down

Fail-open/fail-closed policies depend on the operation:

- For destruction, privileged policy edits, or key exports: usually block or pause if mandatory auditing cannot record.
- For critical decryption traffic: may require durable local buffering and urgent alerts rather than halting all requests, subject to risk acceptance.
- For HSM ceremonies: must have an approved alternate audit mechanism reconciled once systems recover.

Do not enforce one rigid fail-closed rule across all operations without weighing availability and threat model. Policy owners must approve the decision.

## 24. Enrichment and data minimization

Enrichment helps analysts understand events without querying numerous extra systems manually.

Enrichment can add:

- Principal owner, team, and workload identity.
- Key owner, key purpose, algorithm, and lifecycle state.
- Tenant classification and environment.
- Service criticality and dependency graph.
- Change ticket, deployment version, and maintenance window.
- Usage baseline and expected region.
- Verified provider account, region, and resource tags.

Enrich only from authoritative sources. If tags or owner metadata are caller-supplied, flag them as untrusted input.

Data minimization:

- Collect only payloads required for security monitoring.
- Redact secrets before ingestion.
- Limit PII and retention to purpose.
- Enforce role-based access per incident role.
- Audit all accesses to sensitive evidence.
- Maintain legal hold and deletion processes.
- Separate operational logs from forensic evidence.

## 25. Java 17: normalizing audit events

The following example models event metadata and basic validation. It logs neither secrets nor key material.

~~~~java
import java.time.Instant;
import java.util.Objects;

public record KeyAuditEvent(
        String eventId,
        String eventType,
        Instant eventTime,
        Instant observedTime,
        String sourceSystem,
        String sourceEventId,
        String actorId,
        String action,
        String keyId,
        String keyVersion,
        String tenantId,
        String requestId,
        String correlationId,
        String outcome,
        String reasonCode,
        boolean timestampOrderAnomaly
) {
    public KeyAuditEvent {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(eventType);
        Objects.requireNonNull(eventTime);
        Objects.requireNonNull(observedTime);
        Objects.requireNonNull(sourceSystem);
        Objects.requireNonNull(sourceEventId);
        Objects.requireNonNull(actorId);
        Objects.requireNonNull(action);
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(keyVersion);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(outcome);

        if (eventId.isBlank() || keyId.isBlank()
                || sourceEventId.isBlank()) {
            throw new IllegalArgumentException(
                    "Required audit identifiers are missing"
            );
        }

        // Preserve the event while making a suspicious timestamp order explicit.
        timestampOrderAnomaly = observedTime.isBefore(eventTime);
    }
}
~~~~

This example shows identifier and timestamp fields. Production parsers must preserve raw original events, schema versions, collector identities, source signatures/hashes, and extension fields. Implausible timestamps should not drop the event; preserve the event with a quality flag so timelines do not treat it as an authoritative anchor.

## 26. Java 17: linking events to incidents

The following example constructs a link record between an event and an incident. It does not conclude the event proves compromise; linking decisions must come from authorized analysts or detection workflows.

~~~~java
import java.time.Instant;
import java.util.Objects;

public record IncidentEventLink(
        String incidentId,
        String eventId,
        String relation,
        String linkedBy,
        Instant linkedAt,
        String rationale
) {
    public IncidentEventLink {
        Objects.requireNonNull(incidentId);
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(relation);
        Objects.requireNonNull(linkedBy);
        Objects.requireNonNull(linkedAt);
        Objects.requireNonNull(rationale);

        if (incidentId.isBlank() || eventId.isBlank()
                || linkedBy.isBlank() || rationale.isBlank()) {
            throw new IllegalArgumentException(
                    "Incident link metadata is incomplete"
            );
        }
    }
}
~~~~

An event may link to an incident under various relations such as `trigger`, `context`, `containment`, `recovery`, or `evidence`. Record the rationale and the actor creating the link so later analysts understand why the event was attached to the case.

Never mutate an original event to inject an incident ID. Links should be separate records, audited, and updatable as investigations progress.

## 27. Detection testing and incident exercises

Testing must prove the pipeline preserves events, correlates accurately, and supports response.

| Test | Scenario | Expected result |
|---|---|---|
| Normal decrypt | Valid workload uses key within baseline | No false incident created |
| Decrypt spike | Usage exceeds baseline | Alert includes event IDs and key context |
| New role then decrypt | Role newly granted before unusual operation | Correlation catches sequence |
| Unauthorized destroy | Unapproved destroy | Critical alert and evidence preservation |
| Secret leak | Secret appears in CI logs | Alert, issuer revocation workflow, and consumer inventory |
| Duplicate event | Source event resent | Deduplicated, no duplicate incident opened |
| Late event | Event arrives late | Timeline updated while retaining event time |
| Clock skew | Source clock drifted | Timestamp quality flag raised |
| Missing sequence | Collector drops batch | Ingestion gap alert |
| Parser failure | Unsupported new schema | Raw event held in quarantine |
| Evidence tampering | Digest mismatch | Integrity alert and original preserved |
| SIEM outage | Collector cannot deliver | Buffer, lag alert, and reconciliation |
| Incident link | Analyst attaches event to case | Link includes actor, rationale, and timestamp |
| Revoke verification | Credential revoked | Old operations denied |
| Key rewrap | KEK compromise response | Wrapped DEK inventory reconciled |
| False positive | Valid batch job raises usage | Analyst has context to close alert |
| Break-glass | Valid emergency action | Approval, TTL, and post-review present |
| Log redaction | Event contains test token | Token stripped before storage |
| Restore exercise | Audit archive restored | Integrity and provenance remain verifiable |
| Incident closure | Full evidence and actions | Closure record includes findings and residual risk |

Conduct tabletop exercises involving KMS/HSM, IAM, application, incident response, and data owners. Do not test rules solely against sample JSON; test the entire path from provider logs to incident timelines and evidence archives.

## 28. Metrics and operational dashboards

Useful metrics:

- Audit event volume by source and event type.
- Ingestion lag and collector availability.
- Count of sequence gaps or event parse failures.
- Duplicate and late-arrival event rates.
- Key operation counts by principal, tenant, and key version.
- Count of policy changes and privileged actions.
- Alert counts by rule, severity, and false-positive rate.
- Mean time to detect (MTTD).
- Mean time to acknowledge/respond (MTTA/MTTR per organizational definitions).
- Time from alert to incident creation.
- Time to preserve evidence and achieve containment.
- Count of incidents involving key compromise.
- Count of credentials/keys without assigned owners.
- Count of key lifecycle operations lacking correlation IDs.
- Count of incidents missing event references or evidence integrity checks.

Dashboards should support drilling down from an incident to events, source payloads, actors, key versions, and timelines. Restrict access by role; never display secret values just for investigative convenience.

## 29. Real-world scenarios

### Scenario A: Anomalous decryption across multiple tenants

SIEM detects a new workload calling `Decrypt` on keys across multiple tenants in a short span. KMS audits provide key IDs/versions and request IDs; IAM logs show a role was just granted; application logs show an un-ticketed deployment.

Responders open an incident and stitch events by principal, time range, and trace/request IDs. They preserve IAM policy snapshots, KMS source events, deployment records, and network telemetry. Upon confirming workload credentials were leaked, responders revoke the identity/session, restrict key access, assess ciphertexts, and issue new credentials. If DEKs or KEKs were exposed, separate re-encryption/rewrap plans are built per dependencies.

### Scenario B: Unapproved schedule deletion

KMS logs `ScheduleDeletion` for a production KEK. Detection rules find no matching request ID in the destruction workflow. The incident platform opens a critical incident attaching the KMS event, actor session, key policy snapshot, and dependency graph.

The executor is blocked via IAM guardrails; key custodians verify provider state and cancel deletion if the provider still permits it. Investigation reveals a temporary role was granted outside change processes. Security revokes the role, audits other potentially affected keys, and reviews all policy changes and sessions.

### Scenario C: Secret appearing in a CI artifact

A pipeline uploads an artifact containing an environment dump. A secret scanner spots an API token pattern. Secret manager audits show the secret version was read by a build identity; provider logs show the token used from a source IP outside runner ranges.

The incident links pipeline run, artifact digest, secret version, issuer API calls, and identity events. Operations revokes the token at the issuer, updates the secret manager, redeploys consumers, and audits requests within the exposure window. The artifact is quarantined and handled under evidence/retention policies.

### Scenario D: HSM tamper alarm

An HSM emits a tamper alarm and changes state per device semantics. The audit event is correlated with operator logins, facility access, and nearby key usage. The incident team preserves device logs, custody records, and access control evidence while applying containment per vendor runbooks.

Do not reboot or re-enroll the device before identifying evidence to preserve and assessing impact on key material. Recovery requires coordination across HSM custodians, security, backup owners, and business owners.

## 30. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Collecting only application logs | Missing provider/IAM evidence | Collect across multiple control planes and data planes |
| Using one ID for everything | Wrong correlation | Separate event, request, trace, workflow, and incident IDs |
| Sorting timelines by ingest time | Wrong event ordering | Use event time, observed time, and sequences |
| Mutating raw events upon opening incidents | Loss of provenance | Create separate incident-event links |
| Logging raw secrets | Creates new leakage points | Redact prior to ingest |
| Hashing logs without authenticating sources | Cannot prove origin | Protect sources, collectors, and signing keys |
| Alerts auto-destroying keys | Data loss or outages | Require approvals and controlled playbooks |
| Ignoring duplicates | Opens duplicate incidents or repeats actions | Idempotency and deduplication |
| Not detecting ingestion gaps | Investigations miss events | Sequences/checkpoints and gap alerts |
| Treating every decrypt as compromise | High false positives | Baselines and business context |
| Lacking key dependency inventory | Incomplete response scoping | Key lineage and dependency graphs |
| Closing incidents after merely revoking tokens | Misses persistence or data exposure | Verify containment and impact assessment |

## 31. Implementation checklist

### Audit collection

- [ ] KMS/HSM, IAM, secret manager, PKI, and applications have explicit audit sources.
- [ ] Source event IDs and raw payloads are preserved.
- [ ] Schema versioning and event taxonomy exist.
- [ ] Event time, observed time, and ingest time are recorded.
- [ ] Principal, action, resource ID/version, tenant, and outcome are present.
- [ ] Request/trace/correlation IDs present where provided by sources.
- [ ] Monitoring tracks collector lag, duplicates, and sequence gaps.

### Correlation and incidents

- [ ] Correlation IDs propagate across workflows.
- [ ] Incident records reference event/evidence IDs.
- [ ] Timelines distinguish event time and ingest time.
- [ ] Enrichment draws from owners, workloads, key inventory, and policy versions.
- [ ] Detection rules inspect policy changes and key usage together.
- [ ] Playbooks exist for unauthorized decrypt, key compromise, secret leak, and destroy bypass.
- [ ] SIEM/SOAR never autonomously run destructive actions outside policy.

### Evidence and response

- [ ] Logs exclude key material, passwords, tokens, or plaintext.
- [ ] Evidence has appropriate hashes/signatures/provenance.
- [ ] Chain of custody records actors, timestamps, and transfers.
- [ ] Evidence archive has access controls and retention.
- [ ] Containment is verified via negative tests.
- [ ] Dependency graphs guide key compromise scoping.
- [ ] Incident closure documents findings, impact, confidence, and residual risk.
- [ ] Lessons learned update policies, inventory, and detections.

## 32. Self-check questions

**1. How does an audit event differ from an incident?**

An audit event records a single action; an incident is a security event managed and investigated under response procedures.

**2. Does an alert prove a compromise?**

No. An alert is a signal requiring triage and verification with context/evidence.

**3. Why is source event ID needed?**

To trace back to the original event and deduplicate when pipelines redeliver.

**4. How does request ID differ from trace ID?**

A request ID identifies a request boundary; a trace ID tracks a distributed flow across multiple services.

**5. Does a correlation ID prove causality?**

No. It groups events by workflow; analysts must still verify context and ordering.

**6. Should an incident ID replace correlation ID?**

No. An incident may contain many workflows; an event may link to multiple incidents.

**7. Why keep both event time and ingest time?**

To handle clock skew, late arrivals, and measure pipeline latency.

**8. What should KMS audits record?**

Principal, operation, key ID/version, tenant, outcome, request/provider event ID, and timestamps.

**9. Should audits log plaintext or key bytes to ease investigation?**

No. Log only essential metadata and keep secrets out of logs.

**10. Does hashing logs prove the event's origin?**

No. Hashing proves content matches a digest; you must authenticate sources, collectors, and provenance.

**11. What does chain of custody record?**

Who collected it, method, timestamps, hashes, storage location, and all handovers/accesses.

**12. Why audit IAM policy changes alongside KMS usage?**

Policy changes can grant access before a principal uses a key; correlation exposes the chain of actions.

**13. Does a successful Decrypt prove data was exfiltrated?**

No. Additional application, storage, and network evidence is required.

**14. When key compromise is detected, should you immediately destroy the key?**

Not by default. Contain first, preserve evidence, assess dependencies, and choose appropriate disable/revoke/rekey/rewrap/re-encrypt actions.

**15. Why preserve original raw events?**

To verify parsers, provenance, and reinterpretation if normalized schemas change.

**16. What issue does at-least-once delivery create?**

Events can arrive repeatedly; deduplication and idempotent incident workflows are required.

**17. Should SIEM/SOAR auto-destroy keys upon alerts?**

No, not without clear policies, scopes, and approvals; prioritize automated enrichment and evidence preservation.

**18. When the audit sink goes down, must all key operations halt?**

There is no single universal answer. Evaluate operation criticality, durable buffering, risk acceptance, and fail-open/fail-closed policies.

**19. What must incident closure contain?**

Findings, timeline, impact, evidence references, containment/recovery verification, confidence, and residual risk.

**20. When is linking audits to incidents considered effective?**

When analysts can trace original events, actors, resources, timelines, dependencies, and response actions with verified integrity inside a repeatable process.

## 33. References

- NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management.
- NIST SP 800-92 — Guide to Computer Security Log Management.
- NIST SP 800-86 — Guide to Integrating Forensic Techniques into Incident Response.
- NIST SP 800-53 Rev. 5 — Security and Privacy Controls, especially Audit and Accountability (AU) and Incident Response (IR).
- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management.
- RFC 5424 — The Syslog Protocol.
- W3C Trace Context — standard for propagating trace context in distributed systems.
- Audit logging, key lifecycle, IAM, and incident response documentation of your deployed KMS/HSM/secret manager.
- Internal policies on evidence retention, privacy, legal hold, incident severity, and chain of custody.
