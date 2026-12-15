# DEK Encryption: Encrypting and Protecting the Data Encryption Key in Envelope Encryption

A payment service stores millions of documents, invoices, and customer records. Each document's contents are encrypted using AES-GCM with a dedicated **Data Encryption Key (DEK)**. If the application stores the plaintext DEK alongside the ciphertext, anyone reading the database can decrypt all corresponding data, even if AES-GCM is used properly. The standard solution is to **encrypt/wrap the DEK with an independently managed Key Encryption Key (KEK)** and store only the **wrapped/encrypted DEK** beside the ciphertext.

**DEK encryption** in the **Envelope encryption** chapter is the step of **protecting the DEK itself** before storage or distribution, typically using a KEK, KMS/HSM, or recipient public key. Two operations must be distinguished:

- **Data encryption:** using a **DEK** to encrypt business data into ciphertext.
- **DEK encryption / key wrapping:** using a **KEK** or approved key-wrapping mechanism to protect the DEK, producing an **encrypted DEK (EDK)** or **wrapped DEK**.

These two protection layers have **different key material, access permissions, nonces/IVs, metadata, algorithms, and lifecycles**. Changing the KEK does not automatically change the DEK. Encrypting the DEK does not protect data if the application lets any caller arbitrarily Unwrap, or if plaintext DEKs are written into uncontrolled logs/caches.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic bridges symmetric and asymmetric cryptography, KMS/HSM, access control, auditing, and the key lifecycle from **generation, provisioning, storage, usage, and rotation to revocation and destruction**. The goal is designing an envelope that remains decryptable for years while limiting risk when any single key layer or service is compromised.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Clearly distinguish **DEK, KEK, plaintext DEK, encrypted DEK, key identifier, and key version**; explain why the DEK must be protected separately from ciphertext.
2. Describe the flow **Encrypt payload → Protect DEK → Store envelope → Unprotect DEK → Decrypt payload**, including KMS/HSM and IAM.
3. Choose an appropriate DEK protection mechanism: **KMS GenerateDataKey/Encrypt, AES-KW/AES-KWP, AES-GCM with AAD, RSA-OAEP, or KEM/DEM**.
4. Design an envelope with **algorithm ID, format version, key ID/version, nonce/IV, ciphertext/tag, wrapped DEK, and authenticated metadata**.
5. Analyze **nonce uniqueness, AAD, key confusion, tenant isolation, key rotation, rewrap, and re-encrypt**.
6. Understand a Java 17 example featuring **AES-GCM for the payload and a separate AES-GCM layer for the DEK**, including tamper checks and rewrapping.
7. Establish **least privilege, key caching/TTL, auditing, backup/restore, and response procedures for KEK or DEK compromise**.

## 2. Where Does DEK Encryption Sit in Envelope Encryption?

### 2.1. Two Key Layers, Two Trust Boundaries

~~~mermaid
flowchart LR
    P["Record plaintext"] -->|"AES-GCM with DEK"| C["Payload ciphertext + tag"]
    D["Random DEK"] -->|"AES-GCM / AES-KW / KMS wrap using KEK"| E["Encrypted DEK / Wrapped DEK"]
    K["KEK in KMS/HSM"] --> E
    C --> S[("Envelope in database")]
    E --> S
    M["Nonce, AAD schema, key ID/version"] --> S
    K -. "Normally not stored in plaintext in DB" .-> S
~~~

A simple flow:

~~~text
DEK <- CSPRNG / KMS GenerateDataKey        (32 bytes if AES-256 is chosen)

payloadCiphertext = AEAD_Encrypt(
    key = DEK,
    nonce = payloadNonce,
    plaintext = businessData,
    aad = contentAAD
)

encryptedDek = ProtectKey(
    wrappingKey = KEK,
    plaintextKey = DEK,
    algorithm = approvedKeyWrapAlgorithm,
    context = authorizedKeyContext
)

Database stores:
    payloadCiphertext + authenticationTag
    payloadNonce
    encryptedDek + wrap metadata (nonce/tag if needed)
    content algorithm, wrapping algorithm
    key ID/version, tenant/record/format metadata

Database does NOT store plaintext DEK or KEK.
~~~

**The KEK does not have to be an AES key:** an RSA public encryption key can protect a DEK via RSA-OAEP; a KEM/DEM protocol can encapsulate symmetric key material. However, for internal KMS models, a **symmetric KEK** managed by KMS/HSM is very common.

### 2.2. Distinguishing Objects

| Object | Purpose | Can Store Beside Ciphertext? | Required Protection |
|---|---|---|---|
| **Plaintext DEK** | AES-GCM Encrypt/Decrypt payload | **Should not** be persisted | Secret memory lifecycle, usage permissions, no logging |
| **EDK / wrapped DEK** | Protected form of the DEK | **Yes**, by design | Integrity/context, KEK access control, metadata |
| **KEK** | Encrypt/Wrap or Decrypt/Unwrap DEKs | **No** in plaintext inside that database | KMS/HSM, key policy, IAM, controlled backups |
| **Payload ciphertext/tag** | Encrypted and authenticated data | **Yes** | Authenticated decryption, access control, retention |
| **Nonce/IV** | Parameter used with AEAD/wrapping algorithm | **Yes**, usually non-secret | Proper size and non-reuse with same key when required |
| **AAD / encryption context** | Binds tenant/record/purpose/format | **Can be** stored/reconstructed | Consistent encoding, compare against trusted source, does not replace IAM |
| **Key ID/version** | Selects the exact KEK that protected the DEK | **Yes** | Registry integrity, namespace, do not confuse with dynamic alias |
| **Key alias** | Selects current key for new operations | Can be recorded as auxiliary info | Does not replace immutable key references on historical ciphertexts |

**An EDK is not a "new DEK."** It is a protected representation of the **same key material**, typically decrypted before opening the payload. In some APIs/providers, the wrapped key is an opaque blob with an internal format; the application should not manually parse its bytes.

### 2.3. When Do You Need DEK per Record, File, or Batch?

**There is no one-size-fits-all DEK scope.**

| Strategy | Advantages | Risks / Costs |
|---|---|---|
| **One DEK per record** | Strong incident isolation; supports per-record cryptographic erasure if all copies handled | Many EDKs, KMS requests, and metadata |
| **One DEK per object/file** | Natural for object storage, clean envelope organization | For huge files, must manage chunks/nonces and sizes |
| **One DEK per batch/segment** | Reduces overhead at high volume | Single DEK compromise hits multiple records; batch-wide nonce/state required |
| **One long-lived DEK across tenants** | Fewer keys | **Avoid** when tenant isolation and small blast radius are needed |

Choose scope based on **data classification, risk level, access frequency, KMS API limits, AES-GCM encryption counts, rotation capability, and erasure requirements**. Never share one DEK across all tenants merely to save wrap calls.

## 3. Mandatory Security Properties When Encrypting DEKs

**Wrapping a DEK does not mean "running any cipher over 32 bytes."** A secure key-wrap mechanism must protect confidentiality, support integrity checks by design, prevent key misuse, and authenticate context.

### 3.1. Confidentiality and Integrity

- **Confidentiality:** someone reading only the EDK cannot deduce the DEK without the KEK and valid permissions.
- **Integrity:** if the EDK, nonce, algorithm, or authenticated context is altered, Unwrap must detect it and never return wrong key material that puts data into an undefined state.
- **Binding:** an attacker cannot take tenant A's EDK, attach it to tenant B's record, and have the system accept it as valid.
- **Purpose separation:** a KEK meant for wrapping cannot be misused by the application as a payload DEK, HMAC key, or signing key.
- **Recoverability:** the right key version and metadata are retained long enough to open historical ciphertexts per retention.

**AES-GCM** provides an authentication tag; **AES-KW/AES-KWP** are standardized key-wrapping mechanisms with built-in integrity checks. **DIY AES-ECB, XOR with KEK, or unauthenticated AES-CBC** are not appropriate DEK-wrapping choices for new systems.

### 3.2. Nonce/IV Is Per-Layer and Per-Key

If both payload and DEK are encrypted with AES-GCM:

~~~text
payloadNonce: used with DEK, unique per payload encryption
wrapNonce:    used with KEK, unique per DEK wrapping operation

(DEK, payloadNonce) must never repeat when Encrypting payload.
(KEK, wrapNonce)    must never repeat when Encrypting DEK.
~~~

A 96-bit nonce is typical for AES-GCM, yet **random nonces from a CSPRNG give only low collision probability, not absolute zero**. A KEK wrapping billions of DEKs across replicas needs an appropriate **nonce strategy and invocation limit**. Never use a fixed wrap nonce, nor a counter that resets on restore without global coordination.

**AES-KW/AES-KWP do not use the same random nonce mechanism as AES-GCM.** Never manually "prepend a GCM IV" to an AESWrap API or assume every algorithm shares identical metadata.

### 3.3. Metadata Authenticity

**tenantId, recordId, DEK reference, KEK ID/version, wrapAlgorithm, contentAlgorithm, and formatVersion** dictate how keys are resolved and data is decrypted. They need a **standardized schema and integrity binding** at the appropriate cryptographic layer.

**AAD is not encrypted, yet it is authenticated** by AEAD. If an application puts **tenantId from a request body** into AAD without checking it against the authenticated principal's tenant, AAD can pass while **authorization fails**.

In systems supporting **DEK rewrap without payload re-encryption**, separate:

- **Content AAD:** only information that stays constant if the payload ciphertext stays unchanged, e.g., tenant, record ID, content algorithm, DEK ID, and content format version.
- **Wrapping AAD/context:** information serving the DEK wrapping layer, e.g., KEK ID/version, tenant, record ID, and the identifier/digest of the linked ciphertext.

**Putting KEK version into content AAD makes rewrapping harder:** switching from KEK-v3 to v4 changes the payload AAD, causing the old AES-GCM tag to fail verification under the new AAD. This is not an AES-GCM flaw, but a metadata boundary design mistake.

## 4. Common Ways to Protect DEKs

### 4.1. KMS-Managed Key Encryption

A KMS may support:

1. **GenerateDataKey:** generates a random DEK and returns a plaintext DEK plus a ciphertext blob of the DEK under the specified KEK, per provider policy.
2. **Encrypt/Decrypt:** encrypts/decrypts small key material or data if the API supports the corresponding size, algorithm, and key type.
3. **WrapKey/UnwrapKey:** wraps key material directly via provider mechanisms, returning a handle or wrapped material.
4. **ReEncrypt/Rewrap:** migrates a protected blob from an old KEK to a new KEK when supported by the provider, with specific semantics and encryption contexts.

Names and capabilities **vary across AWS KMS, Google Cloud KMS, Azure Key Vault, HSMs, and self-managed solutions**. Some allow plaintext DEK output; others confine operations inside an HSM/crypto service. **Never assume all support one common API or that key version can be parsed predictably from output.**

~~~mermaid
sequenceDiagram
    participant App as Application
    participant KMS as KMS/HSM (holds KEK)
    participant Store as Database/Object Store
    App->>KMS: GenerateDataKey or Wrap(DEK) per principal, keyRef, context
    KMS-->>App: Plaintext DEK (if API returns) + encrypted DEK
    App->>App: AES-GCM Encrypt payload with DEK
    App->>Store: Persist ciphertext, nonce, tag, EDK, and metadata
    Note over App: Best-effort cleanup of plaintext DEK after use
    App->>Store: Read envelope on authorized request
    Store-->>App: Payload, EDK, keyRef/version/context
    App->>App: Check access permissions for record, tenant, format
    App->>KMS: Decrypt/Unwrap EDK within permitted scope
    KMS-->>App: Plaintext DEK per policy
    App->>App: AES-GCM Verify tag then return authorized plaintext
~~~

**The KMS may keep the KEK non-exportable, but it does not automatically wipe plaintext DEKs already returned to the JVM.** Caches, heap dumps, logs, unprivileged process access, and session credentials require separate policies.

### 4.2. AES Key Wrap (AES-KW) and AES Key Wrap with Padding (AES-KWP)

**AES-KW** and **AES-KWP** are standardized mechanisms for wrapping key material. They solve key wrapping with dedicated structure and integrity checks rather than forcing applications to design custom IVs/AAD.

| Mechanism | Suitable For | Must Know |
|---|---|---|
| **AES-KW (RFC 3394)** | Material matching 64-bit block multiples and algorithm requirements | Strict plaintext length constraints; standard integrity checks |
| **AES-KWP (RFC 5649)** | Material not fitting standard AES-KW lengths | Uses padding, handles lengths per its own format |
| **AES-GCM with DEK as plaintext** | AEAD supporting arbitrary AAD when nonce management is in place | Requires unique nonce per KEK, tag verification, and context binding |

With KMS/HSM, select the **algorithm/key-wrap mode approved by the provider**. Never assume JCA names **AESWrap**, **AESWrapPad**, or **AES/GCM/NoPadding** work identically everywhere; never swap modes for compatibility while skipping security review.

### 4.3. AES-GCM to Encrypt DEKs

If using AES-GCM for the KEK layer:

~~~text
encryptedDekAndTag = AES-GCM-Encrypt(
    KEK,
    wrapNonce,             -- unique per KEK
    plaintextDEK,          -- bytes of DEK
    wrapAAD               -- bound tenant, purpose, metadata
)

DEK = AES-GCM-Decrypt(
    KEK,
    wrapNonce,
    encryptedDekAndTag,
    exact wrapAAD
)
~~~

The DEK is returned **only after the tag is verified**. There is no "decrypt bytes first and keep temporary key if tag fails" step in a safely designed API. Logically, the caller must never use output when authentication fails.

### 4.4. RSA-OAEP or KEM/DEM for Multiple Recipients

When a recipient has a **public encryption key** and the sender lacks access to a shared symmetric KEK, the DEK can be **wrapped with RSA-OAEP** or a standardized KEM/DEM mechanism (such as an HPKE profile). Notes:

- **RSA-OAEP** limits plaintext length based on modulus and hash; suitable for small DEKs, not large files.
- Use **OAEP with explicitly protocol-specified hash/MGF1**, avoiding textbook RSA or PKCS#1 v1.5 encryption in new designs unless required.
- **KEM** yields a shared secret and typically requires **KDF + AEAD**; never equate a public-key ciphertext with an AES-wrapped DEK.
- **Recipients may have multiple private key versions:** store recipient key identifier, algorithm suite, and metadata needed to open historical data.
- **Public key trust** must originate from PKI/trust store/pinning or an authenticated mechanism; an arbitrary public key provided by an attacker does not guarantee recipient identity.

A multi-recipient envelope can include multiple **recipient-wrapped DEKs** protecting the **same DEK** for one payload, though that widens the set of principals able to decrypt. Each recipient entry needs key ID/version/trust scope and policy—never copy plaintext DEKs into metadata.

## 5. Designing the Envelope: Enough to Resolve the Right Key Years Later

### 5.1. An Illustrative Schema

~~~json
{
  "envelopeVersion": 1,
  "tenantId": "tenant-42",
  "recordId": "invoice-2026-001",
  "dekId": "dek-e1f0",
  "contentAlgorithm": "AES-256-GCM",
  "contentNonce": "<BASE64_12_BYTES>",
  "contentCiphertextWithTag": "<BASE64_PAYLOAD_AND_TAG>",
  "keyProtection": {
    "wrappingAlgorithm": "AES-256-GCM",
    "kekProvider": "approved-kms",
    "kekKeyId": "tenant-42-kek",
    "kekVersion": "v3",
    "wrapNonce": "<BASE64_12_BYTES>",
    "encryptedDekWithTag": "<BASE64_WRAPPED_KEY_AND_TAG>"
  }
}
~~~

This is an **academic schema**, not a specific provider's format. In production, a **KMS ciphertext blob** may be an opaque structure where the application does not extract `wrapNonce`/tag; keep the blob intact per provider API. Angle-bracket strings are **placeholders**, not real data. **Base64 is merely encoding**, never turning a plaintext DEK into secure data.

### 5.2. What Must the Schema Make Explicit?

| Field | Reason | Risk When Missing or Wrong |
|---|---|---|
| **envelopeVersion** | Distinguishes schema/encoding over time | Mis-parsing data and AAD |
| **tenantId/recordId** | Data scope, permission binding, and AAD | Cross-tenant swap/confused deputy |
| **dekId** | Identifies logical/material DEK and scope | Unknown which DEK links to payload |
| **contentAlgorithm** | Selects the right AEAD/format | Algorithm confusion and downgrade |
| **contentNonce** | Required by AES-GCM to open payload | Cannot decrypt or nonce reuse on encrypt |
| **contentCiphertextWithTag** | Protected payload and authentication tag | Cannot verify integrity |
| **wrappingAlgorithm** | Selects right key protection mode | Mis-parsing EDK; unauthenticated unwrap |
| **kekKeyId + version** | Locates exact KEK without relying on current alias | Failure on rotation or pointing to wrong material |
| **wrapped blob + wrap parameters** | Data needed to recover plaintext DEK | No recovery path for DEK |
| **binding/context version** | Reconstructs AAD and links content/wrap | Undetected metadata tampering |

**Key ID/version is metadata, not an access permission.** Reading every field in the envelope does not grant the caller permission to call KMS Decrypt. Verify authenticated principal, tenant, owner, purpose, key state, and IAM/key policy.

### 5.3. Canonical Encoding and AAD

Never construct AAD by concatenating strings without boundaries:

~~~text
WRONG:
  aad = tenantId + recordId
  ("ab", "c") and ("a", "bc") produce the exact same string.

BETTER:
  AAD = version || length(tenantId) || tenantId
                || length(recordId) || recordId
                || length(contentAlgorithm) || contentAlgorithm
                || length(dekId) || dekId
~~~

Use a **deterministic, versioned, unambiguous encoding**, such as length-prefixed UTF-8, a canonical binary schema, or an agreed-upon canonical serialization. Never rely on natural JSON field order or serializer whitespace/key ordering if both sides must reconstruct AAD bytes from JSON.

### 5.4. Binding the Encrypted DEK to the Payload

If EDK and ciphertext are stored as two independent blobs, an attacker with storage write access could **swap EDKs across records**. With AEAD payloads, swapping usually leads to an authentication failure, yet risks of **wrong key selection, DoS, audit confusion, or misuse before verification** remain.

One option is having **wrapping AAD** include **tenant, record ID, DEK ID, content algorithm, and the digest of content nonce + ciphertext/tag**. When rewrapping under a new KEK, content ciphertext does not change, so the digest stays constant; wrap AAD can incorporate the new **kekKeyId/version**. If the payload is altered or the EDK is swapped, authentication verification at one of the two layers will fail.

**A digest alone does not provide authentication:** here it becomes an input to **AAD protected by the wrapping AEAD's authentication tag**. When using AES-KW/KWP or KMS providers with different context models, pick an **equivalent protocol-compliant binding mechanism**—never assume AES-KW supports arbitrary AAD.

## 6. Encrypt, Decrypt, and Rewrap: Three Distinct Operations

### 6.1. Creating a New Envelope

A tightly designed new-record encryption flow:

1. **Authenticate principal** and verify **Write/Encrypt** permission for the tenant and record. Never accept tenant from a request body as proof of authorization.
2. **Select KEK** per policy and tenant key family; resolve the **exact key ID/version** of an Active KEK with matching algorithm/purpose/region.
3. **Generate fresh DEK** via CSPRNG/JCA KeyGenerator or KMS GenerateDataKey; never derive DEKs from timestamps, low-entropy passwords, or key IDs.
4. **Generate fresh content nonce** matching the AEAD's strategy and size; attach unambiguously encoded content AAD.
5. **Encrypt payload with DEK**; check for all errors before persisting.
6. **Protect DEK with KEK** via approved KMS/HSM/key wrapping; if using local AES-GCM, generate a fresh wrap nonce and separate wrap AAD.
7. **Persist envelope atomically** using appropriate transactions/atomicity: payload ciphertext/tag, EDK, nonces, key references, algorithms, and format.
8. **Clear raw DEK buffers best-effort** and minimize key object lifetime; audit operation and key reference without logging DEK or plaintext.

A KMS GenerateDataKey call can produce the plaintext DEK and encrypted blob **before the application encrypts the payload**. That remains logically equivalent if metadata binding and error handling are done properly. Do not force every KMS to let the caller "encrypt payload first and wrap DEK later."

### 6.2. Reading an Envelope and Decrypting

~~~mermaid
sequenceDiagram
    participant Client as Authenticated caller
    participant App as Application
    participant DB as Encrypted record storage
    participant Registry as Key registry / policy
    participant KMS as KMS/HSM
    Client->>App: Read recordId in authorized tenant
    App->>App: AuthN + resource/tenant authorization
    App->>DB: Load envelope
    DB-->>App: Content ciphertext, EDK, metadata
    App->>App: Parse format/lengths, verify tenant/record
    App->>Registry: Resolve immutable KEK keyId/version, purpose/state
    Registry-->>App: Approved provider key reference
    App->>KMS: Unwrap EDK, exact context, IAM approved
    KMS-->>App: Plaintext DEK or operation result
    App->>App: AES-GCM Verify tag with content AAD
    alt Valid
        App-->>Client: Authorized plaintext
    else Integrity/authorization error
        App-->>Client: Denied/invalid (no plaintext returned)
    end
    App->>App: Best-effort DEK cleanup + safe audit
~~~

Notice the layers:

- **Envelopes from the database may be tampered with.** Prior to calling KMS, validate schema/sizes/keyRef/tenant against trusted sources and bound provider resources.
- **KMS permissions are checked before content tag verification.** Therefore, never treat the GCM tag as the sole gate deciding which KEK can be selected.
- If **Unwrap fails**, do not loop through every KEK trying to find a match; that behavior creates **key enumeration, an unwrap oracle**, and higher costs. Migration/fallback paths may apply only when **explicitly versioned**.
- If the content authentication tag fails, **never use partial plaintext**; fail cleanly and audit metadata without overly logging sensitive ciphertext/keys/plaintext.
- If the KMS provider returns an **opaque key handle** instead of a plaintext DEK, follow that API; never force raw material export just to reuse local-style code.

### 6.3. Rewrap: Changing the KEK Without Changing the DEK

Rewrap **replaces the DEK protection layer** without necessarily altering the payload:

~~~text
Initially:
    Content = AES-GCM(DEK-7, payload, nonce-1, contentAAD)
    EDK-v3  = Wrap(KEK-v3, DEK-7, wrapContext-v3)

After rotating KEK:
    DEK-7   = Unwrap(KEK-v3, EDK-v3, wrapContext-v3)
    EDK-v4  = Wrap(KEK-v4, DEK-7, wrapContext-v4)

    Content stays unchanged if contentAAD and data do not change.
    KEK reference, EDK, and wrap metadata must update consistently.
~~~

If the provider supports **server-side re-encryption/rewrap**, evaluate it to avoid sending plaintext DEKs through the application. Rewrap does not imply an equivalent **ReEncrypt** API exists on every provider, and some APIs handle only that provider's own key ciphertext blobs.

A production workflow should:

1. Check **owner, tenant, purpose, and key state** of both old and new KEKs.
2. Open the old EDK using the exact stored key/version/context.
3. Re-wrap the same DEK under the new KEK, using a **fresh wrap nonce** if required by the algorithm.
4. Atomically write the revised envelope with **new EDK + new key ID/version + new wrap metadata**, keeping the content layer intact per design.
5. Read/verify a sample post-migration under valid authorization.
6. Count EDKs still depending on the old KEK; **never destroy the old key while records or backups still need it**.

**If content AAD already bound KEK-v3, simply changing metadata to KEK-v4 breaks the content tag.** With such a schema, migration may force updating content authentication (and sometimes re-encrypting) or executing a controlled format upgrade. Never disable AAD just to make data "openable."

### 6.4. Re-Encrypt: When Replacing the DEK

Replacing the DEK requires processing the payload:

~~~text
DEK-old = Unwrap(KEK-old, EDK-old)
plaintext = AEAD-Decrypt(DEK-old, oldNonce, oldCiphertext, oldAAD)
DEK-new = CSPRNG
newContent = AEAD-Encrypt(DEK-new, newNonce, plaintext, newAAD)
newEDK = Wrap(KEK-current, DEK-new, newWrapContext)
Persist new envelope atomically, audit, and clean up plaintext/DEK.
~~~

**Rewrapping DEK-old alone is not DEK rotation.** When **DEK-old is exposed**, an adversary can still decrypt ciphertexts under DEK-old regardless of the new KEK. Re-encryption reduces newly stored data's reliance on the old DEK, **but cannot revoke ciphertexts/plaintexts the adversary copied earlier**.

### 6.5. Concurrency and Atomicity

In a database with concurrent writes, migration can encounter a **race**:

~~~text
T1: Worker A reads envelope revision 7 to rewrap KEK-v3 -> v4.
T2: Worker B edits payload and writes envelope revision 8.
T3: Worker A writes EDK v4 based on revision 7.

Without concurrency control:
    The EDK may no longer match the stored payload.
~~~

Apply **optimistic locking/compare-and-swap on envelope revision**, or an appropriate transaction. Rewrap workflows must protect the **ciphertext blob and linked metadata**, not merely update the EDK column in isolation. Retries must generate a **fresh wrap nonce if re-running AES-GCM encryption under the same KEK** and track idempotency; avoid replaying an operation onto another record.

## 7. Key Hierarchy, Owners, and Access Control

### 7.1. Multi-Tenant KEK Hierarchy

~~~mermaid
flowchart TD
    R["Root key / HSM security boundary"] --> A["Tenant-A KEK / key family"]
    R --> B["Tenant-B KEK / key family"]
    A --> A1["EDK record A-1"]
    A --> A2["EDK record A-2"]
    B --> B1["EDK record B-1"]
    B --> B2["EDK record B-2"]
    A1 --> AC1["Ciphertext A-1, DEK-A1"]
    A2 --> AC2["Ciphertext A-2, DEK-A2"]
    B1 --> BC1["Ciphertext B-1, DEK-B1"]
    B2 --> BC2["Ciphertext B-2, DEK-B2"]
~~~

This diagram depicts **logical protection relationships**. Depending on the provider, the root key is not necessarily a direct KEK that the application may call; the key hierarchy can sit entirely inside KMS/HSM. Never infer from the diagram that root material can be exported or tenant KEKs arbitrarily derived.

**Tenant separation** can use dedicated keys, IAM scopes, and encryption context, or a combination. Per-tenant KEKs bound blast radius and give separate lifecycles, yet **user permissions on the record must still be checked**, as a workload with broad Decrypt access can become a confused deputy.

### 7.2. Sample Permission Policy

| Principal | Required Permissions | Should Not Have by Default |
|---|---|---|
| **Key administrator** | Create/Rotate/Disable/Review policy per approval | Decrypt/Unwrap any EDK or Export raw KEK |
| **Customer Data Service** | GenerateDataKey/Unwrap for authorized tenant, record, purpose | ManageKeyPolicy, Destroy, access to all tenants |
| **Billing Service** | Sign with designated private signing key | Unwrap customer DEKs or use signing key as KEK |
| **Key migration worker** | Unwrap old KEK + Wrap new KEK for approved records/migration job | Arbitrary reading of business plaintext, Export any root key |
| **Backup/DR operator** | Backup/restore per approved security domain and scope | Uncontrolled raw key export or approval bypass |
| **Independent auditor** | Read metadata, IAM changes, key versions, and events | Raw secrets, Sign/Decrypt merely for viewing audits |

A **migration worker** may need relatively sensitive permissions. Scope permissions with **approvals, TTL, key ID/version allowlists, tenant scope, request context, monitored execution**, and independent audits. If the provider supports rewrap **without returning raw DEKs** to the worker, exposure drops.

### 7.3. Encryption Context Does Not Replace Permissions

Some KMSs accept **encryption context** as a set of fields outside the ciphertext. If context is used as AAD or a key policy condition:

- Source tenant/record from **authenticated business context**, never trusting arbitrary caller-supplied fields.
- Ensure key usage policies constrain **allowed contexts** if supported by the provider.
- Store enough context or a versioned way to reconstruct it so historical decryption is never lost.
- Avoid overly sensitive data in context logs, as many providers write encryption context into audit logs.
- Never treat a hard-to-guess key ID as authorization; it may appear openly in envelopes.

**AES-GCM AAD binds ciphertext to context, but does not prove the caller may ask KMS to open the DEK.** Both layers must be checked separately.

### 7.4. Key ID, Alias, and Version

Distinguish:

- **Logical key family:** `tenant-42/customer-data` may span multiple KEK versions.
- **Key ID/version:** reference to the actual key material/slot used by the provider to Unwrap.
- **`current` alias:** convenient for new encryption; target changes upon rotation.
- **EDK on historical records:** must store the **resolved key reference** actually used, not just a mutable alias.

When the KMS does not expose key versions the way the application expects, use the **provider-defined immutable key reference** and a managed inventory mapping. Never invent imaginary versions to pass to an API.

## 8. Runtime Memory and Caching of Plaintext DEKs

### 8.1. What Risks Arise When Plaintext DEKs Live in RAM?

A KMS may return a **raw DEK in its response**. From that point onward, the key may exist in:

- `byte[]` and `SecretKeySpec`/`SecretKey` objects;
- internal buffers of JCA/JCE providers/`Cipher`;
- heap/native memory, dumps, swap, crash reports;
- crypto service or SDK caches;
- logs/debug/telemetry if coded poorly.

**Key encryption protects DEKs at rest, but does not automatically protect DEKs in active memory.** Limit lifetime, number of copies, debug/dump access, host/container isolation, and handle memory per provider contracts.

### 8.2. When to Use a DEK Cache?

| Approach | Pros | Risks |
|---|---|---|
| **Unwrap every request** | Short DEK lifetime, current state/policy enforced frequently | KMS latency/cost, outage sensitivity |
| **Per-request/batch cache** | Reduces unwraps for related data | Material persists for batch duration |
| **TTL, scoped, bounded cache** | Increases throughput | Old DEKs stay in RAM post-revoke/rotation, memory exposure |
| **Crypto service holding key handles** | Business app never needs raw DEKs | Service still needs IAM, isolation, anti-oracle |

Caches must partition by **tenant, DEK/wrapped key reference, key version, purpose, and environment**; never use a generic `current` alias and never store plaintext DEKs in JSON sessions. When a **KEK is disabled**, already-unwrapped DEKs can continue working offline; implement **lease/cache invalidation, TTL, and workload/session controls**. A TTL only constrains well-behaved apps, not an adversary who already copied the DEK.

### 8.3. Cleanup in Java

~~~java
byte[] plaintextDek = receiveAuthorizedDekFromKms();
try {
    // Encrypt/decrypt with JCA. Providers may copy key material.
} finally {
    java.util.Arrays.fill(plaintextDek, (byte) 0);
}
~~~

Overwriting the original array is **best-effort**. **`SecretKeySpec` copies input bytes**, providers may retain other copies, JVM GC does not guarantee immediate wiping, and `System.gc()` is not a key erasure mechanism. Minimize calls to **`getEncoded()`**, conversions to String/Base64, printing raw secrets in exceptions, or leaving unprotected heap dumps.

### 8.4. Non-Exportable KEKs Do Not Eliminate All Oracles

A workload with KMS Decrypt/Unwrap access over thousands of EDKs can be **abused as a decryption oracle** if business endpoints omit record-level authorization. Even though the KEK cannot be exported, an attacker can make the service return plaintext.

**Least privilege** must apply across **IAM/KMS, business authorization, and crypto gateways**, alongside auditing **caller, key ID/version, tenant, operation, and result** without logging DEKs.

## 9. Java 17: Encrypting Payloads with DEK and Encrypting DEKs with KEK

The following self-contained example demonstrates **two independent AES-GCM layers**:

- **Content layer:** random 256-bit DEK + 96-bit content nonce, 128-bit AES-GCM tag; AAD binds tenant/record/DEK ID.
- **Key protection layer:** separate 256-bit KEK + distinct 96-bit wrap nonce, 128-bit AES-GCM tag; AAD binds tenant/record/DEK ID, KEK version, and **SHA-256 digest of content nonce + ciphertext/tag**.
- Registry demonstrates **KEK version 1** in **`DECRYPT_ONLY`** state post-rotation and **version 2** as **`ACTIVE`**.
- Rewrap authenticates the EDK under the old KEK, then encrypts the **same DEK** under the new KEK **without altering content ciphertext**.
- Decrypt validates tenant, record, key state/usage, and GCM tags before returning plaintext.

**Security limitations:** to run without external services, the demo generates the KEK inside the JVM and passes raw DEKs in `byte[]`. In production, **important KEKs should be managed by KMS/HSM**, and DEK wrap/unwrap should go through a provider with IAM/auditing. Two random 96-bit nonces in the demo fit small invocation counts; they carry **no absolute collision-free guarantee** for a KEK wrapping DEKs millions of times across nodes.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class DekEncryptionExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int DEK_BYTES = 32;
    private static final String CONTENT_ALG = "AES-256-GCM";
    private static final String WRAP_ALG = "AES-256-GCM";

    enum State {
        ACTIVE, DECRYPT_ONLY, SUSPENDED
    }

    record KekRef(String keyId, int version) {
        KekRef {
            if (keyId == null || keyId.isBlank() || version < 1) {
                throw new IllegalArgumentException("Invalid KEK ref");
            }
        }
    }

    record Kek(
            KekRef ref,
            String tenantId,
            String purpose,
            State state,
            SecretKey material) {}

    // Illustrative registry; production needs IAM, provider policy, and audit.
    static final class KekRegistry {
        private final Map<KekRef, Kek> keys = new HashMap<>();

        void register(Kek key) {
            if (keys.putIfAbsent(key.ref(), key) != null) {
                throw new IllegalStateException("Duplicate KEK ref");
            }
        }

        void setState(KekRef ref, State state) {
            Kek old = keys.get(ref);
            if (old == null) {
                throw new IllegalArgumentException("Unknown key ref");
            }
            keys.put(ref, new Kek(
                    old.ref(), old.tenantId(), old.purpose(),
                    state, old.material()));
        }

        Kek resolve(
                String authenticatedTenant,
                KekRef ref,
                boolean forWrap) {
            Kek key = keys.get(ref);
            if (key == null
                    || !key.tenantId().equals(authenticatedTenant)
                    || !"DEK_PROTECTION".equals(key.purpose())) {
                throw new SecurityException("Key not available");
            }
            if (forWrap) {
                if (key.state() != State.ACTIVE) {
                    throw new SecurityException("KEK cannot wrap");
                }
            } else if (key.state() != State.ACTIVE
                    && key.state() != State.DECRYPT_ONLY) {
                throw new SecurityException("KEK cannot unwrap");
            }
            return key;
        }
    }

    // Envelope holds no raw DEK. Byte arrays are copied defensively
    // in case caller mutates data after constructing the record.
    record Envelope(
            int version,
            String tenantId,
            String recordId,
            String dekId,
            String contentAlg,
            String wrapAlg,
            KekRef kekRef,
            byte[] contentNonce,
            byte[] contentCiphertextWithTag,
            byte[] wrapNonce,
            byte[] encryptedDekWithTag) {
        Envelope {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(recordId);
            Objects.requireNonNull(dekId);
            Objects.requireNonNull(contentAlg);
            Objects.requireNonNull(wrapAlg);
            Objects.requireNonNull(kekRef);
            contentNonce = Objects.requireNonNull(contentNonce).clone();
            contentCiphertextWithTag =
                    Objects.requireNonNull(contentCiphertextWithTag).clone();
            wrapNonce = Objects.requireNonNull(wrapNonce).clone();
            encryptedDekWithTag =
                    Objects.requireNonNull(encryptedDekWithTag).clone();
        }

        @Override
        public byte[] contentNonce() {
            return contentNonce.clone();
        }
        @Override
        public byte[] contentCiphertextWithTag() {
            return contentCiphertextWithTag.clone();
        }
        @Override
        public byte[] wrapNonce() {
            return wrapNonce.clone();
        }
        @Override
        public byte[] encryptedDekWithTag() {
            return encryptedDekWithTag.clone();
        }
    }

    static byte[] newNonce() {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        return nonce;
    }

    static void putString(DataOutputStream out, String value)
            throws Exception {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static void putBytes(DataOutputStream out, byte[] value)
            throws Exception {
        out.writeInt(value.length);
        out.write(value);
    }

    // Omit KEK version from content AAD: rewrap does not
    // invalidate content ciphertext.
    static byte[] contentAad(
            String tenant, String record, String dekId)
            throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(1); // format version
            putString(out, "CONTENT");
            putString(out, CONTENT_ALG);
            putString(out, tenant);
            putString(out, record);
            putString(out, dekId);
        }
        return buffer.toByteArray();
    }

    static byte[] digestContent(
            byte[] nonce, byte[] ciphertextWithTag) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        digest.update(nonce); // fixed 12-byte nonce
        digest.update(ciphertextWithTag);
        return digest.digest();
    }

    static byte[] wrapAad(
            String tenant, String record, String dekId,
            KekRef ref, byte[] contentNonce,
            byte[] contentCiphertextWithTag) throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(1); // format version
            putString(out, "DEK-WRAP");
            putString(out, WRAP_ALG);
            putString(out, CONTENT_ALG);
            putString(out, tenant);
            putString(out, record);
            putString(out, dekId);
            putString(out, ref.keyId());
            out.writeInt(ref.version());
            putBytes(out, digestContent(
                    contentNonce, contentCiphertextWithTag));
        }
        return buffer.toByteArray();
    }

    static void checkEnvelope(
            String authenticatedTenant,
            String expectedRecordId,
            Envelope envelope) {
        if (envelope.version() != 1
                || !CONTENT_ALG.equals(envelope.contentAlg())
                || !WRAP_ALG.equals(envelope.wrapAlg())
                || !authenticatedTenant.equals(envelope.tenantId())
                || !expectedRecordId.equals(envelope.recordId())
                || envelope.dekId().isBlank()
                || envelope.contentNonce().length != NONCE_BYTES
                || envelope.wrapNonce().length != NONCE_BYTES
                || envelope.contentCiphertextWithTag().length
                       < TAG_BITS / 8
                || envelope.encryptedDekWithTag().length
                       != DEK_BYTES + TAG_BITS / 8) {
            throw new SecurityException("Invalid envelope or scope");
        }
    }

    static byte[] wrapDek(
            Kek kek, byte[] dek, String tenant, String record,
            String dekId, byte[] contentNonce, byte[] contentCiphertext,
            byte[] wrapNonce) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, kek.material(),
                new GCMParameterSpec(TAG_BITS, wrapNonce));
        cipher.updateAAD(wrapAad(
                tenant, record, dekId, kek.ref(),
                contentNonce, contentCiphertext));
        return cipher.doFinal(dek);
    }

    static byte[] unwrapDek(
            Kek kek, Envelope envelope) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, kek.material(),
                new GCMParameterSpec(TAG_BITS, envelope.wrapNonce()));
        cipher.updateAAD(wrapAad(
                envelope.tenantId(), envelope.recordId(),
                envelope.dekId(), envelope.kekRef(),
                envelope.contentNonce(),
                envelope.contentCiphertextWithTag()));
        byte[] dek = cipher.doFinal(envelope.encryptedDekWithTag());
        if (dek.length != DEK_BYTES) {
            Arrays.fill(dek, (byte) 0);
            throw new SecurityException("Invalid DEK length");
        }
        return dek;
    }

    static Envelope encrypt(
            KekRegistry registry, String authenticatedTenant,
            String recordId, KekRef kekRef, byte[] plaintext)
            throws Exception {
        Kek kek = registry.resolve(
                authenticatedTenant, kekRef, true);
        Objects.requireNonNull(plaintext);
        if (recordId == null || recordId.isBlank()) {
            throw new IllegalArgumentException("Invalid record");
        }

        byte[] dek = new byte[DEK_BYTES];
        RNG.nextBytes(dek);
        try {
            String dekId = "dek-" + UUID.randomUUID();
            byte[] contentNonce = newNonce();
            Cipher dataCipher = Cipher.getInstance("AES/GCM/NoPadding");
            dataCipher.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(TAG_BITS, contentNonce));
            dataCipher.updateAAD(
                    contentAad(authenticatedTenant, recordId, dekId));
            byte[] contentCiphertext = dataCipher.doFinal(plaintext);

            byte[] wrapNonce = newNonce();
            byte[] edk = wrapDek(
                    kek, dek, authenticatedTenant, recordId,
                    dekId, contentNonce, contentCiphertext, wrapNonce);

            return new Envelope(
                    1, authenticatedTenant, recordId, dekId,
                    CONTENT_ALG, WRAP_ALG, kekRef,
                    contentNonce, contentCiphertext, wrapNonce, edk);
        } finally {
            // Wipe original array; JCA/SecretKeySpec may still hold copies.
            Arrays.fill(dek, (byte) 0);
        }
    }

    static byte[] decrypt(
            KekRegistry registry, String authenticatedTenant,
            String expectedRecordId, Envelope envelope) throws Exception {
        checkEnvelope(
                authenticatedTenant, expectedRecordId, envelope);
        Kek kek = registry.resolve(
                authenticatedTenant, envelope.kekRef(), false);
        byte[] dek = unwrapDek(kek, envelope);
        try {
            Cipher dataCipher = Cipher.getInstance("AES/GCM/NoPadding");
            dataCipher.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(
                            TAG_BITS, envelope.contentNonce()));
            dataCipher.updateAAD(contentAad(
                    envelope.tenantId(), envelope.recordId(),
                    envelope.dekId()));
            return dataCipher.doFinal(
                    envelope.contentCiphertextWithTag());
        } finally {
            Arrays.fill(dek, (byte) 0);
        }
    }

    // Only changes KEK layer: payload ciphertext/nonce/AAD remain unchanged.
    static Envelope rewrap(
            KekRegistry registry, String authenticatedTenant,
            String expectedRecordId, Envelope old,
            KekRef newKekRef) throws Exception {
        checkEnvelope(authenticatedTenant, expectedRecordId, old);
        Kek oldKek = registry.resolve(
                authenticatedTenant, old.kekRef(), false);
        Kek newKek = registry.resolve(
                authenticatedTenant, newKekRef, true);
        byte[] dek = unwrapDek(oldKek, old);
        try {
            byte[] newWrapNonce = newNonce();
            byte[] newEncryptedDek = wrapDek(
                    newKek, dek, old.tenantId(), old.recordId(),
                    old.dekId(), old.contentNonce(),
                    old.contentCiphertextWithTag(), newWrapNonce);
            return new Envelope(
                    old.version(), old.tenantId(), old.recordId(),
                    old.dekId(), old.contentAlg(), old.wrapAlg(),
                    newKekRef, old.contentNonce(),
                    old.contentCiphertextWithTag(), newWrapNonce,
                    newEncryptedDek);
        } finally {
            Arrays.fill(dek, (byte) 0);
        }
    }

    static Kek makeKek(
            String keyId, int version, String tenant) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return new Kek(new KekRef(keyId, version), tenant,
                "DEK_PROTECTION", State.ACTIVE,
                generator.generateKey());
    }

    public static void main(String[] args) throws Exception {
        KekRegistry registry = new KekRegistry();
        Kek v1 = makeKek("tenant-42-kek", 1, "tenant-42");
        Kek v2 = makeKek("tenant-42-kek", 2, "tenant-42");
        registry.register(v1);
        registry.register(v2);

        byte[] input = "Sample invoice, not real customer data"
                .getBytes(StandardCharsets.UTF_8);
        try {
            Envelope old = encrypt(
                    registry, "tenant-42", "invoice-01",
                    v1.ref(), input);
            byte[] oldPlaintext = decrypt(
                    registry, "tenant-42", "invoice-01", old);
            try {
                System.out.println("Old KEK decrypt works: "
                        + Arrays.equals(input, oldPlaintext));
            } finally {
                Arrays.fill(oldPlaintext, (byte) 0);
            }

            // Rotation: KEK-v1 is now only for opening historical data.
            registry.setState(v1.ref(), State.DECRYPT_ONLY);
            Envelope migrated = rewrap(
                    registry, "tenant-42", "invoice-01",
                    old, v2.ref());
            System.out.println("Payload unchanged after rewrap: "
                    + Arrays.equals(old.contentCiphertextWithTag(),
                                    migrated.contentCiphertextWithTag()));
            byte[] newPlaintext = decrypt(
                    registry, "tenant-42", "invoice-01", migrated);
            try {
                System.out.println("New KEK decrypt works: "
                        + Arrays.equals(input, newPlaintext));
            } finally {
                Arrays.fill(newPlaintext, (byte) 0);
            }

            try {
                encrypt(registry, "tenant-42", "invoice-02",
                        v1.ref(), input);
                throw new AssertionError("Old KEK was used to wrap");
            } catch (SecurityException expected) {
                System.out.println("Retired KEK cannot wrap new DEK");
            }

            try {
                decrypt(registry, "tenant-OTHER", "invoice-01",
                        migrated);
                throw new AssertionError("Cross-tenant read accepted");
            } catch (SecurityException expected) {
                System.out.println("Cross-tenant read denied");
            }

            byte[] tamperedEdk = migrated.encryptedDekWithTag();
            tamperedEdk[0] ^= 1;
            Envelope badEdk = new Envelope(
                    migrated.version(), migrated.tenantId(),
                    migrated.recordId(), migrated.dekId(),
                    migrated.contentAlg(), migrated.wrapAlg(),
                    migrated.kekRef(), migrated.contentNonce(),
                    migrated.contentCiphertextWithTag(),
                    migrated.wrapNonce(), tamperedEdk);
            try {
                decrypt(registry, "tenant-42", "invoice-01", badEdk);
                throw new AssertionError("Modified DEK was accepted");
            } catch (AEADBadTagException expected) {
                System.out.println("Modified EDK rejected by tag");
            }

            byte[] tamperedPayload =
                    migrated.contentCiphertextWithTag();
            tamperedPayload[0] ^= 1;
            Envelope badPayload = new Envelope(
                    migrated.version(), migrated.tenantId(),
                    migrated.recordId(), migrated.dekId(),
                    migrated.contentAlg(), migrated.wrapAlg(),
                    migrated.kekRef(), migrated.contentNonce(),
                    tamperedPayload, migrated.wrapNonce(),
                    migrated.encryptedDekWithTag());
            try {
                decrypt(registry, "tenant-42", "invoice-01",
                        badPayload);
                throw new AssertionError("Modified payload accepted");
            } catch (AEADBadTagException expected) {
                System.out.println("Modified payload rejected by tag");
            }
        } finally {
            Arrays.fill(input, (byte) 0);
        }
    }
}
~~~

Save as **DekEncryptionExample.java**, run with JDK 17+:

~~~bash
javac DekEncryptionExample.java
java DekEncryptionExample
~~~

Expected output lines:

~~~text
Old KEK decrypt works: true
Payload unchanged after rewrap: true
New KEK decrypt works: true
Retired KEK cannot wrap new DEK
Cross-tenant read denied
Modified EDK rejected by tag
Modified payload rejected by tag
~~~

### 9.1. Analyzing the Two AAD Layers in Code

**Content AAD** binds the DEK identifier, tenant, record, and content algorithm, **omitting KEK version**. Thus rewrapping KEK-v1 to KEK-v2 leaves content ciphertext, nonce, authentication tag, and content AAD untouched.

**Wrap AAD** additionally binds the KEK reference/version and the digest of content nonce + ciphertext/tag. Flipping one EDK byte breaks the **wrap tag**; flipping one ciphertext byte alters the **digest fed into wrap AAD**, also causing wrap-tag failure before opening the DEK. If an attacker only alters content AAD metadata like tenant/record/dekId, the reconstructed AAD differs and authentication verification fails, in addition to early authorization checks.

**This is not a published envelope standard**, but an example clarifying domain separation and authenticated metadata. In real implementations, use a **reviewed protocol/library**, standardized serialization, key rotation, and algorithm choices matching organizational security requirements.

### 9.2. Limitations of the Java Example

1. **KEK is generated and held inside the JVM**; production should use KMS/HSM when required by policy rather than keeping raw KEKs in a local registry.
2. **No real IAM.** The function takes `authenticatedTenant`, which is just a parameter in the demo rather than an IdP-verified identity. Production must check record permissions.
3. **Random 96-bit nonces have non-zero collision probability.** A KEK protecting many EDKs needs evaluated nonce generation strategies/invocation limits; the demo wraps only a handful of times.
4. **AES-GCM wrapping is an AEAD design**, not an automatic drop-in replacement for every property/contract of AES-KW, AES-KWP, or KMS ciphertext blobs.
5. **Custom schema lacks standard network/storage/serialization**; the `Envelope` record holds bytes in RAM, not production JSON.
6. **In-memory `KeyRegistry` lacks concurrency, backups, or multi-region consistency**, merely illustrating state; production uses key versions/aliases per provider contract.
7. **No durable auditing**, quotas, rate limits, monitoring, or incident response integration.
8. **`Arrays.fill` wipes only the raw DEK array owned by our code.** `SecretKeySpec` and `Cipher` may retain copies; never claim complete zeroization.
9. **No replay protection;** valid envelopes can be replayed. The business layer needs appropriate record revisions, versions, anti-replay, or transaction semantics.
10. **No independent integrity guarantee for the whole database:** if an attacker replaces an entire row with an older envelope for the same tenant/record, revision/anti-rollback policies are required at the data tier.
11. **No KMS outage/restore flow;** losing the registry renders envelopes unopenable later. Production requires persistent key references, backups, and access to historical keys.
12. **`DECRYPT_ONLY` state is a training convention;** each provider has distinct key state semantics. When a key is compromised or suspended, decrypt/unwrap may need to be blocked.
13. **Does not perform content re-encryption with a new DEK;** rewrap only changes the KEK as described and cannot remediate DEK compromise.
14. **Never use this example to claim production readiness;** real systems must still address cipher suite migration, input bounds, rate limits, IAM, key hierarchy, and comprehensive testing.

## 10. Key Lifecycle: Create, Store, Use, Rotate, Retire, and Destroy

In envelope encryption, **DEK and KEK have two independent yet linked lifecycles**. Any action changing one layer can affect the other layer and stored data.

### 10.1. Generating Key Material and Key Metadata

When creating a **KEK**:

- Select **key type/algorithm/purpose** suitable for ProtectKey/UnprotectKey.
- Generate inside KMS/HSM or an approved crypto boundary; prefer **non-exportable KEKs** for higher risk tiers.
- Assign **immutable key ID/version, owner, tenant, environment, and policy reference**.
- Separate **Create/Manage/Rotate/Destroy** from **Wrap/Unwrap/Decrypt** permissions.
- Define cryptoperiod, key states, and backup/restore before production produces EDKs.

When creating a **DEK**:

- Generate from a CSPRNG/provider with appropriate assurance, e.g., 32-byte AES-256 DEK, never a password or `SHA-256(timestamp)`.
- Define **scope** (record/object/batch), purpose, nonce strategy, and invocation limit.
- Restrict **plaintext DEKs** to memory/crypto services; afterwards, store only the EDK.
- Maintain sufficient metadata to identify which DEK protects which ciphertext and which KEK version opens it.

### 10.2. Usage: Wrap Permissions Differ from Unwrap

A write-only service may need permission to create/wrap DEKs **without opening all historical EDKs**. A historical-read service can be granted **Unwrap** on permitted key references. Never assume every principal allowed to **Encrypt** should be allowed to **Decrypt** every record.

A separation model:

~~~text
Writer:
    GenerateDataKey / Wrap new DEK
    AES-GCM Encrypt permitted payloads
    No DestroyKey/ExportRawKEK permissions

Reader:
    Authorize record/tenant
    Unwrap DEK per stored key version
    AES-GCM Verify + Decrypt payload
    Cannot alter KEK alias or policy

Key administrator:
    Manage grants, rotate, suspend per approval
    No default permission to read plaintext
~~~

**Application authorization is mandatory** even when KMS enforces IAM. A service role permitted to call Unwrap for thousands of tenants can be abused to decrypt on behalf of unauthorized callers.

### 10.3. KEK Rotation

KEK rotation can follow two patterns:

| Style | Action | Consequence |
|---|---|---|
| **Lazy rotation** | Encrypt/wrap new EDKs under current KEK; old EDKs remain under old KEK | Must retain Unwrap access and old key material for historical data |
| **Active rewrap migration** | Open old EDKs and re-wrap under new KEK record-by-record | Reduces old KEK dependency; requires consistency, auditing, and restore testing |

Neither choice is universally best. **Lazy rotation** avoids migration overhead but extends how long old KEKs must be kept. **Active rewrap** shortens dependencies but requires handling transactions, throughput, KMS quotas, and format/AAD rules. For long-term archives, both require **key inventory/dependency tracking**.

**A key alias only selects a key for new operations;** flipping an alias from KEK-v3 to KEK-v4 does not automatically rewrap old EDKs. Decryption paths must resolve the **exact version originally used**.

### 10.4. DEK Rotation

May occur when:

- The DEK reaches its cryptoperiod or usage/nonce limit.
- The DEK was exposed via heap dump, log, or unauthorized export.
- Reducing blast radius, e.g., shifting from per-batch to per-record scope.
- Algorithm/format upgrades or compliance requirements.

For **existing data requiring a new DEK**, decrypt with the old DEK, re-encrypt with the new DEK and a fresh nonce, and create the new EDK. Every plaintext migration path needs **authorization, memory/transit protection, auditing, and a rollback/retry plan**.

**DEK rotation is not equivalent to rewrap:** rewrap keeps the same raw DEK, whereas re-encrypting under a new key actually replaces the material protecting the payload.

### 10.5. Suspend, Revoke, and Compromise

A **Suspended/Disabled** KEK may have Unwrap blocked by KMS depending on the provider, yet:

- Already-unwrapped **plaintext DEKs** may still linger in the JVM.
- An **exported raw KEK copy** outside KMS can continue working offline.
- A **revoked key ID permission** does not delete ciphertexts/EDKs already copied.
- Previously issued **tokens/service credentials** may remain valid until handled by the provider/session layer.

If key material is **compromised**, merely clicking "resume" does not restore trust. Identify **which material leaked**, which data was affected, and which **revocation, rotation, rewrap, re-encryption, or key destruction** is required.

### 10.6. Destroy and Crypto-Erasure

**Destroying a KEK** renders EDKs protected exclusively under that KEK **unopenable**, provided no copies/recovery paths remain. This can support crypto-erasure in certain models, but never claim "data is erased" while:

- The KEK remains in backups/replicas/escrow.
- DEKs were unwrapped and saved on hosts or clients.
- A root/derived key still allows **rederiving** the KEK.
- Ciphertext has a second EDK under another recipient key.
- Plaintext was exported to another system.

Prior to destruction, check **key dependency inventory**, retention/legal holds, backups, and run valid restore tests. **Deleting metadata/key IDs from a database is not key material destruction;** keep tombstones/audits per policy to prevent ID reuse.

## 11. Backup, Recovery, and KMS Outages

### 11.1. What Components Are Needed to Recover Data?

A backup holding only **ciphertext payloads** is usually **insufficient**. You need:

1. **Ciphertext/tag** and content nonce.
2. **EDK/wrapped DEK** matching the record.
3. **KEK key ID/version and provider mapping** or the corresponding recipient private key.
4. Valid **KEK material/restore path** per the KMS/HSM provider.
5. **AAD/encryption context** and format/algorithm versions to reconstruct bytes.
6. Approved **IAM/recovery permissions**, plus a key lifecycle state allowing Unwrap/Decrypt.
7. **Business metadata** required to verify record/tenant and avoid out-of-scope EDK access.

**An encrypted backup missing wrapped DEKs or KEK versions may be unrecoverable.** Conversely, storing raw KEKs beside ciphertext in backups for "quick restore" creates a weak security boundary.

### 11.2. KEK Disaster Recovery

KMSs/HSMs may support replication, backup, key import, or secure domain recovery, yet **semantics and limits differ**. A non-exportable key can still have a **secure HSM backup** from which applications cannot extract raw bytes. Therefore:

- Verify whether the provider preserves the **same key material, key identifier/version, and key usage** after restore.
- Test opening **historical EDKs** after restore, not merely creating a new key.
- Restrict and audit Backup/Restore/Export/Destroy permissions with independent approvals for sensitive actions.
- Ensure DR does not rely on **one individual holding an HSM quorum share** or an unowned service account.
- Define retention of backup key material to support provable crypto-erasure.

### 11.3. KMS Timeouts or Region Outages

Never solve an outage by **hardcoding a raw KEK in source code** or saving plaintext KEKs to disk. A sound flow can look like:

~~~text
KMS unavailable?
    |
    +-- Operation lacks plaintext DEK:
    |     fail closed / queue / approved DR route
    |
    +-- Local DEK lease still valid:
    |     process per approved lifetime and scope policy
    |
    +-- Local DEK lease expired:
          DO NOT extend indefinitely
          fail over to DR path or return controlled error
~~~

Balance availability with confidentiality: a long DEK cache aids reads during a KMS outage but increases exposure and bypasses revocation. **TTL, maximum stale lifetime, credential revocation, and key state rules** must be defined **before an incident occurs**.

### 11.4. Multi-Region Consistency and Event Ordering

If **KEK-v3** is suspended in region A while region B still caches an old policy, requests may behave inconsistently. You must:

- Document provider effective times/propagation delays.
- Record explicit **policy/key state revisions** and key versions in inventory.
- Guard against **stale events** re-enabling keys or reverting aliases to old targets.
- Apply idempotent retries and compare-and-swap during data migration.
- Audit operations completed during state-transition windows.

Never infer from a **`RotateCompleted`** event that all EDKs have been rewrapped; count dependencies and verify against actual storage.

## 12. Auditing, Key Inventory, and Operational Controls

### 12.1. Minimum Key Inventory

| Category | Required Metadata |
|---|---|
| **KEK identity** | provider/account/partition/region, key ID/version, algorithm, state |
| **Ownership** | owner, tenant, service, environment, approved purpose |
| **Key hierarchy** | root/family, KEK version, EDK references, backup/restore domain |
| **Data dependencies** | record/object dataset, encrypted DEK count, cipher version, retention |
| **Access** | principals, key policy, grants, authorization context, expiry |
| **Rotation** | active/wrapping version, old/unwrapping versions, migration status |
| **Audit** | create, wrap, unwrap, rewrap, grant/revoke, disable, destroy events |
| **Recovery** | key material restore contract, backup tests, incident owner |

**Inventory is not a vault for raw KEKs or plaintext DEKs.** It holds metadata for governance, key reference mapping, and lifecycle tracking. Key IDs can reveal tenant or system structure, so inventory also requires access controls and retention policies.

### 12.2. What to Audit and What Not to Log?

Log:

- authenticated principal/workload, tenant, request ID;
- actual key ID/version used and provider scope;
- operation such as GenerateDataKey, Wrap, Unwrap, Decrypt, Rewrap, Rotate;
- policy decision, outcome, timestamp, and correlation ID;
- migration revision, error category, count of EDKs processed;
- incident/approval references for key state or key material changes.

**Never log** plaintext DEK/KEK, private keys, raw KMS responses, passwords, tokens, customer data, or plaintext "to debug unwrap errors." **EDKs**, though encrypted keys, should still be treated as sensitive within context/retention; avoid dumping full blobs into logs.

### 12.3. Metrics and Alerts

Useful indicators:

- **Unwrap/Decrypt call counts** by principal, tenant, KEK version, and error rate.
- **EDK count still depending on old KEK versions** post-rotation.
- **Rewrap success rate** and pending record revisions.
- **Plaintext DEK cache entry count** and policy-exceeding TTLs.
- **Key policies/grants** with overly broad Decrypt/Sign/Unwrap rights.
- **Nonce/invocation counters** or usage limits per key if supported by design.
- **Anomalous authentication failure rates** on EDKs/content, controlled to avoid becoming an oracle.
- **Backup/restore test status** for KEKs and EDKs.
- **Effective revocation latency** and lingering stale sessions.

Never claim "zero key leaks" simply because logs contain no key material. Memory dumps, provider exports, backup snapshots, and transient plaintext DEKs inside apps still need separate controls.

## 13. Threat Model: Common DEK Encryption Mistakes

| Mistake | Potential Consequence | Appropriate Control |
|---|---|---|
| Storing **plaintext DEK** beside ciphertext | Anyone reading DB can decrypt payloads | Wrap/Encrypt DEK; independent KEK in KMS/HSM |
| Storing raw KEK in same DB/backup as EDKs | Dual-layer boundary collapses | Separate storage, IAM, and secure backup domain |
| DIY DEK wrapping with **AES-ECB** or XOR | Lacks integrity/security contract | Use AES-KW/KWP, AEAD, or KMS-approved algorithms |
| Using fixed **wrapNonce** with AES-GCM under same KEK | Nonce reuse breaks EDK AEAD security | Unique nonce per KEK, invocation limits, key rotation |
| Reusing **payloadNonce** under same DEK | Breaks payload confidentiality/integrity | Unique nonce per DEK across all replicas |
| Reusing same key as **DEK and KEK** | Key purpose confusion and larger blast radius | Key/domain separation and purpose-specific policies |
| Failing to authenticate **encrypted DEK** | Bit-flipping/key material swapping or confusion | Key-wrap integrity/tag verification |
| Not binding EDK to tenant/record | EDK swapping or confused-deputy behavior | Context binding, AAD, authorization before Unwrap |
| Using only **client-supplied tenant ID** | KMS may open another tenant's key | Authenticated tenant, record ownership, IAM |
| Storing only **`current-key` alias** | Rotation loses track of old KEK | Record immutable key ID/version or provider ref |
| Trusting **algorithm** field from storage | Downgrade/algorithm confusion | Allowlist and key type/purpose checks |
| Missing schema version/AAD encoding | Serializer differences cause auth failures | Canonical encoding/versioned protocol |
| Putting **KEK version in content AAD** then rewrapping | Payload GCM tag fails post-migration | Separate content/wrap binding; planned migration |
| Rewrapping without revision protection | Writes new EDK mismatched to newer ciphertext | Atomic update, compare-and-swap |
| Looping over all KEKs when Unwrap fails | Key enumeration/oracle and higher KMS costs | Resolve exact key version; bounded fail-closed errors |
| Granting KMS role **Decrypt on all KEKs** | Single RCE/confused deputy opens many tenants | Least privilege, resource authorization, auditing |
| Caching plaintext DEKs too long | Unwrap revocation fails to stop offline decryption | TTL/capacity/invalidation, workload isolation |
| Heap dumps/logs capturing DEKs | Secrets leak via telemetry/support | Memory hygiene, secure diagnostics, secret redaction |
| Rotating KEK without rewrap/dependency tracking | Old data still needs old KEK and may fail restore | Key inventory, lazy/active rotation plan |
| Compromised DEK only gets rewrapped | Adversary can still decrypt old ciphertext | Replace DEK, re-encrypt, incident response |
| Destroying KEK without checking archives/backups | Cannot open historical EDKs | Dependency review and restore testing |
| Switching to RSA-OAEP while trusting input public key | DEK encrypted to attacker's key | Recipient key trust/PKI/pinning |
| Sharing EDK with too many recipients | Expands number of private keys able to open payload | Recipient minimization, policies, auditing |
| No envelope size limits | Parser/DoS, anomalies prior to KMS calls | Bounds checks, format validation, quotas |
| Not preventing **replay/rollback of old envelopes** | Valid old ciphertexts get reused | Record revision/anti-rollback policy outside AEAD |

### 13.1. Authentication Failures Have No Single Root Cause

An **`AEADBadTagException`** can stem from:

- tampered EDK/ciphertext;
- wrong KEK/DEK material or version;
- wrong nonce or AAD encoding;
- altered wrapper metadata;
- migration/retry bugs;
- storage/transport corruption;
- or even intentional record context reassignment.

Do not automatically assume "an attacker tampered with data" without evidence. **Never expose distinctions like "key exists," "key right but context wrong," or "tag failed at byte N" to untrusted callers;** keep suitable diagnostics inside protected internal audits.

### 13.2. AEAD Limitations to Remember

AEAD proves **data authenticity under a specific key and AAD**, not:

1. That the **caller** is authorized to access the record.
2. That the **KEK** was created by a trusted provider if the registry is compromised.
3. That the ciphertext is the **latest version** (no built-in anti-rollback).
4. That the plaintext was never previously read by another principal.
5. That plaintext DEKs do not linger in heap dumps or unauthorized backups.
6. That Sign/Decrypt/Unwrap permissions have been revoked across all sessions.

Thus DEK encryption requires **cryptographic correctness + authorization + operational lifecycle** to form a secure system.

## 14. Engineering Testing and Failure Behavior

### 14.1. Minimum Test Suite

| Test | Expected Result | Layer Tested |
|---|---|---|
| New encrypt with Active KEK | Valid EDK + ciphertext produced | Data plane + key registry |
| Unwrap EDK with right KEK/version/context | Valid DEK and payload verifies cleanly | Key protection |
| Wrong KEK version | Denied/unwrap authentication error | Key resolution + wrap integrity |
| Change envelope tenant/record | Denied or tag failure | Authorization + AAD |
| Flip one byte of EDK/tag | Plaintext DEK never returned | Wrap integrity |
| Flip content nonce/ciphertext/tag | Trusted plaintext never returned | Content integrity/wrap binding |
| Change algorithm or format outside allowlist | Rejected pre-crypto or per protocol | Input validation |
| Rotate KEK, preserve data ciphertext | Rewraps cleanly, decrypt still works | Rewrap + metadata binding |
| Rotate DEK and re-encrypt payload | New payload valid, new key scope | DEK rotation |
| Attempt Wrap with `DECRYPT_ONLY` KEK | Blocked | Lifecycle policy |
| KMS key Suspended/Disabled | Unwrap denied per policy | Provider enforcement |
| Call Unwrap from another tenant | Denied despite knowing EDK and key ID | Access control |
| Migration under concurrent writes | No EDK/payload revision mismatch | Transaction/concurrency |
| Cached DEK past TTL | Disallowed beyond policy | Secret lifecycle |
| KMS timeout/region failure | Bounded retry/fail closed/approved DR | Availability and security |
| Restore archive using old key version | Readable under valid permissions | Backup/retention |
| Raw DEK found in log or dump test | Violation alert and remediation | Operational controls |
| Replay old envelope on same record | Detected by revision policy if required | Business anti-rollback |

**Never test against raw production keys by printing or exporting them into a test harness.** Use **synthetic keys/ciphertexts**, authorized provider test partitions, and data-plane negative tests without exposing real data.

### 14.2. Controlled Fault Injection

Scenarios to test beyond the happy path:

- **KMS Decrypt returns permission error:** never fall back to a hardcoded KEK or automatically try other keys.
- **KMS timeout after unwrap may have completed:** retries must be idempotent per semantics; never increase colliding wrap nonces if re-encrypting.
- **EDK exists but content is missing/truncated:** reject before returning plaintext; audit format/integrity category.
- **Alias flips mid-request:** record must save the exact resolved KEK version that performed the wrap.
- **Crash mid-rewrap migration:** data remains at a self-consistent revision, never half-old/half-new.
- **Slow multi-region key policy replication:** verify effective timing and allow/deny behavior with evidence.
- **Backup missing a key version:** caught during DR drills prior to retirement/destruction.
- **v1/v2 cipher formats coexisting:** parser and canonical AAD follow version, never trying wrong algorithms with ambiguous fallbacks.

### 14.3. Code Review Checklist for DEK Encryption

When reviewing a pull request, ask:

1. **Is the DEK generated freshly for the proper scope**, or accidentally reusing a static key?
2. **Which layers touch the plaintext DEK**—is it serialized, logged, or converted to String?
3. **Is the KEK governed by policy**, and non-exportable if required?
4. **Is the stored Key ID/version** the resolved one actually used, or an unresolved alias?
5. **Does nonce uniqueness** account for every instance, restart, and migration under the same key?
6. **Does AAD** use deterministic encoding, proper binding, and avoid turning caller input into authorization?
7. **Do unwrap errors** fail closed without leaking plaintext or sensitive tag diagnostics?
8. **Does rewrap** preserve content ciphertext/AAD and update envelope revisions atomically?
9. **Does DEK compromise** trigger re-encryption rather than just rewrapping?
10. **Does the DR plan** cover EDKs, KEK material/versions, and restoration permissions?

## 15. Incident Response: KEK and DEK Compromise Have Different Consequences

### 15.1. Plaintext DEK Exposed

Suppose a heap dump potentially holding DEKs for 500 invoices was downloaded by an unauthorized principal.

1. **Contain the leak path:** restrict access to dumps and dump generation; preserve evidence per procedure.
2. **Identify DEK scope:** inventory record IDs, ciphertexts/backups/replicas protected by the affected DEKs.
3. **Verify exposure:** could the dump actually hold raw DEKs; do access logs show file reads or exports?
4. **Stop/restrict key usage** per incident severity; revoke related credentials and sessions.
5. **Generate new DEKs** via approved mechanisms; re-encrypt data per record scope with transactional migration.
6. **Write new EDKs** under an approved KEK using fresh nonces and valid AAD/schema.
7. **Update caches, audits, and dependencies**, verify restores, and address potentially copied plaintext/ciphertext.

**Changing the KEK or rewrapping old EDKs does not eliminate risk for a DEK the attacker already knows.** That is why inventory must pinpoint exactly which records used a given DEK.

### 15.2. KEK Exposed

One KEK can wrap millions of DEKs. If a raw KEK is exposed, the **blast radius is usually larger than a single DEK compromise**, depending on existing EDKs, attacker access to EDKs, and key hierarchy.

Runbook:

1. Identify **KEK key ID/version, provider, tenant, and EDK scope**.
2. Revoke usage permissions and isolate at-risk copies/credentials.
3. Create a **new KEK** in KMS/HSM with approved aliases/key policies.
4. **Assess whether old EDKs could have been unwrapped by the attacker.** If the attacker had both KEK and EDKs, corresponding plaintext DEKs may be exposed.
5. Rewrap data that remains viable, but **never treat rewrap as restoring confidentiality for DEKs that may have leaked**.
6. For potentially exposed DEKs, prioritize replacing DEKs and **re-encrypting** data per risk assessment.
7. Verify key versions, backups, consumers, key states, and restore capability before destroying the old KEK.
8. Audit/incident log: actors, times, keyRefs, grants, affected records, and mitigation decisions; never put raw KEK/DEK into tickets.

### 15.3. Only Unwrap Permission Abused

Sometimes a **non-exportable KEK** stays safe in bytes, yet a service account with **broad Unwrap permissions** is compromised and an attacker calls KMS to open EDKs. Actions required:

- **Revoke credentials/grants**, sessions, and controlling workloads.
- **Inspect KMS audit logs** to identify which EDKs were opened.
- **Assess returned data/DEKs** and whether the attacker could read ciphertexts.
- **Reduce permissions** by tenant, purpose, resource, duration, and monitoring.
- Decide DEK rotation/re-encryption based on exposure, **without automatically assuming KEK material leaked**.

### 15.4. Private Key Protecting DEKs Exposed

If envelopes use RSA-OAEP or public-key wrapping to recipients, an exposed **private encryption key** lets an attacker open **DEKs protected with that public key**, provided they hold recipient ciphertexts. Changing certificates or recipient aliases does not retroactively protect old envelopes. Replace recipient keypairs, **rewrap/migrate recipient entries**, assess **DEK/ciphertext exposure**, and coordinate with owners and trust stores.

A **private signing key** is a separate asset from a private decryption key: used for Sign/Verify, never reused as a DEK decryption key merely to save key management effort. On signing key compromise, address **signatures, JWKS/certificates, and sessions/tokens**, not just EDK rewrapping.

## 16. Case Study: Multi-Tenant Document Encryption with KMS

### 16.1. Initial Design

A payment platform runs multiple Java instances:

~~~text
Tenant A: invoice-001, invoice-002, ...
Tenant B: invoice-101, invoice-102, ...
Storage: relational database + object archive
Crypto: AES-256-GCM per invoice
KMS: per-tenant KEK or policy-defined key family
~~~

The first team implemented: **one shared DEK across all tenants**, storing Base64(DEK) in a column beside the ciphertext, and recording only the **`current-kek` alias** in metadata "for future rotation."

**Problems:**

- **Base64(DEK)** is still a plaintext DEK; anyone reading the database can decrypt.
- **One system-wide DEK** creates huge blast radius and makes nonce uniqueness hard to manage.
- **Dynamic alias** cannot identify historical KEK versions.
- **Global KMS role** can Unwrap any tenant, inviting confused deputy exploits.
- Missing **record/tenant AAD binding**, allowing metadata swapping.
- No **restore tests**, risking data loss if old KEKs are deleted.

### 16.2. Improved Design

1. **Each invoice gets its own DEK** from CSPRNG or KMS GenerateDataKey, strict AES-256.
2. **Payload** is encrypted with AES-GCM, per-DEK nonce, and content AAD holding tenant, invoice ID, and format version.
3. **Tenant KEK** stays in an approved KMS/HSM; the application holds only Wrap/Unwrap rights scoped by workload identity and approved key purpose.
4. **EDK** is stored alongside ciphertext, nonce/tag, and **immutable KEK ID/version**; no plaintext DEK is persisted.
5. **Binding** protects tenant/record/dekId against EDK or payload swapping; KMS context also uses authenticated metadata per provider semantics.
6. **Business AuthN/AuthZ** verifies caller permissions on the invoice prior to calling KMS.
7. **Role separation:** writer creates new DEKs/Wraps, reader Unwraps only authorized records, admin manages policies without default Decrypt access.
8. **Rotation:** new KEK handles new EDKs; migration worker rewraps old EDKs with compare-and-swap and auditing. On DEK compromise, replace DEK and re-encrypt.
9. **Memory:** plaintext DEK lives only inside bounded crypto scopes/leases—never logged, serialized, or cached indefinitely in sessions.
10. **Backups:** preserve ciphertext, EDK, KEK reference, AAD schema, and KMS restore plan; periodically test opening sample archived invoices.
11. **Monitoring:** track Unwraps per principal/key version, remaining EDKs on old KEKs, cache age, and authentication errors.
12. **Incident:** on service token compromise, revoke grants/sessions, inspect KMS Unwrap logs; evaluate which DEKs/records need re-encryption.

### 16.3. Expected Outcome and Limitations

The new architecture limits single-DEK exposure, supports auditing exact key versions, allows KEK rotation without forcing full payload decryption/re-encryption in every case, and improves historical recoverability.

Still, **envelope encryption alone does not prevent RCE in a process permitted to receive plaintext DEKs**, nor does it fix overly broad IAM, AEAD nonce reuse, unauthenticated recipient public keys, or already-read plaintext data. All protective layers must work together.

## 17. Pre-Production DEK Encryption Checklist

1. **Purpose:** Are DEKs used strictly to encrypt content and KEKs strictly to protect key material per policy, avoiding arbitrary reuse for Sign/HMAC/Wrap?
2. **Entropy:** Are DEKs/KEKs generated by CSPRNG or approved KMS/HSM providers, never timestamps or low-entropy passwords?
3. **DEK scope:** Is per-record/per-object/per-batch selected based on blast radius, capacity, nonces, and retention?
4. **KEK custody:** Are KEKs inside an approved KMS/HSM/crypto boundary, with no raw keys in Git, databases, CI, images, or logs?
5. **Key mechanism:** Using approved AES-KW/KWP, AEAD, or provider key-wrap rather than custom AES-ECB/XOR?
6. **Raw DEK exposure:** Do you know which process/SDK/native layers touch plaintext DEKs and for how long?
7. **Content nonces:** Is AES-GCM nonce uniqueness guaranteed/bounded **per DEK** across all instances and retries?
8. **Wrap nonces:** If using AEAD to wrap, are nonces **never reused with the same KEK** across servers/regions/migrations?
9. **Metadata binding:** Are tenant, record, purpose, algorithm, DEK reference, and key version included in context/AAD per a clear schema?
10. **Canonical encoding:** Are versioning and length-prefix/canonical encoding used to prevent AAD ambiguity?
11. **KMS authorization:** Are principal/tenant/resource authenticated before Unwrap, with IAM/key policies scoped by key ID/version and purpose?
12. **Algorithm allowlist:** Does the parser block storage/callers from arbitrarily downgrading modes or swapping provider URLs?
13. **Key IDs:** Does the envelope store resolved immutable KEK ID/version rather than only a mutable `current` alias?
14. **Envelope completeness:** Does it include content nonce/tag, EDK, wrap parameters, context, and all metadata needed for historical decryption?
15. **Rewrap semantics:** Is content AAD protected from unintended shifts, with new EDK and KEK metadata written atomically?
16. **DEK rotation:** Is there a workflow to replace raw DEKs and re-encrypt data upon DEK compromise or cryptoperiod expiration?
17. **Concurrency:** Do compare-and-swap/revisions guard concurrent updates and prevent old-envelope rollbacks?
18. **Failure handling:** Do Unwrap/AEAD failures fail closed without returning plaintext/key bytes or endlessly trying every KEK?
19. **Cache lifecycle:** Are TTL/capacity/tenant scope, revocation/rotation invalidation, and JVM zeroization limits understood and enforced?
20. **Restore:** Do backups preserve EDKs, ciphertexts, nonces, AAD schemes, KEK versions, and restore permissions? Has DR been tested?
21. **Lifecycle:** Is it clear when a KEK is allowed to Encrypt/Wrap vs. Decrypt/Unwrap only, and when it may be Destroyed?
22. **Audit:** Are actor/key reference/operation/result logged without logging raw DEKs, KEKs, private keys, plaintext, or tokens?
23. **Incident response:** Are separate runbooks ready for DEK, KEK, recipient private key compromise, and KMS API abuse?
24. **Negative tests:** Are tampered EDKs, wrong tenants, wrong key versions, modified payloads/AAD, and disabled keys all rejected?
25. **External recipients:** Are RSA-OAEP/KEM public keys authenticated via trust store/PKI/pinning and updated cleanly on rotation?
26. **Non-repudiation and signatures:** Is envelope encryption kept distinct from digital signatures, with separate sender signing/verification when required by the threat model?

### Self-Check Questions

**Q1.** How does DEK encryption differ from encrypting data with a DEK?

**Answer:** Data encryption uses a **DEK** to protect the payload; DEK encryption/key wrapping uses a **KEK** or recipient public key to protect the **DEK itself**. The two layers have distinct permissions, nonces, metadata, and lifecycles.

**Q2.** Can an EDK be stored alongside payload ciphertext in the same database?

**Answer:** **Yes**, that is the standard envelope encryption pattern when the KEK is independently protected, Unwrap permissions are controlled, and metadata has integrity/context binding. Never store a plaintext DEK beside ciphertext.

**Q3.** Why must wrapping a DEK with AES-GCM use a fresh wrap nonce for each wrap under the same KEK?

**Answer:** AES-GCM forbids reusing a nonce with the same key across encryption operations. Nonce reuse under a KEK can break confidentiality and authenticity of EDKs.

**Q4.** Do AES-KW/AES-KWP require managing random 96-bit wrap nonces like AES-GCM?

**Answer:** **Not in the same way.** They are key-wrapping mechanisms with their own structure/requirements. Follow the algorithm/provider contract without misapplying AES-GCM metadata.

**Q5.** Does a KMS keeping the KEK non-exportable guarantee no DEKs appear in the JVM?

**Answer:** **No.** APIs like `GenerateDataKey`/`Decrypt` can return **plaintext DEKs** to callers. Control RAM, TTL/caches, dumps, and usage permissions.

**Q6.** A record stores only the `current-kek` alias. When the alias switches to KEK-v4, can the application always open EDKs created under KEK-v3?

**Answer:** **Not guaranteed.** A dynamic alias cannot substitute for the actual key ID/version used during wrapping. Store sufficient record/provider references to resolve historical keys.

**Q7.** Can you rewrap from KEK-v3 to KEK-v4 while keeping content ciphertext unchanged?

**Answer:** **Yes**, when the raw DEK stays unchanged and content AAD/schema does not depend on changing KEK metadata. Regenerate and atomically update the EDK and wrap metadata.

**Q8.** If a DEK was exposed, is rewrapping the old DEK under a new KEK enough to protect the ciphertext?

**Answer:** **No.** Anyone holding the DEK can still decrypt ciphertexts encrypted with that DEK. Evaluate replacing the DEK, re-encrypting, and addressing potentially collected data.

**Q9.** Does putting a request's `tenantId` in AAD replace IAM/business authorization checks?

**Answer:** **No.** AAD authenticates bytes in context but does not prove the caller has permission for that tenant/record. Obtain tenant from authenticated identity and authorize prior to Unwrap.

**Q10.** If one byte of an AES-GCM-protected EDK is altered, what should the system do?

**Answer:** **Reject the Unwrap** when the authentication tag fails; never return or use a plaintext DEK. Audit metadata appropriately and investigate if needed without logging raw keys.

**Q11.** During a KMS outage, should the service switch to a static KEK in source code?

**Answer:** **No.** That destroys protection boundaries and access controls. Use approved DR, policy-permitted bounded cache leases, or fail closed.

**Q12.** Why must KEK-v3 not be destroyed immediately after moving the alias to KEK-v4?

**Answer:** Many historical EDKs may still be protected exclusively under KEK-v3, including backups/archives. Verify dependencies, complete rewrap/migration, and test restores before destruction.

**Q13.** Is the SHA-256 digest of content ciphertext inside wrap AAD a digital signature by itself?

**Answer:** **No.** An unkeyed hash does not authenticate origin. In the example, the digest is protected through the **wrapping layer's AEAD authentication tag**; digital signatures and sender trust are separate mechanisms.

**Q14.** If a recipient public key comes from an attacker-supplied URL, does RSA-OAEP ensure only the real partner can decrypt the DEK?

**Answer:** **No.** RSA-OAEP protects for whichever public key is used; if that is the attacker's key, the attacker can decrypt. Authenticate recipient identity and public-key provenance.

**Q15.** Does a valid AES-GCM tag guarantee the record is the latest version?

**Answer:** **No.** An intact older envelope also has a valid tag. If anti-replay/rollback is required, add record revisions/sequences and policies at the storage/business tier.

**Q16.** If KMS Unwrap permissions were leaked while the KEK remained non-exportable, can incident response be skipped because key material was not exported?

**Answer:** **No.** Adversaries can use the API to open EDKs and obtain plaintext DEKs. Revoke permissions, inspect Unwrap events, identify affected records, and decide rotation/re-encryption.

## 18. Summary

**DEK encryption** is a vital pillar of envelope encryption: **payloads are encrypted with a DEK, while the DEK is protected by a KEK/recipient mechanism**. This architecture separates data access permissions from managing root/key-encryption material, shrinks incident blast radius, and supports KEK rotation without always re-encrypting payloads.

A trustworthy system must simultaneously ensure:

- **Crypto correctness:** proper key wrapping/AEAD algorithms, per-key nonce uniqueness, tag verification, and consistent metadata encoding.
- **Trust and authorization:** tenant/record/key purpose validated prior to KMS, key ID/version never replacing IAM, and trustworthy recipient public keys.
- **Lifecycle and recovery:** tracking which EDKs depend on which KEK versions, distinguishing **rewrap** from **re-encrypt**, preserving historical decryption capability, and destroying keys only after dependency/backup review.
- **Operations:** bounded lifetimes and permissions for plaintext DEKs in the JVM; KMS/HSM, auditing, caching, incident response, and DR enforced at the right boundaries.

**Core takeaway:** **Encrypting a DEK is not merely adding another layer of ciphertext.** It is an architectural design combining **key hierarchy, authenticated context, key usage permissions, and independent DEK/KEK lifecycles**. Choosing the right wrapping mechanism, storing immutable key references, enforcing accurate AAD/nonces, and controlling KMS/HSM Unwrap operations keep data protected across storage, active use, rotation, and recovery.
