# Read key permission

## Learning objectives

After this lesson, you will be able to:

- Explain the meaning and scope of read key permission in a cryptographic key management system.
- Distinguish reading metadata, reading public keys, exporting raw key material, and using keys via cryptographic operations.
- Design RBAC, ABAC, and policies by principal, key, action, purpose, tenant, and environment.
- Apply least privilege, default deny, separation of duties, and lifecycle-based access control.
- Understand differences in read permissions across Java KeyStore, secret managers, HSM/PKCS#11, and KMS.
- Protect key material in memory, caches, logs, backups, and operational channels.
- Test policies, audit access, and handle emergency access or suspected compromise scenarios.

## 1. What is read key permission?

Read key permission is an authorization that allows a principal to access information or key material of a cryptographic key. However, the word “read” can carry multiple meanings. A secure system must explicitly define whether the principal is allowed to read metadata, public keys, secret/private key bytes, or only invoke an operation using the key.

For example, a service may need to know the algorithm and key version to choose how to decrypt, without retrieving the raw AES key from the KMS. A verifier needs the public key to verify signatures, without needing the private signing key. An application may need to call `Decrypt` or `Sign` without being allowed to export key material.

Therefore, all operations should not be bundled into a single generic `read` permission. Read permissions must be divided into actions with clear security semantics, tied to a specific key, specific principal, and approved usage purpose.

## 2. Four types of access often conflated as read

| Access type | Contents | Typical sensitivity |
|---|---|---|
| Read metadata | Alias, key ID, algorithm, size, state, owner, version, creation time | Low to medium; metadata can still be sensitive |
| Read public key | Retrieve public key or certificate to verify/encrypt | Usually public; requires ensuring integrity and provenance |
| Export key material | Retrieve raw secret key or private key bytes | Very high; can break key boundary control |
| Use key | Invoke Encrypt, Decrypt, Sign, Verify, Wrap, Unwrap, or Derive | Depends on operation; does not imply key export |

A good policy distinguishes at minimum `DescribeKey`, `GetPublicKey`, `ExportKeyMaterial`, and each cryptographic operation. Actual action names depend on the product; the names in this lesson are conceptual descriptions, not a universal API standard across all KMS/HSM platforms.

## 3. Reading a key does not mean using a key

Reading metadata tells the application a key exists and what its state is. Using a key allows requesting the module to perform an operation. Exporting key material allows the caller to receive the underlying secret.

Examples:

- An API gateway can read a public key to verify JWTs without having permission to sign tokens.
- A service may be permitted to call `Decrypt` for a specific key without being allowed to `Export` the raw key.
- An operator can view key metadata and audit history without being permitted to call `Decrypt`.
- An application can call `Sign` inside an HSM using a non-exportable key handle without reading private key bytes.

This is a core principle when designing HSM/KMS systems: prefer granting permission to use keys via controlled operations rather than granting permission to retrieve key material into the process.

## 4. Secret keys, private keys, and public keys have different read levels

| Key type | Read/export | Use key |
|---|---|---|
| Symmetric secret key | Raw bytes must generally remain strictly secret | Encrypt/decrypt, MAC, wrap/unwrap, derive per purpose |
| Asymmetric private key | Raw private material must be strictly protected | Sign, decrypt, key agreement |
| Asymmetric public key | Can be distributed publicly, but source must be authenticated | Verify, encrypt, key agreement |
| Opaque HSM key handle | Handle may be exposed to the application, but contains no raw key | Invoke operations via HSM provider/session |

A public key can be public, yet that does not mean every public key is trustworthy. Verifiers must know which issuer, purpose, and version a public key belongs to. Attackers can substitute public keys or certificates to forge trust relationships if the distribution source is not authenticated.

## 5. Why is exporting key material dangerous?

Once raw key material leaves the protection boundary, it can be copied to heap memory, dumps, temporary files, logs, backups, artifacts, or an operator's machine. Those copies are difficult to inventory and difficult to revoke.

If a principal exports an AES key, they can decrypt every ciphertext dependent on that key within accessible data. If they export an HMAC secret, they can forge MACs. If they export a private signing key, they can issue forged signatures or tokens until verifiers remove that key from their trust set.

Export permissions should generally be denied by default. If a BYOK, migration, or backup use case requires export, it must have a dedicated workflow, approvals, wrapping, destination controls, auditing, and a plan for deleting temporary copies.

## 6. Access control model: principal, resource, action, and context

A key access decision can be modeled using the following components:

- **Principal:** user, service account, workload identity, operator, or automation.
- **Resource:** key ID, key version, key alias, tenant, or key collection.
- **Action:** describe, read public key, export, encrypt, decrypt, sign, verify, wrap, unwrap, rotate, disable, or destroy.
- **Context:** purpose, tenant, environment, network, device, workload identity, request attributes, approval, and time.
- **Decision:** allow or deny, along with the applied policy/rules.

```mermaid
flowchart TD
    REQ[Access request] --> AUTH[Authenticate principal]
    AUTH --> POLICY[Evaluate policy]
    POLICY --> P[Principal and role]
    POLICY --> R[Key resource and version]
    POLICY --> A[Requested action]
    POLICY --> C[Context and purpose]
    P --> DEC{Decision}
    R --> DEC
    A --> DEC
    C --> DEC
    DEC -->|Allow| OP[Enforce operation]
    DEC -->|Deny| NO[Reject request]
    OP --> AUD[Audit decision and result]
    NO --> AUD
```

Authenticating identity alone is insufficient. A valid principal may still request an action incompatible with its role or the key resource.

## 7. RBAC and ABAC

Role-Based Access Control (RBAC) grants permissions through roles. For example, `token-verifier` has permission to read public keys and verify, while `key-custodian` has permission to execute backup workflows upon approval.

Attribute-Based Access Control (ABAC) evaluates attributes of the principal, key, and request context. For example, service `billing-prod` may only decrypt keys belonging to the request's tenant when the environment is production and purpose is `invoice-read`.

| Model | Advantages | Risks to control |
|---|---|---|
| RBAC | Easy to understand, easy to audit, suits stable roles | Overly broad roles or accumulation of permissions |
| ABAC | Expresses tenant, purpose, environment, and context | Complex policies, hard to test if attributes are untrustworthy |
| Hybrid | Roles define permission groups; attributes restrict scope | Requires consistent governance of policies and attribute sources |

In multi-tenant or multi-service systems, hybrid RBAC/ABAC is often useful. Never take tenant ID or purpose from caller-modifiable data without verifying them against trusted identity and authorization context.

## 8. Least privilege and default deny

Least privilege means a principal receives only the minimum permissions necessary for its job. Default deny means a request is denied unless an explicit allow rule exists.

When granting read key permissions:

- Grant access only to the exact required key or key group.
- Grant only necessary actions; do not grant `*` or vault-wide administrative permissions.
- Restrict by environment, tenant, purpose, and workload identity.
- Separate metadata read permissions from key export permissions.
- Separate key usage permissions from policy modification or key destruction permissions.
- Set expiration on temporary permissions and review periodically.

Do not use a secret alias as a substitute for authorization. Knowing a key name must never equate to having permission to access it.

## 9. Read permissions in Java KeyStore

Java `KeyStore` provides APIs to read entries by alias. For instance, `getKey`, `getEntry`, or `getCertificate` can return the corresponding key/certificate if permitted by the provider and protection parameters.

```java
Key key = keyStore.getKey(alias, entryPassword);
KeyStore.Entry entry = keyStore.getEntry(
        alias,
        new KeyStore.PasswordProtection(entryPassword));
```

Entry passwords protect entry recovery according to provider semantics. They do not inherently create a complete authorization model. If multiple users/processes can read the KeyStore file and password, they may share the same access capabilities.

Therefore, combine:

- OS file permissions and service identities.
- Secret/password retrieval policies.
- Separating aliases and KeyStores by environment or purpose when appropriate.
- Controlling who can call `getKey`/`getEntry`.
- Avoiding exporting keys via `getEncoded()` unless necessary.
- Auditing read and usage operations as required.

## 10. `getEncoded()` and the export boundary

`Key.getEncoded()` may return raw or encoded key material if the provider allows export. For opaque/non-exportable keys, the method may return `null`.

```java
byte[] encoded = key.getEncoded();
if (encoded == null) {
    // The provider does not expose an encoded key representation.
}
```

Do not call `getEncoded()` merely to test whether a key is operational. Execute an approved test operation or read provider-supplied metadata instead.

If raw bytes are returned, treat them as secrets: do not log them, do not arbitrarily serialize them, do not retain them in long-lived caches, and overwrite temporary buffers whenever possible. Overwriting a single array does not guarantee the JVM/provider has erased all copies.

## 11. Read permissions with HSM/PKCS#11

In an HSM, key objects can be created with attributes such as sensitive or non-extractable. An application can receive a handle to invoke `Sign`, `Decrypt`, or `Wrap` without being able to read the raw private/secret key.

Concepts to distinguish:

- **Object visibility:** whether the principal/session can see the object or search for it by label/ID.
- **Attribute read:** whether reading object metadata/attributes is permitted.
- **Extractability:** whether key material can be exported from the HSM.
- **Operation permission:** whether the key is allowed to sign/decrypt/unwrap/derive.
- **Administration:** who is allowed to create, edit attributes, back up, restore, or destroy objects.

Specific PKCS#11 attributes and authorization mechanisms depend on the HSM/provider. Do not assume all HSMs use the same role model or identical semantics for `CKA_SENSITIVE`, `CKA_EXTRACTABLE`, and login roles.

## 12. Read permissions with KMS

A KMS typically separates control-plane actions from cryptographic data-plane actions. Conceptual examples:

| Group | Example actions | Receives raw key? |
|---|---|---|
| Metadata | Describe key, list aliases, read state | Usually no |
| Public material | Get public key or certificate | May return public bytes |
| Cryptographic operation | Encrypt, decrypt, sign, verify, wrap, unwrap | Usually returns operation output, not the KEK |
| Export/import | Export or import key material if supported by service | Can cause key material to leave boundary |
| Lifecycle/admin | Create, rotate, disable, schedule deletion, policy update | Does not necessarily read key material |

Actual action names and permissions vary across KMS services. A `Decrypt` permission does not mean the caller can `GetKeyMaterial`; a `Describe` permission likewise does not mean `Decrypt`.

Policies must bind key ID, principal, action, resource conditions, encryption context, and environment. With envelope encryption, the KMS can require encryption context to match tenant/object/purpose to prevent ciphertext from being shifted into another context.

## 13. Secret manager vs. KMS

A secret manager typically stores and returns secrets such as credentials or configuration—for example, database passwords, API tokens, certificate bundles, or certain secret bytes. A KMS typically provides key management and cryptographic operations.

If a raw AES key is stored as a secret in a secret manager, principals with secret-read permission can obtain key bytes and perform crypto locally outside the service. If a non-exportable KMS key is used, principals may only be permitted to invoke operations without receiving the KEK.

Choose the service by purpose:

- Credentials that applications must read to connect to other systems: secret manager.
- KEKs that must stay inside a cryptographic boundary and only allow operations: KMS/HSM.
- DEKs needed in memory to encrypt an object: short-lived plaintext DEKs may be obtained from KMS under the envelope pattern, with proper access policies and cleanup.

Do not assume all secrets are cryptographic keys or that all keys should be stored as readable secrets.

## 14. Public key read permissions and JWKS

Public keys are typically published so multiple verifiers can verify signatures. Permission to read public keys can be broader than permission to read private keys, yet the integrity of the key set must still be protected.

Verifiers should:

- Fetch JWKS from issuer metadata or a trusted configured endpoint.
- Authenticate TLS and issuer identity.
- Check `kid`, `kty`, `use`, `key_ops`, `alg`, and key parameters.
- Never fetch keys from an arbitrary URL inside a token header.
- Cache per policy and have a refresh mechanism during rotation.
- Handle revoked or compromised keys with explicit invalidation.

Public keys may be public; key substitution can still forge tokens if an attacker alters the JWKS source or trust configuration.

## 15. DEK read permissions in envelope encryption

Envelope encryption typically uses a DEK to encrypt data and a KEK to wrap the DEK. Applications may need to receive a plaintext DEK briefly to process data, without needing to read the raw KEK.

A sound design:

1. The service is permitted to request `Decrypt`/`Unwrap` with the exact KEK and context.
2. The KMS verifies principal, key policy, and encryption context.
3. Plaintext DEK is returned only to the authorized workload.
4. The service uses the DEK for the authorized object.
5. The service clears references/buffers when done and never writes the DEK to disk/logs.
6. Audits record key ID, operation, principal, context, and outcome.

If a service can call `Decrypt` on any wrapped DEK, its permissions may be broader than intended. Bind context, tenant, object, purpose, and enforce authorization at the application layer.

## 16. Multi-tenancy and key isolation

In multi-tenant systems, key read permissions must be constrained by tenant. Do not rely on a tenant ID in the request body if the caller can alter it.

Models:

- A dedicated key per tenant.
- A shared KEK, with policies and encryption context separating tenants.
- A key hierarchy by organization, tenant, and data domain.
- Per-object or per-DEK keys with a centrally managed KEK.

The choice depends on isolation requirements, cost, throughput, KMS limits, and recovery. If a shared KEK is used, context binding and authorization must prevent one tenant from exercising another tenant's permissions.

Policies should simultaneously check principal tenant, key tenant, object tenant, and purpose. Logs must retain correlation without exposing raw keys or sensitive data.

## 17. Separation of duties

A single principal should not simultaneously self-grant permissions, export keys, modify audits, and delete evidence. Separation of duties divides sensitive operations across roles.

Examples:

| Role | Grantable permissions | Permissions to separate |
|---|---|---|
| Application workload | Decrypt/Sign on designated keys | No policy admin or export |
| Security administrator | Manage policies/roles | Must not arbitrarily use business keys |
| Key custodian | Participate in backup/restore or ceremonies | Must not self-approve alone |
| Auditor | Read audits and metadata | Must not edit policies or use keys |
| Data owner | Approve purpose/retention | Does not necessarily hold raw key permissions |

For export, backup, restore, import, and destroy, consider dual control or M-of-N approval. Approvers should not simultaneously be the sole executors if the threat model requires separation.

## 18. Temporary permissions and break-glass

Break-glass is emergency access for extraordinary situations, such as recovering services or handling incidents. These permissions must be strictly controlled:

- Requires an incident/ticket and concrete justification.
- Minimum key/action scope.
- Short duration and automatic expiration.
- Independent approval or quorum when appropriate.
- Audit logging unmodifiable by the emergency permission user.
- Immediate alerts when the permission is activated.
- Post-incident review and permission revocation.

Do not use break-glass as a routine operational path. Never store emergency credentials in plaintext in wikis, source code, or shared files.

## 19. Access reviews and obsolete permissions

Key read permissions can outlive their original need without a review process. When services change owners, switch environments, or stop using a key, old roles may still retain access.

Access reviews must:

1. List principals, keys, and actions currently granted.
2. Reconcile against owners, service inventory, and current dependencies.
3. Confirm permissions are still needed for a valid purpose.
4. Revoke broad permissions, unused permissions, or departed/retired principals.
5. Check service accounts, CI/CD, backup jobs, and support roles.
6. Record the reviewer, timestamp, decision, and exceptions.

Do not inspect only role names. A policy can inherit permissions from groups, organization policies, or other resource policies; effective permissions must be evaluated.

## 20. Caching and key material in memory

Applications may cache metadata, public keys, or plaintext DEKs to reduce latency. Each cache type carries different risks.

- Metadata cache: must handle changes in key state and permissions.
- Public key cache: must refresh upon key rotation/revocation.
- HSM handle/session: must protect sessions and operation permissions.
- Plaintext DEK cache: increases duration and scope of key material residing in the process.
- HMAC secret/private key bytes cache: can expand blast radius if the process is compromised.

Set TTLs and invalidation according to the threat model. Do not cache raw keys longer than necessary. When a principal is revoked, determine which caches still permit operations, which processes must restart, and which key references must be invalidated.

## 21. Logging and auditing for read key permissions

Audits must answer who accessed which key, performed which action, at what time, and under which policy.

Log:

- Principal/workload identity and role.
- Key ID/version or canonicalized alias.
- Action: describe, get public key, export, decrypt, sign, unwrap, rotate...
- Verified purpose, tenant, and context.
- Allow/deny decision, policy version, and approval reference.
- Timestamp, source workload, request/correlation ID.
- Operation result and non-sensitive error category.
- Changes to policies, roles, key attributes, and break-glass events.

Do not write raw keys, passwords, PINs, plaintext DEKs, bearer tokens, or data plaintext into audits. Audit logs must be protected from modification/deletion by the audited principals and have appropriate retention.

## 22. Java example: checking authorization before reading a KeyStore entry

The example below illustrates an application checking principal and action before calling `KeyStore.getEntry`. This is an application-layer check; production must have independent enforcement at the OS, secret manager, HSM/KMS, or service boundary. If the same process can bypass the guard and read the file/password directly, this guard is not a final security boundary.

```java
import java.security.KeyStore;
import java.security.Principal;
import java.util.Set;
import javax.crypto.SecretKey;

enum KeyAction {
    READ_METADATA,
    READ_PUBLIC_KEY,
    EXPORT_SECRET_KEY,
    USE_FOR_DECRYPT
}

record KeyRequest(Principal principal, String keyAlias,
                  String tenantId, String purpose, KeyAction action) {}

interface KeyPolicy {
    boolean allows(KeyRequest request);
}

final class KeyStoreReader {
    private final KeyStore keyStore;
    private final KeyPolicy policy;

    KeyStoreReader(KeyStore keyStore, KeyPolicy policy) {
        this.keyStore = keyStore;
        this.policy = policy;
    }

    SecretKey readSecretKey(KeyRequest request, char[] entryPassword)
            throws Exception {
        if (request.action() != KeyAction.EXPORT_SECRET_KEY) {
            throw new SecurityException("Wrong action for secret-key export");
        }
        if (!policy.allows(request)) {
            throw new SecurityException("Key access denied");
        }

        KeyStore.ProtectionParameter protection =
                new KeyStore.PasswordProtection(entryPassword);
        try {
            KeyStore.Entry entry = keyStore.getEntry(
                    request.keyAlias(), protection);
            if (!(entry instanceof KeyStore.SecretKeyEntry secretEntry)) {
                throw new SecurityException("Expected SecretKeyEntry");
            }
            return secretEntry.getSecretKey();
        } finally {
            if (protection instanceof KeyStore.PasswordProtection passwordProtection) {
                passwordProtection.destroy();
            }
        }
    }
}
```

In real systems, do not grant `EXPORT_SECRET_KEY` if the service only needs to decrypt. Create a dedicated API allowing only the needed operation; with HSM/KMS, use a key handle or remote cryptographic operation so raw keys do not leave the boundary. Caller-owned password buffers should also be cleared when finished.

## 23. Java example: separating metadata access from crypto operations

A service may need to read key algorithm and state while only being permitted to invoke a specific operation. Actions can be modeled explicitly in policy:

```java
enum KeyPermission {
    DESCRIBE,
    GET_PUBLIC_KEY,
    SIGN,
    VERIFY,
    ENCRYPT,
    DECRYPT,
    WRAP,
    UNWRAP,
    EXPORT_MATERIAL,
    ROTATE,
    DISABLE,
    DESTROY
}

record KeyGrant(String principalId, String keyId,
                KeyPermission permission, String environment,
                String purpose) {}

boolean isAllowed(KeyGrant grant, String caller, String key,
                  KeyPermission action, String environment,
                  String purpose) {
    return grant.principalId().equals(caller)
            && grant.keyId().equals(key)
            && grant.permission() == action
            && grant.environment().equals(environment)
            && grant.purpose().equals(purpose);
}
```

This is a modeling example, not a production policy engine. Production must authenticate principals from trusted workload identities, obtain tenant/purpose from verified context, support deny rules and policy versioning, and enforce permissions at the KMS/HSM or key management service.

## 24. Testing read key permissions

The test matrix must include both allowed and denied cases:

| Scenario | Expected outcome |
|---|---|
| Workload reads metadata of assigned key | Allow |
| Workload with only `Decrypt` requests raw key export | Deny |
| Verifier reads public key of right issuer | Allow |
| Verifier requests private signing key | Deny |
| Tenant A service requests tenant B key | Deny |
| Staging service accesses production key | Deny |
| Principal disabled while cache retains old grant | Deny after designed invalidation/revocation mechanism |
| Caller alters purpose in request | Deny if purpose is unverified |
| Break-glass expired | Deny |
| Policy engine/KMS unavailable | Fail closed for sensitive operations |
| Operator has audit read permission but no decrypt permission | Audit allow, decrypt deny |

Test effective permissions, group inheritance, resource policies, network paths, and cached credentials. A single unit test of an authorization function is insufficient to prove KMS/HSM enforcement.

## 25. Handling misgranted read permissions or exposed keys

If a principal is discovered to have unintended export or read key material permissions:

1. Identify the principal, key ID/version, action, and duration the permission existed.
2. Revoke associated grants, roles, credentials, and sessions.
3. Inspect audits, data access, logs, heap/core dumps, CI artifacts, and backups.
4. Determine whether key material may have been exported or copied.
5. If compromise is possible, rotate/revoke keys according to use cases and dependencies.
6. Re-encrypt or rewrap data as needed; never just delete the permission and consider the key safe.
7. Invalidate caches, restart workloads, or revoke sessions per runbook.
8. Preserve evidence and conduct a post-incident access review.

Revoking permissions prevents future access, but does not erase copies of the key an attacker already obtained. Whenever a raw key may be exposed, treat it as a key compromise.

## 26. Case study: API only needs decrypt but was granted export permission

An invoicing service needed to decrypt DEKs wrapped by a KEK in the KMS. The initial policy granted read key permission to the service, and the implementation saved the raw KEK in configuration for local decryption. When a container was compromised, the attacker retrieved the key and could decrypt data outside the service.

The team changed the design: the KEK remains in the KMS/HSM; the service may only call `Decrypt`/`Unwrap` on the specific key ID with encryption context containing tenant, object, and purpose. The service receives the plaintext DEK briefly, decrypts only the authorized object, and releases references/buffers. The service has no permission to `Export`, `Describe` the entire key store, change policies, or destroy keys.

Audits log principal, key ID, operation, context, decision, and request ID. Policy tests verify tenant mismatch, purpose mismatch, staging-to-production, and export requests are all denied. The team also restricted DEK lifetime in memory and established an incident procedure if the workload is compromised.

## 27. Anti-patterns to avoid

1. **A single `read` permission covering everything.** Fails to distinguish metadata, public keys, raw keys, and crypto operations.
2. **Granting export when only decrypt/sign is needed.** Unnecessarily pushes key material outside the protection boundary.
3. **Sharing a KeyStore password across all workloads.** One compromised credential widens access scope.
4. **Treating hard-to-guess aliases as authorization.** Aliases do not replace policies.
5. **Relying solely on UI or code guards.** Callers can invoke KMS/API/files directly if the backend does not enforce.
6. **Using wildcard keys/actions.** Permissions spill over to unintended keys and operations.
7. **Trusting tenant ID from the request body.** Callers can alter it for cross-tenant access.
8. **Failing to review inherited permissions.** Group or organization policies can grant unexpectedly broad access.
9. **Caching plaintext keys too long.** Increases exposure window if the process is compromised.
10. **Logging raw keys or passwords for debugging.** Creates uncontrolled copies.
11. **Lacking break-glass governance.** Emergency permissions become routine access paths.
12. **Revoking permissions without investigating exported key material.** Copies obtained by attackers remain usable.

## 28. Implementation checklist

- [ ] Separately define metadata read, public key read, key export, and cryptographic use.
- [ ] Identify principal, key resource, action, tenant, purpose, and environment.
- [ ] Apply least privilege and default deny.
- [ ] Use RBAC/ABAC appropriately; attributes originate from trusted sources.
- [ ] Separate export permissions from Encrypt/Decrypt/Sign/Verify/Wrap/Unwrap permissions.
- [ ] Separate workload, operator, key custodian, administrator, and auditor roles.
- [ ] Prefer HSM/KMS operations with opaque keys over exporting raw keys.
- [ ] Restrict KeyStore file access and protect entry/store passwords.
- [ ] Control `getEncoded()` and in-memory key copies.
- [ ] Bind tenant/object/purpose with policies and encryption context.
- [ ] Maintain TTL/invalidation for metadata, public key, credential, and key caches.
- [ ] Audit allow/deny, principal, key ID, action, and policy version.
- [ ] Never write raw keys, passwords, PINs, or plaintext DEKs to logs.
- [ ] Maintain short-lived break-glass with approvals, alerts, and post-review.
- [ ] Review effective permissions periodically and when services change.
- [ ] Test cross-tenant, wrong-purpose, export, privilege escalation, and fail-closed scenarios.
- [ ] Maintain an incident runbook for accidental export or suspected key compromise.

## 29. Self-check questions

**1. What is read key permission?**

It is permission to access information or key material; the exact scope of metadata, public key, or raw secret/private key must be clearly defined.

**2. Does reading metadata imply permission to decrypt?**

No. Metadata read and cryptographic operations are distinct actions.

**3. Why is exporting a key dangerous?**

Raw keys can be copied outside the boundary and used outside the control system.

**4. Do public keys need protection?**

Usually they do not need confidentiality, but their provenance and integrity must be authenticated.

**5. Can an HMAC verifier sign tokens?**

Yes. Any party holding the HMAC secret can generate a valid MAC.

**6. Is an opaque HSM key handle a raw key?**

No. It is a reference/handle used to request the HSM to perform operations.

**7. What does `getEncoded()` returning null mean?**

The provider may not allow exporting key material; the key may still be usable through the provider.

**8. Does PasswordProtection replace authorization?**

No. It protects entries per provider semantics; principals and access permissions still require independent control.

**9. How does RBAC differ from ABAC?**

RBAC grants permissions by role; ABAC evaluates attributes of the principal, resource, and request context.

**10. What does default deny mean?**

A request is denied if there is no explicit policy permitting it.

**11. Does KMS Decrypt permission allow exporting the KEK?**

Not necessarily. Decrypt typically returns plaintext or the operation result, not the KEK.

**12. How does a secret manager differ from a KMS?**

A secret manager typically returns secrets for applications to read; a KMS typically manages keys and provides cryptographic operations.

**13. Why is encryption context needed?**

To bind operations to tenant, object, or purpose and prevent wrapped keys from being used in the wrong context.

**14. Why should tenant ID in the request body not be trusted?**

Callers can modify it; tenant must be verified from trusted identity and authorization context.

**15. What controls does break-glass need?**

Justification/incident, approval, minimum scope, short duration, audit, alerts, and post-review.

**16. When is an access review needed?**

Periodically and whenever owner, service, environment, key purpose, or personnel change.

**17. Does revoking permissions make already-exported keys disappear?**

No. Already-obtained copies can still be used; assess and rotate/revoke keys if compromise is suspected.

**18. Why separate operator and auditor?**

So the person performing operations cannot alter or delete audit evidence themselves.

**19. Should plaintext DEKs be cached?**

Only when necessary, for a short time, and with memory, invalidation, access, and incident response controls.

**20. If the KMS is unavailable, should the system fall back to raw keys in config?**

No if that fallback expands permissions or breaks boundaries; handle according to approved availability/security policy.

## 30. Conclusion

Read key permission must be defined precisely by data type and action: reading metadata, reading public keys, exporting raw key material, or using a key via a cryptographic operation. Separating these permissions enables applications to perform necessary work without receiving extra secrets or out-of-scope signing/decryption capabilities.

A secure design combines trusted principals, key scope, action, purpose, tenant, and environment; applying least privilege, default deny, separation of duties, auditing, and access reviews. With HSM/KMS, prioritize keeping keys inside the cryptographic boundary and granting only necessary operations. If raw keys have been exported or may be exposed, revoking permissions is insufficient: evaluate copies, handle as key compromise, and perform rotation/recovery according to actual dependencies.
