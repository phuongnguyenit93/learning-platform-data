# Key management audit

**Key management audit** is the activity of recording, protecting, reviewing, and analyzing events occurring throughout the entire lifecycle of cryptographic keys. An audit must show which key was created, who or which workload manages it, what purpose the key was provisioned for, which operation used the key, which policy permitted the operation, which version is active, and when the key was rotated, revoked, or destroyed.

Cryptographic keys typically protect data, authenticate workloads, sign transactions, protect backups, or establish TLS connections. Therefore, auditing is not only for post-incident investigation. It also helps demonstrate that access is controlled, confirm that operational procedures comply with policy, detect out-of-purpose key usage, and ensure the organization can still recover data within the required timeframe.

This lesson belongs to **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, chapter **Auditing and monitoring**. The content connects auditing with the key lifecycle: creation, provisioning, storage, usage, backup, restore, rotation, revocation, and destruction; while also considering symmetric cryptography, asymmetric cryptography, digital signatures, certificates/PKI, KMS/HSM, envelope encryption, access control, and auditing.

## 1. Why must we audit the key lifecycle?

A key can exist for many years, be used by many workloads, and protect large volumes of data. If logs are only recorded at application startup, the organization will not know who created a key, who modified policies, which operation used a key, or whether an old key was actually destroyed.

Key management audit helps answer:

- Who or which workload created, imported, exported, used, or deleted the key?
- Was the key created in a KMS, HSM, software keystore, or another system?
- Which algorithm, key size, purpose, and policy were assigned?
- Which key ID and version performed encrypt, decrypt, sign, verify, wrap, or unwrap?
- Was the access attempt allowed or denied? Which policy was the decision based on?
- Did anyone modify permissions, rotation schedules, key state, or audit configuration?
- Which backup depends on which key version?
- Has the key been disabled, revoked, or destroyed; is the operation pending deletion?
- Are there signs of anomalous key usage or usage outside the cryptoperiod?

Without a trustworthy audit trail, an organization cannot easily determine the scope of a compromise, demonstrate separation of duties, and might accidentally delete a key still needed to decrypt historical data.

## 2. Scope of key management audit

Auditing should cover every place where keys are created, stored, or used to perform operations:

- Cloud KMS or internal KMS.
- HSMs, smart cards, cryptographic tokens, and PKCS#11 providers.
- Java KeyStore, PKCS#12, JKS, and OS-backed keystores.
- Certificate authorities, PKI, certificate lifecycle, and trust stores.
- Applications using software providers to sign, encrypt, or compute MACs.
- Envelope encryption systems and data key caches.
- Backup platforms, recovery vaults, and key escrow.
- CI/CD signing, code-signing keys, and release pipelines.
- TLS termination, service mesh, and workload identity.
- Secret managers storing passwords protecting keys or credentials used to access KMS/HSM.

Each system has different auditing capabilities. An HSM may record sessions and object operations; a KMS may log requests, key IDs, principals, and encryption context; a file keystore might not emit an audit event automatically when an application reads an entry. When a source does not provide events, telemetry must be added at the application or operational layer, and observability limitations must be clearly documented.

## 3. Distinguishing control plane and data plane

Key management has two groups of activities that need to be audited:

- **Control plane:** creating/importing keys, assigning policies, modifying metadata, enabling/disabling, scheduling rotation, granting permissions, revoking, and destroying.
- **Data plane:** encrypt, decrypt, sign, verify, generate data key, wrap, unwrap, or other cryptographic operations.

An attacker might modify a policy to grant themselves permissions first, and only then decrypt data. If only decrypt operations are audited, the organization could miss the permission change that paved the way for that action.

~~~mermaid
flowchart TD
    A["Principal / workload"] --> B["IAM authentication"]
    B --> C["KMS / HSM policy"]
    C --> D{"Authorization"}
    D -- "Allow" --> E["Key operation"]
    D -- "Deny" --> F["Denied event"]
    E --> G["Data-plane audit"]
    F --> G
    H["Create / policy / rotate / disable / destroy"] --> I["Control-plane audit"]
    G --> J["Central audit pipeline"]
    I --> J
    J --> K["Immutable store / SIEM"]
    K --> L["Detection / investigation / compliance"]
~~~

Control-plane events show how key configuration and state changed; data-plane events show which operations a key performed. Good investigation requires correlating both groups by principal, key ID, timestamp, and request ID.

## 4. Lifecycle stages to record

| Stage | Events to audit | Core information |
|---|---|---|
| Creation | Generate, import, or provision | Actor, key ID, algorithm, key size, purpose, backend |
| Provisioning | Assign owner, alias, consumer, or policy | Principal, scope, environment, approval |
| Storage | Set policy, protection level, backup domain | KMS/HSM, key state, exportability, replication |
| Usage | Encrypt, decrypt, sign, verify, wrap, unwrap | Principal, operation, key version, outcome |
| Backup | Export/wrap/backup package | Backup ID, key version, approver, destination |
| Restore | Restore/import/unwrap | Backup source, target, approval, result |
| Rotation | Create new version, switch consumers | Old/new version, timestamp, migration status |
| Revocation | Disable, revoke, deny operation | Reason, actor, impact, and dependencies |
| Destruction | Schedule deletion, destroy, or zeroize | Approval, waiting period, completion evidence |

Not every backend emits a separate event for every step. If a process spans multiple systems, a correlation ID or workflow ID is required to link events from the KMS/HSM, PKI, applications, and backup systems.

## 5. Key event classification

A unified event taxonomy helps normalize logs from multiple providers:

| Group | Representative events |
|---|---|
| Key creation | key.generate, key.import, key.provision |
| Key metadata | key.label.update, key.tag.update, key.owner.change |
| Access control | key.policy.update, key.grant, key.revoke, key.role.change |
| Key use | key.encrypt, key.decrypt, key.sign, key.verify, key.mac |
| Key wrapping | key.wrap, key.unwrap, data-key.generate |
| Key lifecycle | key.enable, key.disable, key.rotate, key.revoke |
| Backup and recovery | key.backup, key.restore, key.clone, key.recover |
| Certificate | certificate.issue, certificate.renew, certificate.revoke |
| Destruction | key.delete.schedule, key.destroy, key.zeroize |
| Audit administration | audit.configure, audit.disable, audit.destination.change |

Record successful, denied, and technically failed events. A burst of denied requests may indicate misconfigured credentials or probing behavior; an operation failing due to an HSM timeout must be distinguished from a policy denial decision.

## 6. Designing the audit event schema

Audit events should have a stable schema for querying, correlation, and long-term storage. Important fields:

| Field | Meaning |
|---|---|
| eventId | Unique ID of the source event |
| eventTime | Timestamp of occurrence in UTC |
| ingestTime | Timestamp when the collector received the event |
| eventType | Operation type such as key.decrypt or key.policy.update |
| outcome | success, denied, or failure |
| principalId | Stable ID of the user, service account, or workload |
| principalType | Human, workload, service, administrator, or emergency |
| authContext | Identity provider, role, session, and assurance context |
| keyId | Stable key identifier |
| keyVersion | Key version used or modified |
| keyPurpose | Encrypt, sign, TLS, backup, or other purpose |
| algorithm | Algorithm and related profile |
| operation | Encrypt, decrypt, sign, unwrap, rotate, destroy... |
| provider/backend | KMS, HSM, provider, or executing service |
| policyDecision | Rule/policy version that decided allow/deny |
| source | Workload, cluster, namespace, host, or application |
| requestId | ID linking to request/trace/workflow |
| approvalRef | Ticket or approval for sensitive operations |
| reasonCode | Normalized reason or error code |

Not every event will contain all fields. However, an event involving key usage or modification must identify the principal, resource, operation, timestamp, and outcome. If a backend does not provide a field, record the alternative source or that limitation.

## 7. Example of a key usage event

JSON example describing a workload performing decrypt with a specific key version:

~~~json
{
  "eventId": "evt-01J8KMS92A",
  "eventTime": "2026-11-28T04:12:18.210Z",
  "eventType": "key.decrypt",
  "outcome": "success",
  "principal": {
    "id": "spiffe://prod.example/ns/orders/sa/orders-api",
    "type": "workload",
    "role": "orders-data-decryptor"
  },
  "key": {
    "id": "kms://production/orders-data-kek",
    "version": "v4",
    "purpose": "envelope-encryption",
    "algorithm": "AES-256"
  },
  "operation": "decrypt",
  "backend": "approved-kms",
  "policy": {
    "decision": "allow",
    "policyId": "orders-decrypt-policy",
    "policyVersion": "9"
  },
  "source": {
    "cluster": "prod-cluster-a",
    "namespace": "orders",
    "workload": "orders-api"
  },
  "requestId": "req-4f82a1"
}
~~~

The IDs in the example are illustrative data. Events do not contain ciphertext, plaintext, plaintext DEKs, or key bytes. Depending on the backend, the event may record additional encryption context, region, HSM slot, or session ID; record only strictly necessary metadata and do not expose sensitive data.

## 8. Auditing key creation and import

When creating or importing a key, record:

- Executing actor or workload.
- Key ID issued by the backend.
- Algorithm, key size, curve, or key type.
- Purpose/use policy: encrypt, decrypt, sign, verify, MAC, or key wrapping.
- Creation source: KMS, HSM, software provider, or import.
- Exportability and protection level if provided by the backend.
- Owner, environment, tenant, and application consumer.
- Approval/ticket and operation result.

For key import, record the origin and control procedures for the imported material. Do not log key material, plaintext import packages, or wrapping secrets into the audit. If a key ceremony or dual control is used, the event must link participants and approval evidence without disclosing secrets.

## 9. Auditing authorization and policies

Policy changes can expand the scope of key usage. Events need to show:

- Who created, modified, or deleted the policy.
- Which principal/role was granted or revoked permissions.
- Which key ID or key scope was affected.
- Granted operations: decrypt, sign, export, rotate, delete, or administer.
- Policy conditions such as tenant, encryption context, source network, or workload identity.
- Policy version before and after the change.
- Approval, reason, and effective time.

For sensitive operations such as exporting keys, changing trust boundaries, or granting broad decrypt permissions, approval or dual control should be applied. The person editing a policy should not by default be the sole approver who grants themselves permissions.

## 10. Auditing cryptographic operations

Data-plane auditing must record which operation occurred, on which key, and requested by which principal. Common operations:

| Operation | Audit meaning |
|---|---|
| Encrypt | Key was used to encrypt data |
| Decrypt | Key was used to decrypt data |
| Sign | Signing key created a signature |
| Verify | Signature verification operation, if provided by the backend |
| MAC | Compute or verify a message authentication code |
| Wrap/unwrap | Wrap or unwrap another key |
| GenerateDataKey | Generate a DEK in the envelope encryption model |
| DeriveKey | Derive a key based on context |
| Export | Move key material out of the backend, if permitted |

Not every backend can log every application-level operation. For example, a software provider may execute a Cipher in-process without sending an event to the KMS. When detailed auditing is required, the application must emit controlled metadata events or use a backend that provides reliable auditing.

Do not log plaintext or key material to prove an operation occurred. Use key ID, operation, request ID, outcome, and evidence from the backend.

## 11. Auditing envelope encryption and data keys

In envelope encryption, the DEK encrypts data; the KEK in the KMS/HSM wraps the DEK. Auditing must link both layers:

1. The workload requests the KMS to generate a DEK or unwrap a wrapped DEK.
2. The KMS records the operation on the KEK and key version.
3. The application uses the DEK within its permitted scope to encrypt/decrypt data.
4. The application stores the ciphertext, wrapped DEK, and required metadata.
5. The audit links the backup/data object with the key ID/version and request ID.

~~~mermaid
flowchart TD
    A["Workload identity"] --> B["KMS: GenerateDataKey"]
    B --> C["Plaintext DEK returned temporarily"]
    B --> D["Wrapped DEK + KEK ID/version"]
    C --> E["Application encrypts data"]
    E --> F["Ciphertext"]
    D --> G["Object metadata"]
    F --> H["Encrypted object / backup"]
    G --> H
    B --> I["KMS audit event"]
    E --> J["Application operation event"]
    I --> K["Correlated audit trail"]
    J --> K
~~~

The audit should record the KEK ID/version, operation, principal, and appropriate context. Do not log the plaintext DEK. If DEKs are cached, appropriate policies and telemetry are needed to know which operations occur at the application without calling the KMS every time.

## 12. Auditing key usage in HSMs

An HSM can provide audits on:

- Login/logout, token sessions, and roles.
- Slots, partitions, or security domains.
- Object creation, import, wrap, unwrap, sign, decrypt, and deletion.
- Policy changes, PIN retries, roles, or device configuration.
- Backup/restore, quorum, and key ceremonies.
- Device errors, tamper events, or degraded states.

Event names and detail levels depend on the vendor. HSM audits must be correlated with application/KMS audits using controlled key labels or object IDs, session IDs, principals, timestamps, and request IDs when available.

Do not put PINs, authentication secrets, private key bytes, or backup wrapping keys into logs. HSM auditing does not replace physical controls, operator authorization, and key ceremony procedures.

## 13. Auditing certificates and PKI

The certificate lifecycle is related to the key lifecycle but is a separate management layer. Audit should cover:

- Key pair and CSR generation.
- Certificate request, approval, and issuance.
- Certificate serial number, subject/SAN, issuer, and validity period.
- Renewal, certificate replacement, and trust store updates.
- Certificate revocation, reason, and timestamp.
- CRL/OCSP updates or system-wide revocation status.
- Changes to CAs, trust anchors, and issuance policies.

Do not log private keys in the audit. Public certificates can be logged by fingerprint or serial number for lookup; unnecessary identifying data should still be avoided.

When a private key is compromised, the audit must help link the key ID, certificate serial, signing events, and revocation time. Revoking a certificate does not automatically delete all copies of the private key, so key destruction must be handled separately.

## 14. Auditing key backup and restore

Backup/restore is a sensitive operation because it can create additional copies or reactivate a disabled key. Events should record:

- Backup ID and related key ID/version.
- Actor, approver, and recovery role.
- Backend/source, destination, and backup domain.
- Wrapping/encryption mechanism and integrity verification.
- Creation time, retention period, and status.
- Restore target, environment, and verification results.
- Whether the key is re-enabled or its policy is changed after restore.

Do not log key bytes or recovery secrets. For HSMs, follow official backup procedures, quorum, and security domains per vendor documentation. For KMS, it is necessary to know which key version protects a backup and how long old key versions must be retained so data remains decryptable.

## 15. Auditing rotation and key versions

Rotation typically consists of multiple steps rather than a single operation. The audit must record:

1. Rotation requested, actor, and reason.
2. New key version created.
3. Policy and metadata of the new version confirmed.
4. Consumers begin using the new version.
5. New data encrypted with the new version.
6. Old data rewrapped/re-encrypted if needed.
7. Old version transitioned to decrypt-only or disabled per policy.
8. Rotation completed with evidence that consumers have switched over.

Do not delete the old version simply because the new version has been created. If backups or historical data still depend on the old version, unwrap/decrypt capability must be retained according to retention and recovery policies.

The audit should capture the relationship between the old key version, new key version, migration job, consumers, and cutover timestamp. This allows investigations to know which data still uses the old key.

## 16. Auditing revocation, disabling, and destruction

These states have different meanings:

- **Disable:** prevents or restricts operations while retaining key material so it can be recovered per policy.
- **Revoke:** revokes permissions or trust status, e.g., a certificate or principal is no longer permitted to use the key.
- **Destroy:** destroys key material or renders it unusable/unrecoverable via the backend mechanism.

The audit must record the actor, key ID/version, reason, approval, before/after state, effective time, and backend result. If the backend supports a pending deletion window, both the scheduled time and the destruction completion time must be recorded.

Do not treat an API returning success for a schedule deletion request as proof that the key was immediately zeroized. Distinguish between request acceptance, waiting period, and completion confirmation from the backend.

## 17. Auditing denied access and technical failures

Distinguish the outcomes:

| Outcome | Meaning |
|---|---|
| success | Backend accepted and completed the operation |
| denied | Authorization/policy rejected the request |
| failure | Operation did not complete due to a technical error or backend state |
| partial | Part of the workflow completed; exact step and state must be recorded |

Denied events may signal a principal attempting to access keys out of scope. Failure events may reflect HSM timeouts, network issues, quotas, key states, or invalid parameters. Do not lump everything into "key access failed".

Do not log request bodies containing plaintext, passwords, tokens, or key bytes. Log error codes, operation, key ID, principal, backend, and request ID for investigation.

## 18. Identifying principals and access sources

Do not record only generic usernames such as admin or service. Stable identities should be used:

For humans:

- User ID and identity provider.
- Role/group at the time of the operation.
- MFA/assurance context when required.
- Session ID, approval, and ticket.

For workloads:

- Workload identity or service account ID.
- Cluster, namespace, application, and environment.
- Instance/pod or deployment version when needed.
- Token issuer/audience at the metadata level.
- Appropriate source network or host context.

An IP address is only supplementary context, not a primary identity. NAT, proxies, and service meshes can cause an IP not to reflect the workload performing the operation.

## 19. Do not log key material into the audit

Audit logs must record activity, not become an extra place to store secrets. Strictly avoid logging:

- Private key bytes or secret key bytes.
- Plaintext DEK/KEK or decrypted data.
- Passwords, PINs, recovery secrets, or wrapping credentials.
- Directly usable tokens.
- Sensitive ciphertext or payloads if not needed for auditing objectives.

What may be logged:

- Key ID/version and key purpose.
- Algorithm/profile and operation.
- Principal, provider/backend, and policy decision.
- Request ID, approval reference, timestamp, and outcome.
- Fingerprint or certificate serial if needed for lookup.

Do not invent a hash of key material to substitute for a key ID. If a fingerprint is genuinely needed, use a defined format and algorithm, evaluate guessability, and do not expose that value in public logs.

## 20. Protecting audit logs from tampering

Audit logs are investigative and compliance evidence. If someone with permission to use a key can also modify or delete logs, they can hide their activity.

Measures:

- Send events to a logging system separate from workload and KMS admin domains.
- Use append-only or immutable/WORM storage per retention rules.
- Separate write, read, configure, export, and delete permissions for logs.
- Encrypt logs in transit and at rest.
- Protect audit configuration from being disabled.
- Record changes to destination, retention, and event categories.
- Synchronize time and monitor clock drift.
- Periodically verify that events arrived at the archive store and SIEM.

Hash chains or event signatures can help detect tampering, but signing keys and anchors must be managed independently. Do not assume a hash chain protects logs if the same principal controls both the log store and the verification key.

## 21. Audit access control

Separate roles to avoid one person both performing key operations and deleting evidence:

| Permission | Typical roles required |
|---|---|
| Emit/write | Authenticated KMS/HSM gateway, provider, or collector |
| Search/read | Security analyst, auditor, incident responder within scope |
| Configure | Security platform owner |
| Export | Approved personnel for investigation/compliance |
| Delete/retention override | Special privilege, dual control, and separate audit |

A KMS administrator should not automatically have permission to delete audit evidence. Runtime applications must not have permission to change logging destinations or retention. Key export operations and policy changes should be separated from routine key usage permissions.

## 22. SIEM integration and anomaly detection

Audit sources may come from KMS, HSM, PKI, IAM, secret managers, applications, and cloud control planes. The pipeline must normalize schemas, authenticate sources, redact secret values, and send events to centralized storage.

~~~mermaid
flowchart LR
    A["KMS audit"] --> E["Collector / event bus"]
    B["HSM audit"] --> E
    C["IAM / PKI"] --> E
    D["Application / backup"] --> E
    E --> F["Normalize + validate + redact"]
    F --> G["Immutable audit store"]
    F --> H["SIEM / detection rules"]
    H --> I["Alert / incident case"]
    G --> J["Investigation / compliance"]
~~~

Signals to monitor:

- Principal using a key outside its normal environment or purpose.
- Sharp spikes in decrypt/sign compared to baseline.
- A key being used from a new workload or region.
- Principal recently granted broad permissions then performing decrypt/export.
- Multiple denied operations on production keys.
- Disabled key version still receiving usage requests.
- Export, backup, restore, or destruction operations outside change windows.
- Rotation failures or consumers still using old versions past the deadline.
- Audit logging disabled, increasing event delay, or destination changed.

Do not create alerts based solely on IP or time. Combine principal, key ID/version, operation, volume, policy changes, environment, and change windows to reduce false positives.

## 23. Example detection rule

Pseudocode example detecting anomalous workload decryption:

~~~text
IF
  eventType = "key.decrypt"
  AND principal.type = "workload"
  AND key.purpose = "production-data"
  AND decrypt_count > workload_baseline
  AND NOT approved_restore_or_reprocessing_window
THEN
  alert = "unusual_key_decrypt_volume"
  severity = "high"
  include = [principal.id, key.id, key.version, request_ids]
~~~

This is illustrative logic, not specific SIEM syntax. Baselines must be determined per workload and data type. Backup restores, batch reprocessing, or migrations can generate legitimately high volume; these workflows need separate identities and approval/change windows.

Another rule can link policy updates with operations: if decrypt permission was just granted to a new principal and that principal uses a production key without approval, generate a high-priority alert.

## 24. Baselines and access reviews

Baselines help define normal key usage behavior:

- Which workloads/principals use the key.
- Which operations are permitted.
- Frequency, volume, and time windows.
- Key version typically used.
- Environment, tenant, and backend.
- Rotation, backup, restore, and batch job schedules.

Baselines must be updated through a change process. Do not automatically accept all new behaviors, because an attacker could poison the baseline.

During periodic access reviews, check which principals have permission to use keys, whether those permissions are still needed, whether keys have owners, whether decommissioned workloads still have access, and whether export/delete/admin permissions are overly consolidated. Do not use "no events seen" as the sole proof that a permission is unused; backends may cache or auditing may be incomplete.

## 25. Break-glass and key ceremonies

Break-glass is emergency access when an incident cannot be handled via standard procedures. A key ceremony is a controlled process to generate, import, back up, or recover critical keys.

Auditing must record:

- Participants and each person's role.
- Incident/change ID and reason.
- Approval/quorum or M-of-N requirement.
- Session open/close timestamps and permission scope.
- Actions performed, key IDs, and results.
- Revocation of temporary permissions upon completion.

Do not use shared operator accounts if individual identities can be used. Do not log ceremony PINs or secrets. For critical keys, separate the initiator, approver, and executor per policy.

## 26. Event correlation and time synchronization

Investigations often require stitching events from KMS, HSM, IAM, applications, PKI, and backup platforms. Best practices:

- Record UTC timestamps in a standard format.
- Keep event time and ingest time separate.
- Synchronize clocks with a trusted source and monitor clock drift.
- Use request IDs, trace IDs, workflow IDs, or session IDs.
- Use consistent key IDs/versions across systems.
- Record source system and schema version.

Do not correlate events based solely on close timestamps. When a correlation ID is missing, combine principal, key ID, operation, source, and time; explicitly note the confidence level of the relationship.

## 27. Retention and protecting audit data

Audit logs may contain identities, network addresses, infrastructure topology, and operational details. Retention must balance investigative needs, compliance, and privacy.

Policies should define:

- Retention duration by event type and key criticality.
- Applicable legal, contractual, and standards requirements.
- Legal holds and evidence export procedures.
- Log encryption, access permissions, and keys protecting logs.
- Secure deletion methods after retention expires.
- Proof that logs have not been modified.
- How to buffer events when collectors or SIEM experience temporary outages.

Do not keep all logs indefinitely simply because storage is cheap. Conversely, do not set retention too short so that the organization cannot investigate incidents discovered late. For keys with long cryptoperiods or long backup retention, events must be kept long enough to prove the related key version and operations.

## 28. Monitoring the audit system itself

An attacker might disable auditing or congest the pipeline before using a key. Monitor:

- Audit logging disabled or reduced event categories.
- Collector stops receiving events or event delay exceeds thresholds.
- Dropped events, queue backlogs, or schema validation failures.
- Changes to log destination, retention, or access policies.
- Collector authentication failures.
- KMS/HSM audit source losing connectivity.
- Test events failing to appear in the immutable store or SIEM.

If auditing cannot be recorded, policy must decide whether sensitive operations may proceed. For critical signing or decrypt operations, fail-closed may be required; high-availability systems may buffer events safely but must alert immediately and impose a time limit.

## 29. Incident response when anomalous key usage is detected

When an alert fires, the response team must:

1. Identify the principal, key ID/version, operation, backend, and outcome.
2. Check whether the identity/session is valid or hijacked.
3. Reconstruct the chain of policy changes, grants, key usage, and backup/restore events.
4. Inspect workload, host, deployment, network, and request traces.
5. Determine whether key material may have been exported/exposed or only misused via the backend.
6. Isolate the principal or revoke sessions as needed.
7. Disable/revoke keys per incident policy, assessing impact on data and services.
8. Rotate/reissue keys or certificates; update consumers.
9. Check data/signatures/backups that may be affected.
10. Preserve audit evidence and document timeline, decisions, and scope.

If a private key is compromised, evaluate certificate revocation and signatures generated during the suspected window. If a KEK is exposed, evaluate DEKs wrapped by that KEK and related backups/data objects. If a principal merely has overly broad permissions, revoking the identity/policy may be an initial step, but prior operations must still be inspected.

## 30. Testing audit controls

Do not wait for an incident to verify auditing. Use test keys and test identities to verify:

| Test | Expected result |
|---|---|
| Generate key | Event contains actor, key ID, algorithm, purpose, and outcome |
| Encrypt/decrypt | Event contains operation, principal, key version, and request ID |
| Sign/verify | Event matches backend and key ID |
| Denied operation | Deny event and policy reason present |
| Policy update | Actor, before/after policy version, and approval present |
| Rotation | Old/new versions, migration state, and completion present |
| Backup/restore | Backup ID, key version, approver, and target present |
| Disable/revoke | Actor, reason, state, and result present |
| Destruction | Schedule, waiting period, and confirmation present |
| Audit outage | Alert or buffer/gap detection triggered |

Testing must verify events at the source, collector, immutable store, and SIEM. Do not use production keys or real customer data to generate test events.

## 31. Implementation example: key auditing for a data encryption service

A service storing customer records uses envelope encryption:

1. Workload identity authenticates with the KMS.
2. KMS generates a DEK and logs a GenerateDataKey event linked to the KEK ID/version.
3. The application uses the plaintext DEK in memory to encrypt data with AES-GCM.
4. The application stores ciphertext, wrapped DEK, and format version metadata.
5. The application emits a metadata event for the encryption operation, including object ID, key ID/version, request ID, and outcome.
6. When reading data, the workload requests KMS to unwrap the DEK; KMS audit records principal and key version.
7. Rotation creates a new KEK version; new data uses the new version, old data is rewrapped as scheduled.
8. The old version is only disabled or destroyed when no backups or data objects still require it.
9. SIEM alerts if the workload decrypts above baseline or an unknown principal uses the KEK.

The design logs neither DEKs nor plaintext. KMS audit proves operations on the KEK; application audit provides object context and business operations. Both sources must be linked via request ID and key version.

## 32. Key management audit design checklist

Before deploying auditing to production, confirm:

- [ ] Inventory exists for key ID, owner, purpose, environment, backend, and version.
- [ ] Audit sources identified across KMS, HSM, PKI, providers, applications, and backups.
- [ ] Both control-plane and data-plane events are recorded.
- [ ] Events exist for generate, import, policy, use, backup, restore, rotate, revoke, and destroy.
- [ ] Events identify principal, key ID/version, operation, provider, timestamp, and outcome.
- [ ] Policy decisions, approvals/tickets, and request/correlation IDs exist for sensitive operations.
- [ ] Denied and failure events are recorded separately.
- [ ] Key material, plaintext DEKs, passwords, PINs, or tokens are never logged.
- [ ] Audit logs are sent to a separate, tamper-resistant storage domain.
- [ ] Log emit, read, configure, export, and delete permissions are separated.
- [ ] Changes to audit configuration and retention are also recorded.
- [ ] SIEM has baselines and detections for anomalous decrypt/sign/export.
- [ ] Rotation events link old/new versions and consumer migration.
- [ ] Backup/restore events link key version and recovery approval.
- [ ] Break-glass/key ceremonies have individual identities, quorum, and full audits.
- [ ] Retention aligns with cryptoperiods, backup retention, and investigative needs.
- [ ] Tests exist for allow, deny, rotate, restore, revoke, destroy, and audit outages.
- [ ] Incident response procedures exist to isolate principals, handle key compromise, and preserve evidence.

## 33. Checklist for investigating an anomalous key operation

When receiving an alert, confirm:

- [ ] Do the principal and session match the rightful owner?
- [ ] Which key ID/version and purpose were used?
- [ ] Was the operation encrypt, decrypt, sign, unwrap, export, or a lifecycle change?
- [ ] Was the request allowed, denied, or failed?
- [ ] Did any policy or role change recently?
- [ ] Is there a valid approval/change/restore window?
- [ ] Are the provider/backend and source workload expected?
- [ ] Were there subsequent operations or downstream impacts?
- [ ] Could key material have been exported/exposed or only invoked via operations?
- [ ] Have necessary keys or identities been disabled/revoked/rotated?
- [ ] Which backups, certificates, and historical data still depend on which key versions?
- [ ] Has audit evidence been preserved and the timeline reconstructed?

Key management auditing creates evidence across the entire key lifecycle, from creation to destruction. For an audit to be valuable, it must accurately identify the principal, key ID/version, operation, policy decision, and outcome; cover both configuration changes and cryptographic operations; protect logs from modification; and keep key material out of logs. Combining audits from KMS/HSM, PKI, applications, and backup platforms enables organizations to detect anomalous key usage, investigate compromises, and maintain controlled data recoverability.
