# Key storage policy: Secure cryptographic key storage policies

A Java system uses AES-GCM to encrypt customer records, HMAC to authenticate requests, and Ed25519 to sign documents. The development team chose the right algorithms, yet stored **plaintext DEKs in the database**, **the private signing key as a PEM file inside the container image**, and **copied the KEK to multiple machines in case KMS went down**. The system can produce mathematically valid ciphertexts and signatures, yet **its key storage architecture has erased most of the cryptography's value**.

**Key storage policy** is the set of rules defining **which key material is stored where, in what form, who may access/use/export/recover it, for how long, with what protection methods, and with what audit evidence**. Policy must cover key copies in memory, configuration files, databases, secret stores, KMS/HSM, backups, standby devices, and application runtime environments.

In the **Key policy** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic connects directly to the lifecycle **generate -> provision -> store -> use -> rotate -> revoke -> destroy**, linking AES-GCM, RSA/Ed25519, digital signatures, HMAC, KDFs, envelope encryption, IAM, and auditing. **Secure storage** is not merely turning on disk encryption; what matters is protecting **key material**, **trust boundaries**, and **permission to perform cryptographic operations**.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **key material**, **key metadata**, **key identifier**, **wrapped key**, **plaintext DEK**, **KEK**, **private/public key**, and intermediate secrets.
2. Design a storage policy by **sensitivity level, purpose, tenant, environment, cryptoperiod, and threat model**.
3. Explain when to use **non-exportable KMS/HSM keys**, key handles, key wrapping, encrypted keystores, and process memory.
4. Apply **envelope encryption** without mistakenly storing plaintext DEKs alongside ciphertexts or misusing AES-GCM nonces/AAD.
5. Establish **Create, Encrypt, Decrypt, Sign, Wrap, Unwrap, Export, Rotate, Disable, and Destroy** permissions under least privilege.
6. Design backup/restore, rotation, and key destruction without losing data or creating uncontrolled secret copies.
7. Build testable policy in Java 17, understanding the boundary between a **metadata policy gate** and actual enforcement in KMS/HSM.

## 2. What objects does a storage policy protect?

An application rarely has only one key type. Start by **inventorying material types and usage conditions**.

| Data type | Example | Sensitive? | Storage direction |
|---|---|---|---|
| **Root key / master key / KEK** | Key protecting child keys or DEKs | **Very high** | KMS/HSM or boundary with suitable assurance; restricted/non-exportable |
| **Plaintext DEK** | AES-256 key encrypting a dataset | **High** | Present only where crypto runs, for minimal time; never persisted in plaintext in DB/logs |
| **Wrapped/encrypted DEK** | DEK protected under a KEK | Sensitive but protected | May be stored alongside ciphertext per design, access control, and integrity |
| **Private signing key** | Ed25519, ECDSA, or RSA-PSS private key | **Very high** | Prefer non-exportable inside KMS/HSM for signing services |
| **Public verification key** | Public key/JWKS for Verify signature | Usually **non-secret** | Can be published, yet **trust source and integrity** must be verified |
| **HMAC key** | Secret for webhook/API MAC | **High** | Secret store/KMS/HSM per capability; restrict principal and purpose |
| **KDF root, IKM, PRK, OKM** | Root secret and HKDF-derived keys | **High** | Isolate root; never log PRK/OKM and keep short-lived; control DeriveKey |
| **Ephemeral private key/session secret** | X25519 private scalar or session key | **High** | Scope to session/memory, wipe copies when no longer needed |
| **Password/pepper** | Temporary user password, login pepper | **High** | Password verifiers use password hashing; pepper sits in secret store with dedicated policy |
| **Key ID/version/state/purpose** | KMS resource ID, rotation metadata | Usually non-secret | Registry needs integrity, authorization, auditing, and historical lookup |
| **Certificate, salt, nonce** | X.509, HKDF salt, GCM nonce | Usually non-secret | Must satisfy format/origin/uniqueness per algorithm |

**Never store secret keys in a system merely because that system uses disk encryption.** If a database holds both ciphertext and the plaintext decryption key, read compromise of the database defeats both layers. If an HSM holds a KEK yet a copy of that KEK is written to a log file, non-exportability inside the HSM no longer mitigates the risk of that leaked copy.

### 2.1. Key material vs. key metadata

~~~text
Key inventory record:
    keyId         = "billing-sign-v3"
    algorithm     = "Ed25519"
    purpose       = "SIGN"
    tenant        = "tenant-42"
    state         = "ACTIVE"
    providerRef   = "kms://approved-provider/..."
    exportPolicy  = "DENY"

Private key bytes:
    reside only inside the approved cryptographic boundary
    never reside in inventory records, source code, or logs
~~~

Key ID, alias, owner, policy reference, and lifecycle are **metadata** for governance. Metadata usually does not require secrecy like private keys, yet must have its **integrity protected**, because tampering with **keyId**, **tenant**, **state**, or **policyRef** can trick an application into choosing the wrong key or bypassing authorization.

### 2.2. Questions the policy must answer

- **Who owns it?** Application, tenant, accountable department, governance system.
- **What is the key used for?** Encrypt/Decrypt, Sign/Verify, Wrap/Unwrap, MAC, or DeriveKey.
- **Where does the key live?** KMS/HSM, vault, encrypted keystore, database, memory, backups, partner devices.
- **Can it be exported?** Raw export, wrapped export, public-key export, and backups carry different semantics.
- **Who can invoke operations?** Workload identity, human operator, break-glass principal.
- **How long is it used?** Cryptoperiod, TTL for derived keys/caches, and retire/rotate conditions.
- **How is it recovered?** Key version, wrapped DEK, restore procedures, permitted backup/escrow.
- **How is it proven?** Policy version, audited actor/operation, provider state, negative tests, and destruction evidence.

## 3. Four foundational principles

### 3.1. Classify before choosing storage

**Never apply one uniform rule to all key types.** A root KEK protecting millions of DEKs needs different controls than a session key living a few seconds. A partner's public key needs **authenticity** rather than confidentiality. Human-chosen passwords need password hashing, not just sitting in an environment variable.

A good policy defines **risk tiers** based on compromise impact and data scope:

| Illustrative risk tier | Typical keys | Requirements |
|---|---|---|
| **Critical** | Centralized root/KEK, signing CA/issuer private key | Approved KMS/HSM boundary, non-exportable if possible, separated duties, strong audit |
| **High** | Tenant KEK, HMAC signing secret, private encryption key | KMS/HSM/secret service per threat model, lifecycle governance, tight permissions |
| **Restricted ephemeral** | Plaintext DEK, PRK/OKM, session secret | Present only inside authorized execution scope, limit copies, best-effort cleanup |
| **Public integrity-sensitive** | Public key, certificate, key ID/registry metadata | Trusted source, integrity checks, controlled updates |

**Tiers are design examples**, not universal classifications. Final decisions require a threat model and organizational policy.

### 3.2. Separate protecting keys from protected data

**Envelope encryption** separates the **DEK** (encrypts data) from the **KEK** (wraps the DEK). The database may store ciphertext and wrapped DEK in the same record while the KEK remains in KMS/HSM per policy.

Separation helps only when **KEK Decrypt/Unwrap permissions are not granted indiscriminately** to every workload that can read the database. If every service able to read ciphertext can unwrap every DEK, the protective boundary weakens.

### 3.3. Minimize raw key export and plaintext lifetime

Prefer **key handles/non-exportable keys** for root/KEKs and private signing keys when provider capabilities and business needs align. For plaintext DEKs required for local AES-GCM, control **when exported, where exported, TTL, memory scope, copy count, and caller permissions**.

Non-exportable **does not mean the key cannot be abused**. A principal with overly broad Sign or Decrypt permissions can still compel the HSM/KMS to perform unauthorized operations without knowing key bytes.

### 3.4. Policy requires enforcement and evidence

A policy file saying **DENY_EXPORT** will not stop a developer from calling an export API if the provider permits it. Enforce policy **at the execution boundary**, such as HSM key attributes, KMS IAM/key policies, workload authorization, and the inventory control plane.

**Enforcement**, **monitoring**, **exception reviews**, and **recovery testing** matter far more than having a policy document alone.

## 4. Choosing storage: KMS, HSM, keystore, vault, and memory

| Storage location | Strengths | Limits/risks | Suitable when |
|---|---|---|---|
| **Dedicated HSM** | Keys can be non-exportable; operations stay inside specialized cryptographic boundary | Cost, latency, HA, API/algorithm support, backup policy, and operations | Root, signing keys, KEKs needing high assurance |
| **Managed KMS** | Service-supported key policies, IAM, rotation, and audit | May return plaintext DEKs; depends on cloud account and API permissions | Envelope encryption, enterprise KEK management |
| **Secrets manager/vault** | Issues secrets to workloads; product-dependent versioning/leases/auditing | Many products return raw secrets to processes; not equivalent to HSM | Application secrets, HMAC keys when policy allows |
| **Encrypted keystore file** | Operates offline, supported by various Java providers | Both file and file password/key are secrets to manage; backups and filesystem ACLs | Local workloads, legacy, or assessed offline needs |
| **Database storing wrapped keys** | Couples key reference/ciphertext, per-object management | Offers no protection if unwrap permissions are too broad or metadata is swapped | Wrapped DEK/PKI metadata, never raw KEKs |
| **Process memory** | Necessary for certain local operations | Heap dumps, native copies, GC, caches, RCE/host compromise | Ephemeral secrets/DEKs with minimal lifetime |
| **Plaintext PEM/JSON file** | Easy to handle | Secrets leak via images, backups, logs, permission errors | **Should not be used** for production private/secret keys |
| **Source code/container image/Git** | Not secure key storage | Leaks via clones, build caches, artifacts, commit history | **Must never** contain raw secrets/private keys |
| **Environment variable** | Easy to inject in some platforms | Can leak via diagnostics, child processes, config dumps, runtime access | Only when policy accepts risk and no better option exists |

**Never assume all KMS/HSM offerings behave identically:** one provider supports **GenerateDataKey**, another only offers **Encrypt/Decrypt/Sign**, and HSMs vary in PKCS#11 attributes and sessions. Every claim about **non-exportability, backup, import, rotation, deletion, and raw key residency** must be verified against the specific contract.

### 4.1. Non-exportable is an attribute, not absolute security

A non-exportable private key can still be abused as a **Sign oracle** if IAM/policy lets an untrusted caller sign arbitrary bytes. Similarly, a non-exportable KEK can still be used to **Unwrap** unauthorized DEKs if a principal holds excessive rights.

Policy must protect two distinct assets:

1. **Confidentiality of key material:** no export, protected backup/restore, limited copies.
2. **Authority to use key material:** who may Sign, Decrypt, DeriveKey, Unwrap, and under which tenant/purpose/context.

### 4.2. Encrypted keystores do not replace password management

If an application stores a private key in a password-protected **PKCS#12/keystore**, it must still resolve:

- Where does the keystore password come from? Is it hard-coded in source, config, or environment?
- Who can read the keystore file, snapshots, backups, and password?
- When loading the keystore, does the private key become an exportable object inside the JVM?
- Are keystores separated by environment/tenant or purpose?
- How are passwords changed, keys rotated, backed up, restored, and audited?

**An encrypted keystore file + password stored next to it with identical read permissions** offers a weak boundary once a host is compromised. For higher assurance, holding keys in KMS/HSM via handles reduces key material entering the process.

### 4.3. Java applications and zeroization limits

With **byte[]** and **char[]**, caller-owned arrays can be overwritten in a **finally** block; however, **SecretKeySpec**, **KeyStore**, **Mac**, **Cipher**, native providers, or the JVM may retain other copies. **String** has no reliable content-wiping API. **System.gc()** is not a key-erasure mechanism.

Avoid converting raw keys into **Base64 Strings, toString, JSON serialization, exception messages, or traces** unless a protocol mandates it and copy management exists. When raw DEKs must be handled in the JVM, enforce lifetime limits, log redaction, dump policies, host permissions, and incident response.

## 5. Data at rest, in transit, in use, and backups

A storage policy is complete only when covering **every state that can hold material**, not just the primary database.

| State | Threat | Controls to evaluate |
|---|---|---|
| **At rest** | Files, databases, disks/snapshots holding key bytes | Wrap/encrypt keys, KMS/HSM, ACLs, storage encryption, metadata integrity |
| **In transit** | Secret exposed over network or service boundaries | Secure/authenticated channels, proper mTLS/TLS, recipient limits |
| **In use** | Heap/native memory, RCE, debugging, caches | Key handles where possible, least privilege, short lifetimes, dump restrictions |
| **Backup/replica** | Material copied outside policy or incompletely destroyed | Backup encryption, independent permissions, restore tests, retention, and deletion |
| **Development/CI** | Production keys appearing in build/test pipelines | Environment separation, safe secret injection, no committed/logged secrets |
| **Disposal** | Keys lingering in caches, swap, snapshots, HSM backups | Destruction/crypto-erasure procedures with dependency inventory and evidence |

A host with **full-disk encryption** protects against physical drive theft, yet **does not protect key material from anyone with read access after the system boots**. Controls must address runtime permissions, credential compromise, and KMS operations.

## 6. Envelope encryption aligned with storage policy

A common pattern:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant KMS as KMS/HSM managing KEK
    participant DB as Storage
    App->>KMS: Request DEK issuance or DEK wrap per permissions
    KMS-->>App: Ephemeral DEK + wrapped DEK
    App->>App: AES-GCM Encrypt(payload, DEK, nonce, AAD)
    App->>DB: Store ciphertext, tag, nonce, wrapped DEK, keyRef
    App->>App: Best-effort wipe of plaintext DEK copy
    Note over KMS: KEK never exports raw material
    App->>DB: Read record per access permissions
    DB-->>App: Ciphertext + envelope metadata
    App->>KMS: Decrypt/Unwrap wrapped DEK with matching context
    KMS-->>App: Plaintext DEK per policy
    App->>App: AES-GCM Verify tag before using plaintext
~~~

This diagram is an **illustrative pattern**, not a universal API contract across all providers. Some KMS platforms support **GenerateDataKey**, some require the caller to generate the DEK and call **WrapKey/Encrypt**, and others keep the DEK inside a crypto service. Policy must explicitly state **where plaintext DEKs and KEKs exist** in each variant.

### 6.1. Storage requirements per component

| Component | Appropriate storage | Avoid |
|---|---|---|
| **KEK** | KMS/HSM/approved key boundary, non-exportable when appropriate | Committing raw KEK files or copying across every application |
| **Plaintext DEK** | Authorized process memory, short TTL, or inside crypto service boundary | Storing persistently next to ciphertext |
| **Wrapped DEK** | Database/object storage inside envelope, with keyRef and policy | Assuming it needs no governance because it is wrapped |
| **AES-GCM nonce** | Ciphertext metadata, guaranteed unique **under the same DEK** | Using fixed or repeated nonces under the same DEK |
| **AAD** | Stored or reconstructed from trusted metadata and context | Trusting caller-supplied tenant IDs to bypass IAM |
| **Key ID/version** | Integrity-protected metadata resolvable long-term | Storing only dynamic aliases; changing versions without migrating properly |

### 6.2. AAD, nonces, and key versions

AES-GCM requires that **nonces never be reused with the same AES key**. A 96-bit nonce is common, yet random generation does not drop collision probability to zero. Multi-instance apps must manage nonces across the DEK's entire scope and bound encryption counts by design.

AAD can bind **tenant, record ID, algorithm, schema version, purpose**. If **wrapping key version** is included in the payload AAD, rewrapping the DEK from KEK-v3 to v4 by merely editing metadata will cause a **GCM tag mismatch**. Designs must separate **payload AAD** from **wrapping-layer metadata**, authenticating both per protocol. Never edit a JSON field and assume data migrated safely.

### 6.3. Rewrap vs. re-encrypt

~~~text
Payload ciphertext = AES-GCM(DEK-v7, plaintext, nonce, AAD)
Wrapped DEK v3     = Wrap(KEK-v3, DEK-v7)

Rotate KEK:
    Wrapped DEK v4 = Wrap(KEK-v4, DEK-v7)
    Payload can remain unchanged if AAD/policy are compatible.

Rotate DEK:
    Fresh DEK-v8 is generated
    Payload must be decrypted and re-encrypted with DEK-v8 to replace the DEK.
~~~

If a **DEK leaks**, merely rewrapping it with a new KEK **does not remediate the DEK exposure**. If a **KEK leaks**, isolate all wrapped DEKs and assess impacted ciphertexts/consequences. Storage policy must distinguish when to **rewrap**, **re-encrypt**, **revoke**, or **rotate signing keys**.

## 7. Writing storage policy as testable conditions

A document saying "important keys must be protected" is too vague to verify. Actionable policy specifies **key attributes, storage conditions, usage rights, exceptions, and evidence**.

Example **illustrative schema**, not real KMS config or a universal standard:

~~~yaml
policyId: crypto-key-storage-production-v1
scope:
  environment: production
  keyKinds:
    - ROOT_KEK
    - PRIVATE_SIGNING
    - HMAC_KEY
    - DATA_KEY
requirements:
  ROOT_KEK:
    allowedStorage: [HSM, APPROVED_KMS]
    rawExport: DENY
    keyUsage: [WRAP, UNWRAP]
    adminSeparation: REQUIRED
    audit: REQUIRED
  PRIVATE_SIGNING:
    allowedStorage: [HSM, APPROVED_KMS]
    rawExport: DENY
    keyUsage: [SIGN]
    businessApproval: REQUIRED
  HMAC_KEY:
    allowedStorage: [HSM, APPROVED_KMS]
    rawExport: DENY
    keyUsage: [GENERATE_MAC, VERIFY_MAC]
  DATA_KEY:
    allowedStorage: [APPROVED_CRYPTO_SERVICE, PROCESS_MEMORY_EPHEMERAL]
    persistentPlaintextStorage: DENY
    maxLocalKeyLifetimeSeconds: 60
    encryptedAtRestWhenPersistent: REQUIRED
exceptions:
  approval: SECURITY_REVIEW
  expiresAt: REQUIRED
  audit: REQUIRED
~~~

**Never apply the schema above directly to a provider** without mapping actual capabilities. For example, **APPROVED_KMS** is an internal policy category; a KMS may not support **DeriveKey**, non-exportability, or key usage flags as assumed. **maxLocalKeyLifetimeSeconds** is an operational limit requiring deliberate enforcement, not an intrinsic property of a Java byte array.

### 7.1. Mandatory control matrix

| Condition | Root/KEK | Private signing key | HMAC key | DEK for local AES-GCM |
|---|---|---|---|---|
| Verified owner, tenant, environment | Mandatory | Mandatory | Mandatory | Mandatory |
| Immutable key ID/version reference | Mandatory | Mandatory | Mandatory | Mandatory for restore |
| No raw material in Git/CI/logs | Mandatory | Mandatory | Mandatory | Mandatory |
| Non-exportable in KMS/HSM | Preferred/mandatory by tier | Preferred/mandatory by tier | If provider/policy permits | Not always feasible if app encrypts locally |
| Operation scope | Wrap/Unwrap/Derive per purpose | Sign, never Decrypt | Generate/Verify MAC | Encrypt/Decrypt with DEK |
| Memory copy control | When present | When present | When present | **Especially critical** |
| Backups, restores, and rotation | Per recovery policy | Per signing and historical verification | Per MAC acceptance window | Per ciphertext dependencies |
| Auditing of usage and policy changes | Mandatory | Mandatory | Mandatory | Mandatory at relevant boundaries |

**Non-exportable** must be evaluated alongside **HA, DR, key backups, and destruction** needs. An HSM may support backing up key material within a **wrapped/secure backup domain** even while disallowing plaintext private key export to apps. Never infer from "non-exportable" that backups are impossible or material cannot move via approved device procedures.

### 7.2. Key selection rules with multiple versions

**New encryption/signing:** select the key version currently permitted for that task from a managed registry/alias and record the **actual resolved key ID/version**.

**Historical decryption/verification:** use the verified version reference and matching policy. Once a key retires, a **decrypt-only** or **verify-only** path may exist per purpose, yet never assume a Suspended key may still be unwrapped.

**Prohibit aliases as sole truth for old ciphertexts:** aliases shift on rotation; storing only an alias risks losing the ability to pick the exact material that protected prior records.

## 8. IAM, authorization, and separation of duties

Storage policy must control **who/which applications can invoke operations**, not just where keys reside.

| Illustrative principal | Required permissions | Permissions to avoid |
|---|---|---|
| **Billing signing service** | Sign using billing-assigned key, right tenant/purpose | Export private key, DestroyKey, Sign with other root keys |
| **Customer data service** | GenerateDataKey/Decrypt wrapped DEK within record scope | Unwrap unrelated tenants, modify IAM key policy |
| **Security key administrator** | Create, rotate, disable, and review policies per workflow | Default permission to decrypt all customer data |
| **Auditor** | Read audit metadata, key state, policy history | Read raw keys, call Sign/Decrypt just because of log access |
| **Backup operator** | Run controlled, approved backups/restores | Out-of-boundary raw key export and unilateral key deletion |
| **Incident responder** | Emergency suspend/revoke within granted scope | Unilaterally reactivate confirmed compromised keys |

### 8.1. Key principles

1. **Least privilege:** grant only needed operations, key ID/version, tenant, environment, and duration.
2. **Separation of duties:** whoever alters key policies/aliases does not automatically gain private key usage or plaintext read rights; sensitive decisions may require dual approval.
3. **Workload identity:** avoid sharing one master credential across microservices; issue distinct revocable identities.
4. **Purpose binding:** private signing keys must not perform RSA decryption simply because both belong to the RSA family.
5. **Business authorization:** KMS may allow Sign, yet Signing Service must verify the invoice/document **is approved** before signing; avoid signing oracles.
6. **Tenant isolation:** verify tenant from authenticated identity and record access permissions; never trust client-supplied tenantId or keyId alone.
7. **Key state enforcement:** block Suspended/Disabled/Compromised keys per policy at cryptographic execution points.
8. **Break-glass:** emergency access workflows with TTL, approval, narrow scope, auditing, and post-incident review.

### 8.2. Encryption context and AAD are not IAM

A KMS may support **encryption context**; AES-GCM has **AAD**. They bind metadata such as tenant, record ID, or key purpose to prevent context swapping. Yet an attacker-supplied tenantId field **cannot authenticate access rights**. Obtain the tenant from a trusted source and verify record permissions before calling Unwrap/Decrypt.

An account allowed to call **KMS Decrypt on all keys** becomes a **confused deputy** if the application uses a request-supplied keyId to decrypt on another user's behalf. Storage policy and IAM must jointly close that path.

## 9. Auditing key storage policy

Key inventory tells you a key exists; the **audit trail** shows which operations and policy changes occurred. Distinguish **administrative events** from **cryptographic-use events**.

### 9.1. Events to record

| Event type | Useful metadata |
|---|---|
| **Create/Import key** | actor, keyId/version, owner, purpose, provider, approval, time |
| **Grant/Revoke permission** | principal, policy revision, scope, reason, approver |
| **Encrypt/Decrypt/Wrap/Unwrap/Sign/MAC** | keyId/version, workload, operation, tenant, result, request ID |
| **Export/Backup/Restore** | approval, key class, destination/security domain, outcome |
| **Rotate/Alias switch** | old/new key references, effective time, dependency plan |
| **Suspend/Disable/Destroy** | incident/ticket, actor, effective state, approval, evidence |
| **KMS/HSM provider change** | module/firmware/config version, key mapping, audit reference |

**Never log:** raw DEKs/KEKs/private keys, PRKs, root secrets, customer plaintext, passwords, bearer tokens, or sensitive document contents. Audit logs themselves can reveal tenants, key IDs, or architecture, so they also require **access control, retention, integrity, and write-path protection**.

### 9.2. Policy testing evidence

A compliance report should answer:

- Can a production private signing key be created **outside approved stores**?
- Could a workload granted Encrypt accidentally gain **Export** or **DestroyKey**?
- When a key is placed in **SUSPENDED**, are Sign/Unwrap commands actually blocked on the data plane?
- Do key IDs/versions in inventory match **real resources** in KMS/HSM and active aliases?
- How long do plaintext DEKs issued to apps live, and how are they cleaned up/cached/invalidated?
- Are key backups encrypted, access-restricted, and periodically restore-tested in isolated environments?
- On destruction, were **backups, replicas, key exports, and derived-key branches** verified?

**Policy documents do not substitute for enforcement evidence.** Periodic reconciliation across the registry, provider inventory, and audits uncovers policy drift, orphaned keys, and off-purpose key usage.

## 10. Java 17: Modeling key storage policy checks before key use

The following example neither stores nor exports **any raw key material**. Instead, it models **key metadata**, storage location, state, purpose, tenant, and caller permissions. A **policy gate** rejects weak configurations before an application invokes KMS/HSM.

**Note:** this is a training model, **not real IAM or data-plane enforcement**. In production, the same decisions must be enforced at the provider/crypto gateway and audited; passing a boolean into a method does not replace proof of identity or record permissions.

~~~java
import java.util.Set;

public final class KeyStoragePolicyDemo {
    enum Kind {
        ROOT_KEK, PRIVATE_SIGNING, HMAC_KEY, DATA_KEY
    }

    enum Location {
        KMS, HSM, PROCESS_MEMORY, ENCRYPTED_KEYSTORE,
        PLAINTEXT_FILE, ENVIRONMENT_VARIABLE
    }

    enum State {
        ACTIVE, DECRYPT_ONLY, SUSPENDED, DESTROYED
    }

    enum Operation {
        ENCRYPT, DECRYPT, SIGN, WRAP, UNWRAP,
        GENERATE_MAC, VERIFY_MAC
    }

    record KeyDescriptor(
            String keyId, int version, String tenantId,
            Kind kind, Location location, boolean rawExportAllowed,
            State state, Set<Operation> allowedOperations,
            int localLifetimeSeconds) {
        KeyDescriptor {
            if (keyId == null || keyId.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || version < 1 || kind == null || location == null
                    || state == null || allowedOperations == null) {
                throw new IllegalArgumentException("Invalid metadata");
            }
            allowedOperations = Set.copyOf(allowedOperations);
        }
    }

    record Request(
            String authenticatedTenant, Operation operation,
            boolean identityVerified, boolean iamAllowed,
            boolean resourceAllowed) {}

    record Decision(boolean allowed, String reason) {}

    static Decision check(KeyDescriptor key, Request request) {
        if (!request.identityVerified() || !request.iamAllowed()
                || !request.resourceAllowed()
                || !key.tenantId().equals(request.authenticatedTenant())) {
            return new Decision(false, "IDENTITY_OR_SCOPE_DENIED");
        }

        if (key.state() == State.SUSPENDED
                || key.state() == State.DESTROYED) {
            return new Decision(false, "KEY_NOT_USABLE");
        }
        if (key.state() == State.DECRYPT_ONLY
                && request.operation() != Operation.DECRYPT
                && request.operation() != Operation.UNWRAP) {
            return new Decision(false, "DECRYPT_ONLY");
        }
        if (!key.allowedOperations().contains(request.operation())) {
            return new Decision(false, "OPERATION_NOT_ALLOWED");
        }

        // Bind key kind to cryptographic purpose.
        boolean kindSupportsOperation = switch (key.kind()) {
            case ROOT_KEK -> request.operation() == Operation.WRAP
                    || request.operation() == Operation.UNWRAP;
            case PRIVATE_SIGNING ->
                    request.operation() == Operation.SIGN;
            case HMAC_KEY ->
                    request.operation() == Operation.GENERATE_MAC
                    || request.operation() == Operation.VERIFY_MAC;
            case DATA_KEY -> request.operation() == Operation.ENCRYPT
                    || request.operation() == Operation.DECRYPT;
        };
        if (!kindSupportsOperation) {
            return new Decision(false, "KEY_PURPOSE_MISMATCH");
        }

        boolean managedBoundary =
                key.location() == Location.KMS
                || key.location() == Location.HSM;

        // Illustrative policy for long-lived high-sensitivity keys.
        if (key.kind() == Kind.ROOT_KEK
                || key.kind() == Kind.PRIVATE_SIGNING
                || key.kind() == Kind.HMAC_KEY) {
            if (!managedBoundary || key.rawExportAllowed()) {
                return new Decision(false, "STORAGE_POLICY_VIOLATION");
            }
        }

        // DEK may reside briefly in memory or inside KMS/HSM boundary.
        if (key.kind() == Kind.DATA_KEY) {
            if (key.location() == Location.PROCESS_MEMORY) {
                if (key.localLifetimeSeconds() <= 0
                        || key.localLifetimeSeconds() > 60) {
                    return new Decision(false, "DATA_KEY_TTL_VIOLATION");
                }
            } else if (!managedBoundary || key.rawExportAllowed()) {
                return new Decision(false, "DATA_KEY_STORAGE_DENIED");
            }
        }
        return new Decision(true, "ALLOW");
    }

    static void print(String label, Decision decision) {
        System.out.println(label + ": " + decision.allowed()
                + " / " + decision.reason());
    }

    public static void main(String[] args) {
        KeyDescriptor signing = new KeyDescriptor(
                "billing-sign-v3", 3, "tenant-42",
                Kind.PRIVATE_SIGNING, Location.HSM, false,
                State.ACTIVE, Set.of(Operation.SIGN), 0);

        Request allowedSign = new Request(
                "tenant-42", Operation.SIGN, true, true, true);
        print("HSM signing", check(signing, allowedSign));

        KeyDescriptor badStorage = new KeyDescriptor(
                "billing-sign-unsafe", 1, "tenant-42",
                Kind.PRIVATE_SIGNING, Location.PLAINTEXT_FILE, true,
                State.ACTIVE, Set.of(Operation.SIGN), 0);
        print("Plaintext private key", check(badStorage, allowedSign));

        Request otherTenant = new Request(
                "tenant-OTHER", Operation.SIGN, true, true, true);
        print("Cross tenant", check(signing, otherTenant));

        KeyDescriptor suspended = new KeyDescriptor(
                "billing-sign-v3", 3, "tenant-42",
                Kind.PRIVATE_SIGNING, Location.HSM, false,
                State.SUSPENDED, Set.of(Operation.SIGN), 0);
        print("Suspended key", check(suspended, allowedSign));

        KeyDescriptor oldDataKey = new KeyDescriptor(
                "customer-dek-17", 1, "tenant-42",
                Kind.DATA_KEY, Location.PROCESS_MEMORY, true,
                State.DECRYPT_ONLY,
                Set.of(Operation.ENCRYPT, Operation.DECRYPT), 30);
        print("Old DEK decrypt", check(oldDataKey, new Request(
                "tenant-42", Operation.DECRYPT, true, true, true)));
        print("Old DEK encrypt", check(oldDataKey, new Request(
                "tenant-42", Operation.ENCRYPT, true, true, true)));
    }
}
~~~

Save as **KeyStoragePolicyDemo.java** and run with JDK 17+:

~~~bash
javac KeyStoragePolicyDemo.java
java KeyStoragePolicyDemo
~~~

Expected output:

~~~text
HSM signing: true / ALLOW
Plaintext private key: false / STORAGE_POLICY_VIOLATION
Cross tenant: false / IDENTITY_OR_SCOPE_DENIED
Suspended key: false / KEY_NOT_USABLE
Old DEK decrypt: true / ALLOW
Old DEK encrypt: false / DECRYPT_ONLY
~~~

### 10.1. What the demo cannot guarantee yet

1. **Contains no key material:** does not prove the HSM kept the private key non-exportable; only checks program-constructed metadata.
2. **No real IAM:** identityVerified/iamAllowed/resourceAllowed are **simulated**. Production must derive identity and permissions from independent authentication sources.
3. **No KMS API:** the policy gate cannot stop another application from calling KMS directly if key policies still permit it. Block at the enforcement point.
4. **No enforced TTL:** localLifetimeSeconds is metadata only; no cache invalidation, timer, or memory eviction is implemented.
5. **DECRYPT_ONLY is a demo convention:** not all KMS platforms have that state. Suspended/Compromised may need to block all secret operations.
6. **No algorithm/entropy evaluation:** key IDs are identifiers only; key creators must use policy-compliant providers and CSPRNGs.
7. **No concurrency/consistency:** inventory must be versioned; policy and state updates must handle races between check and operation.
8. **No backup, zeroization, or auditing:** these controls must be built at the appropriate layers.
9. **No exception workflow:** production needing an HMAC key in an approved secret vault may require a distinct rule; never weaken rules just to pass tests.
10. **Does not certify storage security:** assurance requires assessing provider, architecture, IAM, key provisioning, data plane, and restores.

## 11. Backups, disaster recovery, and key destruction

**An ultra-protected key with no viable recovery plan can cause permanent data loss.** Conversely, an uncontrolled key backup policy can multiply paths to raw material, defeating non-exportability or key destruction.

### 11.1. Protecting keys in backups

A backup/DR plan must specify:

1. **Which materials are backed up?** Root/KEKs, key versions, wrapped DEKs, certificates, key metadata, audits, and policies.
2. **Backup form:** wrapped key material, secure HSM backup, replicated KMS keys, or backing up only ciphertext/metadata per provider.
3. **Who may restore:** BackupKey permission differs from RestoreKey, which differs from Decrypt and DestroyKey.
4. **Storage destination:** region/partition/account/country, at-rest and in-transit encryption, independent permissions, immutability if suitable.
5. **Acceptable loss:** Recovery Point Objective/Recovery Time Objective and single-provider/region concentration risk.
6. **Key versions and mapping:** restore exact identities/material needed for historical ciphertexts without accidentally minting a new key ID pointing to different material.
7. **Restore testing:** can an authorized principal actually decrypt an old sample record or verify a sample signature?
8. **Retention and destruction:** after destroying the primary key, which backups still hold material and how long may they remain?

**Never assume backups mean exporting a raw KEK.** An HSM may back up inside a **protected security domain** without exposing plaintext bytes to applications; a cloud KMS may have different replication/restore semantics. Storage policy must honor provider contracts and compliance needs.

### 11.2. Encryption key escrow and recovery

Some organizations require **key escrow** or specialized recovery workflows for long-lived data. This serves **availability/compliance**, yet introduces additional secret copies or recovery-authorized principals.

If adopted, define **when it may be used, who approves, how many people must participate, TTL on access paths, which data is recovered, how it is audited, and how copies are destroyed afterward**. Never split keys into arbitrary plaintext substrings and call that secure secret sharing; when threshold sharing is needed, use **verified protocols/providers**.

### 11.3. Key destruction vs. metadata deletion

~~~text
Deleting key inventory row  != destroying key material in KMS/HSM
Disabling key API           != destroying exported raw key copies
Wiping local byte[]         != erasing all copies in JVM/backups
Rotating KEK                != replacing a compromised DEK
Destroying one derived key  != crypto-erasure if root still allows re-derivation
~~~

**Crypto-erasure** requires eliminating the ability to recover key material actually needed for decryption, accounting for **backups, caches, replicated KMS, escrow, snapshots, and key hierarchies**. Before destroying, build a dependency inventory covering ciphertexts, wrapped DEKs, signatures, and legal/retention holds. Destroying too early makes data unreadable; destroying too late prolongs exposure.

## 12. Key lifecycle and storage policy changes

~~~mermaid
flowchart TD
    A["Generate/Import key via approved source"] --> B["Classify: kind, purpose, owner, tenant"]
    B --> C["Select KMS/HSM/vault or approved ephemeral location"]
    C --> D["Register keyId/version, export controls, IAM"]
    D --> E["Activate and use per audited policy"]
    E --> F["Monitor TTL/cache, key use, backups, and cryptoperiod"]
    F --> G["Rotate: create new material/version"]
    G --> H["Switch new Encrypt/Sign; handle legacy data"]
    H --> I["Retire/Disable/Revoke as appropriate"]
    I --> J["Verify dependencies/retention/restore"]
    J --> K["Destroy and govern backups/copies"]
~~~

### 12.1. Key generation and provisioning

AES/HMAC keys or private keys must be created with an **approved CSPRNG/key generator** or inside KMS/HSM per policy. For RSA/EC/Ed25519 pairs, never seed from timestamps/PIDs. A **Key ID** only identifies a key; it does not strengthen key material.

At provisioning, set **purpose, owner, tenant, key state, cryptoperiod, export attributes, and grants** accurately. Test and production environments need **distinct key boundaries and permissions**; never share a root KEK with test environments just for integration test convenience.

### 12.2. Storage during active use

Limit cached DEKs, key handles, private key objects, and session secrets. Caching improves performance yet extends how long material can be harvested from memory. Define **TTL, max entries, principal scope, invalidation on revoke/rotate, and failure behavior**.

A **non-exportable HSM key** may still work through an open session; a **local DEK** already unwrapped can keep encrypting/decrypting even after the KMS KEK is suspended. Understand exactly when enforcement takes effect across cached copies and active sessions.

### 12.3. Rotation

| Key | Strategy | Impact |
|---|---|---|
| **KEK** | Create new version, switch new Wrap operations, rewrap old DEKs if required | May avoid re-encrypting payloads if DEK and AAD stay unchanged |
| **DEK** | Create new DEK, use for new ciphertexts or re-encrypt old data | Must update nonces, tags, and metadata per ciphertext |
| **Private signing key** | Sign new items with new key, publish trusted public key/certificate | Old public key may still be needed to Verify historical signatures |
| **HMAC key** | Switch new MACs to new key version, govern acceptance window for old tags | Receiver must pick right key version and enforce anti-replay |
| **KDF root** | Create new root, version salt/info/KDF scheme | Old derived keys do not automatically migrate to the new root |

**When rotating a compromised key**, do not just update an alias or reuse the same key material under a new ID. The plan must evaluate affected data/signatures, revoked trust, session/token caches, and required migrations.

### 12.4. Suspension, compromise, and destruction

**Suspended/Disabled** is a state/permission blocking APIs per policy; material may still exist. **Compromised** means loss of confidence in secrecy or usage control; it demands a replacement workflow rather than re-enabling after a timeout. **Destroyed** refers to erasing material within the managed scope, while still requiring assessment of out-of-boundary copies.

For a private key suspected leaked, blocking Sign at KMS does not stop an adversary holding a copy from signing offline. Coordinate with **public-key trust, certificate revocation, JWKS, token/session revocation, and partner notifications** as appropriate.

## 13. Incident response: When storage policy is violated

### 13.1. Four scenarios to distinguish

| Incident | Primary impact | Priority response |
|---|---|---|
| **Plaintext DEK appears in logs** | Ciphertexts under that DEK can be decrypted if attacker also has ciphertexts | Isolate logs, revoke access, evaluate DEK replacement and re-encryption |
| **KEK/root secret leaked** | Multiple wrapped/derived DEKs may be exposed | Disable/rotate root/KEK, isolate branches, assess all DEKs and ciphertexts |
| **Private signing key exported unauthorizedly** | Forged signatures can be generated outside KMS | Block Sign, rotate/revoke, audit signature/token trust, notify relying parties |
| **Workload holds overly broad Unwrap without KEK leak** | API abuse and unauthorized DEK access | Revoke credentials/grants, audit operations, tighten permissions, scope affected data |

**Key usage compromise remains severe even with zero raw key export.** If a principal called Decrypt unauthorizedly and obtained plaintext, rotating the KEK afterward does not restore secrecy of data already read.

### 13.2. Response procedure

1. **Detect and isolate:** lock down malicious permissions, pause sensitive operations at enforcement points, restrict access to logs/snapshots.
2. **Identify:** collect key ID/version, material type, owner, tenant, provider, exportability, copies, and time window.
3. **Assess impact:** could plaintext DEK/KEK/private keys have been copied, which people/apps had access, and which data is affected?
4. **Select actions:** revoke credentials, disable keys, rotate, rewrap, re-encrypt, revoke certificates/JWKS/tokens, or terminate sessions.
5. **Recover safely:** provision fresh keys via approved entropy sources, verify permissions and backups, test restore/migration per runbook.
6. **Audit and post-mortem:** preserve evidence, update controls/detection; **never** put raw secrets into tickets or post-mortem reports.

### 13.3. Never let recovery paths become new vulnerabilities

An emergency workflow allowing everyone to export plaintext KEKs for recovery can create worse risk than the original incident. Emergency access must be **temporary, narrowly scoped, approved, using proper provider APIs, monitored, and revoked afterward**. Never fall back automatically to break-glass paths during KMS timeouts.

## 14. Threat model: Common storage policy design mistakes

| Mistake | Consequence | Countermeasure |
|---|---|---|
| Private keys in Git or container images | Exposed via commit/build caches and every deployed replica | KMS/HSM, never commit key material, rotate if leaked |
| Plaintext DEKs stored alongside ciphertexts | Secrecy boundary fails upon database read | Envelope encryption, wrapped DEKs, separated KEK permissions |
| Non-exportable KEK with overly broad Unwrap grants | Any authorized principal can harvest many DEKs | Tenant/purpose/context-scoped IAM, auditing, and quotas |
| Keystore password next to keystore with same ACL | Host compromise unlocks both keystore and password | Secret injection/isolated stores, least privilege |
| Logging Base64(privateKey) for debugging | Long-lived credential replicated into telemetry | Never log secrets; secret scanning and incident response |
| Sharing HMAC key between test and production | Breaks trust domain isolation | Environment-specific key hierarchies |
| Same signing key used for both Decrypt and Sign | Violates key purpose and expands attack surface | Separate key purposes, algorithm allowlist |
| Not versioning key IDs on rotation | Loses ability to resolve historical keys | Immutable key/version references, registry, and dependencies |
| No per-DEK AES-GCM nonce control | Nonce reuse breaks security despite safe key storage | Global uniqueness per DEK, invocation limits |
| Letting requests choose tenant/key ID for Unwrap | Cross-tenant access, confused deputy | Authenticate/authorize records, key policies, encryption context |
| Root KDF leaked yet only changing HKDF info | Adversary can still derive child keys | New root, re-encrypt/rotate impacted branches |
| Backups holding raw keys in unprotected locations | Exfiltration path bypassing KMS/HSM | Protected backup domain, independent permissions, retention |
| Deleting inventory row instead of key material | Key persists inside HSM or backups | Destruction APIs and copy verification |
| Destroying KEK while old wrapped DEKs remain | Data becomes undecryptable | Dependency inventory, restore tests, migration |
| Enforcing policy only in UI | Other services call KMS directly | Enforce at crypto gateway/KMS/HSM |
| Revoking KMS permissions while forgetting DEK cache | Workloads continue decrypting offline | Cache invalidation, terminate workloads/sessions, TTLs |
| Audit logs key ID without key version | Cannot identify exact material used during incident | Log resolved keyId/version and provider scope |

## 15. Case study: Key storage policy for a transaction platform

A platform runs **Billing Service**, **Customer Data Service**, **Auth Service**, and **KMS/HSM**. Billing signs invoices with Ed25519, Customer Data encrypts records with AES-GCM, Auth issues signed JWTs, and a webhook integration uses HMAC.

### 15.1. Flawed initial design

- Billing baked PEM private keys into container images to avoid HSM signing latency.
- Customer Data stored plaintext DEKs and ciphertexts in the same database.
- Auth shared one signing key across staging and production.
- HMAC keys sat in config files shared across multiple ops teams.
- Key ID/version mappings were missing, so every rotation risked breaking historical Verify or Decrypt.

### 15.2. Applying storage policy layer by layer

1. **Inventory:** define logical key families per purpose, owner, environment, and tenant; record key ID/version/algorithm/state/policy reference.
2. **Billing signing key:** create non-exportable private signing key inside approved KMS/HSM; Billing only gets Sign permission on approved documents, never Export/Destroy.
3. **Public-key trust:** publish public keys/certificates from trusted sources using issuer-bound version/kid; preserve historical document Verify capability per policy.
4. **Customer data:** migrate to per-object/random DEKs wrapped by tenant KEKs; store wrapped DEKs, nonces, and ciphertexts/tags in envelopes; never persist raw DEKs.
5. **IAM:** Customer Data only unwraps for its authorized tenant/resource after verifying record access before calling KMS; no global service role gets blanket Decrypt across tenants.
6. **AES-GCM:** per-DEK unique nonces, AAD binding record/tenant/context in a consistent schema, with versioning and migration strategy.
7. **Auth:** separate signing keys per environment, govern JWKS caching and TTLs; rotations retain public keys needed to verify unexpired tokens unless an incident requires revocation.
8. **Webhook HMAC:** issue secrets via a policy/rotation-managed service; exclude from Git, logs, or image configs; never repurpose as asymmetric signing keys.
9. **Backups:** verify KMS/HSM provider backup domains, dependency inventories, and restore drills; never open blanket raw key exports for backups.
10. **Auditing:** log Sign/Decrypt/Unwrap, principal, tenant, key version, policy outcome, and rotation tickets; never log key material or customer data.
11. **Incident response:** if a private key/DEK/KEK leaks, assess scope and replace corresponding material—never just flip aliases or rewrap an already exposed DEK.

### 15.3. Operational metrics proving policy effectiveness

Track:

- **Percentage of critical private keys** managed inside approved KMS/HSM boundaries meeting export policies.
- **Count of principals with broad Export/Decrypt/Sign** outside approved policy.
- **Count of keys lacking owner, purpose, version, or inventory record**.
- **Count of key versions due for rotation** with open ciphertext/signature dependencies.
- **Policy denial counts**, unapproved policy changes, and break-glass invocations.
- **Backup restore test status**, co-located keystore/password detections, and orphaned key material.

These metrics measure real enforcement; a dashboard reporting "100% encrypted at rest" does not mean private keys are safe from API abuse or uncontrolled copies.

## 16. Pre-production key storage policy checklist

1. **Classification:** are root/KEKs, DEKs, private/public keys, HMAC secrets, IKM/PRK/OKM, and metadata distinguished?
2. **Storage boundary:** does each key class have an approved provider/location with verified non-exportability/backup capabilities?
3. **No plaintext persistence:** are raw KEKs/DEKs/private keys prevented from persisting in DBs, Git, images, logs, CI artifacts, or unauthorized snapshots?
4. **Trust and identity:** are public keys/JWKS/certificates source-authenticated with issuer-bound key IDs/versions?
5. **Key usage:** are purpose, algorithm, state, owner, and tenant verified before Sign/Decrypt/Unwrap?
6. **IAM:** do workloads have distinct identities and least-privilege permissions per key/operation without unnecessary Export/Destroy?
7. **Encryption context/AAD:** do they bind tenant/record/version properly without substituting caller-supplied metadata for authorization?
8. **Envelope:** are DEKs and KEKs separated, wrapped DEKs stored cleanly, and historical key versions resolved accurately?
9. **Nonce/cryptography:** does AES-GCM enforce non-repeating nonces per DEK, and do Sign/Verify and HMAC/KDF use approved algorithms and key purposes?
10. **Memory:** do plaintext DEKs/session secrets have minimal lifetimes, cache policies, dump controls, and best-effort cleanup?
11. **Backup/recovery:** are backups protected, with approvals, retention, DR/restore tests, and no material leaks along recovery paths?
12. **Rotation:** are KEK rewrap, DEK re-encrypt, signing-key rotation, and root-KDF rotation distinguished?
13. **Revocation/destruction:** are exported copies, backups, derived keys, cached DEKs, and historical data handled before destruction?
14. **Audit:** are actor, key ID/version, operation, outcome, policy revision, and reason logged without secrets?
15. **Enforcement:** is policy blocked at KMS/HSM/crypto gateways and tested against direct call paths?
16. **Exceptions:** does every exception have an owner, rationale, approval, TTL, scope, and remediation path back to compliance?
17. **Reconciliation:** is key inventory reconciled against providers/aliases/IAM to catch orphaned keys and policy drift?
18. **Incident response:** are separate runbooks ready for leaked DEKs, KEKs, private signing keys, HMAC secrets, and API abuse?

### Self-check questions

**Q1.** A database already has disk encryption enabled; can plaintext DEKs be stored alongside ciphertexts?

**Answer:** **No.** Disk encryption does not create an independent boundary when an attacker has read access to the running database. Use envelope encryption or an appropriate key protection mechanism.

**Q2.** Does a non-exportable private key inside an HSM guarantee workloads cannot abuse it to sign forged documents?

**Answer:** **No.** A workload with Sign permissions can become a signing oracle. IAM, purpose binding, business checks, quotas, and auditing are required.

**Q3.** Can a wrapped DEK be stored alongside ciphertext?

**Answer:** **Yes**, this is the standard envelope encryption pattern when the KEK is protected separately, Unwrap is authorized, and envelope metadata is handled properly.

**Q4.** Does rotating a KEK always require re-encrypting all plaintext?

**Answer:** **Not necessarily.** DEKs can be rewrapped under the new KEK in an AAD-compatible design. If a DEK leaked or DEKs are replaced, re-encryption must be evaluated.

**Q5.** Does disabling a key in KMS remove plaintext DEKs already issued to a JVM?

**Answer:** **No.** Cached/exported plaintext DEKs can still be used; TTLs, invalidation, workload/session controls, and data policies are needed.

**Q6.** A password-protected PKCS#12 file sits in the same directory as its password file. Does this satisfy storage policy for critical private keys?

**Answer:** **No.** Anyone with read access to both files gains the key, plus runtime exposure, backups, and assurance gaps; for high requirements, consider non-exportable KMS/HSM keys.

**Q7.** If an HKDF root remains intact, does deleting a derived DEK from the JVM achieve crypto-erasure?

**Answer:** **No.** The root, salt/info, and version can re-derive the exact same key. Data destruction requires evaluating all key material recovery paths.

**Q8.** Must public verification keys be kept secret like private signing keys?

**Answer:** **No.** Public keys may be published, yet **trust source, integrity, issuer binding, and key version** must be protected.

**Q9.** If only a key alias changes in KMS, has old data been rotated?

**Answer:** **No.** Old data still depends on the DEK/KEK used at encryption time unless actual rewrapping or re-encryption occurs.

**Q10.** Once key backups exist, can primary key material be deleted immediately without testing restores?

**Answer:** **No.** Verify restores, key permissions/identities, ciphertext/signature dependencies, and retention. Premature deletion can cause permanent data loss.

**Q11.** A YAML key policy states `DENY_EXPORT`. Is that enough to guarantee keys cannot be exported?

**Answer:** **No.** Enforcement is required in provider/key attributes/IAM, plus negative tests and auditing of actual access paths.

**Q12.** Can a secure key storage policy focus solely on confidentiality of key bytes?

**Answer:** **No.** It must also protect **key usage rights, metadata integrity, backup/recovery, lifecycle, state, auditing, and incident response**.

**Core takeaway:** **Key storage policy** is a comprehensive contract governing the lifecycle of **key material and its usage rights**, not merely a rule to "encrypt keys on disk." A secure design requires classifying keys, preferring **KMS/HSM with proper export controls**, using **envelope encryption** for DEKs, minimizing raw keys in memory, enforcing **least-privilege IAM and policy at enforcement points**, and managing **key IDs/versions, backups, rotation, revocation, destruction, and auditing**. Policy is trustworthy only when **tested, reconciled, and backed by operational evidence**.
