# Key rotated event

In the **Auditing and monitoring** chapter of module SECURITY_KEY_MANAGEMENT_FUNDAMENTALS, this lesson explains the key rotation event (`key rotated event`), the data to record, and how to monitor after a key is rotated. Rotation may occur automatically on a schedule, manually by an operator, or in response to an incident. A reliable rotation event confirms which key version has taken effect, who or which system initiated it, whether the rotation succeeded, and whether workloads have switched over to the new version.

## 1. What is a Key rotated event?

A **Key rotated event** is an audit record or message indicating that a cryptographic key has undergone a successful rotation, or that a new key version has been generated and placed into active use according to the semantics of the key management system.

This event is typically emitted by a KMS, HSM, key management service, or a lifecycle-managing control plane. It can be routed to audit logs, an event bus, a SIEM, monitoring systems, or automated workflows so dependent components know to update.

A useful key rotated event must answer:

- Which key was rotated?
- How are the old and new versions identified?
- When did the rotation complete?
- Who or which component initiated it?
- Was the trigger an automated schedule, manual operation, policy, or incident?
- Did algorithm, key type, and purpose change?
- Is the new key version active yet?
- What follow-up actions do consumers need to take?
- Can the event be verified as originating from a trusted source?

The event contains no key material, private keys, secret bytes, passwords, or plaintext. It carries only the metadata needed for auditing and lifecycle coordination.

## 2. Distinguishing rotation events from related events

A rotation workflow often generates multiple events. Not every event containing the word "rotation" should be treated as proof that the new key is already in use.

| Event or state | Meaning | Proves rotation completed? |
|---|---|---|
| Rotation scheduled | Rotation schedule has been configured | No |
| Rotation enabled | Automatic rotation policy has been enabled | No |
| Rotation requested/started | A rotation request or workflow has begun | No |
| Key version created | A new key version was created | Not necessarily; must verify whether version is active |
| Key rotated | Rotation completed per KMS/HSM semantics | Yes, within the defined scope |
| Rotation failed | Rotation process failed | No |
| Key version activated | New version selected for new operations | May be the completion step depending on platform |
| Old version disabled/retired | Old version ceased being used per policy | Does not by itself prove all consumers switched |
| Old key destroyed | Old key material destroyed per procedure | Not a rotation event; a separate destruction event |

Some platforms emit a single event upon rotation completion; others emit multiple events step by step. When normalizing, preserve the original event type and map clearly to internal states, avoiding turning a `rotation.started` event into `key.rotated`.

## 3. Why audit key rotation?

Rotation changes the state or version of cryptographic assets. Without recording and monitoring it, organizations struggle to prove keys rotate on schedule, detect unauthorized changes, and diagnose why applications can no longer decrypt data.

Auditing key rotation supports:

- Proving keys rotate according to cryptoperiod and policy.
- Detecting manual rotations outside change windows or without approvals.
- Tracking newly created and activated key versions.
- Detecting failed, delayed, or unconfirmed rotations.
- Identifying workloads still using old versions.
- Investigating key compromises or anomalous changes.
- Reconciling KMS/HSM audits with deployments, incidents, and change management.
- Demonstrating controls during internal audits or compliance assessments.

A rotation event is one part of the audit trail. It does not replace inventory, key policies, change records, application telemetry, or post-rotation data verification evidence.

## 4. Rotation types and event semantics

The meaning of `key.rotated` depends on key type and management model:

| Rotation type | What changes | What the event must describe |
|---|---|---|
| Automatic symmetric key rotation | KMS creates a new key material version under an existing logical key | Logical key ID, new version, automatic trigger, and effective time |
| Manual key replacement | Create new key resource and update alias or config to point to new key | Old/new key ID, cutover, alias mapping, and consumers |
| KEK rotation | Replace the key used to wrap DEKs | New KEK version and rewrap status of wrapped DEKs |
| DEK rotation | Create a new DEK for data or a data scope | DEK version, data scope, and re-encryption status |
| HMAC/signing key rotation | Replace secret or signing key pair | New key ID/version, consumer updates, and overlap window |
| TLS certificate/key rotation | Replace key pair, certificate, or both | Key version, certificate serial/fingerprint, and endpoint rollout |
| CA key rollover | Replace CA key and possibly trust chain | Ceremony, issuer, trust anchor transition, and certificate scope |

In some KMS implementations, the logical key ID stays unchanged across rotations and the service automatically selects the proper key material version when decrypting old ciphertexts. In other systems, rotation creates a new resource and applications must update the key ID or alias. Therefore, the event schema must distinguish `logical_key_id`, `key_resource_id`, and `key_version_id` where the platform uses those concepts.

## 5. Rotation does not mean re-encryption or destruction

Rotation normally causes new operations to use the new key version. It does not mean all previously encrypted data has been re-encrypted.

- With some KMS platforms, old ciphertext continues to be decrypted using older key material versions stored under the same logical key.
- With envelope encryption, rotating a KEK may require only rewrapping DEKs; data ciphertext does not necessarily change.
- Rotating a DEK may require re-encrypting data or creating a new object version.
- Rotating a signing key requires consumers to obtain the new public key or secret version; old signatures may still require verification per policy.
- Old key versions may need to be retained to decrypt or verify historical data.

Consequently, a `key.rotated` event must accurately state its completion scope. If only new key material was generated, it should not claim data was re-encrypted. If only the KEK rotated, it should not state DEKs or ciphertexts changed.

Rotation, retirement, revocation, disabling, and destruction are distinct states/events. Destroying an old key too early can render historical data undecryptable; keeping an old key active indefinitely increases attack surface.

## 6. Rotation event lifecycle

A general workflow may contain the following stages:

1. **Scheduled:** policy determines rotation timing or condition.
2. **Requested:** operator, automation, or incident workflow requests rotation.
3. **Started:** KMS/HSM begins the operation.
4. **Created:** new key material/version is generated or imported per policy.
5. **Activated:** new version is selected for new operations.
6. **Published:** system emits event confirming rotation.
7. **Consumer migration:** applications, services, or partners update references.
8. **Verified:** test sign/verify, encrypt/decrypt, or unwrap with the new version.
9. **Old version retired:** old version is restricted or shifted to decrypt-only/verify-only if needed.
10. **Destroyed:** old key material is destroyed once dependencies and retention expire.

Not every product emits a separate event for every stage. Monitoring systems should distinguish states directly reported by the source from states inferred from internal workflows.

~~~mermaid
flowchart TD
    A[Rotation policy or request] --> B[Rotation started]
    B --> C[New key version created]
    C --> D[New version activated]
    D --> E[Key rotated event published]
    E --> F[Consumer migration]
    F --> G[Verify new version]
    G --> H[Old version retired]
    H --> I[Retention/dependency check]
    I --> J[Old material destroyed when eligible]
~~~

If rotation fails at any step, emit a separate failure event, keep key state unambiguous, and trigger remediation workflows. Never emit a successful `key.rotated` merely because the request was accepted.

## 7. Data fields recommended in a key rotated event

Events should use a versioned schema and contain enough metadata for investigation, correlation, and automated handling:

| Field | Purpose | Example |
|---|---|---|
| event_id | Unique event identifier | UUID |
| event_type | Normalized event type | key.rotated |
| event_version | Schema version | 1 |
| occurred_at | Time rotation occurred at source | UTC timestamp |
| published_at | Time event was emitted | UTC timestamp |
| source | Event-emitting system | kms-prod-a |
| actor | Initiating principal or service | rotation-scheduler |
| request_id | KMS/HSM request ID | request reference |
| correlation_id | Link to incident/change/workflow | CHG-20481 |
| logical_key_id | Logical key identifier | orders-kek |
| key_resource_id | KMS/HSM resource ID | resource reference |
| old_version_id | Old version | version-17 |
| new_version_id | New version | version-18 |
| rotation_trigger | Reason/trigger | scheduled, manual, compromise |
| status | Outcome | succeeded |
| effective_at | Time new version takes effect | UTC timestamp |
| algorithm/key_type | Algorithm and key type | AES-256, symmetric |
| purpose | Purpose of key | envelope-kek |
| environment/region | Deployment scope | production / region-a |
| approval_ref | Approval reference if applicable | approval ID |

Not every source supplies old/new version IDs or effective times. Normalized schemas should allow optional fields, explicitly distinguish source-provided fields from internally inferred fields, and never fabricate version IDs if the KMS does not expose them.

Sensitive metadata fields such as principal, key ID, and context still require read access controls even though they are not key material. Never place raw keys, private keys, secrets, passwords, plaintext, or wrapped key bytes in the event.

## 8. Normalized event example

The JSON below illustrates a normalized event for a successful KEK rotation:

~~~json
{
  "event_id": "8f2c2f7d-9b15-4db8-8f1a-0f3c5f9e2a10",
  "event_type": "key.rotated",
  "event_version": 1,
  "occurred_at": "2026-11-28T03:15:22Z",
  "published_at": "2026-11-28T03:15:23Z",
  "source": "kms-prod-a",
  "actor": {
    "type": "service",
    "id": "rotation-scheduler"
  },
  "request_id": "req-7c1a",
  "correlation_id": "CHG-20481",
  "key": {
    "logical_key_id": "orders-kek-prod",
    "resource_id": "key-resource-91",
    "old_version_id": "version-17",
    "new_version_id": "version-18",
    "algorithm": "AES-256",
    "purpose": "envelope-kek"
  },
  "rotation": {
    "trigger": "scheduled",
    "status": "succeeded",
    "effective_at": "2026-11-28T03:15:22Z"
  },
  "scope": {
    "environment": "production",
    "region": "region-a"
  },
  "approval_ref": "approval-381"
}
~~~

Values in the example are fictional to illustrate the schema. Production events must come from real audit sources, preserve original source timestamps and IDs, and clearly document field mappings if normalization renames fields.

## 9. Event sources and evidence trustworthiness

Event sources may include:

- KMS audit logs or native event streams.
- HSM audit logs or security appliances.
- Internal key management controllers.
- Rotation orchestrators.
- Certificate lifecycle managers.
- Secret managers or signing services.

Prefer events emitted by the system performing the rotation, or audit records signed/authenticated by the control plane. An application self-reporting "rotated" is insufficient as independent evidence if the application itself could be compromised.

When combining multiple sources:

1. Preserve original raw events in a controlled audit store.
2. Normalize into a common schema for SIEM/event bus.
3. Record source, receipt time, and mapping version.
4. Correlate using request ID, key ID, and correlation ID.
5. Never alter raw evidence when enriching metadata.

Event buses and pipelines must authenticate producers, encrypt in transit, restrict publish/subscribe permissions, and protect against tampering. Consumers must not trust a message merely because its `event_type` is `key.rotated`; verify source and integrity per platform mechanisms.

## 10. Audit events, notifications, and state changes

These three concepts serve different purposes:

- **Audit event:** evidence that an action occurred, who performed it, and the outcome.
- **Notification:** a message prompting humans or systems to act, which may be retried or delivered multiple times.
- **Current state:** the current state of the key in the KMS/inventory.

A notification can be delayed or duplicated; current state may have changed after the event was emitted. Audit events are historical evidence and must be retained per retention policy. Do not use notifications as a substitute for audit logs, nor infer current state solely from a stale message.

For instance, a consumer receives `key.rotated`, but the key was subsequently disabled due to an incident. Before acting, the consumer should query current state or verify appropriate event sequence, rather than automatically activating a key solely from a notification.

## 11. Audit logging and preserving integrity

Audit logs must allow reconstructing action sequences and proving records were not arbitrarily altered:

- Write append-only or store in systems with tamper-resistance controls.
- Synchronize time and preserve UTC timestamps with time-source provenance.
- Restrict write, delete, and retention-change permissions.
- Separate key administration permissions from audit log administration permissions.
- Protect logs with encryption and access control.
- Use hash chaining, digital signatures, or tamper-evident mechanisms where high assurance is required.
- Send copies to an independent administrative domain to reduce the risk of attackers erasing traces alongside the source system.
- Monitor for log loss, ingestion lag, and sequence gaps where supported by the source.

Not every event pipeline needs a custom hash chain. Evaluated audit services with built-in integrity controls can be used. What matters is defining the threat model, retention, administrative separation, and how missing or altered logs are detected.

## 12. Event delivery: duplicates, delays, and ordering

Event buses commonly deliver messages with at-least-once semantics; consumers may receive the same event multiple times. Systems may also deliver late or without global ordering guarantees.

Consumers must:

- Use `event_id` to deduplicate.
- Process idempotently: receiving the same event again must not trigger another rotation or corrupt state.
- Inspect `occurred_at`, `published_at`, and source sequence numbers if available.
- Never assume arrival order equals occurrence order.
- Route invalid or unprocessable events to a dead-letter queue per policy.
- Retry with backoff and limits, avoiding unbounded retries that cause load storms.
- Monitor dropped, delayed, or unacknowledged events.

If an event for version 19 arrives before version 18, consumers should use version sequence or query current state to handle it. Never regress key state to an older version merely because an older event arrived late.

## 13. Post-rotation monitoring

A successful rotation at the KMS does not guarantee all applications have switched over. Monitoring must watch both the key service and consumers.

Useful metrics and signals:

- Successful/failed rotations by key, purpose, and environment.
- Time from request to activation and from activation to event publication.
- Count of keys overdue for rotation or missing scheduled confirmation events.
- Count of workloads still calling old key versions.
- Decrypt/unwrap failure rate after cutover.
- Count of signature verification failures after signing key rotation.
- Count of endpoints still presenting old certificate/key versions.
- Count of consumers that have not acknowledged the event.
- Count of delayed, duplicate, rejected, or dead-lettered events.
- Count of operations on old keys after expected retirement time.

Monitoring must have baselines. Rotating a key group once a quarter may be normal; the same key rotating multiple times within minutes may signal buggy automation or unauthorized activity.

## 14. Essential alerts

Alerts should tie to impact and remediation actions:

| Condition | Suggested severity | Action |
|---|---|---|
| Rotation fails for critical production key | High/Critical depending on dependencies | Inspect KMS/HSM, quotas, policies, and version state |
| Manual rotation outside change window | High | Verify actor, approval, and incident |
| Rotation by unauthorized principal | Critical | Isolate permissions, investigate credentials and key state |
| Missing rotation event past expected schedule | Medium/High | Check scheduler, event source, and key inventory |
| Event missing required old/new version or request ID | Medium | Check schema/source mapping |
| Consumer not updated after cutover | High if service impacted | Contact owner, check rollout and dependencies |
| Spike in decrypt/sign failures after rotation | High | Check key mapping, provider, version, and data migration |
| Old key still used after retirement | High | Identify remaining consumers, evaluate blocking |
| Delayed or lost events in pipeline | Medium/High | Check ingest, queues, subscriptions, and audit sources |
| Unusually frequent rotations | High | Check automation loops or unauthorized activity |

Do not turn every event into an incident alert. Use dashboards and logs for routine events, and fire alerts only on anomalous conditions or policy violations. Every alert needs an owner, severity, runbook, and closure criteria.

## 15. Correlation with changes, incidents, and key inventory

Key rotated events should correlate with other systems:

- **Change management:** change ID, approver, deployment window, and rollback plan.
- **Incident management:** incident ID when rotation stems from compromise or emergency response.
- **Key inventory:** owner, purpose, cryptoperiod, dependencies, and version state.
- **Deployment pipeline:** release ID, workload rollout, and configuration version.
- **KMS/HSM audit:** request ID, actor, operation, and key state.
- **Application telemetry:** actual key ID/version used by consumers.

Correlation IDs help answer a chain of questions: who requested the rotation, which version the KMS created, when the event was emitted, which applications received the event, which consumers migrated successfully, and where the old version is still being called.

Do not embed secrets inside correlation IDs or change tickets. Use reference identifiers only.

## 16. Tracking consumers and dependencies

After rotation, owners must know which components use the key:

- Applications encrypting/decrypting data.
- Services wrapping/unwrapping DEKs.
- Backup and restore systems.
- TLS endpoints or mTLS clients.
- JWT issuers and verifiers.
- Webhook senders/receivers.
- Certificate validators, trust stores, or PKI components.
- Batch jobs, data pipelines, and archive systems.

A good key inventory stores owners and consumer lists. When an event arrives, workflows can notify owners, create version-update tasks, and wait for confirmation. Automation must rely on trusted dependency lists rather than broadcasting secrets or key material to every subscriber.

For new key versions, verify consumers use the right key ID/version. For logical key IDs auto-rotated within KMS, consumers may not need to change IDs, yet decrypt/sign behavior and policies still require verification. The event schema should clarify whether consumer action is required.

## 17. Example: KEK rotation in envelope encryption

Suppose an application stores data encrypted with DEKs, and DEKs are wrapped by a KEK in KMS. When the KEK rotates:

1. KMS creates a new key material version for the KEK or a new KEK resource.
2. KMS confirms the new version is active for wrap operations.
3. KMS emits a key rotated event containing key ID and new version.
4. Event consumer verifies source, deduplicates, and looks up inventory.
5. Workflow identifies which wrapped DEKs need rewrapping per KMS semantics.
6. Application or KMS performs rewrapping with the new version.
7. Test DEK unwrapping and sample data decryption.
8. Monitor decryption errors and operations still calling the old KEK.
9. Retain the old version for decryption as long as dependencies/retention require.
10. Destroy the old version only after verifying no ciphertexts or backups still require it.

If the KMS natively manages multiple material versions under one logical key and automatically selects old versions during decryption, rewrapping may be unnecessary. If replacing with a new key resource, each DEK may need rewrapping or wrapped key metadata updates. The event must accurately reflect the strategy executed.

## 18. Example: signing key rotation

A service issues JWTs using an asymmetric private key:

1. Generate a new key pair in an HSM or KMS.
2. Assign a new key ID (`kid`) and publish the corresponding public key via JWKS.
3. Switch the issuer to sign new tokens with the new private key.
4. Verifiers fetch the new public key and accept tokens per policy.
5. Emit a key rotated event linking old/new key IDs, actor, change ID, and cutover timestamp.
6. Monitor token verification failures and verifier caches.
7. Retain the old public key in JWKS until old tokens expire and retention permits.
8. Disable or retire the old private key per policy.
9. Destroy the old private key when no longer legitimately required.

For HMAC JWTs, both issuer and verifiers need the secret. Rotation must distribute the new secret securely to all verifiers with a key ID/version and a bounded overlap window. Never send raw secrets inside key rotated events.

## 19. Detecting anomalous rotations

Signals warranting investigation:

- Rotation performed by a user or service account not on the allowlist.
- Rotation occurring outside change windows without an incident.
- Multiple critical keys rotated simultaneously in an unusual pattern.
- Key rotated continuously due to scheduler loops or automation bugs.
- New key version has an algorithm, key size, or purpose violating policy.
- Rotation occurring immediately before or after a burst of failed decrypt/export attempts.
- Actor creates a new version and modifies policy/grants to grant themselves access.
- Unauthenticated event source or request ID missing from audit logs.
- Missing event while current key state shows version changed.
- Rotation event emitted while KMS state does not reflect the new version.

When detected, verify events against original audit sources and query KMS/HSM state. Do not trust event bus messages alone. If actor compromise is suspected, revoke credentials and inspect other operations in the same time window.

## 20. Handling failed rotations

Rotations can fail due to quotas, permissions, KMS/HSM outages, key state, provider limits, policy conflicts, or automation bugs. Systems must emit failure events containing enough detail for investigation without exposing sensitive data.

A failure event should record:

- Current key ID/version.
- Rotation request ID and trigger.
- Actor/automation identity.
- Start and end timestamps.
- Error category/code and retryability.
- Failed step: create, activate, publish, or consumer migration.
- Key state after failure.
- Incident/change correlation ID.

Do not retry blindly if operation idempotency is unknown. If a new version was already created but event publication failed, retries can inspect current state and republish the corresponding event rather than creating extra key versions. Separate rotation operation errors from event delivery errors.

## 21. Consumers handling key rotated events safely

A consumer should execute:

1. Authenticate event source and validate schema version.
2. Validate event ID, event type, key ID, and status.
3. Deduplicate by `event_id`.
4. Verify the event targets a key owned or depended upon by the consumer.
5. Verify correlation/change/incident references if required by policy.
6. Query current key state if events are delayed, missing versions, or out of order.
7. Perform only allowlisted actions, such as refreshing public key caches or scheduling rewrap.
8. Never automatically export keys or alter policies solely upon receiving an event.
9. Record processing result and acknowledge upon completion.
10. Route failures to monitored retry/dead-letter workflows.

Consumers require idempotency. If the same event is redelivered, it must not generate new key versions or repeat rewraps unexpectedly. For data operations, maintain processing state and appropriate transaction boundaries.

## 22. Retention and protection of audit events

Retention depends on key type, protected data, investigative requirements, and organizational regulations. Audit events may need to be kept longer than a key version stays active because they serve as historical evidence.

Principles:

- Define retention based on classification and compliance requirements.
- Store linkable raw source events and normalized events.
- Protect events with encryption at rest and access controls.
- Separate audit viewing permissions from key usage permissions.
- Maintain legal hold or preservation mechanisms during investigations.
- Verify backups, replicas, and retention policies of SIEM/log archives.
- Purge logs per policy upon expiration unless retention holds apply.

Do not store key material in audit logs under the rationale of future investigation. Metadata and request references suffice for most auditing; if additional forensic evidence is required, use dedicated custody procedures.

## 23. Common mistakes

- **Treating rotation scheduled as rotation completed:** lacks evidence that the new version is active.
- **Emitting success upon request receipt:** creates false state for consumers.
- **Not separating logical key ID and key version:** makes it hard to identify which version changed.
- **Assuming rotation means re-encryption:** older data may still depend on older key versions.
- **Destroying old keys immediately after rotation:** can lose the ability to decrypt or verify history.
- **Missing event ID or idempotency:** duplicate messages cause repeated operations.
- **Trusting event bus ordering:** delayed events can regress state.
- **Not linking changes/incidents:** cannot verify whether rotation was approved.
- **Logging raw keys or secrets in events:** turns the audit pipeline into a key leak.
- **Monitoring only KMS while ignoring consumers:** rotation finishes at KMS while applications fail to update.
- **Not monitoring failed rotations:** keys become overdue unnoticed.
- **Not detecting lost events:** current state changes without audit trail evidence.
- **Acting automatically on unauthenticated events:** attackers can trigger forged workflows.
- **Using an unversioned schema:** source changes break consumer parsing.

## 24. Key rotated event implementation checklist

- [ ] Clearly defined semantics for `key.rotated`.
- [ ] Distinguished scheduled, requested, started, created, activated, failed, and destroyed.
- [ ] Events include event ID, event type, schema version, and UTC timestamps.
- [ ] Included actor, source, request ID, and correlation/change/incident references.
- [ ] Included key ID and old/new versions where provided by source.
- [ ] Included trigger, status, effective time, purpose, and environment/region.
- [ ] Excluded raw key material, secrets, passwords, or plaintext.
- [ ] Event sources authenticated; raw audit evidence preserved.
- [ ] Event pipeline has encryption, access control, and tamper protection.
- [ ] Consumers handle duplicates, delays, out-of-order events, and retries idempotently.
- [ ] Monitoring tracks successful, failed, overdue rotations, and consumer adoption.
- [ ] Alerts specify severity, owner, and runbooks.
- [ ] Rotation events correlated with key inventory, changes, and incidents.
- [ ] Consumer tests and post-cutover key operation verification exist.
- [ ] Old key versions are retired/destroyed only after dependency and retention checks.
- [ ] Audit events have appropriate retention and access permissions.

The key rotated event is critical evidence in key lifecycle management. Events must clearly distinguish requests, progress, and rotation outcomes; identify keys/versions, actors, triggers, and timestamps; and be protected against spoofing, loss, or duplicate processing. Monitoring must cover both KMS/HSM state and consumer adoption of the new version. When events are correlated with inventory, changes, incidents, and audit trails, organizations can prove policy-compliant rotations, detect anomalies, and safeguard data that still relies on older key versions.
