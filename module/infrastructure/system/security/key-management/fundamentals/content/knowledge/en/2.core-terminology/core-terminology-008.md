# Key Version

## 1. What Is a Key Version?

A **key version** is an identifier used to distinguish generations of **key material** managed within the same logical key scope. When a key undergoes *key rotation*, the system can create a new version to encrypt or sign data produced from that point onward, while retaining old versions to decrypt or verify earlier data.

Example: a customer-record storage service uses a logical key named `customer-profile/prod`. Initially, the key has material `v1`; after rotation it has `v2`; then `v3`. Records encrypted with `v1` still need a valid way to be decrypted during their retention period, even when `v3` is the default version for new encryption.

This lesson belongs to the **Core Terminology** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. The concept of *key version* connects directly to the lifecycle of key generation, provisioning, storage, usage, rotation, revocation, and destruction; it also appears in symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, authorization, and auditing.

After this lesson, you can:

- Distinguish **key ID**, **key version**, **key alias**, **key material**, and **cryptoperiod**.
- Explain why switching the version used for new operations does not automatically re-encrypt old data.
- Design metadata and read/write flows supporting multiple versions without losing decryption capability.
- Plan rotating, retiring, revoking, and destroying key versions while accounting for backups, signatures, and incidents.
- Recognize limitations of version management models in real-world KMS/HSM products.

## 2. Distinguishing Easily Confused Terms

| Term | Meaning | Illustrative Example |
| --- | --- | --- |
| **Logical key** | A key resource or group with a business-stable identity, which may be backed by multiple generations of key material. | `customer-profile/prod` |
| **Key ID** | Identifier of the key resource managed by an application or KMS. Stability and structure are determined by the system. | `keys/customer-profile-prod` |
| **Key material** | The actual secret bits/key pair participating in cryptographic operations. | A 256-bit AES key or a private key for digital signing. |
| **Key version** | Identifier of a generation of key material under a version management model. | `v1`, `v2`, `v3` |
| **Active/current version** | The version currently selected for **new encryption/signing** per application or provider rules. | `v3` |
| **Key alias** | An indirect reference name helping applications point to a key or current target. An alias may point to a **key** or a **version**, depending on platform. | `alias/customer-data` |
| **Key rotation** | The process of replacing keys/versions for new operations and managing the transition from old keys. | Switching new writes from `v2` to `v3`. |
| **Cryptoperiod** | The time span during which key material is permitted for one or more specific cryptographic purposes. | The period allowed for new encryption. |
| **Key lifecycle state** | Operational or policy state of a key/version. | `ENABLED`, `DISABLED`, `PENDING_DELETION`. |
| **`kid` (key identifier)** | Key-identifying field common in headers of formats like JWS/JWT, helping verifiers select the appropriate key. | `"kid": "signing-v2"` |

**Key takeaway:** `key ID` does not necessarily change when *key material* is rotated. Some KMS services keep the same key identifier and automatically detect the required material generation from the ciphertext; other services expose `keyVersionId` and allow selecting a specific version. Therefore, never assume `keyId + version` is always a universal API across every KMS.

Also distinguish **configuration version** from **key material version**. Changing a label, IAM policy, metadata, or monitoring setting does not automatically create new cryptographic material. Conversely, re-importing the exact same material under a new version label provides no security benefit equivalent to generating a fresh independent key.

### 2.1. Illustrating a Logical Key with Three Versions

```mermaid
flowchart TB
    A["Logical key: customer-profile/prod"]
    A --> V1["v1 - old; decrypt only"]
    A --> V2["v2 - old; decrypt only"]
    A --> V3["v3 - current; encrypt and decrypt"]
    D1["Data created while v1 was active"] --> V1
    D2["Data created while v2 was active"] --> V2
    D3["New data"] --> V3
```

Connections in the diagram represent **decryption dependency**, not that the application always downloads key material into memory. When using KMS/HSM, operations can be executed inside the key management service or via access-controlled data key unwrapping mechanisms.

### 2.2. Is a Key Version a Derived Subkey?

Not necessarily. Conceptually, `v1` and `v2` typically represent different generations of key material within the same resource or key group. They can be independent symmetric keys, independent asymmetric key pairs, or material managed internally by a KMS provider.

*Derived key* (a key derived via a KDF) is a separate concept. A version may be used as input info to a key derivation scheme **if the design is approved**, yet merely incrementing a version number does not automatically produce a secure secret key. In particular, if all versions are derived from an already compromised master secret, incrementing the version does not resolve the compromise of the root secret.

## 3. Why Must Applications Be Aware of Key Versions?

Suppose a service encrypts customer data over many years. If after each key rotation the application only kept the newest key, old records could no longer be decrypted. Conversely, if the old key is used forever for new writes, key exposure risk accumulates and changing cryptographic policies becomes difficult.

Key versioning solves part of the **controlled transition** problem:

1. **New writes:** always pick the key/version currently permitted to create new ciphertexts or signatures.
2. **Reading old data:** pick the right key/version from trusted metadata or let the KMS resolve it from ciphertext.
3. **Auditing:** trace which records, services, or signatures still depend on an old key.
4. **Migration:** replace data in batches and verify results before disabling or destroying the old version.
5. **Incident response:** identify the blast radius if one key generation is compromised or becomes unusable.

Having versions **does not mean** you can keep all old keys indefinitely. Growing version counts over time also expand permission scopes, metadata volume, management overhead, attack surface, and recovery complexity. Clear retention and destruction policies are required.

## 4. Lifecycle of Each Key Version

State names are conceptual examples; exact names and state transitions are defined differently by KMS/HSM providers.

| Conceptual State | New Encrypt/Sign | Old Decrypt/Verify | Meaning |
| --- | --- | --- | --- |
| **CREATED / PREPARED** | Not yet | Depends on testing | Version created, checking configuration and permissions before entering use. |
| **PRIMARY / ACTIVE_FOR_WRITE** | Yes | Yes, if permitted | Default version for new operations. |
| **DECRYPT_ONLY / VERIFY_ONLY** | No | Yes | Preserves access to data/signatures created prior to rotation. |
| **DISABLED / SUSPENDED** | No | Usually blocked by KMS | Temporarily blocks operations; data impact must be evaluated. |
| **PENDING_DESTROY / RETIRED** | No | System-dependent | Awaiting destruction after verifying conditions and retention period. |
| **DESTROYED** | No | Cannot use destroyed secret material | Unrecoverable via that material if all copies have been removed. |

Not every product supports a built-in *decrypt-only* state toggle. Sometimes it must be enforced by having applications stop selecting the old key for writes, IAM allowing only appropriate read operations, or data management processes separating permissions per version.

```mermaid
stateDiagram-v2
    [*] --> Prepared: Create v2
    Prepared --> Active: Approve for new use
    Active --> Legacy: Switch new writes to v3
    Legacy --> Retired: Valid dependencies end
    Retired --> Destroyed: Approved destruction
    Active --> Suspended: Suspected key compromise
    Legacy --> Suspended: Unauthorized usage detected
    Suspended --> Legacy: Remediate, assess, allow old reads
    Suspended --> Retired: No remaining reason to use
```

The **cryptoperiod allowed for creating new data** differs from **how long a key must be kept to decrypt or verify**. A version whose new-encryption window has ended may still need to exist for years to read backups or prove the validity of old signatures.

For **asymmetric signing keys**, *private key* lifecycle must be separated from *public key* or certificate distribution. After a private key stops signing and is destroyed per policy, the public key and trust evidence may still need retention to verify prior signatures.

## 5. Key Version During Rotation: What Changes and What Stays the Same?

Suppose on 01/01, `v1` is used to encrypt; on 01/07, `v2` is activated.

| Timeframe / Object | Key Used for New Writes | Key Needed to Read Created Data |
| --- | --- | --- |
| Before 01/07 | `v1` | `v1` |
| From 01/07, new data | `v2` | `v2` |
| From 01/07, unmigrated old data | `v2` | Still needs `v1` |
| After completing re-encryption of old data | `v2` | May only need `v2`, if no backups/other dependencies on `v1` remain |

Thus, **key rotation does not automatically re-encrypt all old ciphertexts**. Some services offer migration tools or internal material rotation, yet exact semantics must be verified against the product and encryption mode.

### 5.1. Safe Version Transition Plan

1. **Inventory dependencies:** which data, backups, queues, object storage, applications, tenants, tokens, and signatures still need which version.
2. **Create new version:** use CSPRNG or KMS/HSM key generation API; configure IAM, usage policy, and monitoring.
3. **Test forward compatibility:** confirm the new version can encrypt/sign; the system still decrypts/verifies old artifacts.
4. **Switch new writes:** update pointer/alias/current version. If multiple processes exist, manage caches, staged rollouts, and rollback capability.
5. **Monitor old version:** measure unmigrated data volume, old read request counts, `unknown key version` errors, and key availability.
6. **Migrate when needed:** rewrap DEKs or re-encrypt data depending on security goals; verify integrity and recoverability after each batch.
7. **Retire old usage permissions:** only after retention, verification, recovery requirements, and appropriate approvals are satisfied.
8. **Controlled destruction:** ensure copies, exports, replicas, backups, and provider deletion waiting periods are accounted for.

Changing the **default version** should be deployable consistently. If two instances briefly use `v1` and `v2` concurrently to create ciphertexts, the system can still work accurately if each ciphertext carries accurate version metadata and both versions remain supported.

### 5.2. Scheduled Rotation vs. Rotation Due to Suspected Key Compromise

- **Scheduled:** rotated per policy requirements or cryptoperiod review; old keys can continue to be protected for decrypting valid data.
- **Due to suspected compromise:** must immediately isolate usage permissions and affected data. Merely changing *current version* does not remediate ciphertexts an attacker already decrypted or old keys an attacker copied.

When a version is compromised, determine whether the attacker obtained **plaintext key material**, permission to call KMS/HSM, ciphertext copies, or forged signatures. From there decide whether to disable the version, revoke identities, re-encrypt data, reissue tokens/certificates, or report an incident.

## 6. Key Version in Envelope Encryption

In *envelope encryption*, there are typically at least two key tiers:

- **DEK (Data Encryption Key):** symmetric key directly encrypting a record, file, or data group.
- **KEK (Key Encryption Key):** key used to wrap the DEK; can be managed in KMS/HSM with multiple generations of key material.

In that case, you must explicitly answer **"are we talking about the DEK version or the KEK version?"**. One record may have its own DEK, with that DEK wrapped by `KEK-v4`; another record has a different DEK wrapped by `KEK-v5`.

```mermaid
flowchart LR
    subgraph KMS["KMS / HSM"]
      V4["KEK version v4"]
      V5["KEK version v5"]
    end
    subgraph Storage["Stored data"]
      D1["Ciphertext A"] --- W1["Wrapped DEK A"]
      D2["Ciphertext B"] --- W2["Wrapped DEK B"]
    end
    V4 -->|"wraps DEK A"| W1
    V5 -->|"wraps DEK B"| W2
```

### 6.1. Metadata Accompanying Ciphertext

An **illustrative** storage format:

```json
{
  "formatVersion": 1,
  "algorithm": "AES-256-GCM",
  "ciphertext": "<base64-ciphertext-and-tag>",
  "nonce": "<base64-random-nonce>",
  "wrappedDek": "<base64-encrypted-DEK>",
  "kekReference": "customer-profile/prod",
  "kekVersion": "v4",
  "aadContext": {
    "tenantId": "tenant-123",
    "recordId": "record-987"
  }
}
```

The fields and syntax above are **not** the contract of a specific KMS. Some KMSs embed the required info inside `wrappedDek` or the ciphertext blob and automatically pick the right key material on decryption; a separate `kekVersion` field may be unnecessary or unexposed. Store information sufficient for the backend **without assuming** every service allows specifying a version on decryption.

Key identifiers and versions are usually not secret, yet must have their **integrity protected** alongside decryption context. Never let user-supplied `keyId` or `version` values cause the system to freely access arbitrary keys in KMS. Applications need an allowed key list, tenant scope, permission checks, and additional data binding (*AAD* or *encryption context*) depending on the API.

**Nonce/IV** of modes like AES-GCM is not a key version. With the same DEK, reusing a nonce can break security; creating a new KEK version does not automatically fix nonce bugs or old DEK risks.

### 6.2. How Do Rewrap and Re-Encrypt Differ?

**Rewrap DEK:** unwrap the current DEK with the old KEK and re-wrap it with the new KEK. Data ciphertext typically stays unchanged because the DEK has not changed.

**Re-encrypt data:** decrypt the data ciphertext with the old DEK, generate an appropriate new DEK, and re-encrypt the plaintext; then store the new metadata and wrapped DEK. This is a different operation in scope, cost, and operational risk.

| Situation | Action to Consider | Why |
| --- | --- | --- |
| Scheduled KEK change, DEK still trusted | Rewrap DEK on demand or per KMS capabilities | Replaces the wrapping layer without rewriting all data ciphertexts. |
| DEK suspected of compromise | Re-encrypt with a new DEK | Rewrapping an old DEK does not make an exposed DEK secret again. |
| Data encryption algorithm no longer suitable | Re-encrypt with approved algorithm/mode | Changing the KEK does not fix issues in the data algorithm. |
| Only changing the default KEK version | Use new version for new operations, plan for old data | Old data does not change merely by moving a pointer. |

Even when only rewrapping, verify whether the operation supports **atomic updates**, recovery mechanisms, and interleaved reads during migration. Never delete old version metadata before the new wrapped DEK is persisted successfully.

## 7. Key Version for Asymmetric Keys and Digital Signatures

For signing key pairs, each version usually corresponds to a distinct **private key/public key** pair. The signing system selects the current private key, while the verifying system must locate the public key corresponding to the generated signature.

Example of part of a JWT/JWS header:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-v3"
}
```

`kid` helps the verifier locate the right key from a **configured trusted key set**. However, a JWT header is unauthenticated data **prior to** signature verification. Never use `kid` as an arbitrary file path, query, or URL; never auto-fetch keys from a token-requested endpoint; never accept a signing algorithm merely because the token declares it. Verifiers must enforce allowed algorithms, trusted key sources, issuer, audience, validity period, and relevant business conditions.

Typical JWT signing key rotation flow:

1. Create `signing-v4` and distribute the new **public key** to verifiers via a trusted channel.
2. Ensure verifiers accept both `signing-v3` and `signing-v4` during the transition phase.
3. Switch new signing to private key `signing-v4`, placing `kid=signing-v4` in the header.
4. Wait for tokens signed by `signing-v3` to expire per policy (or revoke tokens if an incident occurred).
5. Stop accepting `signing-v3` once no valid tokens depend on that version.

For document signatures requiring long-term verification, retain verification info, certificates, and timestamp evidence per policy. Destroying a private key after its new-signing period ends does not mean deleting the public key or all evidence for verifying old signatures.

## 8. Designing Key Version Flows in a Java Application

The example below focuses on **how to orchestrate versions** in an application without depending on a specific KMS API. `CryptoBackend` is an abstraction: the real implementation is responsible for executing authenticated encryption, retrieving keys from KMS/HSM, generating valid nonces, protecting DEKs in memory, verifying tags, and handling errors. Applications must never replace the backend by hard-coding key material.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

record CipherEnvelope(
    String keyId,
    String keyVersion,
    String algorithm,
    byte[] nonce,
    byte[] ciphertext
) {}

interface CryptoBackend {
    // Version approved for NEW ENCRYPTION.
    String activeVersionForEncrypt(String keyId);

    // Adapter must use standard-compliant algorithm, nonce, and AAD.
    CipherEnvelope encrypt(
        String keyId,
        String version,
        byte[] plaintext,
        byte[] aad
    );

    // Adapter must look up version safely and authenticate ciphertext/AAD.
    byte[] decrypt(CipherEnvelope envelope, byte[] aad);
}

final class CustomerProfileCrypto {
    private static final String KEY_ID = "customer-profile/prod";
    private static final String ALGORITHM = "AES-256-GCM";
    private final CryptoBackend backend;

    CustomerProfileCrypto(CryptoBackend backend) {
        this.backend = backend;
    }

    CipherEnvelope encryptNew(
        String tenantId, String recordId, byte[] plaintext
    ) {
        String version = backend.activeVersionForEncrypt(KEY_ID);
        if (version == null || version.isBlank()) {
            throw new IllegalStateException("No active key version");
        }
        return backend.encrypt(
            KEY_ID, version, plaintext, aad(tenantId, recordId)
        );
    }

    byte[] decryptExisting(
        String tenantId, String recordId, CipherEnvelope envelope
    ) {
        // Prevent untrusted metadata from routing to another key.
        if (!KEY_ID.equals(envelope.keyId())
                || !ALGORITHM.equals(envelope.algorithm())
                || envelope.keyVersion() == null
                || envelope.keyVersion().isBlank()) {
            throw new SecurityException("Unsupported key reference");
        }

        // Do not use activeVersionForEncrypt() here:
        // old ciphertext may need v1 even though the new write version is v3.
        return backend.decrypt(
            envelope, aad(tenantId, recordId)
        );
    }

    // Length-prefixed encoding to avoid delimiter collisions.
    private static byte[] aad(String tenantId, String recordId) {
        byte[] tenant = tenantId.getBytes(StandardCharsets.UTF_8);
        byte[] record = recordId.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(8 + tenant.length + record.length)
                .putInt(tenant.length).put(tenant)
                .putInt(record.length).put(record)
                .array();
    }
}
```

Key takeaways from the example:

- The **write path** queries the active version at the time of ciphertext creation.
- The **read path** uses the info associated with the ciphertext and a backend capable of decrypting old versions; do not attempt to decrypt all data with the newest version.
- **AAD** binds the ciphertext to `tenantId` and `recordId`; reading with the wrong context must fail when the adapter uses AEAD properly. Systems across different languages must agree on the exact byte format of AAD.
- Check `keyId` and algorithm before routing, while the backend must verify the version belongs to a trusted registry and disallow banned keys. String checks alone in the example do not replace IAM or metadata integrity verification.
- `CipherEnvelope` models the case where the application manages version metadata. If KMS uses a ciphertext blob with internal metadata and selects key material automatically, the adapter will be designed to match that contract.
- The example uses abstract Java APIs to illustrate the pattern; it omits KMS implementation, serialization, retries, timeouts, concurrency, large data handling, and recoverability testing, so it is not a complete production application.

### 8.1. Do Not Let Caches Cause Version Drift During Rotation

Suppose three instances are serving:

```text
09:00 - default = v2, all instances create ciphertext with v2
09:10 - operator switches default to v3
09:11 - instance A refreshed cache -> creates with v3
09:11 - instance B has not refreshed cache -> still creates with v2
09:15 - instance B updates cache -> creates with v3
```

Two versions creating ciphertexts concurrently during a transition window can be **acceptable if policy permits**, the system records accurate version identification, and v2 has not been disabled. If the requirement is "after 09:10 absolutely no new records may use v2," there must be a configuration sync mechanism and rejection of writes still using the old version; updating an alias in one place alone does not guarantee all instances are synchronized.

### 8.2. Format Version Is Also Part of Data Formatting

If an application manages metadata itself, it should have a **`formatVersion`** independent of **`keyVersion`**:

- `formatVersion` indicates the envelope structure, field encoding, and AAD format.
- `keyVersion` indicates the cryptographic material generation or reference needed for decryption.
- `algorithm` indicates the cryptographic scheme used to create the ciphertext.

When upgrading from one ciphertext format to another, merely incrementing `keyVersion` cannot replace a format migration process. Conversely, changing serialization does not require changing key material if policy and cryptographic design allow it.

## 9. How Do KMS/HSM Store and Select Key Versions?

Distinguish **general concepts** from **specific product behavior**:

| Deployment Model | How Applications Reference It | How Old Data Is Decrypted |
| --- | --- | --- |
| **KMS with exposed versions** | `logicalKeyId` and specific `versionId` or primary version. | Relies on version/metadata to pick corresponding material, per provider API. |
| **KMS rotating material internally** | Often continues using the same `keyId`. | Service locates material from ciphertext/blob if supported; application does not necessarily see versions. |
| **HSM with separate key objects** | Each generation can be a separate key object/handle. | Application or key management layer must maintain handle mapping and version policy. |
| **Application-managed key ring** | One `logicalKeyId` maps to application-managed versions. | Application selects version, but must ensure commensurate key material protection and authorization. |

**Do not infer** that every KMS has a `decrypt(versionId)` endpoint, that every key is exportable, or that every platform supports disabling individual versions. Check the SDK, API, rotation mechanics, ciphertext format, and destruction policy of the technology in use before designing a migration.

With HSMs, *non-exportable keys* reduce the risk of direct key material exposure, yet if an identity is granted overly broad `decrypt` or `sign` permissions, an attacker can still abuse operations. Hence, permission policies must be scoped by principal, operation, purpose, environment, and auditability—not just by version number.

## 10. Access Control and Auditing by Version

A key version record should carry governance info sufficient to answer **who created it, who is using it, which records still depend on it, and when it can be destroyed**.

Illustrative inventory fields:

```yaml
logical_key_id: customer-profile/prod
version: v3
purpose: encrypt-customer-data
algorithm: AES-256-GCM
environment: production
owner: customer-data-team
created_at: "2026-07-01T08:00:00Z"
write_state: active
read_state: allowed
supersedes: v2
rotation_reason: scheduled-policy-review
retention_decision: pending-inventory
approval_reference: SEC-CHANGE-2026-042
```

This is **example metadata**, not a secret data table: never place plaintext key material in inventory. The `write_state` and `read_state` flags are a policy model; enforcing them on KMS must map to supported IAM/APIs.

Minimum logs for version changes and sensitive activities should include: **identity**, `keyId`/version if exposed by the system, action, timestamp, environment, request ID, and outcome. Specifically monitor version creation, primary switching, permission grants, disablement, re-enablement, deletion scheduling, and actual deletion. Never write plaintext, private keys, DEKs, or customer data into logs.

Useful operational metrics:

- Number of records/ciphertexts still referencing each version.
- Number of tasks still encrypting/signing with a version retired from new operations.
- Rates of `unknown version`, `disabled key`, and `authentication failed` errors after rotation.
- Number of identities holding usage or admin permissions on old versions.
- Number of backups/signatures/tokens still depending on a version awaiting destruction.
- Migration completion time and decryption/recovery drill results.

A common misconception: a chart showing "zero `v1` queries in 30 days" **does not prove** `v1` has no remaining dependencies. Data may only be accessed during incidents, rarely executed scheduled jobs, or long-term backups.

## 11. Handling Errors When a Version Is No Longer Usable

| Symptom | Possible Cause | Approach |
| --- | --- | --- |
| `Unknown key version` | Missing metadata, wrong mapping, stale cache, or version not imported in new environment. | Check `keyId`, registry, backups, and environment promotion process; never substitute a new key to try decrypting. |
| `Key disabled` | Version temporarily locked or disabled due to incident. | Check approvals, incident status, and recovery plan; never re-enable arbitrarily. |
| `Authentication tag mismatch` | Wrong DEK, nonce/AAD, tampered data, or mismatched metadata. | Preserve samples for investigation, verify integrity and mapping; never bypass tag verification. |
| Unable to verify old JWTs after rotation | Verifier removed old public key too early or JWKS cache is stale. | Maintain appropriate overlap window and check expiration/token revocation. |
| Unable to read backups after key destruction | Backups still depended on destroyed material. | Restore from valid replica/key path if available; add dependency checks before next destruction. |
| New ciphertexts occasionally still use old version | Staged rollout, version cache, or queue retries. | Observe write version per request and set cutover rules; verify idempotency. |

If a record lacks key identification info, **do not brute-force try all keys** on real data as a default fix. That approach can cause abnormal load, broaden decryption permissions, mask formatting bugs, and complicate auditing. Prefer recovering metadata from trusted sources or controlled migration, with clear scope and logging.

### 11.1. Permanent Destruction Cases

When key material is genuinely destroyed, with no valid copies remaining and no pre-designed recovery path, ciphertexts still depending on it become undecryptable by normal means. This can be used intentionally for *cryptographic erasure*, yet can also cause severe data loss if inventoried incorrectly.

Before destroying a version, simultaneously confirm: live data, backups, snapshots, queues, and archives have been checked; legal/audit requirements are met; signatures still needing verification have been addressed; restore testing succeeded; and authorized approvers approved deletion. If the provider enforces a deletion waiting period, explicitly document the deadline and approval responsibilities.

## 12. Real-World Scenario: From v1 to v3 Without Data Loss

The `orders-prod` service stores 2 million orders using envelope encryption. Initially, order DEKs were wrapped with `KEK-v1`. After one rotation, new data used `KEK-v2`. Six months later, the security team needs to move to `KEK-v3`.

A safe deployment path:

1. **Take dependency inventory:** count records with DEKs wrapped by `v1`, `v2`, `v3`; include historical storage tiers, object versions, and backups.
2. **Prepare v3:** create the key in KMS/HSM, grant exact permissions to the `orders-prod` identity, test decrypting sample v1/v2 data and new encryption with v3.
3. **Switch new writes:** all new orders use v3; telemetry records actual versions to spot instances still using v2.
4. **Parallel reads:** read APIs continue accessing DEKs wrapped with v1/v2/v3 per valid formats and mappings.
5. **Migration:** if policy requires replacing the KEK layer on old records, rewrap DEKs in batches; persist the new blob successfully before updating pointers/metadata, with safe retries.
6. **Verification:** reconcile record counts, spot-check ciphertexts, verify integrity, and rehearse restoring one backup.
7. **Evaluate retirement:** when no valid dependencies remain and retention allows, propose disabling/destroying v1 and v2 via an approved workflow.

In the case where `KEK-v1` is compromised, the process must change per incident assessment: replacing DEKs/re-encrypting data may be required, since mere rewrapping does not restore confidentiality to DEKs an attacker already extracted.

The decisive point here is that **v3 becoming the new write version does not mean v1 and v2 can be destroyed immediately**. Ability to read old data and recoverability are prerequisites for a successful rotation.

## 13. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`version = v3` means the entire system already uses v3." | It may only be the default version for new writes; old data still depends on prior versions. |
| "Old versions are insecure so they must be deleted immediately." | Retire obsolete usage purposes, yet preserve read/verification capability when legitimate obligations or dependencies exist. |
| "Only recording `keyId` is enough, no other metadata needed." | Depending on KMS, ciphertext may need version, algorithm, nonce, AAD/encryption context, and format version. |
| "Changing KEK version means changing DEKs and re-encrypting all data." | Rewrap and re-encrypt are two different operations. |
| "An alias always points directly to a version." | Some KMS aliases point to a key resource, while some platforms support version-level routing; check the actual contract. |
| "Having an HSM eliminates the need to separate usage permissions per version." | HSMs can still be abused via APIs by overly broad identities. |
| "`kid` in a JWT is proof the token is valid." | `kid` is only a key-selection hint; signature and claims must be verified against a trusted set. |
| "Seeing no v1 read traffic means v1 can be destroyed." | Backups/archives, rare jobs, and long-lived signatures may still need v1. |

## 14. Key Version Design Framework for Real Systems

When designing an encryption feature, answer the following questions definitively before going to production:

1. **Identification:** Where are Key ID and version defined? Does KMS return explicit metadata or only provide self-decrypting ciphertext blobs?
2. **Scope:** Are versions separated by application, environment, tenant, and cryptographic purpose?
3. **Write/Read:** How do new writes obtain an allowed version? How do old reads locate the right material and check permissions?
4. **Integrity:** Are version metadata, tenant context, and algorithm authenticated or securely bound to the ciphertext?
5. **Rotation:** Are there parallel-run phases, caches, cutovers, retry/idempotency mechanisms, and rollback plans?
6. **Migration:** Is rewrap or re-encrypt needed? What are completion criteria and dependency checks?
7. **Control:** Who can create, use, switch primary, disable, and destroy each version? Is there separation of duties?
8. **Recovery:** Do backups have sufficient data and key permissions to restore? Have restores been rehearsed on records using old versions?
9. **Auditing:** Can you detect apps still writing with old versions or unauthorized version operations?
10. **Destruction:** Can you prove no valid data, signatures, tokens, or backups still require that version?

**Remember:** *Key version* is a mechanism to identify generations of key material and support controlled cryptographic transitions. Proper design must enable **shifting new operations to new versions**, **retaining valid read/verification capability with old versions**, and **destroying old versions at the right time with evidence**. This is an important foundation for combining KMS/HSM, envelope encryption, IAM, and auditing into a secure key management system.
