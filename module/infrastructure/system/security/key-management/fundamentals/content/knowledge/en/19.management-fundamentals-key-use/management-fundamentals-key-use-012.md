# Key Separation by Data Class: Partitioning Key Usage Scope by Data Sensitivity

> **Chapter:** Key use  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

An e-commerce platform may simultaneously store a public product catalog, internal operational reports, customer contact details, identity verification documents, and highly sensitive payment data. If every record is encrypted with a **single AES key**, or all DEKs are wrapped under **one KEK with Decrypt granted to every service**, a key exposure or KMS abuse incident can spill over into data with a completely different purpose. Conversely, creating a separate root key for **every column, record, and label** without governance invites key explosion, complicating rotation, recovery, and operations.

**Key separation by data class** is a design in which **data classification** becomes one of the inputs determining **which key is used, which principals may invoke cryptographic operations, which cryptoperiod applies, and the blast radius if a key or key-usage permission is compromised**. It is part of **key usage policy** and data governance, not merely a key naming convention.

For example, application logs may belong to *Internal*, customer profiles to *Confidential*, and identity-document images to *Restricted*. A design may use a **separate KEK per class or data group**, generate **per-object DEKs**, and further split by tenant, region, or purpose when the threat model demands. However, **a `Confidential` label in JSON creates no protection on its own**: the system must rely on trusted classification, IAM/KMS/HSM grants, object authorization, and auditing.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson connects the topic to the key lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction**, symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, least privilege, and auditing.

After this lesson, you can:

- Distinguish **data class**, *tenant/security domain*, *key purpose*, and *key material version*; avoid collapsing them into a single `keyType` field.
- Build a **policy matrix** mapping data classes to key scope, algorithms, access controls, rotation, retention, and complementary controls.
- Choose among **one KEK per class**, KEKs by **tenant + class + purpose**, and **per-object DEKs** according to blast radius and operability.
- Design records using **AES-GCM + wrapped DEK + immutable key reference**, binding data class into metadata/AAD and preventing **classification downgrade**.
- Distinguish **class transitions** from **KEK rotation**, **DEK rewrapping**, and **DEK replacement with re-encryption**.
- Explain why key separation does not replace **IAM, object authorization, data minimization, tokenization, DLP, or access reviews**.
- Read a Java 17 example of **policy-aware encryption/decryption**, recognizing the limits of a mock registry compared to real KMS/HSM.
- Create runbooks, negative tests, inventories, checklists, and incident workflows when data class or keys are compromised.

## 1. What is a data class and why does it relate to key use?

**Data classification** is the process of assigning a protection level or tier to data based on **sensitivity, disclosure impact, integrity requirements, retention obligations, and access permissions**. An illustrative classification scheme:

| Data class | Examples | Illustrative impact | Typical protection direction |
|---|---|---|---|
| **PUBLIC** | Published product catalog, public user guides | Low confidentiality impact; integrity still matters | HTTPS, integrity/access control, signing key protection if applicable |
| **INTERNAL** | Internal reports, non-public configs | Leaks affect operations | Internal group IAM, encryption at rest/in transit, audits |
| **CONFIDENTIAL** | User profiles, contract details, email/phone | Privacy, commercial, and legal liability risks | Data-owner ACLs, narrow KEK/DEK scope, retention, masking |
| **RESTRICTED** | Sensitive identity records, top business secrets, special documents | Severe impact if leaked or tampered | Stronger isolation, JIT/approval controls, KMS/HSM, dedicated monitoring |

**This is only an example taxonomy**, not a legal standard or mandatory classification. Organizations may use *Public / Internal / Confidential / Highly Confidential*, data-type tags, or multi-dimensional labels. *Restricted* carries specific meaning per company policy; requirements under PCI DSS, personal data protection, or state secrecy must be determined **against the actual applicable scope and regulations**, never inferred solely from a label.

### 1.1. “Sensitive” is not just about secrecy

A public root certificate usually needs no secrecy, yet its **authenticity** is critical. A balance ledger may need both **integrity** and confidentiality. A private signing key may require non-exportability even though it never performs direct encryption.

Hence class is only **one input** into key policy; you must also consider:

- **Key purpose:** Encrypt/Decrypt, Wrap/Unwrap, MAC, Sign/Verify, Derive.
- **Data and usage events:** storage, transit, sharing, analytics, backups.
- **Security domain:** tenant, account/project, region, workload, environment.
- **Retention and historical decryption horizon:** how long must ciphertext remain readable?
- **Blast radius:** if a key or KMS permission is abused, what is the exposure scope?

### 1.2. Never confuse “a data class” with “an algorithm”

A class name like `CONFIDENTIAL` does not specify AES-GCM, SHA-256, RSA-OAEP, or Ed25519. **Algorithms/suites** must be chosen based on the operation and threat model. For instance, *Restricted* data does not require “AES-512” (not a standard AES key size); it may use **properly configured AES-256-GCM**, paired with stricter permissions, partitioning, audits, and lifecycle governance.

## 2. Goals of separating keys by class

Good design aims for six outcomes:

1. **Limit blast radius:** compromising a key for *Internal* data does not unlock *Restricted* data.
2. **Eliminate excess privilege:** internal reporting services cannot invoke Unwrap/Decrypt on the KEK protecting identity documents.
3. **Separate cryptoperiods and retention:** classes with different usage/decryption lifespans follow tailored rotation/retirement schedules.
4. **Clarify owners and accountability:** data-owning teams approve key policies and exceptions.
5. **Strengthen verification and auditing:** clearly identify which keys protect which record groups, which principals use them, and which classes show anomalies.
6. **Support migrations:** when data is upgraded or downgraded in class, it is clear how metadata, permissions, DEKs/KEKs, and ciphertext must change.

Key separation **cannot achieve these alone** if one principal holds `Decrypt` across **all** keys, or if sensitive-class DEKs are cached and shared within the same low-trust process.

### 2.1. Visualizing blast radius

```mermaid
flowchart TD
    SHARED["Single KEK shared across all classes"] --> I["Internal DEK"]
    SHARED --> C["Confidential DEK"]
    SHARED --> R["Restricted DEK"]
    BAD["Shared KEK compromise / overly broad Decrypt"] --> SHARED
    SEP["Separate KEK by class + purpose"] --> KI["KEK-Internal"]
    SEP --> KC["KEK-Confidential"]
    SEP --> KR["KEK-Restricted"]
    KI --> DI["Internal DEKs"]
    KC --> DC["Confidential DEKs"]
    KR --> DR["Restricted DEKs"]
    G["Distinct IAM/ACL per domain"] --> KI
    G --> KC
    G --> KR
```

The diagram shows **risk partitioning potential**, not an absolute guarantee. If a service holds rights on all three KEKs, or an attacker compromises a KMS administrator able to override every policy, the blast radius can still span everything.

## 3. Threat model: missing or flawed key separation

| Threat | Scenario | Countermeasure |
|---|---|---|
| **Shared-key compromise** | One KEK unwraps DEKs across multiple classes | Partition KEKs by data class and risk dimensions |
| **IAM wildcard** | *Internal* workload calls KMS Decrypt on *Restricted* | Least privilege, resource policies, effective permission tests |
| **Classification downgrade** | Client switches label *Restricted* to *Internal* before Encrypt | Server-side class, policy gate, reject self-declared classes |
| **Metadata tampering** | Attacker alters `dataClass` or `keyRef` inside encrypted record | Authenticated context/AAD, canonical encoding, trusted registry |
| **Cross-tenant oracle** | Service holding system-wide per-class KEK decrypts another tenant's data | Object authorization + tenant-bound key references/contexts |
| **Out-of-scope DEK reuse** | Same raw DEK encrypts both *Internal* and *Restricted* | Per-object/class DEKs or approved scope |
| **Key alias confusion** | Rotation updates alias; legacy records lose their key version | Immutable wrapping key references, read resolver |
| **Mixed-content records** | One row holds both public and restricted fields, labeled at low class | Derive class from highest-sensitivity field or split field protection |
| **Class-blind backups** | *Restricted* archives stored under *Internal* KEK | Class-preserving backup policy, restore tests |
| **Log/cache leak** | Plaintext or raw DEK lands in logs of low-privilege service | Runtime hardening, redaction, DEK lifetime controls |
| **Premature key deletion** | Retiring Confidential KEK while legacy records still need it | Dependency inventory, retention & restore drills |
| **Admin insider** | One operator both modifies class policy and issues grants | SoD, JIT/dual control, independent audits |

### 3.1. Data classification is a control-plane decision

A record containing `dataClass=INTERNAL` is not enough to drive encryption if clients can self-assert it. Establish:

- **Who classifies?** Schema/data catalog, rule engine, verified owner, or policy service?
- **Who may change class?** Data owner, security approver, or approved workflow?
- **When is class assigned?** Ingestion, transformation, export, backup, and sharing?
- **How is class preserved?** Through joins, aggregations, replication, or restores?

If classification metadata can be downgraded unchecked, key partitioning can be **bypassed before KMS is ever invoked**.

## 4. Choosing key partitioning granularity

**Granularity** determines how much data a key protects and how well management scales.

| Model | Example | Strengths | Trade-offs |
|---|---|---|---|
| **Single system-wide KEK** | `global-kek` | Simple, minimal key resources | Wide blast radius, hard to split permissions/lifecycle |
| **KEK per data class** | `kek-confidential` | Clear sensitivity-based policies | Multiple tenants may still share one key |
| **KEK per tenant + class** | `tenant-A/restricted/kek` | Stronger tenant and class isolation | Higher key count, quotas, IAM/policy complexity |
| **KEK per tenant + class + purpose** | `tenant-A/restricted/at-rest/kek` | Separates key usage and blast radius | Lifecycle/registry management requires automation |
| **KEK adding region/domain** | `region-X/tenant-A/...` | Satisfies residency/security boundaries | Harder DR and cross-region data movement |
| **Per-object/field DEK** | `DEK-order-123` | Small blast radius per raw DEK, flexible rewrap | Large volume of wrapped DEKs and nonce/key metadata |

A common architecture uses **KMS KEKs at an appropriate scope** (e.g., tenant + class + purpose) and **ephemeral per-object or per-approved-batch DEKs**. This balances risk isolation against KMS resource counts.

### 4.1. “Exactly one key per class” is not mandatory

The *Restricted* class may require **multiple KEKs** across tenants, key purposes, or boundaries. Conversely, *Internal* data may share a KEK inside one security domain if policy and threat model allow. **Classification is an input for scoping, not a rigid formula.**

### 4.2. Never share keys among Sign, HMAC, and Encrypt

A Confidential data key may be an **AES DEK**. An Ed25519 signing key for Confidential records serves an entirely different purpose. Never attach `class=CONFIDENTIAL` and reuse the same raw bytes for AES Encrypt, HMAC, and Sign. Separate by **cryptographic usage/purpose** and enforce key attributes/KMS operations.

## 5. Key hierarchy: class-scoped DEKs and KEKs

For stored data requiring confidentiality, an envelope encryption model:

```mermaid
flowchart LR
    POLICY["Trusted data-class policy"] --> SELECT["Select tenant/class/purpose key scope"]
    SELECT --> KMS["KMS/HSM: scoped KEK"]
    SOURCE["Plaintext record"] --> ENC["AEAD Encrypt with DEK"]
    DEK["Fresh per-object DEK"] --> ENC
    DEK --> WRAP["Wrap DEK under matching KEK scope"]
    KMS --> WRAP
    WRAP --> W["Wrapped DEK + immutable KEK ref"]
    ENC --> CT["Ciphertext + nonce + tag + AAD schema"]
    W --> STORE["Encrypted record"]
    CT --> STORE
```

### 5.1. Two key tiers do not mean encrypting bulk data twice

The DEK directly encrypts payload data once; the KEK **only wraps the DEK**, avoiding running KMS Encrypt over every megabyte/gigabyte. Across many objects, this:

- Reduces top-level KMS key resource counts.
- Enables **per-object DEKs**, shrinking blast radius if a raw DEK leaks.
- Supports **DEK rewrapping** on KEK rotation without necessarily re-encrypting all bulk data.
- Lets KMS/HSM keep KEKs **non-exportable** while workloads handle temporary raw DEKs only if the design requires it.

### 5.2. Key scope should be an explicit tuple

Example:

```text
KeyScope = {
  environment: "prod",
  region: "vn-south",
  tenantId: "tenant-A",
  dataClass: "RESTRICTED",
  purpose: "DATA_KEY_WRAP"
}

activeWrappingKeyRef = "kms://prod/vn-south/tenant-A/restricted/wrap-v3"
```

This is an **illustrative identifier**, not any provider's URI syntax. Real metadata must resolve to an **immutable key object/material version**, carrying owner, createdAt/provenance, allowed operations, retention, and audits.

### 5.3. Key references are not secrets, nor are they permissions

Knowing a key ID does not authorize `Unwrap`. Key references may sit beside ciphertext, yet must be **checked against a trusted scope/registry**. Never treat a client-supplied key ID as an authorization token.

## 6. Determining class from trusted sources: stop client downgrades

For structured data, policy may specify:

- `productName` belongs to *Public*.
- `employeeWorkEmail` belongs to *Internal* or *Confidential* per policy.
- `customerAddress` belongs to *Confidential*.
- `identityDocumentImage` belongs to *Restricted*.

These decisions must originate from a **schema/catalog and data-owner policy**, or a trusted classification pipeline. An HTTP request claiming `dataClass=PUBLIC` must never downgrade an identity document image belonging to *Restricted*.

### 6.1. Where is classification attached?

| Granularity | Advantage | Risk / trade-off |
|---|---|---|
| **Dataset/table** | Easy schema-level governance | May under-protect if new sensitive fields appear |
| **Record/object** | Fits per-object envelopes and document stores | Mixed-content records typically adopt the highest class |
| **Field/column** | Fine-grained access and encryption | Complex querying/indexing/rotation and numerous DEKs |
| **Blob/attachment** | Suited for ID images and private documents | Must inherit owner scope and metadata |
| **Derived dataset** | Separates raw sources from aggregates | Easy to **launder data class** after JOIN, export, or aggregation |

If a document blends public descriptions and sensitive ID numbers and is encrypted under **one DEK**, that DEK must take the **class sufficient for the most sensitive portion**, unless fields are split under a controlled architecture.

### 6.2. Policies for derived data and copies

An aggregate report drawn from Confidential records does not automatically become Public; small cohorts or linkability can still leak personal details. Define explicit rules:

1. **Class propagation:** derived artifacts inherit protection or undergo re-evaluation.
2. **Declassification:** only authorized parties may downgrade class after verification (e.g., genuine anonymization).
3. **Export boundaries:** CSV/PDF exports, backups, caches, logs, and analytics marts must not strip class.
4. **Reclassification evidence:** log who decided, policy version, rationale, and object revision.

**Strong encryption will not stop data exfiltration through an under-classified report.**

### 6.3. Encrypting metadata is not the source of truth for classification

A record storing `dataClass=RESTRICTED` can be AEAD-authenticated via AAD, yet record creation must **assign the right class upfront**. If a caller authorized to encrypt `PUBLIC` submits Restricted payloads, the GCM tag will still verify. Enforce a **server-side trusted classification gate before Encrypt**, not merely tag checks on Decrypt.

## 7. Policy matrix: how does class shape permissions and lifecycle?

The reference template below illustrates **authorization concepts**, not mandatory rotation intervals or certification compliance schedules.

| Control | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
|---|---|---|---|---|
| Confidentiality at rest | Per threat model/system | Encryption at rest and IAM | Scoped DEK/KEK, object ACLs | Security-domain-isolated KEK, tighter controls |
| New-use key selection | Purpose-based policy | Service/tenant scope | Tenant + class + purpose as fit | May add region/workload/security boundaries |
| Raw KEK | No distribution needed | Non-exported by design | Held inside KMS/HSM | Prefer non-exportable HSM/KMS-backed |
| Workload Decrypt | Only when decryption needed | Minimal internal roles | Identity + resource ACLs | JIT/approval controls when risk demands |
| Operations audit | Per infra/purpose | Access and policy changes | KMS calls + object access | Enhanced audit, anomaly detection, tamper resistance |
| Rotation/retention | Per purpose/cryptoperiod | Risk-based policy | Per sensitivity/dependencies | Potentially shorter new-use windows and more frequent reviews |
| Backup/DR | Ensure integrity/availability | Encryption per policy | Preserve KEK version mappings | Restore drills, custodians/SoD if required |
| Class transitions | Verify source | Promote upward when needed | Requires migration plan | Downgrade requires approval, check copies/exports |

### 7.1. “Higher class” does not necessarily mean longer key sizes

Standard AES key sizes are **128, 192, and 256 bits**. Many systems use **AES-256-GCM** for both Internal and Restricted data; the real differences lie in **key scope, IAM, authz, key-use restrictions, cryptoperiods, logging, and recovery**. Never claim a bigger key size repairs flawed authorization.

### 7.2. Separate Decrypt permissions from new Encrypt whenever possible

After rotation, Confidential KEK v1 can stop **wrapping new DEKs** while still allowing **unwrapping legacy DEKs** on unmigrated records. Logical model:

```text
scope: tenant-A / CONFIDENTIAL / DATA_KEY_WRAP
  kek-v1: NEW_WRAP_DENIED, LEGACY_UNWRAP_ALLOWED (per policy)
  kek-v2: NEW_WRAP_ALLOWED, UNWRAP_ALLOWED

scope: tenant-A / RESTRICTED / DATA_KEY_WRAP
  kek-v1: completely separate key material and policy
```

**Note:** some cloud KMS `DisableKey` calls block **both** Encrypt and Decrypt; “legacy unwrap-only” may need enforcement via **IAM/grant separation, application logic, a broker service**, or provider-specific features rather than editing a registry label alone.

## 8. Data class and cryptographic purpose are two independent dimensions

Never share a key simply because assets carry the same class label:

| Asset | Example class | Cryptographic purpose | Appropriate key |
|---|---|---|---|
| Customer profile | CONFIDENTIAL | Encrypt/Decrypt | AES-GCM DEK, wrapping KEK |
| Payroll report | RESTRICTED | Encrypt/Decrypt | Dedicated DEK, separate KEK scope |
| Signed financial report | RESTRICTED | Digital Sign/Verify | Private signing key / trusted public key |
| Webhook payload | INTERNAL | HMAC Generate/Verify | Per-service/partner/purpose HMAC key |
| Offline backup | RESTRICTED | Encrypt/Wrapping | Backup KEK/key hierarchy with recovery policy |
| JWT claims | May carry CONFIDENTIAL | Sign/Verify tokens | Dedicated signing key; avoid sensitive unencrypted payloads |
| Public software artifact | PUBLIC | Code Sign | Private code-signing key still demands strict control |

### 8.1. Why Public artifacts still need tightly protected keys

An application signs public update packages using a private signing key. The artifact is Public, yet the **private signing key is not public**; exposing it lets attackers forge releases. **Payload data class does not define key material sensitivity**, because signing keys carry distinct integrity consequences.

### 8.2. MAC is not equivalent to a digital signature

HMAC relies on a shared secret; anyone possessing the raw key can forge a MAC. Granting the same HMAC key to multiple services weakens sender attribution. A KMS/HSM may offer GenerateMac/VerifyMac under policies, requiring **separated API permissions**—never assume “Verify access” is safe if a verifier receives the raw HMAC key.

### 8.3. Key reuse across classes and purposes

A DEK for Internal data must not be reused as an HMAC key or a wrapping key for Restricted data. That is a **key separation failure**, not just misnaming. Use independent key material or derive keys cleanly using a **domain-separated KDF** inside an evaluated protocol when derivation is genuinely required.

## 9. Record format: data class, wrapped DEK, key version, and AAD

An encrypted record for a data class should retain **all metadata required to decrypt after rotation**:

```json
{
  "formatVersion": 1,
  "recordId": "customer-87310",
  "tenantId": "tenant-A",
  "dataClass": "CONFIDENTIAL",
  "classPolicyVersion": "customer-classification-v4",
  "purpose": "CUSTOMER_PROFILE_STORAGE",
  "dataEncryption": {
    "scheme": "AES-256-GCM",
    "nonceB64": "<base64-nonce>",
    "ciphertextAndTagB64": "<base64-ciphertext-and-tag>",
    "aadSchemaVersion": 1
  },
  "dataKey": {
    "wrappedDekB64": "<base64-wrapped-dek>",
    "wrappingKeyRef": "kms://prod/tenant-A/confidential/wrap-v3",
    "wrapFormatVersion": 1
  }
}
```

Angle-bracketed strings are placeholders, **not valid ciphertext**. If a provider-managed encrypted data-key blob self-identifies its backing material version, some metadata serves mainly registry/audit needs. Always follow the **provider API contract**; never alter opaque ciphertext blobs.

### 9.1. Do not trust `dataClass` as authority

An attacker could modify JSON from `RESTRICTED` to `INTERNAL` or swap `keyRef` for another KEK. The decrypt path must:

1. Authenticate caller; authorize access to the **specific object**.
2. Retrieve class policy/owner mapping from a **trusted registry or schema**.
3. Confirm record metadata matches the expected class and allowed key scope.
4. Unwrap using the **exact key ID/version** recorded in inventory/KMS.
5. AEAD decrypt with original nonce/tag/AAD.

If class metadata mismatches, **fail cleanly**; never probe lower-class keys to “rescue” decryption.

### 9.2. Data AAD and wrapping AAD

In AES-GCM, AAD should bind **stable** fields:

```text
DATA_AAD_V1 = canonical(
    domain = "customer:data:v1",
    tenantId,
    recordId,
    dataClass,
    purpose,
    contentRevision
)

WRAP_AAD_V1 = canonical(
    domain = "customer:dek-wrap:v1",
    tenantId,
    recordId,
    dataClass,
    purpose,
    wrappingKeyRef
)
```

Data AAD and wrap AAD use separate **domain separation** strings. When rotating only the KEK and **rewrapping the same DEK**, data AAD can stay unchanged. If a record's data class changes while data AAD embeds the old class, **you cannot merely edit metadata** and preserve the data tag; execute an appropriate cryptographic migration.

### 9.3. Canonical encoding must be unambiguous

Never naively concatenate `tenant + class + recordId`. Pairs `("ab","c")` and `("a","bc")` serialize identically. Use **length-prefixing** or a standard canonical encoding with fixed field ordering; retain older schemas to decrypt historical records.

### 9.4. Nonces and DEK limits

- AES-GCM mandates **non-repeating nonces under the same DEK** across encryptions; decryption reuses the exact stored nonce.
- A common design uses a **fresh DEK per object** with a 96-bit CSPRNG nonce; still manage budgets if one DEK encrypts multiple revisions.
- KEK rotation **does not reset** an existing DEK's nonce history.
- Nonces may be stored non-secret, yet must remain authenticated/validated via tag and format checks.
- If nonce reuse happens, rotating the KEK is not enough; assess exposure and typically **replace the DEK and re-encrypt**.

## 10. IAM, KMS/HSM, and class-based access control

Reference policy sketch:

```text
Workload: profile-reader
  allow: ReadObject tenant-A / CONFIDENTIAL / customer-profile
  allow: KMS Unwrap via key scope tenant-A/CONFIDENTIAL/DATA_KEY_WRAP
  deny : KMS Unwrap tenant-A/RESTRICTED/*
  deny : KMS key export, policy change, destroy

Workload: id-document-processor
  allow: authorized object records with class RESTRICTED
  allow: scoped KMS Unwrap on tenant-A/RESTRICTED/DATA_KEY_WRAP
  deny : KMS key admin unless explicitly separated
```

These lines express **policy logic**, not AWS/Azure/GCP syntax. KMS providers vary in **key policies, grants, encryption contexts, versions, and audit semantics**.

### 10.1. Controls by principal, operation, and key scope

Grant principals strictly:

- **Specific key resources** for the needed tenant/class/purpose.
- **Specific operations** such as `Encrypt`, `Decrypt`, `Wrap`, `Unwrap`, `Sign` matching purpose.
- **Context conditions** when supported by the provider and bound to trusted workload/tenant attributes.
- **Time and origin constraints** where risk policies warrant.
- Never grant `CreateGrant`, `PutKeyPolicy`, or `ScheduleKeyDeletion` merely because Decrypt is needed.

### 10.2. SoD: those changing class policies must not freely read data

A platform operator deploying schemas should not automatically hold rights to **downgrade Restricted to Internal, grant themselves Decrypt, and export all records**. Apply **Separation of Duties (SoD)**:

| Role | Responsibility | Should not hold automatically |
|---|---|---|
| **Data owner/steward** | Class policy, purpose, retention, approved access | Raw KMS KEKs |
| **Security approver** | Approve exceptions, class downgrades, sensitive grants | Unrestricted Decrypt on all objects |
| **KMS/HSM operator** | Key creation/rotation/storage/recovery per plan | Unbounded permission to read customer records |
| **Application workload** | Encrypt/Decrypt matching authorized class and object | Key admin or unrestricted key grants |
| **Auditor** | Review key-use metadata/evidence | Plaintext or raw DEKs to verify logs |
| **Incident responder** | Containment, blast-radius sizing, rotation | Destroying keys without dependency clearance |

### 10.3. Non-exportable KMS does not mean non-abusable

Even if an HSM-held KEK never exports raw bytes, an attacker can abuse an authorized **Decrypt/Unwrap** principal to obtain DEKs. Therefore class isolation demands both **effective permissions** and **business-level authorization**. A role permitted KMS access for Restricted poses real risk if the app skips object ACLs.

### 10.4. Testing effective permissions

For `profile-reader`:

- Decrypting **Confidential** on an authorized object must succeed.
- Decrypting **Restricted** must fail **before or at KMS**.
- Altering `dataClass` in a record must not unlock broader access.
- Reading another tenant's object must fail **before Unwrap**.
- Calling KMS directly with the real role must prove **no bypass** exists outside intended scope.

## 11. Encrypt/Decrypt flow: selecting the right class and key scope

Classification must be treated as a **policy decision prior to KeyGen/Encrypt**, not a decorative trailing tag.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Application service
    participant P as Trusted classification and ACL
    participant K as KMS/HSM
    participant D as Encrypted storage
    C->>S: Submit object, request save
    S->>P: Verify owner/schema, determine class/purpose
    P-->>S: Class=CONFIDENTIAL, approved key scope
    S->>K: GenerateDataKey or Wrap DEK under class KEK
    K-->>S: Data key result + immutable key reference
    S->>S: AEAD Encrypt with tenant/class/object AAD
    S->>D: Ciphertext + nonce/tag + wrapped DEK + keyRef + schema
    C->>S: Request read record
    S->>P: Authenticate + authorize object + expected class
    P-->>S: Allow and expected class/purpose
    S->>D: Read encrypted record
    D-->>S: Ciphertext + key metadata
    S->>S: Validate scope/class/keyRef against trusted policy
    S->>K: Unwrap exact KEK key/version + context
    K-->>S: DEK or authorized key operation
    S->>S: AEAD Decrypt + verify tag
    S-->>C: Only data caller is authorized to read
```

### 11.1. Write-path verification sequence

1. **Authenticate writer** and check create/modify permissions.
2. **Derive class** from schema, catalog/owner policy; never trust self-declared classes.
3. Resolve **tenant, class, purpose, region, and active KEK** from the registry.
4. Generate DEK from a cryptographic RNG, or call GenerateDataKey / provider equivalent.
5. Construct nonce and AAD; encrypt payload via AEAD.
6. Wrap DEK under the **matching KEK scope**, never persisting raw KEKs in app storage.
7. Persist **ciphertext + tag + nonce + wrapped DEK + actual immutable keyRef + AAD schema + class provenance** in one logical transaction.
8. Audit the key-use decision and ensure responses omit plaintext/secrets.

### 11.2. Read-path verification sequence

1. Authenticate caller and **authorize object/tenant/purpose**.
2. Fetch expected class from a **trusted policy source**.
3. Load record; validate schema/class/keyRef/sizes and mappings.
4. Resolve the exact KEK **that wrapped** the DEK, not blindly the `current` alias.
5. Unwrap and check context/permissions; never iterate over keys trying each one.
6. Decrypt payload using matching DEK/nonce/AAD/tag; if tag verification fails, **return no plaintext**.
7. Log non-secret metadata and clear app-managed DEK buffers when feasible.

### 11.3. Reclassification cannot “rewrite history” via an alias

If a *Restricted* record was mistakenly encrypted under an *Internal* KEK, changing a registry alias to point to the Restricted KEK **does not move the raw DEK or ciphertext** into the stricter boundary. Handle it according to exposure: **rewrap** the DEK only if merely changing the wrapper suffices and the DEK never leaked; if the raw DEK was accessible to Internal workloads or material separation by class is required, use a **fresh DEK and re-encrypt**.

## 12. Data class transitions: upgrades, downgrades, and legacy data

Data classes change due to new laws, risk re-assessments, changing record content, or genuinely de-identified derivatives. Treat **reclassification as a policy-governed migration**, never a plain database string update.

### 12.1. Upgrading class from Internal to Restricted

Suppose records initially stored as Internal turn out to hold identity documents and must move to Restricted.

Steps:

1. Confirm policy, owner, and object set; **halt further writes under Internal**.
2. Inventory ciphertext, wrapped DEKs, caches, backups, exports, and existing grants.
3. Assess **who could read raw DEKs/plaintext** while data sat in Internal.
4. Provision the **Restricted key scope** with matching IAM and KMS/HSM policies.
5. Choose **rewrap** vs. **re-encrypt with new DEK** based on old-DEK exposure and class-separation requirements.
6. Apply **new data AAD** binding Restricted; if class appears in data AAD, updating class **must recompute ciphertext/tag under proper encryption**.
7. Commit `ciphertext/tag/nonce`, `wrappedDEK/keyRef`, class, policy version, and record revision atomically.
8. Test reads under a **Restricted principal**, plus negative tests confirming **Internal principals are denied**.
9. Revoke lower-class grants/copies/caches within system control, investigating exposure if prior access was broad.

If an Internal workload already copied DEKs or plaintext, upgrading class and swapping KEKs **does not make past exposures secret again**. Handle potential compromise and compliance obligations per policy.

### 12.2. Downgrading class from Restricted to Internal

Never downgrade class merely to save KMS quota or silence `AccessDenied` errors. Legitimate downgrades occur only after:

- Data is **genuinely anonymized** or sensitive portions are removed.
- Owner/security approver re-evaluates disclosure risk.
- New schema/derived datasets prove reduced sensitivity.
- Broader lower-class access and downstream copying impact are accepted.

A record retaining Restricted plaintext must not enter Internal merely by relabeling. When releasing a **de-identified copy**, treat it as a **new derived artifact** with its own DEK and ACLs while keeping the Restricted original under retention.

### 12.3. Rewrap or re-encrypt when changing classes?

| Case | Rewrap same DEK | Re-encrypt new DEK | Rationale |
|---|---|---|---|
| Rotating KEK in same class, DEK uncompromised, stable data AAD | Often appropriate | Not always required | Changes only wrapping layer |
| Upgrading class after raw DEK lived in lower-privilege services | **Insufficient** to shrink past exposure | Typically needed for fresh material isolation | Old DEK may have been copied |
| Moving Internal → Restricted when data AAD contains class | Cannot merely change metadata | Needs fresh AEAD Encrypt/tag | Changing AAD invalidates old tag |
| Data DEK compromised | Does not resolve thoroughly | Assess and usually replace DEK | Rewrapping keeps leaked raw DEK |
| Changing wrapping scope without changing business classification | Often appropriate | Per threat model | Distinguishes key migration from data reclassification |
| Publishing anonymized artifact from Restricted to Internal | Never merely rewrap | Create separate derived artifact/encryption | Content and usage rights changed |

**There is no rule that “every class change always demands re-encryption”** if class mapping and data AAD are designed independently; nevertheless, when the aim is **material isolation between two security domains**, rewrapping the same DEK seldom yields true isolation. Decide from **threat model, key exposure, and AAD**.

### 12.4. Transactions and concurrency during reclassification

```text
Worker A:
  Read revision 15: INTERNAL / KEK-Internal-v2
  Prepare new ciphertext under Restricted DEK/KEK
  Commit if revision==15 and policyEpoch==expected
  Success -> revision 16, RESTRICTED

Worker B:
  Already read revision 15 to update fields
  Commit expecting revision 15 -> CONFLICT
  Re-read revision 16, classify and encrypt as Restricted.
```

Prevent worker B from overwriting with Internal ciphertext after A upgrades class. Enforce **transactions/CAS**, expected revisions, class policy epochs, and idempotency; on conflict, re-read the **latest state** instead of retrying with old keys.

## 13. Rotation, cryptoperiods, and data classes

Key rotation does not equal data reclassification. At least three distinct transitions exist:

- **KEK rotation:** swaps wrapping material/version; DEKs can rewrap without touching payload ciphertext if AAD/format allow.
- **DEK rotation:** generates a fresh DEK and usually **re-encrypts data**.
- **Class transition:** alters policy/security boundaries, potentially demanding new DEKs and ciphertext depending on design.

### 13.1. Separating new-use periods from legacy-decrypt periods

A key may stop wrapping new DEKs while remaining needed to unwrap older ones:

| Period | Meaning | Impact |
|---|---|---|
| **Pre-active** | Created yet not authorized for production use | Receives no class writes |
| **Originator-use** | Permitted to wrap new DEKs / encrypt ciphertext | Bound by key policy and quota/nonce budgets |
| **Recipient-use / legacy-decrypt** | Needed to open historical records | Must not be deleted just because an alias shifted |
| **Suspended/compromised** | Risk detected or temporary halt | May block both new-use and legacy per incident plan |
| **Destroy pending/destroyed** | Scheduled for or completed material erasure | Can render unmigrated ciphertext unrecoverable |

These labels reflect **lifecycle concepts**, not necessarily native KMS enums; provider `DisableKey` may block every operation.

### 13.2. Cryptoperiods are more than a day count

Different classes can follow different review/rotation cadences, yet **never treat “Restricted 30 days, Internal 365 days” as a universal rule**. Decisions should weigh:

- Algorithm/scheme and per-DEK/nonce usage bounds.
- How long data must decrypt/verify historically.
- Likelihood of material leakage or privilege abuse.
- Cost and duration of recovery/rewrap/re-encryption.
- Session durations and data volume per cryptoperiod.
- Applicable legal/contractual/regulatory obligations.

### 13.3. Key versions and aliases

Suppose `tenant-A/CONFIDENTIAL/current` points to KEK-v3 today, while last week's ciphertext wrapped under KEK-v1. On Decrypt:

- Fetch the **actual immutable keyRef/version from the record** or self-describing provider blob per API contract.
- Keep v1 mappings and legacy Unwrap rights until dependencies clear.
- Never brute-force v3→v2→v1 until a tag succeeds.
- Never write `keyRef=current` into historical records without reliable version resolution.

### 13.4. Never destroy an older class KEK prematurely

A class policy might be retired while backups/snapshots, object stores, queues, or archives still hold **legacy wrapped DEKs**. Perform a **key inventory + dependency scan + restore test** prior to destruction. Deleting key material before retention expires can cause permanent data loss even when ciphertext survives.

## 14. Multi-tenancy and regions: class is one dimension, not all of them

Two Confidential records belonging to tenant A and tenant B can carry completely distinct policies and readers. With one global KEK across tenants:

- Any principal permitted to unwrap the KEK can unwrap both tenants' DEKs if it accesses the blobs.
- Revocation or rotation for A can affect B.
- Compromising the shared KEK widens blast radius.

If the threat model permits, a shared KMS key can pair with **application authorization and context-based KMS conditions**; however, assess the lack of cryptographic material separation across tenants.

### 14.1. Tenant + class + purpose

```text
Scope(A, RESTRICTED, DATA_KEY_WRAP) -> KEK A-R
Scope(B, RESTRICTED, DATA_KEY_WRAP) -> KEK B-R
Scope(A, INTERNAL, DATA_KEY_WRAP)   -> KEK A-I
Scope(A, RESTRICTED, SIGN_DOCUMENT)-> Signing key A-R-SIGN
```

This expresses multi-dimensional **security partitioning**. Higher classes may even split keys across business departments or legal entities. Never substitute data class for tenant authorization.

### 14.2. Regions and data residency

When Restricted data must stay within a specific region by policy, **ciphertext, plaintext, key material, wrapped DEKs, backups, and log metadata** may each carry regional constraints. Never assume “ciphertext can move anywhere” merely because raw KEKs never leave KMS.

Identical key IDs across two regions **do not guarantee identical key material**. DR and cross-region moves must use provider-supported replication or controlled migration.

### 14.3. Preventing key explosion

With $T$ tenants, $C$ data classes, $P$ key purposes, $R$ regions, and $V$ active/legacy versions, total key resources approach:

$$
N_{\text{keys}} \approx T \times C \times P \times R \times V
$$

This is a **modeling estimate**, not a rigid formula. Provisioning 100,000 KEK resources can hit quotas, costs, policy review bottlenecks, and rotation load. Accordingly:

- Define **required isolation boundaries** first before sizing key counts.
- Use **per-object DEKs + wrapped blobs** instead of KMS root keys per record.
- Group data classes where the threat model permits with owner approval.
- Automate inventory, IAM/ACLs, rotation, backups, and drift detection.

Few keys do not prove safety; many keys likewise add no safety if all share one overly broad service principal.

## 15. Policy-as-code: mapping data class to key scope

Illustrative YAML expressing **control intent**, not policy syntax for any specific KMS:

```yaml
schemaVersion: 1
policyId: "customer-data-key-use-v4"
environment: "production"
sourceOfClassification: "trusted-data-catalog"

scopes:
  - tenant: "tenant-A"
    dataClass: "INTERNAL"
    purpose: "CUSTOMER_PROFILE_STORAGE"
    keyScope: "tenant-A/internal/data-wrap"
    allowedOperations: ["WRAP_FOR_NEW", "UNWRAP_FOR_AUTHORIZED_READ"]
    readerPrincipals: ["service/reporting-internal"]
    allowClientDeclaredClass: false

  - tenant: "tenant-A"
    dataClass: "CONFIDENTIAL"
    purpose: "CUSTOMER_PROFILE_STORAGE"
    keyScope: "tenant-A/confidential/data-wrap"
    allowedOperations: ["WRAP_FOR_NEW", "UNWRAP_FOR_AUTHORIZED_READ"]
    readerPrincipals: ["service/customer-profile-api"]
    allowClientDeclaredClass: false
    requireObjectAuthorization: true

  - tenant: "tenant-A"
    dataClass: "RESTRICTED"
    purpose: "IDENTITY_DOCUMENT_STORAGE"
    keyScope: "tenant-A/restricted/data-wrap"
    allowedOperations: ["WRAP_FOR_NEW", "UNWRAP_FOR_AUTHORIZED_READ"]
    readerPrincipals: ["service/verified-id-processor"]
    allowClientDeclaredClass: false
    requireObjectAuthorization: true
    requirePrivilegedAccessApproval: true

dataEncryption:
  algorithm: "AES-256-GCM"
  dekScope: "PER_OBJECT"
  aadFields:
    - "domain"
    - "tenantId"
    - "recordId"
    - "dataClass"
    - "purpose"
    - "contentRevision"
  recordActualWrappingKeyVersion: true
  logRawKeyMaterial: false

changeControl:
  classDowngradeRequiresOwnerApproval: true
  classPolicyChangeRequiresSecurityReview: true
  rejectUnknownClass: true
  rejectUnknownKeyRef: true
  rejectClientSelectedKek: true
  keyDestructionRequiresDependencyClearance: true
```

### 15.1. YAML alone is not a security boundary

Setting `requireObjectAuthorization: true` does not prevent coding bugs. The system must enforce:

1. **Trusted class sources** and rule engines on the request path.
2. **KMS/HSM IAM/key policies** against real principals and resources.
3. **Application authorization** per record/tenant.
4. **Effective negative tests** using real identities.
5. **Auditing and drift detection** comparing declared policy to effective grants.

### 15.2. Class configs must not shift silently mid-request

If class policies change while a batch encrypts, record the **policy revision/epoch** used. Where exact cutover is mandatory, use expected epoch or CAS to block new writes under the old class; otherwise allow bounded overlap while recording the **actual keyRef/class** per record.

### 15.3. Never emit high-class data into low-class logs

A service using a Restricted KEK that dumps raw records to an Internal logging backend defeats data partitioning. Data classes must **propagate through caches, metric labels, exports, logs, ETL jobs, and backups**—not reside solely in database encryption.

## 16. Java 17: policy-aware envelope encryption by data class

To illustrate how class drives key usage, this example models:

1. A **trusted data catalog** specifying each object's class; callers cannot pick classes.
2. A **simulated KMS** managing distinct AES KEKs by `tenant + class + purpose`.
3. Each object encrypted with a **fresh AES-256 DEK**, wrapped under the scoped KEK.
4. Data AAD binding **tenant, class, purpose, object ID, and record revision**.
5. Decryption verifying **caller authorization**, trusted class, and **immutable wrapping keyRef** prior to unwrapping.
6. After rotating KEK-v1→v2, records encrypted under v1 still read via **v1**, rather than chasing `current`.
7. Records with altered class labels or callers lacking Restricted access are rejected.

**Demo boundaries:** `FakeKms` keeps raw KEKs inside the Java process solely to run standalone; it provides no HSM non-exportability, real IAM, or real auditing. **Production must use KMS/HSM APIs/handles** and authenticated classification/authorization; never copy this mock registry into sensitive production systems.

```java
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

public final class DataClassKeyUseDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String AES_GCM = "AES/GCM/NoPadding";
    private static final String PURPOSE = "IDENTITY_DOCUMENT_STORAGE";

    enum DataClass {
        INTERNAL, CONFIDENTIAL, RESTRICTED
    }

    record KeyScope(
            String tenantId, DataClass dataClass, String purpose) {}

    record CatalogEntry(
            String tenantId, DataClass dataClass,
            String purpose, int revision) {}

    record Caller(
            String principalId, String tenantId,
            Set<DataClass> readableClasses) {}

    record EncryptedRecord(
            String tenantId, String objectId,
            DataClass dataClass, String purpose, int revision,
            String wrappingKeyRef,
            byte[] dataNonce, byte[] ciphertextWithTag,
            byte[] wrapNonce, byte[] wrappedDekWithTag) {}

    // Simulates a governed CATALOG. Production requires owner approvals,
    // identity, transactions, and policy epochs.
    static final class TrustedCatalog {
        private final Map<String, CatalogEntry> entries =
                new HashMap<>();

        void register(String objectId, CatalogEntry entry) {
            if (entries.putIfAbsent(objectId, entry) != null) {
                throw new IllegalArgumentException("Duplicate object ID");
            }
        }

        CatalogEntry require(String objectId) {
            CatalogEntry entry = entries.get(objectId);
            if (entry == null) {
                throw new SecurityException("Unknown object");
            }
            return entry;
        }
    }

    // Simulated KMS. NEVER store raw KEKs in production apps.
    static final class FakeKms {
        record KeyObject(KeyScope scope, SecretKey material) {}

        private final Map<String, KeyObject> keys = new HashMap<>();
        private final Map<KeyScope, String> activeRefs =
                new HashMap<>();

        void create(String immutableRef, KeyScope scope)
                throws Exception {
            if (keys.containsKey(immutableRef)) {
                throw new IllegalArgumentException("Key ref exists");
            }
            KeyGenerator generator = KeyGenerator.getInstance("AES");
            generator.init(256, RNG);
            keys.put(immutableRef,
                    new KeyObject(scope, generator.generateKey()));
        }

        void setActive(String immutableRef, KeyScope scope) {
            requireExact(immutableRef, scope);
            activeRefs.put(scope, immutableRef);
        }

        String activeFor(KeyScope scope) {
            String ref = activeRefs.get(scope);
            if (ref == null) {
                throw new IllegalStateException("No active KEK");
            }
            return ref;
        }

        SecretKey requireExact(String immutableRef, KeyScope scope) {
            KeyObject found = keys.get(immutableRef);
            if (found == null || !found.scope().equals(scope)) {
                throw new SecurityException("Wrong key scope/version");
            }
            return found.material();
        }
    }

    private static byte[] lengthPrefixed(String... fields) {
        byte[][] values = new byte[fields.length][];
        int size = 0;
        for (int i = 0; i < fields.length; i++) {
            values[i] = fields[i].getBytes(StandardCharsets.UTF_8);
            size += Integer.BYTES + values[i].length;
        }
        ByteBuffer b = ByteBuffer.allocate(size);
        for (byte[] value : values) {
            b.putInt(value.length);
            b.put(value);
        }
        return b.array();
    }

    private static byte[] aad(
            String domain, String tenant, String objectId,
            DataClass dataClass, String purpose, int revision,
            String extra) {
        return lengthPrefixed(
                domain, tenant, objectId, dataClass.name(),
                purpose, Integer.toString(revision), extra);
    }

    private static byte[] nonce() {
        byte[] value = new byte[12];
        RNG.nextBytes(value);
        return value;
    }

    private static Cipher gcm(
            int mode, SecretKey key, byte[] nonce) throws Exception {
        Cipher cipher = Cipher.getInstance(AES_GCM);
        cipher.init(mode, key, new GCMParameterSpec(128, nonce));
        return cipher;
    }

    private static KeyScope scope(CatalogEntry entry) {
        return new KeyScope(
                entry.tenantId(), entry.dataClass(), entry.purpose());
    }

    // Class comes from the catalog, never from caller requests.
    static EncryptedRecord encrypt(
            TrustedCatalog catalog, FakeKms kms,
            String objectId, byte[] plaintext) throws Exception {
        CatalogEntry entry = catalog.require(objectId);
        KeyScope keyScope = scope(entry);
        String keyRef = kms.activeFor(keyScope);

        byte[] dek = new byte[32]; // Fresh DEK per object.
        RNG.nextBytes(dek);
        try {
            byte[] dataNonce = nonce();
            Cipher data = gcm(
                    Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(dek, "AES"), dataNonce);
            data.updateAAD(aad(
                    "class:data:v1", entry.tenantId(), objectId,
                    entry.dataClass(), entry.purpose(),
                    entry.revision(), "cipher-format-v1"));
            byte[] ciphertext = data.doFinal(plaintext);

            byte[] wrapNonce = nonce();
            Cipher wrap = gcm(
                    Cipher.ENCRYPT_MODE,
                    kms.requireExact(keyRef, keyScope), wrapNonce);
            wrap.updateAAD(aad(
                    "class:wrap:v1", entry.tenantId(), objectId,
                    entry.dataClass(), entry.purpose(),
                    entry.revision(), keyRef));
            byte[] wrappedDek = wrap.doFinal(dek);

            return new EncryptedRecord(
                    entry.tenantId(), objectId,
                    entry.dataClass(), entry.purpose(),
                    entry.revision(), keyRef,
                    dataNonce, ciphertext, wrapNonce, wrappedDek);
        } finally {
            Arrays.fill(dek, (byte) 0);
        }
    }

    static byte[] decrypt(
            TrustedCatalog catalog, FakeKms kms,
            Caller caller, EncryptedRecord record) throws Exception {
        // Production Caller must come from an authenticated identity;
        // never build Caller from client-supplied request JSON.
        CatalogEntry trusted = catalog.require(record.objectId());
        if (!caller.tenantId().equals(trusted.tenantId())
                || !caller.readableClasses().contains(
                        trusted.dataClass())) {
            throw new SecurityException("Object access denied");
        }

        // Reject class/keyRef/metadata tampering prior to KMS.
        if (!record.tenantId().equals(trusted.tenantId())
                || record.dataClass() != trusted.dataClass()
                || !record.purpose().equals(trusted.purpose())
                || record.revision() != trusted.revision()) {
            throw new SecurityException("Record metadata mismatch");
        }

        KeyScope trustedScope = scope(trusted);
        SecretKey exactKek =
                kms.requireExact(record.wrappingKeyRef(), trustedScope);
        Cipher unwrap = gcm(
                Cipher.DECRYPT_MODE, exactKek, record.wrapNonce());
        unwrap.updateAAD(aad(
                "class:wrap:v1", record.tenantId(), record.objectId(),
                record.dataClass(), record.purpose(),
                record.revision(), record.wrappingKeyRef()));

        byte[] dek = unwrap.doFinal(record.wrappedDekWithTag());
        if (dek.length != 32) {
            Arrays.fill(dek, (byte) 0);
            throw new SecurityException("Invalid DEK length");
        }
        try {
            Cipher data = gcm(
                    Cipher.DECRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    record.dataNonce());
            data.updateAAD(aad(
                    "class:data:v1", record.tenantId(),
                    record.objectId(), record.dataClass(),
                    record.purpose(), record.revision(),
                    "cipher-format-v1"));
            return data.doFinal(record.ciphertextWithTag());
        } finally {
            Arrays.fill(dek, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        TrustedCatalog catalog = new TrustedCatalog();
        catalog.register(
                "doc-17",
                new CatalogEntry(
                        "tenant-A", DataClass.RESTRICTED,
                        PURPOSE, 1));

        KeyScope restrictedScope =
                new KeyScope("tenant-A", DataClass.RESTRICTED, PURPOSE);
        KeyScope internalScope =
                new KeyScope("tenant-A", DataClass.INTERNAL, PURPOSE);
        FakeKms kms = new FakeKms();
        kms.create("tenant-A/restricted/kek-v1", restrictedScope);
        kms.create("tenant-A/internal/kek-v1", internalScope);
        kms.setActive("tenant-A/restricted/kek-v1", restrictedScope);
        kms.setActive("tenant-A/internal/kek-v1", internalScope);

        Caller internalOnly = new Caller(
                "reporting-service", "tenant-A",
                Set.of(DataClass.INTERNAL));
        Caller restrictedReader = new Caller(
                "identity-processor", "tenant-A",
                Set.of(DataClass.RESTRICTED));

        byte[] plain = "Sensitive audit document"
                .getBytes(StandardCharsets.UTF_8);
        EncryptedRecord record = encrypt(catalog, kms, "doc-17", plain);
        System.out.println("Encrypted class: " + record.dataClass());
        System.out.println("Actual wrap key: "
                + record.wrappingKeyRef());

        try {
            decrypt(catalog, kms, internalOnly, record);
            throw new AssertionError("Internal principal accepted");
        } catch (SecurityException expected) {
            System.out.println("Internal principal denied");
        }

        byte[] opened = decrypt(
                catalog, kms, restrictedReader, record);
        System.out.println("Restricted decrypt matches: "
                + Arrays.equals(plain, opened));
        Arrays.fill(opened, (byte) 0);

        // Rotation switches active key for new writes,
        // while old records still need KEK-v1.
        kms.create("tenant-A/restricted/kek-v2", restrictedScope);
        kms.setActive("tenant-A/restricted/kek-v2", restrictedScope);
        byte[] oldOpened = decrypt(
                catalog, kms, restrictedReader, record);
        System.out.println("Legacy v1 decrypt after rotation: "
                + Arrays.equals(plain, oldOpened));
        Arrays.fill(oldOpened, (byte) 0);

        // Altering ciphertext class grants no new permissions.
        EncryptedRecord downgraded = new EncryptedRecord(
                record.tenantId(), record.objectId(),
                DataClass.INTERNAL, record.purpose(),
                record.revision(), record.wrappingKeyRef(),
                record.dataNonce(), record.ciphertextWithTag(),
                record.wrapNonce(), record.wrappedDekWithTag());
        try {
            decrypt(catalog, kms, internalOnly, downgraded);
            throw new AssertionError("Downgrade accepted");
        } catch (SecurityException expected) {
            System.out.println("Class downgrade rejected");
        }

        // Demo prints neither plaintext nor raw DEK/KEK.
        Arrays.fill(plain, (byte) 0);
    }
}
```

### 16.1. Expected output

```text
Encrypted class: RESTRICTED
Actual wrap key: tenant-A/restricted/kek-v1
Internal principal denied
Restricted decrypt matches: true
Legacy v1 decrypt after rotation: true
Class downgrade rejected
```

### 16.2. Key takeaways

- **Key selection** comes from `TrustedCatalog`; callers cannot choose class or KEK.
- **Authorization** executes prior to KMS calls.
- **Actual keyRef** is persisted on the record; rotation updates new writes without moving old ciphertext automatically.
- **Class tampering/downgrades** fail trusted metadata checks before unwrapping; AAD adds an integrity layer when data opens.
- Using a **fresh DEK per object** limits raw DEK scope compared to one global DEK.

### 16.3. Demo limitations — never use directly in production

| Demo component | What is needed in real systems |
|---|---|
| In-memory `TrustedCatalog` | Governed data catalog/schema, durable data and versioning, concurrency control |
| `Caller` record | Authenticated identity, object ACLs, and tenant binding |
| `FakeKms` holding raw KEK | KMS/HSM key handles, non-exportability, real IAM and audits |
| AES-GCM wrapping DEKs under KEK | Provider-approved wrapping/DataKey APIs; nonce budget control at scale |
| `SecureRandom` | Deployment-appropriate cryptographic RNG; HSM/CSPRNG per policy |
| Java record holding `byte[]` | Defensive copies, serialization/length checks, untrusted input handling |
| `Arrays.fill` | Overwrites only specific buffers; does not prove all key copies vanish from JVM/GC/provider |
| Rotation via `setActive` | Epochs/CAS, grant rollout, durable registries, multi-node cache handling |
| No storage/transactions | Atomic record writes, policy versions, and migration/restore testing |
| Demo checks class mismatch only | Negative IAM/tenant tests, tampered tags/nonces, unknown keys, outages |

**Specifically:** `Caller` instantiated in demo code assumes authentication already ran. Never treat a Caller object deserialized from a network client as proof of identity. Similarly, a `FakeKms` class returning raw KEK bytes to the application **does not represent an HSM/KMS security boundary**.

## 17. Test matrix: ensuring class-based key separation is enforced

Do not stop at testing **“Decrypt succeeds with the right key”**. Prove that key scope and object authorization **block out-of-policy access paths**.

| Scenario | Expected result |
|---|---|
| Trusted catalog labels object R as RESTRICTED | Writer selects the Restricted KEK scope |
| Client sends `dataClass=PUBLIC` for object R | Backend ignores/rejects self-declared class; no downgrade |
| Internal workload reads R | **DENY** even if holding key ID and ciphertext |
| Restricted workload reads R for right tenant and ACL | Succeeds if KMS key state/permissions permit |
| Restricted workload reads R belonging to another tenant | **DENY prior to KMS** |
| Alter record `dataClass` from RESTRICTED to INTERNAL | Metadata/policy or AEAD validation rejects |
| Swap `wrappingKeyRef` to Internal KEK | Key scope rejected and/or unwrap integrity fails |
| Alter data nonce/ciphertext/tag | AEAD bad tag; no partial plaintext returned |
| Wrong AAD schema/record ID | Validation/AEAD fails |
| Rotate Restricted KEK v1→v2 then read v1 record | Succeeds while legacy unwrap policy holds |
| Disable/destroy v1 while v1 wrapped DEKs remain | Decryption may break; tested with dependency alerts |
| Upgrade Internal→Restricted with fresh DEK | New record carries Restricted AAD/class/KEK scope; Internal denied |
| Old worker writes Internal class post-migration | Expected revision/CAS fails; no silent downgrade |
| Rewrap keeping data ciphertext despite class/AAD change | Must detect mismatch without bypassing tags |
| KMS admin without business object access | Cannot read plaintext via public API; test direct grants separately |
| Backup/restore of Restricted records | Key references and metadata stay intact; read test succeeds |
| CI/CD or logs contain raw DEK/KEK | Security scan/test catches it and triggers incident workflow |
| Stale cache holds old-class active KEK | Writer halts/retries under hard cutover without ignoring epochs |
| Class is UNKNOWN/missing | Fail closed or quarantine; never default to INTERNAL |
| Imported key version lacks provenance | Governance review; never treated as freshly generated |

### 17.1. Testing effective IAM instead of mocking permissions

A unit test asserting `if (dataClass == RESTRICTED) deny` may PASS while a KMS principal still holds wildcard Decrypt across every KEK. Run integration tests with **real roles/service accounts**:

- Call KMS/HSM with Internal key: permitted per scope.
- Call KMS/HSM with Restricted key: denied for an Internal-only principal.
- Check inherited policy grants, role impersonation, resource grants, and break-glass permissions.
- Where the provider supports **encryption context conditions**, verify they enforce real contexts rather than sitting idly in YAML.

Never place production secrets/keys in test repos; use dedicated **test fixtures** and separate test key resources with clear provenance.

### 17.2. Testing classification integrity across pipelines

Test pipeline:

```text
Ingestion -> Data catalog -> DB encrypted record
          -> Cache -> Event queue -> Analytics export
          -> Backup -> DR restore

Expectation:
  Class/owner/purpose preserved or authoritatively re-evaluated.
  No stage silently converts RESTRICTED into INTERNAL.
  Key scope and IAM fit every derived copy.
```

An ETL job can expose data by loading a Restricted record into a table lacking a `dataClass` column, even if the source database was impeccably encrypted. Thus **data lineage and classification propagation** belong directly to key-use controls.

### 17.3. Long-term interoperability tests

Retain encrypted fixtures for:

- Older DEK/KEK versions.
- Data AAD schemas v1/v2.
- Valid AES-GCM formats with nonces/tags.
- Records pre/post class migration created with **test keys**.

Whenever changing SDKs, providers, serialization, or key registries, decrypt historical fixtures before deploying. Never remove legacy decoders or key versions while data dependencies persist.

## 18. Backups, DR, and class-preserving recovery

Classification boundaries often collapse inside **backups and disaster recovery**: the live DB isolates Restricted keys, while plaintext backups sit in a bucket accessible to Internal ops.

### 18.1. Every storage path must preserve protection class

| Data path | Requirement |
|---|---|
| **Live DB/object storage** | AEAD ciphertext, wrapped DEK, class/keyRef, and object ACLs |
| **Snapshots/backups** | Encryption and IAM matching class/tenant; explicit key dependencies |
| **DR region** | Access to matching KEK material/versions and policies; residency compliant |
| **Event queues** | Payload/metadata class retained; no casual plaintext logging |
| **Caches** | Limit memory lifetime of plaintext/DEKs; process/tenant scoped |
| **Analytics/exports** | Authoritative reclassification, narrow sensitive payloads, separate key scopes |
| **Support/debug artifacts** | Redaction, approvals, retention; never copy Restricted data into Public tickets |

### 18.2. Restore drills must cover all classes and key versions

A restore drill should test:

1. Internal/Confidential/Restricted records across historical periods.
2. Wrapped DEKs and keyRefs still point to the right KEK material post-restore.
3. Recovery-region KMS/HSM holds proper keys/permissions; **copying a key name does not create identical material**.
4. Data AAD/class/purpose/record IDs stay intact across serialization/restore.
5. **Internal principals still cannot open Restricted records** inside DR.
6. **Revoked grants, destroyed keys, and policy epochs** are not rolled back by old snapshots.
7. Audits record restores and exceptions; never broaden key IAM just to “make tests pass.”

Once **KEK material is destroyed** without an approved recovery path, ciphertext may linger yet remain **undecryptable**. Check data retention and run dependency scans before destruction rather than merely hoarding encrypted backups.

### 18.3. Backup KEKs and crypto-erasure

Crypto-erasure by key destruction works only when **no remaining key material/copies or alternate DEKs/plaintext** can decrypt the data. If backup KEKs or cached DEKs were copied elsewhere, deleting one KMS key object fails to guarantee total unreadability.

Conversely, premature key destruction can trigger **accidental data loss**, especially for Restricted records carrying multi-year retention rules. Balance **confidentiality and availability** via recovery policies and owner approvals.

### 18.4. Backups do not automatically drop to a lower class

A backup mixing Internal and Restricted typically needs **protection matched to the most sensitive contents**, or class-partitioned backup stores/snapshots. Labeling a dump `backup-internal` never reduces content sensitivity.

## 19. Inventory, auditing, and monitoring by data class

Without a key inventory, it is difficult to know which class a KEK serves, how many objects depend on it, or when it may safely rotate or be destroyed.

### 19.1. Metadata fields in a key inventory

| Group | Suggested fields |
|---|---|
| **Identity** | Immutable keyRef, logical key ID, provider key resource ID, material version |
| **Scope** | Environment, tenant, region, data class, purpose |
| **Protection** | Algorithm, key size, exportability, KMS/HSM boundary, allowed operations |
| **Ownership** | Key owner, data steward, security policy version, approvers |
| **Provenance** | GeneratedAt, importedAt, ceremony/KeyGen origin, attestation ref if applicable |
| **Lifecycle** | Active, stop-new-use, legacy-decrypt, suspended, destroy pending |
| **Dependencies** | Wrapped DEKs, data records, backups, snapshots, replicas, derived datasets |
| **Use evidence** | Principal, KMS operation/request ID, policy/authorization decision |
| **Recovery** | Backup mechanism, restore drill results, regional recoverability |

Never turn the inventory into a **stash of raw keys**. A table holding plaintext KEKs/DEKs expands blast radius and defeats partitioning.

### 19.2. Illustrative audit event

```json
{
  "eventType": "CLASS_SCOPED_KEY_USE",
  "timestamp": "2026-11-28T10:07:00Z",
  "requestId": "req-5504",
  "principal": "identity-document-processor-prod",
  "tenantId": "tenant-A",
  "recordRef": "doc-17",
  "dataClass": "RESTRICTED",
  "classPolicyVersion": "identity-catalog-v4",
  "operation": "UNWRAP_DEK_AND_AEAD_DECRYPT",
  "wrappingKeyRef": "tenant-A/restricted/kek-v2",
  "objectAuthorization": "ALLOW",
  "kmsRequestId": "kms-event-0922",
  "result": "SUCCESS",
  "rawDekLogged": false
}
```

This is a **sample JSON payload**, not any provider's live log schema. In production, `recordRef` or tenant identifiers may be sensitive; apply audit read controls and retention. Setting `rawDekLogged: false` does not itself prove the software avoids logging DEKs elsewhere.

### 19.3. Class-aware monitoring

| Signal | Potential risk |
|---|---|
| Internal workload invokes Restricted KEK | IAM drift, probing, or compromised app |
| Sudden spike in Restricted Unwraps | Abnormal data export or runaway job |
| New writes targeting retired KEK | Stale key cache, policy epoch drift |
| Record `class=Restricted` paired with Internal `keyRef` | Classification downgrade / migration bug |
| AEAD tag failures per class | Wrong key/AAD/codec or data tampering |
| Rising `UNKNOWN` class records | Catalog/rule engine bug or ungoverned ingestion |
| Key scheduled for deletion still holds wrapped DEKs | Data-loss risk |
| Bulk class downgrades | Policy override or anomalous event |
| Raw DEK/secret detected in logs | Runtime leak requiring incident response |
| Backup restore reactivates legacy class policy | State rollback or drift |

### 19.4. KMS audits do not see every plaintext usage

If a service receives a raw DEK once and caches it for an hour, it may decrypt numerous records during that hour outside KMS visibility. KMS logs show **calls made to KMS**, not the entire lifetime of in-app key usage. Combine **app object access logs, workload telemetry, cache limits, and key-use budgets**.

## 20. Incident response for class misuse or key leakage

Incidents can stem from **key material leakage**, **KMS abuse**, **misclassification**, or **metadata tampering**. Remediation differs per cause.

### 20.1. General workflow

```mermaid
flowchart TD
    DETECT["Detect anomalous key use / downgrade / compromise"] --> SCOPE["Identify tenant, class, keyRef, DEKs, records, timeframe"]
    SCOPE --> CONTAIN["Block unauthorized grants/ops, isolate workloads"]
    CONTAIN --> KIND{"Primary issue?"}
    KIND -->|"Wrong classification"| CLASS["Re-evaluate data class, migrate/re-encrypt"]
    KIND -->|"KEK misuse/compromise"| KEK["Audit KMS logs, rotate KEK, check exposed DEKs"]
    KIND -->|"DEK leak / nonce reuse"| DEK["Generate fresh DEK and re-encrypt affected data"]
    KIND -->|"Metadata/registry tamper"| META["Restore verified mapping, inspect AAD and ACLs"]
    CLASS --> VERIFY["Test permissions, data integrity, backups/DR, audits"]
    KEK --> VERIFY
    DEK --> VERIFY
    META --> VERIFY
    VERIFY --> POST["Root cause, policy updates, reclassification controls"]
```

### 20.2. Case A — Restricted data encrypted under Internal KEK

Never treat valid AEAD ciphertext tags as safety proof. Execute:

1. Identify affected records, true class, and violated policy.
2. Investigate which **Internal principals** could unwrap/read the DEK.
3. Halt incorrect write paths and repair the trusted classification mapping.
4. Migrate records per policy. If DEKs leaked or material separation is mandatory, **replace DEKs and re-encrypt**, do not merely rewrap.
5. Inspect caches, exports, backups, logs, and historical access.
6. Test that Internal access fails while properly scoped Restricted access succeeds post-migration.

### 20.3. Case B — Non-exportable Restricted KEK abused via principal

Attackers can invoke bulk `Unwrap/Decrypt` via KMS without exporting raw KEKs. Actions:

- Revoke compromised IAM grants/sessions.
- Assess which **DEKs/plaintext** could have been disclosed.
- Correlate KMS logs against application object authorization.
- Rotate/rewrap/re-encrypt commensurate with actual compromise scope.

**Non-exportability does not stop a signing or decryption oracle.**

### 20.4. Case C — Restricted raw DEK leaked

If a raw DEK was copied, **rotating its wrapping KEK does not make that old raw DEK safe again**. Stop using the DEK for new encryptions, scope impacted ciphertexts/nonces, generate a fresh DEK, evaluate re-encryption, and investigate attacker access to plaintext/ciphertext.

### 20.5. Case D — Record metadata altered in class or keyRef

Never blindly reset `keyRef` to `current` or bypass AAD to “fix errors.” Preserve evidence, verify trusted catalog/versions and key registry, and inspect ciphertext, data AAD, and wrap AAD. Fixing broken records demands **authorized correction/migration** and readback checks.

### 20.6. When is revocation complete?

Revoking a key grant halts **future API calls**, not plaintext or DEKs already outside KMS. Destroying a class KEK blocks decrypting dependent ciphertexts, yet does not erase exported DEK copies. Incident reports must clearly state **what was blocked, what remains at risk, and what cannot be asserted**.

## 21. Case study A: separating customer profile keys from identity documents

An onboarding platform stores:

- Full name, email, and contact address as **CONFIDENTIAL**.
- Identity-document photos and verification results as **RESTRICTED**.
- UI preferences and general notices as **INTERNAL/PUBLIC** depending on content.

### 21.1. Flawed initial design

The app uses one `customer` table holding all columns and wraps every DEK under `global-customer-kek`. Both the email service and the identity verification service use the same KMS principal `customer-data-access`.

**Flaw:** if the email service is compromised, an attacker can invoke KMS to unwrap DEKs of identity documents given ciphertext/metadata and weak object authorization. Using AES-GCM across all records fixes none of those permission flaws.

### 21.2. Improved design

```text
tenant-A / CONFIDENTIAL / CUSTOMER_PROFILE_STORAGE
  profile DEK per customer object
  KEK scope: customer-profile-confidential
  readers: profile API, customer support role with object ACL

tenant-A / RESTRICTED / ID_DOCUMENT_STORAGE
  document DEK per attachment
  KEK scope: identity-document-restricted
  readers: identity verification service with narrow approval/scope

tenant-A / INTERNAL / REPORT_METADATA
  separate KEK scope or equivalent service policy
  readers: internal analytics under data minimization
```

Flow:

1. Data catalog classifies ID photos as Restricted regardless of client-submitted class fields.
2. On upload, the app uses a **dedicated DEK**, wrapped under the Restricted KEK, storing metadata/ACLs.
3. During verification, the identity service must pass both **object authorization** and **Restricted KMS Unwrap scope**.
4. The email service holds no Restricted KMS grants and cannot pull photos via API.
5. Logs exclude photos, raw DEKs, and unnecessary personal data.
6. Identity documents follow a dedicated retention/deletion workflow distinct from email data schedules.

### 21.3. When customer profiles gain a sensitive new field

A deployment adds `identityDocumentNumber` to profile JSON without updating the catalog. A **classification propagation bug** places Restricted info under the Confidential KEK.

Fix: schema reviews, ingestion classification tests, blocking unknown/high-risk fields, and migration updates. To protect mixed-sensitivity attributes cleanly, **split fields/objects** before encryption rather than dropping the whole record to a lower class.

### 21.4. Controls to measure

| Control | Indicator |
|---|---|
| Key separation | Confidential and Restricted KEKs use distinct material/resources per plan |
| Effective IAM | Email service cannot Unwrap under Restricted KEK |
| Object authorization | Identity service cannot read arbitrary attachments without object rights |
| Catalog accuracy | Sensitive images/fields never enter lower classes via API/ETL |
| Auditing | Traces principal, object, class, and key version used |
| Retention | Identity photos deleted/retained per dedicated policy with valid key dependencies |

## 22. Case study B: reclassification in an analytics warehouse

A BI platform ingests data from several sources. Initially, `regional-sales-summary` was Internal; after adding **individual-level and precise location attributes**, governance upgrades it to Confidential.

### 22.1. Flawed response

Operators execute:

```sql
-- ANTI-PATTERN: updating a label without migrating cryptographic protection.
UPDATE datasets
SET data_class = 'CONFIDENTIAL'
WHERE dataset_id = 'regional-sales-summary';
```

while leaving:

- Old raw DEKs active inside Internal analytics workers.
- Ciphertext wrapped under the Internal KEK.
- Hundreds of legacy dashboards and exports still open.
- Belief that the new label alone blocks Internal users.

Outcome: **classification changed on paper**, while key material, IAM, and data copies stayed in the lower-privilege tier.

### 22.2. Controlled migration

1. Approve the Confidential classification and scope of affected records/derived datasets.
2. Close old-class export pipelines; inventory existing Internal copies.
3. Provision/verify Confidential key scope and least-privilege app IAM.
4. Because raw DEKs sat inside Internal analytics workers and AAD class must update, choose **new DEKs + re-encryption** per plan.
5. Write fresh ciphertext with Confidential AAD and DEKs wrapped under the scoped KEK.
6. Flip dataset pointers via **transaction/version** after verifying outputs.
7. Verify Internal roles fail while approved Confidential roles succeed.
8. Retire old keys/versions once dependencies clear; handle backups/exports per policy and retention.
9. Document explicitly that **access was revoked, though previously downloaded copies cannot be remotely erased automatically**.

### 22.3. Write races during migration

Mid-re-encryption, an ETL job running on an old container writes new rows under the Internal policy. Without a **class policy epoch / cutover gate**, migration appears “complete” while stale jobs re-create under-classified records.

Mitigation: writers read trusted policy epochs, commit with expected revisions/CAS, reject stale writers at hard cutover, and alert on new writes hitting retired scopes.

### 22.4. What if an aggregate is genuinely anonymized?

A **derived artifact** can live in Internal/Public under a reviewed declassification workflow, but never downgrade the entire raw dataset just because a dashboard renders summary charts. Assess **re-identification risk** and query/release controls, not merely KEK swaps.

## 23. Runbook for key separation by data class

An operational runbook spans **classification → key policy → encrypt/decrypt → rotation → migration → retirement**.

### Phase A — Model data and risks

1. Catalog data types, owners, tenants, environments, regions, business access, and retention.
2. Finalize approved class taxonomy, mixed-content handling, and derived-data rules.
3. Model threats: raw DEK leak, KEK compromise, KMS misuse, classification downgrade, backup/ETL leaks.
4. Choose **key isolation granularity** (tenant/class/purpose/region/per-object DEK) and operating cost.
5. Enforce **classify-at-ingest** from trusted sources rather than client labels.

### Phase B — Design and provision keys

6. Define KEK scopes and purpose-fit algorithms/operations.
7. Generate key material via KMS/HSM/CSPRNG per policy, protecting non-exportability where required.
8. Populate key inventory with IDs, material versions, owners, classes, purposes, and cryptoperiods.
9. Grant IAM/KMS permissions by principal and class; separate key admins from data-reading apps.
10. Design envelopes holding wrapped DEKs, nonces/tags, **actual keyRef**, and canonical AAD.
11. Stand up auditing, backup/recovery/DR, and key dependency tracking.

### Phase C — Onboard data

12. Authenticate writers and resolve class/tenant/purpose from catalog/schema.
13. Verify key scope and execution authorization at appropriate layers.
14. Generate DEKs, encrypt via AEAD, and wrap DEKs under class-matched KEKs.
15. Persist record metadata and ciphertext atomically without logging plaintext/DEKs.
16. Run positive/negative tests on application APIs and direct KMS permissions.
17. Verify **class inheritance** across exports, caches, queues, support logs, and backups.

### Phase D — Read and operate

18. Authenticate callers, authorize the **specific object**, and fetch trusted expected class.
19. Validate record class, purpose, keyRef, schema, and version; fail on mismatch without trying other keys.
20. Unwrap exact DEK and AEAD-decrypt using original AAD/nonce/tag; fail closed on bad tags.
21. Monitor key usage by class, principal, tenant, version, and error rate.
22. Check IAM drift, policy reviews, quotas, and KMS/registry outage runbooks.

### Phase E — Rotation, reclassification, destruction

23. On KEK rotation, point new writes to the new key; preserve historical reads on old versions per policy.
24. When rewrapping DEKs, verify **same DEK, proper wrap/context, CAS**, leaving payload ciphertext intact unless needed.
25. On class change, evaluate exposure and AAD; require **new DEKs/re-encryption** when material separation demands.
26. Reconcile live records, object storage, queues, backups, snapshots, and DR.
27. Retire/destroy keys only after owners/security approvers clear dependencies and retention.
28. During key leaks or downgrades, contain, scope, rotate/re-encrypt, and report residual risk.

### 23.1. Completion criteria for a key-separation rollout

Never mark completion solely because new KEKs exist. Verify:

- **Trusted catalog** classifies records and derived data per policy.
- New data encrypts under the **right DEK/KEK scope**.
- Migrated records have valid ciphertext/AAD/versions.
- Lower-class principals fail to read higher-class records across **all tested API/KMS paths**.
- Inventories cover wrapped DEKs/key versions and backup dependencies.
- Rotation/DR/incident runbooks are defined, and audits/alerts run live.

### 23.2. Halt / PENDING criteria

Halt and mark PENDING when:

- Records lack valid classification or use untrusted class sources.
- Key material/ID/scope/provider provenance cannot be verified.
- IAM roles allow out-of-class usage or object authorization is missing.
- GCM tags fail, ciphertext/AAD mismatch, or metadata is tampered.
- Reclassification jobs hit CAS conflicts, stale writers, or partial commits.
- Key compromise is suspected; standard rotation no longer fits.
- Backups/data dependencies remain unverified ahead of destruction.

## 24. Anti-pattern: separating keys by class without separating real permissions

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Every class shares one KEK renamed in app config | Zero cryptographic material isolation | Independent KEKs/material where isolation required |
| Separate class KEKs yet every workload holds `kms:Decrypt` on all | KMS abused to open any class | Narrow principal/purpose grants and negative tests |
| Client submits `dataClass=INTERNAL` for identity docs | Classification downgrade | Server-side classification from schema/catalog |
| Editing only `data_class` column on upgrade | Ciphertext/DEKs remain under old protection | Rewrap/re-encrypt migration, update AAD and IAM |
| Rotating KEK on a leaked DEK then declaring safety | Attacker still holds old raw DEK | Assess/replace DEK and re-encrypt |
| Reusing same DEK across Internal and Restricted | Leaking one class compromises both | Separate DEKs by class/object/domain |
| Using same raw bytes as AES DEK and HMAC key | Cross-purpose key reuse | Separate keys or evaluated domain-separated KDF |
| Treating Public data as license to expose private signing keys | Signature forgery | Data class differs from key purpose/custody |
| Confidential records share one key across all tenants | Cross-tenant blast radius | Tenant-aware scoping per threat model |
| Storing class metadata without binding AAD and policy | Easy label/keyRef swapping | Trusted registry + canonical AAD + authorization |
| Using AAD alone without object authorization | Attacker submits valid ciphertext of another object | Authorize caller/tenant/object prior to KMS |
| Packing class, KEK version, and cipher format into one `version` field | Unclear what to resolve or migrate | Separate version fields per entity |
| Decrypting legacy data using `current` alias | Breaks on KEK rotation | Store actual immutable wrapping keyRef |
| Iterating all KEK versions when tags fail | Oracle risk, noisy audits, masks bad metadata | Exact resolver and fail closed |
| Skipping AES-GCM tag checks to rescue old records | Loss of integrity, risks forged plaintext | Recover valid AAD/schema/key or investigate |
| Updating wrapped DEK outside the `keyRef` transaction | Unopenable records on mid-flight crash | CAS/atomic commit of `keyRef` and `wrappedDEK` |
| Upgrading class while data AAD retains old class, editing label only | AEAD tag failure or bypass | Re-encrypt/re-tag under trusted schema |
| Checking only live DB before destroying a key | Backups/archives still depend on wrapped DEKs | Dependency inventory and restore testing |
| Storing plaintext Restricted backups in Internal tiers | Isolation bypassed via side path | Class-preserving backups and matched IAM/KEKs |
| ETL strips `dataClass` column from sensitive exports | Downstream pipelines downgrade protections | Data lineage and derived classification policy |
| Caching raw KEKs on every pod to trim KMS latency | Breaks non-exportability and widens leak surface | KMS/HSM ops and controlled data-key caching |
| Believing AES-256 offsets wildcard IAM | Strong crypto, broken access control | Least privilege, SoD, effective policy tests |
| Hardcoding 30-day Restricted rotation ignoring retention | Risks unreadable records or operational thrash | Risk-driven cryptoperiods with legacy-read plans |
| Thinking KEK rotation resets a DEK's nonce budget | Nonce reuse under the same DEK | Track DEK lifetime/nonces; rotate DEK as needed |
| Letting app workloads edit key policies/grants | Bypasses key separation | Separate admin/consumer roles and approvals |
| Relying purely on KMS logs to see all data reads | Apps cache DEKs and decrypt locally | Correlate object access/telemetry with KMS events |
| Copying another region's key ID expecting identical material | Material differs across keys | Provider-supported replication or approved rewrap |
| Auto-downgrading all derived datasets to Public | Re-identification/aggregation leaks | Data-owner review and declassification controls |
| Defaulting `UNKNOWN` class to INTERNAL | High-risk/unclassified data under-protected | Quarantine/fail closed and policy escalation |
| Deleting old key as soon as alias moves to v2 | Historical records turn unreadable | Key inventory and recipient-use/retention reviews |

## 25. Design and operations checklist: class-based key separation

**A. Classification and governance**

- [ ] Owner/security-approved class taxonomy exists, independent of client-declared labels.
- [ ] *Public/Internal/Confidential/Restricted* mapped to actual policy rather than assuming labels replace regulations.
- [ ] Rules exist for mixed-content records, field-level data, and derived datasets.
- [ ] Class downgrades and policy edits require approval and evidence, never ad-hoc operator tweaks.
- [ ] Class propagates across queues, caches, ETL, exports, logs, snapshots, and backups.
- [ ] Tenant, environment, region, and purpose boundaries stay distinct from class.

**B. Key hierarchy architecture**

- [ ] Key granularity fits blast radius without sprawl.
- [ ] KEK resources/materials separated by class/security domain per threat model.
- [ ] DEK scopes fit objects/datasets without unapproved cross-class DEK reuse.
- [ ] AEAD/KDF/Sign/HMAC algorithms match purpose rather than class names.
- [ ] Nonce uniqueness and key-use budgets tracked across DEK lifetimes.
- [ ] Managed non-exportable KEKs/private keys stay inside KMS/HSM per policy.
- [ ] Inventory tracks actual immutable keyRefs, material versions, provenance, and lifecycle.

**C. IAM and runtime**

- [ ] Effective IAM/KMS grants permit only operations matching principal, class, purpose, and tenant.
- [ ] Object authorization runs **prior** to KMS Decrypt/Unwrap.
- [ ] KMS operators cannot freely read all objects; policy changes require SoD/approval.
- [ ] Internal services cannot directly invoke Unwrap/Decrypt on Restricted KEKs.
- [ ] No raw DEKs, KEKs, plaintext, passwords, or tokens in logs.
- [ ] Raw DEK memory lifetimes bounded; no plaintext KEKs cached outside approved boundaries.
- [ ] Impact of KMS disabled/retired key states on legacy decryption tested.

**D. Ciphertext and metadata**

- [ ] Records persist format/algorithm versions, nonces, ciphertext/tag, wrapped DEK, and actual keyRef.
- [ ] Records preserve class policy version, tenant, owner, purpose, and revision to rebuild AAD.
- [ ] AAD canonically encoded without ambiguity, with domain separation between data and wrap.
- [ ] Decrypt validates class against trusted catalog prior to KMS and rejects mismatches.
- [ ] Unknown classes/keyRefs/formats fail or quarantine; never fall back to lower classes.
- [ ] AEAD tag mismatch never returns plaintext.

**E. Lifecycle, reclassification, and DR**

- [ ] KEK rotation preserves legacy versions under explicit historical decrypt windows.
- [ ] Rewrap alters only wrapped DEK/KEK when AAD and DEK integrity allow.
- [ ] Class upgrades assess raw DEK exposure and mandate new DEKs/re-encryption as needed.
- [ ] Reclassification uses transactions/CAS and expected policy epochs against stale writers.
- [ ] Backups/archives/DR maintain class-preserving security and key dependency tracking.
- [ ] Restore drills decrypt fixtures across multiple classes and key versions.
- [ ] Key destruction requires dependency scans, owner approval, and retention clearance.
- [ ] Compromise playbooks distinguish KEK leaks, KMS misuse, DEK leaks, and misclassification.

**F. Testing and monitoring**

- [ ] Positive tests cover authorized roles, classes, tenants, and objects.
- [ ] Negative tests cover wrong class, tenant, keyRef, AAD, bad nonces/tags, and missing IAM.
- [ ] Rotation/reclassification tests include concurrent writers and partial failures.
- [ ] Alerts catch Internal→Restricted KMS calls, class downgrades, and key-version drift.
- [ ] Logs/audits capture identity, object ref, class, keyRef, and outcome secret-free.
- [ ] Reconciliation proves retiring keys carry no retention-active data dependencies.

## 26. Self-check questions

**1. What is key separation by data class?**  
Using data classification to govern **key scope, key purpose, IAM grants, cryptoperiods, and operational permissions**, shrinking blast radius if a key or usage permission is compromised.

**2. Is a dedicated key mandatory for every single data class?**  
No. Multiple keys may be needed by **tenant, purpose, region**, or asset group; conversely, lower-sensitivity classes can share keys within one security domain if the threat model permits.

**3. Why does naming a key `kek-restricted` not guarantee isolation?**  
Names enforce neither permissions nor material independence. Real KMS/HSM key objects/material and effective IAM are required.

**4. How do a DEK and a KEK differ?**  
The DEK directly encrypts payload data; the KEK wraps/protects DEKs. Per-object DEKs shrink raw DEK blast radius, while KEK scoping governs permissions and rotation.

**5. Does data class decide AES-GCM vs. HMAC vs. Ed25519?**  
No. **Key purpose and protocol** choose cryptographic primitives; data class governs protection policy without turning encryption keys into signing keys.

**6. Can a service authorized for Internal automatically read Restricted?**  
No. It requires matching object authorization and policy-governed IAM/KMS key-use grants.

**7. If a client sends `dataClass=PUBLIC` for an identity document image, what must the server do?**  
Ignore/reject the self-declared class, resolve class via trusted catalog/schema/owner policies, and enforce classification rules.

**8. Does binding class into AAD replace pre-Encrypt classification?**  
No. AAD preserves metadata/ciphertext consistency **after valid encryption**, not if an under-privileged caller misclassified data upfront.

**9. Why check object authorization prior to calling KMS?**  
KMS generally knows key permissions, not whether an end user owns a specific record. Skipping object auth creates a **decryption oracle**.

**10. If Restricted data was encrypted under an Internal KEK, is updating metadata enough?**  
No. Evaluate DEK exposure, prior access, and AAD, execute an appropriate rewrap/re-encrypt migration, and address copies in caches/backups.

**11. When is rewrapping sufficient?**  
When swapping only the KEK layer while the **DEK remains uncompromised and suitable**, payload ciphertext/AAD stay valid, and policy permits retaining the same DEK.

**12. When are a new DEK and re-encryption required?**  
When the raw DEK leaked, nonces were reused, fresh material isolation is needed for a higher class, or AAD/class/scheme changes require new ciphertext tags.

**13. Why does AES-GCM nonce uniqueness connect to key separation?**  
Nonces must never repeat under the **same DEK**. Per-object DEKs narrow nonce scope, yet reusing keys/nonces still causes catastrophic failure.

**14. Does rotating a KEK reset a DEK's nonce budget?**  
No. As long as the raw DEK stays unchanged, its encryption/nonce count remains cumulative.

**15. When upgrading Internal → Restricted while data AAD includes class, can the old tag stay?**  
Not by merely editing the class column. Changing AAD invalidates the tag; recompute payload ciphertext/tags per scheme, typically by re-encrypting.

**16. Which key should decrypt historical records after KEK rotation?**  
Use the **exact immutable KEK/material version that wrapped the DEK**, or let self-describing provider blobs resolve per contract—never blindly default to `current`.

**17. Should a service try all class KEKs if Unwrap fails?**  
No. That hides classification/metadata bugs, expands oracle surface, and muddies audits. Resolve exact keyRefs and fail closed.

**18. Why does per-class KEK separation fail if one KMS principal holds overly broad permissions?**  
That principal can call Decrypt/Unwrap across multiple keys. Verify **effective IAM + object authorization**.

**19. Does Public class imply a private code-signing key can be public?**  
No. Signed artifacts can be public while the private signing key remains highly sensitive because anyone holding it can forge releases.

**20. What is required when downgrading a Restricted dataset to Public?**  
**Declassification approval**, proof the data is genuinely non-sensitive (e.g., anonymized), creating a controlled derived artifact, never silently relabeling raw Restricted data.

**21. Does matching key ID names in region B and region A imply identical key material?**  
No. Use provider-supported multi-region mechanisms or approved migration/rewrap honoring residency policies.

**22. Why must backups retain data class protections?**  
Backups contain data just as sensitive as live stores; saving plaintext/keys in lower-privilege zones breaks production partitioning.

**23. When may a retired Confidential KEK be destroyed?**  
After inventories confirm no wrapped DEKs, live data, backups, or DR depend on it—or retention permits losing decryption—with owner approval and restore checks.

**24. Do KMS audits capture every read if an app caches a raw DEK?**  
No. KMS logs its API calls, whereas apps decrypt in memory outside KMS visibility; pair with application/object logs and telemetry.

**25. If a Restricted raw DEK leaks, does rewrapping it under a new KEK remove the risk?**  
No. Attackers holding that DEK can still read captured ciphertext. Assess compromise scope, generate fresh DEKs/re-encrypt, and handle leaked payloads.

**26. How should concurrent old writers be controlled during reclassification?**  
Use **transactions/CAS, expected record revisions, and policy epochs** to stop stale writers from re-introducing lower-class ciphertext post-cutover.

**27. Why avoid putting all raw keys inside the key inventory?**  
It turns the inventory into a high-blast-radius secrets vault. Store key IDs, metadata, provenance, lifecycle, dependencies, and audit refs only.

**28. Is a system with 1,000 keys automatically safer than one with 10 keys?**  
No. If all share broad admin permissions or lack rotation/recovery governance, more keys simply add operational risk. Seek **justified granularity and real enforcement**.

**29. Once a KMS key is non-exportable, is class-aware object authorization still necessary?**  
Yes. Principals can abuse Decrypt/Unwrap without extracting raw bytes; every request requires scope authorization.

**30. What is the single most important takeaway for class-based key separation?**  
**Trusted classification must drive genuinely distinct key material/scopes and effective permissions where required—never merely a JSON label or KMS key name.**

## 27. Glossary and conclusion

| Term | Meaning |
|---|---|
| **Data class/classification** | Assigning data protection levels by impact and policy |
| **Key use** | Cryptographic operations allowed under a specific purpose/cryptoperiod |
| **Key separation** | Separating key material or permission scopes by security domain/purpose |
| **Tenant/security domain** | Independent administrative/identity boundary for data and rights |
| **DEK** | Data Encryption Key; directly encrypts plaintext |
| **KEK** | Key Encryption Key; wraps/protects DEKs |
| **Envelope encryption** | Encrypting data with a DEK and protecting that DEK under a KEK or recipient key |
| **Key scope** | Attributes like tenant/class/purpose/region/environment defining rights and material |
| **Immutable keyRef** | Key resource/version ID that stays fixed when `current` aliases move |
| **AES-GCM/AEAD** | Authenticated encryption using nonce, authentication tag, and AAD |
| **AAD** | Additional Authenticated Data bound to ciphertext integrity |
| **Key purpose** | Encrypt/Decrypt, Wrap/Unwrap, Sign/Verify, HMAC, Derive... |
| **KMS/HSM** | Key management service or hardware device enforcing operations inside defined boundaries |
| **IAM/ACL** | Principal access controls over keys and data objects |
| **Data provenance/lineage** | Origin and transformation path of datasets |
| **Classification downgrade** | Unauthorized or erroneous lowering of protection labels |
| **Reclassification** | Policy-governed class transition, potentially needing key/data migration |
| **Rewrap** | Updating wrapped DEK under a new KEK while optionally keeping raw DEK/payload ciphertext |
| **Re-encrypt** | Re-encrypting data, typically with a new DEK/nonce/tag |
| **Cryptoperiod** | Time span during which a key may serve specified purposes |
| **Legacy decrypt** | Reading older records using keys/versions retired from new writes |
| **CAS/policy epoch** | Conditional writes and policy versioning preventing stale-writer races |
| **Blast radius** | Scope of impact from a key or permission compromise |
| **Decryption oracle** | Service abused to decrypt unauthorized ciphertext |
| **SoD** | Separation of Duties; splitting privileges to curb abuse and conflict |
| **Key inventory** | Ledger of key metadata, owners, versions, dependencies, and states |
| **Crypto-erasure** | Eliminating decryption capability by destroying keys; effective only with zero surviving copies/paths |

**Key separation by data class turns data protection policies into verifiable cryptographic boundaries.** Rather than sprinkling Internal, Confidential, or Restricted tags, systems must align **trusted classification, key scopes, IAM/KMS/HSM permissions, DEK/KEK separation, object authorization, and audits** so workloads open only authorized records.

Across the key lifecycle, classification shapes **key creation, storage, consumers, cryptoperiods, rotation, historical decryption, backups/DR, and destruction**. When data class shifts, evaluate **who could access raw DEKs, whether data AAD stays valid, and whether new DEKs/re-encryption are warranted**—never relabel rows or aliases and assume protection improved.

Sound engineering does not maximize key counts; it **optimizes trust boundaries and manageable blast radii**. Scope keys by tenant + data class + purpose where needed, deploy per-object DEKs to contain compromise, preserve immutable key references/versions for legacy reads, and prove via negative tests that lower-class services cannot open higher-class keys. **Ultimately, key separation must exist simultaneously in cryptographic material, effective permissions, and source-trusted classification.**
