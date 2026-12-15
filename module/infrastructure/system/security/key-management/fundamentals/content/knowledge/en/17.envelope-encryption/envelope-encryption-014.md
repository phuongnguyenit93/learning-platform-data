# Envelope Encryption in Object Storage: Protecting Objects with Traceable DEKs, KEKs, and Metadata

> **Chapter:** Envelope encryption  
> **Lesson:** Envelope encryption in object storage  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understand the cryptographic key lifecycle from generation, provisioning, storage, usage, rotation, to revocation and destruction; connect symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. The Problem: Encryption Is On for Objects, But Who Truly Holds the Keys?

An e-commerce platform stores millions of invoices, receipts, and images in object storage:

```text
object://prod-invoices/tenant-42/2026/11/invoice-7821.pdf
object://prod-invoices/tenant-19/2026/11/invoice-9054.pdf
```

Operations turns on the bucket's **encryption at rest** option. Yet during security review, a series of questions emerges:

- Is data encrypted **at the application before upload** or **by the object storage service after receiving plaintext**?
- Where is each object's encryption key (Data Encryption Key, **DEK**) generated, and where does it exist in plaintext?
- Which **Key Encryption Key (KEK)** protects the DEK? Does the KEK reside inside KMS/HSM or the application?
- Which metadata records **key ID, key version, algorithm, nonce, and wrapped DEK**?
- Is object download permission (`GetObject`) separated from KEK usage permission (`Decrypt`)?
- If an object is copied to another bucket/region, does the new version use the old key or a new key?
- When a KMS key is disabled/deleted, can millions of objects still be decrypted?
- Will ciphertext swapped by an attacker into another tenant's object slot be detected?
- Can the KEK be changed via **rewrap** without re-reading and rewriting huge objects?
- Do files in backups, archives, and older object versions still depend on a KEK slated for destruction?

The answers lie in understanding **envelope encryption** inside an object store with its own versioning, metadata, APIs, and IAM.

**Envelope encryption** uses a **DEK** to encrypt data and a **KEK** to protect the DEK. In object storage, there are typically at least two layers:

```text
Object plaintext --(DEK)--> Object ciphertext
DEK plaintext    --(KEK)--> Wrapped DEK
```

Object storage may run this entire flow **server-side**, or the application can encrypt payloads **prior to upload**. The two models differ critically on where plaintext appears, access permissions, metadata, rotation, and auditing.

> **Principle:** An object marked "encrypted" does not by itself prove readers of the object cannot see plaintext. Verify **who is allowed to decrypt**, **where keys are used**, and **what evidence confirms the actual data flow**.

### Learning Objectives

After this lesson, you can:

1. Describe the **DEK–KEK** architecture in object storage and the role of *wrapped DEKs*.
2. Distinguish **server-side encryption (SSE)**, **SSE with KMS**, **customer-supplied keys**, and **client-side envelope encryption**.
3. Design upload/download flows using **authenticated principals, tenant, object identity, key ID/version, and AAD**.
4. Understand AES-GCM, nonces, authentication tags, canonical metadata, envelope format versions, and object substitution/replay risks.
5. Handle **multipart/chunked uploads**, versioning, copying, replication, lifecycles, archives, and restores.
6. Distinguish **alias rotation**, **KEK rewrap**, **DEK rotation**, and **re-encryption**.
7. Read a **Java 17 AES-GCM** example simulating client-side envelope encryption and recognize its limits compared to real KMS.
8. Design `GetObject` and KMS `Decrypt` permissions with **least privilege**, defending against cross-tenant/confused-deputy attacks.
9. Build inventories, logging, tests, runbooks, and disaster recovery for encrypted objects and key hierarchies.

---

## 2. Background: How Object Storage Differs from Filesystems and Databases

Object storage typically provides:

- **Buckets/containers/namespaces** holding objects.
- **Object keys** acting as logical path-like identifiers, e.g., `tenant-42/invoice-7821.pdf`.
- **Object bodies** containing raw payload bytes.
- **Object metadata/tags** plus service-managed attributes.
- **Object version IDs** when provider versioning is enabled.
- **PUT/GET/HEAD/COPY/DELETE**, multipart uploads, or equivalent APIs.
- **IAM/bucket policies**, lifecycle/retention/replication rules, logging, and inventories per service.

Forward slashes `/` in an object key usually organize a **namespace** rather than true POSIX directories with owner/mode bits.

### 2.1. Object Identity Is More Than a "Filename"

Example:

```text
bucket         = invoices-prod
objectKey      = tenant-42/invoices/7821.pdf
objectVersion  = version-id-8a7b
tenantId       = tenant-42
```

When versioning is enabled, **two versions of the same object key** can store two completely different ciphertexts, each tied to separate DEKs/KEKs. When designing metadata/AAD, decide whether to bind **storage-assigned version IDs** or use **immutable application object IDs** generated prior to upload.

One challenge: storage-assigned object version IDs created **after PUT** cannot be known beforehand during encryption AAD computation. The solution is generating an immutable ID **in the application/registry beforehand** and saving an `applicationObjectId ↔ storageVersionId` mapping after upload; never promise to bind a version ID that does not exist yet.

### 2.2. Prefixes Are Not Security Boundaries

```text
tenant-42/
tenant-19/
```

This is a naming convention. If a backend holds bucket-wide `GetObject` rights and reads object keys straight from requests, an attacker can probe another tenant's keys.

You must:

1. Authenticate the principal.
2. Determine tenant and document read permission from a **trusted source**.
3. Resolve the object ID to bucket/key/version in a controlled way.
4. Check storage IAM and KMS/KEK permissions if applicable.
5. Ensure encryption context/AAD aligns with tenant/object.
6. Audit both object reads and decryption.

### 2.3. Object Metadata Is Not Automatically Cryptographically Authenticated

Some metadata sits outside the ciphertext. Someone with permission to alter objects/metadata can modify:

```text
keyRef
algorithm
nonce
wrappedDek
tenantId
objectId
```

unless the application format includes appropriate protection.

**An AEAD authentication tag authenticates only the ciphertext and the exact AAD fed into the algorithm**, not arbitrary attributes in metadata headers or object-store tags.

---

## 3. Envelope Encryption: Two Key Types and Two Operations

### 3.1. Data Encryption Key (DEK)

The DEK encrypts payload bytes:

```text
DEK --(AES-GCM)--> encrypted object bytes
```

A common pattern generates a **fresh random DEK per object or object version**. That helps:

- Cap how much data is exposed if one DEK leaks.
- Avoid coordinating nonces across huge numbers of objects sharing one DEK.
- Enable per-object rotation/protection.
- Isolate permissions and tracing by data domain.

Yet **not every system must use one DEK per object**. One DEK can cover a group or chunked stream under a protocol with strict usage caps and nonce management. Document that choice explicitly in the security design.

### 3.2. Key Encryption Key (KEK)

The KEK wraps or encrypts DEKs:

```text
KEK --(KMS Wrap/Encrypt)--> Wrapped DEK
```

In many architectures, KEKs live inside **KMS/HSM**, never export in plaintext, and are invoked through IAM-governed APIs.

One KEK may protect **many DEKs**, giving it a much larger blast radius than any single DEK. Manage `Decrypt/Unwrap` privileges on KEKs strictly.

### 3.3. Object Envelope Record

Conceptual format:

```json
{
  "formatVersion": 1,
  "applicationObjectId": "inv-7821-version-01",
  "tenantId": "tenant-42",
  "encryptionAlgorithm": "AES-256-GCM",
  "dekWrapping": {
    "provider": "approved-kms",
    "wrappingKeyId": "immutable-kek-id-v3",
    "wrappingAlgorithm": "provider-defined",
    "wrappedDek": "<base64url-opaque-blob>"
  },
  "objectEncryption": {
    "nonce": "<base64url-12-byte-nonce>",
    "authenticationTagLocation": "attached-to-ciphertext",
    "aadSchemaVersion": 1
  },
  "ciphertextLocation": "object://invoices-prod/.../ciphertext"
}
```

This is a **client-side application envelope example**, not a format returned uniformly by all object storage providers. Values inside `<...>` are illustrative placeholders, not real secrets.

**Never place `rawDek`, `rawKek`, private keys, or passphrases in metadata.** Neither `wrappingKeyId` nor `nonce` is secret, yet you must guard their **integrity** and tenant boundaries.

### 3.4. KEKs Can Be Symmetric or Asymmetric

Systems can wrap DEKs with:

- AES Key Wrap/KWP or properly designed AEAD schemes.
- KMS APIs operating on managed symmetric keys.
- Asymmetric encryption under a recipient public key via an approved hybrid encryption / key-transport protocol.
- Specialized HSM key-wrapping mechanisms.

**Never use an RSA private key to encrypt multi-gigabyte objects directly.** Asymmetric cryptography protects/establishes short keying material, while symmetric DEKs handle bulk payloads efficiently.

### 3.5. Why Is It Called an "Envelope"?

The DEK is the key opening the "letter inside"; the wrapped DEK is the sealed envelope protecting that key. Data can move or be copied with its envelope without exposing the DEK—provided wrapping, permissions, and metadata are sound.

However, **carrying a wrapped DEK next to ciphertext does not keep data safe if the KEK leaks** or unauthorized users can trigger KMS `Decrypt` through an over-privileged service.

---

## 4. Three Common Object Encryption Architectures

### 4.1. Server-Side Encryption Using Storage-Managed Keys

Conceptual flow:

```mermaid
sequenceDiagram
    participant App as Application
    participant Store as Object storage service
    App->>Store: PUT plaintext object over TLS
    Note over Store: Create/provision DEK, encrypt at rest
    Store-->>App: Object reference/version
    App->>Store: Authorized GET object
    Note over Store: Service decrypts per policy
    Store-->>App: Plaintext object over TLS
```

Here, the app sends plaintext to the object storage service. Storage encrypts on write and decrypts when serving `GET` according to configuration.

**Pros:** minimal app changes; key/metadata lifecycle typically automated by the provider.

**Limits:** the trust boundary includes the object storage service and principals holding `GET` rights. If your goal is **ensuring the storage service never sees plaintext**, standard SSE does not meet it.

### 4.2. Server-Side Encryption Using KMS-Managed Keys

An SSE variant enabling **customer-managed keys** in KMS:

```mermaid
sequenceDiagram
    participant App as Application
    participant Store as Object storage
    participant KMS as KMS
    App->>Store: PUT plaintext + encryption configuration
    Store->>KMS: Authorized data-key operation
    KMS-->>Store: Key material / wrapped material per API
    Note over Store: Encrypt at rest, track metadata internally
    Store-->>App: Object reference/version
    App->>Store: GET object
    Store->>KMS: Authorized decrypt/unwrap as needed
    KMS-->>Store: Data-key material per mechanism
    Store-->>App: Plaintext object
```

This diagram is **abstract**; how storage caches keys, issues DEKs, calls KMS, and records internal envelopes varies by provider.

**Strengths:** lets you enforce KMS key policies, lifecycle rules, KMS audits, and separation of duties.

**What to verify:** which principals need KMS rights, when KMS is invoked, how caching alters audit event counts, which KMS key maps to which object/version, and remember **reading an object yields plaintext** whenever storage is authorized to decrypt.

### 4.3. Client-Side Envelope Encryption

The application encrypts objects **before upload**:

```mermaid
sequenceDiagram
    participant App as Java application
    participant KMS as KMS/HSM
    participant Store as Object storage
    App->>KMS: GenerateDataKey / Encrypt DEK under KEK
    KMS-->>App: Plaintext DEK + Wrapped DEK or equivalent
    Note over App: AES-GCM encrypt object before PUT
    App->>Store: PUT ciphertext + envelope metadata
    Store-->>App: Object reference/version
    App->>Store: GET ciphertext + envelope metadata
    App->>KMS: Authorized unwrap/decrypt wrapped DEK
    KMS-->>App: Plaintext DEK when API returns it
    Note over App: AES-GCM decrypt + tag check
```

**Advantages:**

- Object store receives only **ciphertext** and never sees plaintext.
- App can bind tenant/object via AAD and control encryption formats.
- Portable across providers if metadata/protocols are carefully standardized.
- Accessing plaintext requires both downloading ciphertext and permission to unwrap the DEK.

**Trade-offs:**

- App holds plaintext DEKs in memory per API and must handle nonces/AAD/tags cleanly.
- Multipart uploads, range reads, metadata migrations, versioning, and streaming grow more complex.
- App availability depends simultaneously on KMS, metadata stores, and format compatibility.
- Bugs in code/nonces can break security even while the KEK sits inside an HSM.

### 4.4. Never Treat the Two Models as Equivalent

| Question | Server-Side Encryption | Client-Side Envelope |
|---|---|---|
| Storage receives plaintext object? | **Yes** in standard SSE models. | **No**, if properly encrypted before PUT. |
| Who manages payload encryption algorithm? | Provider/service per configuration. | Application/protocol. |
| Who generates/holds plaintext DEK during encryption? | Service per provider model. | Application or its crypto provider. |
| Where does wrapped DEK sit? | Usually inside provider-internal metadata/format. | Inside app-managed envelope sidecar/header/metadata. |
| Must app manage nonces/AAD directly? | Usually not for SSE at rest. | **Yes**, rigorously by design. |
| Does `GET` object grant plaintext directly? | Usually yes when SSE/KMS policies permit. | No without wrapped-DEK decryption, though a privileged backend can still decrypt if permitted. |
| Portable across providers? | May require provider-specific migration. | Portable if formats and key wrapping are designed properly. |
| Full KMS audit on every object GET? | Depends on key caching and service behavior. | Depends on app calls/caching; not guaranteed alone. |

---

## 5. Terminology: SSE-S3, SSE-KMS, SSE-C, and Client-Side Encryption

Several providers, especially in the Amazon S3 ecosystem, use these terms:

| Term | Conceptual Interpretation | What You Must Know |
|---|---|---|
| **SSE-S3** | Server-side encryption with storage-managed keys. | Server receives plaintext over TLS and decrypts when permitted. |
| **SSE-KMS** | Server-side encryption using policy-governed KMS keys. | Object storage permissions and KMS permissions must be designed together. |
| **DSSE-KMS** | Dual-layer server-side encryption using KMS per service behavior. | Do not assume client-side confidentiality or identical mechanisms across both layers. |
| **SSE-C** | Client sends keys to storage for server-side encrypt/decrypt per API. | Client manages/supplies the key per call; differs from client-side encrypt-before-upload. |
| **Client-side encryption** | Client encrypts payload before PUT. | App owns envelope, metadata, key lifecycle, and decryption logic. |

**Exact names and semantics depend on provider, bucket/API type, region, and service version.** Never copy API headers or assume "all object stores implement SSE-KMS identically" without verifying.

### 5.1. SSE-C Is Not Client-Side Encryption

In typical SSE-C, clients **transmit keys over TLS to the object store** so the service encrypts/decrypts server-side. The service still touches plaintext objects and raw keys inside its server boundary per API.

In client-side encryption, apps send **ciphertext**, without ever giving the object store plaintext DEKs.

### 5.2. SSE-KMS Does Not Automatically Make Data "Zero Knowledge"

If a principal can call `GetObject` and required KMS permissions evaluate to allow, object storage returns **plaintext**. Using customer-managed KEKs does not turn SSE into end-to-end encryption.

### 5.3. Can SSE and Client-Side Be Layered Together?

For example:

```text
Client encrypts plaintext -> ciphertext
Object store SSE encrypts ciphertext again at rest
```

This can satisfy distinct operational/compliance rules, yet:

- Never "double-encrypt" reflexively without weighing cost versus benefit.
- SSE does not replace client-side envelope integrity.
- Client-side encryption does not eliminate the need for storage IAM, retention, audits, and lifecycles.
- You must govern **two key/policy sets and two failure modes**.

---

## 6. Designing Client-Side Envelopes for an Object

### 6.1. Step-by-Step Upload Flow

```text
1. Authenticated principal requests storing an object for tenant T.
2. App checks write authorization and creates applicationObjectId/version.
3. App resolves KEK from registry by tenant, environment, and purpose.
4. App requests KMS to generate a DEK or safely generates one per policy.
5. App encrypts payload with AES-GCM under DEK and a unique nonce.
6. App wraps DEK under KEK via an authorized API.
7. App constructs envelope metadata: format, keyRef, wrappedDEK,
   nonce, algorithm, authenticated context, object ID/version.
8. App PUTs ciphertext + envelope metadata to object storage.
9. App records bucket/key/version/tenant/keyRefs mapping in registry.
10. App verifies write/readback/commit and logs audit; handles retries.
11. App clears plaintext keys from buffers as far as possible.
```

In many KMS services exposing `GenerateDataKey`, DEK generation and wrapping happen atomically at the provider, returning **plaintext DEK and wrapped DEK**. Other setups generate DEKs locally and call KMS `Encrypt`/`Wrap`.

### 6.2. Step-by-Step Download Flow

```text
1. Authenticate principal and check read permission on tenant T's object O.
2. Resolve O -> bucket/key/immutable storage version via trusted registry.
3. GET ciphertext + authenticated envelope metadata.
4. Validate formatVersion, allowed algorithm, expected tenant/object ID.
5. Resolve KEK/keyVersion from trusted policy/registry.
6. Call KMS to unwrap wrapped DEK with authenticated context.
7. Decrypt with DEK via AES-GCM and verify tag/AAD.
8. Release plaintext only after checks succeed for the authorized caller.
9. Audit objectId, keyRef/version, principal, and outcome.
10. Bound key lifetime/caching and best-effort clear buffers.
```

**Order matters:** verify user authorization before letting a privileged backend fetch and unwrap keys for any caller-supplied object reference.

### 6.3. Why Check Permissions Before `Decrypt`?

A backend holding broad KMS rights can accidentally act as a **confused deputy**:

```text
Client tenant-A submits objectKey belonging to tenant-B
Backend can read both tenants and calls KMS Decrypt
Backend returns tenant-B plaintext to tenant-A
```

Even with strong ciphertext encryption, faulty app authorization leaks data. AAD adds binding verification, yet **AAD cannot tell whether the caller is authorized to read**.

### 6.4. Streaming and Large Files

There is no need to load gigabytes of plaintext into heap memory at once. You can stream or chunk per protocol, provided you maintain:

- Integrity over **the whole object**, not merely per chunk.
- Unique nonces/IVs per DEK and chunk.
- Chunk index, total count/length, and object ID inside authenticated context.
- No premature release of unverified partial plaintext per your threat model.
- A manifest/commit marker ensuring whole-object completeness.
- Retries/cancellations/resumes never reusing nonces for **different content** under the same DEK.

These constraints are explored closely in the multipart section.

---

## 7. AES-GCM, Nonces, and Authentication Tags in Object Storage

### 7.1. Why Use AEAD?

AES-GCM is an example of **Authenticated Encryption with Associated Data (AEAD)**:

```text
(ciphertext, tag) = AEAD_Encrypt(DEK, nonce, plaintext, AAD)
plaintext         = AEAD_Decrypt(DEK, nonce, ciphertext, AAD, tag)
```

Decryption fails whenever ciphertext, tag, or AAD was improperly altered. That matters because object stores and metadata can be corrupted by bugs or modified by attackers with write rights.

**Never use AES-ECB** to encrypt objects. If CBC/CTR + MAC is ever required, apply strict encrypt-then-MAC with key separation; AEAD is usually simpler and safer where supported.

### 7.2. AES-GCM Nonces

A common profile uses a **96-bit (12-byte) nonce** with a 128-bit authentication tag.

- With a **fresh DEK per object**, one fresh nonce can be safely generated for that object.
- When using **the same DEK repeatedly**, never repeat a nonce under that DEK.
- In distributed/chunked uploads, manage uniqueness across every encryption operation sharing that DEK.
- Random nonces carry non-zero collision probability; high-volume usage needs caps and appropriate strategies.
- Nonces are not secrets, yet must be persisted intact.

**Repeating GCM nonces under the same key can have severe cryptographic consequences.** "Encryption at rest" will not compensate for it.

### 7.3. Authentication Tag Verification Is Mandatory

After `GET`ting ciphertext, verify the tag. JCA APIs typically throw `AEADBadTagException` on verification failure.

**Never swallow tag errors to return partial plaintext**, and never "keep trying" different nonces/keys until output looks plausible.

### 7.4. AEAD Does Not Stop Rollbacks on Its Own

If an attacker replaces current ciphertext with a **valid older version carrying matching object identity/AAD and key**, the tag still validates. This is **replay/rollback**.

To block rollbacks, add:

- Immutable application object versions/generations.
- A registry keeping protected monotonic revisions / expected versions.
- Conditional writes or object versioning paired with trusted version selection policies.
- Signed/authenticated manifests, state checkpoints, or transaction logs when threat risk warrants.
- Tamper-resistant audits/logs and forensic visibility.

**AEAD protects ciphertext integrity**, not proof that an object is *the latest valid version*.

---

## 8. AAD: Binding Ciphertext to Tenant and Object

### 8.1. What Is AAD?

**Associated Authenticated Data (AAD)** is metadata passed into AEAD authentication without itself being encrypted.

For objects, fields worth binding may include:

```text
tenantId
applicationObjectId
contentType/protocolVersion if needed
encryptionFormatVersion
purpose
immutable KEK reference
```

Example:

```text
AAD = canonicalEncode(
    "object-content-v1",
    tenantId,
    applicationObjectId,
    encryptionAlgorithm,
    wrappingKeyId
)
```

If an attacker copies ciphertext from tenant A into tenant B and the app supplies **tenant B's AAD**, AES-GCM decryption fails whenever encryption bound tenant A.

### 8.2. AAD Must Be Canonical

Wrong:

```text
tenantId + "|" + objectKey
```

if free-form inputs might contain `|`, newlines, or varying Unicode normalization forms.

Better is **length-prefixed binary encoding** or a standardized, versioned canonical format.

Illustration:

```text
AAD(v1):
  length(domain) | domain
  length(tenantId) | tenantId
  length(appObjectId) | appObjectId
  length(algorithm) | algorithm
  length(kekId) | kekId
```

Both encryption and decryption must feed **the exact same byte sequence**. Never normalize casing, reformat JSON, or reorder fields inconsistently on read.

### 8.3. Where Should Expected AAD Come From?

Never read `tenantId` blindly from object metadata and treat it as proof of the caller's tenant.

In the download flow:

1. `tenantId` is resolved from the authenticated session.
2. `applicationObjectId` comes from authorization/registry.
3. `kekId` is picked/verified via trusted mappings.
4. Object envelope metadata is checked for consistency with expected values.
5. AEAD Decrypt verifies the tag using expected AAD.

Even if an attacker alters metadata to point to a key they control, **the application must reject it at the authorization/registry tier** instead of trusting attacker-supplied metadata.

### 8.4. KMS Encryption Context

Some KMS providers support **encryption context** or **additional authenticated data** when wrapping DEKs.

Example context:

```json
{
  "tenant": "tenant-42",
  "purpose": "OBJECT_DEK",
  "applicationObjectId": "invoice-7821-v1"
}
```

Capabilities, format, and limits depend on the KMS. Many services treat encryption context as **non-secret info** visible in audit logs.

**Never put customer emails, passphrases, raw DEKs, or unnecessary PII in context.** Context binds operations, yet does not enforce authorization unless IAM/Key policies actually check it.

### 8.5. Separate AAD Domains for Wrapped DEK and Object Ciphertext

A design can define:

```text
contentAAD = canonical("object-content-v1", tenant, objectId, alg, kekRef)
wrapAAD    = canonical("dek-wrap-v1",      tenant, objectId, alg, kekRef)
```

Separating `domain` avoids purpose confusion. Because KMS APIs define their own encryption context mechanics, follow provider semantics on integration.

---

## 9. Where Should Envelope Metadata Live?

### 9.1. Three Storage Patterns

| Pattern | Example | Pros | Risks |
|---|---|---|---|
| **Object metadata** | `x-meta-envelope-*` or equivalent APIs. | Travels easily with object. | Header/size caps, copy quirks, metadata-edit semantics, integrity gaps. |
| **In-body header** | Magic bytes + envelope header + ciphertext. | Self-contained, portable across stores. | Needs safe parsers, versioned formats, harder streaming/range reads. |
| **Sidecar / manifest** | `object.enc` + `object.manifest`. | Flexible for chunked objects and multi-recipients. | Two objects can drift versions, race/partial commits, needs integrity & transactions. |

A database registry can serve as the **source of truth** linking storage IDs and key references. Never let one place claim `kek-v2` while another claims `kek-v3` without inconsistency detection.

### 9.2. Recommended Metadata Fields for Client-Side Formats

| Field | Meaning | Protection |
|---|---|---|
| `formatVersion` | Serialization/protocol version. | Parser allowlist, authenticate/bind. |
| `applicationObjectId` | Immutable logical data/version identity. | Registry and AAD. |
| `tenantId` | Verified tenant. | Server-side authorization and AAD. |
| `algorithm` | AES-256-GCM or policy-approved algorithm. | Allowlist, authenticated metadata. |
| `nonce` | 96-bit nonce for AES-GCM. | Store intact; never repeat under DEK. |
| `tag` / tag location | Authentication tag. | Verify before exposing plaintext. |
| `wrappedDek` | Wrapped key material. | AEAD/wrapping integrity and IAM. |
| `wrappingKeyId` | Immutable KEK key ID/version. | Verify against registry, not alias alone. |
| `wrapAlgorithm` | KMS-supported wrapping mechanism. | Policy allowlist, version. |
| `contextVersion` | AAD/encryption-context schema. | Canonical versioned decoding. |
| `storageVersionId` | Actual storage object version ID. | Registry, anti-rollback. |
| `plaintextLength` | Pre-encryption size where needed. | Authenticate if used in security checks. |
| `chunkManifestRef` | Manifest of parts when chunked. | Authenticate and block mixing/reordering. |

Not every field is required in every format. **What matters is having complete data for accurate decryption and authorization/integrity checks without relying on current aliases.**

### 9.3. Never Store Raw Secrets in Object Metadata

Wrong:

```json
{
  "ciphertext": "...",
  "rawDekBase64": "...",
  "kmsAccessToken": "..."
}
```

Anyone permitted to read object metadata grabs the secret and nullifies encryption.

Right in principle:

```json
{
  "ciphertext": "...",
  "encryptedDataKey": "...",
  "keyId": "immutable-key-ref",
  "algorithm": "AES-256-GCM"
}
```

Wrapped DEKs still require **KMS IAM, provider integrity, key dependency tracking, and metadata binding**—Base64 ciphertext alone is not enough.

### 9.4. Metadata Size Limits and Object Tags

Providers enforce differing limits on user metadata, HTTP headers, object tags, and mutations. Complex envelopes may fit better in **body headers** or manifests rather than user metadata headers.

Never rely on caller-editable object tags as the sole authority for `tenantId` or `authorization=true`.

---

## 10. IAM: Object Permissions and KMS Permissions Form Two Control Gates

### 10.1. Minimum Permissions Typically Required

An upload service using SSE-KMS or client-side envelopes may need:

- Write permission to the authorized bucket/key namespace.
- Permission to use the KEK to generate/wrap DEKs.
- Read/write access on the key metadata registry.
- KMS `Decrypt`/`ReEncrypt` permissions if applicable workflows run there.
- Log-append rights, never log-deletion rights.

A download service may need:

- `GetObject` / read ciphertext rights.
- KMS `Decrypt/Unwrap` on **the exact key** if using KMS-managed KEKs.
- Business permission to read that tenant's object.
- Controlled read access to metadata/manifests.

### 10.2. Illustrative Permission Matrix

| Role | Object Store | KMS/HSM | Crucial Constraints |
|---|---|---|---|
| **Object writer** | PUT within authorized tenant/prefix. | Generate/wrap DEKs within KEK scope. | No cross-tenant decrypt, no key deletion. |
| **Object reader** | GET authenticated authorized objects. | Decrypt wrapped DEKs per permissions. | Cannot arbitrarily choose KEKs/objects. |
| **Key custodian** | Usually metadata/inventory only. | Create/rotate/disable upon approval. | No default plaintext object access. |
| **Auditor** | Read-only metadata/logs. | DescribeKey / log read. | No Sign/Decrypt/Destroy. |
| **Replication service** | Copy/replicate authorized source–target. | Grants if workflow unwraps/re-encrypts. | Constrain region/account/key scope. |
| **Recovery operator** | Restore per scope/retention. | Time-bound audited/quorum recovery grants. | No standing overly broad permissions. |

### 10.3. When Can an Object Reader Decrypt?

Under **SSE-KMS**, object read access plus KMS grants under service rules can yield plaintext. Therefore **never advertise** that SSE-KMS guarantees bucket admins can read ciphertext yet are "certain" never to read plaintext across all configs; always audit policies and caller identities.

Under **client-side envelopes**, someone fetching only ciphertext without KEK access cannot decrypt. Yet a backend holding both GET and KMS Decrypt **can decrypt**—making application-level authorization essential.

### 10.4. Never Rely on Client-Supplied Prefixes

A weak API:

```text
GET /files?objectKey=tenant-b/private.pdf
```

where the backend uses broad storage privileges and returns plaintext. Prefixes look tenant-scoped yet **never replace** subject–resource–action authorization checks.

Better:

```text
Authenticated principal -> authorized applicationObjectId
Registry -> trusted bucket/key/version + approved KEK
Storage/IAM + KMS + AEAD -> plaintext only after checks
```

### 10.5. Presigned URLs and Decryption Rights

A **presigned URL** typically delegates an object-store action within expiry/conditions. Under SSE, URL holders may receive **plaintext straight from storage** if SSE/KMS behavior and the signer's permissions allow it.

Hence:

- Never assume signed URLs deliver "ciphertext only" on SSE buckets.
- Constrain expiry, HTTP method, object/version, and provider security conditions.
- Check business authorization before issuing presigned URLs.
- With client-side ciphertexts, presigned GET serves ciphertext; DEK unwrapping still demands separate controls.
- Never place raw data keys inside query strings/URLs.

---

## 11. Object Versioning: One Key Path Holds Multiple Different Envelopes

### 11.1. Versioning Alters the Key Dependency Graph

Example:

```text
invoice-7821.pdf
  version v1 -> DEK-A -> KEK-2025
  version v2 -> DEK-B -> KEK-2026
  version v3 -> DEK-C -> KEK-2026
```

A single object key retains **multiple stored versions**, each potentially referencing different DEKs/KEKs.

**Never conclude "the entire object is now encrypted under the new KEK" merely because `HEAD` on the current version shows the new key.**

### 11.2. Deleting Current Version Does Not Necessarily Delete Older Versions

Depending on the provider, delete operations may insert a delete marker or remove only a specific version, leaving historical versions/ciphertexts intact.

That affects:

- Cryptoperiods and key destruction.
- Permissions reading historical versions.
- Incident response and exposure containment.
- Retention / legal holds.
- Wrapped DEK inventories.
- Audits and data residency.

### 11.3. Binding AAD to Application Generation

When storage assigns version IDs after PUT, apps can:

```text
appObjectGenerationId = pre-allocated secure UUID / opaque ID
encrypt AAD includes appObjectGenerationId
PUT ciphertext
store returned storageVersionId
registry maps both IDs
```

Avoid including an unknown `storageVersionId` in AAD and attempting to "patch metadata" post-encryption without re-authenticating.

### 11.4. Rollback and the "Current" Pointer

An old version can carry a valid AEAD tag while no longer authorized for active serving. Systems must verify the registry's current generation or expected policy version rather than relying solely on successful `Decrypt`.

One technique is **conditional/versioned registry transactions** paired with integrity-protected event logs, tailored to anti-rollback goals.

---

## 12. Copy, Move, Rename, and Storage-Side Operations

### 12.1. Copies Do Not Always Preserve Encryption Semantics

A `COPY` operation between objects/buckets can:

- Produce a new object/version.
- Automatically apply destination SSE policies.
- Switch to a different KMS key.
- Clone or overwrite user metadata.
- Require decrypt access on source key and encrypt access on destination key.
- Conflict with client-side AAD bound to the new object ID.

**Never assume copying ciphertext to a new path stays decryptable.** Check envelopes/AAD and key references.

### 12.2. Client-Side AAD Can Intentionally Block Copying Ciphertext to Another Object ID

Suppose ciphertext was encrypted with:

```text
AAD = tenant-42 + invoice-7821-v1
```

Copying that blob to `tenant-19/invoice-9001` and applying the new AAD fails tag checks. That is **desirable** for defeating ciphertext substitution.

When implementing an intentional "duplicate file" business action, decide:

- Does the duplicate keep the **same logical object identity** or become a new object?
- Is reusing the same DEK permitted?
- Must it decrypt and re-encrypt with a fresh DEK and fresh AAD?
- Must the DEK be rewrapped under the target tenant's KEK?
- Must legal/retention metadata update?

**Byte-for-byte ciphertext copying never legitimately transfers data ownership.**

### 12.3. Object Rename Is Usually Copy + Delete

Most object stores lack POSIX-style atomic renames. A rename workflow typically copies then deletes.

Ensure:

- Intermediate/partial-failure states are handled cleanly.
- Key references and version metadata are not dropped.
- Check whether AAD depends on storage paths.
- Account for old objects/versions/backups remaining or deleted.
- Audits and authorization enforce tenant boundaries.

### 12.4. SSE Copy and Re-encryption Differ from Client-Side Rewrap

If storage executes a server-side copy under SSE-KMS, the destination ciphertext may be re-encrypted under the target key per provider rules.

However, if the payload body already holds **client-side ciphertext**, storage SSE re-encrypting the outer layer **does not alter the DEK or wrapped DEK inside the client-side envelope**. Rotating application KEKs requires rewrapping at the application layer.

---

## 13. Multipart Uploads, Chunked Objects, and Range Requests

### 13.1. Multipart Uploads Raise Nonce and Integrity Challenges

For large files, apps upload parts sequentially or in parallel:

```text
Object 12 GiB
  chunk 0
  chunk 1
  chunk 2
  ...
```

When client-side encrypting chunks independently under one DEK, each chunk requires a **unique nonce**. Unmanaged random nonces carry growing collision risk at scale; counter schemes must maintain uniqueness across retries and distributed uploaders.

### 13.2. Per-Chunk AEAD Structure

Conceptual design:

```text
One DEK per logical object generation.

For chunk i:
  nonce_i = uniqueNonce(objectGeneration, i)
  aad_i   = canonical(
      "object-chunk-v1",
      tenantId,
      objectGenerationId,
      i,
      expectedChunkCount,
      expectedPlaintextLength,
      algorithm
  )
  ciphertext_i, tag_i = AES-GCM(DEK, nonce_i, chunk_i, aad_i)
```

**Never assemble nonces via ad-hoc formulas in production.** With counter-based nonces, specify bit fields, counter width, chunk limits, uniqueness across retries/restarts, and ensure `(DEK, nonce)` never encrypts two different plaintexts.

One risk-reducing option is **a fresh DEK per upload attempt/generation**, publishing the object only once every chunk and the manifest verify cleanly.

### 13.3. Authenticated Manifests

A chunked-ciphertext manifest may record:

```json
{
  "formatVersion": 1,
  "objectGenerationId": "inv-7821-gen-04",
  "chunkCount": 3,
  "totalPlaintextBytes": 12700000,
  "chunkList": [
    {"index": 0, "cipherLength": 4000016},
    {"index": 1, "cipherLength": 4000016},
    {"index": 2, "cipherLength": 4700016}
  ],
  "wrappedDekRef": "manifest-envelope-04"
}
```

**The manifest must be authenticated**, e.g., via AEAD-bound fields or MAC/signature in a structured protocol; an unprotected JSON file lets attackers drop, duplicate, or reorder chunks.

Never assume individual chunk AEAD tags verify **whole-object chunk count and order**.

### 13.4. Mind `ETag`, Checksums, and Hashes

An object-store `ETag` is not automatically an **AES-GCM cryptographic authentication tag**, and on multipart uploads or encrypted objects often differs from plaintext MD5.

Distinguish:

- **Checksum:** detects transit/storage bit errors depending on algorithm and trust model.
- **AEAD tag/MAC/signature:** cryptographically authenticates data under key and context.
- **ETag:** provider metadata/version/concurrency token, never a substitute for AEAD integrity.
- **Content hash:** useful for dedup/integrity only once anchored under independent authentication.

### 13.5. Range GETs

When fetching byte ranges from an encrypted object:

- Whole-object AEAD generally needs processing/checking the tag across the full ciphertext for complete verification.
- Chunked AEAD lets you decrypt/verify downloaded chunks, **yet still requires a trusted manifest** validating offsets, lengths, and whole-object context.
- Never stream unverified partial plaintext beyond your threat model.
- SSE handles range semantics provider-side; do not project client-side chunking assumptions onto SSE.

---

## 14. Java 17: Client-Side Envelope Demo with AES-GCM

This example demonstrates critical properties:

- A **randomly generated 256-bit DEK** per object.
- **AES-GCM** encrypting payload using the DEK and its own nonce.
- A **demo KEK** using AES-GCM to wrap the DEK with a **different nonce** and distinct AAD domain.
- `tenantId`, `objectId`, `algorithm`, and `keyRef` bound into **canonical length-prefixed AAD**.
- Decryption receiving tenant/object/keyRef **from an authenticated/authorized source**.
- `keyRef` fixed for the demo key; no dynamic aliases.
- Tampering with ciphertext fails AEAD tag verification.
- Never prints raw DEKs/KEKs or sensitive ciphertexts into logs.

**This is an in-memory demo, NOT a real KMS.** The KEK is generated and held inside JVM memory for clarity. Production must call approved KMS/HSM APIs for wrap/unwrap with IAM, auditing, versioning, quotas, and key lifecycle controls.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class ObjectEnvelopeDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int KEY_BYTES = 32;       // AES-256
    private static final int NONCE_BYTES = 12;     // 96-bit
    private static final int GCM_TAG_BITS = 128;
    private static final String ALGORITHM = "AES-256-GCM";

    private ObjectEnvelopeDemo() {}

    // Demo structure only. Byte arrays in records are mutable.
    // Production needs defensive copies, safe serialization, and metadata auth.
    record Envelope(
            int formatVersion,
            String tenantId,
            String applicationObjectId,
            String immutableKekRef,
            byte[] wrappingNonce,
            byte[] wrappedDek,
            byte[] contentNonce,
            byte[] ciphertextAndTag) {}

    // Canonical AAD: 4-byte length + UTF-8 bytes per field.
    // Never concatenate strings using delimiters that can appear in inputs.
    static byte[] aad(String... fields) {
        try {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(bytes);
            for (String field : fields) {
                byte[] part = field.getBytes(StandardCharsets.UTF_8);
                out.writeInt(part.length);
                out.write(part);
            }
            out.flush();
            return bytes.toByteArray();
        } catch (IOException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    static byte[] freshNonce() {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        return nonce;
    }

    static byte[] encryptGcm(
            SecretKey key, byte[] nonce,
            byte[] plaintext, byte[] authenticatedData)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE,
                key, new GCMParameterSpec(GCM_TAG_BITS, nonce));
        cipher.updateAAD(authenticatedData);
        return cipher.doFinal(plaintext); // ciphertext || tag
    }

    static byte[] decryptGcm(
            SecretKey key, byte[] nonce,
            byte[] ciphertextAndTag, byte[] authenticatedData)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE,
                key, new GCMParameterSpec(GCM_TAG_BITS, nonce));
        cipher.updateAAD(authenticatedData);
        return cipher.doFinal(ciphertextAndTag); // verifies tag
    }

    static Envelope encryptObject(
            String trustedTenantId,
            String applicationObjectId,
            String immutableKekRef,
            byte[] plaintext,
            SecretKey demoKek)
            throws GeneralSecurityException {

        byte[] rawDek = new byte[KEY_BYTES];
        RNG.nextBytes(rawDek);

        try {
            SecretKey dek = new SecretKeySpec(rawDek, "AES");

            byte[] contentNonce = freshNonce();
            byte[] wrapNonce = freshNonce();

            byte[] contentAad = aad(
                    "object-content-v1", trustedTenantId,
                    applicationObjectId, ALGORITHM, immutableKekRef);
            byte[] wrapAad = aad(
                    "dek-wrap-v1", trustedTenantId,
                    applicationObjectId, ALGORITHM, immutableKekRef);

            byte[] ciphertext = encryptGcm(
                    dek, contentNonce, plaintext, contentAad);
            byte[] wrappedDek = encryptGcm(
                    demoKek, wrapNonce, rawDek, wrapAad);

            return new Envelope(
                    1, trustedTenantId, applicationObjectId,
                    immutableKekRef, wrapNonce,
                    wrappedDek, contentNonce, ciphertext);
        } finally {
            Arrays.fill(rawDek, (byte) 0); // best effort
        }
    }

    static byte[] decryptObject(
            Envelope envelope,
            String authenticatedTenantId,
            String authorizedObjectId,
            String expectedImmutableKekRef,
            SecretKey demoKek)
            throws GeneralSecurityException {

        // Expected values must come from authz/registry,
        // NOT blindly from untrusted client inputs.
        if (envelope.formatVersion() != 1
                || !envelope.tenantId().equals(authenticatedTenantId)
                || !envelope.applicationObjectId()
                        .equals(authorizedObjectId)
                || !envelope.immutableKekRef()
                        .equals(expectedImmutableKekRef)) {
            throw new SecurityException(
                    "Envelope identity/policy mismatch");
        }

        byte[] wrapAad = aad(
                "dek-wrap-v1", authenticatedTenantId,
                authorizedObjectId, ALGORITHM,
                expectedImmutableKekRef);

        byte[] rawDek = decryptGcm(
                demoKek, envelope.wrappingNonce(),
                envelope.wrappedDek(), wrapAad);

        try {
            if (rawDek.length != KEY_BYTES) {
                throw new SecurityException("Invalid DEK length");
            }

            SecretKey dek = new SecretKeySpec(rawDek, "AES");
            byte[] contentAad = aad(
                    "object-content-v1", authenticatedTenantId,
                    authorizedObjectId, ALGORITHM,
                    expectedImmutableKekRef);

            return decryptGcm(
                    dek, envelope.contentNonce(),
                    envelope.ciphertextAndTag(), contentAad);
        } finally {
            Arrays.fill(rawDek, (byte) 0); // best effort
        }
    }

    public static void main(String[] args) throws Exception {
        // DEMO: KEK generated in JVM, not a non-exportable KMS key.
        byte[] rawKek = new byte[KEY_BYTES];
        RNG.nextBytes(rawKek);
        try {
            SecretKey demoKek = new SecretKeySpec(rawKek, "AES");

            String tenant = "tenant-42";
            String objectId = "invoice-7821-gen-01";
            String kekRef = "kms-demo/immutable-key-v3";
            byte[] plaintext = "INVOICE DEMO"
                    .getBytes(StandardCharsets.UTF_8);

            Envelope env = encryptObject(
                    tenant, objectId, kekRef, plaintext, demoKek);
            byte[] recovered = decryptObject(
                    env, tenant, objectId, kekRef, demoKek);

            System.out.println("Round-trip valid: "
                    + Arrays.equals(plaintext, recovered));

            try {
                decryptObject(
                        env, "tenant-19", objectId, kekRef, demoKek);
                throw new IllegalStateException("Expected tenant denial");
            } catch (SecurityException expected) {
                System.out.println("Cross-tenant denied: true");
            }

            byte[] tampered = env.ciphertextAndTag().clone();
            tampered[0] ^= 0x01;
            Envelope bad = new Envelope(
                    env.formatVersion(), env.tenantId(),
                    env.applicationObjectId(), env.immutableKekRef(),
                    env.wrappingNonce(), env.wrappedDek(),
                    env.contentNonce(), tampered);

            try {
                decryptObject(
                        bad, tenant, objectId, kekRef, demoKek);
                throw new IllegalStateException("Expected tag failure");
            } catch (javax.crypto.AEADBadTagException expected) {
                System.out.println("Tampering detected: true");
            }
        } finally {
            Arrays.fill(rawKek, (byte) 0); // best effort
        }
    }
}
```

### 14.1. Expected Output

```text
Round-trip valid: true
Cross-tenant denied: true
Tampering detected: true
```

This is **expected output based on Java 17 logic**, not a claim of compilation/execution on every JDK/provider.

### 14.2. Which Parts Map to KMS in Production?

In the demo:

```text
encryptGcm(demoKek, wrapNonce, rawDek, wrapAad)
decryptGcm(demoKek, wrapNonce, wrappedDek, wrapAad)
```

simulate **KEK wrapping/unwrapping**. With a real KMS, swap in provider SDK calls for **Encrypt/Decrypt, Wrap/Unwrap, or GenerateDataKey**.

When doing so:

- `demoKek` **must not reside in JVM memory** if policy demands non-exportability.
- `immutableKekRef` must resolve via a trusted registry, never from client input.
- KMS key policy/IAM must enforce permissions, tenant context, and operation scope.
- Metadata/algorithms returned by KMS must be verified rather than blindly trusting user input.
- Key provenance, key versions, audits, and quotas must be managed.
- A `GenerateDataKey` API can return both plaintext DEK and wrapped DEK in one call instead of two local demo steps.

### 14.3. Limitations of the Example

- Demo holds **raw KEK and raw DEK in JVM memory**; fails non-exportable KMS/HSM requirements.
- Repeated AES-GCM wrapping under one KEK demands **nonce uniqueness and key usage caps**; real KMS providers handle wrapping natively—never adopt this snippet verbatim as a production wrapping format.
- `new SecretKeySpec(...)` can copy key bytes internally; `Arrays.fill(...)` zeroes only the local array and does not guarantee erasing copies across JVM/GC/providers.
- `Envelope` exposes mutable `byte[]`; real systems need **defensive copying**, safe serialization, and input size caps.
- Lacks object version/anti-rollback checks, duplicate-write guards, multipart support, KMS outage handling, retention, and real IAM.
- Lacks secure streaming, size bounds, DoS limits, or plaintext release guards.
- `AAD` uses length-prefix canonicalization yet lacks full schema evolution, max-length caps, normalization, and overflow checks.
- Does not encrypt/authenticate a full JSON manifest; `formatVersion`/metadata must be protocol-bound.
- This teaches **how to think**, not a ready-to-ship object encryption library.

### 14.4. How to Print Outcomes Without Printing Raw Keys

Never log key material for debugging. During testing, you may safely log:

```text
objectId
tenantId (if permitted by policy)
algorithm/formatVersion
key ID/version
round-trip true/false
authorization result
audit correlation ID
```

Never log object plaintext, DEKs, KEKs, passphrases, or wrapped data keys unnecessarily; wrapped blobs can also be sensitive metadata under your threat model and deserve access control.

---

## 15. Client-Side Multipart: Pitfalls of Retry and Resume

### 15.1. Same DEK and Nonce Must Never Encrypt Two Different Plaintexts

Suppose an uploader prepares chunk index 5 with nonce 5, then after a timeout another node retries chunk 5 with **altered content** while reusing the old `(DEK, nonce)`. In AES-GCM, that is a critical failure.

Required strategies:

- Create a **new object generation ID + fresh DEK** for any upload attempt whose content changes.
- When retrying an already-encrypted ciphertext chunk, **retransmit the exact same ciphertext bytes** rather than re-encrypting potentially altered plaintext.
- Alternatively, enforce globally unique nonces across workers and restarts.
- Seal the manifest only after all chunks finish; never expose incomplete objects.
- Verify sequence, chunk count, and total length on download.

### 15.2. Server-Side Encrypted Multipart Uploads

When storage handles SSE across multipart uploads, the service manages encryption per object under its protocol. Yet the application still needs:

- Policies enforcing required encryption settings when initiating multipart uploads.
- KMS rights covering upload parts/complete/copy per provider API.
- Checking encryption metadata upon completion.
- Cleaning up incomplete multipart uploads to avoid orphaned storage and untracked inventory.
- Never assuming every chunk uses its own DEK unless explicitly documented by the provider.

### 15.3. Incomplete Uploads and Orphaned Envelopes

If an app creates a wrapped DEK and the multipart upload then fails:

```text
KMS GenerateDataKey: success
Object multipart: incomplete
Registry: has envelope yet object is incomplete
```

Track explicit states:

```text
CREATED -> UPLOADING -> OBJECT_STORED -> VERIFIED -> ACTIVE
                    \-> FAILED / CLEANUP_PENDING
```

Never transition to `ACTIVE` before both object and envelope pass checks. Clean up orphaned uploads/envelopes per policy while preserving required audits.

### 15.4. Never Hash Plaintext as an Object Key Without Privacy Review

Content-addressed storage/deduplication can leak equality, particularly when filenames or hashes of common files can be guessed. Client-side randomized DEKs hinder dedup; **convergent encryption** brings content-guessing and cross-tenant leakage risks.

Never deploy deterministic encryption purely to save storage without a vetted threat model and protocol.

---

## 16. Rotation: Swapping KEK Differs from Swapping DEK and Renaming Aliases

### 16.1. Four Distinct Operations

| Operation | What Changes? | Can Body Ciphertext Stay Unchanged? | When Used? |
|---|---|---|---|
| **Alias cutover** | Logical name shifts to point to new KEK/key version. | Yes. | Directing subsequent calls to a new key. |
| **KEK rewrap** | Old wrapped DEK is opened and re-wrapped under new KEK. | **Yes**, while DEK stays unchanged. | KEK rotation, policy migration. |
| **DEK rotation** | Fresh DEK generated. | **No**, if data must move to the new DEK. | Leaked/weak DEK or cryptoperiod/usage limit reached. |
| **Data re-encryption** | Decrypt and re-encrypt payload. | No. | DEK rotation, algorithm/AAD migration, or policy mandate. |

**Updating a KMS alias does not prove existing DEKs were rewrapped.**

### 16.2. Rewrapping Client-Side Envelopes

```mermaid
flowchart LR
    Stored["Object ciphertext under DEK-A"] --> Keep["Keep body ciphertext unchanged"]
    Old["Wrapped DEK-A under KEK-v3"] --> Unwrap["Authorized KMS unwrap"]
    Unwrap --> Rewrap["KMS wrap DEK-A under KEK-v4"]
    Rewrap --> New["New wrapped DEK-A + immutable KEK-v4 ref"]
    Keep --> Commit["Atomic/versioned envelope metadata update"]
    New --> Commit
```

A rewrap workflow must:

1. Verify permissions, identity, object generation, and current metadata.
2. Unwrap the old DEK under the old key context.
3. Wrap **the same DEK** with the new KEK under the approved new context.
4. Confirm body ciphertext still verifies/decrypts under that DEK.
5. Update wrapping metadata via conditional/versioned writes.
6. Preserve provenance and audit both old and new key IDs.
7. Check unmigrated backups/versions/sidecars.
8. Retire the old KEK only once all relevant dependencies clear.

### 16.3. What If AAD Binds the KEK ID?

In the demo, **content AAD contained the immutable KEK ref**. When rewrapping KEK-v3 to KEK-v4, changing `kekRef` inside content AAD causes **body ciphertext tag checks to fail**.

This is an important **design trade-off**: to rewrap without re-encrypting payloads, content AAD should bind **stable identities that stay fixed across KEK rotations**, e.g.:

```text
contentAAD = canonical(
    "object-content-v1",
    tenantId,
    immutableApplicationObjectId,
    contentEncryptionAlgorithm,
    contentKeyIdOrEnvelopeId
)
```

While:

```text
wrapContext = canonical(
    "dek-wrap-v1",
    tenantId,
    immutableApplicationObjectId,
    oldOrNewKekId,
    contentKeyIdOrEnvelopeId
)
```

**Design separation between content binding and KEK binding up front.** If historical content AAD included the KEK ref as in the demo, switching KEK refs on manifests **may require recomputing tags under the DEK or re-encrypting** per protocol; never silently rewrite metadata.

> The Java snippet in Section 14 prioritized illustrating **tamper binding** by placing `kekRef` in both AADs. It is **not the optimal layout for body-independent KEK rewrap**. For large-scale object storage rewrap, keep content AAD's immutable content identity independent of KEK aliases/versions.

### 16.4. Metadata Rewrap Updates Must Be Application-Atomic

When ciphertext bodies and envelope metadata live in **two separate objects**, storage gives no automatic multi-object atomic transaction.

Techniques include:

- Immutable envelope generations plus manifest pointers in a registry.
- ETag/version conditional writes.
- Commit markers written only once body and metadata are ready.
- Canary verification across a sample cohort.
- Rollback plans retaining historical key references.
- Garbage collection running only after zero readers/backups require old generations.

### 16.5. Compromise: Is Rewrap Enough?

**If the KEK leaked:**

- An attacker holding the KEK and wrapped DEKs can unwrap those DEKs.
- Rewrapping to a new KEK cannot take back plaintext DEKs the attacker already obtained.
- Evaluate exposed ciphertexts/wrapped copies, exposure window, and issue new DEKs / re-encrypt where risk demands.

**If the raw DEK leaked:**

- Rewrap **fixes nothing**.
- Generate a fresh DEK from a trusted CSPRNG/KMS and re-encrypt data.
- Assess backups, snapshots, and attacker-held ciphertexts.

**If only policy/alias needs changing and DEKs remain safe:** rewrap is cost-effective.

---

## 17. SSE-KMS Key Rotation and Limits to Verify

### 17.1. Provider-Managed Key Rotation

A KMS can automatically rotate backing material underneath a **logical KMS key** while seamlessly decrypting historical ciphertexts.

However:

- This differs from **creating a brand-new customer-managed key resource**.
- It does not necessarily rewrite object ciphertexts.
- KMS manages internal key versions and proprietary metadata formats.
- Imported/BYOK keys often carry distinct lifecycle/rotation behavior.
- KMS `Decrypt` permissions and disabled/deleted key states remain binding.

**Study the mechanics and limits of your specific provider and key type.** Never project one single "rotation" definition across every SSE-KMS option.

### 17.2. Changing Default Bucket Encryption Does Not Rewrite Legacy Objects

Updating a bucket's default encryption config:

```text
new writes -> new default key/config
existing objects -> typically keep old encryption metadata
```

Depending on provider, migrating old objects requires copies/rewrites/batch operations or dedicated migration jobs. With object versioning enabled, inspect all versions rather than just current.

### 17.3. Server-Side Encryption Migration

An SSE migration plan typically requires:

- Object/key mapping inventory.
- Reading current encryption state and KEK refs.
- Source and destination copy/re-encrypt rights.
- Batch processing across current/noncurrent versions per scope.
- Validating checksums, versioning, and retention.
- Failure tracking and idempotent retries.
- Checking KMS audits and cost/quotas.
- Retaining old KMS keys until every dependency is resolved.

### 17.4. Key Deletion Differs from Key Disabling

Disabling a KMS key makes dependent objects temporarily unreadable; completing key deletion can render ciphertexts **permanently undecryptable**, depending on provider behavior and existing backups.

Never schedule deletion just because "rotation is enabled". Require **dependency inventory, backup/DR tests, and approvals** first.

---

## 18. Replication, Multi-Region, and Cross-Account

### 18.1. Replication Can Shift Key Dependencies

When objects replicate from region A to B:

```text
Object A ciphertext/metadata -> destination object B
Source KEK -> may differ from Destination KEK
```

Under SSE-KMS, replication typically needs grants on both source and destination KMS keys per provider rules. Under client-side envelopes, object ciphertexts may copy byte-for-byte, yet **region B's KEK/KMS endpoint** might be unreachable to unwrap.

Decide explicitly:

- Should destination keep the same wrapped DEK/key ref or rewrap to B's KEK?
- May data cross regional/data-residency borders?
- Do apps in region B hold permission to call source KMS?
- If the source region goes down, can B decrypt independently?
- Are version metadata and audits complete for replicas?

### 18.2. Never Assume Replicas Decrypt Automatically

A replica carrying ciphertext and wrapped DEK **cannot decrypt** without matching KEK, IAM, encryption context, trusted registry, and metadata.

Run DR drills in **isolation from the source region** where applicable to prove key dependencies recover cleanly.

### 18.3. Never Export Raw KEKs for DR If Policy Forbids It

"Exporting the raw KEK and copying it to region B" breaks non-exportability policies. Instead, use replication, backup, reimport, or wrapping workflows supported and approved by KMS/HSM.

### 18.4. Cross-Account Access

An account permitted to read objects does not automatically hold rights to use a KMS key in another account. Coordinate:

```text
object store resource policy
KMS key/grant policy
workload identity
tenant/application authorization
network/region constraints
audit owner
```

Adding a broad wildcard grant just to "get replication working" invites out-of-scope decryption. Run negative tests using unauthorized accounts/tenants.

---

## 19. Lifecycle, Retention, Object Lock, and Key Deletion

### 19.1. Data Retention and Cryptoperiod Are Separate Requirements

An object may need 7-year retention while a KEK or DEK has a far shorter new-write cryptoperiod.

You can:

- Stop **new encryption** under the old key.
- Retain **historical decryption** rights across retention.
- Rewrap DEKs to retire dependency on old KEKs.
- Re-encrypt if DEKs/algorithms no longer meet standards.
- Destroy keys only once zero data/evidence still needs them.

### 19.2. Object Lock / Immutability Does Not Make Keys Immortal

A retention-locked object cannot be altered or deleted by policy, yet if its KEK is destroyed, the object ciphertext sits intact yet **permanently unreadable**.

Therefore retention/legal holds demand **preserving key availability and metadata** for the required duration. "Immutable object" does not guarantee "forever decryptable".

### 19.3. Delete Markers, Archives, and Offline Restores

Cold storage tiers/archives often require asynchronous restores per provider. Once retrieved:

- Envelopes and key references must still exist.
- KMS keys must stay active/usable per policy.
- Applications must identify exact object versions/generations.
- Anti-rollback and metadata-tamper checks still apply.
- Batch exports/restore logs must never leak raw DEKs.

### 19.4. Crypto-Shredding Demands Understanding Dependencies

**Cryptographic erasure** works by destroying keys needed for decryption when all key copies and data paths meet conditions.

However:

- One KEK may cover many DEKs/objects; destroying a KEK creates huge blast radius.
- A DEK may be wrapped under multiple KEKs/recipients.
- Backups or caches may preserve raw/wrapped keys.
- If plaintext copies exist elsewhere, key destruction leaves those copies intact.

**Never use key destruction as an "object delete" shortcut without analyzing key hierarchies and retention/legal holds.**

---

## 20. Backups and Disaster Recovery for Encrypted Objects

### 20.1. "Backing Up Ciphertext" Is Not Enough

A sound backup requires:

```text
Object ciphertexts / versions
Envelope metadata / manifests
Wrapped DEKs / wrapping algorithms
KEK identifiers and key versions
KMS/HSM availability or approved recovery paths
Tenant/object trusted registry
IAM policies and approvals
Protocol/schema versions
Audit and retention constraints
```

Losing any critical component can make objects unrecoverable even while ciphertexts remain intact.

### 20.2. Restore Drills

A drill should:

1. Sample objects spanning tenants, key versions, and storage tiers.
2. Restore ciphertexts, metadata, and object version references.
3. Verify appropriate principal/tenant and KMS rights.
4. Unwrap DEKs under matching KEK versions.
5. AEAD-decrypt and verify tags/AAD.
6. Confirm plaintext checksums/semantic consistency per test procedures.
7. Verify audits and cross-tenant negative cases.
8. Ensure drills never roll active aliases/permissions back to unsafe states.

### 20.3. Recovery Must Never Bypass Authorization

When SREs hit decrypt errors, never hand an `admin` account holding `KMS Decrypt *` batch dumps to "fix it fast".

Runbooks should enforce:

- Time-bound, approved emergency access.
- Narrowly scoped object/version/tenant targets.
- Audit trails and post-incident reviews.
- Data minimization restricting plaintext exports.
- Immediate revocation upon completion.

### 20.4. Replication and RPO/RTO

RPO/RTO holds meaning only when the **key hierarchy** recovers alongside data. Replicas may sync ciphertexts yet still lack permissions or key material to decrypt.

Measure RTO up to **end-to-end decryption success**, not merely object copy counts.

---

## 21. Auditing and Abuse Detection in Object Encryption

### 21.1. Two Key Log Sources

**Object-store audit:**

```text
PUT/GET/COPY/DELETE
object key/version reference
principal/account/region
encryption configuration metadata
result, timestamp, correlation ID
```

**KMS/HSM audit:**

```text
GenerateDataKey/Encrypt/Decrypt/ReEncrypt/Rotate/Disable
key ID/version, principal, encryption context (where recorded)
result, timestamp, correlation ID
```

Pair both with **application authorization audits** showing *who held business permission to read each object*.

### 21.2. KMS Logs Do Not Necessarily Match Every Object GET 1:1

Providers may cache DEKs, use bucket-level intermediate keys, or optimize backend calls to cut KMS API volume. Client-side caches behave similarly.

Never equate **KMS `Decrypt` call counts with how many times an object was read or decrypted** without understanding caching semantics.

Maintain dedicated object-access logs and app-level audits, especially to detect mass downloads.

### 21.3. Never Log Sensitive Data

Avoid logging:

```text
plaintext DEK/KEK
raw object contents
customer PII
private keys/passwords
full wrapped key blobs when unnecessary
```

Because encryption contexts can surface in logs, populate them with opaque tenant/object IDs and restrict sensitive metadata.

### 21.4. Recommended Alerts

- Spikes in KMS `Decrypt` or calls from unapproved workloads.
- Bucket policy / key policy edits outside change windows.
- Object uploads failing encryption policies.
- Copies/replications targeting unapproved buckets, regions, or accounts.
- Object metadata drift or invalid wrapped DEK references.
- KEKs nearing disable/delete while dependencies persist.
- Object versions referencing retired algorithms/keys against policy.
- Unauthorized cross-tenant decrypt attempts.
- Broken audit pipelines or failed restore tests.

---

## 22. Key Inventory for Envelope Encryption in Object Storage

### 22.1. One KEK – Many DEKs – Many Object Versions

```mermaid
flowchart TB
    K["KMS KEK immutable ID/version"] --> DA["Wrapped DEK-A"]
    K --> DB["Wrapped DEK-B"]
    K --> DC["Wrapped DEK-C"]
    DA --> OA["Tenant-A Object-X version 1"]
    DB --> OB["Tenant-A Object-X version 2"]
    DC --> OC["Tenant-B Object-Y version 1"]
```

This diagram illustrates dependency graphs only; in practice isolate tenant keys whenever policy requires rather than assuming tenant A and B share one KEK.

### 22.2. Recommended Governance Schema

| Field | Role |
|---|---|
| `applicationObjectId`, `generationId` | Immutable identity of protected content. |
| `bucket`, `objectKey`, `storageVersionId` | Physical locator; access controlled separately. |
| `tenantId`, `owner` | Trust boundary and accountability. |
| `encryptionModel` | SERVER_SIDE_KMS / CLIENT_SIDE_ENVELOPE / OTHER. |
| `encryptionAlgorithm`, `formatVersion` | Payload protection protocol. |
| `dekId`, `wrappedDekRef` | DEK identity/wrapper locator; holds no raw keys. |
| `kekId`, `kekVersion`, `providerRef` | Dependency and KEK origin. |
| `encryptionContextSchema` | Canonical AAD/context version. |
| `nonceStrategy`, `chunkManifestRef` | AEAD/chunking structure. |
| `lifecycleState`, `storageTier` | ACTIVE/ARCHIVED/RETIRED/DELETED... |
| `createdAt`, `rotateBy`, `retentionUntil` | Key/data lifecycle dates. |
| `replicationStatus`, `restoreTestAt` | DR/availability posture. |
| `policyVersion`, `lastVerifiedAt` | Compliance evidence. |

### 22.3. Without Complete Inventory, Safe KEK Deletion Is Hard

If one KEK guards 80 million wrapped DEKs, how can you prove all migrated before deleting it?

Build:

```text
KEK version -> wrapped DEK references
DEK reference -> object versions/chunks
object version -> tenant/region/retention status
```

Keep it updated via events plus periodic reconciliation rather than sampling `HEAD` on latest versions alone.

### 22.4. "UNKNOWN" Is a Valid State

If an archived object batch cannot currently be scanned to check metadata:

```text
inventoryStatus = UNKNOWN
reason = archive-not-available-for-scanning
```

Never report everything as migrated/passed. Plan recovery/re-evaluation before disabling/deleting the KEK.

---

## 23. Object-Level Policies: Policy-as-Code Example

This is an **illustrative** policy catalog, not active YAML syntax for S3/GCS/Azure or a specific policy engine.

```yaml
policyId: object-envelope-baseline
version: 1

scope:
  environments: [prod]
  dataClasses: [CONFIDENTIAL, RESTRICTED]

requirements:
  - id: OBJ-ENC-01
    rule: Every stored object must use approved encryption.
    controlIds: [STORAGE-ENCRYPTION-GATE, OBJECT-INVENTORY]

  - id: OBJ-KMS-01
    rule: KEK must be approved and scoped by tenant/purpose.
    controlIds: [KMS-IAM-LEAST-PRIVILEGE, TENANT-AUTHZ]

  - id: OBJ-AEAD-01
    rule: Client-side ciphertext must bind object identity.
    controlIds: [AAD-CANONICAL-GUARD, AUTH-TAG-VERIFY]

  - id: OBJ-LIFE-01
    rule: Key destruction must account for historic versions.
    controlIds: [KEK-DEPENDENCY-GATE, DR-RESTORE-TEST]

controls:
  - id: STORAGE-ENCRYPTION-GATE
    enforcement: storage-policy-and-provisioning
    expected: deny-plaintext-at-rest-write
    evidence: bucket-policy-and-negative-test

  - id: KMS-IAM-LEAST-PRIVILEGE
    enforcement: kms-key-policy
    expected: unauthorized-kek-decrypt-is-denied
    evidence: kms-policy-snapshot-and-test

  - id: TENANT-AUTHZ
    enforcement: application-service
    expected: cross-tenant-object-decrypt-denied
    evidence: integration-test

  - id: AUTH-TAG-VERIFY
    enforcement: application-crypto-library
    expected: tampered-object-rejected
    evidence: aead-negative-test

  - id: KEK-DEPENDENCY-GATE
    enforcement: key-lifecycle-workflow
    expected: cannot-delete-kek-with-dependencies
    evidence: dependency-scan-and-approval
```

### 23.1. A Written Policy Does Not Guarantee Control Enforcement

A bucket policy reading "SSE required" does not prove:

- Every legacy object uses the new key.
- Replicas/backups match encryption policies.
- Writers have no bypass into another bucket.
- All KMS grants are tightly scoped.
- Client-side envelopes enforce safe AAD/nonces/tags.

Back policies with admission/negative tests, runtime audits, and real reconciliation.

### 23.2. Multi-Layer Enforcement

```text
CI/IaC gate -> bucket encryption defaults and IAM
Object PUT API -> reject unauthorized data placement
App authorization -> subject/tenant/object binding
KMS/HSM -> key operations and key state
Crypto library -> AEAD and AAD verification
Inventory -> dependency and drift checks
Monitoring -> abuse and lifecycle alerts
```

Placing controls at every boundary eliminates "compliant on paper, vulnerable in code".

---

## 24. Failure Modes: Common Mistakes in Object Encryption

| Error | Impact | Control |
|---|---|---|
| Enabling SSE on bucket while legacy objects stay unmigrated | Inconsistent encryption posture. | Scan versions/object inventory. |
| Using object key/prefix as sole authorization | Cross-tenant data leak. | Authenticated principal + registry. |
| Storing current alias for old ciphertexts | Cannot locate exact historical key version. | Immutable key ID/version. |
| Disabling/deleting KMS key prematurely | Large object sets become undecryptable. | Dependency gates and DR drills. |
| Storing raw DEK next to ciphertext | Defeats envelope protection. | Store wrapped DEKs only. |
| Repeating AEAD nonces under the same DEK | Breaks confidentiality/integrity. | Nonce strategies, caps, per-object DEKs. |
| Omitting tenant/object from AAD | Ciphertext substitution / wrong-context usage. | Canonical AAD and trusted IDs. |
| Modifying unauthenticated metadata | Wrong KEK/algorithm/tenant selected. | Policy allowlists, binding, manifest integrity. |
| Checking per-chunk tags without a manifest | Adding/dropping/reordering chunks succeeds. | Authenticated manifest/sequence/length. |
| Retrying multipart part with same `(DEK,nonce)` and different plaintext | GCM nonce reuse. | Immutable attempt/generation or fresh DEK. |
| Substituting ETag for AEAD tag | Lacks true cryptographic authentication. | AEAD verification. |
| Assuming SSE presigned GET serves ciphertext only | URL holder can obtain plaintext. | Check provider semantics and authorization. |
| Copying to tenant B while retaining A's AAD | Decrypt fails or broken ownership. | Business copy workflow / re-encryption. |
| Replicating without destination KEK | DR object exists yet cannot be read. | Approved key replication/wrapping. |
| Caching plaintext DEKs too long in app | Large blast radius on process compromise. | TTL/caps, memory hygiene, IAM. |
| Granting overly broad KMS Decrypt | Confused deputy / mass decrypt. | Scoped IAM, tenant authz, auditing. |
| Skipping object access logs because KMS audits exist | Misses cached GET traffic. | Separate object/application audits. |
| Losing sidecar wrapped DEK | Ciphertext permanently undecryptable. | Versioned manifests/backups. |
| Destroying KEK on Object Lock objects | Retained objects become unreadable. | Retention-aware key lifecycle. |
| Rewrapping an already-leaked DEK | Fails to contain compromise. | DEK rotation + re-encryption. |
| Encrypting at rest while omitting TLS | Plaintext leaks in transit. | TLS plus identity/authz. |
| Encrypting objects while malware reads plaintext via valid APIs | Encryption cannot block authorized misuse. | Least privilege, anomaly detection, workload hardening. |

---

## 25. Functional, Security, and Operational Testing

### 25.1. Functional Tests

- Upload/download round-trip restores exact plaintext.
- Envelope encryption format/version decodes accurately.
- Wrapped DEK unwraps with the matching KEK key/version.
- AEAD tag verifies; corrupted tag fails.
- Large/chunked objects reassemble cleanly.
- Current and historical object versions read per policy.
- Copy/migration/replication retain exact key references.
- Deletes/restores preserve required metadata.

### 25.2. Negative Security Tests

| Test ID | Scenario | Expected |
|---|---|---|
| `T-OBJ-01` | Tenant A requests GET on tenant B's object. | DENY before decryption. |
| `T-KMS-01` | Unauthorized workload calls KMS unwrap on KEK. | KMS DENY + audit. |
| `T-AEAD-01` | Flip one byte in ciphertext. | AEAD tag fails. |
| `T-AEAD-02` | Alter tenant/object identity in envelope. | Context mismatch / tag fails. |
| `T-META-01` | Point `wrappingKeyId` to another key. | Registry/policy deny or wrap auth fails. |
| `T-VERSION-01` | Replay valid old ciphertext under same logical object. | Anti-rollback rejects stale version. |
| `T-NONCE-01` | Retry chunk with reused nonce and different content. | Implementation prevents nonce collision. |
| `T-MULTI-01` | Drop/reorder chunks. | Manifest verification fails. |
| `T-COPY-01` | Copy ciphertext to another tenant without migrating policy. | Deny / decrypt fails. |
| `T-IAM-01` | Grant policy-violating wildcard KMS Decrypt. | CI/admission/drift alert fires. |
| `T-ROT-01` | Attempt deleting old KEK with live dependencies. | Workflow blocks deletion. |
| `T-DR-01` | Restore in a region lacking source KMS. | Recovery path + decrypt/verify pass. |
| `T-PUT-01` | Upload omitting mandatory encryption config. | Storage or app policy rejects. |
| `T-LOG-01` | Crash/error during Decrypt. | Zero raw DEKs/plaintext in logs. |

### 25.3. Test Without Exposing Real Data

Never feed real customer objects into decrypt, error, or logging tests without authorization and strict controls. Use synthetic fixtures, test keys, and isolated test buckets.

For negative KEK-deletion tests, **never destroy production keys** to prove a workflow gate. Test gates via simulation or dependency-free test keys under a safe runbook.

### 25.4. Resilience Testing

Simulate:

- KMS timeouts/throttling.
- Object upload succeeds yet registry commit fails.
- Registry returns stale key mapping post-rotation.
- Incomplete multipart upload.
- Corrupted wrapped DEK/metadata.
- Decryption from backups/snapshots.
- Region failover and revoked KMS permissions.
- Newer app deploy lacking support for legacy envelope formats.

Aim to **fail safely**, never falling back to plaintext uploads or hard-coded emergency KEKs when KMS is down.

---

## 26. Case Study: Multi-Tenant Document Vault on Object Storage

### 26.1. Background

A SaaS managing business documents for enterprises:

- Runs Java 17 `Invoice API` and `Document Worker`.
- Separate object namespace and authorization per tenant.
- KMS/HSM protecting KEKs.
- Object storage with versioning and retention enabled.
- Some customers demand client-side encryption so storage never sees plaintext.
- Involves batch exports, multipart uploads, replication, and DR.

### 26.2. Architectural Decisions

**Standard-tier data:** SSE-KMS using customer-managed KMS keys, bucket policies, and IAM.

**High-sensitivity data:** client-side AES-GCM envelopes per object generation with KEKs in KMS; storage-level SSE may stay enabled for compliance if permitted.

**Never claim client-side encryption automatically gives end-to-end security** if `Invoice API` still holds KMS Decrypt and handles plaintext. Document who can view plaintext, including backend operators.

### 26.3. High-Sensitivity Upload Path

```mermaid
flowchart TD
    Req["Tenant request authenticated"] --> Auth["Authorization: object create"]
    Auth --> ID["Allocate appObjectGenerationId"]
    ID --> KMS["GenerateDataKey / Wrap under approved KEK"]
    KMS --> Encrypt["AES-GCM encrypt + canonical AAD"]
    Encrypt --> Put["PUT ciphertext + envelope metadata"]
    Put --> Verify["Readback/commit/version mapping"]
    Verify --> Audit["Audit + key inventory link"]
```

KMS keys are resolved from tenant policy rather than raw client-supplied ARNs/key URIs.

### 26.4. Download Path

```mermaid
flowchart TD
    Get["Authenticated GET app object ID"] --> Auth["Authorize tenant + object version"]
    Auth --> Reg["Trusted registry resolve bucket/key/KEK"]
    Reg --> Download["GET ciphertext + manifest"]
    Download --> Check["Validate envelope format/context"]
    Check --> KMS["Authorized unwrap via KMS"]
    KMS --> AEAD["AES-GCM verify tag + decrypt"]
    AEAD --> Deliver["Return plaintext to authorized caller"]
```

If envelope metadata claims `tenantId=tenant-19` while the principal belongs to `tenant-42`, deny immediately without guessing keys.

### 26.5. Rotation Plan

1. Provision KEK-v4 from an approved source.
2. Validate IAM/metadata and workload rights.
3. Point new object generations to KEK-v4.
4. Rewrap legacy DEKs per dependency inventory if policy demands.
5. Keep **content AAD independent of KEK refs** if rewrap without re-encryption is required.
6. Cover all object versions, archived objects, and replicas.
7. Canary decrypt/verify before batch scaling.
8. Test restoring backups.
9. Retire KEK-v3 only once mandatory dependencies clear.

### 26.6. Illustrative Incident

An operator misconfigures a bucket policy so another service account reads objects belonging to another tenant. Under SSE-KMS, if that account also has matching KMS rights, data leaks in plaintext.

Under client-side envelopes, object GET yields only ciphertext **as long as that service lacks unwrap access**; yet if KMS grants are broad or app authz is flawed, ciphertexts can still be decrypted.

**Lesson:** object policies, KMS policies, and application authorization are **layers that must all work together**.

### 26.7. Responsibility Matrix

| Role | Core Responsibilities |
|---|---|
| **Application owner** | Tenant authorization, AAD/schemas, encrypt/decrypt code, object generation IDs. |
| **Platform/storage owner** | Bucket policies, SSE baselines, versioning, replication, lifecycle. |
| **Key custodian** | KEK creation, policies, rotation, deletion gates, HSM/KMS provenance. |
| **Security operations** | KMS/object anomaly detection, incident response, auditing. |
| **Data governance** | Retention/legal holds and data handling rules. |
| **SRE/DR** | Restoring encrypted objects + envelopes + key hierarchy within RTO/RPO. |

---

## 27. Production Checklist: Envelope Encryption in Object Storage

### Architecture and Threat Model

- [ ] Distinguish SSE vs. client-side encryption, documenting who sees plaintext.
- [ ] Identify tenants, object generations, data classifications, and permitted principals.
- [ ] Ensure DEKs/KEKs have scoped purposes, key IDs/versions, and bounded blast radius.
- [ ] Store KEKs inside KMS/HSM or an approved boundary.
- [ ] Never equate KMS-managed keys with zero-knowledge guarantees.
- [ ] Never use dynamic aliases instead of immutable key references on legacy data.

### Encryption and Metadata

- [ ] Use policy-approved AEAD algorithms; avoid ECB.
- [ ] Enforce nonce uniqueness, key usage limits, and tag verification.
- [ ] Use canonical, versioned AAD binding tenant/object from trusted contexts.
- [ ] Store wrapped DEK, algorithm, version, and exact key refs in metadata/manifests.
- [ ] Keep zero raw DEKs/KEKs out of object metadata, logs, CI, or backups.
- [ ] Implement serialization/version policies resisting algorithm downgrades.
- [ ] Add anti-rollback checks when "latest version" guarantees matter.
- [ ] Authenticate manifests, ordering, and lengths for chunked encryption.
- [ ] Design stable content AAD if KEK rewrap must stay independent of payload ciphertext.

### IAM and Operations

- [ ] Enforce least privilege on both object-store policies and KMS grants.
- [ ] Check tenant/object/version authorization in apps before decrypting.
- [ ] Block clients from picking arbitrary KEKs/KMS key resources.
- [ ] Never misinterpret SSE presigned URLs as ciphertext-only delivery.
- [ ] Audit object access, KMS operations, app authorization, and correlation IDs.
- [ ] Alert on policy drift, mass decryption, and abnormal copies/replication.
- [ ] Never fall back to plaintext uploads during KMS failures.
- [ ] Verify actual provider KMS caching and audit logging behavior.

### Lifecycle and Availability

- [ ] Maintain inventory linking KEK versions → wrapped DEKs → object versions.
- [ ] Distinguish alias rotation, KEK rewrap, DEK rotation, and re-encryption.
- [ ] Ensure copy/rename/replication preserve compatible metadata/contexts.
- [ ] Never mistake bucket default encryption changes for migrating existing objects.
- [ ] Test multipart timeouts, retries, incomplete uploads, and cleanup.
- [ ] Enforce versioning/lifecycle/retention-aware deletion gates on KEKs.
- [ ] Ensure backups contain ciphertexts, envelopes, key refs, and recovery paths.
- [ ] Prove decrypt/verify across historical objects during DR drills.
- [ ] Block KEK destruction while unaddressed object/backup dependencies remain.

### Testing and Governance

- [ ] Run negative tests: cross-tenant, wrong AAD, tampering, version rollback, wrong KEK.
- [ ] Document key owners, `policyVersion`, cryptoperiods, and audit evidence.
- [ ] Enforce time-bound exceptions where legacy algorithms/keys remain.
- [ ] Track unknown/orphaned wrapped DEKs and rewrap progress metrics.
- [ ] Never report "100% encrypted" without scanning full scope and versions.
- [ ] Prepare runbooks for DEK/KEK leaks, KMS outages, metadata loss, and accidental key deletion.

---

## 28. Self-Check Questions

**Question 1.** Why doesn't SSE-KMS mean the object store never sees plaintext?

**Hint:** Server-side encryption typically receives plaintext over TLS and encrypts on write; authorized `GET` requests can return plaintext.

**Question 2.** Why can client-side envelopes separate object `GET` access from plaintext read access?

**Hint:** Object storage holds ciphertext; reading plaintext additionally requires KEK unwrapping and application authorization to obtain the DEK.

**Question 3.** Should wrapped DEKs be stored alongside ciphertext?

**Hint:** Yes under envelope design, while never storing raw DEKs; wrapping integrity, key references, and IAM remain critical.

**Question 4.** Why isn't object key `tenant-b/...` enough to prevent tenant A from reading data?

**Hint:** Prefixes are just names. Backends must authenticate principals and verify permissions on the actual resource.

**Question 5.** If tenant A's ciphertext is copied to tenant B, how can AEAD help?

**Hint:** AAD binding tenant/object causes decryption under tenant B's expected context to fail; app authorization remains mandatory.

**Question 6.** Why is AES-GCM nonce reuse dangerous in multipart uploads?

**Hint:** Encrypting two distinct plaintexts under the same `(DEK, nonce)` breaks confidentiality and integrity.

**Question 7.** Is object storage `ETag` always an AES-GCM authentication tag?

**Hint:** No. ETags depend on provider/operation and never replace AEAD verification.

**Question 8.** A key alias switches from KEK-v3 to KEK-v4. Are existing objects automatically rewrapped?

**Hint:** Not by default. You need inventories and migrations aligned with SSE vs. client-side semantics.

**Question 9.** Why does putting KEK ID in content AAD make rewrap harder?

**Hint:** Updating KEK ref changes ciphertext AAD, causing existing tags to fail verification against the new AAD. Keep content binding independent of KEKs if rewrapping without re-encryption.

**Question 10.** Why doesn't rotating a KEK fix a leaked DEK?

**Hint:** Attackers holding the old raw DEK can still decrypt ciphertexts; generate new DEKs and re-encrypt affected scopes.

**Question 11.** An old object version has a valid AEAD tag. Is it guaranteed to be the latest version?

**Hint:** No. You need trusted registries, monotonic versions, or anti-rollback logic.

**Question 12.** On a versioned bucket, what must be checked before destroying a KEK?

**Hint:** Every object version, replica, archive, wrapped DEK, and backup dependency.

**Question 13.** Why can a presigned GET URL under SSE-KMS return plaintext?

**Hint:** Storage serves decrypted objects per the signer's authority and provider rules; signed URLs are not ciphertext-only by default.

**Question 14.** If client-side encryption and SSE are layered together, is SSE KMS auditing sufficient to track app decryption?

**Hint:** No. Both layers use different keys/operations and caching; dedicated application auditing is needed.

**Question 15.** Why doesn't copying object ciphertext to a DR region guarantee readability?

**Hint:** You also need matching KEKs/key versions, IAM, context, and manifests; region B might lack access to source KMS.

**Question 16.** If a chunk manifest is reordered, do per-chunk tags catch it automatically?

**Hint:** Only if index/order/length sit in authenticated context or the manifest itself is authenticated—never automatically.

**Question 17.** Should storage-assigned version IDs be put directly into AAD before PUT?

**Hint:** Provider-assigned IDs usually aren't known before upload; instead allocate an application generation ID beforehand and map both in a registry.

**Question 18.** Why is destroying a KEK to "delete an object" risky?

**Hint:** One KEK can protect many other DEKs/objects, including retained or legal-hold data.

**Question 19.** KMS `GenerateDataKey` returns plaintext DEKs to Java. What trust boundary does that affect?

**Hint:** Plaintext DEKs enter application memory even while KEKs stay inside HSM/KMS, demanding memory, identity, and logging controls.

**Question 20.** If an encryption policy scanner cannot inspect an archive tier, can it mark all objects PASS?

**Hint:** No. Unverified tiers must be flagged `UNKNOWN` with a reconciliation plan.

---

## 29. Summary

**Envelope encryption in object storage** separates **payload encryption keys (DEKs)** from **DEK-protecting keys (KEKs)** so large data can be stored and managed with clear access boundaries and lifecycles.

Implementation options include:

- **Server-side:** object store receives plaintext, encrypts on write, decrypts on GET per provider/IAM.
- **Server-side with KMS:** links object store permissions to KMS-protected KEKs and operations.
- **Client-side:** apps encrypt prior to upload, own envelopes/nonces/AAD, and unwrap via KMS on download.

Key takeaways:

1. **SSE-KMS is not automatically end-to-end or zero-knowledge encryption.**
2. **Object access + KMS permissions + application authorization** must all be enforced simultaneously.
3. **Per-object/version DEKs and immutable KEK references** aid traceability, constrain blast radius, and enable rotation.
4. **AEAD, nonces, AAD, and authenticated manifests** govern integrity, especially for multi-tenant and multipart workloads.
5. **A valid AEAD tag does not prove an object is the latest version**; enforce anti-rollback state where required.
6. **Copy, versioning, replication, and archiving** introduce extra key dependencies and metadata drift risks.
7. **Alias rotation, KEK rewrap, DEK rotation, and data re-encryption** are four distinct operations.
8. **Deleting KMS/HSM keys can make all dependent objects permanently unreadable**; enforce dependency gates and DR drills.
9. **Wrapped DEKs cannot fix leaked DEKs**; incident response must address raw key exposure and copied data.
10. **Audits and inventories must cover object actions, KMS actions, and actual ciphertext lifecycles** rather than trusting an "encrypted" badge.

A sound design protects **not merely object bytes**, but **the full relationship among tenant, data version, DEK, KEK, access permissions, metadata, and recoverability** throughout the cryptographic key lifecycle.

### References

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key hierarchy, cryptoperiods, lifecycle, and usage permissions.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — key management architecture and protection duties.
- **NIST SP 800-38D**, *Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and GMAC* — AES-GCM, nonces, and AEAD.
- **NIST SP 800-38F**, *Recommendation for Block Cipher Modes of Operation: Methods for Key Wrapping* — AES Key Wrap/KWP mechanisms.
- **RFC 3394** and **RFC 5649** — AES Key Wrap and AES Key Wrap with Padding.
- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — security rules for cryptographic modules storing and operating on keys.
- **AWS S3 documentation**, *Server-Side Encryption / SSE-S3 / SSE-KMS / SSE-C / DSSE-KMS* — SSE service API models.
- **Google Cloud Storage documentation**, *Encryption options and customer-managed keys* — SSE/CMEK examples across another platform.
- **Azure Blob Storage documentation**, *Encryption at rest and customer-managed keys* — blob storage and key management.
- **Java SE 17 JCA/JCE documentation**, `Cipher`, `GCMParameterSpec`, `SecretKeySpec`, `SecureRandom` — platform APIs and provider limits.
- **OWASP Key Management Cheat Sheet** — DEK/KEK, key usage, access policies, rotation, and auditing.
- **OWASP Cryptographic Storage Cheat Sheet** — authenticated encryption, key separation, and storage threats.
- **OWASP Secrets Management Cheat Sheet** — IAM, secret lifecycles, and protecting key material.
