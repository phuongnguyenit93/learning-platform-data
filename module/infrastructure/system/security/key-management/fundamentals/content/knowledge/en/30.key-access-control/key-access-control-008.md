# Export key permission

In a key management system, an application may need to use a key to encrypt, decrypt, sign, or verify signatures. These operations do not mean the application is allowed to take **key material** out of its storage location. **Export key permission** is the permission allowing an identity or workload to export key data outside its original management boundary, either in plaintext or wrapped by another key.

Key export permission carries high risk because the recipient can create additional copies outside the control of the KMS/HSM. If such a copy is exposed, revoking API call permissions or disabling the key on the origin system may not revoke the exported copy. Therefore, a secure design typically disallows exporting key material by default, granting permission only when an approved business need exists and explicitly restricting the key, format, destination, duration, and accountable owner.

## 1. What is export key permission?

Export key permission is the permission to execute an operation that moves key material out of the key store or device managing it. Depending on the platform, the operation may be called export, unwrap, download, retrieve key material, or backup/export. Read the service's exact semantics because similar-sounding names do not necessarily behave identically.

Examples:

- A service is allowed to ask the KMS to encrypt data using a key ID, but not retrieve key bytes.
- Another service is allowed to decrypt ciphertext using the KMS, but not export the underlying key.
- An operations team is allowed to export a key as a wrapped key to migrate to another HSM.
- A recovery workflow is allowed to import or restore a key copy under a dual-control mechanism.

Export permission must be treated as a sensitive administrative permission. It can expand key usage scope beyond the policy, audit, and protection boundary of the original system.

## 2. Distinguishing key usage permission from key material export permission

An important principle is that **having permission to use a key does not mean having permission to extract the key**.

| Permission | Purpose | Does it expose key material? |
|---|---|---|
| `Encrypt` | Request the system to encrypt data using the key | Normally no |
| `Decrypt` | Request the system to decrypt data using the key | Not necessarily; plaintext is returned while key material can stay in KMS/HSM |
| `Sign` | Request signing data using a private key | Not necessarily; signing can occur inside the HSM |
| `Verify` | Verify a signature using a public key | Does not expose secret keys |
| `WrapKey` | Wrap a key using a permitted wrapping key | Does not necessarily export the key in plaintext; output is a wrapped key |
| `UnwrapKey` | Unwrap a wrapped key within a permitted boundary | May return plaintext key material or create a key handle depending on API and provider |
| `ExportPlaintext` | Export key material in plaintext | Yes; this is a high-risk permission |
| `ExportWrapped` | Export key material wrapped by a target key | Creates a key copy, though protected by the wrapping key |
| `ImportKey` | Bring key material into a new management store | Not an export, yet a sensitive operation in migration workflows |

Specific operation names depend on the KMS/HSM. The table above describes conceptual meanings. When designing IAM policies, rely on the provider's actual APIs and behavior, not just permission names.

If an application only needs to encrypt/decrypt or sign, grant permission for that exact operation. Do not grant export permission simply so the application can perform the same operation itself using a software library.

## 3. How do plaintext export and wrapped export differ?

Two common export forms exist:

| Form | Output contents | Risks and requirements |
|---|---|---|
| Plaintext export | Key material in plaintext, directly usable with the corresponding algorithm | Very high risk; recipient, memory, temp files, logs, and transport channels can expose the key |
| Wrapped export | Key material encrypted/wrapped by an approved wrapping key | Reduces exposure risk in transit and at rest; still creates a key copy and requires controlling the wrapping key, destination, and unwrap permissions |

Wrapped export does not mean the key cannot be exposed. If the wrapping key is compromised, or if the recipient has overly broad unwrap permissions, the wrapped copy can be turned into usable key material. Verify the wrapping algorithm, data authentication method, key usage, key ID, and compatibility between the two systems.

Do not use a user-chosen password directly as a wrapping key. If a protocol allows password-based wrapping, use an appropriate KDF, salt, and approved parameters. In KMS/HSM environments, prefer an independently managed wrapping key with an explicit policy.

## 4. Why is export permission high risk?

Once key material leaves the KMS/HSM, the origin system may no longer control:

- Who holds copies and how many additional copies they have made.
- Which servers, containers, devices, or environments use the key.
- How many backups, snapshots, temporary files, or artifacts contain the key.
- Whether the recipient further shares the key or uses it outside approved purposes.
- Whether revoking permissions on the origin system affects exported copies.

If a private signing key is exported, anyone holding the copy can sign data outside the HSM without generating audit events at the HSM. If a DEK is exported, the copy holder can decrypt captured ciphertext without calling the KMS. If a KEK is exported, the blast radius can encompass many DEKs wrapped by that KEK.

Therefore, exportability should be decided at key creation time if the platform supports making the attribute immutable afterward. For root keys, critical signing keys, or KEKs, choosing non-exportable significantly reduces the risk surface.

## 5. Non-exportable keys and opaque key handles

A **non-exportable key** is a key configured or protected such that key material cannot be exported outside the protection boundary via permitted APIs. Applications can still use the key via a handle or representative object provided by the provider.

Example with an HSM:

1. The key is generated inside the device.
2. The HSM stores key material within the hardware boundary.
3. The application receives a key handle or Java representative object.
4. The application calls `sign`, `decrypt`, `unwrap`, or another policy-permitted operation.
5. The HSM executes the operation internally and returns the result without needing to return private key bytes.

In Java, `Key.getEncoded()` may return `null` if the provider does not support exporting the key's encoding. For non-exportable HSM keys, the Java object typically acts as a reference to the key inside the device. However, `getEncoded() == null` is not strong standalone proof that a key is truly unexportable; check attributes and policies at the provider/HSM.

A non-exportable key can still be abused if an attacker compromises an identity permitted to invoke cryptographic operations. Therefore, restrict usage permissions, scope, call counts, data context, and monitor anomalous behavior.

## 6. Who should have key export permission?

Export permission should be granted only to identities with a specific, approved duty. Examples that may require this permission include:

- Key migration workflows between two KMS/HSMs when the provider or architecture changes.
- Key recovery from protected backups under a disaster recovery procedure.
- Transferring a wrapped key to another device or protection domain.
- Legacy system integrations that strictly require receiving key material and cannot be changed immediately.

Entities that should generally not have export permission:

- Application accounts that only need to call encrypt/decrypt/sign.
- Developers or routine CI jobs.
- Infrastructure administration accounts not tasked with managing key material.
- Production workloads that do not need to take keys outside the KMS/HSM.

Do not use shared accounts for export operations. Each request must tie to an identified individual or workload identity, ticket/change record, purpose, key ID, destination, and permission duration.

## 7. Designing IAM policies for export

IAM policies must separate key usage permissions from export permissions. A conceptual policy model:

```json
{
  "principal": "key-migration-service",
  "resource": "key/prod/data-kek-v3",
  "actions": [
    "kms:DescribeKey",
    "kms:ExportWrappedKey"
  ],
  "conditions": {
    "destinationKey": "hsm://target-domain/migration-wrap-key",
    "exportFormat": "wrapped",
    "changeTicket": "approved",
    "expiresAt": "2026-12-31T23:59:59Z"
  }
}
```

This is an illustrative policy, not a specific provider's syntax. Action names and conditions must be mapped to the actual IAM model. A good policy should restrict:

- Specific principal, preferring short-lived workload identity.
- Specific key ID and key version, without broad wildcards.
- Only permitted export type, preferring wrapped export.
- Authenticated and approved wrapping key or destination.
- Purpose, ticket, duration, and environment.
- Export count or quota limits if supported by the platform.
- Separated requester and approver when required by risk level.

Do not grant `Export*` across the entire key namespace to a group simply because they hold KMS administration roles. Permissions to manage metadata, rotate, disable, schedule deletion, and export key material should be separated.

## 8. RBAC, ABAC, and separation of duties

**RBAC (Role-Based Access Control)** assigns permissions by roles, such as `KeyOperator`, `KeyAuditor`, and `KeyMigrationApprover`. This is easy to manage, but can grant overly broad access if a role contains many sensitive actions.

**ABAC (Attribute-Based Access Control)** decides based on attributes of the principal, resource, and request, such as environment, key classification, owner, destination, ticket, duration, and approval status. ABAC is useful for constraining exports per scenario.

A workflow with separation of duties can include:

1. The requester states key ID, justification, destination, export format, and needed duration.
2. The key owner confirms business need and dependent data.
3. Security/key custodians approve risk and protection method.
4. The system grants temporary permission to the exact workload or operator.
5. An independent person/group confirms the operation if policy requires dual control.
6. The system logs an audit record and automatically revokes the permission after expiration.

Approvers should not self-approve their own requests for highly classified keys. Dual control or quorum approval reduces the risk of a single account exporting keys without authorization.

## 9. Controls at the KMS and HSM

KMS/HSMs typically provide different control layers:

| Control layer | Questions to verify |
|---|---|
| Key attributes | Is the key marked exportable/non-exportable at creation? Can the attribute be changed later? |
| IAM/policy | Which principals can call export, wrap, unwrap, decrypt, or sign? |
| Key usage | Is the key restricted to purposes like encrypt/decrypt, sign/verify, or wrap/unwrap? |
| Wrapping policy | Which wrapping keys are allowed to protect exported keys? |
| HSM boundary | Does key material leave the device? Is there a separate secure backup/clone mechanism? |
| Approval | Are dual control, quorum, or out-of-band approvals supported? |
| Audit | Are principal, key ID, action, destination, result, and timestamp recorded? |
| Lifecycle | Can copies/versions be disabled, rotated, revoked, or destroyed? |

Some HSMs support attributes similar to `CKA_SENSITIVE` and `CKA_EXTRACTABLE` in the PKCS#11 model. `CKA_SENSITIVE` indicates sensitive key material; `CKA_EXTRACTABLE` controls extractability according to token/provider semantics. Check the specific HSM and provider documentation; never assume all devices implement attributes identically or allow changing them after key creation.

Internal HSM backup or replication is not necessarily identical to standard export. Vendors may use domain keys, wrapping keys, or dedicated quorum mechanisms to migrate/recover keys. Treat this as a privileged workflow and verify the device's exact protection model.

## 10. Exporting keys in Java KeyStore and JCA

Java provides APIs to retrieve keys, but export capability depends on the provider and key type.

```java
import java.security.Key;
import java.security.KeyStore;

KeyStore keyStore = KeyStore.getInstance("PKCS11", hsmProvider);
keyStore.load(null, pin);

Key key = keyStore.getKey("payment-signing-key", null);
if (key == null) {
    throw new IllegalStateException("Key alias not found");
}

byte[] encoded = key.getEncoded();
if (encoded == null) {
    // Provider does not expose key encoding via this API.
    // Continue using key handle with Signature/Cipher per policy.
} else {
    // Only process encoding if export has been permitted by policy.
    java.util.Arrays.fill(encoded, (byte) 0);
}
```

The example above only illustrates API behavior. With HSMs, how PKCS#11 and PINs are loaded depends on provider configuration; `load(null, pin)` is not universal across all providers. Never treat `getEncoded()` returning `null` as a substitute for HSM export policies. Conversely, if a provider returns a byte array, the application must treat it as sensitive key material and proceed only with approved export permission.

Do not call `getEncoded()` merely to inspect a key in production if the application does not need to export the key. For signing operations, pass the `PrivateKey` object to `Signature.initSign()` so the provider can execute signing via the key handle inside the HSM without exporting private key bytes.

## 11. Secure wrapped key export workflow

When key migration is necessary, wrapped export generally lowers risk compared to plaintext export. The workflow must be designed end-to-end:

1. Confirm purpose, key ID, version, owner, classification, and destination.
2. Verify the target system and approved wrapping key.
3. Check wrapping algorithm, format, key usage, and compatibility.
4. Approve temporary export permission under RBAC/ABAC and dual control if needed.
5. Perform export in wrapped form; never write plaintext key material to temporary files.
6. Transmit the wrapped package over an authenticated, encrypted, access-controlled channel.
7. Import/unwrap at the target HSM/KMS using the granted identity and permissions.
8. Verify key ID, fingerprint/metadata, key usage, and ability to perform expected operations.
9. Revoke temporary export permission and confirm unintended copies are handled.
10. Record audit outcomes and update inventory/ownership.

If the export format contains metadata such as algorithm, key size, usage, or origin, verify integrity and bind metadata to key material. Never allow the recipient to arbitrarily expand key usage upon import.

## 12. Export, backup, replication, and key wrapping

These concepts are related but not interchangeable:

| Activity | Goal | Primary controls |
|---|---|---|
| Export | Move key material out of a management store | Export permission, destination, format, audit |
| Backup | Ensure recoverability upon device or data loss | Backup encryption, duty separation, quorum, retention, and recovery testing |
| Replication | Maintain copies in another service/device domain | Trust relationships, state synchronization, policy, and audit |
| Key wrapping | Encrypt a key using another wrapping key | Wrapping algorithm, wrapping key, integrity, and metadata |
| Import | Bring key material or wrapped keys into a target store | Import permission, source verification, usage, and owner |

A backup may remain entirely within the HSM's protection domain and never be exported as raw key bytes. A wrapped export package can be used in migration workflows without automatically serving as a complete backup. Clearly define the goal and semantics of each operation.

## 13. Auditing and detecting anomalous exports

Every export operation must generate a traceable audit event. At a minimum, log:

- Requesting principal and workload.
- Key ID, version, key type, and owner.
- Action: plaintext export, wrapped export, wrap, unwrap, import, or backup.
- Destination or wrapping key ID.
- Request, approval, execution timestamps, and outcome.
- Ticket/change/incident reference, justification, and approver.
- Policy version, request context, and errors if any.

Do not log key material, passwords, PINs, or plaintext secrets into audit logs. Even for wrapped exports, classify the data package as sensitive because anyone possessing the wrapping key can open it.

Anomalous indicators can include exports after hours or outside change windows, bulk exports, new principals, unfamiliar destinations, plaintext exports when only wrapped is allowed, repeated failures, or export requests for highly classified keys. Configure alerts, rate limits, and temporary locking mechanisms when suspicious behavior is detected.

## 14. Responding when export permissions or key material are abused

If an unauthorized export is detected, treat the key material as potentially having left the trust boundary. Response steps:

1. Block the principal or workload performing the export; revoke related administrative sessions and credentials.
2. Disable export permissions in policy and check for unauthorized policy changes.
3. Identify key ID/version, export type, wrapping key, destination, timestamp, and operation count.
4. Assess whether key material is plaintext or wrapped, who can unwrap it, and where copies may exist.
5. If the key is exposed or copy scope cannot be verified, generate a new key and migrate workloads/data per plan.
6. For signing keys, evaluate certificates, signatures, and certificate revocation needs.
7. For DEKs/KEKs, identify dependent ciphertexts and wrapped DEKs; rewrap or re-encrypt if risk requires.
8. Preserve audit logs, HSM events, and approval evidence for investigation.
9. Revoke or destroy the old key once dependent data and backups are handled per policy.
10. Update policies, test controls, and re-rehearse the export workflow.

Simply deleting an export file or revoking API call permissions is insufficient if copies were created elsewhere. Identify recipients and copies that may exist in filesystems, backups, artifacts, memory dumps, logs, or external devices.

## 15. Export key permission design checklist

- Deny export by default; grant only when an approved use case exists.
- Separate encrypt/decrypt/sign permissions from key material export permissions.
- Classify keys and determine whether they can be marked non-exportable at creation.
- Prefer HSM/KMS keeping keys inside the protection boundary and providing crypto operations via API.
- If migration is required, prefer wrapped export with an authenticated, approved wrapping key and destination.
- Restrict principal, key ID/version, key usage, destination, duration, and export count.
- Combine RBAC with ABAC; apply dual control/quorum for sensitive keys.
- Verify provider-specific semantics for export/backup/replication/import.
- Protect temporary files, memory, transport, and backups; never log plaintext key material.
- Record immutable audits and alert on anomalous exports.
- Maintain procedures for verifying imports, revoking temporary permissions, and handling copies.
- Maintain playbooks for rotation, revocation, re-encryption, and destruction if key material is compromised.

Export key permission is one of the most sensitive permissions in key access control. Good design begins by keeping key material inside the protection boundary and allowing applications to invoke only the required cryptographic operations. When a valid need to export a key exists, permissions must be restricted by identity, key ID, purpose, format, destination, and duration; workflows require independent approval, auditing, and copy-handling plans. These controls help organizations maintain control over keys throughout provisioning, usage, migration, rotation, and destruction.

## References

- [NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-130: A Framework for Designing Cryptographic Key Management Systems](https://csrc.nist.gov/pubs/sp/800/130/final)
- [OASIS PKCS #11 Cryptographic Token Interface Base Specification](https://docs.oasis-open.org/pkcs11/pkcs11-base/v3.1/os/pkcs11-base-v3.1-os.html)
- [Java SE API: `java.security.Key`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/Key.html)
- [Java SE API: `java.security.KeyStore`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyStore.html)
