# Key created event

## Learning objectives

After this lesson, you will be able to:

- Explain the meaning of the `KeyCreated` event in auditing and monitoring of key management systems.
- Distinguish between a key creation request, a key creation attempt, successful key material generation, and a registered/durably stored key resource.
- Identify required audit fields for actor, key, algorithm, purpose, creation source, policy, outcome, and correlation.
- Design an event schema with versioning, timestamps, event ID, and sufficient investigative data without exposing key material.
- Record generated, imported, derived, or replicated keys with clear provenance.
- Integrate audit events with Java, KeyStore, HSM/KMS, and centralized log pipelines.
- Protect the integrity, availability, retention, and traceability of audit logs.
- Detect anomalies via key creation events and handle missing, duplicate, or out-of-sync audit events.

## 1. What is a Key created event?

`KeyCreated` is an audit event recording that a cryptographic key resource has been successfully created according to key management procedures. The event helps answer: which key was created, who or which workload requested it, where it was created, with what algorithm and configuration, for what purpose, what the outcome was, and which request is associated with it.

In a KMS, HSM, or key management service, key creation is a critical security action. A new key can become the foundation for encrypting data, signing tokens, protecting backups, or wrapping other DEKs. Without complete recording, an organization struggles to determine key origin, owner, usage scope, and accountability when an incident occurs.

A key created event is audit metadata. It must never contain raw secret keys, private keys, seeds, passwords, or plaintext key material. The goal is to create evidence of the action and key state, not to create another copy of a secret.

## 2. Distinguishing request, attempt, and created event

An API request to create a key does not mean the key has been created. The system may reject it due to missing permissions, invalid parameters, quotas, HSM unavailability, or persistence failures.

States should be distinguished as follows:

| Event/state | Meaning |
|---|---|
| `KeyCreateRequested` | Principal submitted a request to create a key |
| `KeyCreateAttempted` | System started executing the operation |
| `KeyCreateFailed` | Operation failed; no key resource was created per contract |
| `KeyCreated` | Key resource was created and met the system's commit/persistence condition |
| `KeyCreatePending` | Asynchronous operation was accepted but does not yet have a final result |
| `KeyCreateCompleted` | Asynchronous operation completed successfully; may correspond to KeyCreated per schema |

Event names depend on the system. The critical rule is not to emit `KeyCreated` upon receiving the request or upon generating key material in memory before completing the resource creation step the system commits to.

For ephemeral keys or data keys created to be returned immediately, define an appropriate event such as `DataKeyGenerated`. Do not assume every `GenerateDataKey` call creates a long-lived key resource in the KMS.

## 3. Lifecycle of a key creation event

A typical flow:

```mermaid
sequenceDiagram
    participant C as Caller
    participant A as Key API
    participant P as Policy engine
    participant K as KMS/HSM/provider
    participant L as Audit log
    C->>A: Create key request
    A->>P: Authorize principal, key spec and purpose
    P-->>A: Allow / Deny
    alt Denied
        A->>L: KeyCreateFailed (authorization denied)
        A-->>C: Reject
    else Allowed
        A->>K: Generate and register key
        K-->>A: Key ID and metadata
        A->>L: KeyCreated
        A-->>C: Key reference and metadata
    end
```

In real systems, audits may be written synchronously in a transaction, via a transactional outbox, or via a dedicated KMS/HSM audit interface. Clearly define when an event is considered durable and how to handle cases where a key was created but the audit sink temporarily failed.

## 4. When may KeyCreated be emitted?

Success criteria must be defined per system type:

- For KMS, the key resource has been created and has a stable key ID per service contract.
- For HSM, the key object has been created inside the token/partition and can be retrieved by handle or label per policy.
- For a file KeyStore, the key entry has been written successfully and the file/store has been persisted per the application's mechanism.
- For keys generated in memory for temporary use, emit `KeyCreated` only if the domain defines it as a managed resource; otherwise, use an appropriate ephemeral event.
- For asynchronous operations, emit the success event only after the job reaches a terminal success state.

If key generation succeeds but the storage or registration step fails, do not log a success event as though the key resource is ready. You may log `KeyMaterialGenerated` or `KeyCreateFailed` with the failure stage if that distinction is useful and does not expose sensitive information.

## 5. Information needed in the event

A `KeyCreated` event useful for auditing should describe four groups: event, actor, key resource, and outcome.

| Group | Example fields | Purpose |
|---|---|---|
| Event | `eventId`, `eventType`, `schemaVersion`, `occurredAt`, `recordedAt` | Identification, versioning, and timestamps |
| Actor | `principalId`, `principalType`, `workload`, `role`, `authContext` | Identify who requested it |
| Request | `requestId`, `correlationId`, `source`, `environment`, `region` | Trace request and origin |
| Key | `keyId`, `keyVersion`, `keyType`, `algorithm`, `keySize`, `origin` | Identify key and configuration |
| Purpose | `purpose`, `owner`, `tenant`, `allowedUsages` | Explain why the key was created |
| Policy | `policyId`, `policyVersion`, `approvalId`, `decision` | Prove authorization decision |
| Result | `outcome`, `status`, `failureStage`, `errorCode` | Distinguish success/failure |
| Provenance | `provider`, `moduleId`, `hsmPartition`, `kmsKeyReference` | Identify key creation environment |

Not every system needs every field. The schema must balance investigability, privacy, storage volume, and actually available data.

## 6. Actor and request origin

The actor may be a user, service account, workload identity, automation, operator, or key custodian. Auditing must record the authenticated principal, not merely a username supplied by the caller in the request body.

Store:

- Stable principal ID and principal type.
- Workload/service identity and deployment environment.
- Relevant role or authorization context.
- Authentication method or identity provider reference if permitted by policy.
- Delegation/assumed-role chain when the operation is executed on behalf of another principal.
- Source service, request ID, and correlation ID.

Do not log access tokens, session cookies, passwords, PINs, or credentials used for authentication. If tracing the identity chain is needed, log safe identifiers and references to the originating identity/audit system.

## 7. Key metadata in the event

Key metadata should suffice to identify the key and evaluate its configuration:

- Stable Key ID or resource ID.
- Key version if the system versions keys.
- Alias/label if needed for operations, though never use an alias as the sole identifier.
- Key type: symmetric, asymmetric, HMAC, wrapping, or other type.
- Algorithm and key size/curve.
- Allowed usages: encrypt, decrypt, sign, verify, wrap, unwrap, derive.
- Extractability/exportability or related key attributes.
- Owner, tenant, environment, and purpose.
- Creation time and initial state.

Metadata must reflect the actual configuration accepted by the module. Do not record a caller-requested key size if the provider created the key with different parameters; record effective parameters or both requested and effective values if needed for investigation.

## 8. Key origin and provenance

Key origin affects how trustworthiness is evaluated. Events should distinguish:

| Origin | Meaning |
|---|---|
| `generated` | Key material generated by a CSPRNG/provider inside the designated boundary |
| `imported` | Key material brought into the system from outside |
| `derived` | Key derived from another secret/key via a KDF |
| `replicated` | Key resource synchronized or restored from another system |
| `restored` | Key recovered from a backup/recovery process |
| `wrapped-import` | Key imported in wrapped form via a supported procedure |

Do not lump all cases into `generated`. Imported keys have a different threat model than keys generated inside an HSM; derived keys depend on input sources and the KDF; restored keys depend on backup integrity and approval.

Provenance can include provider, HSM model/partition, KMS key reference, import job ID, KDF algorithm/version, or backup reference. Never log raw imported/derived key material.

## 9. Purpose and allowed usages

A key created without a defined purpose can become a shared key across multiple services. That complicates access control and increases blast radius.

Purpose should describe the specific job, for example:

- `payments-data-encryption`.
- `token-signing`.
- `backup-key-wrapping`.
- `tenant-42-field-encryption`.
- `audit-event-integrity`.

Allowed usages must match the key type and provider. A public key may verify/encrypt while a private key may sign/decrypt; a symmetric key may have encrypt/decrypt or MAC usage. Do not permit unnecessary operations simply because the provider supports them.

Events record the purpose and usages accepted by policy, rather than blindly copying caller-declared values. If purpose is sent by an application, an authorization policy must validate whether that purpose is valid for the principal/key namespace.

## 10. Requested spec and effective spec

A caller might request AES-256, non-exportable key, and encrypt/decrypt-only usage. The provider or HSM might reject, normalize, or apply a different configuration based on capabilities.

Audits can store two groups:

- `requestedSpec`: the configuration requested by the caller.
- `effectiveSpec`: the actual key configuration created and registered.

For example, effective spec can include algorithm, size, curve, extractability, sensitivity, allowed usages, and origin. If the two groups differ, the event or a related event must explain how policy/provider adjusted them.

Do not blindly dump the entire request payload into the audit. Select only needed fields and strip passwords, secrets, raw keys, credentials, plaintext, or personal data unnecessary for auditing.

## 11. Event schema and versioning

Event schemas need explicit versioning so consumers can handle changes over time. A minimal schema may include:

```json
{
  "eventId": "evt-01JXYZ...",
  "eventType": "KeyCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T04:30:00Z",
  "recordedAt": "2026-11-28T04:30:00.125Z",
  "actor": {
    "principalId": "svc-key-provisioner",
    "principalType": "workload",
    "environment": "production"
  },
  "requestId": "req-8f1a",
  "key": {
    "keyId": "key-7c92",
    "keyVersion": 1,
    "keyType": "symmetric",
    "algorithm": "AES",
    "keySizeBits": 256,
    "origin": "generated",
    "purpose": "payments-data-encryption",
    "allowedUsages": ["encrypt", "decrypt"],
    "extractable": false
  },
  "provider": {
    "name": "approved-kms-provider",
    "moduleReference": "hsm-partition-prod-a"
  },
  "policy": {
    "policyId": "key-create-prod",
    "policyVersion": 12,
    "decision": "allow"
  },
  "outcome": "success"
}
```

This is an illustrative schema, not a mandatory format for all platforms. IDs and providers in the example are fictional. Production needs real system IDs and standardized timestamp formats, enums, nullability, cardinality, and schema evolution.

When adding fields, prefer backward compatibility. When changing field semantics or enums, increment the schema version and update consumers. Do not reuse an old field name with different semantics.

## 12. Timestamps: occurredAt and recordedAt

The two timestamps have different meanings:

- `occurredAt`: when the key creation action actually completed at the event-emitting source.
- `recordedAt`: when the audit pipeline durably recorded the event.

The gap between these timestamps helps detect queue delays, network slowness, pipeline congestion, or delayed log forwarding. Use UTC and synchronize clocks via trusted time infrastructure.

Do not use a timestamp as an event ID. Two events can occur at the same timestamp; clocks can drift or be adjusted. Use a UUID/ULID or system-generated unique ID alongside request/correlation IDs for linking.

## 13. What must never be logged in KeyCreated

Audit events are not a place to back up keys. Never log:

- Raw AES/HMAC secret key bytes.
- RSA/EC private key material or private key PEM/DER.
- Seeds, DRBG state, or entropy input.
- Passwords, PINs, passphrases, access tokens, or session credentials.
- Plaintext DEKs returned by a KMS.
- Wrapped key blobs if policy forbids or it is unnecessary.
- Business data plaintext.
- Full request/response objects that may contain secrets.

You may log key ID, key version, algorithm, size, origin, usages, extractability, and public key fingerprint if permitted by policy. Fingerprints or aliases may still be sensitive metadata in some environments; apply data classification and access controls to audits.

## 14. Do not confuse KeyCreated with key access events

Creating a key and accessing a key are two different actions. `KeyCreated` does not tell you who later decrypted, signed, exported, or rotated the key.

Separate events should exist for operations:

| Event family | Examples |
|---|---|
| Create | `KeyCreateRequested`, `KeyCreated`, `KeyCreateFailed` |
| Access/use | `KeyDescribe`, `KeyPublicKeyRead`, `KeyEncrypt`, `KeyDecrypt`, `KeySign` |
| Material movement | `KeyImport`, `KeyExport`, `KeyWrap`, `KeyUnwrap` |
| Lifecycle | `KeyEnabled`, `KeyDisabled`, `KeyRotated`, `KeyScheduledForDeletion`, `KeyDestroyed` |
| Policy | `KeyPolicyChanged`, `KeyGrantAdded`, `KeyGrantRevoked` |
| Recovery | `KeyBackupCreated`, `KeyRestoreStarted`, `KeyRestored` |

Event names depend on the system, but the taxonomy must allow auditors to distinguish actions and outcomes. A `KeyCreated` event does not replace the audit trail for subsequent key usage.

## 15. Recording key creation failures

Failure events have investigative and monitoring value. They help detect principals attempting unauthorized key creation, misconfigurations, exhausted quotas, or provider/HSM issues.

A failure event should include:

- Actor and request ID.
- Safely scoped requested key spec.
- Policy decision: deny, invalid parameter, quota, provider unavailable, or internal failure.
- Failure stage and stable error category.
- Retryability or job state if applicable.
- Timestamp and provider/module reference.

Do not put full stack traces, credentials, or raw provider responses into general events. Technical details can go into access-controlled operational logs, while audit events should use error codes and correlation IDs.

## 16. Auditing keys created in Java KeyStore

For file KeyStores, define when a key is considered created. A simple flow:

1. Authenticate principal and authorize key spec/purpose.
2. Generate key using `KeyGenerator` or `KeyPairGenerator`.
3. Put key into a KeyStore entry.
4. Persist KeyStore successfully.
5. Emit audit event with key alias/ID, algorithm, size, purpose, provider, and outcome.

If persistence fails, do not emit `KeyCreated` as a ready resource. If the event sink fails after successful persistence, a durable outbox or reconciliation mechanism is needed to avoid losing the audit event.

The KeyStore file and audit log should have separate access permissions. Do not put `getEncoded()` or passwords into events. If using an HSM-backed KeyStore, events should obtain verified metadata from the provider/HSM.

## 17. Auditing for HSM and PKCS#11

An HSM can create key objects inside the device. Auditing must tie events to:

- HSM model, firmware, and partition/slot.
- Stable object ID/handle or label per device capabilities.
- User/role/session that performed the operation.
- Key attributes: sensitive, extractable, usage flags, and persistence.
- Key generation mechanism and algorithm parameters.
- Approval/ceremony reference if applicable.
- HSM audit sequence or vendor event ID.

Do not log PINs, SO credentials, or key bytes. Some HSMs maintain separate audit logs; synchronize or correlate vendor event IDs with application events to preserve the chain of evidence.

## 18. Auditing for KMS

A KMS typically generates audit records in the control plane or data plane. `KeyCreated` may be recorded by the KMS, by the application, or both with a shared correlation ID.

If the KMS is the authoritative audit source, the application should store the request ID, key ID, and reference to the original event rather than emitting potentially conflicting events. If the application emits its own domain event, record the source and link it to the KMS audit record.

Useful information:

- KMS account/project/region or tenant.
- Key ID and version.
- Principal/service identity.
- Create operation and request ID.
- Key spec, origin, purpose, and policy.
- KMS status/result.
- Audit event ID from the service if available.

Do not assume a KMS API returns raw key material when creating a key resource. For generate-data-key APIs, distinguish plaintext DEKs from wrapped DEKs; plaintext DEKs must never be placed in audits.

## 19. Audit pipeline and transactional outbox

A common mistake is creating a key successfully and then sending an audit event over the network; if the audit service fails, the key exists without an event. Conversely, writing the event first and failing key creation can lead consumers to believe the key is ready.

With a database-backed key registry, a transactional outbox can commit the key state and event record in the same transaction. A worker later publishes the event to a message broker, using the event ID for deduplication.

With an HSM/KMS that does not participate in the application's database transaction, cross-system atomic commits cannot be assumed. You need to:

- Use idempotent operation/request IDs if the API supports them.
- Record durable intent/request before calling the KMS/HSM.
- After the response, persist the key reference and outbox event.
- Run a reconciliation job comparing key inventory against audit sources.
- Alert when a key resource lacks a corresponding event or a success event has no matching resource.

## 20. Event delivery: duplicates, delays, and ordering

An audit pipeline may deliver events multiple times, late, or out of order. Consumers must be idempotent by `eventId` and not rely solely on arrival order.

Principles:

- Each event has a unique ID.
- Use request ID/correlation ID to group steps.
- Include occurred time and recorded time.
- Consumers store deduplication keys and handle retries safely.
- Key version or sequence number helps determine newer state.
- Do not delete duplicate events from the raw archive before preserving evidence; deduplicate in views/consumers.
- Maintain a dead-letter queue and a controlled replay procedure.

If an event arrives late, the current key state may have already changed. Auditors must distinguish historical events from the current snapshot.

## 21. Integrity and tamper resistance of audit logs

Audit logs are valuable when attackers cannot easily modify, delete, or rewrite history. Measures may include:

- Append-only storage or WORM retention.
- Write permissions separated from read/delete and key administration.
- Forwarding logs to an independent account/project or security boundary.
- Hash chains, signed checkpoints, or integrity verification by design.
- Time synchronization and recording timestamp provenance.
- Encrypting logs at rest/in transit and managing encryption keys separately.
- Monitoring changes to retention, lifecycle, and access policies of the log store.

A hash chain alone does not stop an attacker with permissions to rewrite the entire log and recompute the chain. Checkpoints/signing keys must be protected, administrative roles separated, and copies stored in an independent trust domain.

## 22. Access control for audit records

Audit logs contain information about key inventory, principals, tenants, policies, and cryptographic activity. Even without raw keys, this data remains sensitive.

Permissions should be separated:

- Application writer: only appends events belonging to its own service.
- Security auditor: reads events within assigned scope.
- SOC analyst: queries and builds detections without modifying raw archives.
- Platform administrator: administers infrastructure without unilaterally deleting evidence.
- Compliance owner: manages retention/legal holds per procedure.

Do not grant raw audit record modification permissions to principals with key creation permissions. Audit queries themselves also need auditing if sensitive tenant data or activities are involved.

## 23. Monitoring and anomaly detection

`KeyCreated` events can feed detection rules. Signals to monitor:

- Principal creating keys outside its role or outside deployment windows.
- Sharp spike in the number of keys created.
- Keys created in unauthorized regions/environments.
- Algorithm, key size, or key usages weaker than policy baseline.
- New key with `extractable=true` when policy requires non-exportable.
- Invalid purpose, tenant, or owner.
- Key created and immediately exported/disabled/destroyed.
- Repeated key creation failures or authorization denials.
- Anomalous changes in HSM/KMS provider, firmware, or module reference.
- Key appearing in inventory without an audit event.

Detection must consider baselines and change windows to reduce false positives. A legitimate rotation batch may create many keys in a short window; attach change ticket/approval IDs for correlation.

## 24. Alert severity and response

Not every `KeyCreated` event requires an alert. Policy-compliant success events may simply be audited and update inventory. Alerts should focus on policy violations or anomalous patterns.

| Signal | Suggested priority | Action |
|---|---|---|
| Key created by valid principal within change window | Informational | Store event and update inventory |
| Key missing owner/purpose or required metadata | Medium | Block activation or require remediation |
| Exportable key violating policy | High | Disable/contain per runbook, investigate |
| Bulk key creation by unfamiliar principal | High | Rate limit, disable identity, inspect audit |
| Key present in inventory without audit | High | Reconcile and investigate gap |
| Key creation from suspected compromised identity | Critical | Incident response, assess key exposure, and rotate/revoke |

Final severity must align with the organization's risk model. Alerts should include key ID, principal, request ID, policy rule, and a link to audit details, without attaching secret material.

## 25. Retention and data minimization

Audit retention depends on legal, contractual, compliance, and threat-model requirements. A key lifecycle may span many years; key creation events must be kept long enough to explain key origin while dependent data or backups still exist.

Retention policies should define:

- Storage duration for raw events and summaries.
- Legal holds and deletion procedures upon expiration.
- Data classification by tenant and sensitivity.
- Log encryption, log-management keys, and access permissions.
- Backups/replicas and uniform retention enforcement.
- Data minimization: do not store unnecessary fields.
- Ability to export audit evidence without exposing secrets.

Do not keep logs indefinitely merely because storage is cheap. Conversely, do not delete key creation events while the key or dependent data remains within retention.

## 26. Key inventory reconciliation

Audit events describe history; key inventory describes current resource state. The two sources must be reconciled periodically.

Reconciliation can detect:

- Keys that exist without a `KeyCreated` or `KeyRestored` event.
- `KeyCreated` events where no resource exists.
- Key owner/purpose differing from registered inventory.
- Duplicate key versions or mis-mapped aliases.
- Keys in active state when policy requires disabled.
- Imported/restored keys lacking approval references.
- Destroyed keys still appearing in inventory/cache.

Reconciliation should not automatically recreate keys or delete resources to "fix" discrepancies. It generates findings and requires a remediation process with approvals, auditing, and dependency evaluation.

## 27. Java example: modeling the KeyCreated event

Java 17 example using records to represent event metadata. The event contains only key references and non-secret attributes.

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

record KeyCreatedEvent(
        String eventId,
        int schemaVersion,
        Instant occurredAt,
        String principalId,
        String requestId,
        String keyId,
        int keyVersion,
        String keyType,
        String algorithm,
        int keySizeBits,
        String origin,
        String purpose,
        List<String> allowedUsages,
        boolean extractable,
        String provider,
        String policyVersion,
        String outcome) {

    static KeyCreatedEvent success(
            String principalId,
            String requestId,
            EffectiveKeyMetadata metadata) {
        return new KeyCreatedEvent(
                UUID.randomUUID().toString(),
                1,
                Instant.now(),
                principalId,
                requestId,
                metadata.keyId(),
                metadata.keyVersion(),
                metadata.keyType(),
                metadata.algorithm(),
                metadata.keySizeBits(),
                metadata.origin(),
                metadata.purpose(),
                metadata.allowedUsages(),
                metadata.extractable(),
                metadata.provider(),
                metadata.policyVersion(),
                "success");
    }
}

record EffectiveKeyMetadata(
        String keyId,
        int keyVersion,
        String keyType,
        String algorithm,
        int keySizeBits,
        String origin,
        String purpose,
        List<String> allowedUsages,
        boolean extractable,
        String provider,
        String policyVersion) {}
```

This example illustrates schema, not a complete audit framework. `EffectiveKeyMetadata` must be constructed from actual results/metadata of the key manager after the provider confirms the key resource; do not capture sensitive attributes or unverified caller-declared values. `Instant.now()` requires time synchronization and may need `recordedAt` added at the audit sink.

## 28. Java example: emitting the success event only after persistence

The following code illustrates operation ordering with a KeyStore. `AuditOutbox` represents a durable event-writing mechanism; production needs an outbox or equivalent with retries/reconciliation.

```java
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.List;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

interface AuditOutbox {
    void append(KeyCreatedEvent event);
}

interface KeyMetadataResolver {
    EffectiveKeyMetadata describe(String alias, SecretKey key,
                                  String providerName, String purpose,
                                  String policyVersion);
}

final class KeyProvisioningService {
    private final KeyStore keyStore;
    private final Path storePath;
    private final char[] storePassword;
    private final char[] entryPassword;
    private final AuditOutbox auditOutbox;
    private final KeyMetadataResolver metadataResolver;

    KeyProvisioningService(KeyStore keyStore, Path storePath,
                           char[] storePassword, char[] entryPassword,
                           AuditOutbox auditOutbox,
                           KeyMetadataResolver metadataResolver) {
        this.keyStore = keyStore;
        this.storePath = storePath;
        this.storePassword = storePassword;
        this.entryPassword = entryPassword;
        this.auditOutbox = auditOutbox;
        this.metadataResolver = metadataResolver;
    }

    void createAesKey(String principalId, String requestId,
                      String alias, String purpose,
                      String policyVersion) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, new SecureRandom());
        SecretKey secretKey = generator.generateKey();
        EffectiveKeyMetadata metadata = metadataResolver.describe(
                alias, secretKey, generator.getProvider().getName(),
                purpose, policyVersion);

        if (!"AES".equals(metadata.algorithm())
                || !alias.equals(metadata.keyId())) {
            throw new IllegalArgumentException("Key metadata does not match the created entry");
        }

        KeyStore.PasswordProtection protection =
                new KeyStore.PasswordProtection(entryPassword);
        try {
            keyStore.setEntry(alias,
                    new KeyStore.SecretKeyEntry(secretKey), protection);
            try (OutputStream output = Files.newOutputStream(storePath)) {
                keyStore.store(output, storePassword);
            }

            // The event contains metadata only; never include secretKey bytes.
            KeyCreatedEvent event = KeyCreatedEvent.success(
                    principalId, requestId, metadata);
            auditOutbox.append(event);
        } finally {
            protection.destroy();
        }
    }
}
```

This is a skeleton illustrating sequence, not production-ready code. `KeyMetadataResolver` must read effective metadata from the provider/key manager without exporting key material; Java JCA does not have a universal standard API to query all extractability attributes across every provider. With HSM/KMS, obtain key ID, attributes, and provider identity from trusted service responses. File KeyStore updates and the audit outbox are not in the same transaction; if `store` succeeds but `append` fails, durable retries or reconciliation are needed so events are not lost. Never log raw keys, passwords, or `getEncoded()` in events.

## 29. Testing the KeyCreated event

The test matrix must verify both content and emission timing:

| Scenario | Expected result |
|---|---|
| Key created and persisted successfully | Exactly one logical `KeyCreated` |
| Authorization denied | Failure/deny event present, no success event |
| Key generation fails | Failure stage recorded, no KeyCreated recorded |
| KeyStore persistence fails | No success event recorded |
| Audit sink fails after key commit | Event retained in outbox/retry/reconciliation |
| Consumer receives duplicate events | Deduplicate by event ID, preserve raw evidence per policy |
| Delayed event | `occurredAt` and `recordedAt` clearly distinguished |
| Key import | Origin is `imported`, approval/import reference present |
| Key restored | Origin/event indicates restore, backup reference present |
| Key extractability violates policy | Blocked or alerted per policy |
| Event contains raw key/password | Test must fail; secret data must not be serialized |
| New schema version | Consumer compatible or rejects in a controlled manner |

Beyond unit tests, run integration tests with a KMS/HSM sandbox, testing disconnects, retries, dead-lettering, log integrity, and reconciliation.

## 30. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Emitting KeyCreated immediately upon receiving request | Reports key exists even if operation fails | Emit success only after commit |
| Not logging failure events | Cannot investigate denies/provider failures | Log failed events with error category |
| Logging raw keys or plaintext DEKs | Creates another copy of secrets in the audit | Log only metadata/references |
| Omitting origin | Cannot distinguish generated/imported/derived/restored | Add clear provenance |
| Omitting purpose/owner | Orphaned keys, hard to review permissions | Enforce metadata and policies |
| Logging only requested spec | Audit does not know actual configuration | Log effective spec from provider |
| Using timestamp as event ID | Collisions or wrong ordering | Use unique ID and correlation ID |
| Ignoring audit sink failures | Key exists without evidence | Outbox, retries, and reconciliation |
| Non-idempotent consumers | Duplicate events corrupt inventory/alerts | Deduplicate by event ID |
| Allowing audit edit/delete with key creation rights | Attacker can erase traces | Separate permissions and immutable storage |
| Skipping inventory reconciliation | Keys without audits or orphaned events | Periodic reconciliation |
| Retaining excessive data in logs | Increases privacy risk and metadata exposure | Data minimization and retention policies |

## 31. Case study: detecting a key of unknown origin

An operations team discovers a new key in the KMS with purpose `data-encryption`, but inventory shows no owner and the audit dashboard has no matching `KeyCreated` event. The key is active and its policy allows several services to decrypt.

The team does not delete the key immediately because it is unknown which ciphertexts depend on it. They cross-check native KMS audits, request IDs, workload identities, regions, and key inventory; they discover the key was created by a legacy automation script after an audit forwarder lost connectivity. The key has origin `generated` but no valid change ticket or owner.

The team temporarily restricts usage per incident policy, identifies dependencies and encrypted data, assigns an owner/approval after verification, and then rotates to a new key if provenance is insufficiently trustworthy. They restore the audit forwarder, replay events from the origin source, and add reconciliation alerts when a key resource lacks an event. The incident is documented to improve the outbox, monitoring, and access reviews.

## 32. Implementation checklist

- [ ] Clearly define conditions for emitting `KeyCreated`.
- [ ] Distinguish request, attempt, pending, success, and failure.
- [ ] Record event ID, schema version, occurredAt, recordedAt, and correlation ID.
- [ ] Record authenticated principal, workload, role, and approval reference.
- [ ] Record key ID/version, algorithm, size, key type, origin, and effective usages.
- [ ] Record purpose, owner, tenant, environment, and provider/module reference.
- [ ] Distinguish generated, imported, derived, replicated, and restored.
- [ ] Never log raw keys, private keys, seeds, passwords, PINs, or plaintext DEKs.
- [ ] Log failure events and failure stages without exposing secrets.
- [ ] Emit success only after the key resource reaches commit/persistence state.
- [ ] Implement outbox/retry/reconciliation if the audit sink is not transactional.
- [ ] Idempotent consumers handling duplicates, delays, and out-of-order events.
- [ ] Protect audits with append-only/WORM, access separation, and integrity checks.
- [ ] Synchronize time and protect timestamp provenance.
- [ ] Configure detections for anomalies in principal, volume, algorithm, origin, and policy.
- [ ] Periodically reconcile KeyCreated events with key inventory.
- [ ] Maintain retention, privacy, and legal hold policies.
- [ ] Test KMS/HSM, failures, retries, event tampering, and secret leakage.

## 33. Self-check questions

**1. What does a KeyCreated event record?**

It records that a key resource was successfully created, along with actor, key metadata, purpose, provenance, policy, and outcome.

**2. Is receiving a CreateKey request enough to emit KeyCreated?**

No. You must wait until the resource creation operation completes per contract and reaches commit/persistence state.

**3. How does KeyCreateFailed differ from KeyCreated?**

`KeyCreateFailed` records a failed operation; `KeyCreated` records only success.

**4. Why is an event ID needed?**

For unique identification, deduplication, and linking retries/replays.

**5. How does occurredAt differ from recordedAt?**

`occurredAt` is when the action happened; `recordedAt` is when the audit sink durably recorded it.

**6. May KeyCreated contain raw key bytes?**

No. Events contain only metadata/references; raw keys and secrets must stay out of audit logs.

**7. Why must origin be recorded?**

To distinguish generated, imported, derived, replicated, or restored keys and assess provenance.

**8. How does requested spec differ from effective spec?**

Requested spec is the configuration requested by the caller; effective spec is the actual configuration created by the provider.

**9. Why are purpose and owner needed?**

To establish accountability, restrict usages, conduct access reviews, and manage the key lifecycle.

**10. Is an ephemeral key always a KeyCreated event?**

No. A separate `DataKeyGenerated` event may be needed if it is not a long-lived resource.

**11. When is a success event written for a file KeyStore?**

After the entry is stored and the KeyStore is successfully persisted per application contract.

**12. What if the audit sink fails after key creation?**

An outbox, retry, or reconciliation mechanism is needed to ensure the event is not lost.

**13. Why is schema versioning needed?**

So consumers can handle changes to fields and semantics compatibly over time.

**14. Why should timestamps not be used as event IDs?**

Timestamps can collide, suffer clock drift, or arrive out of order; a unique ID is required.

**15. Do audit events replace key inventory?**

No. Events describe history; inventory describes current resource state. Both sources must be reconciled.

**16. Why must failure events be recorded?**

To investigate authorization denials, misconfigurations, quotas, and provider/HSM/KMS errors.

**17. How do you detect a key without an audit event?**

Reconcile key inventory against audit sources and raise a finding when a corresponding event is missing.

**18. Is a hash chain sufficient to protect audit logs?**

Not if an attacker can rewrite the entire log and recompute the chain; checkpoints, permissions, and independent copies must be protected.

**19. Should the entire KMS response be logged?**

No. Select only necessary metadata and strip plaintext keys, credentials, and unnecessary wrapped material.

**20. Does a KeyCreated event prove the key was used securely?**

No. It proves a key creation action; usage, rotation, access, and destruction require separate events and controls.

## 34. Conclusion

The `KeyCreated` event is audit evidence of the origin and initial configuration of a key resource. Events must distinguish requests, attempts, and successful creation; record actor, key ID/version, algorithm, origin, purpose, effective usages, provider, policy, and correlation; and strictly exclude raw key material or credentials.

A reliable system emits success events after the resource is committed, records failure events, ensures events are not lost via outbox/retry/reconciliation, protects logs from tampering, and reconciles audits with key inventory. `KeyCreated` is only the beginning of the audit trail; reading, usage, export, rotation, disabling, backup, restore, and destruction must be recorded separately to track the entire key lifecycle.
