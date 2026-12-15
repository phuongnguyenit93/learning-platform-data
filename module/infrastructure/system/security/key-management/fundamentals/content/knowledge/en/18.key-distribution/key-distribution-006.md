# Key Export — Securely Exporting Cryptographic Keys in Key Distribution Workflows

## 1. What Is Key Export?

**Key export** is the process of moving a **key object**, **key material**, or a **protected representation of key material** out of the boundary where the key is managed so that another system, recipient, or environment can use or store it per policy.

You must clearly distinguish: **public-key export**, **raw symmetric/private key export**, **wrapped-key export**, and **device-managed backup/replication** are actions with **very different risk levels and meanings**.

For example:

- The invoice-signing service's public key can be published so recipients can **verify signatures**.
- An HMAC secret shared with a partner is a **secret**, so sending it externally must follow an approved distribution workflow.
- A DEK wrapped under a KEK can be stored alongside ciphertext in envelope encryption; a **wrapped DEK is not a raw DEK**.
- A non-exportable private signing key in an HSM is designed **never to be exported in plaintext via normal APIs**. When replacing an HSM, the organization may need a dedicated **backup/restore workflow** or to **generate a new key**, depending on the device.

In the **Key distribution** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, key export ties into the lifecycle from **generation, provisioning, storage, usage, rotation, and revocation to key destruction**. It also connects symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

> **Core principle:** **Not every key is permitted to be exported; not every export form exposes the key; and exporting a key in encrypted form does not automatically guarantee the recipient, purpose, or import process is valid.**

### Learning Objectives

After completing this lesson, learners can:

1. Distinguish **raw export**, **wrapped export**, **public-key export**, **backup/replication**, and **remote cryptographic use**.
2. Evaluate why exporting secret/private keys alters the **trust boundary** and **blast radius**.
3. Understand how to use **KEKs, AES Key Wrap, public-key wrapping, KMS/HSM, and PKCS#11** per platform capabilities.
4. Design approvals, authorization, **dual control**, recipient identification, secure transport, and auditing.
5. Analyze key export for **DEK/KEK, HMAC, private signing keys, ECDH, and recovery keys**.
6. Use Java JCA to demonstrate **wrapping/unwrapping an AES key** without logging raw keys.
7. Plan migration, import, rollback, rotation, and incident response for unauthorized key exports.

## 2. Basic Terminology: Export Is Not a Single Operation

| Term | Meaning | Does the raw secret leave the old boundary? |
| --- | --- | --- |
| **Public-key export** | Publishing a public key or certificate | No; this is public data of a key pair |
| **Plaintext/raw export** | Moving secret/private key bytes outside the boundary | **Yes** |
| **Wrapped-key export** | Wrapping a secret/private key under an allowed wrapping key | Plaintext material **should not leave the protection boundary during wrapping**, if the device supports internal handling |
| **Encrypted backup** | Backing up key material under a managed mechanism | Product-dependent; typically protected and restricted on where it can restore |
| **Replication/cluster sync** | Synchronizing keys across devices/partitions | Depends on boundaries, trust, and vendor mechanisms |
| **Key reference export** | Sending key ID/URI/handle/metadata | Does not export material; recipient still needs permission to use the key |
| **Remote cryptographic operation** | Sending `Sign`, `Decrypt`, `Unwrap` requests to KMS/HSM | The underlying key may never leave the device |
| **Key derivation** | Deriving child keys via KDF from a root secret | Child keys may leave, depending on API/policy |
| **Key migration** | Moving functionality and dependencies to another system | May require export/import, or simply rotating and migrating data |

### Example

~~~text
HSM holds private signing key
  |-- GetPublicKey --> public key / certificate (allowed to publish)
  |-- Sign(digest) --> signature (private key stays in HSM)
  |-- ExportRawPrivateKey --> blocked if key is non-exportable
  |-- ProtectedBackup --> only if device and policy support it

KMS holds KEK
  |-- GenerateDataKey --> temporary plaintext DEK + wrapped DEK (API-dependent)
  |-- Wrap/Unwrap --> operates on DEK per policy
  |-- ExportRawKEK --> may not be supported
~~~

**An API named `Decrypt` that returns a plaintext DEK** still effectively **sends a secret out to the client**, even if the API name lacks the word "Export". Evaluate risk based on **which material leaves the boundary**, not just the command name.

## 3. How Does Key Export Change the Trust Boundary?

Before export, a key may sit inside an **HSM/KMS boundary** with clear non-exportable constraints, IAM, and auditing. After exporting the raw key, **an extra copy** may live in RAM, files, network buffers, CI runners, or another system's secret manager.

~~~mermaid
flowchart LR
    K[HSM/KMS holding secret] -->|Remote Sign/Unwrap| O[Operation result]
    K -->|Wrapped export per policy| W[Key ciphertext]
    W --> T[Protected transport path]
    T --> D[Recipient import/unwrap boundary]
    K -.->|Raw plaintext export, if allowed| R[Host memory/file]
    R --> X[Risk of copying, dumping, logging, backup]
    O --> A[Business application]
    D --> B[Target key inventory and IAM]
~~~

### 3.1. Confidentiality

When raw keys exist in multiple places, adversaries have **more attack paths**: filesystems, memory dumps, build artifacts, snapshots, logs, backups, or recipient credentials.

### 3.2. Integrity and Authenticity

A secret transferred over an encrypted channel **is not guaranteed to be the right key**. The recipient must verify **sender origin, resource/key ID, algorithm, purpose, recipient binding, and version**; otherwise, the wrong key or a substituted key may be imported.

### 3.3. Availability and Recoverability

Disallowing export strengthens secret control, yet creates requirements for **backup/HA/DR**. Systems must select recovery mechanisms with appropriate assurances rather than creating off-policy raw exports "just in case".

### 3.4. Accountability

When multiple copies of a secret exist, it is difficult to conclude **who used the raw key externally**. KMS/HSM cannot observe offline operations performed with an exported copy. Export audits must record **where copies were sent, who received them, when, key version, and purpose**.

## 4. Is Key Export Always Necessary?

Not every "key transfer" requirement demands exporting key material.

### Prefer Lower-Risk Alternatives When They Meet the Goal

| Need | Option to evaluate first | When is export necessary? |
| --- | --- | --- |
| App needs to sign | Call `Sign` in KMS/HSM via key handle | Only when the target genuinely cannot use a remote signer and policy permits |
| Third party needs to verify signatures | Publish **public key/certificate** via trust channel | Never export private key |
| App needs to decrypt data | KMS `Decrypt/Unwrap`, envelope encryption | May return a **temporary DEK**, never export KEK |
| Moving cloud accounts/providers | Create new key, rewrap, or re-encrypt data | When identical material must be kept and a supported mechanism exists |
| Backing up HSM | Vendor-supported protected backup/replication | Avoid raw export unless strictly required |
| Distributing HMAC secret to partner | Secret provisioning via authenticated channel, scoped by purpose | Sharing the secret may be needed, but avoid plaintext email/chat |
| Rotating signing keys | Generate new key pair, distribute new public key | No need to export the old private key |
| Migrating app config | Distribute key reference/IAM | No need to move raw keys |

A valid key-export decision must demonstrate **why key handles, public keys, or key rotation cannot satisfy the requirement**.

## 5. Classifying Keys Before Export

Different key types entail different distribution rules.

| Key type | Nature | Export principle |
| --- | --- | --- |
| **AES DEK** | Symmetric secret encrypting data | Can be exported **in wrapped form**, or short-lived plaintext to workloads by design; avoid persistent plaintext storage |
| **KEK** | Secret protecting many DEKs | Prefer non-exportable inside KMS/HSM; large blast radius |
| **HMAC key** | Shared secret to generate/verify MACs | Provide only to exact partners/principals; protect channel and versions |
| **Private RSA/ECDSA/Ed25519 signing key** | Secret creating signatures | Prefer non-exportable when risk requires; exceptional exports demand strict controls |
| **Public key / certificate** | Non-secret, used for verify/encrypt/trust | Commonly distributed, yet must **authenticate origin and binding** |
| **Static ECDH/X25519 private key** | Secret computing shared secrets | Never send to peers in normal ECDH protocols |
| **Ephemeral ECDHE private key** | Temporary session secret | Do not export/back up long-term unless required by protocol |
| **Root/CA signing key** | Trust anchor with broad impact | Typically strictly controlled via ceremonies and dual control |
| **Recovery key** | Can unlock many secrets or backups | Narrow privileges, special access, consider quorum/threshold |

### Do Not Confuse Public Keys with Secrets

A public key is derived **from its corresponding private key**, so both components are mathematically related. Exporting public keys is standard in PKI, JWT/JWKS, or ECDH; **exporting a private key** is an entirely different, sensitive operation.

### Do Not Reuse Key Material for Distribution Convenience

Never use the same 32 bytes for AES-GCM, HMAC, and wrapping simply because "it's easier to send one secret". Separating **purpose, key usage, and cryptoperiod** limits the blast radius if one recipient exposes the key.

## 6. Plaintext Export: Why Must It Be Restricted?

**Plaintext export** delivers secret material to the recipient in directly usable form. It may be required in certain legacy systems, recovery, or migrations, yet it is a high-risk path.

### Commonly Overlooked Exposure Points

- Key bytes in **heap/native memory, clipboards, shell history, or process arguments**.
- Secrets appearing in **logs, stack traces, tracing payloads, or packet captures**.
- Unencrypted temporary files, download folders, or operator home directories.
- Secrets saved in CI variables/outputs or build artifacts.
- Copies inside **backups/snapshots** of hosts handling the export.
- Misused credentials/certificates authenticating the transport channel and import target.
- Recipient retaining the raw key after completing import.

### Minimum Controls If Policy Truly Permits It

1. Document an **approved justification** with key ID/version, scope, recipient, and validity window.
2. **Authenticated and encrypted** transport path, prioritizing wrapping with the recipient's key.
3. Restrict where the key appears in plaintext: isolated environment, least privilege, no logging.
4. Never send keys via email/chat not designed for secret exchange.
5. Verify successful recipient import **before** deleting the source copy.
6. Revoke export permissions/credentials, scrub temporary files, and inspect backups.
7. Log audit metadata; **never store raw keys in tickets or audit events**.

**A single raw export can permanently break the assumption that "the private key never existed outside the HSM".** Re-importing and marking it non-exportable does not eliminate the risk of prior copies.

## 7. Wrapped-Key Export: Moving Keys Out in Protected Form

**Key wrapping** uses a **KEK or public-key mechanism designed for key protection** to produce a *wrapped key blob*. The recipient must hold the **right permissions and unwrapping capability** to recover the key inside the target boundary.

~~~mermaid
sequenceDiagram
    participant O as Key owner
    participant C as Source key custodian
    participant S as Source KMS/HSM
    participant T as Secure transfer channel
    participant D as Destination KMS/HSM
    participant A as Auditor
    O->>C: Approve export of key/version/purpose/recipient
    C->>S: Request wrap of exact key and KEK/mechanism
    S-->>C: Wrapped key blob + permitted metadata
    C->>T: Send package and integrity-checked manifest
    T->>D: Deliver to verified exact recipient
    D->>D: Verify manifest/policy and unwrap/import
    D-->>C: Receipt with identity, key handle, and outcome
    C->>A: Source + destination audit, approvals, and receipt
~~~

### What Wrapping Protects

- Wrapping can keep key material **from appearing in plaintext on the wire** if source/recipient handle it inside their boundaries.
- Only the holder of the wrapping/unwrapping key or corresponding recipient private key can unwrap by design.
- Standard mechanisms can provide **integrity checks over the key material**.

### What Wrapping Does Not Guarantee Automatically

- Whether the recipient was **approved by the key owner**.
- Whether the wrapped blob was sent to the **right tenant/environment/target HSM**.
- Whether external metadata like `keyId`, `purpose`, or `expiresAt` is **authenticated**.
- Whether the secret was exposed **before wrapping or after unwrapping**.
- Whether administrative/backup controls at destination match the source.
- How the key at source continues to be used or must be revoked.

**Key wrapping is not a license to export keys.** Export workflows still require IAM, approvals, recipient authentication, and auditing.

## 8. Wrapping Key (KEK): Managed Separately From Exported Keys

A **KEK** protecting other keys must not simultaneously encrypt all data and sign all artifacts. In a separated design, KEKs have distinct **purpose, key usage, IAM, cryptoperiod, and storage boundaries**.

### Core Rules

- KEKs must be generated and protected using **appropriate algorithms and lengths**.
- Applications/roles with **Wrap** permission do not automatically hold **Unwrap**, and vice versa.
- In cross-organization transfers, know **who holds the KEK** and whether an untrusted party has unwrap rights.
- **Version wrapping keys** so recipients know which version to unwrap with.
- If a KEK is compromised, assess **all wrapped keys** accessible to the adversary.
- Never hardcode KEKs in source code or include them in the same package as the wrapped key.
- Never use homemade key-wrapping algorithms or AES-ECB as a wrapping mechanism.

### When Wrapped DEKs Sit Next to Ciphertext

In envelope encryption, a **wrapped DEK can be stored alongside ciphertext** if wrapping scheme, KEK, and permissions are properly protected. This does not make wrapped DEKs uncontrolled data: metadata, access control, and backups still matter.

### Non-Exportable KEK and Exportable DEK

A common design:

~~~text
KMS/HSM:
  KEK (non-exportable)
      |
      +-- Wrap / Unwrap DEK per IAM

Application / object store:
  data ciphertext
  wrapped DEK
  KEK key ID/version
  nonce, tag, AAD profile
~~~

**The raw KEK need not leave KMS/HSM.** Some APIs may return short-lived plaintext DEKs to applications, depending on product and policy, because applications need DEKs for AES-GCM data processing. Distinguish **DEKs leaving the boundary** from **KEKs leaving the boundary**.

## 9. Choosing a Secure Key Wrapping Mechanism

Not every encryption algorithm suits key export. Choose a **standard algorithm/format supported by both source and destination** and appropriate for the key type.

| Mechanism | Suitable use case | Points to verify |
| --- | --- | --- |
| **AES Key Wrap (AES-KW)** | Wrapping key material of length matching mechanism rules | RFC 3394 or app spec, valid lengths, key integrity, KEK |
| **AES Key Wrap with Padding (AES-KWP)** | Wrapping key material whose length does not fit standard AES-KW | RFC 5649, padding/format, interoperability |
| **AEAD such as AES-GCM** | Encrypting a package with AAD binding metadata | Unique nonces under key, tags, properly designed protocol/package |
| **RSA-OAEP** | Wrapping small secrets in key transport designs | Padding, hash/MGF1, plaintext size limit, recipient authentication |
| **HPKE / hybrid public-key encryption** | Protecting secrets for recipient public keys per supported suite/protocol | Suite, key validation, context, identity binding, and format |
| **Native HSM protected export / backup** | Migration/backup within a device ecosystem | Vendor-specific key format, firmware, partition, ACLs, and restore policy |

### 9.1. AES-KW Is Not AES-GCM

AES Key Wrap has its own mechanism and length rules, **and does not use random nonces/IVs like AES-GCM**. Never take a GCM example and rename it "AESWrap"; each algorithm has its own specification.

AES-KW **does not authenticate arbitrary external metadata outside the blob** such as recipient ID, source purpose, or expiration. If the app must protect the entire manifest, use a **package-structure authentication mechanism**, such as digital signatures or properly designed and executed AEAD/AAD.

### 9.2. RSA-OAEP Is Not for Large Files

RSA-OAEP is normally used to protect **short material**, such as a DEK. Size limits depend on modulus and hash. Never use RSA-OAEP to encrypt entire databases/files; combine it with **AEAD symmetric encryption** or standard hybrid schemes.

### 9.3. Encryption Alone Is Insufficient Without Source Authentication

A ciphertext encrypted for the recipient's public key **does not indicate it came from a legitimate sender**. To prevent key substitution, authenticate **source, manifest, approved action, and target** through a design with a proper trust anchor.

### 9.4. Do Not Invent Export Package Formats

Use **analyzed standards/protocols and provider APIs**, with explicit versioning. If two HSMs have incompatible wrapped-key formats or algorithms, the right solution may be **generating a new key and migrating data**, rather than forcing plaintext export from a non-exportable key.

## 10. Non-Exportable, Sensitive, and Key Attributes in HSMs

With **HSMs/PKCS#11**, key material can be governed by **object attributes**, mechanisms, token policies, and caller roles.

| Typical PKCS#11 attribute | Role | Notes |
| --- | --- | --- |
| `CKA_EXTRACTABLE` | Permits key export/wrapping via supported mechanisms | `false` usually blocks normal PKCS#11 wrapped export paths |
| `CKA_SENSITIVE` | Restricts querying sensitive values | Does not mean the key cannot be wrapped if extractable |
| `CKA_ALWAYS_SENSITIVE` | Records that the key was always sensitive per token semantics | Does not replace full provenance verification |
| `CKA_NEVER_EXTRACTABLE` | Records that the key was never extractable within the token | Does not prove the key had no copies prior to import |
| `CKA_WRAP` | Permits the key to act as a wrapping key | Does not prove it may export every key |
| `CKA_UNWRAP` | Permits the key to act as an unwrapping key | Requires recipient policy and target attributes |
| `CKA_WRAP_WITH_TRUSTED` | May require the wrapping key to hold the trusted attribute | Depends on token support/enforcement |
| `CKA_TRUSTED` | Trust attribute supporting certain mechanisms/policies | Permission to set this attribute must be tightly controlled |
| `CKA_ID` / `CKA_LABEL` | Locate and identify key objects | Labels are not required to be unique |
| `CKA_PRIVATE` | Controls object access prior to login | Not equivalent to `CKA_CLASS=CKO_PRIVATE_KEY` |

### 10.1. Non-Exportable HSM Is a Day-Zero Decision

If the requirement is **"the private key must never leave the boundary in plaintext via export paths"**, the strongest approach is **generate-in-HSM** configured as non-exportable from creation, paired with matching backup/HA policies.

Importing an existing external private key and setting `CKA_EXTRACTABLE=false` **does not erase older copies**.

### 10.2. Do Not Misunderstand `C_WrapKey`

In PKCS#11, **`C_WrapKey`** is a standard operation for wrapping a key when the **wrapping key, target key, mechanism, and session** satisfy applicable conditions. It is **not** a guaranteed "backdoor" to export a key marked non-extractable.

A device may offer **protected backup/clone** outside normal key-export APIs. Such workflows must be evaluated against vendor documentation and trust conditions, never mislabeled as unrestricted raw export.

### 10.3. Backup Mechanisms Do Not Prove Arbitrary Key Export

An HSM may support internal backups of non-exportable keys that **restore only within a controlled trust domain**. That differs from letting operators obtain raw keys or unwrap on any arbitrary device.

## 11. Managed KMS, Cloud HSM, and Key Export

Each **KMS/HSM** service has distinct APIs, key types, and export policies. Never guess capabilities from generic terminology.

### Common Categories

**Managed KMS with non-exportable KEKs**

- Provides key resources and IAM.
- Offers operations like `Encrypt`, `Decrypt`, `GenerateDataKey`, `ReEncrypt`, or `Sign` depending on provider.
- Does not support downloading raw KEKs/private keys by default.
- `GenerateDataKey` may return a **plaintext DEK and wrapped blob**, depending on API: this **does not mean the KEK was exported**.

**Customer-managed Cloud HSM**

- May expose PKCS#11, key object attributes, sessions/roles, and mechanisms.
- Some keys are configured **extractable**; others are **non-exportable**.
- Migration/backup may rely on clusters, secure cloning, or vendor wrapping formats.

**Self-hosted/on-prem HSM**

- The organization assumes greater responsibility for physical hardware, custody, backup media, firmware, quorum, and DR.
- Tamper/zeroization conditions and **backup restores** must be rehearsed.
- No universal wrapped export format is guaranteed to run across all vendors.

### Four Questions Before Approval

1. **Is this key type exportable per API/provider?**
2. **In what form can it be exported: public, wrapped, protected backup, or raw?**
3. **Who can modify policies to permit export or import?**
4. **After transfer, can the target protect the material at an equivalent level?**

If the answer to question 1 is **no**, do not look for "workarounds" to force key export. Consider **rotating at the destination** and **migrating cryptographic dependencies**.

## 12. Roles and Separation of Duties in Key Export

Key export, particularly of raw secrets or private keys, should be among the most **tightly restricted** operations in the key lifecycle.

| Role | Responsibilities | Should not do by default |
| --- | --- | --- |
| **Key owner** | Decides purpose, recipients, export conditions, and risk acceptance | Download raw keys merely because they are the owner |
| **Key custodian** | Operates HSM/KMS, selects approved mechanisms, orchestrates handoff | Self-approve and send keys to arbitrary targets |
| **Security approver** | Reviews algorithms, boundaries, wrapping methods, recipients, and exceptions | Use keys for business operations |
| **Destination custodian** | Verifies target, imports, applies policies, and retains evidence | Allow key use outside purpose |
| **Key user / workload** | Uses key per granted operations | Export or alter key policies arbitrarily |
| **Auditor** | Reconciles approvals, source/recipient, export/import, and deletion | Receive raw keys as evidence |
| **Incident responder** | Isolates suspected improper exports | Destroy keys without checking dependent data |

### Dual Control and Key Ceremonies

For **root/CA keys, recovery keys, HSM master keys**, or high-impact exports, you may need:

- Two **independent** approvers per policy.
- Key ceremonies with operators and witnesses.
- Quorum/threshold or split knowledge **if supported by the device and mechanism**.
- Separation between **proposer, approver, executor, and recipient**.

**Dual control differs from split knowledge and M-of-N.** Two clicks from the same individual or two accounts controlled by one admin do not guarantee independence. Never slice an AES key in half and claim you have secure secret sharing.

### Evaluating Indirect Permissions

An operator lacking `ExportKey` who can **edit key policies, change IAM roles, repoint aliases, or issue grants** can still expose keys via other APIs. Design to prevent **self-escalation**, not just blocking one action named "export".

## 13. Pre-Export Approval Workflow

There should never be an always-open "Download secret" button for administrators.

~~~mermaid
flowchart TD
    A[Export request with key ID/version, purpose, target] --> R[Assess: is exporting material required?]
    R -->|No| ALT[Remote operation / public key / new key + migration]
    R -->|Yes| C[Check exportability policy, risk tier]
    C -->|Not allowed| DENY[Reject, log audit]
    C -->|Allowed| OWNER[Key owner approval]
    OWNER --> SEC[Independent security approval if needed]
    SEC --> ID[Verify recipient identity, destination boundary, algorithm]
    ID --> CHECK[Preflight: metadata, key state, expected revision, TTL]
    CHECK -->|Failed| DENY
    CHECK -->|Passed| EXPORT[Wrap / export via approved provider API]
    EXPORT --> TRANS[Authenticated transport + integrity-protected package]
    TRANS --> IMPORT[Destination verify + unwrap/import]
    IMPORT --> AUDIT[Receipt, audit correlation, inventory + cleanup]
~~~

### Request Fields That Must Be Bound

- **Key ID and key material version**, not just an alias.
- **Key type, purpose, algorithm, environment, and tenant scope**.
- **Destination principal/organization/partition**, resource, and recipient key fingerprint.
- **Export mode** (`PUBLIC`, `WRAPPED`, `PROTECTED_BACKUP`, or `RAW_EXCEPTION`).
- **Wrapping mechanism**, KEK/recipient public key, and parameters.
- **Justification and expiration**; approval source and change request.
- **Permitted execution count**, idempotency, and expected key state.
- **Handling rules at destination**: import, non-exportable, usage, audit, retention.
- **Cleanup/retirement requirements** at source and intermediate hops.

### Do Not Reuse Approvals for Different Actions

An approval for **public key export** must never be used for **private key export**. An approval for `key-v2` must never apply to `key-v3` or another tenant.

Bind approvals to a **canonical request digest** or equivalent immutable mechanism with identity, expiration, and policy revision. Hashing a client-supplied string **does not prove the approver had authority**; the approval source itself must be authenticated.

## 14. Protecting the Recipient: Identity, Trust, and Recipient Binding

**A safely wrapped key sent to the wrong recipient can still be a severe incident.**

### 14.1. Authenticating the Recipient's Public Key

When wrapping for a recipient with RSA-OAEP/HPKE or a hybrid scheme, never simply trust a public key pasted in chat. Verify:

- Recipient identity and organizational authorization.
- Public key/certificate from a **trusted channel** or verified PKI/attestation source.
- Certificate chain, key usage, and expiry/revocation where applicable.
- Key fingerprint/recipient key ID bound to the approved request.
- Whether the destination HSM/KMS properly protects the **private unwrap key**.

### 14.2. Authenticating Symmetric Wrapping KEKs

When sharing a KEK between two environments, know **who holds the KEK and how it was initially distributed**. A stolen wrapped blob can be unwrapped by anyone holding the **matching KEK**.

Never place `wrappedKey` and the **raw KEK** in the same package.

### 14.3. Metadata Must Be Integrity-Bound

Fields such as `keyId`, `purpose`, `tenant`, `source`, `destination`, `algorithm`, and `createdAt` can be altered if sitting in unauthenticated JSON/YAML. Require an **authenticated manifest** via digital signature, AEAD associated data, or a properly designed protocol mechanism.

**AES-KW protects the key payload itself**, but does not bind external manifest fields outside the blob.

### 14.4. Transport Encryption Does Not Replace Package Protection

mTLS/TLS protects a transmission segment when properly configured and trusted. When packages sit in queues, object stores, or pass through multiple relays, **wrapped-key protection and manifest integrity** retain independent value.

## 15. Metadata-Level Secure Export Package Example

A key export record may carry metadata like:

~~~yaml
schemaVersion: "1"
exportRequestId: "exp-2030-0048"
source:
  service: "billing-platform"
  environment: "production"
  keyId: "billing-dek-v5"
  keyVersion: "v5"
  keyType: "AES_256"
  purpose: "INVOICE_DATA_ENCRYPTION"
destination:
  organizationRef: "approved-partner-a"
  targetBoundaryRef: "recipient-hsm-partition-id"
  recipientWrappingKeyRef: "recipient-wrap-key-v2"
  recipientKeyFingerprintRef: "approved-fingerprint"
export:
  mode: "WRAPPED"
  mechanism: "AES-KW-or-provider-approved-mechanism"
  wrappedKeyEncoding: "base64"
  wrappedKey: "<protected-key-blob-placeholder>"
  manifestIntegrityReference: "signed-manifest-or-authenticated-context"
  requestExpiresAtUtc: "2030-06-01T12:00:00Z"
approval:
  ownerApprovalRef: "owner-approval-42"
  securityApprovalRef: "security-approval-19"
  sourcePolicyRevision: "key-policy-r27"
destinationPolicy:
  requestedUsage: ["Encrypt", "Decrypt"]
  desiredExportability: "NON_EXPORTABLE_AFTER_IMPORT"
  importReceiptRequired: true
audit:
  sourceEventRef: "source-provider-event"
  transferCorrelationId: "transfer-correlation-id"
~~~

**This is an illustrative schema**, not a standard import format accepted directly by every KMS/HSM. Placeholder fields must be replaced with actual mechanisms' materials and references.

### Do Not Treat This YAML as Proof of Approval

The record only **references** approvals; an attacker can write arbitrary strings if uncontrolled. The executor must look up the **trusted approval source**, verifying identity, request digest, status, scope, and TTL.

### Do Not Write Raw Keys into Packages or Logs

`wrappedKey` remains policy-controlled data, yet differs from **plaintext key material**. Never add a `rawKey` field "for debugging" or store master/KEK keys next to the wrapped blob.

## 16. Java 11+: Demonstrating Wrapped Export of an AES Key

The example below uses JCA/JCE to create:

- An **AES-256 DEK** to transfer.
- A separate **AES-256 KEK**, using **AES Key Wrap**.
- A **wrapped key blob** via `Cipher.WRAP_MODE`.
- An **unwrap** step and verification by test-encrypting/decrypting data with the recovered key.

**This is an example of in-JVM cryptographic wrapping, not an HSM-backed export.** In production, source/destination must use providers/KMS/HSM with proper **key policies, auditing, recipient authentication, and KEK governance**.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class WrappedKeyExportDemo {
    private static final SecureRandom RNG = new SecureRandom();

    static SecretKey newAes256Key() throws GeneralSecurityException {
        KeyGenerator kg = KeyGenerator.getInstance("AES");
        kg.init(256, RNG);
        return kg.generateKey();
    }

    static byte[] wrapKey(SecretKey dek, SecretKey kek)
            throws GeneralSecurityException {
        // "AESWrap" is a JCE transformation name supported by some
        // providers; verify exact mapping/mechanism.
        Cipher wrapping = Cipher.getInstance("AESWrap");
        wrapping.init(Cipher.WRAP_MODE, kek);
        return wrapping.wrap(dek);
    }

    static SecretKey unwrapKey(byte[] wrapped, SecretKey kek)
            throws GeneralSecurityException {
        Cipher unwrapping = Cipher.getInstance("AESWrap");
        unwrapping.init(Cipher.UNWRAP_MODE, kek);
        return (SecretKey) unwrapping.unwrap(
                wrapped, "AES", Cipher.SECRET_KEY);
    }

    static byte[] encryptDemo(SecretKey key, byte[] nonce,
                              byte[] aad, byte[] plaintext)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(plaintext);
    }

    static byte[] decryptDemo(SecretKey key, byte[] nonce,
                              byte[] aad, byte[] encrypted)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(encrypted);
    }

    public static void main(String[] args) throws Exception {
        SecretKey dek = newAes256Key(); // Data key being exported
        SecretKey kek = newAes256Key(); // Separate wrapping key
        byte[] wrappedDek = wrapKey(dek, kek);

        // Recipient must be provisioned/manage the exact KEK via a
        // separate authenticated channel; NEVER send raw KEK in package.
        SecretKey importedDek = unwrapKey(wrappedDek, kek);

        byte[] nonce = new byte[12];
        RNG.nextBytes(nonce); // Fresh GCM nonce for test encryption
        byte[] aad = "training-only/tenant-a/invoice"
                .getBytes(StandardCharsets.UTF_8);
        byte[] input = "test-invoice-data"
                .getBytes(StandardCharsets.UTF_8);

        byte[] encrypted = encryptDemo(dek, nonce, aad, input);
        byte[] output = decryptDemo(importedDek, nonce, aad, encrypted);

        System.out.println("Wrapped export created: "
                + (wrappedDek.length > 0));
        System.out.println("Imported key works: "
                + MessageDigest.isEqual(input, output));
        System.out.println("Wrapped bytes length: "
                + wrappedDek.length);

        // Never print SecretKey.getEncoded(), raw KEK, DEK,
        // plaintext, wrappedKey blob, tokens, or HSM PINs.
        // Production: separate key provenance, recipient binding,
        // manifest signature, IAM, rotation, and auditing.
    }
}
~~~

**Expected output** (for providers supporting `AESWrap` and AES-256):

~~~text
Wrapped export created: true
Imported key works: true
Wrapped bytes length: 40
~~~

### Why Is the Wrapped Length Usually 40 Bytes?

With **RFC 3394 AES Key Wrap** and a 32-byte key payload, output typically adds **8 bytes of overhead** (40 bytes total) per the AES-KW format. This is not a fixed size for all wrapping mechanisms or key types.

### What Does the Example Prove?

- `dek` and `kek` are generated separately.
- `Cipher.wrap` produces a blob protected under the wrapping key.
- A recipient holding the matching KEK can `unwrap` and use the recovered DEK to decrypt sample data.
- **No raw key bytes need to be printed** to verify functionality.

### What Does the Example NOT Prove?

1. Does not prove DEK/KEK reside inside an HSM, because the code uses an in-JVM provider.
2. Does not prove an external recipient was authenticated; the code uses the **same KEK inside one JVM** for simplicity.
3. `AESWrap` does not protect **manifest metadata** outside the wrapped blob; production needs integrity/binding.
4. No dual control, approval, key ID/version, IAM, TTL, replay protection, or destination key policy checks.
5. Does not perform backup/import between two real tokens; does not guarantee HSM A ↔ HSM B compatibility.
6. `Cipher.unwrap` may create an **exportable key object in the JVM**; do not treat that result as non-exportable.
7. Under other providers or key attributes, `wrap()` may be rejected; **never fall back to raw export**.
8. The AES-GCM test snippet uses a **fresh nonce**; real encryption operations must enforce nonce management and usage limits.

### Note on Java Providers

The name `AESWrap`, use of `Cipher.WRAP_MODE`, and ability to export/unwrap a `SecretKey` are **provider- and key-type-dependent**. With PKCS#11, a `SecretKey` may be a **non-extractable handle**, and the provider must support a valid wrapping mechanism. **Never force calling `getEncoded()`** just to bypass a `wrap()` failure.

## 17. At Destination: Import, Validate, and Enforce Policy Before Use

**Successful export at source does not mean the key transfer is secure.** The key must be received by the **right destination boundary** with appropriate attributes and permissions.

### Key Ingestion Workflow

1. **Authenticate package/source** and verify manifest integrity.
2. Match **request ID, key ID/version, purpose, algorithm, tenant, and recipient** against approvals.
3. Check that the key material transfer **has not expired** and has not been used against policy.
4. Unwrap/import via destination APIs, avoiding bringing plaintext keys onto hosts unless needed.
5. Apply attributes such as **allowed operations, sensitivity, non-exportability, and key owner** per provider support.
6. Verify **import receipt**, state, and mapping from source ID to target ID.
7. Test operations with synthetic test data without exporting raw keys to "compare".
8. Record audits and update **key inventory/lineage**.
9. Activate for production only after appropriate testing and **pre-activation** approval.
10. Clean up temporary files, restrict copies, and revoke export/transfer permissions no longer needed.

### Assigning Key Identity at Target

An imported key may receive a **different provider resource ID or PKCS#11 `CKA_ID`**. Maintain a mapping:

~~~text
sourceKey: billing-dek-v5 @ source-kms
targetKey: imported-dek-47 @ recipient-hsm
materialReference: approved-transfer-event-0048
purpose: invoice-data-encryption
targetKeyVersion: import-v1
~~~

**Do not infer identical key material from identical labels.** Verify cryptographic interoperability through valid operations and trusted metadata.

### Imported Keys and Provenance

After import, an HSM may mark a key **non-exportable**, yet in reality the raw key already existed at source or in transit. **Generated/imported/restored** provenance, export history, and copies must be maintained in the inventory.

## 18. Key Export in Envelope Encryption: DEK and KEK

This is a critical use case in **Key distribution**.

~~~mermaid
flowchart TD
    APP[Authorized application] --> REQ[Generate DEK / request wrap]
    REQ --> KMS[KMS/HSM holding KEK]
    KMS -->|Temporary plaintext DEK if API permits| ENC[AES-GCM encrypt data]
    KMS -->|Wrapped DEK| STORE[(Ciphertext + wrapped DEK + key ID)]
    ENC --> STORE
    STORE --> READ[IAM-authorized reader]
    READ --> UNWRAP[KMS/HSM unwrap DEK]
    UNWRAP --> DEC[AES-GCM decrypt, verify tag/AAD]
    KEK[Non-exportable KEK] --> KMS
~~~

### 18.1. Is a Wrapped DEK Considered an Export?

From a key-material distribution perspective, a **wrapped DEK is a form of key moved outside under cryptographic protection**. It can be stored in a database or passed to another service **provided** unwrap permissions, algorithms, and metadata are properly designed.

### 18.2. Plaintext DEK From `GenerateDataKey`

Some managed KMS APIs return both a **plaintext DEK** and an **encrypted/wrapped DEK**. This allows applications to run AES-GCM on large payloads without sending entire payloads through KMS. However, the raw DEK can reside in application **memory/caches**.

Therefore restrict **TTL, usage scope, logging, crash dumps, and offline decryption paths**. **Disabling a KEK does not delete DEKs already sitting in caches**.

### 18.3. No Need to Export KEK When Migrating KMS

When migrating from `KEK-A` to `KEK-B`, a plan can **unwrap DEKs with `KEK-A` inside a secure boundary and rewrap with `KEK-B`**, or use supported transcrypt/rewrap APIs. Transferring raw `KEK-A` is usually **not the preferred approach**.

### 18.4. Rewrap Differs From Re-Encrypt

- **Rewrap:** the DEK stays unchanged; data ciphertext typically stays unchanged.
- **Re-encrypt:** replaces the DEK directly encrypting data, generating a new ciphertext/nonce/tag per AEAD.

If the **DEK was exposed**, rewrapping the same DEK under a new KEK **does not restore confidentiality**. Evaluate **replacing the DEK and re-encrypting**, including impacts on historical data.

## 19. Export in PKI, Signing, and Key Agreement

### 19.1. Publishing Public Verification Keys

For ECDSA/RSA-PSS/Ed25519, **public keys** can be exported and distributed via certificates, JWKS, or authenticated channels. Recipients must verify **chain/trust, key usage, key ID, algorithm, and policy**.

**Public keys can be public, yet not every public key claimed by a sender is trustworthy.**

### 19.2. Non-Exportable Private Signing Keys

Private signing keys for CAs, release signing, or high-value invoices should generally be generated and kept in an HSM with **`Sign` key usage and strict export policies** per risk tier.

If migrating to another HSM, evaluate:

- Secure backup/cloning if supported by the provider.
- Whether cross-HSM wrapping is compatible and permitted by policy.
- Generating a **new signing key pair**, updating public keys/certificates/trust, and retiring the old key.
- Retention of **public verification material** for historical signatures.

**Renewing a certificate using the same private key is not private-key rotation.** **Exporting a public certificate is not exporting a private key.**

### 19.3. JWT Signing Keys and JWKS

In OAuth/OIDC/JWT, public keys can be distributed via **JWKS**. Verifiers must pin trust sources and algorithms, never trusting arbitrary URLs or `kid`s injected into tokens by attackers.

Exporting private signing keys to run multiple issuers typically increases blast radius; consider a **central signing service** or distinct key pairs by tenant/issuer and design.

### 19.4. ECDH/X25519

ECDH protocols normally exchange **authenticated public keys**, never sending the private agreement key to peers. **Raw ECDH does not protect against MITM**; peers must be authenticated and an appropriate KDF/key schedule used.

For **ephemeral ECDHE**, session private keys should be created and discarded per protocol; **never export/back up long-term** just to "trace handshakes".

### 19.5. HMAC Secrets with Partners

HMAC is **symmetric authentication**: sender and receiver usually share the key. When sharing is required, use an approved provisioning path, dedicated key versions per partner, expiration, anti-replay, and rotation. Never use public key/certificate export as a "substitute" for protecting HMAC secrets.

## 20. Backup, Replication, and Disaster Recovery Are Not Raw Key Export

A non-exportable key can still have a **backup/DR** strategy via dedicated HSM/KMS mechanisms. Define the **exact boundaries**.

| Mechanism | Goal | What to verify |
| --- | --- | --- |
| HSM protected backup | Recover keys after hardware failure | Trust domain, recovery roles, firmware, media, audit |
| HSM cluster replication | Availability across nodes | Whether accidental deletions propagate to replicas |
| Cloud KMS multi-region replication | Use keys across regions per provider | Key identity, policies, permissions, consistency, and product limits |
| Key-wrapping export/import | Move material to an authorized recipient | Wrapping mechanism, recipient binding, import policy |
| Raw secret backup | Create secret copies outside boundary | Very high risk tier; only if allowed by policy with controls |
| Public certificate archive | Preserve historical verification ability | Contains no private key; needs provenance/trust metadata |

### HA Does Not Replace Backups

An HSM cluster protects against node failures, yet if an operator accidentally deletes a key and the change replicates, **all nodes lose the key**. Maintain a recovery strategy against **logical failures**, not just hardware failures.

### Recovery Needs Testing

Restore drills should use **test keys/data** and verify keys are imported with exact purpose/attributes, can run required operations, are fully audited, and **never require downloading raw keys for operators**.

### Destruction Must Account for Copies

When destroying a key, check **backups, replicas, wrapped keys, DR media, caches**, and retention. **Deleting an alias/metadata record does not mean key material was destroyed.**

## 21. Post-Export Lifecycle: Ownership, Rotation, and Revocation

An export can create additional **key copies and governance responsibilities**.

### 21.1. Before Activation

At destination, keep the key in a **pre-activation** state until verifying:

- Exact recipient, owner, and purpose.
- Exact algorithm, key size, key usage, and export policy.
- Tested IAM, restrictions, and negative tests.
- Backup/restore plan and audit correlation in place.
- No need to retain intermediate plaintext copies.

### 21.2. While Active

Both sides must know **who the owner/custodian is**, who may `Encrypt`, `Decrypt`, `Sign`, or `GenerateMac`, cryptoperiods, and incident contacts. If the same raw key is exported to multiple parties, **a compromise at any party** impacts everywhere that key is used.

### 21.3. Rotation

If a secret is shared with a partner, rotating the key on one side **does not automatically rotate it on the other**. Coordinate key versions, cutover, legacy acceptance windows, retries, and emergency revocation.

### 21.4. Revocation

**Revoking access permissions** at the source does not erase raw keys already exported. If a secret key resides at a recipient or was copied, **replace the key material** and handle dependent trust/data/signatures.

### 21.5. Destruction

Never destroy source material before verifying target import, backup/DR, and all resolved dependencies. Conversely, do not retain raw export sources indefinitely without an owner or purpose.

## 22. Audit: What Must Be Proven About Key Export?

**Key export is an event that can permanently alter where key material exists**, so audits must be trustworthy and correlate source with recipient.

### Illustrative Event Schema

~~~yaml
schemaVersion: "1"
eventType: "KEY_EXPORT_COMPLETED"
eventId: "evt-2030-0912"
requestId: "exp-2030-0048"
source:
  keyId: "billing-dek-v5"
  version: "v5"
  providerResourceRef: "source-key-resource"
  exportPolicyRevision: "policy-r27"
destination:
  organizationRef: "approved-partner-a"
  targetBoundaryRef: "recipient-hsm-partition-id"
  wrappingKeyRef: "recipient-wrap-key-v2"
action:
  exportMode: "WRAPPED"
  mechanism: "AES-KW"
  result: "SUCCESS"
  recipientReceiptRef: "import-receipt-id"
authorization:
  requestedBy: "source-custodian-a"
  ownerApprovalRef: "owner-approval-42"
  securityApprovalRef: "security-approval-19"
occurredAtUtc: "2030-05-20T09:00:00Z"
auditCorrelationId: "transfer-correlation-id"
~~~

This is an **example format**, not a universal event schema for all KMS/HSM products. Do not log wrapped key blobs or any secrets unless required and governed for auditing; usually storing a **reference** to an artifact in protected storage suffices.

### Events to Correlate

1. Export request created and scope frozen.
2. Owner/security approvals per policy.
3. Verification of recipient certificate/fingerprint and target capability.
4. Provider exports **public/wrapped/protected backup** or denies.
5. Package transported to specific endpoint.
6. Destination verifies, imports, and sets key attributes.
7. Recipient runs permitted test operation and returns receipt.
8. Temporary files cleaned up and export grants/roles revoked.
9. Key inventory updated with source–destination relationship.
10. Subsequent rotate, suspend, revoke, or destroy events.

**Source audit success does not replace the recipient's receipt.** If import fails, you must know where the package resides and what retry rules apply.

### Never Log Raw Keys in Audits

Even when an auditor asks for "proof the key transferred", the right proof is **provider events, key ID/version, receipt, checksum/manifest reference, and test operation**. Never paste DEK/private key bytes into logs or tickets.

## 23. Incident Response for Improper Export

Common scenarios:

- Raw private key downloaded by an unauthorized person.
- Wrapped secret sent to the **wrong recipient** who can unwrap it.
- Wrapping KEK or recipient private unwrap key compromised.
- Package contains bad metadata or was altered by an attacker.
- Secret persisted in logs, CI/CD artifacts, or uncontrolled backups.
- Operator used high privileges to temporarily enable exportability and revert policy.
- Destination imported with wrong usage or granted out-of-scope `Sign/Decrypt` rights.

### Conceptual Runbook

1. **Identify:** key ID/version, source, recipient, export mode, wrapping key, actors, timestamps, and transfer status.
2. **Contain:** revoke export permissions/credentials, block APIs and transport paths, protect audit trails.
3. **Assess copies:** where did the raw secret appear? Is it in memory/logs/files/backups/recipients?
4. **Assess unwrap capability:** does the adversary hold both the wrapped blob **and** KEK/private unwrap key or an oracle path?
5. **List dependencies:** ciphertexts, wrapped DEKs, signatures, HMAC messages, backups, and key consumers.
6. **Replace material as needed:** generate new keys, update IAM, cutover, rewrap, or re-encrypt per incident type.
7. **Revoke trust:** for signing keys, update certificates/JWKS/verification policies and assess issued signatures.
8. **Check legacy:** do not destroy old keys while recoverable data still depends on them; for exposed keys, enforce strictly scoped legacy access and incident policy.
9. **Notify and post-mortem:** notify organization/partners per workflow, preserve full evidence, and strengthen controls.
10. **Audit reconciliation:** confirm no off-policy exports/unwrapping continue after containment.

### Identify the Exact Risk Category

An **exposed wrapped key blob** does not mean the raw key is definitely exposed. However, if an attacker holds the **matching unwrap key** or API unwrap access, the risk can equal raw key compromise.

A **raw-exported private key** cannot revert to "never exported" via an import/non-exportable command. Without proof that all copies were controlled, evaluate **rotation and historical signature impact**.

### Rewrap Does Not Fix Raw DEK Compromise

If the adversary knows the plaintext DEK, wrapping the **same DEK** under a new KEK does not remove their ability to decrypt old ciphertexts. Consider **replacing the DEK and re-encrypting data**, alongside assessing stolen copies.

## 24. Case Study: Transferring DEKs to an Invoice-Processing Partner

### Context

The Billing system has invoices encrypted with an **AES-256 DEK**. A partner is authorized to process a limited dataset for the duration of a contract. The dev team proposes **sending the DEK via chat** so the partner can decrypt.

This proposal **fails key-protection goals**, because it lacks control over recipients, retention, key versions, and where raw DEKs appear.

### Improved Design

1. **Key owner** confirms which data the partner may receive, for what purpose, and for how long.
2. **Application/data owner** provides only the in-scope invoices; do not share a tenant-wide DEK if only specific records are needed.
3. **Security reviewer** verifies whether the partner has an HSM/KMS or trusted public wrapping key.
4. **Custodian** creates a partner-scoped DEK or **rewraps permitted DEKs**; never export the enterprise master KEK.
5. **Package** includes ciphertext, wrapped DEK, accurate key/algorithm metadata, and an authenticated manifest.
6. **Destination custodian** imports into a protected boundary, restricts usage, and issues a receipt.
7. **Partner application** decrypts within approved scope, with auditing and no DEK logging.
8. **When the contract ends**, both parties handle retention, access permissions, and generated data per policy.

### Why Not Send a Tenant-Wide DEK?

A per-tenant DEK can unlock more records than the partner's authorized scope. Upon exporting raw keys or letting the recipient unwrap, data exposure risks exceeding contractual data. A better solution is **re-encrypting the shared invoice subset under a dedicated DEK** or serving data through a controlled API.

### Lesson

**Key export must follow least-distribution principles for both secrets and data**: right recipient, right key, right scope, and right timeframe. Wrapping protects transit, yet **data authorization** still requires independent controls.

## 25. Case Study: Migrating a Private Signing Key Off an Old HSM

### Context

An enterprise holds private signing key `invoice-signing-v3` in an old HSM, configured as **non-exportable**. The device is reaching end-of-support, and the team wants to migrate to a new HSM while **keeping the same private key**.

### Options to Evaluate

| Option | Potentially suitable? | Risks/conditions |
| --- | --- | --- |
| **Protected HSM migration/backup** | If supported by vendor | Requires matching trust domain, firmware, roles, approvals, and auditing |
| **Cross-HSM wrapped export** | Only if key attributes/mechanisms allow | Non-exportable keys may **prohibit** this path |
| **Raw private-key export** | Incompatible with committed non-exportable policy | May be impossible via API; creates copy risks |
| **Generate a new signing key pair** | Often the viable path when material cannot move | Requires issuing certificates, updating verifiers/trust, and cutover |
| **Temporary remote signing via old HSM** | Possible transitional phase | Risks availability, support, latency, and retirement planning |

### Plan If Choosing a New Key Pair

1. Key owner approves lifecycle, purpose, and transition timing.
2. Key custodian generates a **new private/public pair in the new HSM**.
3. Distribute the **new public key/certificate** via a trust channel.
4. Test verifiers handling both historical v3 signatures and new v4 signatures per policy.
5. Switch new signing workloads to v4 and block new signing with v3.
6. Retain **v3 verification info** for historical signatures.
7. Destroy v3 material only after meeting retention, compliance, and approval workflows.

### Why Can "Keeping the Same Private Key at All Costs" Be Wrong?

Keeping the same key avoids updating verifiers, yet if it requires **breaking non-exportability policies** or exposing raw private keys onto hosts, the risk can outweigh the benefit. **Generating a new key, governing certificates/JWKS, and supporting trust transitions** is usually preferable.

## 26. Common Mistakes and Prevention

| Mistake | Consequence | Control |
| --- | --- | --- |
| Calling public-key export private-key export | Confuses risks and policies | Classify key material clearly |
| Sending raw DEKs over chat/email | Loses control over copies and recipients | Wrapped export, authenticated delivery |
| Sending wrapped key alongside raw KEK | Key wrapping loses security value | Independent KEK management |
| Using same raw key for data, HMAC, and wrapping | Expands blast radius and cross-protocol risks | Separate purposes/key material |
| Using arbitrary AES-ECB as "key wrapping" | Lacks standard format and integrity | Standard AES-KW/KWP or provider mechanisms |
| Assuming AES-KW protects manifest metadata | Attacker can alter fields outside the blob | Signatures/AEAD AAD or authenticated protocols |
| Fetching public wrapping keys from unauthenticated channels | May wrap for attacker | Verify certificates/fingerprints/recipients |
| Assuming TLS secures packages forever | Files can be stored/forwarded after TLS | Wrapping and manifest integrity |
| Setting `extractable=true` on all HSM keys | Opens off-policy export paths | Default non-exportable for critical keys |
| Calling `getEncoded()` to bypass HSM policy | Can expose raw secrets | Use provider APIs, never force raw export |
| Reading `CKA_SENSITIVE` and assuming key cannot wrap | Misunderstands attributes | Check `CKA_EXTRACTABLE` and mechanisms |
| Treating protected backups as unrestricted file exports | Crosses boundaries/hard to restore | Vendor backup/restore policy |
| Exporting keys without verifying import | No proof recipient can use them | Receipt + valid test operation |
| Marking key non-exportable after import and claiming never exposed | Old copies may still exist | Provenance and cleanup |
| Leaving HSM PINs/credentials in scripts | Secrets end up in repos/logs/history | Credential management, MFA/PAM |
| Logging only source export success | No visibility into where package landed | Source–transfer–destination audit |
| Using labels/aliases as unique key identifiers | Easy to ship wrong material/version | Key ID/version/fingerprint |
| Letting admins modify policy to export | Self-escalation | Dual control, IAM boundaries, auditing |
| Assuming revoking access deletes issued raw secrets | Recipient still holds copies | Rotation, recovery/incident plans |
| Only rewrapping after raw DEK exposure | Data remains decryptable with old DEK | Re-encrypt and assess history |
| Destroying source before testing target restore | Unrecoverable key or data loss | Migration preflight/DR validation |
| Ignoring secret backups/replicas | Material continues existing outside inventory | Lineage and retention |
| Exporting private signing keys to scale verifiers | Unnecessary, elevates risk | Distribute public keys/verify services |
| Sending ECDH private keys to peers | Violates key agreement model | Exchange only authenticated public keys |
| Ignoring provider key types | Incompatible wrapped formats | Compatibility testing + safe fallbacks |

## 27. Key Export Review and Testing Checklist

### A. Before Export

1. **Purpose:** Is there business evidence requiring key material export rather than using key handles/APIs?
2. **Key classification:** Is the key public, DEK, KEK, HMAC, signing, agreement, or recovery?
3. **Exportability:** Do key attributes and policies permit `PUBLIC`, `WRAPPED`, backup, or raw exception?
4. **Provenance:** Was the key generated in an HSM, imported, or restored; have copies ever existed outside the boundary?
5. **Owner/custodian:** Are individuals accountable for approving, executing, and receiving?
6. **Approval:** Are dual control/separation of duties enforced when required by risk tier?
7. **Exact scope:** Does approval bind key ID/version, tenant, purpose, algorithm, target, and expiration?
8. **Recipient:** Are the public wrapping key/certificate or shared KEK verified through a trusted source?
9. **Algorithm:** Is the wrapping mechanism/format supported by both source and destination?
10. **IAM:** Can the exporter self-grant raw export or alter policies/audits to bypass controls?
11. **Business data:** Are you exporting a key that unlocks more data than the recipient's scope?

### B. During Transfer and Import

12. **No raw logging:** No keys, KEKs, HSM PINs, tokens, or plaintexts in logs, traces, or tickets.
13. **Boundary:** Is wrapping/unwrapping executed inside protected boundaries per design, with no off-policy plaintext temp files?
14. **Package integrity:** Are key payload and manifest metadata properly authenticated?
15. **Recipient binding:** Exact target partition/account, key fingerprint, operation, and import permissions?
16. **Transport:** Authenticated and encrypted channel; packages stored in queues/storage remain protected?
17. **Replay:** Are expired or replayed requests rejected per workflow?
18. **Import attributes:** Does the key at destination carry proper usage, non-exportability, owner, and policy?
19. **Receipt:** Are import receipt, key ID mapping, and valid test operation present without printing raw material?
20. **Error path:** On wrap/import failures, never fall back to plaintext export or skip integrity checks.

### C. After Export

21. **Inventory:** Is there a source–destination map, copy count, key lineage, and cryptoperiod?
22. **Audit:** Are request/approval/source provider/transport/destination events correlated?
23. **Cleanup:** Have temporary files, transfer tokens, and elevated export permissions been revoked?
24. **Rotation:** Do parties know key versions, cutover, legacy period, and incident contacts?
25. **Backup/DR:** Do recovery and retention strategies avoid creating uncontrolled secret copies?
26. **Revocation:** Understood that revoking at source does not invalidate raw copies at destination?
27. **Compromise:** Runbooks for exposed wrapped keys, unwrap keys, raw keys, and stolen credentials?
28. **Data migration:** When replacing DEKs/KEKs, are rewrap and re-encrypt clearly distinguished?
29. **Signing trust:** When replacing signing keys, are public verifiers/certificates/JWKS and historical signatures handled?
30. **Destruction readiness:** Destroy at source only after import/restore and dependencies are verified?
31. **Negative tests:** Wrong recipient, wrong key ID/version, expired, tampered manifest, missing approval, and forbidden export must all be blocked.
32. **Review:** Can you prove **which key went where, by what mechanism, who approved it, how many copies remain, and who may use it**?

## 28. Takeaways and Decision Principles

**Key export** is moving a key or a representation of a key across **management/protection boundaries**. Never conflate **public-key export**, **raw secret export**, **wrapped-key export**, and **protected HSM backups**. For high-impact private signing keys or KEKs, keeping them **non-exportable in HSM/KMS** is typically an essential control; never bypass controls for convenience. When distributing a secret is truly necessary, use **standard wrapping mechanisms, recipient authentication, manifest integrity, least-privilege IAM, proper approvals, and end-to-end reconcilable auditing from source to destination**.

In **envelope encryption**, DEKs may exist briefly in plaintext while **wrapped DEKs** are stored with ciphertexts and KEKs remain in KMS/HSM. **Rewrapping DEKs** differs from **re-encrypting data with new DEKs**; if raw DEKs were exposed, replacing the KEK alone does not resolve the incident. For **digital signatures and key agreement**, distributing **authenticated public keys** usually suffices rather than private keys.

A strong Key export workflow accurately answers: **Which key? Which export form? Who decides? Sent to whom? Protected by what? How does the destination use and store it? What is the evidence? When are copies revoked or destroyed?** Every answer must align with **key lifecycle, separation of duties, KMS/HSM, key inventory, rotation, incident response, and retention**.
