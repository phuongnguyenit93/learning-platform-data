# Separating KEK from DEK: Key Hierarchy Principles in Envelope Encryption

## 1. Why Not Use One Key for Everything?

Suppose a Java system stores 20 million records in a database. The simplest initial implementation seems straightforward: put an **AES key** in an environment variable and use that single key to encrypt every record. Yet as soon as you need to rotate the key, a cascade of problems hits:

- Changing the key requires reading, decrypting, and re-encrypting all data—consuming time, bandwidth, and risking downtime.
- If a single application server is compromised and leaks the raw key, an attacker can decrypt every copied ciphertext.
- The key gets replicated across services, deployments, backup jobs, and environments, making it hard to know who holds a copy.
- IAM policies can only grant or revoke access to one shared secret, making it difficult to separate **key protection rights** from **data read rights**.
- You cannot easily manage distinct customers, records, batches, and retention lifecycles.
- Revoking decryption for one subset of data by altering the shared key impacts unrelated subsets.

**Envelope encryption** addresses these problems by splitting keys into multiple tiers. The core of this lesson is **separating KEK from DEK**:

- **DEK — Data Encryption Key:** key used to encrypt/decrypt **actual data**.
- **KEK — Key Encryption Key:** key used to **encrypt/wrap** the DEK and recover the DEK via **unwrap** inside an approved mechanism.

Data is encrypted with the DEK; the DEK itself is protected by the KEK. The KEK is typically managed in a **KMS/HSM** or a key management system with higher protection. A DEK can be dedicated per record, object, file, or batch according to your threat model.

**Key message:** Separating KEK from DEK is not "using two algorithms to be fancier." It is a **separation-of-duties hierarchy** decision that minimizes how many places store high-value keys, enforces access boundaries, supports rotating the key-protection layer, and tracks data dependencies.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this connects **symmetric cryptography, KMS/HSM, key classification, key lifecycle, IAM, auditing, backups, rotation, and incident response**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of **DEK**, **KEK**, wrapped DEK, and **envelope**.
2. Diagram the **write/encrypt** and **read/decrypt** flows and identify where raw DEKs may exist.
3. Distinguish **DEK encryption** from **KEK wrapping**, **KEK rotation**, **rewrap**, and **re-encrypt**.
4. Choose DEK granularity by record, object, tenant, or batch and articulate the trade-offs.
5. Explain why **a non-exportable KEK can still be abused via KMS Decrypt/Unwrap APIs**.
6. Design metadata containing **key ID/version, wrapped DEK, nonce, tag, AAD, encryption context, and schema version**.
7. Identify incidents such as **key reuse, GCM nonce reuse, cross-tenant decryption, premature key deletion, and overly broad IAM permissions**.
8. Understand strategies for **KMS/HSM grants, key custody, approvals, auditing, and recovery**.
9. Read a **Java 17** example using AES-GCM with two independent keys and test **rewrapping without altering data ciphertext**.
10. Build an inspection checklist for envelope encryption architectures and conduct risk self-assessments.

## 2. Glossary: Never Confuse the Data Layer with the Key Layer

| Term | Function | Secret Material? | Typical Location |
| --- | --- | --- | --- |
| **Plaintext data** | Original data needing protection | May be highly sensitive | Application RAM during processing |
| **DEK** | Key encrypting/decrypting data | **Yes** | Generated via CSPRNG/KMS; short-lived in process or inside cryptographic module |
| **KEK** | Key wrapping/unwrapping DEKs | **Yes** | KMS/HSM, key vault, or managed cryptographic boundary |
| **Wrapped DEK** | Encrypted representation of DEK under KEK | Not raw key; still requires integrity/context protection | Stored alongside ciphertext/metadata or in a registry |
| **Data ciphertext** | Data encrypted under DEK | Raw bytes are not secret, though metadata may still be sensitive | Database, object storage, backups |
| **Nonce/IV** | Value used by specific encryption mode | Usually non-secret; must satisfy uniqueness rules | Attached to ciphertext at each AEAD layer |
| **Authentication tag** | Verifies data integrity/authenticity under a key | Not secret | Attached to ciphertext |
| **AAD** | Metadata authenticated but not encrypted by AEAD | Should not contain secrets; must come from trusted context | Binds tenant, resource, purpose, version |
| **Encryption context** | Metadata bound to KMS operations when supported by provider | Usually **non-secret** | KMS wrap/unwrap requests and audit metadata |
| **Key ID/version** | Reference to key material for decryption/rotation | Not secret, yet requires integrity/access control | Envelope header, key registry, inventory |
| **Cryptoperiod** | Time window during which a key may be used for a specific purpose | No | Policy and key inventory |

### 2.1. KEK and DEK May Both Be AES Keys, Yet Have Different Purposes

An AES-256 DEK and an AES-256 KEK are both 256 bits long. What distinguishes them goes beyond bit length:

- **DEKs** are authorized for **data Encrypt/Decrypt**.
- **KEKs** are authorized for **key wrapping/unwrapping**.
- KEKs receive separate permissions, separate auditing, and stricter storage boundaries.
- DEKs and KEKs must be **distinct key material**, generated/derived per approved profiles.
- Never reuse the same raw key for both layers merely because AES can process both data and key bytes.

**Key purpose separation** reduces domain confusion, misconfigured permissions, and broken rotation plans.

### 2.2. One or Multiple KEK Tiers?

In practice, hierarchies can look like:

~~~text
HSM root/master key
       |
       +-- Application/tenant KEK (managed)
                    |
                    +-- Wrapped DEK for object A
                    |       |
                    |       +-- AES-GCM ciphertext A
                    |
                    +-- Wrapped DEK for object B
                            |
                            +-- AES-GCM ciphertext B
~~~

KMS platforms may label managed keys as **KMS keys**, **customer-managed keys**, or **master keys**. Naming depends on the provider; identify whether a key actually performs **Wrap/Unwrap or Encrypt/Decrypt** and on what kind of material. Never infer key topology solely from a "master" label.

### 2.3. "Separation" Must Be Understood Across Three Dimensions

1. **Key material separation:** KEK and DEK are two different secrets, potentially generated by different mechanisms/management boundaries.
2. **Purpose and permission separation:** a workload permitted to Encrypt data does not automatically get permission to edit KEK policies; a key administrator does not automatically read plaintext.
3. **Lifecycle separation:** KEKs can be rotated/rewrapped without changing ciphertext; DEKs can re-encrypt data without forcing every KEK to change.

This separation **does not automatically guarantee tenant isolation or confidentiality** if the implementation neglects RAM, IAM, or AAD controls.

## 3. Envelope Encryption Architecture and Secret Boundaries

~~~mermaid
flowchart TB
    APP["Java application"] -->|"Request GenerateDataKey / Wrap"| KMS["KMS / HSM: manages KEK"]
    KMS -->|"Wrapped DEK + temporary plaintext DEK depending on API"| APP
    APP -->|"AES-GCM Encrypt with DEK"| C["Data ciphertext"]
    APP -->|"Wrapped DEK + key metadata"| W["Envelope metadata"]
    C --> STORE[("Database / object storage")]
    W --> STORE
    IAM["IAM / Key policy + owner/custodian"] --> KMS
    AUD["Protected audit"] <-->|"Key operation metadata"| KMS
    APP -->|"Business authorization + app audit"| AUD
~~~

**Common misconception:** Many KMSs offer APIs returning both a **plaintext DEK and a wrapped DEK** to the application (e.g., `GenerateDataKey`). That lets the app encrypt data rapidly with AES-GCM, **meaning plaintext DEKs appear in RAM**. The KEK may remain non-exportable, yet the model does not mean **every secret always stays inside the HSM**.

Other architectures perform Encrypt/Decrypt directly inside a cryptographic module or expose APIs that never reveal DEKs to the application. Choose based on data size, latency, provider capabilities, data sensitivity, and threat model.

### 3.1. Primary Trust Boundaries

| Boundary | What Needs Protection |
| --- | --- |
| **Java application** | DEK/plaintext in RAM; authorization; ensuring sensitive data stays out of logs/dumps |
| **KMS/HSM** | KEK material, key operations, policies/grants, key states, auditing, and recovery |
| **Network** | TLS/peer identity with KMS; preventing credential theft |
| **Storage** | Preventing ciphertext and wrapped DEKs from being swapped/copied across contexts; intact versions/metadata |
| **Identity & IAM** | Workloads granted access only to exact keys/actions/environments; preventing self-granted privileges |
| **Inventory/backups** | Tracking owners, key IDs/versions, dependencies, retention, and restore paths |
| **Audit** | Recording Sign/Decrypt/Unwrap/rotation events and preventing unauthorized edits/deletions |

The KMS can check whether a workload may Unwrap a KEK, yet **does not necessarily know which invoice ID belongs to which tenant**. The application must still authenticate principals and authorize resources.

### 3.2. No Architecture Offers "Absolute Protection"

- If an application host is compromised while processing plaintext, an attacker can grab **data/DEKs from memory**.
- If IAM grants **broad Unwrap**, an attacker can extract many DEKs even with a non-exportable KEK.
- If data was copied alongside a plaintext DEK, later KEK rotation **cannot make the attacker lose what they stole**.
- If KMS/HSM or trust config is compromised, blast radius can be massive.
- If storage loses **key ID/version, nonce, authentication tag, or AAD schema**, ciphertexts may become undecryptable.

Envelope encryption **bounds scope and creates governance structure**; real security rests on proper permissions, configuration, operations, and verification at every layer.

## 4. Write Flow: Encrypting Data with DEK, Wrapping DEK with KEK

Suppose a service must store a new invoice under tenant A.

### 4.1. Sequence

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Java BillingService
    participant K as KMS/HSM
    participant D as Database
    participant L as Audit
    C->>A: Save invoice (authenticated request)
    A->>A: Authorize principal, tenant, invoice ID
    A->>K: GenerateDataKey / key-wrap workflow
    K-->>A: Temporary plaintext DEK + wrapped DEK
    A->>A: Create data nonce, expected AAD
    A->>A: AES-GCM Encrypt data with DEK
    A->>D: Ciphertext + data nonce/tag + wrapped DEK
    A->>D: KEK ID/version + schema/profile metadata
    A->>A: Minimize plaintext DEK lifetime
    K->>L: Audit operation + key metadata
    A->>L: Audit request/result, do not log secrets
    A-->>C: Save succeeded
~~~

Key business steps:

1. **Authenticate and authorize:** is the principal allowed to write invoices into tenant A?
2. **Select KEK from a trusted source:** based on service/environment/tenant policy; never accept arbitrary client-suggested key IDs.
3. **Generate DEK:** via CSPRNG/KMS per approved profile. DEKs can be per-object, per-batch, or per-workload per approved decision.
4. **Wrap DEK:** via the KEK in KMS/HSM or an approved key-wrapping mechanism.
5. **Encrypt data:** use an AEAD such as AES-GCM, generating a rule-compliant nonce under the DEK and AAD binding tenant/resource/purpose.
6. **Store envelope:** save data ciphertext/tag/nonce alongside wrapped DEK and format/version metadata.
7. **Limit plaintext material:** do not hold DEKs/plaintext longer than necessary; exclude from logs/traces/exceptions.
8. **Audit:** record key ID/operation/result/request correlation without recording raw secrets.

### 4.2. Encryption Path Does Not Require KMS to See Payload Plaintext

With local AES-GCM in the application, KMS only processes (or generates) the **DEK**, never needing the entire invoice. This benefits:

- **Performance:** bulk data is encrypted locally with AES, avoiding per-block KMS round-trips.
- **Bandwidth:** KMS does not transport megabytes or gigabytes of content.
- **Boundary separation:** the KMS provider need not see business content on the wrap path.
- **Scale:** a KEK manages vast numbers of DEKs while apps handle bulk encryption.

In return, the application **must protect DEKs in RAM**, nonces, AAD, and data access permissions. To minimize where plaintext DEKs appear, evaluate HSM/enclave/provider APIs that keep crypto internal, accepting latency/throughput trade-offs.

### 4.3. Why Not Wrap Data Ciphertext Directly Under the KEK for Every Record?

Mathematically, some KMSs allow encrypting small payloads directly with a managed key. Yet using a KEK directly on all large data:

- Ties KMS cost and quotas to every data encryption call.
- Increases network/KMS dependencies for bulk workloads.
- Blurs the line between **key operations** and **data operations**.
- Makes per-object DEKs harder to use for minimizing exposure scope.
- Can exceed KMS API plaintext size limits.
- Multiplies sensitive key operations needing audit and availability engineering.

Never turn a KEK into a DEK merely because "it is also an AES key." Use **the right key for the right purpose and API**.

## 5. Read Flow: Unwrap DEK, Then Decrypt Data

To read an invoice:

~~~mermaid
sequenceDiagram
    participant U as Authorized user
    participant A as Java BillingService
    participant D as Database
    participant K as KMS/HSM
    U->>A: Read invoice
    A->>A: Authenticate + authorize tenant and record
    A->>D: Fetch envelope, encrypted data, metadata
    D-->>A: Ciphertext + wrapped DEK + key ref + nonce/tag
    A->>A: Validate envelope schema, IDs, sizes, trusted context
    A->>K: Unwrap wrapped DEK with approved KEK/context
    K-->>A: Temporary plaintext DEK or operation handle
    A->>A: AES-GCM Decrypt with expected data AAD
    A->>A: If authentication failure => reject
    A-->>U: Return authorized data
~~~

Mandatory checks:

- **Check permissions before Unwrap:** do not call KMS merely because the record carries a wrapped DEK.
- **Never pick arbitrary KEKs from untrusted data:** rely on key registry mappings, expected tenant/service/purpose, and policy.
- **Protect context integrity:** if tenant ID or object ID comes from storage, match it against authenticated resource/identity.
- **AEAD authentication:** tag failures must reject; never drop AAD or fall back to legacy modes.
- **Never treat successful decryption as authorization:** a service technically allowed to unwrap may still be forbidden from returning data to another user.
- **Key state and cryptoperiod:** retired keys may remain limited to historical decryption within permitted scope.
- **Audit:** record key operations without leaking DEKs or invoice contents.

### 5.1. Can Envelope Metadata Be Forged?

**Nonces, tags, wrapped DEKs, key references, and versions** typically sit alongside ciphertext, and not every field is automatically integrity-protected by data-layer AES-GCM.

For instance, an attacker could change **`keyId`** to make the app try a different KEK. Policy must enforce:

1. **Trusted key registry/allowlist** scoped by tenant and purpose.
2. **Wrap** context/AAD binding KEK reference, tenant, object, and protocol version when appropriate.
3. **Data encryption** AAD binding tenant, object, and schema/purpose.
4. Key selection gated by business authorization and IAM.
5. Explicit serialization/versioning avoiding ambiguous concatenation.

**A valid data GCM tag alone does not prove the entire header was verified.** Identify which fields are authenticated at which layer and use trusted sources for key resolution.

## 6. Why Should KEK and DEK Also Separate Lifecycles?

### 6.1. Distinct Granularity and Cryptoperiods

| Criterion | DEK | KEK |
| --- | --- | --- |
| **Scope** | One object, record, chunk/batch, or dataset per policy | Many DEKs across a tenant/service/environment |
| **Function** | Encrypt/Decrypt data | Wrap/Unwrap data keys |
| **Storage** | Usually persisted only wrapped in envelopes; temporarily in RAM | Stored in KMS/HSM with tight boundaries and IAM |
| **Quantity** | Potentially millions | Typically far fewer than DEKs |
| **Rotation** | May require **re-encrypting data** | Can **rewrap DEKs** while leaving ciphertext unchanged |
| **Blast radius on raw leak** | Data belonging to that DEK | Many DEKs impacted if attacker holds wrapped copies |
| **Backup/retention** | Needs wrapped DEK and matching context alongside stored data | Must retain valid Unwrap path for remaining dependent data |
| **Permissions** | Applications processing authorized data | Principals with specific KMS permissions + policy/SoD |

If each record uses its own DEK, exposing one DEK typically hits only that record; if the app reuses one DEK for every record of a tenant, blast radius expands. No single granularity fits all systems.

### 6.2. DEK Per-Object, Per-Tenant, or Per-Batch?

| Model | Advantages | Drawbacks and Conditions |
| --- | --- | --- |
| **DEK per-object** | Limits exposure scope; simpler nonces if each DEK encrypts once | Increases wrapped DEKs/metadata and wrap calls, raising KMS cost |
| **DEK per-batch** | Reduces key operations; suits batch pipelines | Needs reliable nonce strategy, usage bounds, and batch limits |
| **DEK per-tenant** | Easy mapping and one resource tier per tenant | DEK exposure affects many rows; harder rotation; nonce reuse risk |
| **DEK per-segment/chunk** | Fits large objects and streaming | Each chunk needs nonce/index/tag binding and anti-reordering |
| **One system-wide DEK** | Simple implementation | Huge blast radius; usually unsuitable for sensitive multi-tenant data |

**DEK per-object does not mean KMS key per-object.** Many distinct DEKs can be wrapped by the same managed KEK; that is the core advantage of envelope encryption.

### 6.3. DEK Rotation Differs from KEK Rotation

- **Rotate DEK:** apply a new DEK to plaintext, producing **new ciphertext/tag/nonce** via re-encryption; store the new wrapped DEK.
- **Rotate KEK:** re-protect the same DEK under a new KEK via **rewrap**, preserving data ciphertext, nonce, and tag.
- **Rotate signing key:** generate a new signing keypair and update public trust; not data wrapping/re-encryption.
- **Rotate HMAC key:** follow rules for issuing new MACs while verifying historical MACs per protocol.
- **Rotate root/derivation key:** can affect many derived keys; requires dependency inventory.

Both DEK and KEK actions may occur together in severe incidents, yet **must never be conflated under an ambiguous word "rotate."**

## 7. KEK Rewrap vs. Data Re-Encryption

### 7.1. Before and After Rewrap

~~~text
Initially:
  Data --AES-GCM(DEK-v1, nonce-data-v1)--> Ciphertext-v1
  DEK-v1 --Wrap(KEK-v1, nonce-wrap-v1)--> WrappedDEK-v1

After rotating KEK:
  Data ciphertext-v1, nonce-data-v1, tag-data-v1 UNCHANGED
  DEK-v1 --Wrap(KEK-v2, nonce-wrap-v2)--> WrappedDEK-v2

After rotating DEK:
  Data --AES-GCM(DEK-v2, nonce-data-v2)--> Ciphertext-v2
  DEK-v2 --Wrap(KEK-v2, nonce-wrap-v3)--> WrappedDEK-v2
~~~

**Rewrap** changes **how the DEK is protected**, without changing the data encryption key. **Re-encrypt** creates new data ciphertext under a different DEK; it typically requires reading plaintext inside an authorized boundary and maintaining record consistency.

### 7.2. Trust Boundaries During Rewrap

A simple flow:

1. Unwrap DEK under old KEK.
2. Wrap the **same DEK** under new KEK.
3. Update wrapped DEK and version metadata.
4. Verify data ciphertext still decrypts cleanly and can be restored.

However, step 1 may export **plaintext DEKs to the application**, introducing risk. Some KMSs offer **internal re-encrypt/rewrap APIs** between keys without returning plaintext DEKs to clients; prefer those when supported by your provider and security policy.

**Never call a KMS "ReEncrypt" API and assume it also re-encrypts all data ciphertext.** Many APIs only re-wrap the DEK key blob.

### 7.3. Rewrap Does Not Fix History If the Old KEK Was Compromised

Suppose an attacker copied:

~~~text
old KEK material
+ old wrapped DEKs
+ old data ciphertext
~~~

Even after rewrapping all DEKs under a new KEK, the attacker still holds **copies of those three old components**. Updating database metadata does not delete stolen copies.

Therefore:

- If the old KEK **merely reached its cryptoperiod** with no signs of exposure, rewrap is appropriate.
- If the raw KEK leaked and the attacker holds old wrapped DEKs, assess **DEK/data impact**; **re-encrypting with new DEKs** may be necessary.
- If a raw DEK leaked, **rewrapping the old DEK alone is insufficient**.
- If KMS permissions were abused without exporting the raw KEK, investigate **Unwrap/Decrypt calls, retrieved data/DEKs, audits, and credential exposure**.
- If plaintext already leaked, no key rotation makes the attacker forget copied plaintext.

### 7.4. Rotating a KEK Does Not Allow Immediate Destruction of the Old KEK

Backups, snapshots, and offline archives may still contain **wrapped DEKs under KEK-v1**. Before destroying:

- Inventory data and backups depending on KEK-v1.
- Ensure retained copies have been rewrapped or re-encrypted.
- Run **restore tests** in a controlled environment.
- Check retention/hold/rollback requirements.
- Obtain owner approval, custodian execution, and audit evidence.
- Destroy per runbook only once no legitimate dependencies remain.

**A backup ciphertext with a valid checksum is useless if the key material or metadata needed to unwrap it is lost.**

## 8. Choosing a Wrapping Mechanism: "Encrypting Key Bytes" Is Not Enough

Key wrapping exists to protect the **confidentiality and integrity** of a DEK while stored or moved across boundaries. Never build DIY wrapping with AES-ECB or "unauthenticated AES-CBC."

### 8.1. Common Options

| Mechanism | Role | Policy Notes |
| --- | --- | --- |
| **KMS GenerateDataKey** | Generates DEK and returns blob wrapped under managed key | May return plaintext DEK; manage RAM, IAM, and context |
| **KMS Encrypt/Decrypt or Wrap/Unwrap APIs** | Protects DEK bytes via provider API | Size limits, algorithms, grants, and semantics vary by provider |
| **AES Key Wrap (AES-KW)** | Dedicated key-wrapping mechanism | Use standardized mode/parameters; never roll your own |
| **AES-KWP** | Padded key wrapping for lengths not aligned to basic block constraints | Distinguish from standard CBC/ECB padding |
| **AEAD such as AES-GCM** | Encrypts DEK under KEK with integrity and AAD | **Wrap-layer nonce** must be unique under KEK; context must be authenticated |
| **RSA-OAEP** | Wraps DEK with public key for valid use cases | Fits small payloads only; handle hash/MGF/label and key purpose |

**Never "wrap" a DEK with a one-way hash:** hashes cannot be unwrapped. **Never invert the hierarchy by encrypting a KEK with a DEK** simply because an API lets you.

### 8.2. When Using AEAD for Both Layers

~~~text
Data layer:
  DEK + nonce-data + AAD-data -> ciphertext-data + tag-data

Key-wrapping layer:
  KEK + nonce-wrap + AAD-wrap -> wrapped-DEK + tag-wrap
~~~

These are **two separate encryptions with two keys and two domains/contexts**.

- **`nonce-data`** must maintain uniqueness under the **DEK**.
- **`nonce-wrap`** must maintain uniqueness under the **KEK**; KEKs can run millions of times, making nonce/quota design even more critical.
- **`AAD-data`** can include tenant, object, purpose, schema version.
- **`AAD-wrap`** can include tenant, object, wrapped key purpose, KEK version, algorithm/profile.
- If a KMS encryption context is used, it is protected per **KMS API semantics**, not automatically equivalent to `AAD-data`.
- Valid tags alone provide **no replay/rollback protection**; version/state logic is required if stale valid envelopes could be replayed.

### 8.3. AEAD Does Not Authenticate Business Permissions of a Principal

A wrapped DEK with a valid tag can be unwrapped under the right KEK. Yet a caller permitted to invoke KMS may still lack rights to read a **specific invoice**. Business permissions must be checked **before** key operations using trusted identity-to-resource mappings.

## 9. Envelope Metadata: Store Enough to Decrypt, Never Trust Blindly

An envelope generally consists of a header and blobs:

~~~json
{
  "formatVersion": 2,
  "dataAlgorithm": "AES-256-GCM",
  "dataNonceBase64": "<data nonce>",
  "ciphertextAndTagBase64": "<encrypted payload + tag>",
  "wrappedDek": {
    "wrappingProfile": "KMS-APPROVED-PROFILE",
    "kekReference": "<opaque trusted KMS key reference>",
    "kekVersion": "v3",
    "encryptedDekBase64": "<opaque wrapped DEK>"
  },
  "contextSchema": "invoice-envelope-v2",
  "resourceRef": "invoice-154"
}
~~~

Bracketed strings are placeholders, not real material. Never include **raw DEKs, raw KEKs, private keys, or passwords** inside the envelope.

### 9.1. Additional Metadata Fields That May Be Required

Depending on wrapping provider and data format:

- Separate **wrap nonce/IV/tag** if wrapping uses application-side AEAD.
- **KMS encryption context** or inputs to reconstruct consistent context on Unwrap.
- **KDF salt/info/version** if DEKs are derived under an approved scheme.
- **Chunk index, total length, chunk nonces/tags** for multi-part encrypted files.
- **Content encoding/compression/profile version** needed for decryption.
- **Object version and anti-rollback state** if old versions could be swapped illicitly.
- **Provider/region** and alternate keys during migration for cross-region setups.

### 9.2. Byte Encoding Must Be Deterministic

AAD or context often combines multiple fields. Concatenating without clear delimiters causes ambiguity:

~~~text
("ab", "c") -> "abc"
("a", "bc") -> "abc"
~~~

Use **length-prefixed encoding, canonical serialization, or an explicit protobuf/CBOR profile**. In Java, `DataOutputStream` can write each field's UTF-8 byte length before its content, or use a designed, versioned canonical schema.

Standardize **Unicode normalization/UTF-8, field ordering, versioning, and null handling**. If two systems derive different AAD bytes, authentication fails even with the right key.

### 9.3. AAD Does Not Encrypt Metadata

AAD protects integrity when verified by AEAD but **does not keep metadata secret**. Never put passwords, tokens, unnecessary PII, or raw keys into encryption context/AAD thinking they are encrypted. Many KMSs log context into audits.

### 9.4. Never Treat Format Version as Client-Chosen Algorithms

An envelope may record an algorithm name to aid migration, yet the **resolver must check the name against an approved allowlist/policy and key type**, never instantiating a `Cipher` from an arbitrary attacker-supplied algorithm string. Legacy read paths need **scope, expiry, and controls**, never a fallback triggered when a tag fails.

## 10. KEK and DEK Security Policy: Who Gets Which Permissions?

Key tiering is meaningful only when usage permissions are also tiered.

| Role/Subject | Valid Scoped Operations | Should Not Have by Default |
| --- | --- | --- |
| **Data writer** | Request/receive DEK and Encrypt data for right tenant | Unwrap all old DEKs, modify key policy |
| **Data reader** | Unwrap needed DEK and Decrypt authorized resource | Sign, Export KEK, destroy keys |
| **KMS/HSM key custodian** | Manage KEK lifecycle, recovery, rotation per approval | Read all business plaintext |
| **Key owner** | Decide purpose, cryptoperiod, data scope, and risk | Export KEK or grant arbitrary permissions |
| **IAM/key administrator** | Configure grants/policies per workflow | Self-grant Decrypt and delete audit logs |
| **Security auditor** | Read metadata and audits, reconcile key inventory | Unwrap, Sign, or read raw keys |
| **Recovery operator** | Time-bound/quorum restore-only grants | Standing unrestricted Decrypt on all data |
| **Application end user** | Perform authorized business actions | Call KMS with arbitrary key IDs |

### 10.1. Least Privilege at Two Layers

**KMS/IAM layer:** which principal may use which KEK, for which actions (**GenerateDataKey, Encrypt, Decrypt, Wrap, Unwrap, ChangePolicy, ScheduleDeletion**)? Does the provider support context conditions? Are there assume-role/cross-account paths granting indirect access?

**Application layer:** is the principal allowed to view **tenant A's resource**? Are there additional business policies, data classifications, or approvals?

Both layers must pass simultaneously. Non-exportable KMS **does not replace authorization**. Even an account allowed only `CreateGrant` or `ChangePolicy` can grant itself Unwrap unless separation of duties is enforced.

### 10.2. KMS Encryption Context and Tenant Binding

Some KMSs support context such as:

~~~json
{
  "service": "billing",
  "environment": "production",
  "purpose": "wrap-invoice-dek",
  "tenant": "tenant-A"
}
~~~

To mitigate cross-tenant risks:

1. Obtain **trusted tenant ID** from authenticated sessions and verified resource ownership.
2. Build context with a fixed schema; never treat client headers as an independent authorization source.
3. Enforce KMS key policy/conditions where supported by the provider.
4. Bind **AAD-data** to that same tenant/object.
5. Enforce business authorization before KMS Decrypt.
6. Audit key ID and operation without logging raw secrets/PII.

Context helps detect/reject mismatched contexts, yet **is not a complete tenant boundary if a caller can arbitrarily choose contexts and holds Decrypt rights across multiple keys**.

## 11. Threat Model: Which Risks Does KEK/DEK Separation Reduce, and Which Remain?

| Scenario | How KEK/DEK Separation Helps | Remaining Limitations |
| --- | --- | --- |
| **One DEK exposed** | Limits data exposure if DEK scope is narrow | Attacker can still read ciphertexts under that DEK |
| **KEK exposed** | Keeps DEKs wrapped while KEK stays secret | If both KEK and wrapped DEKs leak, many DEKs are exposed |
| **App server compromised** | App need not hold raw KEK | Attacker can read DEKs/plaintext from RAM or abuse KMS API |
| **KMS API abused** | IAM/audits provide a central control point | Non-exportable does not block attackers holding Unwrap rights |
| **Database copied** | Contains only data ciphertext + wrapped DEKs; hard to open without KEK | Metadata may leak; rollback/replay, future KEK compromise |
| **Need to rotate KEK** | Rewrap is faster than re-encrypting all data | Old copies/backups may remain dependent or already exposed |
| **Need to rotate DEK** | Can re-encrypt per object/batch within scope | Must handle plaintext, consistency, and old backups |
| **KEK destroyed accidentally** | Easy to trace dependencies with good inventory | If last unwrap path is lost, data is unrecoverable |
| **AES-GCM nonce reuse** | Separate nonces/keys per layer clarify structure | Does not automatically prevent nonce reuse under same DEK/KEK |
| **Tenant B requests A's data** | Can use per-tenant KEKs and AAD | Still requires business authorization and trusted identity |
| **Attacker alters envelope header** | Context/AAD, key registry, and authenticated metadata detect tampering | Fields outside authentication remain unprotected |
| **Attacker replays valid old envelope** | AEAD preserves integrity of old copy | Requires object version/anti-rollback for freshness |

A solid design **explicitly defines blast radius, key material residency, and authorization paths**. Saying "we use KMS and AES-256" answers none of those questions.

## 12. Java 17: Implementing Two Key Tiers and Demonstrating KEK Rewrap

The following code is a **self-contained example requiring nothing outside JDK 17**. It performs:

1. Generates **KEK-v1** via `KeyGenerator` and uses it solely to protect DEKs.
2. Generates a **dedicated DEK** to encrypt invoice data with AES-GCM.
3. **Wraps the DEK** via AES-GCM using KEK-v1, a wrap-layer nonce, and dedicated AAD.
4. Decrypts the envelope verifying **expected tenant, object, and KEK ID**, validating tags.
5. Generates **KEK-v2** and **rewraps the same DEK** without changing the invoice ciphertext.
6. Tests tampered ciphertext/tag and spoofed tenant to confirm rejection.
7. Never prints KEKs, DEKs, or sensitive production content.

**Intentional design note:** both layers use AES-GCM for demonstration, yet **key material, nonces, and AADs are independent**. In production, use **KMS/HSM wrapping APIs or approved wrapping mechanisms** to avoid exposing raw KEKs inside the JVM. Never use this demo code to replace a KMS client or vetted production library.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class KekDekSeparationDemo {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String CIPHER = "AES/GCM/NoPadding";
    private static final int NONCE_LENGTH = 12;
    private static final int TAG_BITS = 128;
    private static final int ENVELOPE_VERSION = 1;

    // Metadata and ciphertext. Production must defensively copy
    // all byte[] and bound input sizes against mutation/DoS.
    record WrappedDek(
            String kekId,
            byte[] wrapNonce,
            byte[] wrappedDekAndTag) {}

    record Envelope(
            int formatVersion,
            String tenantId,
            String objectId,
            byte[] dataNonce,
            byte[] dataCiphertextAndTag,
            WrappedDek wrappedDek) {}

    private static void require(boolean condition, String problem) {
        if (!condition) {
            throw new SecurityException(problem);
        }
    }

    private static SecretKey newAes256Key() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RANDOM);
        return generator.generateKey();
    }

    private static byte[] newNonce() {
        byte[] nonce = new byte[NONCE_LENGTH];
        RANDOM.nextBytes(nonce);
        return nonce;
    }

    // Length-prefixed UTF-8 prevents ambiguity: ("ab","c")
    // never encodes to the same bytes as ("a","bc").
    private static byte[] aad(
            String domain,
            String tenantId,
            String objectId,
            String contextId) throws Exception {

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            field(out, domain);
            field(out, tenantId);
            field(out, objectId);
            field(out, contextId);
        }
        return bytes.toByteArray();
    }

    private static void field(
            DataOutputStream out, String value) throws Exception {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(encoded.length);
        out.write(encoded);
    }

    // In the demo, KEK resides in JVM. Production should Wrap via KMS
    // without exporting KEK material. Each Wrap creates a new nonce under KEK.
    private static WrappedDek wrap(
            byte[] dekMaterial,
            SecretKey kek,
            String kekId,
            String tenantId,
            String objectId) throws Exception {

        require(dekMaterial.length == 32,
            "Only AES-256 DEK is supported in this demo");

        byte[] wrapNonce = newNonce();
        Cipher wrapCipher = Cipher.getInstance(CIPHER);
        wrapCipher.init(Cipher.ENCRYPT_MODE, kek,
            new GCMParameterSpec(TAG_BITS, wrapNonce));
        wrapCipher.updateAAD(aad(
            "wrap-dek-v1", tenantId, objectId, kekId));

        byte[] wrapped = wrapCipher.doFinal(dekMaterial);
        return new WrappedDek(kekId, wrapNonce, wrapped);
    }

    private static byte[] unwrap(
            WrappedDek wrapped,
            SecretKey kek,
            String expectedKekId,
            String tenantId,
            String objectId) throws Exception {

        require(wrapped != null
                && expectedKekId.equals(wrapped.kekId()),
            "Unapproved KEK reference");
        require(wrapped.wrapNonce() != null
                && wrapped.wrapNonce().length == NONCE_LENGTH,
            "Invalid wrap nonce");

        Cipher unwrapCipher = Cipher.getInstance(CIPHER);
        unwrapCipher.init(Cipher.DECRYPT_MODE, kek,
            new GCMParameterSpec(TAG_BITS, wrapped.wrapNonce()));
        unwrapCipher.updateAAD(aad(
            "wrap-dek-v1", tenantId, objectId, expectedKekId));

        byte[] rawDek = unwrapCipher.doFinal(
            wrapped.wrappedDekAndTag());
        if (rawDek.length != 32) {
            Arrays.fill(rawDek, (byte) 0);
            throw new SecurityException("Unexpected DEK length");
        }
        return rawDek;
    }

    static Envelope encrypt(
            byte[] plaintext,
            String trustedTenant,
            String trustedObjectId,
            SecretKey kek,
            String approvedKekId) throws Exception {

        // Assumes caller is already authenticated and authorized
        // for tenant/object; this is not an auth layer.
        SecretKey dek = newAes256Key();

        byte[] dataNonce = newNonce();
        Cipher dataCipher = Cipher.getInstance(CIPHER);
        dataCipher.init(Cipher.ENCRYPT_MODE, dek,
            new GCMParameterSpec(TAG_BITS, dataNonce));
        dataCipher.updateAAD(aad(
            "invoice-data-v1", trustedTenant,
            trustedObjectId, "AES-256-GCM"));
        byte[] ciphertext = dataCipher.doFinal(plaintext);

        // Only local demos may export raw DEK via getEncoded().
        byte[] rawDek = dek.getEncoded();
        require(rawDek != null && rawDek.length == 32,
            "Demo DEK is not encodable");
        try {
            WrappedDek wrapped = wrap(
                rawDek, kek, approvedKekId,
                trustedTenant, trustedObjectId);
            return new Envelope(
                ENVELOPE_VERSION,
                trustedTenant, trustedObjectId,
                dataNonce, ciphertext, wrapped);
        } finally {
            Arrays.fill(rawDek, (byte) 0); // Best-effort.
        }
    }

    static byte[] decrypt(
            Envelope stored,
            SecretKey kek,
            String expectedKekId,
            String trustedTenant,
            String trustedObjectId) throws Exception {

        // Compare context against trusted authorization result;
        // never use unverified values as a permission source.
        require(stored != null
                && stored.formatVersion() == ENVELOPE_VERSION
                && trustedTenant.equals(stored.tenantId())
                && trustedObjectId.equals(stored.objectId()),
            "Envelope not authorized for this resource");

        require(stored.dataNonce() != null
                && stored.dataNonce().length == NONCE_LENGTH,
            "Invalid data nonce");

        byte[] rawDek = unwrap(
            stored.wrappedDek(), kek, expectedKekId,
            trustedTenant, trustedObjectId);

        try {
            SecretKey dataKey = new SecretKeySpec(rawDek, "AES");
            Cipher dataCipher = Cipher.getInstance(CIPHER);
            dataCipher.init(Cipher.DECRYPT_MODE, dataKey,
                new GCMParameterSpec(TAG_BITS, stored.dataNonce()));
            dataCipher.updateAAD(aad(
                "invoice-data-v1", trustedTenant,
                trustedObjectId, "AES-256-GCM"));

            // Plaintext is returned only if both wrap tag and data tag
            // verify successfully.
            return dataCipher.doFinal(
                stored.dataCiphertextAndTag());
        } finally {
            Arrays.fill(rawDek, (byte) 0); // Best-effort.
        }
    }

    static Envelope rewrap(
            Envelope original,
            SecretKey oldKek,
            String oldKekId,
            SecretKey newKek,
            String newKekId,
            String trustedTenant,
            String trustedObjectId) throws Exception {

        require(original != null
                && original.formatVersion() == ENVELOPE_VERSION
                && trustedTenant.equals(original.tenantId())
                && trustedObjectId.equals(original.objectId()),
            "Envelope not authorized for rewrap");

        // Extract DEK solely to re-wrap; do not Decrypt DATA.
        byte[] rawDek = unwrap(
            original.wrappedDek(), oldKek, oldKekId,
            trustedTenant, trustedObjectId);

        try {
            WrappedDek rewrapped = wrap(
                rawDek, newKek, newKekId,
                trustedTenant, trustedObjectId);

            // Same data nonce/tag/ciphertext references (demo).
            // Production needs defensive copies and atomic updates.
            return new Envelope(
                original.formatVersion(),
                original.tenantId(), original.objectId(),
                original.dataNonce(),
                original.dataCiphertextAndTag(),
                rewrapped);
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        SecretKey kekV1 = newAes256Key();
        SecretKey kekV2 = newAes256Key();

        String tenant = "tenant-A";
        String object = "invoice-154";
        byte[] message = "demo-data-not-sensitive"
            .getBytes(StandardCharsets.UTF_8);

        Envelope before = encrypt(
            message, tenant, object, kekV1, "billing-kek-v1");

        byte[] readBefore = decrypt(
            before, kekV1, "billing-kek-v1", tenant, object);
        require(MessageDigest.isEqual(message, readBefore),
            "Initial decrypt mismatch");
        System.out.println("Encrypt and decrypt: PASS");

        Envelope after = rewrap(
            before,
            kekV1, "billing-kek-v1",
            kekV2, "billing-kek-v2",
            tenant, object);

        // Same data ciphertext, only wrapped DEK changed.
        require(Arrays.equals(
                before.dataCiphertextAndTag(),
                after.dataCiphertextAndTag()),
            "Rewrap unexpectedly changed data ciphertext");
        require(Arrays.equals(
                before.dataNonce(), after.dataNonce()),
            "Rewrap unexpectedly changed data nonce");

        byte[] readAfter = decrypt(
            after, kekV2, "billing-kek-v2", tenant, object);
        require(MessageDigest.isEqual(message, readAfter),
            "Decrypt after KEK rotation mismatch");
        System.out.println("KEK rewrap without data re-encrypt: PASS");

        try {
            decrypt(after, kekV2, "billing-kek-v2",
                "tenant-B", object);
            throw new AssertionError("Cross-tenant access was accepted");
        } catch (SecurityException expected) {
            System.out.println("Wrong tenant context: REJECTED");
        }

        byte[] tamperedData = after.dataCiphertextAndTag().clone();
        tamperedData[tamperedData.length - 1] ^= 1;
        Envelope tampered = new Envelope(
            after.formatVersion(),
            after.tenantId(), after.objectId(),
            after.dataNonce(), tamperedData, after.wrappedDek());

        try {
            decrypt(tampered, kekV2, "billing-kek-v2",
                tenant, object);
            throw new AssertionError("Tampering was accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Modified data authentication tag: REJECTED");
        }

        // Never print raw KEK, DEK, or decrypted production data.
    }
}
~~~

Expected output:

~~~text
Encrypt and decrypt: PASS
KEK rewrap without data re-encrypt: PASS
Wrong tenant context: REJECTED
Modified data authentication tag: REJECTED
~~~

### 12.1. Principles Correctly Demonstrated by the Example

- **DEK and KEK are two distinct keys:** one encrypts data, the other protects DEK bytes.
- **Two independent nonces:** data nonce and wrap nonce are generated for separate Encrypt operations.
- **Two independent AAD domains:** `invoice-data-v1` and `wrap-dek-v1`, avoiding purpose confusion.
- **Tenant/object binding:** caller must supply trusted context matching the envelope.
- **Key ID checked prior to Unwrap:** never blindly try every key from unverified metadata.
- **Authenticated encryption at both layers:** invalid tags fail decryption.
- **Rewrap preserves data ciphertext:** swaps wrapped DEK and KEK reference without reading data plaintext.
- **No secret logging:** output prints test status only.
- **Minimize raw DEK lifetime:** best-effort wiping of app-held arrays.

### 12.2. Major Limitations to Understand Before Applying

**This is an educational example, not a production encryption library.**

1. **KEK exists raw inside the JVM** generated via `KeyGenerator`; sensitive systems should keep non-exportable KEKs inside KMS/HSM.
2. **DEK is extracted via `getEncoded()`** for local wrapping. `SecretKeySpec` and providers may **copy key material**; `Arrays.fill` cannot guarantee erasing every copy in heap/native memory.
3. **Records hold mutable `byte[]`** and rewrap shares array references; production needs defensive copies/immutable payloads, size bounds, and safe serialization.
4. **`SecureRandom` with 96-bit nonces** only illustrates a few encryptions. A KEK wrapping vast numbers of DEKs needs a **nonce allocation strategy, usage limits, and collision-risk management**, especially across multiple instances.
5. **No real IAM/KMS** or actor authentication. `trustedTenant`/`trustedObjectId` must come from real authentication and business authorization checks.
6. **No version/anti-replay ledger:** an attacker can replay an older valid envelope unless state/sequence and rollback protection exist.
7. **No crash consistency/transaction atomicity** between updating wrapped DEK and key metadata in the database.
8. **No multi-region key migration** or tested backup/restore.
9. **Does not prove absolute CSPRNG entropy** or HSM attestation; merely demonstrates primitives along one execution path.
10. **No bounds on key operations** and no rate limits/quotas/monitoring.
11. **Per-object DEK** simplifies data nonce modeling but does not automatically protect conditions where the same DEK is reused elsewhere.
12. **No exception fallbacks:** on tag failure, reject—never fall back to ECB/CBC or try unauthorized key lists.

When using a real KMS, replace **`wrap`/`unwrap`** with the provider SDK and matching policy/context; never export KEKs into the JVM merely to fit the demo's method signatures.

## 13. Real KMS/HSM Design: Managing KEKs Without Issuing Raw KEKs

### 13.1. A Common `GenerateDataKey` Flow

~~~text
Application -> KMS:
  GenerateDataKey(approvedKekRef, keySpec, encryptionContext)

KMS -> Application:
  PlaintextDEK (held in RAM only per policy)
  EncryptedDEK / wrapped key blob

Application:
  AES-GCM Encrypt(data, PlaintextDEK, nonce, AAD)
  Persist(ciphertext, nonce/tag, EncryptedDEK, key metadata)
  Minimize PlaintextDEK retention time
~~~

Exact APIs and parameters vary by provider. Some allow selecting DEK bit lengths; some return an opaque encrypted data key requiring matching context on decrypt. Never assume every API shares identical semantics.

### 13.2. Least Privilege Needed

- **Writer-only service:** may need `GenerateDataKey/Encrypt`, without needing `Decrypt` on all historical wrapped DEKs.
- **Reader service:** may need `Unwrap/Decrypt` for the right KEK, gated by resource authorization.
- **Rotation worker:** needs only appropriate rewrap/migration rights, operating under maintenance approvals.
- **Custodian:** manages KEK lifecycle, without default rights to receive plaintext DEKs.
- **Administrator:** must not self-grant Decrypt and edit/delete audits.
- **Auditor:** reads restricted metadata, grants, and logs, needing no raw keys.

API action names differ: one cloud calls **`Decrypt`** to unwrap encrypted data keys; an HSM exposes **`UnwrapKey`**. Audit **actual behavior and effective permissions**.

### 13.2.1. Permission Check Path Prior to Unwrap

~~~mermaid
flowchart LR
    U["Caller / workload identity"] --> B{"Business authorization tenant + object?"}
    B -->|"No"| DENY["Reject before KMS call"]
    B -->|"Yes"| M["Trusted key mapping + context"]
    M --> IAM{"KMS IAM / key grants allow?"}
    IAM -->|"No"| DENY
    IAM -->|"Yes"| KMS["KMS/HSM Unwrap KEK"]
    KMS --> DEK["Temporary plaintext DEK in authorized boundary"]
    DEK --> AEAD["AES-GCM data decrypt + expected AAD/tag"]
    AEAD --> P{"Authentication valid?"}
    P -->|"No"| DENY
    P -->|"Yes"| OUT["Return authorized plaintext"]
~~~

This diagram shows **DEK is released only after appropriate authorization checks** by design, yet IAM controls must still be enforced at the KMS to stop direct calls bypassing the business layer. For APIs that never return plaintext DEKs, replace the DEK node with decryption inside the provider's cryptographic module.

### 13.3. Context Binding Matters, Yet Is Not Full Authorization

With KMS encryption context:

~~~json
{
  "service": "billing",
  "purpose": "invoice-dek-wrap",
  "tenant": "tenant-A",
  "environment": "production"
}
~~~

The application must source tenant and purpose from trusted configuration/sessions/resources. If a principal is allowed KMS Decrypt across all KEKs and can freely pick tenant context, the key service may still return the DEK when an attacker supplies context matching stolen data.

Simultaneously enforce:

1. KMS IAM/key policy with permitted key scopes/conditions.
2. Application checks **principal → tenant → resource**.
3. Wrapped DEK bound to authenticated context/metadata.
4. AES-GCM AAD-data bound to exact object/purpose.
5. Auditing key usage, especially anomalous Decrypt/Unwrap calls.

### 13.4. When to Use an HSM Instead of Managed KMS?

No universal answer exists. Evaluate:

- Regulatory/compliance mandates and **evaluated module properties**.
- Responsibility for hardware partitions, firmware, quorum/ceremonies, and HA.
- **Non-extractable KEK** support, wrapping algorithms, and key attributes.
- How **grants, SoD, and auditing** are enforced on the platform.
- Availability/latency/quotas and operational cost.
- Backup/restore, region replication, disaster recovery.
- Provider portability and crypto-agility.

An on-premises HSM **is not automatically more secure than every KMS** if admins hold excessive privileges or recovery lacks controls. Favor **models with provable permissions, boundaries, and recoverability**.

## 14. Choosing Granularity: Performance, KMS Operations, and Caching

Separating KEK/DEK speeds up data processing, yet involves trade-offs across cost, throughput, IAM, and blast radius.

### 14.1. Comparing Three Models

| Architecture | Key Operation Volume | Strengths | Control Points |
| --- | --- | --- | --- |
| **DEK per object, KEK per tenant/service** | 1 wrap per write and 1 unwrap per read, before caching | Small data blast radius and clear key ownership | KMS quotas, latency, metadata volume, audit volume |
| **DEK per batch** | Reduces wrap/unwrap frequency | Good throughput for batch processing | Nonce management, usage limits, batch blast radius |
| **Time-bounded DEK cache/reuse** | Reduces KMS roundtrips | High throughput | Cache lifecycle, DEK exposure, revocation lag, nonce reuse |

**Never do "a KMS call per byte of data."** Local AES-GCM handles bulk ciphertext; KMS protects key material. Still, unwrapping on every read can bottleneck without cache/throughput planning.

### 14.2. Caching Plaintext DEKs: Only Under Policy

Caching reduces latency while increasing:

- Plaintext DEK residence time in RAM.
- Number of requests/records exposed if a process is compromised.
- **Revocation lag:** disabling a KMS grant does not purge cached keys.
- Risk of logs/dumps/heap snapshots leaking multiple DEKs.
- Inconsistency when key/tenant/access state changes while cache still trusts the key.

If caching is permitted, enforce **TTL, max size, tenant/key segregation, invalidation, secure memory handling, auditing, and incident response**. Never cache raw KEKs in the app solely to save KMS calls when policy requires non-exportability.

### 14.3. KMS Outages and Fail-Closed

A KMS outage can stop an application from unwrapping new DEKs. Never:

- Fall back to a **hardcoded fallback KEK**.
- Write plaintext to storage to "encrypt later."
- Skip AAD/tag verification during KMS errors.
- Open IAM to unapproved roles.
- Keep plaintext DEKs cached indefinitely out of policy.

Design **retry/backoff, circuit breakers, supported HA/multi-region, rate limits, analyzed degraded modes, recovery runbooks**, and safe error responses. Some services must temporarily refuse reads/writes rather than downgrade security.

### 14.4. Streaming and Large Files

Per-file DEKs make sense for large objects, requiring chunk handling:

- Each chunk gets a **distinct nonce** or a construction indexed by chunk index.
- Authenticate **chunk index, file ID, total length/manifest** to block swapping, truncation, or chunk replay.
- Cap file sizes, chunk counts, and DEK invocations.
- Never apply one AES-GCM nonce across multiple independent Encrypt calls.
- Never let consumers act on unverified plaintext chunks.

For handling large data safely, prefer **evaluated streaming AEAD protocols/libraries**, rather than manually chaining tags and assuming they prove file order and completeness.

## 15. Lifecycle: Who Rotates and Who Retains Historical Decryption?

~~~mermaid
flowchart LR
    GEN["Create approved KEK"] --> ACT["Activate for Wrap new DEKs"]
    ACT --> USE["Wrap/Unwrap within approved scope"]
    USE --> ROT{"Rotate due / compromise?"}
    ROT -->|"Scheduled"| NEW["New KEK version"]
    NEW --> RW["Rewrap DEKs and save exact metadata"]
    RW --> LEG["Old KEK: legacy unwrap/restore only"]
    LEG --> CHECK["Inventory dependencies + backup restore test"]
    CHECK -->|"Cleared"| DEST["Approve controlled deletion"]
    ROT -->|"Compromise"| INC["Contain + assess exposure + rekey"]
    INC --> NEW
~~~

### 15.1. Separating Cryptoperiods by Operation

A KEK may stop **new Wrapping** after rotation while still needed to **Unwrap** old DEKs until migration/retention concludes. This depends on system policy—not every provider supports a native **`decrypt-only`** state.

Similarly, a DEK retired from producing new ciphertexts may be retained for reading old data per retention windows. **Never confuse rotation with destruction.**

### 15.2. From Create to Destroy

| Stage | KEK | DEK |
| --- | --- | --- |
| **Generation** | Generated/imported inside approved KMS/HSM boundary | CSPRNG/KMS per object/batch |
| **Provision/registration** | Owner/custodian, allowed operations, rotation, and recovery | Bound to purpose/object/tenant/metadata; stored wrapped |
| **Active use** | Wrap/Unwrap per IAM/context and audit | Encrypt/Decrypt data with AEAD |
| **Rotation** | Rewrap DEKs under new KEK | Re-encrypt data if changing DEK |
| **Revocation/disable** | Block key usage or principal; evaluate cache | Stop using raw DEK; replace data/key if needed |
| **Backup/restore** | Retain Unwrap path for exact version and quorum | Wrapped DEK/ciphertext/context intact |
| **Destroy** | After dependency check + approval | Once no data remains to decrypt or per crypto-erasure policy |

### 15.3. Recoverable Production Rewrap Process

1. **Inventory** all wrapped DEKs under the old KEK, including backups and offline archives if needed.
2. **Create the new KEK** in the approved provider/boundary.
3. **Scope the migration principal** by key IDs/operations, time-bound and audited.
4. **Rewrap** each DEK internally in KMS if supported, avoiding unnecessary raw DEK exposure.
5. **Write atomic metadata:** version, wrapped blob, context, status/checkpoint.
6. **Verify** data still decrypts under the new KEK via approved tests.
7. **Idempotent retry:** if the job halts midway, it resumes without corrupting records.
8. **Manage concurrent writes:** new data starts using the new KEK per cutover plan; prevent writers from re-writing under the old key post-scan.
9. **Keep the old KEK** in controlled legacy state until rollback/backup dependencies clear.
10. **Restore test** representative snapshots, with owner/custodian/auditor sign-off prior to destruction.

### 15.4. Avoiding Inconsistency During Rewrap

If storage updates the wrapped DEK **out of sync** with the key reference, a crash between the two writes can leave an envelope pointing to the new KEK while holding a blob wrapped under the old KEK.

Solutions can include:

- Transaction writing **`wrappedDEK + key version + migration marker`** atomically.
- Versioned envelopes and compare-and-swap.
- Double-write or keeping old/new wrapped blobs during a controlled transition window.
- Checkpoints, retries, verification, and post-cutover cleanup.
- Integrity-protected, retention-bounded migration evidence.

Never rely solely on "backups have ciphertext," because **corrupted metadata/wrapped DEKs** suffice to lose data.

## 16. Backups, Disaster Recovery, and Cryptographic Erasure

### 16.1. Components Needed for Recovery

~~~text
Backup data includes:
  Data ciphertext + data nonce/tag + AAD/format version
  Wrapped DEK + wrapping context + KEK ID/version
  Trusted mapping/registry and Unwrap permission
  Live KEK material in KMS/HSM or approved recovery path
~~~

**Raw DEKs are not necessarily required in backups**, since wrapped DEKs can travel with ciphertext. However, ensure the corresponding **KEKs and key metadata** remain recoverable.

### 16.2. Backup Decryption Failure Scenarios

- KEK was destroyed before retention expired.
- Key ID/alias was lost or points to the wrong region/version.
- Restore encryption context differs from wrap-time context.
- Wrapped DEK/tag was altered or does not belong to the chosen key.
- Data-layer nonce/tag/AAD were omitted.
- Recovery operator lost all permissions without managed break-glass access.
- Backup stored ciphertext without wrapped DEKs.
- Rewrap crashed after updating half the metadata.

**Restore tests must actually decrypt and verify test data**, not merely confirm backups exist or checksums match.

### 16.3. Crypto-Shredding Is Not Simply `DeleteKey`

Some systems use **cryptographic erasure**: if the last DEK/KEK needed to decrypt data cannot be recovered, ciphertext becomes unopenable assuming algorithms/keys remain unbroken.

Yet check:

- Are there **KEK/DEK copies** in KMS replicas, backup vaults, escrow, caches, dumps, or logs?
- Were **old wrapped DEKs** and raw old KEKs previously copied?
- Was plaintext ever saved in search indices, replicas, or exports?
- Does the KMS provider enforce pending deletion windows and backup key material retention?
- Does a shared KEK affect unrelated data that must not be erased?
- Are there legal/contractual obligations to retain data or keys?

**Deleting a shared KEK to erase one record can wipe out millions of other records.** If per-object cryptographic erasure is needed, per-object DEKs and strict tracking of copies/dependencies help; still audit everywhere data/keys could reside.

## 17. Auditing and Key Inventory: Making Separation Visible

### 17.1. Minimum Key Inventory Record

~~~yaml
kekId: billing-kek-v3
keyClass: KEK
service: billing
environment: production
tenantScope: tenant-A
providerReference: "kms://account/region/opaque-key-ref"
origin: KMS_GENERATED
approvedWrappingProfile: APPROVED-KMS-WRAP
state: ACTIVE
ownerRole: billing-platform
custodianRole: crypto-operations
cryptoperiodPolicyRef: "policy/billing-kek"
allowedOperations:
  - WRAP
  - UNWRAP
rotationDueRef: "schedule/approved-rotation"
dependencyIndexRef: "inventory/wrapped-dek-index"
recoveryPolicyRef: "policy/billing-recovery"
auditRef: "evidence-store://key-operations"
~~~

Inventory stores **metadata and references**, never raw KEKs/DEKs. DEKs can be tracked indirectly via **object IDs, wrapped DEK references, and KEK versions** without creating individual inventory rows for millions of DEKs; what matters is reconciling dependencies.

### 17.2. Events to Audit

| Event | Useful Evidence |
| --- | --- |
| **Create/Import KEK** | Key ID, origin, algorithm, owner/custodian, approval |
| **GenerateDataKey/Wrap** | Workload, key ID/version, timestamp, result, safe context metadata |
| **Unwrap/Decrypt** | Principal, operation, key, result, request ID, anomalous volume |
| **Grant/KeyPolicy change** | Principal, before/after, approver, change ticket |
| **Rotate/Rewrap** | Old/new KEK, count of updated envelopes, errors, checkpoints |
| **Re-encrypt DEK/data** | Object version, old/new DEK references, result |
| **Backup/Restore** | Recovery test results and key dependencies |
| **Disable/Revoke/Destroy** | Reason, approvals, state transition, dependency check |
| **Exception/Break-glass** | Scope, risk owner, expiry, post-use review |

**Never log raw DEKs/KEKs, passwords, recovery shares, sensitive plaintext, or TLS traffic secrets.** KMS context is usually non-secret, yet appears in audits and can reveal tenant/object metadata, so control access and minimize it.

### 17.3. Separation of Duties

- **Key owner** decides purpose/risk/retention.
- **Key custodian** guards KEK lifecycle/recovery per runbook.
- **Key admin** implements policies/grants without arbitrary data read rights.
- **Application owner** owns business authorization, AEAD format, and key usage in code.
- **Security reviewer/auditor** evaluates IAM/key inventory/audits and verifies closure independently.
- **Risk approver** accepts time-bound, scoped exceptions with compensating controls.

High-risk root/KEK actions may require **dual control, HSM quorum, and split knowledge** where appropriate. Never confuse dual approval with m-of-n key material splitting.

## 18. Real-World Scenario A: Changing a KEK Without Re-Encrypting 10 Million Records

### 18.1. Context

`BillingService` holds 10 million invoices. Each invoice uses its **own DEK**; all DEKs are wrapped under **KEK-v1** in KMS. On rotation schedule, the organization must move to **KEK-v2**.

The wrong approach is decrypting and re-encrypting all 10 million invoices when **DEKs have not leaked** and AES-GCM data ciphertexts still meet policy. That creates heavy I/O, prolongs plaintext exposure, and risks unnecessary outages.

### 18.2. Controlled Rewrap Plan

1. Create KEK-v2 matching policy profile in KMS; verify key state/attributes/IAM.
2. Switch **new writes** to wrap under KEK-v2 once application readiness passes.
3. Migrate old envelopes: KMS unwraps/rewraps each invoice's DEK via an API that does not export DEKs if supported by the provider.
4. Atomically write **new wrapped DEK, KEK reference/version, and migration marker**.
5. Keep **data ciphertext/nonce/tag** unchanged.
6. Test decrypting high-risk samples, catching context or metadata errors.
7. Track success/failure counts and ensure idempotent reruns.
8. Inventory old backups/archives still relying on KEK-v1.
9. Test restoring across all sources; deprecate and destroy KEK-v1 only when dependency review allows.

### 18.3. Decision Criteria

**Choose rewrap** when you want to replace the DEK protection layer **without changing the DEK itself**, and KEK-v1 shows no sign of raw compromise endangering copied wrapped DEKs.

If root/KEK-v1 was exposed alongside protected data, merely rewrapping the live database **does not protect historical copies**. Incident responders must then evaluate **re-encrypting under new DEKs** and handling exposed data.

## 19. Real-World Scenario B: Non-Exportable KMS Yet Service Account Has Overbroad Decrypt

### 19.1. Context

`PaymentService` uses an HSM-backed KEK to wrap DEKs. The KEK is non-exportable with zero evidence of raw key export. However, a reporting service account holds **KMS Unwrap/Decrypt** permissions across multiple KEKs outside its duties.

### 19.2. Why Separating KEK from DEK Is Not Enough

If an attacker steals the service account's credentials, they can:

- Call KMS to unwrap many encrypted DEKs.
- Use returned plaintext DEKs to decrypt ciphertexts stolen from databases/backups.
- Bypass application business authorization by calling KMS directly with broad privileges.
- Issue high request volumes over time while the raw KEK stays inside the HSM.

Thus **non-extractable protects the raw KEK**, not **permission to use the KEK**.

### 19.3. Response

- Revoke/narrow grants to approved scope and block suspect credentials.
- Reconcile effective IAM permissions including groups, assumed roles, resource-based grants, and cross-account paths.
- Inspect KMS Unwrap/Decrypt audits, key ID sets, timestamps, and principals.
- Assess which ciphertexts/DEKs were accessed and whether re-encryption is required.
- Add DENY/least-privilege tests prior to granting rights in CI/IaC.
- Separate key admins from data-access workloads, using time-bound grants where appropriate.
- If active misuse is detected, trigger **incident response immediately**, rather than waiting for periodic access reviews.

**Do not simply rotate the KEK if grants on KEK-v2 remain overly broad;** fix the permission path.

## 20. Real-World Scenario C: Tenant B Copies Tenant A's Envelope

### 20.1. Context

Two tenants share one application KEK for operational reasons; each record has its own DEK. A tenant B attacker copies an envelope belonging to tenant A from storage and submits it to B's API.

If the application simply reads the key ID in the envelope, calls KMS Unwrap, and decrypts with the DEK, it can expose A's data. A shared KEK does not automatically enforce tenant identity.

### 20.2. Required Control Layers

~~~text
Authenticated caller tenant = B
Requested object belongs to tenant = A
                   |
                   v
Business authorization: DENY
                   |
         Do not call KMS Unwrap
~~~

Even if an API route misses business checks, **wrap context/AAD** and **data AAD** should bind trusted tenant/object/purpose:

- Wrap context binds **tenant A / object X**, preventing tenant B from swapping to context B.
- Data ciphertext AAD binds **tenant A / object X**; wrong context causes tag failure.
- KEK selection/mapping is controlled, never taken unconditionally from user-supplied headers.
- IAM minimizes principal B's ability to invoke KEK operations on scope A.

### 20.3. What to Avoid

Never say "we have AAD, so we don't need authorization checks." AAD confirms data binds to context A, yet a caller might supply context A unless the API enforces **principal→resource**. You need both **authorization** and **cryptographic binding**.

## 21. Real-World Scenario D: Backup Has Valid Checksum Yet KEK Was Deleted

### 21.1. Context

A storage team protects files using per-file DEKs and KEK-v1. After rotating to KEK-v2, their verification job scanned only live objects. An offline backup vault still held wrapped DEKs under KEK-v1. KEK-v1 destruction completed with no recovery copy remaining.

### 21.2. Consequences

- Ciphertexts in backups are intact; checksums match.
- Wrapped DEKs still exist, yet **no valid unwrap path remains**.
- DEKs cannot be recovered to decrypt files, even though AES-256-GCM was never broken.
- If this was the sole copy, data is permanently lost.

### 21.3. Preventive Measures

- Maintain a dependency index linking **KEK versions, wrapped DEKs, datasets, and backup retention**.
- Run restore tests against representative backups prior to destruction.
- Include offline snapshots in rewrap/re-encryption plans.
- Never allow a single person to request, execute, and confirm destruction of a high-tier KEK.
- Alert on KMS pending deletion events.
- Verify recovery/quorum mechanisms and credential lifecycles.

Lesson learned: envelope encryption provides **confidentiality and flexibility**, yet mismanaged lifecycles can destroy **availability**.

## 22. Common Anti-Patterns

| Anti-Pattern | Consequence | Proper Practice |
| --- | --- | --- |
| **Same raw key as DEK and KEK** | Confused purpose, larger blast radius, painful rotation | Generate two distinct keys and separate usage |
| **One system-wide DEK** | Single leak exposes all tenants' data | Choose granularity per object/batch/tenant |
| **Using KEK to encrypt all data directly** | Heavy KMS load, hard to tier and scope usage | Use DEKs for bulk data, KEK for key material |
| **Wrapping DEK with raw AES-ECB/CBC** | Lacks integrity/key-wrapping semantics | KMS wrapping or approved AES-KW/KWP/AEAD |
| **Repeating AES-GCM wrap nonces under KEK** | Risk to key blob confidentiality and integrity | Nonce allocation, usage limits, provider strategy |
| **Treating rewrap as data re-encryption** | Misjudges raw DEK compromise risk | Distinguish KEK rotation from DEK replacement |
| **Omitting KEK version** | Unknown which key opens wrapped DEK | Versioned envelopes and trusted registry |
| **Trusting client-supplied `keyId`** | Wrong KEK or cross-tenant access | Resolve from trusted policy and resource |
| **Data AAD not binding object** | Ciphertext swapped across resources | Canonical AAD with tenant/object/purpose |
| **KMS context containing passwords/tokens** | Secrets may leak in logs | Non-secret minimal context |
| **Falling back on GCM tag failure** | Fail-open/downgrade | Reject; migrate legacy under separate policy |
| **Granting all apps Decrypt on all KEKs** | Abuses KMS to extract DEKs | Least privilege and access reviews |
| **Skipping audit because KEK is non-exportable** | API misuse goes undetected | Audit Unwrap/Decrypt and anomaly alerts |
| **Storing raw DEK in DB/logs** | DB/log breach becomes raw key compromise | Wrapped DEK only; restrict RAM/dumps |
| **Caching DEK indefinitely** | Slow revocation, expanded key exposure | Bounded TTL, invalidation, policy |
| **Rewrap updates blob without updating version** | Data unreadable after crash | Atomic envelope update |
| **Destroying KEK right after rotation** | Old backups cannot restore | Dependency check + restore tests |
| **Using KEK deletion to erase one record** | Can break unrelated records | Per-object DEKs and crypto-erasure policy |
| **Ignoring replay/rollback** | Valid old envelope replaces new state | Version ledger/idempotency and state checks |
| **Assuming KEK/DEK stops attackers who already got plaintext** | Misjudges incident impact | Address exfiltration and key usage/material compromise |

## 23. KEK–DEK Separation Implementation Checklist

### Design and Key Generation

1. Are **data-encrypting DEKs** clearly separated from **DEK-wrapping KEKs**?
2. Are DEKs/KEKs generated with appropriate **CSPRNG/KMS/HSM**, with zero raw key reuse?
3. Are key types, sizes, algorithms, wrapping profiles, and purposes policy-approved?
4. Is DEK granularity (object/batch/tenant) chosen per the threat model?
5. Are KEKs stored in an approved boundary, non-exportable when required?
6. Is it defined which use cases may use KMS `GenerateDataKey` returning plaintext DEKs?
7. Are raw DEKs controlled in RAM/heap dumps/logging/metrics?
8. Are ECB and unauthenticated CBC forbidden for wrapping DEKs?
9. If using AES-GCM for wrap, is nonce uniqueness under the KEK designed?
10. If using AES-GCM for data, is nonce uniqueness under the DEK designed?

### Envelope, Context, and Authorization

11. Are **data ciphertext, data nonce, and tag** stored completely?
12. Are **wrapped DEK, key ID/version, and required wrapping algorithm/context** stored?
13. Are **tenant, object, purpose, and schema version** bound via appropriate AAD?
14. Do AAD and encryption context use canonical, clearly versioned encoding?
15. Does the key resolver use a **trusted registry**, never arbitrary client key IDs?
16. Is `principal → tenant → resource` checked before KMS Unwrap?
17. Are KMS grants scoped by principal, key ID, and operation?
18. Do **`ChangePolicy`/`CreateGrant`** permissions enforce SoD and auditing?
19. Is KMS encryption context kept distinct from business authorization?
20. Are raw secrets and unnecessary PII excluded from context/AAD?
21. Do authentication tag failures always **fail closed** with no unsafe fallback?
22. Is anti-replay/rollback implemented where business objects require freshness?

### Rotation and Lifecycle

23. Are **KEK rewrap** and **DEK re-encrypt** clearly distinguished?
24. On KEK rotation, does migration atomically update blob + reference/version?
25. Are checkpoints, retries, idempotency, and concurrent-write cutovers implemented?
26. Is there a dependency inventory tracking KEK versions and wrapped DEKs?
27. Can old KEKs Unwrap historical data per policy for as long as needed?
28. Before destroying a KEK, are dependency reviews, approvals, and restore tests completed?
29. On DEK exposure, is there a plan to **replace DEKs and re-encrypt**?
30. On KEK exposure, are old copied wrapped blobs also assessed?
31. On IAM abuse, are audits and lists of unwrapped data/DEKs assessed?
32. Are cryptoperiods, owners/custodians, and key states reviewed periodically?

### Operations, Backup, and Audit

33. Are DEK cache lifetimes and revocation lag bounded?
34. Do KMS/HSM outages have safe degraded modes with zero plaintext fallback?
35. Do restore tests verify **KEK access + wrapped DEK + data metadata**?
36. Are recovery shares/quorums/operator roles governed and tested across handoffs?
37. Is deleting a shared KEK barred from erasing single records outside blast radius?
38. Do KMS Wrap/Unwrap, grant, rotation, and deletion audits preserve integrity?
39. Are evidence/logs free of raw KEKs/DEKs/private keys and sensitive plaintext?
40. Are there negative tests for wrong tenant, tag, key reference, and key state?
41. Are abnormal Decrypt/Unwrap access and key usage volumes monitored?
42. Is ciphertext verified unchanged yet still decryptable post-rewrap?
43. Are data format/algorithm versions managed for migration without downgrade?
44. Are responsibilities clear among key owner, custodian, administrator, and auditor?
45. When changing providers/regions, are key portability/recovery and IAM planned?

## 24. Self-Check Questions

**Q1.** How do a KEK and a DEK differ?

**Answer:** A DEK **Encrypts/Decrypts data**, while a KEK **Wraps/Unwraps DEKs**. They are distinct key materials with separate purposes, permissions, and lifecycles. Both may be AES keys, yet should never share the same raw key.

**Q2.** Why not create a separate KEK for every record and use it to encrypt data directly?

**Answer:** Small KMS-managed payloads can be valid use cases, yet for bulk data this adds KMS calls, quota usage, latency, and blurs key purpose. Envelope encryption lets **a few KEKs protect many DEKs**, while apps use DEKs for data.

**Q3.** A database stores ciphertext and wrapped DEKs. If an attacker only copies the database, can they unwrap on their own?

**Answer:** Not from those two blobs alone if the KEK stays secret and algorithms/implementations are sound. Still, attackers may exploit **KMS grants, app credentials, metadata, or backup/KEK compromise**; protect permissions and environments too.

**Q4.** Can a non-exportable KEK be abused?

**Answer:** Yes. A principal holding **KMS Unwrap/Decrypt** rights can retrieve plaintext DEKs via API depending on the provider; non-exportable does not mean safe from unauthorized use.

**Q5.** Does KEK rotation always require re-encrypting all data?

**Answer:** No. **Rewrap** re-protects the same DEK under a new KEK while leaving data ciphertext/nonce/tag untouched. If the DEK leaked or risk assessment requires replacing the data key, **re-encrypt** is needed.

**Q6.** Raw KEK-v1 was stolen along with old wrapped DEKs and ciphertexts; is rewrapping live data enough to fix it?

**Answer:** No. The attacker can unwrap those stolen old DEKs. Assess **DEK/data impact**; new DEKs and re-encryption may be needed, as rotation cannot revoke already-copied data.

**Q7.** A DEK leaked while the KEK remained safe. Is rewrapping the DEK under a new KEK enough?

**Answer:** No. The attacker already holds the DEK to decrypt ciphertexts under it. Replace the **DEK** and re-protect affected data.

**Q8.** Can the same `nonce-wrap` be reused across different wraps under one AES-GCM KEK?

**Answer:** No. **Nonce reuse under the same GCM key** breaks confidentiality and integrity. Each layer needs a per-key nonce strategy matching scale and limits.

**Q9.** Can KMS encryption context replace business authorization?

**Answer:** No. Context protects/binds wrapping operations, yet the app must verify **which principal may access which tenant and object**. Data ciphertext AAD is a separate mechanism.

**Q10.** Can an envelope with a valid tag still be replayed?

**Answer:** Yes. An attacker can replay an older envelope that still validates cleanly. If freshness is required, use a **version/sequence/state ledger, idempotency, or anti-rollback**.

**Q11.** Why must a key ID be paired with a version and trusted mapping?

**Answer:** Aliases change targets on rotation; old data must open with the exact historical material. If an attacker chooses arbitrary key references, key confusion/cross-tenant risks follow.

**Q12.** After a KEK rewrap, which bytes can stay unchanged?

**Answer:** When the DEK stays unchanged without data re-encryption, **data ciphertext, data nonce, and data tag can stay unchanged**. Changes occur in **wrapped DEK, wrapping nonce/tag/context, and KEK reference/version**.

**Q13.** Why must KEK-v1 not be deleted right after switching new writes to KEK-v2?

**Answer:** Old data/backups may still hold wrapped DEKs under KEK-v1. Complete dependency inventory, migration/rewrap, restore tests, and approvals prior to destruction.

**Q14.** Per-object DEKs shrink blast radius, at what cost?

**Answer:** More wrapped key metadata and potentially higher KMS calls/cost, though policy-compliant batching/caching can help. It isolates DEK exposure and bounds encryptions per DEK.

**Q15.** Should plaintext DEKs be cached indefinitely to avoid KMS calls on read?

**Answer:** No. Caching extends secret lifetime, widens app compromise impact, and delays revocation. If allowed, enforce TTL, limits, tenant isolation, invalidation, and an incident plan.

**Q16.** Does a matching backup hash/checksum prove the backup is decryptable?

**Answer:** Not yet. Retain **wrapped DEKs, KEK/versions, KMS context, nonces/tags/AAD, trust/key registry, and restore rights**, and run decryption tests.

**Q17.** Why might a Java demo use AES-GCM for DEK wrapping while production considers KMS?

**Answer:** The demo shows two AEAD layers with separate keys/nonces/AAD; it keeps **raw KEKs inside the JVM** and lacks IAM/HSM/large-scale nonce management. KMS/HSM holds KEKs inside a security boundary and controls Wrap/Unwrap permissions.

**Q18.** During a KMS outage, can the app temporarily save plaintext instead of ciphertext?

**Answer:** No. That is fail-open and breaks confidentiality. Use retry/backoff, HA, or fail closed per an analyzed degraded-mode policy—never drop encryption.

**Q19.** Must a KEK custodian have permission to decrypt every invoice?

**Answer:** No. A custodian can manage key lifecycle/backups/rotation without **business authorization or KMS Unwrap** on data. Enforce separation of duties and review effective access.

**Q20.** Does a system separating KEK and DEK automatically stop data tampering?

**Answer:** No. You need **AEAD/tag verification, valid nonces/AAD, trusted key mappings, IAM, and authorization**, plus rollback protection when required. Key tiering is an architectural foundation, not a replacement for the remaining controls.

## 25. Conclusion

**Separating KEK from DEK is the central principle of envelope encryption.** DEKs encrypt data; KEKs protect DEKs. This structure **reduces where high-value management keys must live, isolates permissions, allows tuning data granularity, and lets KEKs rotate via rewrap without necessarily re-encrypting all ciphertext**.

In Java systems, the application layer must enforce **AES-GCM nonces, authentication tags, canonical AAD, tenant/resource authorization, and raw DEK lifetimes**. KMS/HSM should govern KEKs via **key references, IAM grants, wrapping operations, auditing, and recovery policies**. A **non-exportable** model does not eliminate **API misuse** risk; KEK rotation does not substitute for **DEK re-encryption** when DEKs or historical data are exposed.

**KEK–DEK separation delivers value only when key material, usage rights, lifecycles, metadata, and control evidence are consistently separated and governed.**
