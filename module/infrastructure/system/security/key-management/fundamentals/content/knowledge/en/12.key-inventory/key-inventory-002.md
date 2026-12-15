# Key Identifier: Identifying Keys in Inventory and Lifecycle Management Systems

A platform runs multiple Java services, hundreds of tenants, and tens of thousands of keys used for AES-GCM, HMAC, RSA, Ed25519, and envelope encryption. When a record from three years ago needs decryption, the system must know **precisely which key was used**, which version can still decrypt it, who is permitted to call the KMS/HSM, and whether the key was rotated or deactivated. If only strings like **main-key**, **default**, or **customer-key** are stored, applications can easily pick the wrong key after an alias changes.

A **key identifier** is a value used to **identify and reference a key object within a clearly defined scope**. A key identifier is not the **key material** itself and does not inherently grant permission to use the key. It must be combined with **namespace, version, metadata, lifecycle state, and access policy** so a *key inventory* system can accurately answer: *which key, whose key, for what purpose, in what state, and permitted for which operations?*

In the **Key inventory** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, key identifiers bridge symmetric/asymmetric cryptography, digital signatures, HMAC, KMS/HSM, and envelope encryption with the **create → provision → store → use → rotate → revoke → destroy** lifecycle. Proper identification makes a system auditable and recoverable; poor identification leads to wrong-key selection, cross-tenant data exposure, or inability to decrypt historical data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a **key identifier** is and distinguish it from **key material**, **key alias**, **key version**, **key handle**, **public-key fingerprint**, and **certificate identifier**.
2. Define requirements for **scope, uniqueness, stability, non-reuse, and traceability** when designing key identifiers.
3. Design a **key inventory** record linking a key ID to its owner, tenant, purpose, algorithm, state, provider, and policy.
4. Use key IDs/versions in **envelope encryption**, **AES-GCM AAD**, **JWKS/JWS**, and **KMS/HSM** without mistaking metadata for trust evidence.
5. Propose strategies to resolve historical key versions, rotate keys, and retire old keys without breaking data recoverability.
6. Write a Java 17 example validating **key reference, tenant, purpose, and state** when selecting a key for encryption/decryption.
7. Recognize risks of **key confusion, alias drift, cross-tenant lookup, algorithm downgrade, ID collision, and forged metadata**.

## 2. What Does a Key Identifier Represent?

Depending on the system contract, a key identifier can identify **a specific key object**, **a key version**, or **a logical entity containing multiple versions**. Before choosing a string format, lock down its semantics.

For example, there are two valid models:

~~~text
Model A - Immutable key-material ID:
  keyId = 8fa2...e7b1  -> key material v1
  keyId = 4ac6...1f90  -> key material v2
  alias = billing-current -> points to keyId v2

Model B - Logical ID + version:
  keyId = billing-signing-key
    version = 1 -> material v1
    version = 2 -> material v2
  alias = billing-current -> (keyId, version=2)
~~~

Both can be safe if **every reference to key material resolves unambiguously**, backed by a trusted registry and versioning policy. However, **never mix the two models**: if a provider generates a new key ID on every rotation, do not assume incrementing a version field suffices to locate the old private key.

### 2.1. Distinguishing Related Terms

| Term | Nature | Is It Key Material? | Notes |
|---|---|---|---|
| **Key identifier (key ID)** | Value identifying a key object/slot within a scope | **No** | Must have uniqueness and lookup rules |
| **Key version** | Specific version of key material or key record | No | Essential for reading historical ciphertexts/signatures |
| **Key alias** | Convenient name that can repoint to another key ID/version | No | **Do not rely on a mutable alias for historical decryption** |
| **Key reference** | Full reference, potentially including namespace + key ID + version | No | Can be a URI, handle, resource path, or structured fields |
| **Key handle** | Provider token/object used to operate on a key | Not necessarily; may be an opaque reference | Not guaranteed portable or usable outside the provider |
| **Key material** | SecretKey, private key, public key, or secret bytes forming the key | **Yes** | Protect according to sensitivity and purpose |
| **Public-key fingerprint/thumbprint** | Digest/structure computed from a public key representation | Not a key | Helps matching, **does not establish trust on its own** |
| **Certificate serial/SKI/AKI** | Fields relating to certificates, public keys, and issuers | No | Have dedicated scope and rules in PKI |
| **Key owner/tenant** | Accountable entity / data domain | No | An ID string does not grant automatic authorization |
| **Key state** | Active, suspended, deactivated, destroyed... | No | Determines which operations are permitted by policy |

Never call a **KeyId** string returned by a KMS an "AES key." It is usually just **metadata or a resource reference**; whether Encrypt/Decrypt/Sign can succeed also depends on **key type, key purpose, policy, IAM, and state**.

### 2.2. Key ID, Alias, and Version in a Lookup

~~~mermaid
flowchart TD
    R["Request with key reference"] --> V["Authenticate principal and tenant"]
    V --> L["Look up key registry in permitted namespace"]
    L --> K["Resolve exact keyId + version"]
    K --> S["Check state, purpose, algorithm, and IAM"]
    S --> P["Obtain provider key handle / KMS resource ID"]
    P --> O["Execute crypto operation per policy"]
    A["Alias: current-encryption"] --> B["Use only for selecting a new key"]
    B --> L
    H["Historical ciphertext records v3"] --> K
~~~

When **encrypting new data**, an application may use a trusted alias **current-encryption** to fetch the current version and then **persist the actual key reference used**. When **decrypting historical data**, the application should resolve the exact key version recorded with the ciphertext, rather than picking the current alias.

**An alias is not an authorization mechanism.** If an attacker has permission to modify an alias and point it to a key they control, new data could be encrypted for the wrong recipient or a signing flow could select the wrong identity. Alias changes must be controlled and audited.

## 3. Essential Properties of a Key Identifier

### 3.1. Uniqueness Must Be Defined Within a Scope

The question is not just **"Is the ID unique?"** but **"unique where, and for how long?"**

| Scope | Example | Requirement |
|---|---|---|
| Within a **provider/account/region** | KMS-assigned ID | Do not assume global uniqueness unless guaranteed by the provider |
| Within a **tenant** | tenant-42 / customer-data | Disallow cross-tenant references caused by ambiguous namespaces |
| Within an **application/environment** | prod / billing / signing | Prevent test keys from resolving as prod keys |
| Within a **key family** | billing-sign + version | Never let two different key materials share the same key ID/version |
| Across the **enterprise inventory** | internal opaque ID / UUID | Require indexes/constraints, import rules, and multi-provider sync |

When integrating multiple KMSes/HSMs, a system can construct a **namespaced key reference**:

~~~text
keyRef = {
    provider: "enterprise-kms-a",
    accountOrPartition: "prod-main",
    location: "region-1",
    keyId: "b8e2df83-4efe-4eb9-8ed2-f76a7c0b534e",
    version: "v3"
}
~~~

This is an example structure, not a specific vendor's schema. Do not pass this custom format into a provider API if unsupported; at the application boundary, **map** it to the provider's resource identifier and version per contract.

### 3.2. Stability and Non-Reuse

An ID stored in millions of ciphertext records must **retain a stable meaning** for the entire lifetime of those records. After destroying a key, retain a **tombstone/audit record** so the ID is never reused for new material, adhering to retention policies and preventing old identifiers from resolving to the wrong material.

Do not do this:

~~~text
2025: keyId = "customer-key-01" -> old DEK
2026: old DEK destroyed
2026: keyId = "customer-key-01" -> unrelated new DEK
~~~

If 2025 ciphertexts still record **customer-key-01**, the application may pick the wrong new DEK. Even when AES-GCM tag verification fails, the service suffers downtime and corrupted audits; in systems/protocols lacking authenticated checks, the consequences can be far worse.

Use **non-reusable IDs** and immutable version/key records. Key destruction does not necessarily mean deleting all inventory metadata; reference data is often needed for auditing, forensics, and lifecycle proof.

### 3.3. Opacity, Length, and Predictability

A key ID **does not need to be secret** and does not have to be unguessable like a login token. UUIDs or provider-issued opaque strings are convenient choices to prevent collisions and semantic leakage. A predictable ID like **key-000001** does not by itself expose the AES key, **provided all operations are properly authenticated and authorized**.

However, IDs can cause **metadata leakage** if they embed emails, customer numbers, contract IDs, environment names, or org details. For public-facing identifiers, consider opaque IDs instead of PII-bearing strings. Never use a **key ID as a bearer token**, password, API key, or proof of key possession.

### 3.4. Normalization and Lookup Protection

- Define **case sensitivity**, Unicode rules, allowed characters, length limits, and version formats.
- Avoid **ambiguous string concatenation**, such as joining tenant + `":"` + keyId when values may contain delimiters.
- Prefer **distinct typed fields** or length-prefixed encoding when feeding identifiers into signatures/AAD.
- Enforce **unique constraints** per namespace and key-material identity; handle races during import/rotation.
- Never pass unvalidated input key IDs into file paths, dynamic SQL queries, or arbitrary URL calls.
- For client-supplied key IDs, look them up within an **authorized registry**, never turning them directly into permission to use a key.

## 4. Which Fields Belong in a Key Inventory Record?

A useful inventory is not merely a list of IDs, but a **registry of key objects, key usage, and lifecycle states**.

| Group | Recommended Fields | Purpose |
|---|---|---|
| **Identity** | inventoryId, providerKeyId, keyVersion, namespace | Distinguish keys/versions and locate the right resource |
| **Ownership** | owner, tenantId, application, environment | Establish governance domain and data scope |
| **Crypto type** | symmetric/asymmetric/HMAC, algorithm, size/curve | Prevent selecting wrong algorithm/key type |
| **Purpose** | Encrypt, Decrypt, Wrap, Unwrap, Sign, Verify, MAC, Derive | Enforce valid key usage |
| **Provider** | KMS/HSM name, partition/account, region, key handle | Locate the key without storing raw material |
| **Lifecycle** | state, createdAt, activatedAt, retiredAt, destruction schedule | Track state transitions and cryptoperiod |
| **Rotation** | parent key family, previous/next version, rotation policy | Maintain migration paths and historical readability |
| **Access policy** | policy reference/version, IAM scope, allowed principals | Separate identity from authorization |
| **Audit** | creator, reviewer, lastUsedAt, lastOperation, incident reference | Traceability and investigation |
| **Dependencies** | data sets, services, encrypted DEKs, certificates/JWKS | Verify safety before deactivation/destruction |

An inventory **must not contain plaintext DEKs/private keys just to "have complete data."** The inventory stores **metadata and references**, while key material remains protected inside a KMS/HSM or policy-governed key store.

### 4.1. Illustrative Record Example

~~~json
{
  "inventoryId": "inv-key-8f3c",
  "namespace": "production/customer-data",
  "provider": "enterprise-kms-a",
  "providerKeyId": "b8e2df83-4efe-4eb9-8ed2-f76a7c0b534e",
  "keyVersion": "v3",
  "tenantId": "tenant-42",
  "owner": "customer-data-service",
  "purpose": ["ENCRYPT", "DECRYPT"],
  "algorithm": "AES-256-GCM",
  "lifecycleState": "ACTIVE",
  "createdAt": "2026-01-10T10:00:00Z",
  "policyRef": "policy/customer-tenant-keys/v4",
  "rotationGroup": "tenant-42/customer-records",
  "previousVersion": "v2",
  "keyMaterial": "NOT_STORED_IN_INVENTORY"
}
~~~

The record above is an **instructional schema**. In practice, a provider may not let applications freely set every field, and **a KMS KEK** typically has a different purpose/wrapping operation than an **AES-GCM DEK**. **Do not label a KMS resource with AES-GCM simply because the application uses DEKs protected by that KMS**; distinguish key material and operations at each layer.

### 4.2. Connecting to the Key Lifecycle

~~~mermaid
flowchart TD
    A["Generate/Import key material"] --> B["Register keyId, version, owner, and purpose"]
    B --> C["Provisioning + verify IAM/KMS"]
    C --> D["Activate exact key reference"]
    D --> E["Operation log: keyId/version + principal + result"]
    E --> F["Rotate: new version/keyId, repoint alias if applicable"]
    F --> G["Retain historical reference for Decrypt/Verify when permitted"]
    G --> H["Deactivate/Disable/Revoke per policy"]
    H --> I["Check dependencies, backups, and restore"]
    I --> J["Destroy material when eligible"]
    J --> K["Retain tombstone/audit metadata per retention"]
~~~

**A rotation event must never overwrite information about old material.** If a key ID is reassigned to different material while old ciphertexts still exist, the system loses deterministic historical resolution. A good inventory can answer **which ciphertexts or signatures still depend on an old key version** prior to deletion.

## 5. Key IDs in KMS, HSM, PKI, and Protocols

Not every domain uses the term **key identifier** with the same scope.

### 5.1. KMS/HSM

A KMS may have a **resource name/key ID, key version, and alias**; an HSM/PKCS#11 module may use **slot/session, object handle, label, and CKA_ID** depending on the vendor. These fields serve lookup differently:

- **Resource ID/version:** identifies the object or version in provider APIs.
- **Alias:** convenient for selecting the current key, though its target can change.
- **Key handle:** may be valid only within a given session/partition; not automatically portable across restarts or HSM replacements.
- **PKCS#11 CKA_ID/label:** object attributes per PKCS#11/vendor semantics; **never assume HSM-wide uniqueness** without namespace/unique-constraint enforcement.

When an application uses multiple providers, build a **controlled mapping layer** from **inventory key ID + version** to the exact resource reference. Never pass a **caller-supplied key ID** straight into **Decrypt/Unwrap/Sign** APIs while bypassing tenant/purpose/IAM checks.

### 5.2. JWK/JWKS and JWS

In **JSON Web Key (JWK)**, the **kid** (*key ID*) field is a hint helping the recipient select the right candidate from a key set. In **JWS/JWT**, **kid** in the header is used to look up the verification key; it is **not proof that the key is trusted**.

Illustrative JWKS example:

~~~json
{
  "keys": [
    {
      "kty": "OKP",
      "crv": "Ed25519",
      "kid": "issuer-a-sign-v5",
      "x": "<BASE64URL_PUBLIC_KEY>"
    },
    {
      "kty": "OKP",
      "crv": "Ed25519",
      "kid": "issuer-a-sign-v4",
      "x": "<BASE64URL_OLD_PUBLIC_KEY>"
    }
  ]
}
~~~

Values in angle brackets are **placeholders**, not real public keys. A proper verifier must:

1. Determine the trusted **issuer/trust domain** from configuration/policy, never solely from the `kid` string.
2. Fetch JWKS from a **trusted endpoint** and protect transport, caching, TTL, and failure behavior.
3. Enforce **alg, kty, key usage, issuer, and audience** per policy; never let an attacker choose the algorithm or key URL.
4. Scope **kid within the issuer/JWKS**, never assuming one `kid` is unique across all organizations.
5. During rotation, publish the new key before signing with it and retain the old public key long enough for valid tokens/signatures, unless an incident requires revocation.

A **JWK thumbprint** computed over a public JWK per standard rules can aid identification/matching; however, a thumbprint only proves **consistency with those public key bytes**, not that it belongs to a legitimate issuer. Also never let a JWS header dictate an arbitrary JWKS download URL, which invites SSRF or trust-anchor substitution.

### 5.3. X.509 Certificates

A certificate can be identified by **issuer + serial number** and may contain a **Subject Key Identifier (SKI)** or **Authority Key Identifier (AKI)** to assist key matching and chain building. Those fields **cannot be arbitrarily equated with a KMS `providerKeyId`**.

For example, the same public/private key pair can appear in different certificates depending on issuance conditions; certificate identity and key-material identity are distinct relationships. Likewise, a revoked certificate does not automatically mean the HSM destroyed the private key. The registry must map these objects with their respective scopes and lifetimes.

### 5.4. Sender and Receiver Key Identifiers

In asymmetric cryptography, separate **recipient encryption key ID** and **sender signing key ID**:

~~~text
Encrypted payload:
    recipientKeyRef -> public/private key protecting the DEK
    payloadKeyRef   -> DEK/KEK reference if applicable

Signed payload:
    signerKeyRef    -> public/private signing key
    signatureAlg    -> Ed25519 / ECDSA / RSA-PSS per policy
~~~

A key ID named **sign-v4** must never be interpreted as a decryption key simply because both belong to `tenant-42`. Register **purpose** and **key type**, restrict them in the KMS, and validate them on every call.

## 6. A Key Identifier Is Not Authorization or a Source of Trust

**Knowing a key ID does not mean being permitted to Encrypt, Decrypt, Sign, or Unwrap.** Key IDs are generally non-secret metadata; an attacker may observe them in envelopes, JWTs, audits, or configuration files. If an API performs Decrypt given only a `keyId`, the flaw is **broken access control**, not an insufficiently long ID string.

### 6.1. Safe Verification Order

~~~text
Authenticated principal
    |
    +--> Verify tenant/environment from trusted identity
    |
    +--> Parse key reference, validate format and namespace
    |
    +--> Resolve ID/version via controlled registry
    |
    +--> Check owner, tenant, purpose, algorithm, and lifecycle state
    |
    +--> IAM/key policy for the specific operation
    |
    +--> Call KMS/HSM or crypto provider
    |
    +--> Audit actor, key reference, operation, outcome
~~~

**An input key ID is merely a lookup hint, not an authorization grant.** The application layer must verify it against the tenant/record being accessed; the KMS/HSM layer must enforce policy against the caller principal and key reference. Do not rely on only a single check layer.

### 6.2. Key Confusion and Cross-Tenant Lookup

A classic design flaw:

~~~text
GET /api/decrypt?keyId=customer-key-v2

Client A sends tenant B's keyId.
Service resolves keyId in a global map and uses a service-role with Decrypt on all keys.
=> Service becomes a confused deputy, helping A decrypt B's data.
~~~

Mitigation: bind the key reference to the **authenticated principal's tenant**, data type, purpose, resource/record, IAM, and encryption context where supported. A service role's **Decrypt** permission in KMS must be further constrained via tenant isolation design or segmented key policies.

**Do not substitute hashed key IDs or hard-to-guess UUIDs for authorization.** Even if an ID leaks, security controls must still hold. Some APIs should suppress key ID enumeration to avoid metadata leakage, but that is defense in depth, not authorization.

### 6.3. Alias Drift and Algorithm Confusion

- **Alias drift:** the **primary** alias is switched to new material, while old records store only the alias and can no longer resolve the exact key used.
- **Algorithm confusion:** the system accepts an **algorithm** field from input and chooses processing logic without verifying key type/purpose, potentially accepting disallowed algorithms.
- **Namespace confusion:** the same **kid=v1** exists across multiple issuers; a verifier uses a global key cache not scoped by issuer.
- **Key version mismatch:** the application changes the version in metadata without updating the corresponding wrapped DEK/ciphertext/AAD.
- **Provider mapping drift:** an internal key ID points to the wrong account/partition/region after a migration.

Control these risks with a **trusted key registry, typed references, algorithm allowlists, immutable versions, auditing, and migration testing**. For security-relevant metadata, establish **integrity verification** rather than checking mere presence.

### 6.4. Should Key IDs Be Redacted from Logs?

Key IDs are **usually not secret**, and logging exact IDs/versions is valuable for auditing. However, ID strings can expose **tenants, environments, resource addresses, or partner relationships**. Therefore:

- Log only to **access-controlled audit channels** with principal, operation, key ID/version, result, correlation ID, and timestamp.
- Never log **raw DEKs/KEKs/private keys, passwords, bearer tokens**, sensitive encrypted key exports, or customer plaintext.
- For general/public logs, use **internal inventory references** free of PII or reduce granularity per policy.
- Do not treat **hash(keyId)** as guaranteed anonymization if the keyId space is small or guessable; it can still be reversed via dictionary attacks.

## 7. Key Identifiers in Envelope Encryption and AES-GCM AAD

In **envelope encryption**, a **DEK** encrypts the payload using AES-GCM; a **KEK** or public-key wrapping mechanism protects the DEK. Stored records typically need both the **DEK/wrapping key reference** and the encryption parameters.

~~~mermaid
sequenceDiagram
    participant App as Java Service
    participant Reg as Key Registry
    participant KMS as KMS/HSM
    participant DB as Database
    App->>Reg: Fetch active key reference for tenant/purpose
    Reg-->>App: keyId + version + algorithm + provider mapping
    App->>KMS: GenerateDataKey / WrapDEK with authorized ref
    KMS-->>App: Ephemeral DEK + wrapped DEK / key metadata
    App->>App: AES-GCM Encrypt with nonce + AAD
    App->>DB: ciphertext+tag, nonce, wrapped DEK, keyId/version
    Note over Reg,KMS: Key version is rotated
    App->>DB: Read old record
    DB-->>App: envelope containing old version ref
    App->>Reg: Resolve exact old keyId/version, check policy
    App->>KMS: Unwrap DEK with exact key version
    KMS-->>App: Authorized DEK
    App->>App: AES-GCM Verify tag then Decrypt
~~~

Illustrative envelope:

~~~json
{
  "formatVersion": 1,
  "tenantId": "tenant-42",
  "recordId": "customer-123",
  "payloadAlgorithm": "AES-256-GCM",
  "wrappingKeyRef": {
    "namespace": "production/customer-data",
    "keyId": "kek-customer-42",
    "keyVersion": "v3"
  },
  "wrappedDek": "<BASE64_WRAPPED_DEK>",
  "nonce": "<BASE64_12_BYTE_NONCE>",
  "ciphertextWithTag": "<BASE64_CIPHERTEXT_AND_TAG>"
}
~~~

**All Base64 strings here are placeholders.** Base64 is encoding, not encryption. In systems using DEKs derived directly from a root secret instead of wrapped DEKs, persist the appropriate **KDF ID, root version, salt, and info schema**. Do not assume every envelope shares the same field set.

### 7.1. Why Include the Key ID in AAD?

**AES-GCM** provides authenticated encryption. **AAD (Additional Authenticated Data)** is authenticated alongside the ciphertext without being encrypted. Critical fields can be bound such as:

~~~text
AAD = EncodeCanonical(
    "customer-record-format-v1",
    tenantId,
    recordId,
    payloadAlgorithm,
    keyId,
    keyVersion
)
~~~

If a record's keyId/version or tenant/record ID is tampered with, authentication tag verification fails when **AAD is reconstructed properly**, detecting metadata substitution. However, there are three important limitations:

1. **AAD does not authenticate the caller:** `tenantId` must be checked against a trusted identity/permission source, not blindly trusted from an attacker-supplied field.
2. **AAD is verified only after obtaining the right DEK:** key lookup and KMS permission checks occur before tag verification, so they require independent validation and IAM.
3. **Rotation affects AAD:** if the wrapping key version is placed inside payload AAD and the DEK is later rewrapped from KEK-v3 to KEK-v4, **merely changing `keyVersion` breaks the tag**. Design the boundary between wrapping metadata and content AAD carefully: either authenticate wrapping metadata separately, or re-authenticate/re-encrypt the payload per procedure when changing AAD.

**A key ID carries no secrecy**, yet **the accuracy, integrity, and scope of the key ID** are vital. Recording the right key under the wrong tenant can turn a service into a confused deputy; recording an alias instead of a key version can break recoverability.

### 7.2. Rewrap Differs from Re-Encrypt

Suppose the payload is encrypted by **DEK-7** while the DEK protection layer uses **KEK-v3**:

~~~text
Payload ciphertext = AES-GCM(DEK-7, plaintext, nonce, aad)
Wrapped DEK        = Wrap(KEK-v3, DEK-7)

After KEK rotation:
New wrapped DEK    = Wrap(KEK-v4, DEK-7)
Payload ciphertext can remain unchanged if AAD/content contract does not change.
~~~

If **DEK-7 is compromised**, rewrapping with a new KEK does **not** undo an adversary possessing the DEK. Consider replacing the DEK and re-encrypting the payload. If the key ID/KEK version sits inside payload AAD, the rewrap flow must handle **metadata authentication** as noted above, rather than naively editing a JSON field.

### 7.3. Can a Hash of the DEK Replace a Key ID?

**Do not use a digest of a secret key as a general-purpose identifier without a well-analyzed protocol need.** `Hash(DEK)` is not a wrapped DEK and cannot recover the DEK; placing a secret's fingerprint in logs/metadata can leak information or violate key-material governance policies.

For **public keys**, a standardized fingerprint can serve matching and identification, though **the fingerprint must still be verified from a trusted source**. For **secret/private keys**, prefer registry/KMS-generated IDs mapped through protected key handles.

## 8. Key Selection Workflow for a Cryptographic Operation

A key ID management layer should sit **between business logic and the cryptographic provider**. Never pass a JSON `keyId` straight into a decryption call upon receiving a request.

### 8.1. Encrypting New Data

1. Authenticate the **principal** and authorized tenant/resource.
2. Per policy, look up the **current alias/key family** from the trusted registry for the exact purpose and algorithm.
3. Resolve the alias to a **specific key ID/version** and verify Active state, IAM, cryptoperiod, and key type.
4. Call the KMS/HSM or crypto provider to use the key; if unauthorized, **fail closed**—never silently fall back to another key.
5. Generate an appropriate nonce, encrypt with AEAD, and record the **actual key ID/version used** alongside sufficient decryption metadata.
6. Audit **principal, operation, key reference, tenant, outcome, and timestamp** without logging raw keys or plaintext.

### 8.2. Decrypting Historical Data

1. Authenticate the caller and verify access permissions on **the record** before unwrapping the DEK.
2. Parse the envelope with length/format bounds, treating the **record's key ID/version** as untrusted lookup data.
3. Resolve the key reference within the **permitted namespace/tenant**, validating algorithm/purpose and historical-key usage policy.
4. Invoke the exact key version via KMS/HSM or provider, never substituting the current alias.
5. Reconstruct AAD from metadata and **trusted context**, verifying the AES-GCM authentication tag **before using plaintext**.
6. Return consistent errors, preventing failed key lookups from acting as a cross-tenant key enumeration oracle; emit audit logs.

### 8.3. Key IDs in Externally Received Data

When receiving a signed file or ciphertext package from a partner, **the sender's key ID is only a claim**. The system must check:

- Whether the partner/issuer is authenticated.
- Whether the key ID/version belongs to the **trusted key set of that exact partner/issuer**.
- Whether the algorithm in the package is permitted for that **exact key type/purpose**.
- Whether the public key/certificate falls within the appropriate trust window and meets revocation policy requirements.
- For signatures, **exactly which bytes are signed**, where metadata is protected, and whether replay is prevented.

Never automatically use a **jku/x5u** URL or path supplied in the input package to fetch an arbitrary public key and accept content. A key identifier cannot bootstrap a trust chain from scratch.

## 9. Java 17 Example: Key ID + Version + Tenant + Purpose in AES-GCM

The example below uses the **Java Cryptography Architecture (JCA)** to illustrate **lookup and authorization checks** prior to AES-GCM. In this demo, the registry holds `SecretKey` in the JVM solely so the code runs standalone. In production, the registry typically holds only **key references/handles**, while key material and operations belong inside a KMS/HSM or authorized crypto service.

The example creates **two versions of the same logical key ID**: an older version transitioned to **DECRYPT_ONLY** and a new **ACTIVE** version. It demonstrates:

- New encryption uses only versions in the **ACTIVE** state.
- Decryption of old records still uses the stored version if policy permits.
- A key reference cannot bypass **tenant isolation**.
- **AAD** binds keyId/version, tenant, record ID, and algorithm.
- Tampering with the record ID metadata causes the **AEAD tag** to fail validation.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class KeyIdentifierExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_LENGTH = 12; // 96 bits
    private static final int TAG_BITS = 128;
    private static final String ALGORITHM = "AES-256-GCM";
    private static final String PURPOSE = "DATA_ENCRYPTION";

    enum State {
        ACTIVE, DECRYPT_ONLY, SUSPENDED
    }

    // In this demo: keyId is the logical ID, version identifies the material.
    record KeyRef(String keyId, int version) {
        KeyRef {
            if (keyId == null || keyId.isBlank() || version <= 0) {
                throw new IllegalArgumentException("Invalid key reference");
            }
        }
    }

    record KeyRecord(
            KeyRef ref,
            String tenantId,
            String purpose,
            State state,
            SecretKey material) {}

    // Base64 is encoding, not another security layer.
    record Envelope(
            int formatVersion,
            String algorithm,
            String keyId,
            int keyVersion,
            String tenantId,
            String recordId,
            String nonceBase64,
            String ciphertextWithTagBase64) {}

    // This registry is illustrative only; it has no real IAM.
    static final class Registry {
        private final Map<KeyRef, KeyRecord> records = new HashMap<>();

        void register(KeyRecord record) {
            if (records.putIfAbsent(record.ref(), record) != null) {
                throw new IllegalStateException("Key reference already exists");
            }
        }

        void changeState(KeyRef ref, State next) {
            KeyRecord old = records.get(ref);
            if (old == null) {
                throw new IllegalArgumentException("Unknown key");
            }
            records.put(ref, new KeyRecord(
                    old.ref(), old.tenantId(), old.purpose(),
                    next, old.material()));
        }

        KeyRecord resolve(
                String authenticatedTenant,
                KeyRef ref,
                String requiredPurpose,
                boolean forEncryption) {
            KeyRecord record = records.get(ref);
            if (record == null
                    || !record.tenantId().equals(authenticatedTenant)
                    || !record.purpose().equals(requiredPurpose)) {
                // Do not reveal which tenant/key is missing.
                throw new SecurityException("Key is not available");
            }

            if (forEncryption) {
                if (record.state() != State.ACTIVE) {
                    throw new SecurityException("Key is not active");
                }
            } else if (record.state() != State.ACTIVE
                    && record.state() != State.DECRYPT_ONLY) {
                throw new SecurityException("Key cannot decrypt");
            }
            return record;
        }
    }

    // AAD uses UTF-8 and per-field length prefixes.
    private static void writeField(DataOutputStream out, String value)
            throws Exception {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(encoded.length);
        out.write(encoded);
    }

    private static byte[] aad(
            int formatVersion,
            String algorithm,
            String tenantId,
            String recordId,
            String keyId,
            int keyVersion) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeInt(formatVersion);
            writeField(out, algorithm);
            writeField(out, tenantId);
            writeField(out, recordId);
            writeField(out, keyId);
            out.writeInt(keyVersion);
        }
        return bytes.toByteArray();
    }

    private static KeyRecord newKey(
            String keyId, int version, String tenant) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        return new KeyRecord(
                new KeyRef(keyId, version),
                tenant, PURPOSE, State.ACTIVE, generator.generateKey());
    }

    static Envelope encrypt(
            Registry registry, String authenticatedTenant,
            String recordId, KeyRef ref, byte[] plaintext)
            throws Exception {
        KeyRecord key = registry.resolve(
                authenticatedTenant, ref, PURPOSE, true);

        byte[] nonce = new byte[NONCE_LENGTH];
        RANDOM.nextBytes(nonce);
        Cipher aes = Cipher.getInstance("AES/GCM/NoPadding");
        aes.init(Cipher.ENCRYPT_MODE, key.material(),
                new GCMParameterSpec(TAG_BITS, nonce));
        aes.updateAAD(aad(1, ALGORITHM, authenticatedTenant,
                recordId, ref.keyId(), ref.version()));
        byte[] ciphertextWithTag = aes.doFinal(plaintext);

        return new Envelope(
                1, ALGORITHM, ref.keyId(), ref.version(),
                authenticatedTenant, recordId,
                Base64.getEncoder().encodeToString(nonce),
                Base64.getEncoder().encodeToString(ciphertextWithTag));
    }

    static byte[] decrypt(
            Registry registry, String authenticatedTenant,
            String requestedRecordId, Envelope envelope)
            throws Exception {
        if (envelope.formatVersion() != 1
                || !ALGORITHM.equals(envelope.algorithm())) {
            throw new IllegalArgumentException("Unsupported format");
        }
        if (!authenticatedTenant.equals(envelope.tenantId())
                || !requestedRecordId.equals(envelope.recordId())) {
            throw new SecurityException("Record scope mismatch");
        }

        KeyRef ref = new KeyRef(
                envelope.keyId(), envelope.keyVersion());
        KeyRecord key = registry.resolve(
                authenticatedTenant, ref, PURPOSE, false);

        byte[] nonce = Base64.getDecoder().decode(envelope.nonceBase64());
        byte[] ciphertextWithTag = Base64.getDecoder().decode(
                envelope.ciphertextWithTagBase64());
        if (nonce.length != NONCE_LENGTH
                || ciphertextWithTag.length < TAG_BITS / 8) {
            throw new IllegalArgumentException("Invalid envelope size");
        }

        Cipher aes = Cipher.getInstance("AES/GCM/NoPadding");
        aes.init(Cipher.DECRYPT_MODE, key.material(),
                new GCMParameterSpec(TAG_BITS, nonce));
        aes.updateAAD(aad(envelope.formatVersion(), envelope.algorithm(),
                envelope.tenantId(), envelope.recordId(),
                envelope.keyId(), envelope.keyVersion()));
        return aes.doFinal(ciphertextWithTag); // Authenticate tag
    }

    public static void main(String[] args) throws Exception {
        Registry registry = new Registry();
        String logicalKeyId = "key-" + UUID.randomUUID();
        KeyRecord v1 = newKey(logicalKeyId, 1, "tenant-42");
        registry.register(v1);

        Envelope oldRecord = encrypt(
                registry, "tenant-42", "customer-123", v1.ref(),
                "Old record".getBytes(StandardCharsets.UTF_8));
        registry.changeState(v1.ref(), State.DECRYPT_ONLY);

        KeyRecord v2 = newKey(logicalKeyId, 2, "tenant-42");
        registry.register(v2);
        Envelope newRecord = encrypt(
                registry, "tenant-42", "customer-456", v2.ref(),
                "New record".getBytes(StandardCharsets.UTF_8));

        System.out.println("Old version: " + oldRecord.keyVersion());
        System.out.println("New version: " + newRecord.keyVersion());
        System.out.println("Old plaintext: " + new String(
                decrypt(registry, "tenant-42", "customer-123", oldRecord),
                StandardCharsets.UTF_8));

        try {
            encrypt(registry, "tenant-42", "customer-789", v1.ref(),
                    "not allowed".getBytes(StandardCharsets.UTF_8));
            throw new AssertionError("DECRYPT_ONLY key was used to encrypt");
        } catch (SecurityException expected) {
            System.out.println("Old version cannot encrypt");
        }

        try {
            decrypt(registry, "tenant-OTHER", "customer-123", oldRecord);
            throw new AssertionError("Tenant isolation failed");
        } catch (SecurityException expected) {
            System.out.println("Cross-tenant access denied");
        }

        Envelope tampered = new Envelope(
                oldRecord.formatVersion(), oldRecord.algorithm(),
                oldRecord.keyId(), oldRecord.keyVersion(),
                oldRecord.tenantId(), "customer-999",
                oldRecord.nonceBase64(),
                oldRecord.ciphertextWithTagBase64());
        try {
            decrypt(registry, "tenant-42", "customer-999", tampered);
            throw new AssertionError("Tampered AAD accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Tampered record ID rejected by GCM");
        }

        // Demo prints dummy plaintext for illustration. Production must never log
        // private keys, DEKs, or real customer data.
    }
}
~~~

Save as **KeyIdentifierExample.java** and run with JDK 17+:

~~~bash
javac KeyIdentifierExample.java
java KeyIdentifierExample
~~~

Expected output:

~~~text
Old version: 1
New version: 2
Old plaintext: Old record
Old version cannot encrypt
Cross-tenant access denied
Tampered record ID rejected by GCM
~~~

The logical identifier changes on each run because a new UUID is generated for illustration. **The UUID here is only a key identifier**, not an AES key or bearer token. **KeyGenerator** generates the key material; AES-GCM uses a fresh 96-bit nonce and a 128-bit authentication tag.

### 9.1. Important Limitations of the Example

1. **Key material resides in the JVM** so the code is self-contained. Production should resolve a **KMS/HSM handle** via a trusted registry and use a policy-enforced provider/crypto service.
2. **The registry uses HashMap without concurrency control.** Do not use this logic as a real multi-instance key store; production requires unique constraints, transactions, revisions, and consistency per your threat model.
3. **The `authenticatedTenant` parameter is assumed to be already authenticated.** If simply pulled from an HTTP request, checking tenant in this snippet provides no real isolation.
4. **DECRYPT_ONLY is an illustrative policy.** For Suspended/Compromised keys, decryption may also need to be blocked per procedure; never implicitly grant exceptions.
5. **No KMS IAM, auditing, backups, or crypto-erasure.** These are operational requirements and cannot be replaced by an in-memory Map.
6. **A random 96-bit nonce does not guarantee zero collisions** if a single AES key is used long term. The demo encrypts only a few records; production must bound invocations/rotate keys and manage nonces across all instances sharing a key.
7. **No replay protection:** an intact envelope can still be decrypted multiple times. Message IDs, sequence numbers, or idempotency belong to the business layer.
8. **AAD authenticates metadata but does not grant authorization**; the registry and IAM must verify owner/tenant/purpose before key use.
9. **Never directly pass input key IDs/versions as KMS resources without resolving/validating them.** The demo uses an in-memory registry; production must map to the exact provider-issued key reference.
10. **No crypto-agility negotiation:** it only accepts AES-256-GCM and format v1, adhering to allowlisting; upgrades require dedicated migrations/versioned schemas.

## 10. Key IDs Across the Lifecycle: Create, Rotate, Suspend, Revoke, and Destroy

**A key identifier is a persistent reference across the lifecycle**, not a state. When state or permissions change, the ID typically must remain so the system knows how the key was affected.

### 10.1. Upon Creation and Provisioning

A **GenerateKey/ImportKey** workflow should:

1. **Generate or receive key material** from a CSPRNG, KMS/HSM, or approved import mechanism.
2. Assign a **unique key reference** in the right namespace; new keys must never claim another key material's ID.
3. Record **key type, algorithm, purpose, owner, tenant, provider location, version**, and initial state.
4. Configure IAM/key policies separating **Create/Sign/Decrypt/Rotate/Destroy** permissions.
5. Enable the key for use only after approval/testing; never allow the key-creation flow to grant all usage permissions to itself.
6. Emit an **audit event** recording who created/provisioned it and under what policy, without logging secrets.

When importing keys from legacy systems, never assume `legacyKeyId` has never collided or is globally unique. Use a validated **conversion mapping table** and immutable source references. Do not change key material just to avoid a naming collision without a re-encryption/migration plan.

### 10.2. Upon Rotation

Two common strategies exist:

| Strategy | How the ID Changes | Mandatory Requirement |
|---|---|---|
| **Immutable ID per material** | Create a new key ID; alias/key family shifts to the new ID | Historical packages retain the old key ID; registry mapping stays resolvable |
| **Logical ID and version** | Keep the logical key ID, increment version to point to new material | Historical packages retain both ID and version; old versions are never overwritten |

A sound workflow can **publish the new key version first**, switch new Encrypt/Sign operations to the new version, retain old **Decrypt/Verify** permissions for the permitted window, perform rewrap/re-encrypt where needed, and only then retire/destroy after dependency review.

**Never update only an alias and consider old data rotated.** An alias changes only the selection pointer for new operations; ciphertexts protected under the old key still depend on the old key until actual migration happens.

### 10.3. Upon Suspend/Disable/Revoke

The inventory should retain **key ID/version, state, effective time, reason, incident ID, actor, and policy revision**. Note that:

- **Suspended/Disabled** in a KMS blocks certain APIs depending on the provider; exported copies of a private key/DEK could still be used offline.
- **Certificate revocation** belongs to the PKI trust system; it is not equivalent to destroying a private key or disabling a KMS resource.
- **Revoking tokens/sessions** differs from rotating a signing key; JWTs signed with an old key may still be accepted by verifiers if trust caches have not refreshed.
- **Retired/Decrypt-only** may be used for historical data in some architectures; it requires explicit policy rather than assuming any disabled key can decrypt.

Therefore, **a key identifier must always accompany state and effective policy**, rather than letting the ID alone imply what operations remain allowed.

### 10.4. Upon Destruction and Crypto-Erasure

**Destroying key material** does not mean deleting the key ID from the inventory. A **tombstone** and audit record may still be needed to prove the key once existed, when it was destroyed, and which records were affected.

Conversely, **deleting a key ID from a database** does not destroy the key in an HSM, backup, or cache. Crypto-erasure is meaningful only when all necessary copies/recovery paths of the key material can no longer be used under the threat model.

For keys derived from a **root secret via HKDF**, deleting a derived key's record is insufficient if it can be **re-derived** from the root and context. For encrypted DEKs wrapped by a KEK, accidentally destroying the KEK before checking dependencies can render old data **unrecoverable**.

## 11. Designing the Key Inventory and Audit System

### 11.1. Separating the Control Plane and Data Plane

~~~mermaid
flowchart TD
    A["Security Admin / Key Owner"] --> C["Key Inventory & Policy Control Plane"]
    C --> R[("Registry: ID, version, owner, purpose, state, mapping")]
    C --> U["Approval, lifecycle transitions, audit"]
    W["Authenticated Workload"] --> G["Crypto Gateway / KMS Client"]
    G --> R
    R --> P["Resolve KMS/HSM handle/version"]
    G --> I["IAM + tenant/resource authorization"]
    I --> P
    P --> H["KMS/HSM executes cryptographic operation"]
    H --> O["Authorized result"]
    G --> L[("Usage audit: actor, keyRef, operation, result")]
    U --> L
~~~

The **control plane** manages registration, policy, versions, states, and approvals. The **data plane** handles operations like Encrypt/Decrypt/Sign/Unwrap with the actual keys. A key registry provides lookup metadata for selecting keys, yet **does not replace enforcement at the cryptographic execution point**.

### 11.2. Essential Tables or Indexes

A system may contain the following logical data groups:

| Record Group | Key/Identifier | Role |
|---|---|---|
| **Key family** | familyId + namespace | Groups versions and business aliases |
| **Key version** | provider-scoped keyId/version or immutable materialId | Maps precisely to a key material/handle and state |
| **Alias mapping** | namespace + alias + target reference + revision | Publishes active version and detects drift |
| **Key policy** | policyId + revision + principal/tenant/purpose | Controls allowed operations |
| **Dependency record** | dataSet/artifactId + keyRef | Identifies which data/signatures depend on a key |
| **Lifecycle event** | eventId + keyRef + timestamp + actor | Tamper-resistant change history depending on design |
| **Usage audit** | requestId + keyRef + operation + outcome | Monitoring and investigation |

This is a **logical design**; each group does not strictly have to be a separate physical table. Enforce **unique constraints** and transaction control during create/import/rotate/alias-switch operations. In multi-region or event-driven setups, states/events need ordered revisions and conflict resolution policies.

### 11.3. What to Audit and What to Avoid Logging

Log **timestamp, authenticated principal, tenant, keyId/version, provider/resource scope, operation, policy decision, outcome, request/correlation ID**, reasons for rotate/suspend/delete, and required approval references.

Never log **raw DEKs, KEKs, private keys, seeds, secrets/passwords, or sensitive plaintext**. If a key ID embeds PII or internal structure, apply appropriate access controls and retention to audit logs. Any logged **keyId** should include **namespace/version** to avoid ambiguity across providers or tenants.

### 11.4. Periodic Inventory Reconciliation

A database inventory can **drift** from actual KMS/HSM state if an operator acts directly on the provider, performs an out-of-band import, deletes a key outside plan, or updates an alias without syncing.

A reconciliation job can:

1. Compare **provider resource ID, version, algorithm, state, and owner** against the registry using granted read-only permissions.
2. Detect **orphaned** keys in KMS lacking an inventory owner, or inventory entries referencing deleted resources.
3. Detect **alias drift** and IAM/key policy permissions diverging from approved baselines.
4. Compare key usage/audit logs and dependencies to spot unused keys or out-of-purpose usage.
5. Open remediation tickets for discrepancies, **never auto-deleting/destroying key material merely because application usage is no longer seen**.

Reconciliation must respect provider API/permission limits. Establish separate workflows for partner-managed keys or keys under legal hold.

## 12. Threat Model: Risks Stemming from Key Identifiers

| Mistake | Potential Consequence | Mitigation |
|---|---|---|
| Storing only an encryption key's **alias** | Alias rotation breaks historical ciphertext resolution | Persist the immutable key ID/version actually used |
| **Reusing a key ID** for different material | Wrong key selection, corrupted audits and migrations | Non-reusable IDs/versions, tombstones |
| Lacking a **namespace** | ID collisions across regions, accounts, tenants, or issuers | Qualified references, unique constraints |
| Treating a request's key ID as **Decrypt permission** | Cross-tenant access and confused deputy | IAM, principal/tenant validation, KMS policy |
| Letting callers choose both key ID and algorithm | Algorithm/key confusion, downgrade | Allowlists, key type/purpose checks |
| Trusting JWT **kid** as proof of signer | Forged tokens trick verifiers into using attacker keys | Issuer-scoped trusted JWKS, alg/aud/iss validation |
| Fetching JWKs from untrusted URLs | SSRF, trust-anchor substitution | Endpoint allowlists, never trust header-driven URLs |
| Hashing public keys without verifying the fingerprint | MITM/key substitution remains possible | Pin/verify trust chain from an independent trusted source |
| Omitting **key version** from envelopes | Cannot identify material after rotation | Versioned references and backup/restore |
| Editing only **keyVersion** in metadata | Invalid AAD/tag or wrong wrapped DEK | Proper rewrap/re-encrypt migration and content binding |
| **Key ID containing PII** exposed in URLs/JWTs/logs | Metadata leakage / data correlation | Opaque IDs, restricted public metadata and audit access |
| Alias/registry drift vs. KMS | Selecting wrong resource or state | Reconciliation, owner, revisions, and monitoring |
| Deleting the inventory record instead of key material | Key remains active or usable | KMS/HSM destruction workflow, copy checks |
| Destroying a provider key without checking dependencies | Historical ciphertexts undecryptable, signatures hard to verify | Dependency inventory, migration, and restore tests |
| Granting a **service role Decrypt on all keys** | Another tenant's key ID becomes an access bypass | Least privilege, tenant isolation, encryption context |
| Auditing only alias without version | Unknown which key was actually used during an incident | Log resolved key ID/version, actor, operation, and outcome |

## 13. Case Study: Rotating Data Keys in a Multi-Tenant System

A platform stores customer profiles in a database using **AES-GCM** with **per-record DEKs**, where DEKs are **wrapped by tenant KEKs** in a KMS. The invoice signing service uses private keys in an HSM; public keys are published via JWKS or an equivalent trust store.

### 13.1. Initial Problem

The team stored only `keyName=customer-current` in ciphertext metadata. When repointing the alias to a new KEK, several old records failed decryption. Meanwhile, the signing API used `kid=signing` across multiple environments; the Gateway risked using the wrong public key if its cache was not scoped by issuer/environment.

### 13.2. Remediation Design

1. **Immutable inventory IDs:** every provider key material has a non-reusable reference; logical `tenant-42/customer-key` is managed as a key family/alias.
2. **Version recorded at Encrypt time:** the envelope stores the actual **wrappingKeyId/version** used, not just the current alias. Key ID/version are appropriately bound to metadata/AAD.
3. **Cross-tenant permission:** tenant is derived from caller identity, the service verifies record ownership, provider policy grants only exact key scope; client-sent key IDs are never trusted as authorization.
4. **Rotation:** create a new KEK, verify permissions, shift new **Wrap** operations to the new version; old data still resolves v3 or is rewrapped via an approved process.
5. **AAD:** if wrapping version is inside payload AAD, migration must handle tag re-authentication rather than merely patching metadata.
6. **Signature trust:** issuer A and issuer B maintain separate registries/JWKS; **kid** resolves only within an authenticated issuer/trust domain.
7. **Audit:** track full key refs, principal, tenant, Encrypt/Decrypt/Sign/Unwrap results, and alias switch events.
8. **Retirement:** before destroying an old KEK, scan dependencies, confirm wrapped DEKs are migrated or recoverable, and test sample record restores.

### 13.3. Expected Outcome and Limits

The system distinguishes **current keys for new operations** from **historical keys needed to read or verify**, reducing alias-drift outages and cross-tenant lookup risks. Still, accurate key identifiers **cannot fix** a compromised DEK, reused AES-GCM nonces, hijacked private keys, or overly broad IAM. Cryptographic controls and lifecycle governance must operate together.

## 14. Key Identifier and Key Inventory Design Checklist

1. **Identity semantics:** Does the key ID denote immutable material or a logical family? Are version semantics and scope exact?
2. **Namespace:** Is uniqueness defined per provider/account/region/tenant/environment; are qualified references needed?
3. **No reuse:** Are unique constraints, tombstones, and non-reassignment policies enforced?
4. **Alias:** Are aliases used solely for selecting the active new key? Do historical packages store the resolved key ID/version?
5. **Inventory metadata:** Are owner, tenant, purpose, algorithm, key type, state, provider location, policy, and dependencies complete?
6. **IAM:** Who can resolve and use keys? Are principal/tenant/resource and KMS key policy checked at enforcement points?
7. **Trust:** Are public keys/JWKS/certificates retrieved from authenticated sources? Is `kid` scoped by issuer and algorithm?
8. **Envelope:** Are keyRef, format, nonce, tag, wrapped DEK, and AAD sufficient for historical decryption and metadata-tamper detection?
9. **Rotation:** Do key ID/version/alias updates include rewrap/re-encrypt plans, historical data recovery, and audits?
10. **Lifecycle:** How do suspend, retire, revoke, and destroy affect key usage, and is dependency review enforced?
11. **Reconciliation:** Is the inventory reconciled against live KMS/HSM, aliases, and effective permissions?
12. **Audit:** Are key ID/version, namespace, actor, operation, and outcome logged without exposing secrets?
13. **Failure handling:** Do missing keys, unauthorized versions, KMS timeouts, or bad GCM tags fail closed?
14. **Tests:** Do tests cover cross-tenant access, key version mismatch, stale aliases, wrong purpose, retry/rotation, and legacy restore?
15. **Incident response:** Upon compromise, can you rapidly identify dependent data/tenants/services and execute revoke/rotate?

### Self-Check Questions

**Q1.** Is a key ID an AES key or private key?

**Answer:** **No.** A key ID is an identifier/metadata used for lookup. Key material consists of the actual secret or public key bytes used by cryptographic operations.

**Q2.** Should someone who knows another tenant's key ID be allowed to call KMS Decrypt?

**Answer:** **No.** Principal, tenant, resource, purpose, and IAM/key policy must all be checked. An ID is not a bearer credential.

**Q3.** Why shouldn't ciphertexts store only the `current-key` alias?

**Answer:** An alias can change targets upon rotation. Historical decryption requires knowing the exact key ID/version that protected the data at encryption time.

**Q4.** Does having the same `kid=sign-v2` in two issuers' JWKS guarantee it is the same key?

**Answer:** **No.** `kid` usually only selects a key within one issuer/trust domain. Verifiers must bind issuer, algorithm, and trusted JWKS source.

**Q5.** Does computing a public key's SHA-256 fingerprint prove it belongs to Partner B?

**Answer:** **No.** A fingerprint matches a public key, but the trusted value must come through an authenticated channel or verified evidence.

**Q6.** When rewrapping a DEK under KEK-v4, if KEK-v3 is inside ciphertext AAD, can you just change `keyVersion` to v4?

**Answer:** **No.** Modifying AAD invalidates the AES-GCM tag. You must design the metadata boundary and migration properly, with controlled re-authentication or re-encryption.

**Q7.** Does deleting a key ID from the inventory prove the key material in the HSM was destroyed?

**Answer:** **No.** Metadata deletion differs from key destruction; you must verify the provider, backups, replicas, and recovery paths.

**Q8.** After rotation, must you immediately destroy the old private signing key and remove the old public key from JWKS?

**Answer:** **Not by default.** The old private key should stop signing per policy, while the old public key may remain needed to verify unexpired tokens/documents unless an incident requires revocation.

**Q9.** If a KMS returns a unique key resource ID, can you drop all purpose/owner/tenant/state metadata?

**Answer:** **No.** The ID only locates the resource. Lifecycle management, access control, auditing, and purpose enforcement still require metadata and policy.

**Q10.** If a DEK is compromised, is repointing the alias to a new KEK and rewrapping the DEK enough to protect the data?

**Answer:** **No.** An attacker holding the DEK can still decrypt associated data. You must evaluate replacing the DEK, re-encrypting, and assessing impacted ciphertexts.

**Core Takeaway:** **A key identifier is a trustworthy address for locating the right key, not the key itself or authorization to use it.** A secure key inventory requires **unambiguous identifiers, namespaces/versions, non-reuse, controlled provider mappings, IAM, key purpose, state, auditing, and dependency inventory**. Combined with KMS/HSM, digital signatures, and envelope encryption, always persist the **actual key reference used** so you can rotate, recover, and destroy keys without losing data or breaking tenant boundaries.
