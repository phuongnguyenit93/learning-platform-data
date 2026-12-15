# Key Separation

## Learning Objectives

After this lesson, learners can:

- Explain **key separation** and why different datasets/operations should not default to sharing a single key with unified access scopes, purposes, and lifecycles.
- Distinguish **data encryption**, **integrity authentication via MAC/HMAC**, **digital signatures**, **transport session keys**, **pseudonymization**, **tokenization**, **hashing**, and **key derivation**; never reuse the same secret key across incompatible cryptographic purposes.
- Design key boundaries by **environment, tenant, data group, purpose, service, recipient, and lifecycle**, balancing compromise blast radius against KMS/IAM/operational cost.
- Explain the relationship among **Data Encryption Keys (DEK)**, **Key Encryption Keys (KEK)**, root/KMS/HSM keys, and **envelope encryption**; understand why separated keys still require **record/field/purpose authorization**.
- Describe **AEAD (Authenticated Encryption with Associated Data)**, nonces/IVs, AAD, key IDs/versions, wrapped DEKs, and minimal metadata needed for safe decryption.
- Design **rotation, rewrap, re-encryption, revocation, incident response, and backup recovery**; avoid unsupported claims that rotating keys, deleting mappings, or deleting a key reference erases all data.
- Practice illustrative implementations using **Java/Spring Boot, AES-GCM, and a hypothetical KMS interface**, alongside YAML policies, SQL metadata, diagrams, threat models, and test matrices.
- Connect key separation with **data classification, minimization, masking, partner sharing, retention, deletion, logs, backups, and test data** across the entire lifecycle.

## 1. What Is Key Separation?

**Key separation** is the principle of **not sharing a single secret key or key-usage permission domain across tasks, objects, or protection boundaries that need isolation**, unless justified by reviewed technical and governance reasons.

For instance, an e-commerce platform handles:

- Recipient phone numbers and addresses for **delivery**.
- Transaction IDs for **payments/reconciliation**.
- Event data for **operational analytics**.
- Mappings between pseudonyms and real identities for **authorized re-identification**.
- **Production** data and **staging/test** data.
- Multiple **tenants or partners** with distinct authorizations.

If every dataset shares **one common AES key** known to or decryptable by all services, one key leak or misgranted role spreads blast radius far beyond the original purpose. With properly separated keys/permission domains, an entity allowed to decrypt shipping addresses for Tenant A **does not gain the capability** to decrypt payment records or Tenant B's data.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, key separation is **one protection layer for data that truly must be retained or shared**. It does not legitimize excess collection, over-retention, wrong permissions, or logging raw data.

> **Principle:** **If data is unneeded, do not collect or share it. When data is needed, choose exact permission and key boundaries; never use encryption as an excuse to keep every copy.**

### 1.1. Four Design Questions

1. **Which data does the key protect?** A field, object, dataset, tenant, environment, or data family?
2. **Who needs to use the key, and for which operation?** Encrypt, decrypt, wrap, unwrap, sign, verify, or MAC?
3. **If one key or identity is compromised, what else is exposed?** That is the real *blast radius*.
4. **Where do keys and ciphertexts travel across the lifecycle?** APIs, queues, exports, caches, logs, backups, partners, tests, and end-of-purpose.

A design saying only "AES-256 enabled" cannot be evaluated for separation without answering these questions.

### 1.2. Two Sides of Key Separation

**Cryptographic material separation:** isolated purposes or domains use **distinct keys**, or subkeys properly derived via a KDF designed for domain separation.

**Key usage permission separation:** a principal may call KMS `Encrypt` yet **cannot call `Decrypt`**; a workload can use one KEK without accessing KEKs of other tenants/environments.

Creating multiple aliases inside one KMS while granting every service `kms:Decrypt` across all aliases creates **separation on paper, not real permission isolation**. Conversely, restricting IAM while exporting the same plaintext key into multiple apps weakens isolation upon app compromise.

## 2. Concepts That Must Be Distinguished

| Concept | Purpose | Example | What Must Not Be Inferred |
|---|---|---|---|
| **Encryption key** | Encrypts/decrypts data per specific algorithm | DEK for AES-GCM | Does not protect plaintext once outside boundaries |
| **DEK – Data Encryption Key** | Encrypts data at object/data-group level | Random DEK for an export file | Not necessarily the root key inside KMS |
| **KEK – Key Encryption Key** | Wraps/encrypts other keys | KEK governed inside KMS/HSM | Should not act directly as a DEK when envelope design applies |
| **Root/master key** | Top tier in a key tree or management hierarchy | Controlled key hierarchy | Never grants every app automatic decryption rights |
| **HMAC key** | Generates MAC authenticating integrity/origin via secret | HMAC-SHA-256 for suitable internal tokens | Not a key to encrypt/decrypt content |
| **Signing private key** | Generates digital signatures | Key signing an assertion type | Never arbitrarily reused as an encryption key |
| **Public verification key** | Verifies matching signatures | Signer's public key | Holds no signing authority on behalf of issuer |
| **TLS/session key** | Protects communication channels | Session key for a TLS connection | Does not replace encryption at rest or object permissions |
| **Password hash salt** | Non-secret param preventing duplicates/precomputation in password hashing | Per-password salt | Not an encryption key or pepper |
| **Pepper** | Optional secret in a password hashing design | Secret governed separately from DB | Does not replace dedicated password hashing algorithms |
| **KDF/HKDF** | Derives context-scoped keys from suitable key material | Subkey with `info="purpose:..."` | Never increases entropy of weak inputs |
| **Key ID/alias/version** | Reference to a key and lifecycle state | `kms://prod/tenant-a/contact/v3` | ID itself is neither secret nor proof of authorization |
| **AAD – Associated Authenticated Data** | Binds metadata to AEAD ciphertext | Tenant/asset/schema version | Not encrypted confidentially by AEAD merely by being AAD |
| **Pseudonym/token** | Curbs identifier exposure in workflows | Purpose-scoped ID | Not anonymous by default and does not ensure authorization |

### 2.1. Encryption, Hashing, and Tokenization Are Distinct

- **Encryption** allows decryption with matching keys; restrict where decryption occurs.
- **Hashing** is one-way, not meant to recover plaintext; unkeyed hashes of emails/phones can be guessed or matched across small domains.
- **HMAC** uses a secret key to produce verifiable values; even for scoped pseudonyms, evaluate linkability and key access.
- **Tokenization** substitutes tokens for values, usually backed by a **mapping vault** or generation scheme; resolving mappings remains a privileged, audited action.
- **Masking** restricts display only; plaintext may still live in APIs, storage, caches, or logs.

Even **properly encrypted data** can be over-shared, used out of purpose, or over-retained. Key separation addresses only part of the risk.

### 2.2. Domain Separation Differs from Data Isolation

**Cryptographic domain separation** stops keys or cryptographic outputs from Domain A being mixed into Domain B. Yet if an app **returns Tenant B's plaintext to Tenant A** due to broken object authorization after decryption, holding separate DEKs **does not stop** the bug when the app holds decrypt rights for both tenants.

Thus, proper designs combine **key separation + IAM/KMS permissions + object/row/field authorization + purpose limitation + audits**.

## 3. Why Sharing Keys Is Risky

### 3.1. Widening Exposure When Secrets Leak

A single key embedded in configs shared across Checkout, Shipping, BI, and Support creates numerous leak points: environment variables, debug endpoints, core dumps, snapshots, CI logs, operator consoles, or developer laptops.

If compromised, all ciphertext encrypted under that key enters exposure scope—including **long-exported data** if copies remain unprotected elsewhere.

### 3.2. Over-Permissioning Key Usage Beyond Need

BI needs weekly order counts. Granting BI rights to decrypt the same key guarding addresses and payments gives BI technical capabilities exceeding its task even if the UI displays only aggregates.

**Preferred control:** keep raw contacts/transactions out of BI by aggregating at the source. If BI truly needs protected data, grant scoped purpose/field rights rather than reusing Shipping's service principal.

### 3.3. Shared Keys Complicate Rotation

A single suspected leak forces every connected system to rekey, trigger migrations, and track legacy versions. Deleting old keys can break recovery for unrelated retained data.

Reasonable scoping makes **rotation/revocation containable**.

### 3.4. Reusing One Key Across Algorithms

Never reuse the same secret byte string for AES-GCM, HMAC, an independent signing scheme, and identity tokens without careful domain separation. Each algorithm carries distinct key-structure/length rules, reuse constraints, and security proofs.

**Practical rule:** generate independent keys with CSPRNG or derive subkeys via a standard KDF with distinct context; never slice secret strings arbitrarily.

### 3.5. Encrypting Storage Then Logging Plaintext Still Leaks

A DB-encrypted field still exposes plaintext when a service decrypts and serializes it into logs, APMs, exceptions, CSVs, or events. Key separation does not protect **plaintext copies outside the boundary**. Design to **avoid creating unneeded copies** first.

## 4. Important Dimensions of Key Separation

| Dimension | Boundary to Assess | Design Example | Risk When Mixed |
|---|---|---|---|
| **Environment** | Production / staging / test / dev | Separate key hierarchies and IAM | Test workloads decrypting production |
| **Tenant/customer boundary** | Tenant A / B | Per-tenant KEKs or key scopes when fitting | One tenant's compromise impacting others |
| **Purpose** | Fulfillment / analytics / support | Keys or decrypt grants by purpose | Shipping keys reused for profiling |
| **Data category** | Contacts / payments / credentials / mappings | Dedicated policies/key domains per risk | One service decrypting unrelated data types |
| **Service/workload** | Shipping / Payment / BI | Distinct service identities and grants | Keys shared across applications |
| **Cryptographic use** | AEAD / HMAC / signing / wrapping | Separated key material or KDF subkeys | Cross-protocol key reuse |
| **Recipient/vendor** | Carrier A / Carrier B | Per-recipient encryption/access as needed | Partner reading another partner's exports |
| **Lifecycle** | Active / archived / revoked / rotated | Key versions and migration policies | Losing track of what remains decryptable |
| **Region/account** | Operational trust boundaries | Account/region KMS/IAM per threat model | Cross-region over-privilege, DR errors |
| **Sensitivity/impact** | High-identification data / aggregates | Key granularity and permissions by risk | Identical access for vastly different risk levels |

### 4.1. Not Every Dimension Needs a Separate Physical Key

Minting keys for **every field × tenant × service × day × partner** produces unmanageable key counts, costs, latency, retention overhead, and DR fragility.

Distinguish:

- **True cryptographic boundaries**: require distinct key material or KEKs to bound blast radius.
- **Permission boundaries**: may use IAM/ABAC and encryption context under one KMS root if architecture/threats allow.
- **Data boundaries**: field projections or omitting data can remove any need for keys at recipients.
- **Lifecycle boundaries**: per-object/record-group DEKs ease selective deletion and backup governance.

Base granularity on **threat models, object counts, access patterns, rotation/revocation capability, retention, and recovery requirements**.

### 4.2. Never Rely Solely on Alias Names

An alias `tenant-a-secret` proves nothing if IAM/KMS grants let every service decrypt it. Verify IAM/KMS grants, workload identities, key policies, encryption contexts (where supported), request logs, and **cross-tenant negative tests**.

### 4.3. Same Data Label Does Not Imply Same Key

Two tables both labeled `RESTRICTED` across **two purposes and two tenants** may need separate keys. Conversely, a large `CONFIDENTIAL` dataset may use envelope encryption with one scoped KEK and **per-object DEKs** effectively.

Classification prioritizes protection; it never replaces key-scope engineering.

## 5. Choosing Key Granularity: Field, Record, Object, Dataset, or Tenant?

| Scope | Benefits | Limits/Costs | When to Consider |
|---|---|---|---|
| **One app-wide key** | Very simple | Huge blast radius, hard rotation | Rarely fits multi-domain sensitive data |
| **Per environment** | Blocks test from decrypting prod | Does not isolate tenants or purposes | Almost always a vital boundary |
| **Per data category/purpose** | Limits privileges by business role | Complex if records serve multiple purposes | Contacts vs. payments vs. mappings |
| **Per-tenant KEK** | Isolates blast radius across tenants | More keys/grants, harder DR/rotation | Multi-tenant apps needing isolation |
| **Per-dataset KEK** | Simple governance for big datasets | Doesn't isolate objects via KEK alone | Homogeneous-access analytics datasets |
| **Per-object/record DEK** | Bounds DEK scope, aids selective re-encrypt/erasure | Higher metadata/wrapped DEK count, KMS load | Exports, files/records needing isolated lifecycles |
| **Per-field DEK** | Separates fields with distinct permissions | Complex queries/rotation/consistency | Fields with starkly different rights/retention |
| **Per-recipient encryption** | Recipients decrypt only their grants | Harder key exchange and post-delivery revocation | Exports/offline deliveries with clear boundaries |
| **Scoped derived subkeys** | Cuts management of many random keys | Relies on KDF/root secret and context uniqueness | Reviewed domain-separation designs |

### 5.1. Illustrative E-Commerce Model

- **Production and staging** run independent key hierarchies.
- **Contact data** and **payment/transaction secrets** never share DEKs.
- **Mapping vaults** enforce dedicated key policies with very few `Decrypt` services.
- **Carrier A** receives contacts strictly for assigned orders; BI holds **no contact decrypt rights**.
- **Each export object** uses a random DEK wrapped under a KEK scoped to the approved workflow.
- **Backups** govern keys/restores separately; never embed plaintext keys in app backups.

This is a reference design, not a mandate to give every tenant a dedicated KEK. Weigh tenant count, isolation needs, quotas, latency, and risks of workloads accessing multiple keys.

## 6. DEK, KEK, Root Keys, and Envelope Encryption

### 6.1. Key Tiers

In **envelope encryption**:

1. Generate a **random DEK** of proper entropy and length to AEAD-encrypt data.
2. Encrypt plaintext with **DEK**, producing ciphertext, nonce/tag, and matching AAD.
3. Use a **KMS/HSM-protected KEK** to *wrap* the DEK, keeping plaintext KEKs out of services where platform-supported.
4. Store **ciphertext, wrapped DEK, nonce, key ID/version, algorithm, and AAD/schema metadata** per storage contract.
5. On read, authenticated/authorized services call KMS to **unwrap** the DEK (or equivalent crypto API), decrypt within protected boundaries, and return needed projections only.

```mermaid
flowchart LR
    P[Plaintext to process] --> E[AEAD Encrypt]
    R[Object-specific random DEK] --> E
    R --> W[KMS: wrap DEK with KEK]
    W --> K[(Wrapped DEK)]
    E --> C[(Ciphertext + nonce + tag)]
    M[Key ID / version + AAD metadata] --> C
    K --> O[(Encrypted object)]
    C --> O
    A[Caller + IAM + purpose/object policy] --> D[Authorized decrypt flow]
    O --> D
    D --> U[KMS unwrap DEK]
    D --> V[AEAD verify + decrypt]
    U --> V
    V --> Q[Approved field projection only]
```

Simplified diagram: in AEAD, tags may be **appended to ciphertext** depending on APIs. Plaintext and unwrapped DEKs briefly live in workload memory; KMS cannot prevent an authorized workload from misusing plaintext if app authorization is weak.

### 6.2. Why Not Encrypt All Data Directly with Root Keys?

- Root/KEK keys must stay tightly restricted and never touch every app instance.
- Envelopes enable **per-object DEKs** across vast object counts without calling KMS for every byte.
- **DEKs can be rewrapped** upon KEK rotation without decrypting/rewriting every object.
- Separates **per-object data keys** from **wrapping governance keys**.

Still, calling something "envelope encryption" provides no safety if services log DEKs, reuse nonces, or hold `Unwrap` permissions across out-of-scope objects.

### 6.3. KMS/HSM Protects Keys, Not Application Permissions

A KMS/HSM protects key material and executes operations per identity/policy, yet:

- Applications still **read plaintext after decryption**.
- Compromised IAM credentials can invoke `Decrypt` out of necessity.
- Bad alias/key policies can enable cross-tenant or cross-environment access.
- Process caches of DEKs or plaintext can leak.
- Backups and exports create copies outside KMS governance.

Key separation requires **object-level data authorization and operational controls**.

## 7. Key Usage Boundaries by Purpose

### 7.1. Purpose Is Not Just a Client-Supplied Label

If a client sends header `purpose=P-SUPPORT`, the server must not trust that string alone to decrypt contacts. Bind:

- Verified user/workload identity.
- Roles/scopes and active delegations or cases.
- Authorized data/tenants/objects and field subsets.
- Purposes from trusted policies/workflows.
- Required key operation (`Encrypt/Decrypt/Unwrap/Sign`).
- Timestamps, asset states, retention/holds, and export caps.

### 7.2. Purpose Separation Examples

| Workload | Permitted Usage | Should Not Be Default |
|---|---|---|
| **Checkout** | Encrypt contacts on order save, write within scope | Bulk decrypt all past orders |
| **Shipping** | Decrypt contacts for assigned shipments | Payment cards/credentials, marketing datasets |
| **Payment** | Separate keys for needed transaction data | Decrypting unrelated customer addresses |
| **BI Aggregator** | Process minimal raw inside an authorized zone and emit aggregates, or consume aggregates only | Decrypting contacts and full mapping vaults |
| **Support** | Decrypt fields per authorized case | Bulk exporting all tenants |
| **Mapping Vault** | Manage token↔identity and dedicated keys | Letting every analyst read mappings |
| **Log/Tracing** | Write minimal metadata/error codes | Decrypting payloads to log raw data |
| **Carrier A** | Receive data strictly for assigned orders | Long-lived keys decrypting all tenants/partners |

**Never solve "BI needs metrics" by handing Shipping's decrypt key to BI.** Replace the flow with source aggregates/projections whenever possible.

### 7.3. One Key May Protect Many Records Yet Callers Need Object Auth

Permission to call a contact-category KEK does not grant access to **every customer in that category**. Enforce object-level checks in backends: order belongs to tenant, shipment assigned to recipient, field allowed for purpose.

Otherwise, per-category KMS policies cut cross-category blast radius while failing to stop leaks **across records in the same category**.

## 8. Separating Keys by Tenant and Environment

### 8.1. Production vs. Staging/Test

**Never copy production keys or production decrypt permissions into staging/test just for integration testing.** Test environments involve different developers, CI jobs, logging, and snapshot lifecycles.

Design approach:

- Isolate KMS/key policies, workload identities, and data sources **by environment**.
- Tests use **synthetic fixtures** and test-only keys.
- CI holds zero production `Decrypt` permissions.
- Any transformed production copy used exceptionally in test requires re-identification risk evaluation, permissions, TTLs, and exception approvals.
- Restores/migrations tested in isolated zones with audited grants.

A key alias named `test-key` pointing to production material or sharing grants **is not real separation**.

### 8.2. Multi-Tenant

Options:

- **Dedicated KEK per tenant**, distinct DEKs per object/record.
- **KEKs per tenant group** paired with encryption contexts and strict IAM/ABAC if threat models permit.
- **Full key/account/region isolation** for tenants with strict isolation requirements.

Never assume one strategy is universally safest. Weigh **tenant counts, KMS key/quota limits, blast radius, multi-tenant backend privileges, backups/restores, and revocation needs**.

### 8.3. Cross-Tenant Decryption Requires Negative Tests

A valid multi-tenant service receiving client-supplied `tenant_id=B` must fail to decrypt B's record when the caller belongs to A.

**Tenant IDs in AAD catch ciphertext moved across contexts**, yet do not replace authorization. When one workload accesses keys and ciphertexts for B, servers must enforce tenant/record/purpose checks before decryption.

### 8.4. Regions and Disaster Recovery

Backup-region keys or KMS replicas establish new boundaries. Verify:

- Does key replication move identical key material across regions?
- Who can activate and use DR keys?
- Can ciphertexts restore without matching keys?
- When revoking/rotating at source, do DR sites update policies/versions?
- Do DR copies obey matching retention/deletion states?

Do not assume "encrypted backup" suffices if DR restore/decrypt permissions are overly broad.

## 9. Separating Key Usage: Encryption, MAC, Signing, and Wrapping

### 9.1. Never Use One Key Across Different Algorithms

Even when both require "256-bit secrets," AES-GCM keys must never double as HMAC keys, signing keys, or deterministic pseudonym salts. Each cryptographic use requires independent key material or properly domain-separated KDF subkeys.

Example KDF domain labels:

```text
context="app:v1/prod/tenant-a/contact/aead"
context="app:v1/prod/tenant-a/identity-pseudonym/hmac"
context="app:v1/prod/tenant-a/event-integrity/hmac"
```

These are **illustrative domain labels**, not secrets and not security guarantees alone. Proper derivation requires a vetted KDF (like HKDF over high-entropy secret inputs), canonicalized salts/info, versioning, and root key protection. Never compute `SHA256(tenantId + password)` as an AES key.

### 9.2. MACs and Digital Signatures Have Different Trust Models

HMAC uses the **same secret** to create and verify MACs: anyone holding the secret can forge valid MACs. Digital signatures sign with private keys and verify with public keys, fitting when many parties verify **without holding signing rights**.

Never distribute private signing keys to consumers "so they can verify"; distribute public verification keys via trusted mechanisms.

### 9.3. A KEK Is Not an HMAC Key

KMS keys wrapping DEKs carry dedicated policies and purposes. Never repurpose wrapping outputs as pseudonym IDs or request MACs.

### 9.4. Data Key Rotation and TLS Key Rotation Are Independent

TLS session keys follow protocols and lifecycles distinct from stored DEKs. Rotating TLS certificates never re-encrypts data at rest; rotating DEKs never hides data already leaked in HTTP logs.

## 10. AEAD, Nonces, and AAD Under Separated Keys

### 10.1. Use Authenticated Encryption

For application data, standard AEAD like **AES-GCM** (properly used) delivers **encryption and integrity checks**. Unauthenticated encryption leaves ciphertexts open to undetected modification.

Common AES-GCM parameters:

- Platform-supported AES key sizes, e.g., **256 bits** when required by policy.
- Algorithm-compliant nonces/IVs; **12 bytes (96 bits)** is standard for GCM.
- **128-bit** authentication tags via Java `GCMParameterSpec(128, iv)`.
- **Nonces must never repeat under the same key.** With random nonces, assess collision probabilities against per-key encryption counts and enforce caps/rotation.
- Never reuse the same **(key, nonce)** pair across two distinct plaintexts.
- Reconstruct **exact AAD byte sequences** on decryption.

Parameters are illustrative for specific APIs; follow official algorithm specs and approved security policies.

### 10.2. Fresh DEKs Curb Nonce Reuse Risk

A random DEK per **object/operation** simplifies nonce bounding compared to one static key encrypting millions of objects. Still generate IVs properly, never reuse IVs when re-encrypting under the same DEK, and respect algorithm limits.

**Never use timestamps, volatile counters, user IDs, or plaintext hashes as nonces** without proven uniqueness across the key scope. Avoid custom crypto.

### 10.3. AAD Binds Metadata Without Secrecy

Example AAD:

```text
format_version=2
environment=production
tenant_ref=tenant-a
asset_ref=orders.shipping_details
purpose_ref=P-DELIVERY
object_ref=SHIP-TEST-007
field_ref=recipient_phone
```

Decryption with mismatched AAD fails AEAD tag checks when metadata is consistently bound. However, AAD can appear in cleartext metadata; omit secrets and unneeded personal data.

**Never trust caller-supplied AAD** without verifying against authenticated identities, objects, and policies.

### 10.4. AAD Does Not Restrict Authorization

If a service holds keys, ciphertexts, and metadata, it can decrypt even for unauthorized external callers; AAD checks cryptographic binding only. Enforce backend authorization prior to unwrapping/decrypting.

### 10.5. Canonicalization and Version Compatibility

Systems may serialize AAD differently: field order, Unicode forms, delimiters, casing, timezones. Since AEAD hashes **exact byte sequences**, a single differing byte breaks decryption.

Use **versioned canonical encodings** (e.g., deterministic UTF-8 structures), record contract/version clearly, and test backward compatibility. Never concatenate unseparated fields where `"a"+"bc"` collides with `"ab"+"c"`.

## 11. Java AES-GCM: Field Encryption with Ephemeral DEKs

This snippet illustrates **data encryption** with AES-GCM and a **fresh random DEK per call**. It **omits** KMS wrapping and access control, which live in outer service layers.

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class AesGcmFieldCrypto {
    private static final int KEY_LENGTH_BYTES = 32;  // AES-256
    private static final int IV_LENGTH_BYTES = 12;   // 96-bit nonce
    private static final int TAG_LENGTH_BITS = 128;
    private final SecureRandom secureRandom = new SecureRandom();

    public record EncodedCiphertext(byte[] iv, byte[] ciphertextWithTag) {}

    // Obtain DEK from KMS generate-data-key API or an approved CSPRNG.
    public byte[] newDataKey() {
        byte[] key = new byte[KEY_LENGTH_BYTES];
        secureRandom.nextBytes(key);
        return key;
    }

    public EncodedCiphertext encrypt(
            byte[] plaintext, byte[] dek, byte[] canonicalAad) throws Exception {
        requireKey(dek);
        byte[] iv = new byte[IV_LENGTH_BYTES];
        secureRandom.nextBytes(iv);
        SecretKey key = new SecretKeySpec(dek, "AES");
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_LENGTH_BITS, iv));
        cipher.updateAAD(canonicalAad);
        return new EncodedCiphertext(iv, cipher.doFinal(plaintext));
    }

    public byte[] decrypt(
            EncodedCiphertext blob, byte[] dek, byte[] canonicalAad)
            throws Exception {
        requireKey(dek);
        if (blob.iv().length != IV_LENGTH_BYTES) {
            throw new IllegalArgumentException("Invalid IV size");
        }
        SecretKey key = new SecretKeySpec(dek, "AES");
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_LENGTH_BITS, blob.iv()));
        cipher.updateAAD(canonicalAad);
        // Authentication tag failure must fail closed: never return plaintext.
        return cipher.doFinal(blob.ciphertextWithTag());
    }

    private static void requireKey(byte[] key) {
        if (key == null || key.length != KEY_LENGTH_BYTES) {
            throw new IllegalArgumentException("Invalid DEK length");
        }
    }

    // Callers must clear DEK buffers when no longer needed
    // and avoid copying/serializing/decoding into Strings.
    public static void clearKey(byte[] dek) {
        if (dek != null) Arrays.fill(dek, (byte) 0);
    }
}
```

### 11.1. Security Limitations of the Example

- `newDataKey` generates random bytes in-app. Real deployments should consider **KMS GenerateDataKey**, KMS/HSM wrapping, and proper export restrictions; never store plaintext DEKs in DBs/logs.
- The snippet **does not guard against nonce reuse across retries if callers reuse DEKs**. Enforce one-DEK-per-object/operation or deterministic per-key uniqueness counters.
- `canonicalAad` must be built **from backend-verified context**, never raw client JSON.
- Never catch `AEADBadTagException` and return stale ciphertext or fallback plaintext.
- Zeroing `byte[]` limits memory exposure best-effort; JVMs may keep copies in other objects/buffers. Avoid converting DEKs to `String` and protect heap dumps/logs.
- Never transmit **raw key bytes** via APIs or configs; use proper KMS access.
- Do not treat this snippet as a full crypto library: format/version storage, authorization, key lifecycles, exception mapping, security reviews, and integration tests are required.

### 11.2. Safer AAD Construction Than Naive Concatenation

Use a **stable schema** encoding version, tenant, asset, and object scope via length-prefixing or vetted canonical serialization. Example:

```text
AAD(v2):
  length-prefixed("env", "prod")
  length-prefixed("tenant", verifiedTenantRef)
  length-prefixed("asset", "orders.shipping_details")
  length-prefixed("purpose", approvedPurposeRef)
  length-prefixed("object", verifiedShipmentRef)
  length-prefixed("field", "recipient_phone")
```

This is encoding pseudocode, not literal strings fed to a cipher. On reads, reconstruct the **exact byte array** used during encryption.

## 12. Integrating Spring Boot with KMS and Authorization

### 12.1. Responsibility Boundaries

- **Controller/API:** receives requests, authenticates callers, validates inputs; never leaks raw entities.
- **Authorization service:** verifies object/tenant/field/purpose; never derives rights from unverified client metadata.
- **Policy/key resolver:** resolves key scopes and IDs/versions from trusted registries/KMS policies.
- **KMS adapter:** generates/wraps/unwraps DEKs with approved identities and contexts.
- **Crypto service:** AEAD encrypt/decrypt without logging keys/plaintext.
- **Repository:** persists ciphertexts, wrapped DEKs, and necessary metadata.
- **Audit:** records identity, purpose, asset, key operation/ref, and outcome **without secrets**.
- **Lifecycle service:** executes rewrap/rotation/revocation/deletion per approved scope and policy.

### 12.2. Encryption Flow Pseudocode

```text
encryptField(authenticatedWorkload, tenantRef, objectRef, field, plaintext):
    require authorized write for tenant/object/field/purpose
    scope = trustedPolicy.resolveKeyScope(environment, tenant, dataCategory, purpose)
    aad = canonicalEncode(version, scope, objectRef, field)
    (plaintextDEK, wrappedDEK, kekRef) = kms.generateDataKey(scope)
    try:
        (iv, ciphertextAndTag) = aeadEncrypt(plaintextDEK, aad, plaintext)
        store encryptedBlob(formatVersion, kekRef, wrappedDEK, iv, ciphertextAndTag,
                            scopedMetadata)
        auditMetadata(operation="ENCRYPT", keyRef=kekRef, outcome="SUCCESS")
    finally:
        clear every reachable plaintextDEK buffer when possible
        minimize plaintext lifetime and copies
```

### 12.3. Decryption Flow Pseudocode

```text
decryptField(authenticatedWorkload, tenantRef, objectRef, field, purpose):
    require object/tenant/field/purpose authorization
    blob = repo.readEncryptedBlob(tenantRef, objectRef, field)
    require blob.keyScope / formatVersion match trusted policy
    aad = canonicalEncodeFromTrustedContext(blob.formatVersion, scope, objectRef, field)
    dek = kms.unwrap(blob.wrappedDEK, blob.kekRef, requiredEncryptionContext)
    try:
        value = aeadDecryptAndVerify(dek, blob.iv, aad, blob.ciphertextAndTag)
        return only approved field value to authorized consumer
    finally:
        clear reachable DEK buffers, avoid plaintext logs/caches
        auditMetadata(operation="DECRYPT", purpose, asset, outcome, keyRef)
```

This is **pseudocode**. Actual KMS APIs vary in method names, supported algorithms/encryption-context rules, and DEK handling. Check exact platform contracts before hardcoding vendor parameters.

### 12.4. KMS Context Is Trustworthy Only When KMS Enforces Constraints

Some KMSs accept `encryption context` as AAD or policy conditions. If an app attaches `purpose=P-DELIVERY` yet IAM allows decrypting any context, purpose isolation is not enforced by KMS.

**Key policies, caller identities, policy contexts, and app object authorization** must align. Avoid exposing identifying encryption-context values where opaque references work.

## 13. Ciphertext Storage Formats and Minimal Metadata

### 13.1. Illustrative Encrypted Object

```json
{
  "format_version": 2,
  "algorithm": "AES-256-GCM",
  "kek_ref": "kms://prod/contact/tenant-a/key-v3",
  "wrapped_dek": "BASE64_PLACEHOLDER_NOT_REAL_KEY",
  "iv": "BASE64_12_BYTE_PLACEHOLDER",
  "ciphertext_with_tag": "BASE64_PLACEHOLDER",
  "aad_schema_version": 2,
  "asset_ref": "orders.shipping_details",
  "object_ref": "SHIP-TEST-007",
  "field_ref": "recipient_phone",
  "policy_version": 3
}
```

This is a **mock structure**, undecryptable; placeholders are not valid base64. Illustrative key URLs may reveal internal structure, so restrict metadata read access.

### 13.2. Information Requiring Protection

- `wrapped_dek` is not a plaintext DEK, yet still needs protection since paired with KMS privileges it enables decryption.
- `kek_ref`, versions, and metadata can reveal tenants, data categories, workflows, or customer relationships.
- `object_ref` may identify indirectly.
- IVs and ciphertexts aren't secret like DEKs, yet **still require governance** for metadata inference and recovery risks.
- AAD schemas/versions require consistency and integrity checks; AAD bytes are tag-authenticated when decrypted properly.

### 13.3. Never Store Plaintext Keys Next to Ciphertext

Never keep `data_key` or `master_password` in the same record, `application.properties`, backups, or logs for "easy recovery." A key "encrypted" with a key hardcoded in source code creates no meaningful governance boundary.

### 13.4. Metadata Needs Versioning

Because algorithms, key scopes, AAD canonicalization, and policies evolve, store enough metadata to decrypt **historical data still permitted for retention**. Never point a single `latest` alias blindly without recording which version encrypted each object.

### 13.5. Store Only Operational Metadata, Not Behavioral Profiles

If audits/registries log every `object_ref`, key ID, decrypt timestamp, and accessor, they form a highly linkable behavioral profile. **Encryption metadata itself needs classification, access control, and retention.**

## 14. IAM, Key Policies, and Separation of Duties

### 14.1. Key Separation Requires Permission Separation

An architecture with five KEKs where every workload holds `Decrypt` across all five still has a **huge blast radius**. Pair key separation with **policies scoped by verified identity and exact operation**.

Critical operations to separate:

- **Create/GenerateDataKey:** creates DEKs or ciphertexts within approved scope.
- **Encrypt/Wrap:** encrypts data or wraps DEKs.
- **Decrypt/Unwrap:** decrypts or recovers DEKs; typically the highest-risk operation.
- **Rewrap/ReEncrypt:** shifts key wrapping or key domains within workflows.
- **Rotate/Enable/Disable/ScheduleDeletion:** administers key lifecycles.
- **Change key policy/grants:** modifies who can use keys.
- **Read key metadata/audit:** inspects states and history without default decryption capability.
- **Export key material:** where supported, strictly restrict; prefer non-exportable keys.

Not every KMS shares these exact operation names. Preserve the **separation between ciphertext-creation rights, decryption rights, and key-administration rights**.

### 14.2. Sample Role Matrix

| Role/Workload | Encrypt/Wrap | Decrypt/Unwrap | Key/Grant Admin | View Keys/Audits |
|---|---|---|---|---|
| Checkout Writer | Approved contact key domain only | Not by default | No | Flow-own metadata |
| Shipping Worker | If workflow needs | Contact per tenant/assignment/purpose | No | Scoped relevant audits |
| Payment Worker | Separate transaction key domain | Scoped transactions only | No | Dedicated metadata |
| BI Aggregator | Only if needed inside authorized zone | No contact/raw payment by default | No | Operational stats |
| Mapping Vault | Token-domain crypto per policy | Authorized mappings only | Cannot directly edit grants | Authorized re-ID audits |
| KMS Admin | Not needed by default | Not needed by default | Per approval workflow | Key metadata |
| Security/Privacy Reviewer | No | No | Reviews; cannot self-grant | Case-scoped metadata evidence |
| SRE/DR Operator | Bounded ops permissions | Approved recovery only | Separate grant actions | Health/ops metadata |
| Test/CI | Test keys only | Cannot decrypt production | None in production | Test metadata |

**Effective permissions equal the union of all policies/grants/roles**, including role inheritance, emergency roles, cross-account grants, assumable roles, and break-glass—never trust a single IAM policy file alone.

### 14.3. Prevent Administrators from Self-Granting Data Decryption

A KMS admin able to rewrite key policies and decrypt every tenant poses major risk. Depending on threat model, enforce **separation of duties**: key lifecycle admins, grant approvers, key users, and audit reviewers belong to separate roles.

Sensitive actions like **cross-account decrypt grants, key exports, key disable/destroy, and trust policy edits** warrant approvals, evidence logging, expirations, and risk-proportionate alerts.

### 14.4. Temporary Grants Must Expire

Support agents opening one case should never keep indefinite decrypt access across the entire key domain. Grant **scoped, time-bound access** where supported, enforced at the app/authorization layer.

Revoke grants, roles, service accounts, cached credentials, export rights, and generated copies once workflows finish per policy.

### 14.5. Auditing Key Operations Without Exposing Plaintext

An audit event can record:

```json
{
  "event_name": "sensitive_key_operation",
  "actor_ref": "svc-shipping",
  "operation": "DECRYPT",
  "key_ref": "contact-prod-tenant-a-v3",
  "purpose_ref": "P-DELIVERY",
  "asset_ref": "orders.shipping_details",
  "object_scope_ref": "SHIP-TEST-007",
  "authorization_decision": "PERMIT",
  "operation_outcome": "SUCCESS",
  "request_ref": "REQ-TEST-081",
  "occurred_at": "2026-11-30T08:40:00Z"
}
```

This audit **contains no DEKs, KEKs, full plaintext, raw ciphertext dumps, or secret contexts**. `object_scope_ref` remains linkable, so protect the audit log itself. Do not rely solely on KMS audits: an app caching plaintext can serve reads without **generating new KMS decrypt events**.

## 15. Key Rotation, Rewrapping, and Re-Encryption

**Rotation** replaces keys or key versions procedurally to limit active encryption lifetimes, satisfy policies, contain risks, or respond to suspected leaks.

Distinguish three operations:

| Operation | What Changes? | Re-Encrypt Original Data? | Notes |
|---|---|---|---|
| **Switch alias/key version for new writes** | Active key selection config | Not necessarily | Legacy data keeps its own key version |
| **Rewrap DEK** | Wrapped DEK moved from old KEK to new KEK | Usually **no** full payload decrypt/re-encrypt | Updates DEK wrapping; does not fix an exposed DEK |
| **Re-encrypt with new DEK** | Ciphertext, nonce/tag, and wrapped DEK | **Yes** | Reads plaintext inside secure boundary; migration/audit |
| **Revoke/disable key** | Ability to invoke crypto operations | Leaves ciphertext unchanged | Can break valid data readability |
| **Destroy key material** | Ability to recover DEK/KEK (within exact scope) | Does not overwrite data bytes | Crypto-erasure is conditional and bounded |

### 15.1. When Does Rewrapping Suffice?

If an **old KEK rotates on an operational schedule** with zero signs of DEK/plaintext compromise, KMS rewrapping cuts payload read/write costs.

However, if the **old KEK actually leaked** and attackers hold old wrapped DEKs, server-side rewrapping **cannot invalidate wrapped DEKs the attacker already copied**. Incident assessments must examine what attackers captured, KMS policies, backups, and real exposure.

### 15.2. When Is Re-Encryption Required?

If **DEKs or plaintext risk exposure**, generating new DEKs and re-encrypting retained data is part of remediation. Still, re-encryption **cannot revoke plaintext or ciphertext+DEKs attackers already copied**; handle incident obligations, downstream systems, and stakeholders separately.

### 15.3. Key Version Migration Workflow

1. **Inventory:** locate assets, key IDs, wrapped DEKs, environments, tenants, purposes, backups, exports, and owners.
2. **Threat/risk assessment:** routine rotation or suspected compromise? Which key material may be exposed?
3. **Select strategy:** switch new writes, rewrap, re-encrypt, or isolate/revoke per scope.
4. **Approvals:** check service roles, retention, holds, availability, and authorities.
5. **Provision new KMS keys:** scoped policies/grants; run cross-tenant and cross-purpose negative tests.
6. **Define formats/versions:** record key refs, algorithms, AAD encodings, and migration markers.
7. **Dry-run/synthetic tests:** validate integrity, latency, retries, rollbacks, and unauthorized-key errors.
8. **Batched rollout:** bound concurrency, rates, KMS quotas, and monitoring.
9. **Controlled dual-read during transition:** decrypt legacy data with matching valid keys; direct **all new writes** to the new key version per policy.
10. **Verify coverage:** object counts, error rates, backups, consumers, exports, and skipped items.
11. **Retire legacy rights per approved decision:** never disable/destroy while data still requires recovery or holds apply.
12. **Document residual risks:** old ciphertexts, external copies, and unverified areas.

### 15.4. Do Not Roll Back Encryption Like Simple Config

Records re-encrypted under new keys become unreadable to old services knowing only legacy keys. Coordinate key lifecycles and schema rollouts across **DBs, consumers, backups, and DR**, using idempotency and partial-state tracking.

Never assume a `latest` alias decrypts all historical ciphertexts. Never delete legacy keys before authorized coverage verification.

### 15.5. Event Ordering and Concurrency

A worker retrying a v2 migration after data updated to v3 can **overwrite fresh ciphertext**. Use optimistic locking/compare-and-set or store-level versioning transactions, handling duplicate jobs idempotently.

`KMS unavailable` errors must never trigger fallback to "write plaintext temporarily." Define risk-matched queuing/isolation and incident handling.

## 16. Revoking, Disabling, Destroying, and Crypto-Erasure Limits

### 16.1. Revoking Permissions Differs from Destroying Keys

- **Revoke access:** removes grants/policies so identities can no longer call keys; keeps keys and ciphertexts intact.
- **Disable key:** blocks KMS operations within scope; can block reads of valid retained data.
- **Rotate:** switches keys for new writes or migrations; legacy ciphertexts still need old keys until re-encrypted/rewrapped.
- **Destroy key:** eliminates key material per platform semantics; can render matching ciphertexts undecryptable **provided no alternate keys or plaintext copies exist**.

Deleting a `key_ref` from a database **is not proof key material was destroyed**.

### 16.2. Conditional Crypto-Erasure

**Cryptographic erasure** makes data undecryptable by destroying **the sole required keys**, provided you can prove:

- Data persists strictly as properly protected ciphertext.
- Zero **plaintext DEKs**, key backups, cached decrypted copies, or recovery material remain capable of decrypting.
- Destroyed keys **scope strictly** to the data targeted for disposal.
- Zero plaintext exists in logs, exports, vendors, queues, caches, test snapshots, or elsewhere.
- Replicas, disaster recovery, and key escrow align with policy.

If a shared KEK protects millions of objects, **destroying it to erase one record** destroys access to unrelated valid records. Upfront key granularity matters far more than claiming "delete the key and you're done."

### 16.3. Key Destruction May Not Address Shared Data

A carrier received plaintext names and addresses to deliver parcels. Destroying source DEKs **does not delete CSVs, emails, caches, or backups held by the carrier**. Manage recipients, contracts, permitted uses, retention, and disposal per applicable terms.

### 16.4. Key Retention Has No Single Fixed Day Count

Key material must persist long enough to decrypt data **still under valid retention and recovery**, yet stay protected and be retired once policy purposes end. Never apply uniform key-deletion timers ignoring data lifecycles, backups, obligations, and recoverability.

### 16.5. Deleting Records While Keeping Audit Metadata

Deletion workflows may keep **job references, de-linked asset refs, policy versions, actions, outcomes, and targets** to prove execution. Never store full plaintext or DEKs in audit trails, which defeats minimization.

## 17. Key Separation and Data Retention

### 17.1. Binding Key Scope to Data Lifecycle

Mapping example:

| Asset | Purpose | Sample Key Domain | Retention/Deletion Concerns |
|---|---|---|---|
| Shipping contact | Parcel delivery | `prod/contact/tenant-a` | Delivery workflow, copies, partners |
| Payment transaction | Payment/reconciliation | `prod/payment/tenant-a` | Contextual schedules/obligations |
| BI raw events | Scoped analytics | `prod/analytics-raw` | Convert to aggregates; purge raw once unneeded |
| BI aggregates | Ops metrics | Needs no raw key by default | Assess residual identifiability |
| Mapping vault | Authorized re-identification | `prod/identity-vault` | Independent key and mapping lifecycles |
| Debug/observability | Troubleshooting | Protected log domain if sensitive | Prioritize zero raw payload logging |
| Partner exports | Defined sharing purpose | Per-export/recipient key scope if needed | Expiry and downloaded/partner copies |
| Backup/DR | Recovery | Backup encryption + key recovery policy | Restores and deletion reconciliation |
| Synthetic tests | Testing | `test/synthetic` | Zero production keys |

This is an **illustrative config**, not a mandatory literal key list. Separate **data retention duration policies** from **key active duration policies**, yet link them to prevent premature key loss or unnecessary key hoarding.

### 17.2. Single Datasets Serving Multiple Purposes

An order may retain **reconciliation transaction IDs** after **operational delivery contacts** expire. If one record uses a **single DEK** barring selective deletion, removing contacts while keeping transactions may require **splitting fields/records/re-encrypting** by design.

Never cite "one field still has a retention obligation" to let every role keep decrypting the entire record.

### 17.3. Key Separation Supports Selective Deletion Without Replacing It

Per-object/field DEKs isolate lifecycles, yet still require checking metadata, ciphertexts, copies, cached plaintext, mappings, and backups. DEK deletion requires a **valid workflow**, never automatically equaling full data erasure.

### 17.4. Legal Holds

Valid, authorized holds pause deletion for specific records. Holds do not automatically grant every service decrypt rights on held data.

Govern **hold scopes, roles, review dates, key availability, and release workflows** so keys aren't destroyed while held—nor retained forever under vague holds.

## 18. Logs, Caches, Queues, and Copies Outside Key Boundaries

### 18.1. Application Logs and APMs

If an app decrypts a phone number for shipping and logs:

```java
log.info("sending shipment: {}", fullShippingRequest);
```

the log collector now holds plaintext regardless of DB KMS protection. Enforce:

- Zero logging of full DTOs/requests/responses.
- Structured logs with `event_code`, `asset_ref`, controlled `request_ref`, and `outcome`.
- Never log raw KMS responses, wrapped DEK dumps, credentials, or secrets.
- Audit middleware, SQL parameter logging, tracing baggage, exceptions, and crash dumps.
- Dedicated retention/roles for logs, indexes, archives, and vendor APMs.

### 18.2. Plaintext Caches

Plaintext caches bypass per-read KMS checks: services read cached data without hitting KMS decrypt or audits.

When caches are genuinely required:

- Scope by tenant/object/field/purpose and permissions.
- Set short matching TTLs; omit PII/secrets from cache keys.
- Invalidate when permissions, retention, deletions, or identity mappings change.
- Audit data reads at app boundaries, not just KMS calls.
- Protect cache/heap dumps/replicas; never sync plaintext caches to test.

### 18.3. Queues, Retries, and DLQs

Events carrying raw contacts sit in retry buffers, DLQs, worker logs, and consumer stores. Where architecture permits, emit only **references and event metadata**, letting authorized consumers fetch needed fields at execution time.

When payloads must travel, encrypt under matching **recipient/purpose key domains**, restricting consumer access, classification, and message retention. Never emit plaintext DEKs in events.

### 18.4. Object Storage, Exports, and Temporary Files

Encrypted storage objects become plaintext when servers write temp CSVs or users download files. Control:

- Recipients and purposes.
- Field/row scopes, download link lifetimes, and copy counts.
- Temp files, object keys, download logs, email attachments.
- Storage lifecycles, versioning, snapshots, archives, and grants.
- Whether recipients re-encrypt under own keys and how they govern retention.

Never use **storage encryption at rest** to justify granting `GetObject` to every role.

## 19. Backups, DR, and Key Recovery

### 19.1. Hard Problems

Backups may hold:

- Application ciphertexts.
- Wrapped DEKs and key references.
- DB metadata like AAD schemas/versions.
- Stray plaintext in logs or temp files if poorly designed.
- Policy/hold/deletion states as of the snapshot.

Recoverability depends not only on backup files existing, but on **retaining the keys/permissions/metadata needed to decrypt accurately**.

### 19.2. Sample Restore Workflow

```mermaid
flowchart TD
    A[Authorized snapshot selection] --> B[Restore in isolated zone]
    B --> C[Verify integrity + key refs + algorithm/AAD versions]
    C --> D[Check access rights and KMS grants]
    D --> E[Reapply retention/deletion/correction states]
    E --> F[Check tenants, recipients, indexes, caches, replays]
    F --> G{Data + policy validation pass?}
    G -->|No| H[Keep isolated / remediate]
    G -->|Yes| I[Grant serving rights strictly in scope]
    I --> J[Audit restore and review]
```

DR need not copy raw master keys out of production. Pick approved multi-region KMS, escrow, or recovery mechanisms matching availability requirements, restricting principals allowed to invoke recovery keys.

### 19.3. Failure Modes

| Failure | Consequence | Prevention/Verification |
|---|---|---|
| Backups exist yet keys destroyed early | Cannot recover valid retained data | Link key lifecycles to retention |
| Keys exist yet AAD/schema version lost | Undecryptable or mis-bound context | Versioned metadata and restore tests |
| DR role holds `Decrypt` across all tenants | Recovery zone becomes massive leak point | IAM scoping, grant reviews, negative tests |
| Old snapshot restores revoked rights | Unauthorized post-restore access | Reapply current policy/identity states |
| Old snapshot resurrects deleted data | Violates retention/deletion | Restore reconciliation |
| Backup holds old plaintext logs | Key separation bypassed by copies | Minimization and legacy raw cleanup |
| KEK rotated yet old wrapped DEKs missed | Partial migration | Coverage inventories, controlled dual-read |

### 19.4. Never Promise Absolute Crypto-Erasure from Backups

Disabling a key or deleting DB ciphertext does not prove all plaintext and key copies vanished from backups, DR, vendors, or tests. Verify assurances against **live architecture** and report limitations honestly.

## 20. Partner Sharing and Per-Recipient Encryption

### 20.1. Never Share Production Keys with Vendors to Read Data

Handing Carrier A a key capable of decrypting the **entire contact database** to process assigned files is flawed.

Instead:

- Deliver **minimal payloads** via authenticated APIs over protected transit.
- Encrypt **each export file** with its own DEK wrapped exclusively for the contracted recipient.
- Use platform- and partner-fitting key exchange/distribution with clear identities and key ownership.
- Minimize field/row scopes and apply dedicated audits/retention to transfers.
- Prevent recipients from decrypting files meant for other recipients when isolation is needed.

**Not every integration needs app-layer encryption** if TLS, storage encryption, and recipient safeguards satisfy the threat model; every choice must still assess plaintext copies at recipients.

### 20.2. Recipient Key Rotation and Offboarding

Revoking a recipient's public key or halting new exports **does not delete plaintext already decrypted by them**. Enforce contractual permitted-use, onward-sharing bans, expirations, deletion/correction workflows, and verification where feasible.

### 20.3. Double Encryption Does Not Automatically Improve Privacy

Double-encrypting data while handing both keys to the same workload or exporting full profiles out of purpose adds little real protection. Prioritize **omitting sharing, trimming fields, rows, recipients, and durations** before adding cryptographic layers.

### 20.4. Separating Sender and Recipient Accountability

Senders govern data minimization, recipient verification, and transfer controls; recipients govern storage and permitted use under their roles/agreements. **Sender transfer-success logs** never prove recipients erased copies.

## 21. Key Separation in Pseudonymization and Analytics

### 21.1. Separate Keys to Prevent Out-of-Purpose Linkage

Using one HMAC key for `customer_id` across **shipping, analytics, marketing, and vendor exports** creates stable tokens linking behavior across purposes even without names/emails.

Remediation options:

- Properly designed subkeys or HMAC keys **per purpose/tenant/recipient/time window**.
- Role- and retention-isolated mapping vaults.
- Withhold mapping keys from analysts needing aggregates only.
- Bound join/row scopes and check rare attributes.
- Deletion/correction workflows for tokens and linked datasets.

**Pseudonymized data remains potentially personal or linkable** depending on context and auxiliary sources. Key separation mitigates risks without automatically achieving anonymity.

### 21.2. Caution with Deterministic Encryption

Deterministic encryption for equality matching yields identical ciphertexts/tokens for identical plaintexts, leaking **repetition/frequency patterns** or enabling unintended joins.

Never abuse AES-GCM with a fixed nonce for deterministic output; GCM nonce reuse is **catastrophic**. If search or equality matching is needed, pick a vetted specialized scheme reviewing leak patterns, key separation, and minimization.

### 21.3. Analytics Works Better with Aggregates When Possible

For "weekly on-time delivery rate," **BI needs no key to decrypt individual customer phones**. Aggregate inside an authorized source boundary and transmit only carrier codes, periods, and counts.

Never build an encrypted raw store granting every analyst decrypt rights just to compute aggregates.

## 22. Threat Modeling Key Separation

### 22.1. Threats to Verify

| ID | Scenario | Vulnerability | Control Direction |
|---|---|---|---|
| `K-01` | Test service reads prod ciphertext | Cross-env shared keys/grants | Separate KMS hierarchies and workload IAM |
| `K-02` | Tenant A decrypts Tenant B data | Shared role + missing object auth | Tenant scoping, KMS policies, negative tests |
| `K-03` | Shipping decrypts payment data | One global key or all-keys grant | Key domains per purpose/category |
| `K-04` | DEK leaked in logs/heap dumps | Debugging raw keys/plaintext | Never log secrets, shorten lifetimes, ops hardening |
| `K-05` | Nonce reused under same GCM key | Retry/counter/IV bugs | Fresh DEKs / uniqueness designs |
| `K-06` | Metadata/AAD context swapped | Missing tenant/asset/field binding | Authenticated context and server authorization |
| `K-07` | Over-broad KMS grants or spoofed roles | Identity/permission drift | Least privilege, policy reviews, monitoring |
| `K-08` | Old key disabled pre-rewrap | Incomplete key inventory | Migration checks, rollback plans before destructive steps |
| `K-09` | Mapping key shared across analytics and vendors | Stable global pseudonyms | Scoped keys, mapping controls |
| `K-10` | Crypto-erasure targets shared key | Wrong granularity | Per-object key planning, impact analysis |
| `K-11` | Vendor keeps plaintext post-offboarding | Source keys don't touch external copies | Sharing lifecycles, contracts, confirmations |
| `K-12` | DR restores ciphertext missing keys/AAD | Untested key recovery | Restore drills and versioned metadata |
| `K-13` | Admin can self-grant decrypt rights | Missing separation of duties | Dual control/reviews, key policy change audits |
| `K-14` | App fails open to plaintext on KMS error | Unsafe fallback | Policy-approved reject/queue/circuit breakers |
| `K-15` | SQL/BI exports raw out of purpose | At-rest protection only | Field/row/purpose projections and audits |
| `K-16` | Legacy key material in backups/tests | Incomplete copy inventories | Retention, env isolation, key inventories |

### 22.2. Sample Risk Register

```yaml
risk_id: KEYSEP-TEST-012
scope:
  asset: orders.shipping_details
  environment: production
  tenant_scope: per_tenant
  purpose: P-DELIVERY
  data_category: contact_information
scenario:
  actor: compromised_multi_tenant_shipping_workload
  boundary: application_to_kms_and_data_store
  weakness: decrypt_grant_valid_for_all_tenants
  potential_impact:
    - unauthorized_cross_tenant_decryption
    - exposure_of_delivery_contact_information
assessment:
  likelihood: needs_contextual_review
  impact: potentially_high
  assumptions:
    - per_tenant_object_identifiers_are_available
    - trusted_tenant_authorization_runs_server_side
controls:
  - object_level_authorization
  - per_tenant_key_policy_if_appropriate
  - verified_kms_key_scope
  - audit_decrypt_and_bulk_read
  - negative_cross_tenant_tests
evidence:
  test_ref: synthetic-cross-tenant-test
  review_state: not_yet_verified
ownership:
  business_owner: logistics
  technical_owner: security-platform
  security_reviewer: application-security
review_triggers:
  - new_tenant
  - iam_grant_change
  - new_recipient
  - key_rotation
  - backup_restore_change
```

This is educational data, not a finding of an actual vulnerability. **Risk evaluations must inspect key/grant inventories, data flows, and live execution**, not role names alone.

## 23. End-to-End Key Separation Testing

Test not only "ciphertext decrypts," but **that decryption fails on wrong keys/contexts/permissions**, across lifecycles and copies.

### 23.1. Test Matrix

| Test | Scenario | Expected Outcome |
|---|---|---|
| **Round trip** | Encrypt/decrypt matching DEK + AAD | Plaintext matches fixture |
| **Wrong DEK** | Decrypt with another key | AEAD verification fails; zero plaintext |
| **Wrong AAD** | Alter tenant/asset/field in AAD | Tag validation fails |
| **AAD order/version** | Altered serialization order/encoding | Detected; no silent mis-decryption |
| **Tampered ciphertext** | Flip one ciphertext/tag byte | Fails closed; zero fallback |
| **Nonce uniqueness** | Encrypt multiple objects in key scope | No key+nonce reuse per design |
| **Cross-environment** | Staging calls production key | Rejected by KMS/IAM |
| **Cross-tenant** | Tenant A actor requests B | Blocked by object/tenant + KMS policies |
| **Wrong purpose** | BI asks to decrypt shipping contact | Denied despite holding ciphertext |
| **Wrong algorithm use** | Use HMAC key as AES key | Blocked by key registry/design |
| **Key ID spoofing** | Client specifies different key alias | Server ignores arbitrary caller claim |
| **Unauthorized unwrap** | Encrypt-only service calls Unwrap | Denied and audited |
| **KMS policy drift** | New grant broadens key usage | Caught by CI/review/monitoring |
| **Per-object DEK** | Two independent objects | Do not share DEKs when policy requires |
| **Rewrap** | Transition KEK V2→V3 | Payload unchanged; decrypts accurately with new wrap |
| **DEK rotation** | Re-encrypt with new DEK | Fresh IV/tag/metadata; data reads cleanly |
| **Old key retirement** | Objects still rely on V1 key | Not deleted early; coverage finding raised |
| **Compromised DEK scenario** | Simulated DEK exposure | Re-encrypt plan and residual risks clear |
| **KMS outage** | KMS unavailable | No plaintext writes or fail-open |
| **Retry/out-of-order** | V2 migration retried after V3 | Version checks block rollback overwrite |
| **Bad wrapped DEK** | Corrupted wrapped key blob | Fails closed; never defaults to public/null |
| **Log/APM** | Synthetic marker through error path | Zero raw keys/plaintext in logs |
| **Cache** | Decrypt then revoke rights | Cache invalidated or always reauthorized |
| **Exports** | Partner A receives Partner B file | Lacks keys/channels to decrypt out of recipient |
| **Pseudonym scope** | Same subject across two purposes | Distinct tokens when policy separates |
| **Staging/test** | Test fixtures against test KMS | Zero production material |
| **Backup restore** | Restore legacy snapshot | Valid data readable; deletions reconciled |
| **Crypto-erasure** | Delete one object per key granularity | Unrelated retained objects unaffected |
| **Hold/revocation** | Scoped holds; role revocations | Lifecycle obeys decisions; permissions limited |
| **Audit completeness** | Key ops and cached data reads | Evidence covers boundaries without logging secrets |

### 23.2. Verify Across Every Boundary

- **Unit tests:** valid/invalid AAD encrypt/decrypt, tag failures, key lengths, metadata formats.
- **Integration tests:** KMS IAM, key grants, disabled keys, errors/retries, env separation.
- **Authorization tests:** actor/tenant/object/purpose, exports, decrypts, mapping vaults, direct storage paths.
- **Data-flow tests:** event consumers, caches, logs, APMs, file exports, vendors, staging.
- **Lifecycle tests:** rotation/rewrap/re-encryption, legacy keys, retention, holds, deletion/restores.
- **Operational tests:** backup restores, KMS outages/throttling, audit gaps, policy drift.

Use **synthetic data**—never intentionally leak real DEKs/credentials to "prove a test."

### 23.3. A Single Passing Test Is Never Enough

A passing AES-GCM unit test does not prove IAM is right, tenants are isolated, partners purged old copies, or logs stay clean. Evidence must note **environment, versions, key domains, scope, untested gaps, and owners**.

## 24. Operational Metrics and Monitoring

| Metric | What It Measures | Avoid |
|---|---|---|
| `key_scope_coverage` | Sensitive assets holding proper key policies? | Merely counting existing keys |
| `cross_domain_grants` | Workloads accessing multiple domains? | Labeling "safe" based on alias names alone |
| `decrypt_operations_by_purpose` | Do decrypts match workflow volume? | Putting object/subject IDs in metric labels |
| `failed_decrypt_context_checks` | Wrong AAD/tenant/purpose counts? | Logging raw inputs/ciphertexts in metrics |
| `key_version_skew` | Objects still wrapped by old keys? | Auto-destroying old keys with valid data |
| `rotation_backlog` | Unrewrapped/unre-encrypted objects? | Reporting zero backlog while missing assets |
| `kms_access_denials` | Anomalous IAM/grants or callers? | Failing to separate config errors from probing |
| `key_policy_change_events` | Unreviewed grant/key-state edits? | Watching KMS audits while ignoring IAM role trust |
| `raw_secret_log_findings` | Plaintext/DEKs/credentials in logs? | Storing the secret inside the finding |
| `restore_key_mismatch` | Snapshots unreadable due to keys/schemas? | Dropping DR from coverage |
| `crypto_erasure_scope_findings` | Key destruction affecting non-target records? | Claiming all copies erased automatically |
| `vendor_plaintext_copy_findings` | External exports lacking lifecycles? | Equating sender key revocation with vendor deletion |

### 24.1. Detection Must Not Leak Data

Audit events and metrics should log **privacy-safe key IDs, actors/workloads, purposes, operations, outcomes, counts, and policy versions**—never plaintext, full ciphertexts, DEK bytes, or secret metadata. Restrict detailed queries by role/case scope.

### 24.2. Review Key Inventories Periodically

A key unused for months may remain vital for backups or legacy ciphertexts. A constantly invoked key may reflect legitimate worker traffic or overly broad access. Decisions require **purpose, data inventory, lifecycle, and evidence**, not call frequency alone.

## 25. Case Study: Key Separation Across Delivery, Payments, and BI

### 25.1. Context

A commerce platform operates:

- **Checkout API:** captures delivery info and order status.
- **Order DB:** stores contacts and certain transaction records.
- **Shipping Worker:** fetches addresses and phones for assigned shipments.
- **Payment Service:** processes transactions/reconciliation.
- **BI:** computes successful delivery counts.
- **Support Tool:** handles individual customer cases.
- **Carriers A/B:** receive approved payloads to deliver orders.
- **Logs/Traces/Backups/Staging:** operational copies and workflows.

The initial design uses a single `APP_ENCRYPTION_KEY` for contacts, payment metadata, and pseudonym mappings; every app reads it from the same environment variable. Staging copies production config for testing.

### 25.2. Risks of the Legacy Architecture

1. Exposing BI's env var compromises Shipping and Payment data.
2. Test workloads can decrypt production ciphertexts if obtained.
3. Support handles one case yet the key cryptographically unlocks every record.
4. Rotating forces simultaneous multi-domain migrations, inflating operational blast radius.
5. Encryption keys aren't separated from HMAC pseudonym keys, risking cross-purpose linkage.
6. Audits show only "app used key," hiding actor/tenant/object/purpose.
7. Once plaintext enters logs, rotating keys never fixes those log copies.
8. Carriers receive raw CSVs lacking lifecycle reviews.

### 25.3. Target Design

| Data Domain | Needed Data Access | Proposed Key Architecture | Critical Controls |
|---|---|---|---|
| Delivery contacts | Shipping per assignment; Support per case | Contact KEK per isolation boundary; per-object/file DEKs | Object/tenant auth, per-purpose projections |
| Transactions/Payments | Payment workload per transaction | Dedicated payment key domain | Withhold from Shipping/BI |
| Identity mappings | Vault authorized for re-identification | Separate HMAC/crypto keys | Restrict detokenization + audits |
| BI metrics | Counts/periods/carriers | Never receive raw contacts if unneeded | Source aggregation |
| Carrier exports | Minimal fields for assigned shipments | Per-export/recipient DEK or protected APIs | Withhold production DB keys |
| Operational logs | Error codes/request refs | Strip raw at source; encrypt logs per policy if needed | Retention and access controls |
| Backups/DR | Valid data recovery | Recovery policies preserving needed key refs/versions | Isolation, restore reconciliation |
| Staging/Test | Synthetic shipments | Dedicated test key hierarchy | Zero production grants |

Exact physical key layouts depend on requirements, tenant counts, KMS quotas, and threat models rather than being fixed per tenant universally.

### 25.4. Redesigned Flow

```mermaid
flowchart TD
    C[Checkout API] --> O[(Encrypted Order DB)]
    K[(KMS/KEK Registry)] --> W[Authorized Crypto Service]
    C --> W
    W --> O
    O --> S[Shipping Service + Object Auth]
    S --> W
    S --> P[Carrier-specific Projection]
    P --> V[Approved Carrier API]
    O --> T[Transaction Projection]
    T --> F[Payment Service + Separate Key Domain]
    O --> A[Authorized Aggregation]
    A --> B[(BI Metrics only)]
    W --> L[(Key-operation audit metadata)]
    S --> L
    F --> L
    O --> R[(Backup + DR Lifecycle)]
    E[Synthetic Test Data] --> X[Staging with Test Keys]
```

This diagram does not imply Checkout and Shipping share decrypt permissions or keys: **the crypto service must resolve contexts and verify authority** per caller. Furthermore, KMS never replaces object authorization inside Shipping.

### 25.5. End-to-End Shipment Trace

Suppose `SHIP-TEST-007` holds mock contacts:

1. Checkout authenticates the caller, checks required fields, and **avoids collecting birth dates/marketing scores**.
2. Crypto service generates a random DEK and AEAD-encrypts contact fields; metadata binds environment/tenant/object/field.
3. KMS wraps the DEK under the approved contact key domain; DB stores ciphertext/wrapped DEK/nonce/format version.
4. Shipping Worker reading the order must pass **carrier assignment** and purpose checks server-side.
5. KMS is called only after authorization passes; service decrypts in memory and builds a minimal **Shipping DTO**.
6. Carrier A receives assigned order details; Carrier B cannot read it.
7. BI receives weekly/carrier counts without plaintext contacts or contact-domain key rights.
8. App audit logs `actor/purpose/asset/action/outcome/key_ref` without phone numbers.
9. When the workflow ends, lifecycle checks retention, caches/queues/exports/vendors, and backups.
10. Rotation or deletion follows policy versions, holds, and key scopes; **never destroy a shared KEK simply because one order expired**.

### 25.6. Suspected Key Compromise Scenario

An old CI job is found holding credentials for the production contact key domain. Never simply run "rotate all" and declare safety.

Actions:

- Scope **which permissions the credential held**, key IDs, timeframes, and workloads.
- Revoke/remediate grants per incident workflows while preserving audit evidence.
- Determine affected ciphertexts, wrapped DEKs, and potentially exposed plaintext copies.
- Decide **rewrap vs. re-encrypt** based on which key material leaked without conflating them.
- Inspect test/staging, logs, backups, caches, exports, and external recipients.
- Test IAM/KMS permissions post-remediation and migration coverage.
- Manage stakeholder permissions, retention, obligations, and impact contextually.
- Report residual risks for unrecoverable data copies/ciphertexts.

Key rotation alone never undoes **unauthorized past viewing or misdelivery**.

## 26. Practical Exercise: Designing Key Separation for a Spring Boot Application

**Scenario:** A multi-tenant SaaS runs three tenants across Checkout, Shipping, Payment, BI, Support, and a mapping vault. Contacts, transactions, and pseudonym mappings are all encrypted with one global AES key from `application.yml`. Staging uses a production DB clone; logs capture raw exceptions; carriers receive indefinitely downloadable CSVs. The organization needs to curb cross-tenant/purpose exposure and establish reliable key rotation/retention.

### 26.1. Tasks

1. Inventory assets, data categories, classifications, purposes, owners, plaintext/ciphertext locations, and copies.
2. Define the threat model: which actors can grab ciphertexts, keys, wrapped DEKs, or plaintext? Which trust boundaries are crossed?
3. Explain **why a global AES key poses a blast-radius risk**; separate key material from IAM permissions.
4. Design a **key hierarchy** covering environments, KEK domains, and DEK granularity; explain why creating keys for every combination without benefit is unnecessary.
5. Draw an envelope encryption DFD; specify when applications handle plaintext DEKs.
6. Design an AAD schema/version binding authoritative tenant, asset, field, object, and purpose.
7. Propose an identity/KMS permission matrix for Checkout, Shipping, Payment, BI, Support, Vault, SRE, and CI.
8. Show why BI should use **aggregates** rather than receiving keys to decrypt all contacts.
9. Design the object envelope format: algorithm, key ID/version, wrapped DEK, nonce, ciphertext/tag, AAD schema.
10. Describe **scheduled rotation**, rewrapping, re-encryption on DEK compromise, and partial migration states.
11. Analyze destroying keys to erase **one** record when a KEK protects many; propose suitable granularity or alternatives.
12. Design Carrier A offboarding covering downloaded CSVs, TTLs, onward sharing, and per-recipient keys if needed.
13. Show how to **remove raw payloads from logs/APMs**, governing buffers/caches, queues, DLQs, and debug/test.
14. Design backup/DR restores avoiding loss of valid data or resurrection of deleted records.
15. Write at least **12 test cases** covering cross-tenant, wrong AAD, tampered ciphertext, wrong roles, KMS outages, rotation, restores, and log leaks.
16. Build a risk register with qualitative likelihood/impact, control owners, evidence, residual risks, and review triggers.

### 26.2. Solution Guidance

A viable design:

- **Prod/staging isolate KMS/IAM and data**; staging runs synthetic records.
- **Contacts, payments, and mapping vault** operate in separate crypto domains.
- **Per-object/file random DEKs** wrapped under scoped KEKs; apps never persist plaintext DEKs.
- **Shipping** uses needed crypto domains only after verifying assigned shipments; **BI** consumes aggregates with zero contact decrypt rights.
- **Support** reads per case and object/field authorization without bulk exports or cross-tenant access.
- **HMAC pseudonyms** use dedicated scoped keys, separate from AES keys.
- **Audits** record key operations, actors, purposes, scopes, and outcomes without raw keys/plaintext.
- **Retention/backups** maintain version metadata, restore reconciliation, and copy cleanup plans.
- **Rotation** cleanly separates rewrap from re-encrypt; legacy keys stay until verified safe to retire.

### 26.3. Sample Test Matrix

| Test | Fixture/Action | Expectation |
|---|---|---|
| Key separation | Contact blob with Payment key | AEAD/KMS refuses decryption |
| Tenant boundary | Tenant A requests B's record | Denied by authz; KMS scope enforced |
| Wrong purpose | BI requests phone for metrics | No keys/decryption; aggregates only |
| AEAD tampering | Alter ciphertext/tag | Fails closed; zero plaintext |
| Wrong AAD | Swap tenant/field/object | Verification fails |
| Nonce handling | Encrypt/retry many records | Zero key+nonce reuse |
| Key rotation | Rewrap to V3 | V3 decrypts cleanly; old versions migration-scoped |
| Key compromise | Simulate exposed object DEK | Re-encrypt plan rather than rewrap alone |
| KMS outage | Service encrypt/decrypt fails | Never falls back to plaintext |
| Log minimization | Synthetic marker in DTO/errors | Absent from app/gateway/APM logs |
| Staging | CI job accesses prod key | Denied |
| Backup/DR | Restore V2 snapshot | Key refs/AAD intact; deletion states reconciled |
| Crypto-erasure | One record expires | Keys for unrelated retained records untouched |
| Exports | Carrier B opens A's file | Lacks keys/channels |
| Offboarding | Carrier A contract ends | Flows halted; copies governed per procedure |
| Role privileges | KMS Admin self-grants decrypt | Controlled/reviewed or blocked by design |

### 26.4. Self-Evaluation Criteria

A complete solution:

- **Drops or shrinks unneeded flows**, rather than patching them with extra keys.
- Establishes justified **key material and IAM boundaries** by purpose/environment/tenant.
- Applies **proper AEAD**, managing nonces, AAD, versions, and metadata.
- Enforces **object/field authorization independent of KMS**.
- Distinguishes **rewrap vs. re-encrypt vs. revoke vs. destroy**.
- Plans **retention, backups/restores, vendors, logs, staging, and incidents**.
- Never claims crypto-erasure or source deletion erases every external copy.
- Includes **negative tests**, evidence, and owners beyond happy-path encrypt/decrypt.

## 27. Common Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| "AES-256 is on, so no key separation needed." | Single key leak hits multiple domains | Threat modeling + key scoping |
| "Multiple aliases means independent keys." | Aliases can share key material/grants | Inspect actual keys and policies |
| "KMS protects all plaintext." | Post-decrypt apps hold plaintext | AuthZ, DTOs, cache/log controls |
| "One key for AES, HMAC, and signing." | Cross-protocol key reuse | Independent keys or reviewed KDF domain separation |
| "`SHA256(password + tenant)` makes a strong DEK." | Low entropy, weak derivation | Standard CSPRNG/KMS or proper KDF |
| "Client sent purpose, so allow decrypt." | Purpose spoofing | Server policies + identity/record checks |
| "AAD guarantees tenant isolation replacing IAM." | Workloads can still decrypt matching contexts | Tenant/object auth + KMS constraints |
| "Fixed-nonce GCM enables searching." | Nonce reuse breaks security severely | Proper AEAD + reviewed search design |
| "Nonces are secret so store alongside keys." | Misunderstands IV properties | Nonce uniqueness + format/version |
| "DB ciphertext prevents log leaks." | Plaintext surfaces post-decryption | Never log raw/APM bodies |
| "BI wants metrics so give it the contact key." | Over-access and profiling | Source aggregation |
| "Key admins automatically need decrypt rights." | Breaks separation of duties | Separate key lifecycle roles |
| "Roles separated yet services share one principal." | KMS cannot distinguish callers | Per-workload identities and grants |
| "Per-tenant KEK prevents IDOR automatically." | Backend may hold grants for all tenants | Object-level authorization |
| "Share prod/test keys for realistic testing." | Staging compromise hits production | Synthetic data + test keys |
| "Rewrapping fixes every key compromise." | Copied old DEKs/ciphertexts stay exposed | Assess compromise; re-encrypt if needed |
| "Swapping KMS alias updates all ciphertexts." | Old records still point to old key versions | Migration inventory and validation |
| "Deleting `key_ref` is crypto-erasure." | Key material/copies remain | Erasure evidence and right granularity |
| "Destroy shared KEK to erase one user." | Destroys other valid data | Per-object lifecycles and scope reviews |
| "Encrypted backups mean keep keys forever." | Over-retention and broad recovery access | Purpose- and DR-based policies |
| "Delete old keys immediately after rotation." | Breaks legacy restores/decrypts | Coverage checks and destruction approvals |
| "Fail open to plaintext on KMS outage." | Leaks data exactly when controls fail | Approved queuing/rejection/fallbacks |
| "Vendor received encrypted file so no retention needed." | Vendor may decrypt/copy | Sharing lifecycles/contracts/offboarding |
| "Pseudonyms equal anonymous." | Stable tokens and mappings remain | Key scoping, linkability reviews |
| "All RESTRICTED fields must share one KEK." | Mixes purposes/tenants | Threat-model-driven key policies |
| "Cryptographic separation replaces minimization." | Still collects/keeps/shares excess data | Cut unneeded data flows first |

## 28. Key Separation Implementation Checklist

- [ ] Purposes, data inventories, categories, and classifications exist per crypto domain.
- [ ] Threat model documents **key compromise blast radius**, actors, and trust boundaries.
- [ ] Identified what needs encryption vs. what should **not be collected/stored/shared**.
- [ ] Clearly separated encryption keys, DEKs, KEKs, HMAC/signing keys, TLS keys, and token mappings.
- [ ] Same key material never reused across algorithms/purposes without reviewed KDF/domain separation.
- [ ] Key hierarchies isolate production, staging, test, and CI.
- [ ] Evaluated splitting keys by tenant, purpose, data category, service, and recipient at balanced granularity.
- [ ] DEK granularity supports rotation/revocation/deletion without harming out-of-scope data.
- [ ] Avoided defaulting to one key per field without cost-justified evidence.
- [ ] KEKs/roots protected by KMS/HSM or approved mechanisms; zero hardcoded/shared plaintext configs.
- [ ] Distinct workload identities with least-privilege IAM/grants for Encrypt/Decrypt/Wrap/Unwrap.
- [ ] KMS Admins, security reviewers, app users, and key lifecycle operators separated by risk.
- [ ] Tested cross-tenant, cross-environment, wrong purpose, and grant escalation.
- [ ] APIs verify actor/tenant/object/field/purpose **before decrypting**.
- [ ] Client-supplied key IDs, purposes, tenants, or hold flags never trusted as final authority.
- [ ] Approved AEAD used with per-key nonce/IV uniqueness and fail-closed tag checks.
- [ ] AAD binds required context with stable versioned encoding from trusted sources.
- [ ] Ciphertext envelopes record wrapped DEK, key ref/version, IV, ciphertext/tag, and AAD/schema metadata for recovery.
- [ ] Plaintext DEKs/KEKs never sit next to ciphertext or enter logs, API responses, env configs, repos, or tickets.
- [ ] Plans limit plaintext/DEK lifetimes in memory, caches, debug output, and crash dumps.
- [ ] Key operations and data reads audited via metadata without keys/plaintext.
- [ ] BI/analytics favor projections and aggregates without unneeded decrypt keys.
- [ ] Tokenization/pseudonymization uses dedicated key scopes curbing cross-purpose joins.
- [ ] Rotation workflows separate new-write keys, rewraps, DEK re-encryptions, and revocations.
- [ ] Migrations include inventories, dry-runs, concurrency/version checks, idempotent retries, and backup coverage.
- [ ] Old keys never disabled/destroyed before confirming valid retained data and DR restores.
- [ ] Crypto-erasure assessed across **isolated keys, copies, and key backups**, not inferred from one API call.
- [ ] Retention, holds, corrections, deletions, and key lifecycles linked by policies/versions and owners.
- [ ] Logs, tracing, caches, queues/DLQs, exports, warehouses, and vendors kept free of out-of-purpose plaintext.
- [ ] Partner sharing avoids production master keys, using recipient-specific controls where needed.
- [ ] Offboarding halts access and governs previously delivered copies.
- [ ] Backups/DR maintain key metadata, recovery policies, regional permissions, and restore reconciliation.
- [ ] Staging/test use synthetic fixtures and dedicated keys rather than production clones by default.
- [ ] KMS outage/rate-limit plans avoid falling back to plaintext or widening permissions.
- [ ] Tests cover happy paths, tampering, wrong keys/AAD, tenants/purposes, rotation, restores, and incidents.
- [ ] Key-usage metrics/audits avoid high-cardinality subject IDs or secrets as labels.
- [ ] Every risk/control has an owner, verification state, policy version, and review triggers.
- [ ] Never claim encryption alone satisfies all legal obligations or deletes all copies.

**Key takeaway:** **Key separation designs cryptographic material domains and key-usage permission boundaries so one exposure or misgranted privilege cannot spill into unrelated datasets, tenants, purposes, or environments.** It requires **DEK/KEK envelope encryption, KMS IAM, authenticated encryption/AAD, versioned key metadata, and verified rotation**. Yet encryption protects only data remaining within proper boundaries: lasting results combine **zero overcollection, field/row/purpose limits, plaintext protection in logs/caches/exports, vendor/backup/test governance, retention, and full-lifecycle deletion**.
