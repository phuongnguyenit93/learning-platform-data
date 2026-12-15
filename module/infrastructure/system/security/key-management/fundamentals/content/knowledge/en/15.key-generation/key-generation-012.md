# Generated Keys vs. Imported Keys: Provenance, Trust Boundaries, and Secure Key Management

> **Chapter:** Key generation  
> **Lesson:** Generated keys vs. imported keys  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understand the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing to build secure key-protection systems.

## 1. Practical Problem: Two AES-256 Keys, Two Security Histories

An enterprise needs a KEK to wrap Data Encryption Keys (DEKs) for payment data. Operations has two options:

**Option A — Generated key:**

```text
Provisioning Service
  └─ CreateKey(AES-256, purpose=WRAP, non-exportable)
       └─ KMS/HSM generates key inside the cryptographic module
            ├─ stores key object per policy
            ├─ returns immutable key ID/handle + metadata
            └─ services call Wrap/Unwrap or allowed KMS APIs
```

**Option B — Imported key:**

```text
Enterprise creates AES-256 KEK on a source system
  ├─ key bytes previously existed on the source system
  ├─ wrapped for transport to target KMS/HSM
  └─ ImportKeyMaterial into a target key object
       ├─ KMS/HSM stores imported material per policy
       ├─ key handle/ID and metadata serve usage
       └─ source copies/backups/escrow must be managed separately
```

Both keys can share:

```text
algorithm = AES
keyLengthBits = 256
purpose = KEY_WRAP
destination = HSM/KMS
```

Yet they **do not share the same creation history, plaintext key-material exposure, governance responsibilities, rotation behavior, or compromise risks**.

This is the core focus of the lesson:

> **Generated key** and **imported key** describe *the provenance of key material relative to a chosen boundary*. Key size, algorithm, or current non-exportable state alone cannot tell you a key's origin or exposure history.

### Learning Objectives

After this lesson, you can:

1. Define generated/imported keys **relative to a cryptographic boundary**.
2. Distinguish generation, import, derivation, unwrapping, restoration, and key transport.
3. Compare security properties, provenance, custody, and blast radius of both models.
4. Explain secure key-material import workflows into KMS/HSM, BYOK, and import-wrapping limits.
5. Understand non-exportability, sensitive attributes, module origin, and what cannot be inferred from metadata.
6. Use Java 17 to distinguish JCA-generated keys from key objects constructed from external bytes, without exporting/logging secrets.
7. Build inventories, IAM, lifecycles, rotation, backup/DR, and auditing tailored to each key origin.
8. Design negative tests, incident controls, and migration strategies.

---

## 2. Exact Definitions: Generated and Imported *Where*?

### 2.1. The Reference Boundary

A cryptographic module is hardware, software, or firmware executing cryptographic functions inside a defined boundary. When saying:

- **Generated inside module:** key material was created by the key-generation mechanism of the module under consideration.
- **Imported into module:** key material was created or existed outside the module under consideration, then brought in via a supported import interface.

For example:

```text
HSM-A: GenerateKey(K) -> K generated inside HSM-A
HSM-B: ImportKey(K)   -> K is an imported key relative to HSM-B
```

The exact same material `K` can be **generated** relative to HSM-A and **imported** relative to HSM-B. Hence `origin` needs explicit context:

```text
originRelativeTo = hsm-b/partition-7
originType       = IMPORTED
sourceSystem     = hsm-a/approved-transfer-workflow
```

Never store a generic `generated=true` flag without specifying **by which module**.

### 2.2. Confusing Uses of the Word "Generated"

In a Java app:

```text
KeyGenerator.getInstance("AES").generateKey()
```

may be a **generated key** inside the **JVM software provider**. It is not implicitly an **HSM-generated key**.

In Cloud KMS:

```text
CreateKey(origin=KMS/provider-generated)
```

means material generated under the provider's model; read the exact API/metadata and security boundary of that service.

In an HSM:

```text
C_GenerateKey(...)
```

can generate a key object inside a token/module per PKCS#11 and configured attributes.

Each statement can be accurate in **its own context**. Inventory authors must record the exact source and evidence level rather than a bare "generated" tag.

### 2.3. Defining Imported Keys

An **imported key** may be a symmetric key, private key, public key, or seed material under vendor-supported flows and APIs. Import does not imply a weak key; it means **creation and protection prior to import occurred outside the destination boundary**.

Examples:

- BYOK: customer generates a KEK via an approved source and imports it into Cloud KMS.
- Moving a key from a legacy HSM to a new HSM using a controlled wrapping mechanism.
- Importing an HMAC key supplied by a partner under a secure workflow.
- Importing a historical signing private key for legacy verification/transition (when policy allows).
- Restoring key material via module-supported backup/recovery procedures.

Each case carries distinct permission profiles, trust assumptions, and recovery workflows.

### 2.4. Public Key Import Differs from Secret/Private Key Import

A **public key** is designed to be shared. Having `KeyFactory` read public key bytes from a file, certificate, or registry **does not expose secret material**, though you must verify **identity trust and key binding**.

Conversely, **secret keys** and **private keys** require confidentiality across the entire creation, transport, and import chain. Never treat them with the same controls as public keys.

---

## 3. Operations Often Lumped Together as "Key Generation"

| Operation | Result | Key Distinction |
|---|---|---|
| **Generate** | Fresh key material created by a key generator. | Depends on RNG/DRBG, policy, module boundary. |
| **Import** | Brings pre-existing material into a key object/module. | Risks from source, transport, pre-import copies. |
| **Derive** | Computes new material from input keying material via KDF. | Depends on input entropy and context; not pure random keygen. |
| **Unwrap** | Unwraps to recover an already-wrapped key. | Usually recovers an old key; creates no new entropy. |
| **Restore** | Restores material/state from backup/replica. | Can reintroduce old key versions, state, and rollback risks. |
| **Key agreement** | Parties contribute material to compute a shared secret per protocol. | Requires peer auth, transcript, freshness, and KDF. |
| **Key transport** | One party generates a key and transfers it protected to another. | Recipient key trust, provenance, replay policy. |
| **Rotate/rekey** | Replaces active key material or usage per lifecycle. | May generate/import fresh material, or merely repoint wrapping aliases. |

**Important example:** `Unwrap(KEK, wrappedDEK)` recovers the same old DEK. Never call it "generating a new DEK," as doing so masks a compromised DEK.

### 3.1. Importing and Deriving from Imported Material

Suppose a root secret is imported and keys are derived from it:

```text
importedRootSecret
  └─ HKDF-Extract/Expand
       ├─ keyA for encryption
       ├─ keyB for MAC
       └─ keyC for session context
```

Derived keys may be instantiated as module objects via a derive mechanism, yet **provenance still depends on the imported root secret**. Never log "generated from secure RNG" when material actually derived from an external secret.

### 3.2. Migration and Key Generation Are Not Synonyms

Moving from KEK-v3 to KEK-v4 may involve:

- Generating KEK-v4 inside KMS.
- Importing KEK-v4 generated by another HSM.
- Repointing an alias from v3 to v4.
- Rewrapping DEKs under KEK-v4.
- Re-encrypting data if DEKs also changed.

Each action carries different evidence and risks. **Changing a key alias creates no new key material.**

---

## 4. Comparison Table: Generated Keys vs. Imported Keys

| Criterion | Key Generated in Target Module | Key Imported into Target Module |
|---|---|---|
| **Key material origin** | Created by target module's keygen/DRBG. | Existed at another source prior to import. |
| **Entropy dependency** | Target module's entropy/DRBG and keygen algorithm. | Source's entropy/DRBG/process; import adds zero entropy to old keys. |
| **Plaintext before existing at target** | May never exist outside target module under proper non-exportable model. | Previously existed outside target boundary, e.g., at source or in transit. |
| **Transporting key material to target** | No external raw-material transport needed. | Needs import mechanism, wrapping/transport, and bound context verification. |
| **Non-exportability at target** | Can be enforced from creation. | Can be applied **after import**; cannot erase external history. |
| **Provenance evidence** | Provider generation metadata, audit, attestation if available. | Source generation evidence, custody, transport, import result, copy controls. |
| **Primary accountable parties** | Provider/module + operators enforcing policy. | Source owner + import operator + target provider/module. |
| **Rotation** | May support automated/provider-managed rotation per key type. | Often needs fresh material import, rebinding, manual rewrapping, or custom workflows. |
| **Expiry/reimport** | Follows key-type/provider lifecycle. | Some providers enforce imported-material expiration/disabling; API-dependent. |
| **Backup/DR** | Follows module replication/backup or provider policy. | Must track source/escrow, reimport rights, key identity, and recovery. |
| **Best fit** | Strong default for KEKs/signing keys needing non-exportability. | BYOK, migrations, retaining source control and interoperability. |
| **Typical risks** | Module RNG flaws, IAM operation abuse, lock-in/DR gaps. | Source copy leaks, weak source keygen, bad wrapping, false provenance, scattered copies. |

This table **does not claim imported keys are always weaker**. An imported key generated in a well-controlled source HSM and transferred securely can be strong—yet it **carries more boundaries and more provenance to prove**.

### 4.1. Security Strength Cannot Be Inferred from Origin

A generated AES-128 key and an imported AES-256 key differ in length. Overall security depends on:

```text
algorithm + key length + entropy + module implementation
+ protection of key material + key usage + IAM + lifecycle
```

`origin=GENERATED` does not turn DES or RSA-1024 into a strong algorithm. `origin=IMPORTED` does not automatically weaken a CSPRNG-generated AES-256 key.

### 4.2. "Key Resides in HSM" Does Not Mean "Only One Copy Exists"

An imported key may have:

- An original copy in the source HSM.
- Backup/escrow copies per policy.
- A wrapped copy used during transport.
- A copy in the target HSM.
- A transient copy in staging memory/process if the import tool lacked protection.
- Copies in recovery sites.

Evaluate and govern **every surviving copy**, especially when revoking/rotating/destroying.

---

## 5. Generated Key: Creation Flow Inside a Cryptographic Module

### 5.1. Conceptual Key Generation Path

```mermaid
flowchart LR
    P["Authorized principal"] --> Policy["IAM + key generation policy"]
    Policy --> API["GenerateKey / GenerateKeyPair"]
    API --> Module["Approved cryptographic module"]
    Entropy["Entropy source / health tests"] --> DRBG["DRBG / CSPRNG"]
    DRBG --> Module
    Module --> Key["Key object + attributes"]
    Key --> Handle["Immutable handle / key ID"]
    Handle --> Registry["Inventory / lifecycle"]
    API --> Audit["Create event / audit"]
```

The diagram does not assert all blocks share one physical boundary. Some entropy sources, provider wrappers, or logging may sit outside depending on module design.

### 5.2. Conditions to Check Before GenerateKey

- **Key class/purpose:** AES DEK, KEK, HMAC key, private signing key, key agreement.
- **Algorithm/parameters:** AES-128/256, RSA-3072, Ed25519, X25519, ML-KEM, or policy-permitted group.
- **Key usage:** Encrypt, Decrypt, Wrap, Unwrap, Sign, Verify, Derive per purpose.
- **Export policy:** must the key be non-exportable?
- **Lifetime:** persistent token object, session key, ephemeral key.
- **Owner/scope:** workload, environment, tenant/account/region.
- **Principal/approval:** who may create and who may use afterward?
- **Audit/registry:** ID, version, source, cryptoperiod, and data dependencies.
- **Module assurance:** provider/firmware/configuration, approved modes, and DRBG readiness as required.

### 5.3. Entropy Source, Seed, and DRBG

A strong generated key must originate from an algorithmically valid keygen process and suitable randomness:

```text
entropy source -> conditioning / seed
              -> DRBG instantiate/reseed
              -> unpredictable bitstring
              -> key-generation algorithm / validated parameter checks
              -> key object
```

A properly seeded DRBG can emit many keys between reseeds by design. It need not draw fresh physical entropy per byte, yet must manage state/health/reseeding validly.

**Never use** timestamps, process IDs, or `java.util.Random` as secret inputs to keygen. Nor assume hashing a weak seed with SHA-256 adds entropy.

### 5.4. Public/Private Key Pairs

For a private signing key:

```text
HSM GenerateKeyPair:
    private key object -> SIGN only, NON_EXPORTABLE per policy
    public key        -> retrievable to register in PKI/trust registry
```

`public key` may be public yet must bind to a trusted identity. A new key pair does not by itself prove the signer is authorized to sign invoices or JWTs.

### 5.5. Advantages of In-Module Key Generation

- Eliminates passing raw private/secret keys through host/app when kept non-exportable.
- Centralizes creation and usage permissions under policy.
- Provides module-enforced key attributes, auditing, and material protection.
- Shrinks the number of places holding long-term plaintext keys.
- Can support controlled backup/replication and hardware-backed roots of trust depending on module.

**Yet does not guarantee**:

- Every signature request is business-authorized.
- Application CSPRNG generates valid AES-GCM nonces.
- Off-module session keys are protected.
- Zero provider/IAM/firmware bugs.
- Automatic backup/DR and rotation work for every key type.

---

## 6. Imported Key: Flow for Bringing Pre-Existing Material into a Module

### 6.1. Boundary from Source to Destination

```mermaid
sequenceDiagram
    participant Src as External key source / HSM A
    participant Op as Authorized import operator
    participant Dest as KMS/HSM B
    participant Inv as Key inventory
    Note over Src: K is generated and managed per source policy
    Op->>Dest: Initialize import session / fetch import parameters
    Dest-->>Op: Wrapping key / import token / constraints
    Op->>Src: Request wrapping K for destination
    Src-->>Op: Wrapped key material + metadata
    Op->>Dest: Import wrapped material + authorized context
    Note over Dest: Validate request, unwrap/import per API
    Dest-->>Op: Destination key ID/state/result
    Op->>Dest: Readback metadata/attributes
    Dest-->>Op: Origin=EXTERNAL, key spec, usage, state...
    Op->>Inv: Record provenance + custody + version + audit refs
```

This diagram is a **conceptual workflow**. A KMS may require creating a key object with `origin=EXTERNAL` first; another vendor may use custom import vaults, HSM sessions, key containers, or distinct APIs. Never assume one universal API across all HSMs/KMSs.

### 6.2. Import Phases

**Phase 1 — Preparation:**

1. Confirm use case: BYOK, migration, recovery, or interoperability.
2. Verify source key was generated with policy-compliant algorithm/entropy.
3. Verify ownership and export/transport authorization at source.
4. Classify key: symmetric, private, public, key pair, seed, wrapped blob.
5. Confirm key spec and usage compatibility with destination.
6. Prepare approvals, separation of duties, and auditing for high-risk keys.

**Phase 2 — Establish Import Session:**

1. Use only vendor-supported APIs and transport/wrapping mechanisms.
2. Fetch wrapping public key or import parameters from destination over an authenticated channel.
3. Verify import info **binds to the exact destination key, tenant, region, account, operation, and expiry**.
4. Verify tokens/wrapping context are unexpired and within scope.
5. Keep raw keys out of logs, shell arguments, debug traces, and CI artifacts.

**Phase 3 — Protect Material in Transit:**

1. Use appropriate wrapping/transport with authentication/context binding.
2. Prefer having the source HSM emit wrapped exports directly if supported.
3. Minimize intermediate plaintext lifetimes.
4. Never send raw keys via chat, email, tickets, repo files, or plaintext config.
5. Verify exact key byte length, format, and algorithm.

**Phase 4 — Import:**

1. Authorized principal invokes ImportKeyMaterial/Unwrap/Import within scope.
2. Destination verifies token, key object, wrapping mechanism, and state.
3. Import into the **exact immutable key ID**, never an arbitrary client-picked alias.
4. Set attributes: permitted usage, extractability, persistence, and lifecycle.
5. Never activate the key if metadata or functional checks fail.

**Phase 5 — Reconciliation:**

1. Read back destination key state/metadata.
2. Execute a test crypto operation over harmless sample data.
3. Record provenance chain and source/destination references.
4. Audit who approved, who executed, when, outcome, and key version.
5. Manage source copies/backups/escrow per policy; destroy or retain under approval.

### 6.3. Why "Using TLS During Upload" Is Not Enough

TLS protects the network link within its scope, yet:

- Raw keys may sit in client processes, proxies, logs, or crash dumps.
- Wrong destination identity/tenant sends the key to the wrong account.
- Key files get committed to repos before upload.
- An operator holds source export rights without scoped destination import rights.
- Import requests can be replayed if APIs omit token/context/expiry bindings.
- The source key might already be leaked or generated with weak algorithms.

Hence secure import requires **designed wrapping/transport, destination authentication, authorization, provenance, auditing, and key lifecycle**.

### 6.4. Can an Imported Key Be Non-Exportable?

**Yes**, if the module and key class support it. For instance, post-import a private key object can be configured non-extractable to block raw-key export via normal APIs.

However:

> **Non-exportability at the destination does not erase the fact that the key existed outside the destination before import.**

If the source still holds the raw key or backups, source-side exposure risks remain. Inspect the full custody chain.

---

## 7. BYOK, HYOK, External Keys, and "Control" Semantics

### 7.1. What Is BYOK?

**Bring Your Own Key (BYOK)** typically refers to customers generating or owning key material externally and importing it into a key management service. Exact terminology and control guarantees **depend on provider and contract**.

BYOK can help:

- Control the key-generation source and custody workflow.
- Enforce internal approvals, source HSMs, and escrow per policy.
- Maintain data/key compatibility across migrations or hybrid systems.
- Define clear responsibilities for import, expiry, and reimport.

Yet BYOK **does not guarantee** the customer retains keys exclusively outside the provider, nor grant granular control over every internal service decrypt/use call.

### 7.2. HYOK / External Key Managers Are a Different Model

Some architectures use **Hold Your Own Key (HYOK)** or external key management, keeping key material or critical operations outside the primary service under a dedicated protocol.

This differs from **importing key material into KMS**. Denial capability, latency, resilience, logging, trust boundaries, and recovery responsibilities differ as well.

| Model | Where Is the Key? | What Must Be Checked |
|---|---|---|
| Provider-generated KMS key | Per provider architecture. | Module/source, IAM, auditing, rotation. |
| Customer-imported BYOK | Key material imported into destination. | Source copies, import workflow, destination semantics. |
| External-key / HYOK | Material or critical operations stay outside primary service per architecture. | Availability, external attestation, failover, data recovery. |
| Application-generated DEK | In app/software provider at creation. | Entropy, memory, wrapping, logging, cryptoperiod. |

**Never label a system BYOK/HYOK solely from a KMS resource name.** Inspect actual data flows and API semantics.

### 7.3. Shared Responsibility

With BYOK, the provider may protect imported material **after import**, while the customer owns:

- Source key generation.
- Secure transport/import.
- Governance of copies outside destination.
- Expirations/reimports where the provider enforces them.
- Rotation and provenance.
- Key availability during backup/DR.

Verify exact responsibilities in provider documentation/agreements rather than inventing a generic rule for all services.

---

## 8. PKCS#11: Key Attributes and Provenance Evidence

### 8.1. Common Attributes

In PKCS#11 HSM environments, key objects may carry attributes such as:

| Attribute | Conceptual Meaning | What You Must **Not** Infer |
|---|---|---|
| `CKA_CLASS` | Object class, e.g., secret/private/public key. | Does not authenticate business owner. |
| `CKA_KEY_TYPE` | Key algorithm type. | Does not guarantee policy permits the algorithm. |
| `CKA_LOCAL` | Locally generated state per PKCS#11 token semantics. | Insufficient alone to prove full custody and attestation. |
| `CKA_SENSITIVE` | Restricts exposing key value via APIs. | Does not automatically block wrapping/export. |
| `CKA_EXTRACTABLE` | Whether key can be exported/wrapped via supported mechanisms. | Does not reveal whether key leaked before import. |
| `CKA_ALWAYS_SENSITIVE` | Historical sensitive status attribute per standard. | Not an external audit log outside the HSM. |
| `CKA_NEVER_EXTRACTABLE` | Historical non-extractable status per standard. | Does not prove imported material never existed outside the module. |
| `CKA_TOKEN` | Persistence association on token per API. | Does not prove backups/DR are safe. |
| `CKA_SIGN`, `CKA_VERIFY` | Key capability for signing/verification. | Does not replace principal authorization. |
| `CKA_ENCRYPT`, `CKA_DECRYPT` | Key capability for encryption/decryption. | Does not specify allowed tenants or data. |
| `CKA_WRAP`, `CKA_UNWRAP` | Capability to wrap/unwrap key material. | Flawed wrap mechanisms can still leak keys. |
| `CKA_DERIVE` | Permits using the key in derivation operations. | Does not ensure valid KDF context. |
| `CKA_ID`, `CKA_LABEL` | Key reference/label. | Not secrets or proof of authorization. |

**PKCS#11 attributes carry standard-defined semantics**, yet support for object classes, origins, and mechanisms varies across modules. Always check vendor docs and real readback results.

### 8.2. How Does `CKA_LOCAL` Help?

A key can be marked **locally generated** per token semantics. This is stronger provenance than an app-written `label="hsm-generated"`.

However:

- The module itself must be approved.
- The key object must be verified inside the right token/partition.
- Metadata can differ across create/import/unwrap/derive paths.
- `CKA_LOCAL` does not tell who approved creation or which compliance standard evaluated source entropy.
- Does not replace audit events, inventory, or creation authorization.

### 8.3. What Historical State Can a Non-Extractable Imported Key Have?

An imported key can be created with extract-restricting policies in the destination HSM. Those attributes reflect the **object's state at the destination** per mechanism; they cannot deny prior raw copies on hosts or source HSMs.

That is why inventory requires at least two data groups:

```text
currentProtection:
  sensitive: true
  extractable: false

provenance:
  originAtDestination: IMPORTED
  sourceSystem: approved-external-source
  importEventRef: verified-event-...
  sourceCustodyStatus: reviewed
```

Both matter equally.

### 8.4. Non-Exportability Does Not Prevent Signing Oracles

A non-exportable HSM private key can still be abused if a workload has `Sign` permission on attacker-chosen messages. Controls require:

- Authenticated caller identity.
- Key usage scope and tenant boundary.
- Approvals on transactions/messages to sign where appropriate.
- Domain separation and sound protocols.
- Audit correlation.
- Rate limiting and incident response.

**Key protection** and **authorized key usage** are two separate objectives.

---

## 9. KMS APIs and Provider-Dependent Import Models

### 9.1. Never Treat `ImportKeyMaterial` as a Universal API Standard

Some services expose a workflow:

```text
Create key with external origin
GetParametersForImport
Wrap source key under import wrapping key
ImportKeyMaterial with token/parameters
DescribeKey
```

This is a **conceptual pattern**, not a verbatim API across every vendor. Another system may use import vaults, HSM sessions, key containers, or custom APIs.

When building integrations, verify:

1. Which key types support import?
2. Must `EXTERNAL` origin be declared when initially creating the key object?
3. Which wrapping algorithms/transport keys are allowed?
4. What expiration and bindings do import tokens enforce?
5. Which key-material sizes and parameter sets are valid?
6. Is there an expiration policy for imported material?
7. When imported material expires/is deleted, what state does the key resource enter?
8. Can the **exact same material** be reimported, or only a new key?
9. Is automatic rotation supported for imported keys?
10. Can new versions be added, or must a new key resource be created?
11. Are cross-region/project backups or replicas supported?
12. Are audits and evidence available to link source and destination?

### 9.2. Do Not Infer Capabilities from the Label "KMS"

Some providers permit import only for specific symmetric customer-managed keys; others allow asymmetric keys or key versions with special rules. **Never design workflows assuming every KMS lets you import signing private keys.**

Even within one provider, capabilities vary by key type, mode, region, and API version; integrations must verify docs and run authorized tests.

### 9.3. Imported Material Expiration Is an Availability Risk

Some services support expiration/timeouts on imported key material, requiring reimport. When material becomes unavailable:

- Encrypt/decrypt or unwrap calls may fail.
- Legacy ciphertexts may be unreadable if source material cannot be reimported.
- Applications must never silently switch to another key to open old data.
- DR must keep source material safely stored with rehearsed restore procedures.
- Monitor deadlines, regions, ACLs, and key states.

Do not claim all imported keys expire automatically; **behavior depends on provider and configuration**.

### 9.4. Aliases Are Not Key Material

An alias:

```text
alias/orders-kek-current
```

can be repointed to another key resource. Changing an alias does not regenerate imported keys, alter seeds, delete source copies, or rewrap DEKs outside KMS.

Encrypted data records should retain the **actual immutable key reference/version** used, unless the format/provider natively guarantees accurate version resolution.

---

## 10. Key Provenance: The Evidence Chain from Source to Destination

### 10.1. `origin=EXTERNAL` Alone Is Insufficient

To assess security, you must know:

- Where was the source key generated, and with which algorithm?
- What was the RNG/entropy source? Was it policy-approved?
- Who approved and executed generation?
- How many copies exist? Which copies survive?
- Under what algorithm and target binding was it wrapped/transported?
- Were authenticity/integrity and token anti-replay verified?
- At import, what state/attributes/algorithm did the destination provider report?
- Were key operations functionally tested?
- Was the key used elsewhere before or after import?
- On revocation/destruction, who removes source/backup copies?

An `"EXTERNAL"` flag is the **starting point of analysis**, not complete proof.

### 10.2. Sample Provenance Record

```json
{
  "logicalName": "k1/prod/shared/orders/wrap/order-deks",
  "destinationKeyId": "kms-immutable-id-084",
  "destinationKeyVersion": "v2",
  "algorithm": "AES",
  "keyLengthBits": 256,
  "purpose": "KEY_WRAP",
  "originAtDestination": "IMPORTED",
  "sourceType": "APPROVED_EXTERNAL_HSM",
  "sourceReference": "source-key-handle-114",
  "sourceGenerationEvidenceRef": "audit-source-event-2026-019",
  "transferEvidenceRef": "audit-transport-event-2026-222",
  "importEvidenceRef": "audit-import-event-2026-510",
  "exportPolicyAtDestination": "NON_EXPORTABLE",
  "sourceCopiesDisposition": "RETAINED_UNDER_APPROVED_ESCROW",
  "owner": "orders-security",
  "environment": "prod",
  "lifecycleState": "ACTIVE",
  "createdAt": "2026-11-28T00:00:00Z",
  "policyVersion": "crypto-policy-example-v1",
  "lastVerifiedAt": "2026-11-28T00:05:00Z"
}
```

This is **illustrative data**; it contains no actual key material or real organizational data.

### 10.3. Evidence May Be Incomplete

A key is imported from a legacy HSM whose original generation audits already aged out. Then:

```text
originAtDestination = IMPORTED
sourceEvidence = INCOMPLETE
complianceState = UNKNOWN / REVIEW_REQUIRED
```

Never fabricate secure keygen claims simply because the key is 256 bits long or currently sits inside an HSM.

### 10.4. Authenticity of Provenance

A self-declared record:

```json
{"origin": "GENERATED_IN_HSM"}
```

could be written by any app. For high assurance:

- Reconcile key attributes directly from authenticated providers.
- Store audit event/correlation IDs.
- Verify attestation evidence where module-supported and policy-required.
- Protect inventory/evidence from arbitrary editing/deletion.
- Require human review when source and destination fail to reconcile.

**Attestation proves only what it actually covers**, under verified challenges, chains, and configs. Never treat arbitrary `origin` metadata strings as attestation.

---

## 11. Security Strength, Entropy, and Key Length of Imported Material

### 11.1. An Imported AES-256 Key May Lack 256 Bits of Entropy

Example source generation:

```text
timestamp || incrementalCounter -> SHA-256 -> 32-byte AES key
```

Even with a 256-bit output, an adversary does not face \(2^{256}\) possibilities. Predictable inputs mean low real entropy.

Importing into an HSM does not make a key harder to guess. The key may sit securely wrapped and non-extractable at the destination while its **secret remains deducible from how it was generated**.

### 11.2. RSA/ECC/PQC All Require Parameter-Set Verification

| Type | Checks When Generated | Extra Checks When Imported |
|---|---|---|
| **AES** | Key size, CSPRNG, purpose, export policy. | Source material, byte length, entropy/provenance, and source copies. |
| **HMAC** | Secret key size/quality, `GenerateMac` usage. | Which parties share the secret, issuer, and rotation plan. |
| **RSA** | Modulus size, algorithm, public exponent, approved generation. | Private/public consistency, provenance, padding/usage, source exports. |
| **EC/X25519** | Named curve/group, keygen and usage. | Parameter validation, origin, and key binding. |
| **Ed25519** | Parameter-set key pair generation. | Private key encoding/seed handling, source retention, usage. |
| **ML-KEM/ML-DSA** | Approved parameter set/algorithm, provider mode. | Material format, security category, compatibility, provenance; never judge strength by byte count alone. |

For imported keys, **never trust operator-entered sizes or algorithm names without provider readback**. Mark unverifiable attributes `UNKNOWN` or reject per policy.

### 11.3. Assessing Historical Exposure

For critical keys, ask:

1. Did the source ever export the key in plaintext for debugging?
2. Was the key ever committed to Git/CI artifacts?
3. Are there unencrypted DB dumps/backups holding key material?
4. Do any admins still hold source-key extraction rights?
5. Does another HSM cluster retain the same private key?
6. Was the key used in another system for a different purpose?

If plaintext key exposure happened in the past, importing and toggling attributes **cannot undo that exposure**. Plan key replacement and re-encryption/re-issuance.

---

## 12. Java 17: Distinguishing Generate vs. Import in Software

The following snippet illustrates **JCA/JCE semantics inside the JVM**. It **connects to no KMS/HSM** and **performs no real KMS import**.

Objectives:

1. `KeyGenerator` creates a new secret key via the chosen provider.
2. `SecretKeySpec` builds a key object from **pre-existing bytes**: that is "import" in the software key-representation sense, **not `GenerateKey`**.
3. `KeyFactory.generatePublic` reads standard-encoded public key material.
4. Never log/serialize raw secret/private keys.
5. Clear intermediate byte arrays best-effort, recognizing copies remain in `SecretKeySpec`/provider.

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.KeyFactory;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;

import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;

public final class GeneratedVsImportedKeyDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private GeneratedVsImportedKeyDemo() {}

    public static void main(String[] args)
            throws GeneralSecurityException {

        // A. Generate new AES key via JCA provider (may be software).
        KeyGenerator aesGenerator = KeyGenerator.getInstance("AES");
        aesGenerator.init(256, RNG);
        SecretKey generatedAesKey = aesGenerator.generateKey();

        System.out.println("Generated AES algorithm: "
                + generatedAesKey.getAlgorithm());
        System.out.println("Generated AES requested bits: 256");

        // B. Illustrate bytes that already existed elsewhere.
        // Example generates test data locally; this is NOT
        // an actual BYOK/KMS/HSM import.
        byte[] externalMaterialForDemo = new byte[32];
        RNG.nextBytes(externalMaterialForDemo);

        SecretKey importedSoftwareKey;
        try {
            // Constructor wraps existing bytes; no fresh keygen.
            importedSoftwareKey =
                    new SecretKeySpec(externalMaterialForDemo, "AES");
        } finally {
            // Clear input copy best-effort; SecretKeySpec still
            // retains key material inside the JVM.
            Arrays.fill(externalMaterialForDemo, (byte) 0);
        }

        System.out.println("Imported software AES algorithm: "
                + importedSoftwareKey.getAlgorithm());
        System.out.println("Imported software material length: 256 bits");

        // C. Public key import is confidentiality-safe,
        // yet does NOT prove which identity owns the public key.
        KeyPairGenerator ed = KeyPairGenerator.getInstance("Ed25519");
        KeyPair identity = ed.generateKeyPair();

        byte[] encodedPublic = identity.getPublic().getEncoded();
        PublicKey restoredPublic =
                KeyFactory.getInstance("Ed25519")
                        .generatePublic(new X509EncodedKeySpec(encodedPublic));

        byte[] message = "approved-test-message"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(identity.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(restoredPublic);
        verifier.update(message);
        System.out.println("Imported PUBLIC key verifies signature: "
                + verifier.verify(signature));

        // Never call getEncoded() to print AES or private key bytes.
        // This demo data does not prove HSM non-exportability.
    }
}
```

### 12.1. Expected Output

```text
Generated AES algorithm: AES
Generated AES requested bits: 256
Imported software AES algorithm: AES
Imported software material length: 256 bits
Imported PUBLIC key verifies signature: true
```

These results are **expected per JCA logic on supporting runtimes/providers**, not a claim of production compilation or execution.

### 12.2. What the Code Demonstrates

- `KeyGenerator.generateKey()` asks the provider to generate new secret key material.
- `new SecretKeySpec(existingBytes, "AES")` constructs a software representation for pre-existing key material.
- `KeyFactory.generatePublic` reconstructs a public key object from its encoding.
- Reconstructed public keys verify corresponding signatures.

### 12.3. What the Code Does **Not** Prove

- That `KeyGenerator` executed inside an HSM.
- That `SecretKeySpec` imported material into a secure cryptographic module.
- That the imported key source was approved or scoped to a specific tenant.
- That raw keys were never copied or core-dumped.
- That private keys were created non-exportable.
- That the public key belongs to a trusted identity.
- That KMS/HSM import workflows, grants, auditing, backups, and rotation are sound.

**Caution:** `SecretKeySpec` is a software key object retaining material in the JVM. Use it only when designs allow plaintext keys in process; never use it to claim a key is "HSM-backed non-exportable."

### 12.4. `Arrays.fill()` Does Not Guarantee Complete Zeroization

`Arrays.fill(externalMaterialForDemo, (byte)0)` clears only **the single referenced byte array**. Copies may persist in `SecretKeySpec`, providers, JIT, GC, or crash dumps.

Where strict non-exportability is required, never construct raw `SecretKeySpec` objects from secrets/private keys hoping GC erases them; use provider key handles or appropriate KMS/HSM APIs.

---

## 13. Java 17: Origin-Based Policy Admission Model

A provisioning service must know when **destination module generation** is permitted, when **import** is permitted, and who holds approval. The code below expresses an **educational policy** operating on authenticated requests and provider-readback metadata.

This is **not a crypto library/KMS client**; it illustrates policy validation prior to risky operations.

```java
import java.util.Objects;
import java.util.Set;

public final class KeyOriginPolicyDemo {

    enum Origin {
        DESTINATION_GENERATED,
        EXTERNAL_IMPORTED
    }

    enum Purpose {
        DATA_ENCRYPTION, KEY_WRAP, DIGITAL_SIGNATURE, MESSAGE_AUTH
    }

    enum Environment {
        DEV, STG, PROD
    }

    record Principal(
            String workloadId,
            String tenantId,
            Environment environment,
            Set<Purpose> allowedPurposes,
            boolean importApproved) {
        Principal {
            Objects.requireNonNull(workloadId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(environment);
            allowedPurposes = Set.copyOf(allowedPurposes);
        }
    }

    record KeyRequest(
            String tenantId,
            Environment environment,
            Origin origin,
            Purpose purpose,
            String algorithm,
            int keyBits,
            boolean nonExportableAtDestination,
            String sourceEvidenceRef) {}

    record Decision(boolean permitted, String code) {
        static Decision permit() { return new Decision(true, "ALLOW"); }
        static Decision deny(String code) {
            return new Decision(false, code);
        }
    }

    static Decision evaluate(
            Principal principal,
            KeyRequest request,
            String authenticatedTenant,
            Environment deployedEnvironment) {

        if (principal == null || request == null
                || request.origin() == null
                || request.purpose() == null
                || request.algorithm() == null) {
            return Decision.deny("INVALID_REQUEST");
        }

        if (!principal.tenantId().equals(authenticatedTenant)
                || !request.tenantId().equals(authenticatedTenant)) {
            return Decision.deny("CROSS_TENANT");
        }

        if (principal.environment() != deployedEnvironment
                || request.environment() != deployedEnvironment) {
            return Decision.deny("CROSS_ENVIRONMENT");
        }

        if (!principal.allowedPurposes().contains(request.purpose())) {
            return Decision.deny("PURPOSE_NOT_GRANTED");
        }

        if (!algorithmAllowed(request)) {
            return Decision.deny("ALGORITHM_POLICY");
        }

        if (request.environment() == Environment.PROD
                && (request.purpose() == Purpose.KEY_WRAP
                    || request.purpose() == Purpose.DIGITAL_SIGNATURE)
                && !request.nonExportableAtDestination()) {
            return Decision.deny("NON_EXPORTABLE_REQUIRED");
        }

        if (request.origin() == Origin.EXTERNAL_IMPORTED) {
            if (!principal.importApproved()) {
                return Decision.deny("IMPORT_APPROVAL_REQUIRED");
            }
            if (request.sourceEvidenceRef() == null
                    || request.sourceEvidenceRef().isBlank()) {
                return Decision.deny("MISSING_SOURCE_PROVENANCE");
            }
        }

        return Decision.permit();
    }

    private static boolean algorithmAllowed(KeyRequest request) {
        return switch (request.purpose()) {
            case DATA_ENCRYPTION, KEY_WRAP ->
                    request.algorithm().equals("AES")
                    && (request.keyBits() == 128
                        || request.keyBits() == 256);
            case DIGITAL_SIGNATURE ->
                    request.algorithm().equals("RSA-PSS")
                    && request.keyBits() >= 3072;
            case MESSAGE_AUTH ->
                    request.algorithm().equals("HmacSHA256")
                    && request.keyBits() >= 256;
        };
    }

    public static void main(String[] args) {
        Principal service = new Principal(
                "orders-key-admin", "tenant-a", Environment.PROD,
                Set.of(Purpose.KEY_WRAP), false);

        KeyRequest generated = new KeyRequest(
                "tenant-a", Environment.PROD,
                Origin.DESTINATION_GENERATED,
                Purpose.KEY_WRAP, "AES", 256, true, null);

        KeyRequest importedWithoutApproval = new KeyRequest(
                "tenant-a", Environment.PROD,
                Origin.EXTERNAL_IMPORTED,
                Purpose.KEY_WRAP, "AES", 256, true,
                "source-audit-001");

        KeyRequest importedWithoutProvenance = new KeyRequest(
                "tenant-a", Environment.PROD,
                Origin.EXTERNAL_IMPORTED,
                Purpose.KEY_WRAP, "AES", 256, true, null);

        System.out.println(evaluate(
                service, generated, "tenant-a", Environment.PROD).code());
        System.out.println(evaluate(
                service, importedWithoutApproval,
                "tenant-a", Environment.PROD).code());

        Principal approvedAdmin = new Principal(
                "orders-key-importer", "tenant-a", Environment.PROD,
                Set.of(Purpose.KEY_WRAP), true);

        System.out.println(evaluate(
                approvedAdmin, importedWithoutProvenance,
                "tenant-a", Environment.PROD).code());
    }
}
```

### 13.1. Expected Output

```text
ALLOW
IMPORT_APPROVAL_REQUIRED
MISSING_SOURCE_PROVENANCE
```

### 13.2. Why Is a Policy Guard Only One Layer?

An `ALLOW` decision in code **does not guarantee** the key was properly created/imported:

- KMS/HSM must independently verify principal and API permissions.
- Import parameters/transport must bind destination/context.
- Metadata readback must match the request and true origin.
- Non-exportable holds only if enforced by the provider/module.
- Inventory must persist state/source and version.
- Direct KMS API bypass paths must be blocked by IAM.

**Never let callers submit `sourceEvidenceRef="approved"` and treat it as proof.** `sourceEvidenceRef` must resolve to a verified record with appropriate read access control.

### 13.3. Limitations of the Policy Example

- Algorithm set and key-size bounds are illustrative; production needs current standards, modes, and distinct cryptoperiods.
- Does not inspect ASN.1/PKCS#8/PKCS#12 or key parameters.
- Lacks KMS/HSM APIs, exceptions, multi-party approvals, or retries.
- Lacks checks for key states, source copies, expiration, or auditing.
- Lacks non-exportability verification and cryptographic provenance attestation logic.
- Omits `ML-KEM`/`Ed25519` in the allowlist: real policies must expand as needed.
- Never replace vetted provider import workflows with this snippet.

---

## 14. Generated and Imported Keys in Envelope Encryption

### 14.1. KEK/DEK Architecture

```mermaid
flowchart TB
    KeySrc["KEK source: generated or imported"] --> KMS["KMS/HSM holds KEK"]
    KMS --> GDK["GenerateDataKey / Wrap DEK"]
    GDK --> Plain["Plaintext DEK in app if API returns it"]
    GDK --> Wrapped["Wrapped DEK + KEK ID/version"]
    Plain --> AEAD["AES-GCM encrypts payload"]
    AEAD --> Cipher["Ciphertext + nonce + tag"]
    Wrapped --> DB["Database / object storage"]
    Cipher --> DB
```

Here the **KEK** may be generated or imported. The **DEK** is typically generated separately and may enter the app in plaintext per `GenerateDataKey`. Thus track two separate origin/flow records:

```text
KEK.originAtKms = IMPORTED or GENERATED
DEK.originAtService = KMS_GENERATED or APPLICATION_GENERATED
DEK.plaintextExposure = APPLICATION_MEMORY
DEK.wrappedBy = immutable KEK key/version
```

### 14.2. An Imported KEK Does Not Automatically Make DEKs Imported

Suppose KMS holds an imported KEK, then generates a new DEK:

```text
Imported KEK (from customer HSM)
  └─ KMS GenerateDataKey -> new DEK
```

The DEK **does not become an imported key** just because an imported KEK wraps it. It keeps its own provenance.

### 14.3. Rotation When an Imported KEK Leaks at the Source

If the source HSM may have leaked the raw KEK, an attacker holding a KEK copy can unwrap corresponding wrapped DEKs (if they capture data). **Non-exportability on the destination HSM** cannot eliminate that risk.

Incident response may require:

- Identifying every wrapped DEK relying on the leaked KEK.
- Generating/importing a replacement KEK **from an uncompromised source**.
- Rewrapping DEKs if DEKs stayed safe and model permits.
- Checking whether attackers copied ciphertexts/wrapped DEKs.
- If attackers captured wrapped DEKs too, treat DEKs as exposed, generate fresh DEKs, and re-encrypt data.
- Auditing backups/snapshots and source copies.

### 14.4. Compromised Imported DEKs Are Not Cured by Rewrapping

**Rewrapping** only changes the key protecting a DEK. If a raw DEK was exposed or had low entropy, continuing to encrypt under the same DEK stays unsafe. Generate a **fresh DEK** and re-encrypt data within the affected scope.

### 14.5. AAD, Nonces, and Replay Are Independent of Key Origin

A generated AES-256 DEK still breaks security if the app reuses AES-GCM nonces under the same key or skips AAD checks. Same for an imported high-entropy AES-256 DEK.

Manage:

- Per-DEK nonce uniqueness.
- Authentication tag verification.
- Tenant/object binding via AAD from trusted context.
- Ciphertext versioning and immutable KEK key references.
- Storage or business-layer anti-replay/rollback where required.

**Right key origin does not substitute for right key usage.**

---

## 15. Signing Keys: Generated vs. Imported and Signature Trust

### 15.1. Private Key Generated Inside HSM

A signing service can run:

```text
HSM GenerateKeyPair(Ed25519 or RSA-PSS)
  -> privateKeyObject (non-exportable)
  -> publicKey
  -> PKI/trust registry binding
  -> authorized Sign operations
```

Keeping the key inside the HSM reduces external raw private key exposure. Still, enforce controls over **who requests signatures for what**.

### 15.2. Private Key Imported from a Legacy System

During migration, an old private signing key may be imported into a new HSM to preserve operations or verify legacy artifacts.

Risks:

- Source may still retain the original private key.
- Private key may have sat in PKCS#8/PKCS#12 files or crash dumps.
- Key may have been shared across multiple systems.
- Non-exportable attributes in the new HSM are not retroactive.
- Original key generation evidence may be absent.

**Mitigations:** clearly classify the imported key, constrain key usage, migrate to an HSM-generated keypair when policy demands, and retain historical public keys/certs for verification per retention.

### 15.3. Why Public Key Trust Does Not Come from Key Import

If an attacker inserts their own public key into an uncontrolled registry and signs data, the signature verifies mathematically under that key—yet **never proves** the attacker is `payment-service`.

Verify:

```text
identity / issuer / tenant
    -> trusted public key / certificate
    -> allowed signature algorithm / key usage
    -> transcript/message to verify
```

`kid` or self-declared labels in messages are selectors, never authorities.

### 15.4. Signing Key Rotation and Historical Evidence

New HSM-generated key:

1. Register new public key/certificate.
2. Switch new `Sign` traffic to the new version.
3. Keep `Verify` enabled on old public keys within retention windows where appropriate.
4. Revoke old signing privileges per policy.
5. Protect audits, timestamps, and approval evidence.
6. Upon old private key compromise, assess impact on past signatures by timestamp and trust state.

**Never delete old public keys** while historical evidence still needs verification, yet never keep old private keys permitted for new signing indefinitely.

---

## 16. Lifecycle: Rotation, Reimport, Expiration, and Disabling

### 16.1. General State Machine

```mermaid
flowchart LR
    Plan["PLANNED / APPROVED"] --> Create["GENERATED or IMPORTED"]
    Create --> Verify["METADATA_VERIFIED"]
    Verify --> Active["ACTIVE"]
    Active --> Retire["RETIRED_FOR_NEW_USE"]
    Retire --> Disable["DISABLED"]
    Disable --> Destroy["DESTROYED"]
    Active -->|"Compromise"| Revoke["REVOKED / INCIDENT"]
    Revoke --> Destroy
```

State names are conceptual; each KMS/HSM defines its own lifecycle semantics. For imported material, **key resource** and **material availability** may be two independent states.

### 16.2. Generated Key Rotation

For provider-generated keys, systems may offer automated rotation or managed versions per policy:

- Fresh key material is generated inside the module/provider.
- Aliases/active versions may update.
- Legacy data/KEK dependencies are preserved/migrated per mechanism.
- Audits log version events and affected scope.

**Never infer that automatic rotation automatically rewrapped every DEK or re-encrypted data.** KMS rotation and off-KMS data encryption are separate layers.

### 16.3. Imported Key Rotation

For imported keys, depending on provider:

1. Source generates fresh key material.
2. Source records evidence and source-copy policy.
3. Repeat the import workflow with proper wrapping/tokens.
4. Create new key version/resource per provider capability.
5. Verify destination key attributes/state.
6. Migrate workloads/aliases and dependent data.
7. Revoke old material/permissions when safe.
8. Check backups/DR and source-side retention of old material.

Some providers omit automatic rotation for imported key material. **Never assume generic features**; check exact APIs and key types.

### 16.4. Reimporting the Same Key Material

Some workflows allow reimporting the **exact same** raw material into the same logical key resource or key object. That **restores material availability**—it creates no new key, changes no entropy, and adds no security strength.

Importing different material under the same name/ID without versioning can break decrypt/verify of historical data. Follow provider versioning and key-identity rules.

### 16.5. Key Material Expiration

If imported material expires or is deleted at destination:

- Certain operations cease working.
- Ciphertexts may temporarily fail to decrypt/unwrap.
- Reimport must supply the **exact right material** for historical data when required.
- The source vault must ensure availability and custody.
- Audit and monitor alerts ahead of expiration.

Never treat expiration as proof all source copies are deleted. Separate `destinationMaterialStatus` from `sourceCustodyStatus`.

### 16.6. Disabling/Deleting and the Zero-Data-Loss Principle

Before deleting a generated or imported KEK:

```text
Do any wrapped DEKs still depend on it?
Do backups and DR still need the key?
Do historical signatures still need verification?
Is source material still available for recovery per policy?
Is there a legal/retention hold?
Did both owner and key custodian approve?
```

Deleting a key prematurely can render encrypted data **unrecoverable**, even with sound source provenance and intact ciphertexts.

---

## 17. Key Inventory: Never Store Just an Origin Flag

### 17.1. Minimum Schema

| Field | Meaning |
|---|---|
| `logicalName` | Stable role-based name. |
| `immutableKeyId` / `materialVersion` | Actual material identifier and version. |
| `originAtDestination` | GENERATED / IMPORTED / DERIVED / RESTORED per taxonomy. |
| `originReferenceBoundary` | Target module/provider serving as reference frame. |
| `sourceModuleRef` | External source when imported. |
| `sourceGenerationEvidenceRef` | Source key-creation evidence. |
| `importTransportEvidenceRef` | Wrapping/import/session evidence where applicable. |
| `sourceCopyDisposition` | Where source/backup/escrow copies sit and their status. |
| `algorithm`, `parameterSet` | Algorithm and exact parameter group. |
| `keyLengthKind`, `keyLengthBits` | Meaningful length matching key type. |
| `keyPurpose`, `allowedOperations` | ENCRYPT, WRAP, SIGN, MAC, DERIVE... |
| `exportPolicy`, `sensitiveAttributes` | Protection state at destination. |
| `providerRef`, `providerVersion` | Metadata verification source and key-object locator. |
| `tenant`, `environment`, `owner` | Usage boundaries and accountability. |
| `createdAt`, `importedAt`, `activatedAt` | Distinct lifecycle timestamps. |
| `materialExpiresAt`, `rotateBy` | Separate expiration and cryptoperiod. |
| `auditRef`, `policyVersion`, `lastVerifiedAt` | Evidence and reconciliation traceability. |
| `lifecycleState`, `materialAvailability` | Key state and material readiness. |

### 17.2. Key Origin Is a Graph Relationship

Material can traverse:

```text
HSM-A (generated)
   -> HSM-B (imported)
        -> backup module C (restored)
```

An inventory with one `origin=generated` column loses that trail. Prefer a **provenance graph**:

```text
source key object -> transfer event -> destination key object
                       |                 |
                    approval          current attributes
```

Each node records `keyId`, `moduleRef`, event IDs, and owner—zero raw keys needed.

### 17.3. Aliases Differ from Immutable Key IDs

After rotation:

```text
alias/orders-kek-active -> destinationKey-v4

old ciphertext -> wrappedDEK under destinationKey-v2
new ciphertext -> wrappedDEK under destinationKey-v4
```

Storing only the active alias loses the pointer to unwrap legacy data. Rule: persist **immutable key ID/version** in ciphertext metadata when formats/providers do not natively embed exact version resolution.

### 17.4. Never Treat Source Object Labels as Identity Guarantees

An operator can set `created-in-hsm=true` on anything. Verifying origin requires provider attributes and audits. Similarly, a source URI is a locator, **not proof the source generated the key per policy**.

---

## 18. IAM and Separation of Duties During Import

### 18.1. Roles and Permissions

| Role | Permissions Needed | Should Not Hold by Default |
|---|---|---|
| **Key Generator** | GenerateKey per spec in scope. | Out-of-scope export/delete, business data Decrypt. |
| **Import Operator** | Fetch import parameters, call import for approved keys. | Sign/Decrypt all keys, unapproved IAM edits. |
| **Source Key Custodian** | Control source key, wrapped export per policy. | Arbitrary full control over target KMS resources. |
| **Destination KMS Admin** | Manage key state/metadata/rotation. | Arbitrarily extract source raw material. |
| **Service Workload** | Sign/Wrap/Decrypt exact key ID, tenant, purpose. | Bulk CreateKey or material import. |
| **Auditor** | Read metadata, evidence, events. | Import, export, decrypt, alter audits. |
| **Recovery Operator** | Recover per runbook and approved windows. | Bypass all approvals, keep personal copies. |

### 18.2. Dual Control for Sensitive Key Imports

Some programs mandate **two independent people** or quorums when:

- Exporting/wrapping a long-term key from a source HSM.
- Importing a high-blast-radius KEK.
- Replacing root/signing keys.
- Enabling key backup/escrow.
- Changing policies to permit extraction or deletion.

Separating source and destination operators lowers the risk of one insider compromising the whole chain. Approvals must bind key ID, source/destination, expiry, and exact operation.

### 18.3. Preventing Confused Deputy Attacks

Wrong:

```text
Client sends:
    sourceKeyRef = "hsm-source/tenant-b"
    destinationKeyRef = "kms-dest/tenant-b"
Over-privileged backend executes import.
```

A privileged backend must never accept client-chosen key references while bypassing **authenticated tenant, authorized operation, registry mapping, and approval**.

Secure flow:

```text
Authenticated principal
  -> tenant/resource authorization
  -> approved source/destination mapping
  -> destination import session bound to request
  -> audit provenance and result
```

### 18.4. Separation of Key Usage

Imported HMAC keys authenticate webhooks; imported private signing keys sign; imported KEKs wrap. Never let one key serve incompatible purposes simply because its bytes are long enough.

**HSM key-usage attributes** and **caller IAM** must both restrict operations, not merely naming conventions.

---

## 19. Backup, DR, and Escrow: Crucial Differences

### 19.1. Generated Non-Exportable Keys

For non-exportable HSM-generated keys, backups may use vendor/policy-approved module replication/backup mechanisms, or none at all per design. Ask:

- Is backup a protected blob or internal replica?
- Does it preserve key ID/version and attributes?
- What quorum does recovery require?
- If the entire module fails, is there still a restore path?
- Does restore guarantee revoked keys are not re-enabled?
- Have historical decrypt/verify drills been exercised?

**Non-exportable does not mean unbackupable by default**; nor does it guarantee every backup is safe.

### 19.2. Imported Keys and Source Copies

Imported keys may retain source copies for reimport when the destination goes down. That brings an **availability benefit** alongside a **confidentiality risk**.

Decide explicitly:

- Should a source copy be retained?
- Where—HSM, escrow, or specific backup?
- Who holds recovery rights?
- In which regions may copies be used?
- When destination material is revoked, what happens to other copies?
- What proves source copies were destroyed?

There is no single "delete every source copy immediately" rule for every organization. Some systems require controlled escrow for DR, documented and blast-radius-assessed.

### 19.3. Key Deletion Risks

If the destination deletes imported material while no source copy remains, legacy wrapped DEKs/ciphertexts become **unreadable**. Conversely, unapproved surviving source copies post-revocation continue threatening legacy data.

Balance **confidentiality, availability, and retention** with evidence and approvals.

### 19.4. Reimport Is Not Key Rotation

If DR reimports the exact same raw KEK:

```text
KEK_old -> import same bytes -> key object restored
```

That is recovery, not replacing the secret. Never report "key rotated" just because a new destination key handle was allocated.

### 19.5. Restores Must Never Roll Back Authorization

A backup may hold old IAM grants or alias mappings. Restoring revoked grants or repointing an active alias to a compromised key reopens abuse.

Post-restore:

1. Reconcile current policies and deny lists.
2. Verify key resource version/issuer identity.
3. Check imported material state/expiry.
4. Run decrypt/verify tests and audit checks.
5. Re-block privileges revoked prior to the incident.

---

## 20. Incident Response: When an Imported Source Key Is Compromised

### 20.1. Scenario

`HSM-A` generated a KEK that the enterprise imported into `KMS-B` to guard invoice DEKs. Later, an unencrypted backup at the source system is found containing the plaintext KEK.

Even though `KMS-B` marked the key `non-exportable`, an attacker may have copied the raw KEK from the source backup.

### 20.2. Blast Radius Analysis

Identify:

- Which key versions/IDs exist at source and destination?
- Which wrapped DEKs sit under this KEK?
- Do backups/snapshots hold wrapped DEKs or ciphertexts?
- Could attackers have accessed those copies?
- Did any other KMS/HSM import the same material?
- Was any traffic, HMAC, or signing material reused?
- Do logs or audits show anomalous usage?

**Do not look solely at destination HSM audits**, because the breach occurred outside that boundary.

### 20.3. Response Actions

1. Isolate the source backup and block further spreading.
2. Revoke related export/import rights and privileged credentials.
3. Place the suspected compromised key into a restricted state per runbook.
4. Generate/import a replacement KEK **from an independent, uncompromised source**.
5. Plan rewrapping all still-safe DEKs; evaluate **DEK rotation/re-encryption** if attackers could have accessed wrapped DEKs.
6. Check data dependencies, backups, legal retention, and DR.
7. Check Sign/MAC operations if any other keys were misused.
8. Preserve secret-free audit/provenance evidence.
9. Update threat models, import policies, and preventive tests.
10. Destroy the old key only once dependencies clear and approvals are signed.

### 20.4. What If a Module-Generated Key Shows Signs of Exposure?

Possible causes:

- Module/firmware vulnerability.
- Administrator misconfigured usage/export policies.
- Software unintentionally handled raw keys off-boundary.
- `Sign`/`Decrypt` credentials stolen and abused.
- Backup/restore policy violations.

Never infer **private key bytes were extracted** solely from a spike in Sign calls; investigate to separate **key extraction** from **unauthorized use**. Both can still mandate rotation/revocation depending on risk.

---

## 21. Testing: Verifying Generated/Imported Keys Match Claims

### 21.1. Matrix of Negative and Functional Tests

| Test | Input / Scenario | Expected Outcome |
|---|---|---|
| `T-GEN-01` | Unauthorized workload calls GenerateKey | DENIED + audit |
| `T-GEN-02` | Software signing keygen attempted while HSM is down | No policy-violating fallback |
| `T-GEN-03` | Attempt RSA parameter below policy | REJECT |
| `T-IMPORT-01` | Import lacking approved source evidence | REJECT |
| `T-IMPORT-02` | Expired/wrong-destination import token/wrapping context | REJECT |
| `T-IMPORT-03` | Key spec/length mismatches destination object | REJECT |
| `T-IMPORT-04` | Attempt to import tenant B key via tenant A backend | DENIED |
| `T-IMPORT-05` | Unknown source entropy/provenance | UNKNOWN or REJECT per policy |
| `T-ATTR-01` | Export requested on non-exportable test key in module | Provider DENY |
| `T-ATTR-02` | Key with usage SIGN called for DECRYPT | DENIED |
| `T-META-01` | HSM metadata says IMPORTED while registry says GENERATED | DRIFT alert |
| `T-META-02` | Import succeeds yet registry times out | Reconcile, no blind duplicate creation |
| `T-ROTATE-01` | Alias switches version yet legacy wrapped DEKs unmigrated | Dependency alert |
| `T-REIMPORT-01` | Imported material expires and is reimported per policy | Historical test data decrypts again |
| `T-DR-01` | HSM/KMS/registry restore test | Exact key references, authz, and data recovery |
| `T-LOG-01` | Error paths during import | Zero raw keys in logs/artifacts |
| `T-INC-01` | Source key flagged compromised | Block new use, trigger incident workflow |

### 21.2. Tests Must Never Expose Production Keys

Never run "try exporting the production private key to see if it blocks" when there is any risk it might succeed. Attribute testing must rely on:

- Read-only provider metadata.
- Controlled test keys/tokens.
- Approved negative export attempts.
- Audits proving requests reached the true enforcement layer.
- Zero raw material saved in test outputs.

### 21.3. Evidence Collection

Each test should store:

```text
requirementId
controlId
testId/version
sourceKeyRef (if imported)
destinationKeyId/version
moduleRef/providerVersion
principal/tenant/environment
operation
expectedResult/actualResult
timestamp
auditCorrelationId
artifactRef
PASS/FAIL/UNKNOWN
```

Protect evidence integrity and retention. A `non-exportable` flag in an app database **is insufficient** without verifying provider enforcement.

### 21.4. Control Effectiveness

**Design effectiveness:** workflow is designed to block imports lacking source proof.

**Operating effectiveness:** over the audit period, every production imported key actually possessed:

- Valid approval.
- Source evidence.
- Destination metadata readback.
- Passing import tests.
- Inventory mapping and audit logs.
- Zero bypasses via privileged direct imports.

Having a "BYOK runbook" does not prove every past import was secure.

---

## 22. Case Study: Moving a KEK from an On-Premise HSM to Cloud KMS

### 22.1. Context

An organization has an on-premise HSM generating and holding an AES-256 KEK wrapping `Billing Service` DEKs. Moving to the cloud, they weigh two paths:

**Option 1 — Generate fresh inside the new KMS:**

- Create a brand-new KEK directly inside Cloud KMS.
- Rewrap DEKs from the old KEK to the new KEK via workflow.
- Reduces long-term dependency on the original source key.
- May need a temporary process authorized to unwrap at source and wrap at destination.

**Option 2 — Import into the new KMS:**

- Keep the existing KEK material.
- Export/wrap from the source HSM via supported mechanisms.
- Import into the destination KMS.
- Verify ciphertext/wrapped DEK compatibility and key attributes.

### 22.2. Decision Matrix

| Criterion | New KMS-Generated KEK | Import Old KEK |
|---|---|---|
| Preserves old raw material | No | Yes |
| Dependency on source copies | Can shrink post-migration | Retains history and may need source escrow |
| Migrating wrapped DEKs | Usually requires verified rewrapping | May be smoother or still need rewrapping depending on wrap format |
| Security provenance | Generated at destination | Source provenance + import chain |
| Source-key recovery | Depends on key history/migration | May need source escrow/reimport |
| Provider feature dependencies | Module keygen/rotation | External-origin import APIs, wrapping, expiration |
| Prior source compromise | New KEK limits future impact | Old KEK still carries past exposure risks |
| Time/effort | Migration overhead | Custody/import control overhead |

**Never decide solely to avoid rewrapping.** An imported key may carry unacceptable source exposure history; a newly generated key requires careful data migration and backup planning.

### 22.3. Recommended Migration Flow

```mermaid
flowchart TD
    A["Inventory old KEK and dependent DEKs"] --> B["Assess source provenance + threat model"]
    B --> C{"Generate new or import old?"}
    C -->|"New"| D["Generate KEK in destination + verify attrs"]
    C -->|"Import"| E["Approved source export/wrapping + import"]
    D --> F["Rewrap/ciphertext compatibility tests"]
    E --> F
    F --> G["Register immutable destination key version"]
    G --> H["Canary migration + readback"]
    H --> I["Gradual cutover with rollback plan"]
    I --> J["Full dependency reconciliation"]
    J --> K["Retire old KEK and manage source copies"]
```

**Control point:** never send raw KEKs into automation logs, shell history, or SCM. If the source HSM forbids export by policy, adopt the new KEK / re-encryption option—**never disable security policies just to migrate faster**.

### 22.4. Metadata Illustration for Both Options

```yaml
# Key generated at destination:
destination:
  keyId: kms-key-new-v1
  origin: DESTINATION_GENERATED
  purpose: KEY_WRAP
  exportPolicy: NON_EXPORTABLE
  sourceKeyRef: null

# Key imported at destination:
destination:
  keyId: kms-imported-key-v1
  origin: EXTERNAL_IMPORTED
  purpose: KEY_WRAP
  exportPolicy: NON_EXPORTABLE
  sourceKeyRef: hsm-onprem-key-v7
  importEvidenceRef: audit-import-002
  sourceCopyDisposition: CONTROLLED_ESCROW
```

These structures are conceptual examples, **not a specific cloud's key-management API schema**.

### 22.5. Mandatory Pre-Cutover Checks

1. Sample data from every significant key version/backup.
2. Verify unwrap under old KEK and rewrap/new-key compatibility.
3. Verify ciphertext integrity, algorithm, and AAD.
4. Verify workloads access only their exact tenant's keys.
5. Verify all required key operations are supported at the destination.
6. Test invalid/expired/cross-tenant import tokens in a test environment.
7. Reconcile all DEK dependencies and source copies.
8. Rehearse disaster recovery and material reimport if needed.
9. Verify audits, alerts, and approval chains.
10. Disable the old key only once zero unresolved dependencies remain.

### 22.6. Expected Outcomes

A sound migration delivers:

- Immutable key IDs/versions and provenance chains.
- Protected, recoverable DEKs.
- Zero raw secrets in logs/artifacts.
- Least-privilege IAM and tenant isolation.
- Clear import/create/rewrap/cutover audits.
- Explicit source-copy and expiration policies.
- Rollback plans that never resurrect revoked grants or compromised keys.

---

## 23. Common Mistakes

| Mistake | Why Dangerous | Remediation |
|---|---|---|
| Assuming every key in KMS is KMS-generated | Misses imported/BYOK material | Record module-relative origin and read back provider metadata |
| Assuming imported keys are always weak | Misjudges strong source HSMs | Evaluate provenance/entropy and chain of custody |
| Assuming non-exportable imported keys never left HSMs | Falsifies key exposure history | Govern source copies and transport |
| Judging keys by bit size alone | AES/RSA/ECC strengths and entropies differ | Check algorithm + params + entropy + purpose |
| Hashing a timestamp to AES-256 and importing it | Predictable seed | Approved CSPRNG/DRBG at source |
| Calling `SecretKeySpec` an HSM import | Key stays in JVM | Provider-specific secure import |
| Printing `getEncoded()` to compare keys | Exposes raw secrets | Use key IDs, metadata, controlled fingerprints |
| Using client-chosen key IDs | Confused deputy, cross-tenant | Trusted registry/authorization |
| Ignoring import token/wrapping binding | Wrong target or replay | Verify tokens, expiry, destination |
| Sending raw private keys via email/tickets | Uncontrolled copies | Secure transport/wrapping workflows |
| Importing legacy private keys and assuming non-repudiation | Key may have been used/leaked at source | Custody, signer authz, PKI, auditing |
| Treating sensitive as never-extractable | Confuses PKCS#11 semantics | Verify attributes independently |
| Treating non-exportable as immune to abuse | Signing/decrypt oracles still exist | IAM, operation authz, rate limits |
| Sharing one imported KEK across all tenants | Large blast radius and boundary | Separate keys by tenant/purpose |
| Lacking source evidence | Cannot prove secure keygen | Provenance chain, UNKNOWN/review |
| Rotating alias and claiming key material changed | Old key may still be active | Immutable key versions and rotation events |
| Reimporting identical material and reporting rotated | Secret never changed | Distinguish restore from rekey |
| Rewrapping a leaked DEK | DEK remains compromised | Generate fresh DEK and re-encrypt |
| Retaining source copies indefinitely uncontrolled | Hard to revoke/destroy | Custody/escrow policy, retention |
| Leaving imported material expiration unmonitored | Sudden loss of decryption | Deadline alerts/reimport/DR drills |
| Deleting KEK before clearing dependencies | Historical data loss | Deletion gate and migration checks |
| Creating software keys when HSM is down | Breaks non-exportable policy | Fail closed or approved degraded mode |
| Testing only ImportKey happy path | Misses authorization bugs | Negative tests, failure/partial states |
| Not reconciling after timeouts | Orphaned keys/duplicated material | Idempotency and reconciliation |
| Treating a FIPS badge as certifying the whole BYOK pipeline | Wrong boundary and approved-mode scope | Module/version/security policy and end-to-end controls |

---

## 24. Production Checklist: Generated Keys vs. Imported Keys

### Source and Boundary Selection

- [ ] Define the target cryptographic boundary and key purpose.
- [ ] Distinguish module-generated, application-generated, imported, derived, and restored.
- [ ] Prefer in-module generation when non-exportability is required, matching provider capabilities.
- [ ] For imported keys, establish clear business/security justification for BYOK/migration.
- [ ] Collect source generation/entropy evidence and source owner.
- [ ] Assess everywhere raw keys ever existed and remaining copies.
- [ ] Never treat self-declared `origin` labels as proof.

### Key Generation and Import

- [ ] Algorithm, parameter set, size, and purpose allowed by crypto policy.
- [ ] GenerateKey uses evaluated DRBG/CSPRNG/entropy source.
- [ ] Import uses vendor-supported transport/wrapping mechanisms.
- [ ] Import parameters/tokens authenticated, destination-bound, and unexpired.
- [ ] Key usage/exportability/persistence enforced at destination.
- [ ] Imports approved with separation of duties where required.
- [ ] Zero raw keys in code, config, logs, shell history, or CI artifacts.
- [ ] Provider metadata readback and safe functional test completed.
- [ ] Provisioning enforces idempotency/reconciliation on API timeouts.

### IAM and Key Protection

- [ ] Authenticated principal bound to exact tenant, account, region, and key ID.
- [ ] Grant Sign/Decrypt/Wrap/Import/Generate only to required workloads.
- [ ] Never accept key handles directly from unvalidated requests.
- [ ] Non-exportability enforced by module attributes, not just database flags.
- [ ] Logs capture actor, operation, key ID/version, result, and audit correlation.
- [ ] Anomaly alerts for grants, exports, imported states, and key usage.
- [ ] Imported public keys have PKI/trust registry bindings.

### Lifecycle and Recovery

- [ ] Inventory tracks destination-relative origin, provenance, and source/destination mappings.
- [ ] Imported-material expiry/reimport policies verified per provider.
- [ ] Source copies/escrow/backups governed under explicit retention.
- [ ] Rotation distinguishes alias cutover, rewrap, and DEK re-encryption.
- [ ] Reimporting identical bytes is never classified as rotation.
- [ ] Ciphertexts/historical signatures retain key-version references.
- [ ] Dependencies checked prior to disable/destroy.
- [ ] DR decrypt/verify rehearsed without unauthorized IAM/alias rollbacks.
- [ ] Runbooks ready for source-key compromise or lost destination material.

### Testing and Auditing

- [ ] Negative tests cover cross-tenant, wrong key spec, expired tokens, and export-deny.
- [ ] Tests confirm no HSM→software fallback when forbidden by policy.
- [ ] Verified API readbacks for key attributes and true origin.
- [ ] Alerts for metadata drift, unknown origin, and expiring material.
- [ ] Source-copy disposition checks and complete audits.
- [ ] Never stamp PASS when source evidence is missing or KMS metadata is unreachable.
- [ ] Owners, exception expirations, and remediation plans assigned.

---

## 25. Self-Check Questions

**Question 1.** The same AES-256 key is generated in HSM-A and imported into HSM-B. How should `origin` be recorded for HSM-B?

**Hint:** `IMPORTED` relative to HSM-B, with `source=HSM-A` and HSM-A keygen evidence. Never record simply `GENERATED` ignoring the target boundary.

**Question 2.** An imported private key is marked non-exportable at the destination HSM. Can you claim the key never existed in host RAM?

**Hint:** No. It may have had copies at the source/host prior to import.

**Question 3.** Does BYOK always mean the key is never placed inside the cloud provider?

**Hint:** No. BYOK usually means key material **imported into the target management system**; external-key/HYOK is a distinct provider-dependent model.

**Question 4.** Does a 32-byte key from `SHA256("password123")` imported into KMS guarantee 256 bits of entropy?

**Hint:** No. Unpredictability depends on the source secret; hashing adds no entropy to a weak password.

**Question 5.** Why must import tokens/wrapping parameters bind the destination key?

**Hint:** Prevents importing to the wrong target, wrong tenant/region, or replaying import artifacts improperly. Binding scope depends on the API.

**Question 6.** Why is `SecretKeySpec(byte[], "AES")` in Java not an HSM import?

**Hint:** It constructs a software key object from bytes; it transfers no key into an HSM per protocol/provider.

**Question 7.** What does `CKA_LOCAL` help distinguish?

**Hint:** Whether a key was generated on the token per PKCS#11 semantics, yet still requires module evidence and policy verification.

**Question 8.** How can a non-exportable HSM key still be abused?

**Hint:** An attacker can compromise a workload's `Sign/Decrypt` credentials and call the API without extracting raw bytes.

**Question 9.** Does importing an existing KEK into KMS turn DEKs subsequently generated by KMS into imported keys?

**Hint:** No. Each key has its own provenance; KEK and DEK are distinct material.

**Question 10.** Is reimporting the exact same key bytes after expiration considered rotation?

**Hint:** No. That restores material availability without changing the secret.

**Question 11.** If an imported KEK leaks at the source, does destination export prohibition solve the risk?

**Hint:** No. Adversaries may hold raw material from the source; assess wrapped DEKs, ciphertexts, and re-encryption.

**Question 12.** What must inventory record to substantiate origin?

**Hint:** Source/destination module refs, provenance chain, import events, key ID/version, algorithm, attributes, source-copy disposition, and audit evidence.

**Question 13.** Must an imported private signing key bind its public key into a PKI/trust registry?

**Hint:** Yes. A valid signature under an arbitrary key proves no issuer/identity.

**Question 14.** If KMS creates a key successfully yet the API times out, what bug can immediate retry cause?

**Hint:** Spawning orphaned/duplicate resources; use idempotency and reconciliation.

**Question 15.** Why does KMS automatic rotation not mean all off-KMS DEKs were rewrapped?

**Hint:** KEK versions and external wrapped DEKs are separate material/records; migration depends on APIs and workflows.

**Question 16.** When should generating a fresh key be preferred over importing an old key?

**Hint:** When eliminating source exposure history, reducing custody/escrow, meeting non-exportability, or upgrading crypto policy—while still planning migrations and dependencies.

---

## 26. Summary

A **generated key** is fresh material created by key generation inside the considered boundary; an **imported key** is material that pre-existed outside and was brought into the target boundary. What matters is not the string in an `origin` field, but **provenance and the secret's full journey**.

A generated non-exportable key shrinks exposure risk because private/secret keys need not leave the cryptographic module. An imported key can remain strong and necessary for BYOK/migration, yet requires controlling **generation source, source copies, wrapping/transport, approvals, key attributes, reimport, expiration, and dependent data**.

Key takeaways:

1. **Origin is always relative to a module/boundary**; HSM-A generated can be HSM-B imported.
2. **Non-exportability at destination does not erase external material history**.
3. **Key length and algorithm alone do not prove entropy origin**.
4. **Import does not mean generate/derive/unwrap**, and **reimport does not mean rotation**.
5. **KMS/HSM IAM, tenant authorization, key usage, and auditing** remain vital even when keys cannot be exported.
6. **Key inventory must record provenance chains and immutable key IDs/versions**, not merely aliases.
7. **Rotating KEKs, rewrapping DEKs, and re-encrypting data are distinct tasks**.
8. **Backup/DR and source copies determine recoverability and blast radius**.
9. **Returning plaintext DEKs to Java under an allowed API is a different boundary** from signing entirely inside an HSM.
10. **Only with source evidence, testing, and sound operations** can key management truly claim policy compliance.

### Foundational References

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — purpose classification, lifecycles, key transport, and protecting keying material.
- **NIST SP 800-133 Rev. 2**, *Recommendation for Cryptographic Key Generation* — key generation principles and source protection.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — designing key management lifecycles, modules, and policies.
- **NIST SP 800-90A**, *Recommendation for Random Number Generation Using Deterministic Random Bit Generators* — DRBGs.
- **NIST SP 800-90B**, *Recommendation for the Entropy Sources Used for Random Bit Generation* — entropy sources and health tests.
- **NIST SP 800-38F**, *Recommendation for Block Cipher Modes of Operation: Methods for Key Wrapping* — AES key wrapping.
- **RFC 3394** and **RFC 5649** — AES Key Wrap and AES Key Wrap with Padding.
- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — security boundaries and module validation.
- **PKCS #11 (Cryptoki) specification** — `C_GenerateKey`, `C_CreateObject`, `C_UnwrapKey`, key objects, and attributes.
- **Java SE 17 JCA/JCE documentation** — KeyGenerator, KeyFactory, SecretKeySpec, and provider behavior.
- **OWASP Key Management Cheat Sheet** — sources, custody, import, usage, IAM, rotation, and auditing.
- **OWASP Cryptographic Storage Cheat Sheet** — DEK/KEK, envelope encryption, and AEAD.
