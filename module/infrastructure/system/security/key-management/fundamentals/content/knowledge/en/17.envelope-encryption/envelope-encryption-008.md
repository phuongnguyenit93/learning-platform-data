# Decrypting with Key Version in Envelope Encryption

> **Chapter:** Envelope encryption  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

A system storing customer data with **envelope encryption** has operated for years. Every quarter, the security team rotates the encryption key used to protect data keys. Today, the service creates new records under **KEK v5**; meanwhile, an invoice from last year still holds a **DEK wrapped under KEK v2**. When a user requests to read that old invoice, the service cannot grab KEK v5 merely because it is the active key and hope decryption works. It must **identify the key/version that actually protected the DEK**, unwrap in the exact context, and only then decrypt the data ciphertext using the **right DEK**.

**Decrypting with key version** is selecting and using the right **key identifier or key material version** when opening encrypted data, guided by trusted record metadata and the versioning mechanisms of the KMS/HSM/application. This is vital for data that outlives a single key rotation cycle.

This lesson belongs to **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, connecting symmetric cryptography, asymmetric cryptography, KMS/HSM, IAM, auditing, and the lifecycle **create → provision → store → use → rotate → revoke → destroy**. The focus is the **decryption flow**, never conflating flipping an alias for new writes with re-encrypting existing data.

After this lesson, you will be able to:

- Distinguish **DEK, KEK, logical key ID, material version, alias, and record key version metadata**.
- Identify when KMS APIs **automatically select old material** versus when the application must supply an **explicit key ID/version**.
- Design an encrypted-record format containing **wrapped DEK, key reference, nonce, authentication tag, and AAD/schema version**.
- Execute decryption in the order **authorize resource → resolve KEK → unwrap DEK → AEAD decrypt**, rejecting records with altered metadata.
- Understand the impacts of **KEK rotation, rewrap, DEK rotation, re-encryption, disabling, and destroying**.
- Write and test a Java 17 AES-GCM model using a **simulated key version registry**, without mistaking it for storing raw KEKs in production.
- Handle **missing keys, wrong versions, tampered metadata, tenant mismatches, stale caches, and KMS outages**.
- Design inventory, runbooks, monitoring, and migrations that preserve both confidentiality and **historical data recoverability**.

## 1. Why Must Decryption Tie to a Key Version?

Encryption produces more than just `ciphertext`. For future decryption, the system must know **under which key**, **which scheme**, **which metadata**, and **which permissions** to reverse the operation.

An AEAD-encrypted record may take the logical form:

```text
EncryptedRecord
  keyRef            = "kek-orders-v2"
  wrappedDEK        = <bytes>
  dataNonce         = <bytes>
  ciphertextAndTag  = <bytes>
  dataAlgorithm     = "AES-256-GCM"
  aadSchema         = "order-record-v1"
  tenantId          = "T-42"
  objectId          = "order-87310"
```

When reading this record while the current key is `kek-orders-v5`, **keyRef v2 must still be honored** per policy. Mechanically swapping v2 for v5 prevents KMS/HSM from unwrapping the old DEK, or causes AEAD tag verification to fail.

### 1.1. Intuitive Mistake: "The Current Key Can Decrypt Old Data"

Imagine:

```text
Day 01: Encrypt record A; DEK-A is wrapped under KEK-v1
Day 30: Rotation; new writes use KEK-v2
Day 60: Decrypt record A

Wrong: always use "current KEK" -> KEK-v2.
Right: read record A's metadata, resolve KEK-v1 reference,
       or use the provider's self-describing ciphertext mechanism
       so KMS automatically locates old material inside the same logical key.
```

The exact mechanism depends on **how the provider manages key versions**. Some KMSs perform **automatic rotation** keeping multiple material versions inside one logical key, so `Decrypt` accepts a ciphertext blob carrying internal metadata to pick the right old material. Designs using **separate key IDs for each manual rotation** require the record to save and select the **exact old key ID**.

**Never apply one rigid version-selection rule across every KMS.** Before building the decryption path, verify the API semantics and ciphertext types in use.

### 1.2. Key Versions Solve Two Problems

1. **Cryptographic correctness:** using the exact key material for decryption/unwrap; if wrong, operations generally fail, yet you should never rely on "trial until it works."
2. **Lifecycle correctness:** knowing which keys must be retained for legacy data, when to rewrap/re-encrypt, and when destruction is safe.

Explicit record versioning also enables auditing **which key protected which object**, rather than recording an alias whose meaning shifts over time.

## 2. Three Concepts to Separate: DEK, KEK, and Key Version

**DEK (Data Encryption Key)** is the key encrypting **actual data**. **KEK (Key Encryption Key)** is the key protecting DEKs, typically via `WrapKey/UnwrapKey`, `GenerateDataKey`, or an equivalent KMS operation.

```mermaid
flowchart TD
    DATA["Plaintext record"] --> AEAD["AES-GCM Encrypt with DEK"]
    DEK["Record/group-specific DEK"] --> AEAD
    AEAD --> CT["Ciphertext + data nonce + tag"]
    KEK["KEK-v2 in KMS/HSM"] --> WRAP["Wrap DEK"]
    DEK --> WRAP
    WRAP --> W["Wrapped DEK + wrap metadata"]
    CT --> STORE["Encrypted record"]
    W --> STORE
    STORE --> READ["Read record post-rotation"]
    READ --> RESOLVE["Resolve KEK-v2, do not default to KEK-v5"]
    RESOLVE --> UNWRAP["Unwrap exact DEK"]
    UNWRAP --> OPEN["AEAD Decrypt/verify tag"]
```

| Component | Role | Needs Version/Identity? |
|---|---|---|
| **DEK** | Encrypts one record or a group of records | Yes: `dekId`, version, or record binding if DEK is reused |
| **KEK** | Wraps/unwraps DEKs | Yes: key ID, material version, or provider ciphertext metadata |
| **Logical key** | KMS/app resource representing a purpose | Yes, and may contain multiple material versions |
| **Material version** | Version of actual key bytes | Needed per provider/registry semantics |
| **Alias / active pointer** | Selects key for **new operations** | **Not** a stable historical reference |
| **Wrapped DEK** | DEK protected by KEK | Persist full bytes/format and required binding |
| **Data ciphertext** | Ciphertext created by DEK | Needs nonce, tag, algorithm/AAD scheme |

### 2.1. One DEK Can Have Multiple Wrapped Versions

The same **DEK-v7** may first be wrapped under **KEK-v2**, then **rewrapped** under **KEK-v5**. Because the DEK material is unchanged:

- Data encrypted by DEK-v7 can remain untouched.
- Wrapped DEK bytes and KEK reference change.
- `dekGeneratedAt` **does not reset**.
- `kekWrappingVersion` is a property of the **current wrapper**.

If a design keeps **multiple wrapped copies of the same DEK** to aid migration, enforce policies for selecting copies, retiring old wrappers on time, and avoiding uncontrolled dependency sprawl.

### 2.2. Never Use an Alias to Resolve Old Records

Suppose `alias/orders-kek-current` pointed to KEK-v2 yesterday and points to KEK-v5 today. If an old record stored only the alias without a **self-describing ciphertext blob** or immutable version/key reference, the system may not know which material unwraps it. Therefore:

- Store an **immutable key ID/ARN/version** or a properly formatted **provider-managed encrypted data key** able to self-identify the key.
- Use the `current` alias only on the **new-encryption path**.
- Persist the **actual key ID/version** used during the operation, rather than resolving the alias again afterward to write metadata.

## 3. "Key Version" in KMS Does Not Always Mean the Same Thing

At least three common models exist:

| Model | On Rotation | On Decrypting Old Records |
|---|---|---|
| **Provider-managed material rotation** inside one logical key | Provider keeps logical key ID stable and creates new internal material | `Decrypt` API may automatically pick the right material from ciphertext/provider metadata, if supported |
| **Manual rotation to a separate key resource** | Creates KEK-v2 as a new key ID/resource, updates routing/alias | Record or registry must track the **exact old key ID**; never infer from current alias |
| **Application-owned versioning** | App manages version → key object/material mappings | App looks up controlled version table, checks policy, and calls exact key |

There are also **key pairs** (RSA recipient/private keys) with their own versions, or per-object **data-key versions**. An app-assigned `v3` **does not automatically match** the provider's internal material version.

### 3.1. Provider-Managed Ciphertext Formats

A KMS may output an **encrypted data key blob** holding enough metadata to call `Decrypt` under the logical key even after automatic rotation. Applications should never parse or guess blob layouts. You must:

1. Persist the blob **intact**, exact bytes and encoding.
2. Preserve **encryption context/AAD** if required at Decrypt time.
3. Verify principal permissions and key policy for opening the key.
4. Understand whether **disabling or scheduling deletion** on the logical key blocks decrypting old material versions.
5. Check provider-specific **cross-account, cross-region, and key version semantics** when migrating.

Some providers decrypt ciphertext without passing a key ID because the blob is self-describing; other APIs require key name/version explicitly. **Never guess from a method named `Decrypt`—read your provider's API contract.**

### 3.2. Manual Key Rotation Requires Exact Mapping

If KEK-v1 and KEK-v2 are distinct resources, metadata should store an **immutable key reference** per record or wrapped DEK:

```text
record-1001 -> encryptedDEK-v1 -> kms/key/KEK-v1
record-1002 -> encryptedDEK-v2 -> kms/key/KEK-v2

Current writes after cutover:
  activeKeyRef = kms/key/KEK-v2

Read old record-1001:
  use kms/key/KEK-v1 (if retained and policy allows)
```

Never write code that tries v2, then v1, then v0 until the GCM tag validates. **Brute-force version selection** wastes cost, can turn permission errors into oracles, obscures audits, and masks corrupted metadata.

### 3.3. DEK Version Is Not KEK Version

A record might have `dekGeneration=7` and `kekVersion=3`; those two numbers mean different things. Copying one generic `keyVersion` field across both easily breaks migrations. Name them distinctly:

```json
{
  "dekReference": "data-key-generation-7",
  "wrappingKeyReference": "kms://orders/kek-v3",
  "wrappedDekFormatVersion": 2,
  "dataCipherFormatVersion": 1
}
```

**Format version** is yet another concept: it describes ciphertext/metadata encoding, not key material. Schema versions can increment even when keys never change.

## 4. Minimum Data Needed to Decrypt Later

In a design using **AES-256-GCM for data and AES-GCM or KMS wrapping for DEKs**, a record needs enough fields for both **unwrap** and **decrypt**.

| Field | Required Depending on Scheme | Why |
|---|---|---|
| `recordId`, `tenantId` | Context/authorization | Selects right resource; bound via AAD if used |
| `dataAlgorithm` | Yes when multiple schemes exist | Never try algorithms randomly from input |
| `dataNonce` | AEAD requires nonce | Decryption needs exact nonce used during encryption |
| `ciphertextAndTag` | Yes | Encrypted data and authentication tag |
| `aadSchemaVersion` | If AAD is versioned | Reconstructs exact original AAD bytes |
| `wrappedDek` | Yes for envelopes | Sent to KMS/HSM or unwrapped with right KEK |
| `wrappingKeyReference` | If wrapped blob is not self-describing | Selects right KEK/key version |
| `wrapAlgorithm/formatVersion` | When schemes evolve over time | Avoids encoding and scheme confusion |
| `wrapNonce/tag/context` | If wrap uses application-side AEAD | Must accurately decrypt DEK and verify integrity |
| `dekId/dekVersion` | If DEK is reused or inventoried separately | Identifies DEK origin and scope |
| `keyPolicy/owner/provenance references` | Governance/auditing | Not required for math, yet vital for lifecycle |

**Never store raw DEK/KEK/private keys** beside ciphertext. Some KMS data-key APIs return a **temporary plaintext DEK** to the workload: keep it in memory only while needed, harden runtime, and prevent logs/dumps.

### 4.1. Sample Versioned Encrypted Record

```json
{
  "schemaVersion": 2,
  "recordId": "order-87310",
  "tenantId": "T-42",
  "data": {
    "algorithm": "AES-256-GCM",
    "nonceB64": "<base64-12-byte-nonce>",
    "ciphertextAndTagB64": "<base64-ciphertext-with-tag>",
    "aadSchema": "orders-record-v1"
  },
  "dataKey": {
    "dekId": "dek-order-87310",
    "wrappedDekB64": "<base64-encrypted-dek>",
    "wrappingKeyRef": "kms://orders/kek-v2",
    "wrappedDekFormat": "provider-managed-v1",
    "wrappingContextSchema": "orders-wrap-v1"
  },
  "createdAt": "2026-04-05T09:30:00Z"
}
```

This example uses placeholders instead of real bytes; **you cannot run Decrypt on placeholders**. If the provider blob embeds the key material selector, `wrappingKeyRef` serves as audit/validation metadata rather than a mandatory input. The application needs an **explicit contract**: which fields are trusted, which are hints, and which are internally authenticated by KMS.

### 4.2. Record Formats Must Stay Readable Long-Term

Data can live for years, so never persist serialized objects tied to a current Java class and hope future versions can read them. Ensure:

- **Explicit schema/algorithm versions** and an allowed cipher suite list.
- Consistent encoding for bytes, nonces, tags, and wrapped DEKs (e.g., strictly specified Base64).
- Bounds on record size, nonce/tag lengths, and field names; reject unknown formats.
- A plan to support/deprecate old formats without granting arbitrary decryption paths.
- Tests with **compatibility fixtures** produced by historical versions.

Never store `"latest"` as a key material identifier on historical records without a matching self-describing decryption mechanism.

## 5. Decryption Flow by Key Version: From Access Checks to Plaintext

A secure decryption flow does not start at `Cipher.doFinal`. It starts with **record permissions** and **metadata validation**.

```mermaid
flowchart TD
    REQ["Caller requests to read record"] --> AUTH["Authenticate caller + authorize record/tenant"]
    AUTH --> META["Read encrypted record + validate schema, key references"]
    META --> MAP{"Key reference allowed by policy and inventory?"}
    MAP -->|"No"| DENY["DENY / ERROR + audit"]
    MAP -->|"Yes"| KEY["Resolve exact KEK key/version or provider ciphertext metadata"]
    KEY --> UNWRAP["KMS/HSM Unwrap or Decrypt wrapped DEK with original context"]
    UNWRAP --> CHECK{"Unwrap succeeded?"}
    CHECK -->|"No"| DENY
    CHECK -->|"Yes"| AEAD["AEAD Decrypt data with original DEK, nonce, AAD"]
    AEAD --> TAG{"Authentication tag valid?"}
    TAG -->|"No"| DENY
    TAG -->|"Yes"| OUT["Return plaintext per caller permissions"]
    OUT --> AUDIT["Audit metadata + correlation ID"]
```

### 5.1. Step 1 — Verify Principal and Object Authorization

A user permitted to read `record-1001` does not automatically get `record-1002` even if both wrap under the same KEK. KMS usually knows **key usage rights**, not full **business record read rights**. Check tenant/owner/access control prior to decrypting.

Never accept a caller-asserted `tenantId` as an authorization basis; map tenant from trusted identity/session and object metadata.

### 5.2. Step 2 — Parse Record and Pick Exact Version

Verify:

- Format/schema is allowlisted.
- Key ID/ref belongs to the **right tenant, service, environment, and purpose**.
- Key version state allows **legacy decrypt**, even if new encrypts are stopped.
- Never rely on the `current` alias as historical key evidence.
- If the provider blob contains a key ID, verify metadata/ref does not conflict with the returned key when the API exposes it.

If the key reference is missing, report **`KEY_VERSION_UNAVAILABLE`** or equivalent; never iterate blindly over key lists.

### 5.3. Step 3 — Unwrap DEK

Call KMS/HSM per approved API and permissions. For encryption context/AAD, reconstruct the **exact** key/value pairs or bytes used at wrap time. Never "re-normalize" them differently after a schema migration.

If KMS returns a plaintext DEK to the app, minimize retention, never log, avoid long-lived caches, protect memory, and remember Unwrap rights effectively confer data read capability.

### 5.4. Step 4 — AEAD Decrypt Data

For AES-GCM, decryption needs the exact:

1. Raw DEK bytes or valid key handle.
2. Nonce used in the corresponding encryption.
3. Unmodified ciphertext and authentication tag.
4. **Byte-for-byte identical AAD** from encryption.
5. Schema-compliant algorithm/tag length/format.

If the tag fails, **never return partial plaintext** to clients and never fall back to unauthenticated modes. In Java JCA, handle `AEADBadTagException` with a generic external response and security audit.

### 5.5. Step 5 — Audit Without Leaking Data

Audits may include request ID, principal, record/key reference, key version, action, policy version, outcome, timestamp, and denial reason. **Never log raw DEKs, KEKs, plaintext records, HMAC keys, or bearer tokens.**

## 6. AAD and Metadata Authentication: Stopping Version/Tenant Swapping

A record carrying `wrappingKeyRef` does not imply callers may edit that field. If an attacker alters record metadata to force the server to query another tenant's key, the system risks becoming a **cross-tenant decryption oracle**, or at least suffering errors and muddied audits.

**AEAD (Authenticated Encryption with Associated Data)** binds unencrypted fields like `tenantId`, `recordId`, `purpose`, and `schemaVersion` to ciphertext via the authentication tag.

### 6.1. Two Distinct AAD Domains

Envelope encryption may involve **two AEAD operations**:

- **Data AEAD:** AES-GCM encrypting plaintext with DEK; AAD can be `tenantId + recordId + dataSchema + purpose`.
- **DEK-wrapping AEAD:** encrypting/wrapping DEK with KEK; AAD can be `tenantId + recordId + wrappingKeyRef + wrapSchema + purpose` if wrapped in-app, or **encryption context** per KMS contract.

Both domains need **domain separation** and consistent canonical encoding. For example:

```text
Data AAD:
  domain = "orders:data:v1"
  tenant = "T-42"
  record = "order-87310"

Wrap AAD:
  domain = "orders:wrap:v1"
  tenant = "T-42"
  record = "order-87310"
  wrappingKeyRef = "kms://orders/kek-v2"
```

**Subtlety on rewrap:** if data AAD includes the **KEK version**, changing the KEK version forces recomputing the data authentication tag, typically forcing decryption/re-encryption. To **rewrap DEKs without touching data ciphertext**, design data AAD **independent of properties that change solely due to rewrap**. Wrapping AAD can bind the KEK version since it is recomputed during the new wrap.

### 6.2. AAD Does Not Create Authorization

When a client asserts `tenantId=T-99` and the record was encrypted under T-99 AAD, the authentication tag passes if the attacker could write ciphertexts under that tenant. You must **verify record ownership and caller identity from a trusted source** before decrypting. AAD protects binding integrity; it never answers "is this user permitted to read this record?"

### 6.3. Canonical Encoding Must Hold Across Years

Never concatenate strings without delimiters like `tenant + record`: `"ab"+"c"` and `"a"+"bc"` yield identical bytes. Use **length-prefixed** encoding or an explicit canonical serialization. Unicode normalization, JSON field ordering, and case folding can alter AAD bytes; when schemas change, version them to keep reading old records.

### 6.4. Never Treat `keyRef` as Permission to Open Any Secret

With a key registry, always check the chosen key reference sits in the **allowed key set** for the service/tenant/purpose. If `kekRef` accepts arbitrary attacker URLs, a broadly privileged service principal can be tricked into querying keys outside the record's scope. Accept refs solely via approved **registry mappings and allowlist/provider semantics**.

## 7. Key Registry: Resolving Versions Deterministically

A **key registry** is a metadata source recording key IDs, purposes, material versions, lifecycles, permissions, and dependencies. It is not a raw key vault. Under manual rotation, the registry bridges **record key references** and **KMS/HSM key objects**.

Example:

| Key Reference | Provider Key Handle | Purpose | New Encrypt | Legacy Decrypt | Status |
|---|---|---|---|---|---|
| `orders/kek-v1` | `kms://prod/orders/001` | Wrap order DEKs | No | Yes if authorized | `RETIRED_NEW_USE` |
| `orders/kek-v2` | `kms://prod/orders/002` | Wrap order DEKs | No | Yes if authorized | `RETIRED_NEW_USE` |
| `orders/kek-v3` | `kms://prod/orders/003` | Wrap order DEKs | Yes | Yes if authorized | `ACTIVE` |
| `billing/kek-v1` | `kms://prod/billing/101` | Wrap invoice DEKs | Per separate policy | Per separate policy | `ACTIVE` |

Here `orders/kek-v2` is an application identifier and `kms://...` is an illustrative URI; **never use these literal URIs as syntax for a real provider**.

### 7.1. Do Not Confuse the Registry with the `current` Alias

The registry should maintain two distinct concepts:

- **Write selector:** key currently chosen for `WrapNewDek/EncryptNew`.
- **Read resolver:** maps a **record's key reference** to the right key object/version for `UnwrapLegacy`.

```text
Write selector for tenant T-42:
  activeWrappingKeyRef = orders/kek-v3
  epoch = 47

Read resolver:
  orders/kek-v1 -> provider key 001 (legacy decrypt allowed)
  orders/kek-v2 -> provider key 002 (legacy decrypt allowed)
  orders/kek-v3 -> provider key 003 (active)
```

When advancing the active write pointer to v4, **do not delete read mappings for v1–v3** until dependencies truly clear. Alias updates may be atomic at the provider, yet applications/regions still need cache handling and eventual consistency awareness.

### 7.2. Usage State Machine

```mermaid
stateDiagram-v2
    [*] --> PreActive: KeyGen / import
    PreActive --> Active: Approve + enable new-use
    Active --> Retired: Stop new wrap/encrypt
    Active --> Suspended: Incident / temporary containment
    Suspended --> Active: Approved recovery, if safe
    Suspended --> Retired: Do not resume new use
    Retired --> DestroyPending: Dependency scan + retention clearance
    DestroyPending --> Destroyed: Authorized destruction
    Destroyed --> [*]
```

These are **logical states**, not a universal KMS state machine. A provider's `Disabled` state may block **all** decryption rather than providing a "legacy read-only" mode. If legacy decrypt-only is needed, enforce it via **IAM, principal separation, application routing, or dedicated provider features** while the key object remains enabled.

### 7.3. Immutability and Fixing Registry Errors

Never edit `orders/kek-v2 -> key 002` to `key 003` as a "fast migration." Data wrapped with material 002 does not magically switch to 003. If a mapping was misrecorded, issue an **audited correction event** with evidence; to move records to a new key reference, genuinely rewrap and verify results.

### 7.4. Recommended Registry Fields

| Category | Metadata |
|---|---|
| Identity | Logical purpose, key ID, provider resource ID, material version/alias |
| Protection | Algorithm, key size/curve, allowed operations, non-exportability |
| Ownership | Owner, tenant, environment, region, policy version |
| Provenance | KeyGen/import/restore, creation timestamps, source evidence |
| Lifecycle | Active from, stop-new-use, permitted legacy read, disable/destroy |
| Dependencies | Wrapped DEK counts, encrypted records, backups, public trust |
| Audit | Actor, approvals, request/operation IDs, reconciliation results |

**Creation time** and **import time** do not replace key versions. Material imported into KMS today may have been generated years ago.

## 8. AES-GCM: Nonces, Authentication Tags, and Decryption Failures

In this lesson's main examples, DEKs use **AES-256-GCM**, an AEAD mode. It is common, though not all envelope encryption uses this exact scheme.

### 8.1. Nonce Must Match and Never Repeat on Encryption

- Decryption requires the **exact nonce from encryption**.
- Under AES-GCM, a **(key, nonce)** pair must never repeat across two encryptions requiring uniqueness.
- Nonces are typically **non-secret**, yet must satisfy scheme uniqueness.
- With random 96-bit nonces, collision risk grows with **total encryptions under that DEK**, across all processes/regions.
- Choosing a **fresh DEK per object** reduces cross-record nonce complexity, yet you must still prevent unsafe nonce reuse during operations under the same DEK.

Never assume **rotating the KEK resets the DEK's nonce budget**. As long as the same raw DEK continues encrypting data, its nonce budget and history persist.

### 8.2. Tags and AAD Cannot Be "Skipped for Old Data"

Without authentication, attackers can manipulate ciphertexts unpredictably depending on mode. With AES-GCM, an authentication tag failure is a **security failure requiring a halt**. There is no valid "ignore tag error" flag to rescue a corrupted record.

If an older record used a different AAD layout, the right fix is **reconstructing the old canonical AAD schema** and decrypting under that scheme—never stripping AAD from all ciphertexts.

### 8.3. Error Classification

| Symptom | Possible Cause | What Must Not Be Done |
|---|---|---|
| KMS cannot find version | Wrong mapping, deleted/disabled key, wrong region/account | Try all keys or flip aliases unconditionally |
| KMS `AccessDenied` | Principal lacks permission or key policy changed | Grant `kms:*` to all workloads |
| Unwrap authentication error | Wrong key, wrong wrapping context, tampered wrapped DEK | Read DEK bypassing authentication |
| Data AEAD bad tag | Wrong DEK/nonce/AAD/ciphertext, corruption, or tampering | Return unauthenticated plaintext |
| Decrypt succeeds yet data is semantically garbage | Wrong schema/codec, record mapping, or app bug | Immediately claim "AES is broken" |
| Errors only in one region/instance | Stale cache, replica missing key, IAM/region drift | Rotate all key versions before investigating |
| Failures post-rewrap | Lost update, AAD bound old version, lost original wrapped DEK | Immediately delete backups of old wrappers |

Return caller error messages at an **appropriate level of detail**, avoiding overly specific distinctions ("which key exists vs. doesn't") that form infrastructure oracles. Internal systems still need **reason codes and correlation IDs** for investigation.

## 9. Java 17: Simulating Exact KEK Version Decryption

The following example demonstrates the full path:

**Generate DEK → Encrypt data with AES-GCM → Wrap DEK under KEK-v1 → Rotate active KEK to v2 → Decrypt v1 record → Rewrap DEK to v2 → Decrypt rewrapped record**.

To run standalone without a cloud account, it uses an **in-memory `FakeKekRegistry` storing AES KEKs in Java memory**. This is strictly an educational model. **In production, managed KEKs live inside KMS/HSM** and apps call Unwrap/Decrypt APIs per policy, never holding raw KEKs in a map. The AEAD/nonce/AAD/versioned-record principles in the demo remain valid for understanding the flow.

Written in Java 17 using standard JCA/JCE with zero external dependencies:

```java
import javax.crypto.AEADBadTagException;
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

public final class VersionedEnvelopeDemo {
    private static final String GCM = "AES/GCM/NoPadding";
    private static final SecureRandom RNG = new SecureRandom();

    record WrappedDek(
            String kekVersion,
            byte[] wrapNonce,
            byte[] encryptedDekWithTag) {}

    record EncryptedRecord(
            String recordId,
            String tenantId,
            String algorithm,
            String aadSchema,
            byte[] dataNonce,
            byte[] ciphertextWithTag,
            WrappedDek wrappedDek) {}

    // FAKE KMS ONLY. Production MUST NOT hold raw KEKs
    // in an application Map; use KMS/HSM APIs.
    static final class FakeKekRegistry {
        private final Map<String, SecretKey> material = new HashMap<>();
        private String activeVersion;

        void createVersion(String id) throws Exception {
            if (material.containsKey(id)) {
                throw new IllegalArgumentException("Version exists");
            }
            KeyGenerator generator = KeyGenerator.getInstance("AES");
            generator.init(256, RNG);
            material.put(id, generator.generateKey());
        }

        void selectForNewWrites(String version) {
            if (!material.containsKey(version)) {
                throw new IllegalStateException(
                        "Unknown active version");
            }
            activeVersion = version;
        }

        String activeVersion() {
            return activeVersion;
        }

        SecretKey resolveExactVersion(String version) {
            SecretKey found = material.get(version);
            if (found == null) {
                throw new IllegalStateException(
                        "KEY_VERSION_UNAVAILABLE");
            }
            return found;
        }

        // Only simulates making the key version UNREADABLE.
        // Not secure erasure of raw keys from JVM/HSM.
        void removeVersion(String version) {
            material.remove(version);
        }
    }

    // Length-prefixed encoding prevents concatenation ambiguity.
    private static byte[] aad(
            String domain, String tenant, String recordId,
            String extra) {
        String[] fields = { domain, tenant, recordId, extra };
        byte[][] encoded = new byte[fields.length][];
        int total = 0;
        for (int i = 0; i < fields.length; i++) {
            encoded[i] = fields[i].getBytes(StandardCharsets.UTF_8);
            total += Integer.BYTES + encoded[i].length;
        }
        ByteBuffer output = ByteBuffer.allocate(total);
        for (byte[] field : encoded) {
            output.putInt(field.length);
            output.put(field);
        }
        return output.array();
    }

    private static byte[] nonce() {
        byte[] value = new byte[12]; // 96 bits for AES-GCM.
        RNG.nextBytes(value);
        return value;
    }

    private static Cipher initGcm(
            int mode, SecretKey key, byte[] nonce) throws Exception {
        Cipher cipher = Cipher.getInstance(GCM);
        cipher.init(mode, key, new GCMParameterSpec(128, nonce));
        return cipher;
    }

    private static WrappedDek wrapDek(
            FakeKekRegistry registry,
            String kekVersion, String tenant, String recordId,
            byte[] rawDek) throws Exception {
        byte[] wrapNonce = nonce();
        Cipher cipher = initGcm(
                Cipher.ENCRYPT_MODE,
                registry.resolveExactVersion(kekVersion),
                wrapNonce);
        cipher.updateAAD(aad(
                "orders:wrap:v1", tenant, recordId, kekVersion));
        byte[] protectedDek = cipher.doFinal(rawDek);
        return new WrappedDek(
                kekVersion, wrapNonce, protectedDek);
    }

    private static byte[] unwrapDek(
            FakeKekRegistry registry,
            EncryptedRecord record) throws Exception {
        WrappedDek wrapped = record.wrappedDek();
        // NEVER try every KEK sequentially in the registry.
        SecretKey exactKek =
                registry.resolveExactVersion(wrapped.kekVersion());
        Cipher cipher = initGcm(
                Cipher.DECRYPT_MODE, exactKek, wrapped.wrapNonce());
        cipher.updateAAD(aad(
                "orders:wrap:v1",
                record.tenantId(),
                record.recordId(),
                wrapped.kekVersion()));
        byte[] rawDek = cipher.doFinal(wrapped.encryptedDekWithTag());
        if (rawDek.length != 32) {
            Arrays.fill(rawDek, (byte) 0);
            throw new SecurityException("Unexpected DEK length");
        }
        return rawDek;
    }

    static EncryptedRecord encrypt(
            FakeKekRegistry registry,
            String tenant, String recordId, byte[] plaintext)
            throws Exception {
        String writeVersion = registry.activeVersion();
        if (writeVersion == null) {
            throw new IllegalStateException("No active KEK");
        }
        byte[] rawDek = new byte[32];
        RNG.nextBytes(rawDek); // Fresh DEK dedicated to this record.
        try {
            byte[] dataNonce = nonce();
            Cipher cipher = initGcm(
                    Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(rawDek, "AES"), dataNonce);
            cipher.updateAAD(aad(
                    "orders:data:v1", tenant, recordId, "schema-v1"));
            byte[] ciphertext = cipher.doFinal(plaintext);
            WrappedDek wrapped = wrapDek(
                    registry, writeVersion, tenant, recordId, rawDek);
            return new EncryptedRecord(
                    recordId, tenant, "AES-256-GCM", "schema-v1",
                    dataNonce, ciphertext, wrapped);
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static byte[] decrypt(
            FakeKekRegistry registry,
            EncryptedRecord record,
            String authorizedTenant) throws Exception {
        // Production must authenticate caller + object ownership;
        // never take authorizedTenant directly from client JSON.
        if (!record.tenantId().equals(authorizedTenant)) {
            throw new SecurityException("OBJECT_NOT_AUTHORIZED");
        }
        if (!"AES-256-GCM".equals(record.algorithm())
                || !"schema-v1".equals(record.aadSchema())) {
            throw new SecurityException("FORMAT_NOT_ALLOWED");
        }
        byte[] rawDek = unwrapDek(registry, record);
        try {
            Cipher cipher = initGcm(
                    Cipher.DECRYPT_MODE,
                    new SecretKeySpec(rawDek, "AES"),
                    record.dataNonce());
            cipher.updateAAD(aad(
                    "orders:data:v1",
                    record.tenantId(),
                    record.recordId(),
                    record.aadSchema()));
            return cipher.doFinal(record.ciphertextWithTag());
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static EncryptedRecord rewrap(
            FakeKekRegistry registry,
            EncryptedRecord record, String newKekVersion)
            throws Exception {
        byte[] rawDek = unwrapDek(registry, record);
        try {
            WrappedDek updated = wrapDek(
                    registry, newKekVersion,
                    record.tenantId(), record.recordId(), rawDek);
            // Data ciphertext, nonce, and data AAD schema STAY UNCHANGED.
            return new EncryptedRecord(
                    record.recordId(), record.tenantId(),
                    record.algorithm(), record.aadSchema(),
                    record.dataNonce(), record.ciphertextWithTag(),
                    updated);
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        FakeKekRegistry registry = new FakeKekRegistry();
        registry.createVersion("kek-v1");
        registry.selectForNewWrites("kek-v1");

        byte[] original = "Don hang thu nghiem"
                .getBytes(StandardCharsets.UTF_8);
        EncryptedRecord old = encrypt(
                registry, "T-42", "order-1001", original);

        // Rotation affects new writes, does NOT alter old records.
        registry.createVersion("kek-v2");
        registry.selectForNewWrites("kek-v2");
        System.out.println("Active write KEK: "
                + registry.activeVersion());
        System.out.println("Old record KEK: "
                + old.wrappedDek().kekVersion());

        byte[] readOld = decrypt(registry, old, "T-42");
        System.out.println("Legacy decrypt matches: "
                + Arrays.equals(original, readOld));
        Arrays.fill(readOld, (byte) 0);

        // Replace DEK wrapper without re-encrypting data ciphertext.
        EncryptedRecord moved = rewrap(
                registry, old, "kek-v2");
        System.out.println("Data ciphertext unchanged: "
                + Arrays.equals(old.ciphertextWithTag(),
                                moved.ciphertextWithTag()));

        byte[] readMoved = decrypt(registry, moved, "T-42");
        System.out.println("After rewrap decrypt matches: "
                + Arrays.equals(original, readMoved));
        Arrays.fill(readMoved, (byte) 0);

        // Alter tenant metadata without a valid tag.
        EncryptedRecord tampered = new EncryptedRecord(
                moved.recordId(), "T-99",
                moved.algorithm(), moved.aadSchema(),
                moved.dataNonce(), moved.ciphertextWithTag(),
                moved.wrappedDek());
        try {
            decrypt(registry, tampered, "T-99");
            throw new AssertionError("Tampering accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Tampering rejected by AEAD");
        }

        // Only after all dependencies migrate can the old key
        // be decommissioned per policy.
        registry.removeVersion("kek-v1"); // Fake, not real destruction.
        try {
            decrypt(registry, old, "T-42");
            throw new AssertionError("Missing key accepted");
        } catch (IllegalStateException expected) {
            System.out.println("Old version unavailable, as expected");
        }

        byte[] finalRead = decrypt(registry, moved, "T-42");
        System.out.println("Migrated record readable: "
                + Arrays.equals(original, finalRead));
        Arrays.fill(finalRead, (byte) 0);
        Arrays.fill(original, (byte) 0);
    }
}
```

### 9.1. Expected Output

```text
Active write KEK: kek-v2
Old record KEK: kek-v1
Legacy decrypt matches: true
Data ciphertext unchanged: true
After rewrap decrypt matches: true
Tampering rejected by AEAD
Old version unavailable, as expected
Migrated record readable: true
```

Key takeaways:

- Post-rotation, **new writes choose v2**, while old records still reference **v1**.
- While v1 stays available, old records still decrypt; no need to try the new key.
- **Rewrapping with v2** creates a new wrapped DEK, preserving data ciphertext and data nonce.
- Once v1 becomes unavailable, unmigrated records **cannot open**; records rewrapped to v2 remain readable.
- Altering tenant metadata without a valid tag is rejected, **returning no plaintext**.

### 9.2. Security and Operational Limitations of the Demo

1. **Raw KEK sits in a Java Map** solely to demonstrate key versioning; production needs KMS/HSM key handles, IAM, auditing, policies, quotas, and provider backup mechanisms.
2. Wrapped DEK here is encrypted using **AES-GCM under the KEK**, not representing all wrapping standards like AES-KW/AES-KWP or KMS-proprietary encrypted data-key formats.
3. **Wrap nonces must also be unique under the same KEK.** For a KEK wrapping vast numbers of DEKs, choose proper schemes/nonce budgets and consider evaluated KMS key-wrap APIs. The demo's random 96-bit nonces do not prove safety at unlimited scale.
4. `FakeKekRegistry` lacks effective permissions, real key states, region/tenant policies, storage durability, concurrency, or key destruction.
5. Java `record` types containing `byte[]` are mutable; production must guard against **mutable aliases, unsafe deserialization, and tampered metadata** via validation/defensive copies.
6. `SecretKeySpec` and providers may copy key bytes. `Arrays.fill` wipes only buffers we own, without guaranteeing all copies leave the heap.
7. `authorizedTenant` is assumed trusted in the demo. In production, source it from **authenticated identity + server-side object authorization**.
8. The demo does not handle crashes between **rewrap and database commit**, backups, outbox, idempotency, parallel migrations, or rollbacks.
9. No access-control integration tests. **Never deploy this code as production key management** without implementing full threat modeling and provider APIs.

## 10. Tests Required for Versioned Decryption

Real systems need **integration tests** exercising real key versions and permissions in a test environment, not just logic unit tests.

| Scenario | Expected Result |
|---|---|
| Encrypt under v1, rotate active to v2, then decrypt v1 record | **Succeeds** if policy permits legacy decryption |
| Encrypt new record under v2 | Metadata must record **actual v2**, not an ambiguous alias |
| Remove v1 mapping while dependent records remain | **Controlled failure**, monitored; no fallback trying other keys |
| Swap `wrappingKeyRef` to an arbitrary key ID | **Rejected** by mapping/AEAD/encryption context |
| Tenant A reads tenant B's record | **Rejected prior to KMS** |
| Alter data nonce or ciphertext/tag | AEAD authentication error; **no plaintext returned** |
| Alter AAD schema or record ID | Authentication fails or schema rejected |
| Rewrap v1 → v2, keeping data ciphertext | Decrypt returns **identical plaintext**, data ciphertext unchanged |
| Re-encrypt DEK v1 → DEK v2 | New ciphertext/tag and metadata, unchanged business content |
| Retired v1 blocked from new encrypt yet open for old decrypt | **Matches policy**, if provider/key object supports this usage path |
| Disabled/destroyed v1 | Dependent record decrypt **cannot succeed** unless copy/recovery path exists |
| KMS/registry unavailable | Controlled failure; never open permissions or fall back to out-of-policy config keys |
| Retry migration on same record | Does not produce conflicting wraps or overwrite newer versions |
| Two workers concurrently rewrap one record | CAS/transaction catches race, no metadata loss |
| Restore old backup | Version/key dependencies intact; active pointer not overwritten wrongly |

### 10.1. Test Fixtures Must Retain Historical Ciphertexts

A test suite can store **encrypted test fixtures** (containing non-sensitive dummy data) generated under v1, v2, and older schemas. Whenever code/SDK/KMS changes, re-run fixtures to verify historical decryption remains intact.

**Never store raw production keys inside a repository for tests.** Test keys belong in controlled isolated environments; for provider-managed encrypted blobs, keep matching test key objects or evaluated mock fixtures.

### 10.2. Positive Tests Are Not Enough

Successfully decrypting a v1 record does not prove tenant B cannot access it. Add **negative tests** for identity, object ownership, key policies, AAD mismatches, key ID tampering, and secret leakage in logs.

## 11. KMS/HSM Decrypt API: Who Selects Key Material Version?

An important architectural factor is how **provider responsibilities** and **application responsibilities** differ by KMS type.

### 11.1. When the Provider Holds Key Versions Inside One Logical Key

In **provider-managed rotation**, the system may store only the **encrypted data key blob** returned by `GenerateDataKey`/`Encrypt`. Post-rotation, the provider retains old material inside the logical key and automatically selects the right material when decrypting historical blobs.

That **does not mean**:

- The application can skip record/tenant authorization.
- Every KMS can decrypt using a completely different new key ID.
- Keys still decrypt when **disabled, deleted, inaccessible, or revoked**.
- Provider blobs may be manually parsed or edited.
- Automatic rotation means **re-encrypting stored data**.

If an API omits a `keyVersion` parameter, that is likely because the **ciphertext format/protocol embeds internal metadata**—not because key versions do not matter. Inventory and retention still need to track dependencies at the logical key level.

### 11.2. When the Application Manages Separate Versions

In a model where each rotation creates a distinct key resource:

```text
CURRENT_FOR_NEW_WRAP = KMS key-2026-v3

Record A:
  wrappingKeyRef = KMS key-2024-v1

Record B:
  wrappingKeyRef = KMS key-2025-v2

Record C:
  wrappingKeyRef = KMS key-2026-v3
```

The application or registry must route A→v1, B→v2, C→v3; KMS/HSM checks that the principal may Unwrap/Decrypt on each key. Before retiring an old key resource, know which records still depend on it.

### 11.3. When Using an HSM Directly

An HSM can expose **key handles** with non-extractable attributes and Unwrap/Decrypt APIs. Whether a handle exists and works across rotations depends on **partitions, backup/restore, key states, and key usage attributes**.

Never save a volatile HSM session handle as a **permanent ciphertext identifier** if handles are unstable across restarts/DR; use a recoverable provider key identifier/label/UUID or registry mapping. **Never treat a mutable label name as cryptographic identity if labels can be reassigned.**

### 11.4. Questions to Answer When Integrating a Provider

| Question | Why It Matters? |
|---|---|
| Does the encrypted DEK blob **self-describe the key**? | Determines whether records need explicit key ID/version |
| Does automatic rotation retain old material for decryption? | Assesses backward compatibility |
| Does disabling/deletion affect **all material versions** or only a specific version? | Prevents data loss |
| What **encryption context** does KMS support? | Required for storing/reconstructing AAD and IAM conditions |
| At what level does the API check tenant/object? | Supplements KMS with object authorization |
| Is there **ReEncrypt/rewrap** without returning plaintext DEKs to the app? | Cuts DEK exposure during migration |
| Can keys be restored across regions/accounts? | Enables valid DR |
| Are public/recipient key versions addressed by immutable ID? | Prevents picking the wrong private key in asymmetric envelopes |

Document answers in a **decision record** and test API contracts prior to production. Never guess behavior solely from a UI toggle labeled "rotation."

## 12. Cryptoperiod: `new-use` and `legacy-decrypt` Are Two Distinct Windows

Key lifecycle management separates:

- **Originator-use period:** window when creating new ciphertexts or wrapping new DEKs is allowed.
- **Recipient-use period:** window when opening existing ciphertexts/wrapped DEKs remains allowed.

A KEK stopped from new-use may still be required to decrypt historical data.

| Logical State | Wrap New DEKs | Unwrap Old DEKs | Things to Watch |
|---|---|---|---|
| `PRE_ACTIVE` | No | Usually no | Readiness checks underway |
| `ACTIVE` | Per permissions | Per permissions | Algorithm/tenant/quota limits |
| `RETIRED_NEW_USE` | No | Potentially yes | Retention and dependency tracking |
| `SUSPENDED` | No | Potentially blocked | Determine reason: incident, ops, suspected leak |
| `COMPROMISED` | No | Only if incident plan permits/monitors | Do not blindly re-enable just to maintain uptime |
| `DESTROY_PENDING` | No | Provider/policy dependent | Never start while dependencies remain |
| `DESTROYED` | No | No | Potentially irreversible data loss |

**These are business states**, not universal KMS enums. If calling `DisableKey` makes KMS refuse all `Decrypt` calls, you cannot achieve "decrypt-only" merely via a database flag in your registry. Enforce it separately or use an appropriate provider capability.

### 12.1. Measure Key Age on the Right Object

A logical key object might have been created in 2023 while a new material version was generated in 2026. An imported KEK might have a resource created yesterday whose underlying material was generated years ago. Therefore:

- Distinguish **key object `createdAt`**, **material `generatedAt`**, **`importedAt`**, **`activatedAt`**.
- A v1 record must still map to **v1 material** even after internal object rotation.
- Never compute cryptoperiod solely from when an alias was repointed.
- When original generation time is missing, mark **UNKNOWN** and review—never treat age as 0.

### 12.2. Before Destroying a Key Version

Minimum prerequisites:

1. Inventory identifies key ID/version and **data scope**.
2. No wrapped DEKs/ciphertexts/backups require that version, or retention permits losing decryptability per approved decision.
3. Migration/rewrap has been verified **end-to-end**, not merely counting successful jobs.
4. Negative tests and restore drills from matching backups pass.
5. Owner/security approver signs off on plan and impact.
6. Post-destruction, record full audit/tombstone; never erase key inventory history to hide dependencies.

Especially for a **KEK protecting many DEKs**, hasty deletion can lock out millions of records even though every data ciphertext remains intact.

## 13. Rewrap: Moving the DEK Wrapper to a New KEK Version

**Rewrap** takes a DEK protected under an old KEK and produces a new wrapped DEK under a new KEK, **without necessarily decrypting and re-encrypting the data content**.

```mermaid
sequenceDiagram
    participant M as Migration worker
    participant DB as Encrypted record DB
    participant K as KMS/HSM
    M->>DB: Read record with wrappedDEK under KEK-v1
    DB-->>M: record + oldKeyRef + recordVersion
    M->>K: Rewrap/Decrypt old DEK with context v1
    K-->>M: Authorized DEK handling (provider-specific)
    M->>K: Wrap same DEK under KEK-v2 with context v2
    K-->>M: new wrappedDEK + new keyRef
    M->>DB: CAS update wrappedDEK/keyRef, preserve data ciphertext
    DB-->>M: Success or version conflict
    M->>M: Verify new unwrap/decrypt with authorized test
```

With APIs supporting direct encrypted-data-key migration inside the provider, **plaintext DEKs need not cross into the application**. Otherwise, migration workers may handle plaintext DEKs briefly under approved permissions; harden memory/logs/hosts, restrict principals, and apply extra controls.

### 13.1. Rewrap Is Not Renaming the Version

Wrong:

```sql
-- ANTI-PATTERN: metadata changed while DEK ciphertext stayed unchanged.
UPDATE encrypted_record
SET wrapping_key_ref = 'kek-v2'
WHERE wrapping_key_ref = 'kek-v1';
```

Correct semantics mean **producing a fresh wrapped DEK** and swapping both `wrappedDEK` and `wrappingKeyRef` **atomically**, after valid unwrap/wrap and verification.

### 13.2. Safe Migration Workflow

1. **Inventory:** list records using KEK-v1 by immutable reference.
2. **Approval:** confirm scope, tenant, environment, key versions, permissions, and rollback.
3. **Read:** fetch record along with `recordVersion` and AAD/context metadata.
4. **Resolve:** verify v1 retains legacy unwrap rights and v2 permits new wraps.
5. **Transform:** rewrap using the right API; keep data ciphertext intact if design permits.
6. **Verify:** check the new wrapped DEK opens and data ciphertext decrypts under it; use bounded real-data tests appropriately.
7. **Commit:** replace `wrappedDEK/keyRef/wrapMetadata` via **transaction/CAS** to prevent partial updates.
8. **Audit:** record old/new key refs, record ID/reference, policy/operation IDs, outcome; never log DEK bytes.
9. **Reconcile:** count remaining v1 records and check backups, DR, and delayed writes.
10. **Retire:** stop legacy decrypt/destroy v1 only once all criteria pass.

### 13.3. Concurrency and Idempotency

If two workers rewrap concurrently:

```text
Worker A:
  Read record revision 17; keyRef v1.
  Rewrap DEK to v2; CAS update expected revision 17.
  Success -> revision 18.

Worker B:
  Also read revision 17.
  CAS expected revision 17 -> FAIL_CONFLICT.
  Re-read revision 18; verify already migrated.
```

Never let Worker B overwrite the newer wrapped DEK with a stale snapshot. Some KMS APIs produce **non-deterministic ciphertext bytes** due to random nonces, so idempotency does not require identical wrapped byte sequences. What matters is **the same DEK material, right key version/context, and consistent final state**.

### 13.4. Verifying a Rewrap

Checking `newKeyRef == v2` is not enough. Confirm:

- Wrapped DEK v2 genuinely decrypts/unwraps under KEK-v2.
- The unwrapped raw DEK matches the material protecting the ciphertext.
- Data AEAD tag verifies cleanly with the original nonce/AAD.
- The record's tenant/object/purpose were not altered illegally.
- If v1 must stay briefly for controlled rollback, ensure no unintended permissions remain open.

For sensitive data, **verifying full plaintext** needs authorization and secure memory handling; use approved sample verification + cryptographic checks rather than dumping all plaintext solely to validate migration.

## 14. Re-Encrypt: When the DEK or Data Ciphertext Must Change

**Re-encrypt** differs from rewrap: changing the DEK or data encryption scheme typically requires **decrypting and re-encrypting the data**.

| Activity | DEK Material | KEK/Wrapped DEK | Data Ciphertext/Nonce/Tag |
|---|---|---|---|
| Switch active KEK alias for new writes | Old unchanged on old records | Old wrapped DEKs untouched | Unchanged |
| Rewrap DEK under new KEK | **Unchanged** | New wrapper generated, keyRef updated | May stay **unchanged** |
| Re-encrypt under new DEK | **Changed** | Needs matching new wrapped DEK | **Changes** ciphertext/nonce/tag |
| Change data schema while keeping DEK | May stay | Does not necessarily change | Usually needs re-encrypt if AAD/format shifts |
| Switch algorithm or AEAD mode | Per scheme/review | May change | Requires new ciphertext and format |

### 14.1. When Is Rewrap Insufficient?

- Plaintext DEK **was exposed**, not just the KEK.
- **AES-GCM nonce reuse** occurred under the same DEK.
- DEK has weak entropy or the scheme/algorithm is deprecated.
- Data needs separation across tenants/security domains and old key material was too broad.
- Ciphertext AAD must change per a new schema and cannot preserve the old tag.

If the **KEK leaked**, merely rewrapping the same DEK to a new KEK **does not guarantee** the DEK stayed secret: an attacker holding the wrapped DEK and old KEK copy could have unwrapped it earlier or still unwrap stolen ciphertexts. Assess **potential historical DEK/data exposure** and re-encrypt with new DEKs when warranted.

### 14.2. Re-Encryption Must Preserve Business Semantics

Proper record re-encryption must:

- Decrypt the old version using exact DEK/AAD/nonce/tag and authorization.
- Generate fresh DEK and nonce per policy.
- Re-encrypt the exact authorized plaintext/canonical representation.
- Persist ciphertext, tag, wrapped DEK, key references, schema, and revision atomically.
- Verify round-trip and prevent lost updates from concurrent writes.
- Update inventory, backup/DR, and audits so old keys stay until dependencies clear.

For systems handling live write traffic during migration, use **dual-read, controlled writes, versioned record updates, or transactional strategies**; never re-encrypt a stale snapshot and overwrite fresh business updates.

## 15. Multi-Tenant: Right Key Version with Wrong Tenant Permission Is Still an Incident

Suppose tenants A and B are protected under the same logical KEK (valid under certain threat models). A KMS principal having `Decrypt` on that KEK never implies user A may read B's ciphertext.

### 15.1. Three Independent Conditions

A read path requires:

1. **Caller authorization:** is the user/workload permitted on the record belonging to tenant B?
2. **Key usage permission:** is the service permitted to Unwrap/Decrypt for that key ID/purpose/tenant?
3. **Cryptographic integrity:** do wrapped DEK and data ciphertext match the right key/nonce/AAD/tag?

Each layer solves a distinct concern. Without (1), an attacker can use the application's KMS access as a **decryption oracle**.

### 15.2. Binding Record and `keyRef`

Example policy:

```yaml
# Illustrative config, not cloud KMS policy syntax.
tenantId: "T-42"
purpose: "orders-data-encryption"
allowedKeyReferences:
  - "orders/T-42/kek-v1"
  - "orders/T-42/kek-v2"
activeForNewWrap: "orders/T-42/kek-v2"
legacyDecrypt:
  - keyRef: "orders/T-42/kek-v1"
    allowed: true
    requiresObjectAuthorization: true
  - keyRef: "orders/T-42/kek-v2"
    allowed: true
    requiresObjectAuthorization: true
onUnknownKeyRef: "DENY_AND_ALERT"
onTenantMismatch: "DENY_AND_ALERT"
```

Tenant and `allowedKeyReferences` must be **derived/checked from trusted identity and registry**, never accepted verbatim from request JSON. If KMS supports context-based conditions, enforce context too—without treating it as sufficient when callers can pick any context.

### 15.3. Key Sharing and Blast Radius

Sharing one KEK across multiple tenants can work if strict policies satisfy the threat model. Still:

- One principal holding `Decrypt` on a shared KEK impacts multiple tenants.
- Key compromise forces broad rewrap/re-encryption.
- Revoking or destroying the KEK impacts every tenant with wrapped DEKs.

Isolating KEKs per tenant/project/environment shrinks blast radius while raising key counts, quotas, cost, and operational overhead. **Base the choice on risk modeling, not dogma.**

## 16. Distributed Systems: Caches, Epochs, and Metadata Across Nodes

In multi-pod/multi-region systems, a rotation creates a transition window:

```text
Node A: write selector = KEK-v3 (epoch 13)
Node B: write selector = KEK-v2 (epoch 12, cache not refreshed yet)

Record X: actually wrapped with KEK-v3
Record Y: actually wrapped with KEK-v2

Readers later must select the right version from X/Y,
not use the reader's own "current epoch."
```

### 16.1. Key Rules

- **Writers** pick the active key per policy and write **actual `keyRef`/version** alongside wrapped DEK in the **same logical transaction**.
- **Readers** use record/registry metadata to resolve historical keys, independent of current writer caches.
- Key registry caches need **TTL/version/epoch**, invalidation hooks, and revoke/disable handling.
- On suspected key compromise, stale caches must not continue **new-use** regardless of cached policy.
- Snapshots/database replication must keep `wrappedDEK` and `wrappingKeyRef` consistent.
- Never guess key versions from "current timestamp" when metadata is missing; clocks skew and rotations overlap.

### 16.2. Write Ordering and Race Conditions

During rotation:

1. Create `key-v3` and verify provider/IAM.
2. Enable new-use rights per plan.
3. Advance registry active pointer to v3 with expected epoch.
4. Writers refresh; some may still write v2 during an approved overlap window.
5. Records persist **actual version**.
6. Only once v2 new writes stop, retire v2 new-use while keeping legacy reads.

If policy dictates "from epoch 13 onward all writes must use v3," writers stuck at epoch 12 must **pause/retry** per protocol rather than silently continuing with stale keys.

### 16.3. Never Cache Raw KEKs in the Application to Cut KMS Latency

A host-side plaintext KEK cache widens exposure, breaks non-exportability, and undermines revocation. Instead:

- Use provider APIs/key handles, connection pooling, and policy-compliant batching.
- Keep temporary DEKs in-app short-lived and tightly scoped.
- Use data-key caching **only when threat model/key budget/nonce strategy** permit and total uses are tracked.
- Set explicit rate/quota and latency SLOs instead of bypassing security as a default optimization.

### 16.4. Idempotency of Decryption and Retries

Decryption is mathematically repeatable given the same ciphertext/key/nonce/AAD (unlike a **new Encrypt**), yet **permissions** can change between retries. If a key is revoked or record ownership changes, retries must not rely on indefinitely cached authorization. Combine request-level timeouts, policy-aware permission re-checks, and auditing to stop retry storms from exhausting KMS quotas.

## 17. Backup, Restore, and Multi-Region: Data Is Unreadable If Key Versions Vanish

**Ciphertext can back up cleanly yet fail to decrypt on restore** if key versions or Unwrap paths disappear—especially when the KEK sits in an account/region/HSM partition unreachable from the DR site.

### 17.1. A Backup Needs More Than Data Ciphertext

An encrypted record backup must retain:

- Ciphertext, nonce, tag, and AAD/codec schema.
- Exact **wrapped DEK bytes** and key reference/blob format.
- Record ID, tenant/owner mappings, or metadata needed to restore authorization.
- Version/algorithm registry used during encryption.
- Access to **old KEK material** per policy, including permissions, key states, and regions.
- A recovery plan for provider-managed wrapped blobs tied to a specific KMS domain.

Restoring `encrypted_records` without restoring the **key registry** or losing the KEK can leave data permanently unreadable.

### 17.2. Cross-Region Is Not Copying Key IDs

A key ID in region A does not guarantee the same material works in region B. DR options depend on provider and policy:

- Provider-managed **multi-region key/material replication** if supported and policy-compliant.
- Key material backup/restore via **approved HSM wrapping/recovery mechanisms**.
- Controlled migration rewrapping/re-encrypting data under the destination region's key.
- Calling source-region KMS during DR if availability/security policy allows (though losing region independence).

Each choice carries custody, data residency, network, quota, and permission trade-offs. **Never copy raw KEKs out of an HSM into a file for "fast DR"** if policy mandates non-exportability.

### 17.3. Restore Drills Must Test Old Records

A meaningful restore test should:

1. Stand up a DR environment with proper principals/IAM.
2. Restore **several encrypted fixtures** spanning multiple key versions and schema versions.
3. Resolve exact key references (never blindly pointing to `current`).
4. Unwrap DEK and decrypt with original AAD/nonce/tag, verifying output.
5. Test forbidden paths: wrong tenant, wrong key ref, and unauthorized principal must reject.
6. Reconcile key inventory, audits, and in-flight migrations.
7. Ensure old backups never overwrite active key pointers/registry epochs or resurrect compromised keys.

**Testing that you can create a new KMS key proves nothing about decrypting legacy data.**

### 17.4. Key Escrow and Backups Are Not a Cure-All

Raw key backups improve availability while creating **secret copies** attackers target. Organizations can use key shares/dual control/HSM-backed recovery, understanding:

- How many copies of the old key exist and who can use them?
- Can you restore the **exact material version** or only the key object name?
- Does restore preserve `decrypt/unwrap-only` attributes or require reapplying policies?
- Do key destruction plans cover backups, snapshots, and imported copies?

**Selecting the right key version on paper is useless if the underlying material was destroyed beyond recovery.**

## 18. When Keys Are Disabled, Deleted, or Compromised

Key lifecycle spans both **security** and **data availability**.

### 18.1. Key Version Unavailable

Response steps:

1. Check actual key ID/version in the record and registry.
2. Determine if the cause is policy, IAM, service endpoint, provider state, region, or lost key material.
3. Inspect KMS/HSM audits, deletion schedules, last successful decrypt, and change tickets.
4. **Never edit the record's `keyRef` to `current`** to mask the error.
5. If merely disabled and still trusted, restore **narrow legacy decrypt rights** via change/incident approval.
6. If destroyed, recover only via **valid material/backups** if possible; report potential data loss otherwise.
7. Update inventory and prevent recurrence via dependency gates.

### 18.2. KEK Compromise

Suppose an attacker obtains a copy of **raw KEK-v1**. If they also hold v1 wrapped DEKs and ciphertexts, they can unwrap DEKs and decrypt stolen data depending on scheme and collected data. **Changing IAM cannot revoke a stolen KEK copy from an attacker.**

Response actions may include:

- Blocking new-use of KEK-v1 and isolating compromised workloads.
- Creating KEK-v2 and rewrapping, **without assuming rewrap eliminates risk for already-copied v1 wrapped DEKs/ciphertexts**.
- Evaluating whether to **replace DEKs and re-encrypt** data under fresh keys, especially if DEKs may have leaked.
- Locating backups/replicas holding v1 wrapped DEKs and handling per policy.
- Auditing key uses, owner/tenant impact, and unauthorized access events.

### 18.3. DEK Compromise or Nonce Reuse

If DEK-v7 leaked, swapping the KEK protecting that same DEK-v7 does not restore DEK secrecy. If AES-GCM nonces were reused under the same DEK, confidentiality/integrity of affected ciphertexts may be broken. Typically required:

1. Halt **new Encrypts** under DEK-v7.
2. Scope affected records/nonces/ciphertexts.
3. Generate an **independent new DEK** via approved RNG/KMS.
4. Re-encrypt data under an authorized plan.
5. Restrict/retain read access to the old key per incident response and retention needs.

Decrypted plaintext from compromised data must be scrutinized before trusting it for migration: data could have been tampered with if integrity broke.

### 18.4. KMS Usage Compromised While KEK Is Non-Exportable

A compromised principal calling `Decrypt` in bulk via KMS without extracting the raw KEK is a **decryption oracle**. Assess which plaintexts or DEKs were exposed rather than declaring the event harmless just because key bytes stayed inside HSM.

Revoking IAM/grants stops future API calls, not exfiltrated plaintext. Inspect object authorization, key usage logs, and blast radius.

## 19. Asymmetric Envelope Encryption and KEMs: Private Key Versions Matter Too

Not all envelope encryption uses symmetric AES KEKs. A sender can encrypt/encapsulate a DEK under a **recipient's public key**:

- **RSA-OAEP:** public key encrypts an appropriately sized secret; recipient decrypts with matching private key.
- **KEM/HPKE:** sender encapsulates a shared secret using the recipient's public key; both sides derive keys via KDF/AEAD per protocol.
- **Key agreement:** protocol key exchange, optionally using ephemeral keys for forward secrecy where appropriate.

### 19.1. Recipient Key Versions Must Be Immutable

```text
2025:
  recipient public key = recipient-key-v1
  wrapped data-key blob created for v1

2026:
  recipient public key = recipient-key-v2
  new ciphertext created for v2

Decrypt 2025 ciphertext:
  must use private key matching recipient-key-v1
  (if retained and allowed by policy).
```

Public key v2 **cannot decrypt ciphertexts encrypted for v1**. Never select a recipient private key by "latest key"—use the **authenticated key identifier / encapsulation metadata**.

### 19.2. RSA-PSS and RSA-OAEP Serve Different Purposes

An RSA private key can be configured by a provider for **Sign** or **Decrypt**, and you must never assume Decrypt rights from an RSA-PSS signing key. Match key usage, scheme/padding, IAM, and approved purpose.

Likewise, **Ed25519** is a signing scheme—never use an Ed25519 private key to decapsulate. **X25519** is key agreement and **ML-KEM** is key encapsulation; key algorithms must match the envelope protocol. Never share key material across multiple purposes without formal design and review.

### 19.3. KEM Does Not Authenticate the Sender

Anyone holding the recipient's public key can Encapsulate under a base KEM. Recipients must verify **sender/trust/protocol context** at the proper layer when sender authentication is required. Successful decapsulation alone does not reveal who created the ciphertext.

### 19.4. Forward Secrecy and Long-Term Stored Data

If a **static** private recipient key leaks in the future and an attacker recorded old ciphertexts/encapsulations, many schemes let the attacker decrypt past data. Never claim "every KEM ciphertext is forward-secret" merely because encapsulation uses randomness.

Protocols with ephemeral key agreement and authenticated key schedules can deliver **forward secrecy under defined conditions**, contrasting with **long-lived key custody needed for data at rest**. Key versioning and retention must reflect that difference.

## 20. Format Evolution: Decrypting Legacy Data When Algorithms or Schemas Change

Versioning succeeds only if future code still understands how legacy ciphertexts were built.

### 20.1. Algorithm Suite Is Part of the Format

Suppose a system initially used AES-GCM and later adopts another AEAD:

```text
record-v1:
  formatVersion = 1
  dataAlgorithm = AES-256-GCM
  tagLength = 128
  nonceLength = 96 bits
  aadSchema = orders-data-v1

record-v2:
  formatVersion = 2
  dataAlgorithm = ALLOWLISTED_NEW_AEAD
  nonce/tag rules = per new scheme
  aadSchema = orders-data-v2
```

Applications must never let an attacker-chosen algorithm string dynamically load arbitrary providers/plugins. Maintain a **per-format-version algorithm allowlist**, strict validation, and deprecation schedules for legacy formats.

### 20.2. Changing AAD Schemas and Data

If an old record has AAD `tenant + objectId`, while the new schema adds `legalRegion`, decrypting the old record still requires AAD v1. Blindly feeding AAD v2 to every record breaks the GCM tag.

To migrate safely:

- Keep legacy schema parsers/canonical encoders throughout the support window.
- Decrypt only under **valid format metadata**.
- Once decrypted and authorized, optionally **re-encrypt** into format v2.
- If only rewrapping KEK without altering data AAD, data ciphertext can stay unchanged.
- Never remove legacy schema decoders while ciphertexts/backups still rely on them.

### 20.3. Key Version and Format Version Need Separate Namespaces

```text
dataCipherFormatVersion = 2
wrappingCipherFormatVersion = 1
wrappingKeyVersion = "kek-2026-v4"
dataKeyGeneration = "dek-order-87310"
registryEpoch = 47
```

A single overloaded `version: 2` field loses meaning and breaks when only one component changes. Schemas must separate **algorithm, serialization, material identity, lifecycle, and routing**.

## 21. Secure Decrypt APIs: Never Let Callers Choose Arbitrary KEKs

A flawed API design:

```text
POST /decrypt
{
  "kekVersion": "any-key",
  "ciphertext": "...",
  "tenantId": "caller-chooses"
}
```

If the backend executes this with a broadly privileged KMS principal, it risks becoming an **arbitrary decryption service**.

A safer API takes a **resource ID**:

```text
GET /orders/{orderId}

1) Authenticate caller.
2) Authorize caller's access to orderId.
3) Load encrypted record and trusted metadata.
4) Resolve keyRef through server-owned key registry/policy.
5) Decrypt wrapped DEK through the authorized KMS/HSM path.
6) AEAD decrypt data with original nonce/AAD.
7) Return only fields permitted to caller.
```

### 21.1. Database Metadata Also Needs Validation

Databases can receive bad writes or attacker tampering via a compromised app. Never treat a DB `keyRef` as an **IAM grant**. Before calling KMS, check record identity, tenant, algorithm, key mapping, and policy.

Even though AAD checks metadata post-decrypt, **authorization must come first** to prevent calling KMS on unauthorized records. AEAD is an added integrity layer, not a replacement for access control.

### 21.2. Avoid Error-Message Oracles

Do not return overly distinct external messages such as:

- "KEK-v2 exists, but you lack permission."
- "KEK-v99 does not exist."
- "Wrapped DEK succeeded, but data tag failed."

if those differences let attackers probe keys/records. Return a generic `DECRYPT_UNAVAILABLE` externally while logging granular reason codes in protected internal audits. Apply rate/quota limits and monitor repeated errors.

### 21.3. Never Let the Decrypter "Auto-Repair" Ciphertext

If decryption fails, never automatically:

- Switch `keyRef` to `current`.
- Skip tag verification.
- Drop AAD or alter tenant ID.
- Allow uncontrolled algorithm fallbacks.
- Overwrite the encrypted record to "retry."

**Investigate** first; if corrupted metadata genuinely needs correction, run an approved correction/migration backed by **evidence of the true key/version**.

## 22. Auditing and Monitoring by Key Version

Useful audits answer **who decrypted which record, using which key reference/version, and with what outcome**, without recording secrets.

Example:

```json
{
  "eventType": "ENVELOPE_DECRYPT_DECISION",
  "timestamp": "2026-11-28T09:30:00Z",
  "requestId": "req-9261",
  "callerIdentity": "orders-reader-prod",
  "tenantId": "T-42",
  "recordReference": "order-87310",
  "operation": "UNWRAP_DEK_AND_DECRYPT_DATA",
  "wrappingKeyRef": "orders/kek-v2",
  "dataCipherFormatVersion": 1,
  "keyPolicyVersion": "orders-key-policy-v7",
  "authorizationDecision": "ALLOW",
  "kmsRequestId": "kms-request-1182",
  "result": "SUCCESS",
  "rawDekLogged": false
}
```

This is an illustrative structure, not a vendor log format. Metadata like object ID/tenant can still be sensitive, so audit logs require **read access control, retention, and integrity protection**.

### 22.1. Critical Monitoring Signals

| Signal | What to Investigate |
|---|---|
| Surge in Decrypt/Unwrap on retired KEK | Legitimate legacy batch or abuse of old key? |
| Key version not found | Migration/registry drift, key deletion, wrong region |
| `AccessDenied` post-cutover | Unsynchronized IAM grants or versioned policies |
| AEAD bad tag spike on one schema | Codec/AAD migration bug, tampered ciphertext, or wrong DEK |
| New records still using retired KEK | Stale writer cache or direct bypass |
| Record count on KEK-v1 not decreasing | Stalled rewrap worker, failed jobs, or unmigrated backups |
| Old key version nearing deletion with remaining dependencies | Risk of data loss |
| Key usage from unfamiliar principal or tenant | Decryption oracle/IAM misconfiguration |
| Latency or KMS quota spike | Rewrap batch, retry storm, or workload abuse |
| Lack of correlation between app authz and KMS Decrypt | Direct bypass calls or missing audit links |

### 22.2. Never Equate "Zero Errors" with Security

When decryption succeeds for an unauthorized caller, **zero cryptographic errors** occur. Monitor object authorization and IAM too. Once a raw DEK leaves KMS, an attacker can use it outside KMS APIs invisibly; KMS audits **do not cover the full lifetime of a DEK**.

### 22.3. Dependency Metrics for Destruction Decisions

Track:

- Live record counts by **wrapping key version**.
- Backup/snapshot counts still referencing key versions.
- Rewrap/re-encrypt progress and verified completion ratios.
- Keys with zero new writes yet ongoing legacy read traffic.
- Key owners and retention deadlines.

Do not count only rows in the primary database; delayed queues, archives, object storage, and DR snapshots may also hold old wrapped DEKs.

## 23. Case Study: Rotating an Invoice System KEK While Reading Legacy Records

An e-invoicing platform stores records for years:

- Data ciphertexts use **per-invoice DEKs** and AES-GCM.
- DEKs are wrapped by a **KMS KEK**.
- The organization creates a new key resource on each manual rotation.
- Every invoice stores **wrapped DEK, KEK key ID, data nonce, tag, AAD schema, and tenant**.

### 23.1. Timeline

| Illustrative Date | Event | Resulting Metadata |
|---|---|---|
| 2025-01-15 | KEK-v1 active, invoice A created | Invoice A → wrapped DEK under KEK-v1 |
| 2025-07-15 | Rotate to KEK-v2 | New writes → v2; invoice A stays v1 |
| 2026-01-15 | Rotate to KEK-v3 | New writes → v3; invoice A stays v1 if unrewrapped |
| 2026-11-28 | Customer reads invoice A | Resolver needs v1, unless migrated |
| After 2026-11-28 | Migration rewraps A from v1 to v3 | Wrapped DEK/keyRef moves to v3; data ciphertext preserved |

Wrong simplification:

```java
// ANTI-PATTERN: using current key for historical data.
String version = registry.activeWrappingKeyVersion();
byte[] rawDek = kms.unwrap(version, record.wrappedDek());
```

Proper concept:

```java
// PSEUDOCODE: kms/registry interfaces are illustrative logic.
String keyRef = record.wrappingKeyRef();
keyRegistry.assertLegacyReadAllowed(
        keyRef, authenticatedTenant, record.purpose());
byte[] rawDek = kms.unwrap(
        keyRef, record.wrappedDek(), originalEncryptionContext);
```

With a provider-managed self-resolving encrypted data-key blob, the application might omit `keyRef` on the API call. Still, policy must verify the blob belongs to the **right tenant/purpose, right resource, and right KMS domain**, while tracking which logical keys must remain retained.

### 23.2. Bug After the Third Rotation

A developer refactored the read path:

```text
Old implementation: resolve wrappingKeyRef from record
New implementation: always use alias/invoice-kek-current
```

Canary tests checked only newly created invoices (v3), so all passed. Post-deploy, reading 2025 invoices failed. The triage team assumed data was corrupted and considered mass-updating `keyRef=v3` across millions of rows—a dangerous mistake because **no DEKs had actually been rewrapped**.

### 23.3. Proper Remediation

1. Test a KEK-v1 encrypted fixture using exact metadata/AAD.
2. Confirm KEK-v1 remains in **legacy decrypt** state and the principal holds access.
3. Restore the version-based resolver and halt any arbitrary `keyRef` overwrites.
4. Add regression tests covering v1/v2/v3 data and key selection.
5. Check change tickets/usage policy to confirm v1 may remain enabled for decryption.
6. Plan a rewrap migration if retiring v1 is desired, using CAS, backups, and verification.
7. Schedule v1 destruction only after inventory proves zero dependencies.

### 23.4. Expected Outcome

- Historical data is read using the **originally used key reference** or compatible provider mechanism.
- New writes continue under KEK-v3.
- Key-v1 stays governed, audited, and tightly scoped.
- Migration builds new wrapped DEKs **before** removing the old key.
- No wildcard `Decrypt` grants added during the incident.

## 24. Case Study: Deleting KEK-v1 While Backups Still Hold DEKs

Suppose all live records have been rewrapped to KEK-v2. Dashboards show:

```text
Live database:
  records with KEK-v1 = 0
  records with KEK-v2 = 4,200,000
```

An operator schedules KEK-v1 for deletion. However, the system maintains **90-day backups** and uninspected snapshots containing wrapped DEKs bound to KEK-v1.

### 24.1. Consequence When Restoring an Old Snapshot

During a recovery event, the database restores from a 60-day-old snapshot. A record contains:

```json
{
  "recordId": "invoice-legacy-074",
  "wrappingKeyRef": "kek-v1",
  "wrappedDekB64": "<encrypted-key-from-backup>",
  "dataCiphertextB64": "<encrypted-invoice-from-backup>"
}
```

If KEK-v1 was destroyed with no recovery path, that record becomes **undecryptable**, even though key-v2 works and the database restore succeeded.

### 24.2. Pre-Destruction Safeguards

| Item | Verification Required |
|---|---|
| **Live DB** | Zero wrapped DEKs remaining under v1 |
| **Object storage** | Zero objects/archives/vectors still referencing v1 |
| **Backups/snapshots** | Migrated or permitted by retention to expire; restore tested |
| **Queues/delayed jobs** | Zero lingering writes/retries producing v1 wrapped DEKs |
| **DR region** | Legacy decryption capability intact where required |
| **Key shares/imported copies** | Status and destruction policies clear |
| **Owners/approvals** | Sign-off acknowledging loss of decryptability on expired data |

**Counting 0 active rows does not prove 0 dependencies.** Key inventory must span the full data storage lifecycle.

### 24.3. If a Key Was Truly Deleted

First check **provider deletion semantics:** is the key pending deletion or already destroyed? Can deletion be canceled per policy? If not yet destroyed and uncompromised, restoring status after approval can save the data.

If material is already destroyed:

- Check approved backup/key-recovery mechanisms; never try reconstructing from random bytes.
- Never rewrite `wrappingKeyRef` to v2 expecting tags to pass.
- Assess unreadable data scope and retention/business continuity obligations.
- Document recovery limits, evidence, and accountability.

**No algorithm can properly decrypt AEAD ciphertext once the DEK and every DEK recovery path are gone**, barring outside-design security flaws you must never rely upon.

## 25. Runbook: Reading Encrypted Records Across Multiple Rotation Cycles

A solid runbook spans **preparation, authorization, read path, error handling, migration, and destruction**.

### Phase A — Preparing the Key Version Model

1. Determine the provider model: **auto-rotation inside one logical key** vs. **separate key resources**.
2. Define immutable metadata saved per ciphertext record: `keyRef`/blob, wrapped DEK, nonce, tag, algorithm, and AAD/schema.
3. Define which version/alias serves **new writes** and which remain for **legacy reads**.
4. Establish a key registry tracking owner, purpose, tenant, environment, material provenance, and lifecycle.
5. Design key selection by explicit version or KMS ciphertext metadata, never current wall-clock time.
6. Ensure `Decrypt/Unwrap` permissions are no broader than object authorization and key usage policies.

### Phase B — Normal Read/Decrypt

7. Authenticate caller/workload via trusted identity.
8. Authorize user/tenant on the **specific record ID**.
9. Load ciphertext record and check schema/size/encoding allowlists.
10. Resolve exact key version or provider-managed encrypted blob per policy.
11. Unwrap DEK with original wrapping context via KMS/HSM.
12. AEAD decrypt using the **record's nonce, tag, AAD, and algorithm**.
13. Return authorized fields only; never expose raw DEK/KEK.
14. Log non-secret audits/metrics: key version, principal, request ID, and outcome.

### Phase C — Error Handling

15. On key version unavailable: check provider state, region, policy, registry, and deletion logs.
16. On `AccessDenied`: verify exact role/action/`keyRef`; never grant IAM wildcards.
17. On bad tag: halt output, never skip AAD, never fall back to weak schemes.
18. On suspicious `keyRef`: check tenant/purpose mapping and preserve evidence.
19. On outage errors: bounded backoff retries/rate limits per policy; never cache raw KEK out of policy.
20. On compromised key: trigger incident response instead of casually re-enabling legacy decrypt.

### Phase D — Migration / Rewrap

21. Enumerate records/DEKs depending on v1 across **inventory, backups, queues, and archives**.
22. Create and validate KEK-v2/v3; grant minimal migration permissions.
23. Rewrap DEKs or re-encrypt data per **threat model** and compromise type.
24. Commit **`wrappedDEK/keyRef`** atomically with version check/CAS.
25. Verify via read path, audit state, and avoid overwriting concurrent record updates.
26. Reconcile remaining dependencies; handle retries/idempotency.

### Phase E — Retire/Destroy

27. Block old keys from new wraps; confirm no stale writers linger.
28. Retain legacy decrypt across retention; never disable if provider blocks all decryption prematurely.
29. Run DR/restore tests on fixtures spanning multiple key versions.
30. Owner/security approvers confirm zero remaining dependencies prior to deletion.
31. Destroy material per policy, record tombstones/audits, and verify provider state.

### 25.1. When Is a Migration Complete?

**Migration is not complete** merely because all jobs returned success. Verify:

- Both new and old records hold accurate metadata/key versions.
- Zero wrapped DEKs or ciphertexts still require the old version in any retained store.
- Zero delayed writers produce data under the old version out of policy.
- Historical fixture decrypt/verify passes in DR.
- KMS key policies and registries reflect proper effective permissions.
- All failures, retries, partial commits, and backup retentions are resolved.
- Approvals and audits authorize retirement/destruction.

### 25.2. Migration Stop Conditions

Halt or quarantine when:

- Actual wrapped DEK version cannot be determined.
- KMS returns authentication failures or conflicting key metadata.
- Data AEAD tag fails even though unwrap appeared to succeed.
- Object ownership/tenant mismatches.
- Persistent CAS conflicts or suspected lost updates.
- KMS quotas/backoffs or rate limits degrade live traffic.
- A key is suspected compromised, invalidating the normal plan.

Never mark failed records as "migrated" just to hit 100% on a dashboard.

## 26. Anti-Patterns in Key-Versioned Decryption

| Anti-Pattern | Risk | Right Practice |
|---|---|---|
| Always using `currentKey` to decrypt old records | Fails to open historical key versions | Resolve from record or provider ciphertext format |
| Storing mutable alias without actual key reference | Loses which material was used | Immutable key ID/version or self-describing blob |
| One `version` field for DEK, KEK, format, and alias | Confusion during migration | Separate version fields per entity/scheme |
| Trying v5 → v4 → v3 sequentially on decrypt failure | Oracle, latency, unclear audit, permission bypass | Exact resolution + explicit errors |
| Changing only `wrappingKeyRef` to v2 | Wrapped DEK remains under v1 | Genuinely rewrap and commit atomically |
| Writing key ID from active alias after encryption | May mismatch actual key due to rotation/caching | Persist the actual `keyRef` returned/used |
| Putting KEK version in data AAD then rewrapping without re-encrypting | AEAD tag fails | Separate data AAD from wrap-only metadata |
| Dropping legacy AAD schemas | Historical records undecryptable | Versioned canonical AAD encoding |
| Skipping AES-GCM tag checks for broken legacy records | Integrity loss, untrusted plaintext | Fail closed and investigate root cause |
| Accepting unverified client-supplied `keyRef` | Cross-tenant decryption oracle | Server-side registry and resource authorization |
| Granting read services blanket prod KMS Decrypt | Single compromised principal reads everything | Least privilege + object authorization |
| Rotating KEK and immediately destroying old key | Live/backups still hold old wrapped DEKs | Inventory, rewrap/retention, and restore tests |
| Rotating KEK to remediate an exposed DEK | Old raw DEK remains dangerous | Replace DEK and re-encrypt per incident |
| Retrying migration without CAS | Lost updates/mismatch between `keyRef` and wrapped DEK | Transactions + idempotency |
| Caching raw KEKs in every pod | Breaks security boundary, hard to revoke | Use key handles and KMS/HSM APIs |
| Checking only live DB prior to destruction | Backups/queues/DR still hold dependencies | Full-storage dependency graph |
| Treating `providerKeyCreatedAt` as original material birth date | Wrong key age on import/rotation | Track KeyGen/import/material versions |
| Changing recipient public key and expecting new private key to read old ciphertexts | Asymmetric keypair mismatch | Retain right recipient key versions |
| Auditing KMS success without checking user rights | Cryptographically valid yet unauthorized read | Correlate app auth with KMS usage |
| Granting `kms:*` on provider `AccessDenied` | Expands blast radius and data loss risk | Fix exact role/action/`keyRef` |
| No legacy version test fixtures | Regressions caught only post-prod deploy | Controlled multi-version test suite |
| Restoring old snapshot and overwriting current registry pointer | Resurrects retired/compromised keys | Reconcile epochs/states and verify DR |

## 27. Checklist for Designing and Operating Key-Versioned Decryption

**A. Key Hierarchy Design**

- [ ] Clearly identify **which DEKs encrypt data, which KEKs wrap DEKs**, key IDs, and version semantics.
- [ ] Distinguish logical key ID, material version, alias/current pointer, and data cipher format version.
- [ ] Verify whether the provider **auto-resolves old material inside ciphertext** or needs explicit key resources/versions.
- [ ] Record key provenance, key owner, purpose, environment, tenant, and cryptoperiod.
- [ ] Never store raw DEK/KEK/private keys alongside encrypted records.
- [ ] Keep key generation/import timestamps separate from resource creation/activation dates.

**B. Encrypted Record Metadata**

- [ ] Store intact wrapped DEK and required key reference/blob metadata.
- [ ] Store data nonce, ciphertext/tag, AEAD algorithm, and AAD/serialization version.
- [ ] On encryption, save the **actual key version** used, rather than reading the current alias afterward.
- [ ] Data AAD binds tenant/record/purpose appropriately and remains stable if rewrap is needed.
- [ ] Wrap AAD/encryption context is saved or reconstructed accurately with its own scheme version.
- [ ] Canonical encoding, size bounds, length-prefixed context, and algorithm allowlists are enforced.

**C. Read/Decrypt Path**

- [ ] Authenticate caller and authorize **object/tenant prior to KMS/HSM**.
- [ ] Disallow callers from picking `keyRef` outside permitted sets or self-asserting authorized tenants.
- [ ] Resolve exact key/material version or use provider ciphertext format per API contract.
- [ ] KMS principal holds only necessary Unwrap/Decrypt permissions per key/purpose/environment.
- [ ] Never try multiple keys when version is missing; never fall back to weak algorithms/modes.
- [ ] Bad AEAD tag or AAD mismatch **fails closed** without returning partial plaintext.
- [ ] Never log raw DEKs, KEKs, plaintext, or sensitive request tokens.

**D. Rotation, Migration, and Concurrency**

- [ ] New writes use new key versions; historical reads resolve the record's version.
- [ ] Understand **rewrap vs. re-encrypt**, selecting the right action per threat model.
- [ ] During rewrap, update `wrappedDEK/keyRef/wrapMetadata` inside **one transaction/CAS**.
- [ ] Data ciphertext stays unchanged on rewrap only when AAD/format permit.
- [ ] Idempotency and handling for parallel workers/retries/partial failures are implemented.
- [ ] Record/key version metrics, migration reconciliation, and round-trip verification exist.
- [ ] Never rotate a KEK and claim an exposed DEK or nonce reuse incident is resolved.

**E. Lifecycle and Disaster Recovery**

- [ ] Policy separates **new-use period** from **legacy-decrypt period**.
- [ ] Never disable or destroy KEKs while live/archived/backup wrapped DEKs still depend on them.
- [ ] Key inventory covers object storage, queues, replicas, snapshots, and DR regions.
- [ ] Restore drills run against **ciphertext fixtures from multiple key versions**.
- [ ] Limits of cross-region/account/provider key material recovery are understood.
- [ ] On compromise, incident plans cover KEK/DEK/key usage/authorization and trust.
- [ ] Key destruction requires owner/security approval, dependency evidence, and auditing.

**F. Testing and Monitoring**

- [ ] Tested: v1 Encrypt → rotate v2 → Decrypt v1 → rewrap v2 → Decrypt v2.
- [ ] Tested: metadata tampering, tenant mismatch, wrong `keyRef`, bad tag, stale cache, and missing key.
- [ ] Tested: KMS IAM/`AccessDenied`, service outages, quotas, and retry policies.
- [ ] Monitor key versions receiving decrypt traffic and remaining dependent records.
- [ ] Correlate application authorization with KMS Unwrap/Decrypt events.
- [ ] Alert if retired keys are used for new writes or scheduled for deletion with non-zero dependencies.

## 28. Self-Check Questions

**1. How do DEKs and KEKs differ in envelope encryption?**  
The DEK encrypts data; the KEK protects the DEK via wrap/encrypt per design. Decryption typically opens the DEK first, then uses the DEK to decrypt the data ciphertext.

**2. Record A was encrypted when KEK-v1 was active; today KEK-v3 is active. Can v3 unwrap A?**  
Not by default. You must use the **exact key/material version that wrapped the DEK** or a self-describing blob supported by the provider. v3 is only the current choice for new writes.

**3. Does automatic KMS rotation always force applications to record separate material versions?**  
No. Some providers hold multiple material versions inside a logical key and embed sufficient ciphertext metadata for `Decrypt` to choose automatically. Always check **exact provider semantics** and retain logical key dependencies/rights.

**4. Why is an alias a poor reference for historical encrypted records?**  
Because aliases change targets. You need an **immutable key ID/version** or a provider ciphertext format able to resolve the exact material.

**5. Can you loop over every KEK to decrypt if the key version is missing?**  
No. That wastes cost, obscures audits, creates oracles, and masks metadata/authorization failures. **Reconcile authoritative evidence** or report the version unavailable.

**6. Does rewrapping a DEK change the raw DEK?**  
Not inherently. Rewrap replaces the KEK wrapper; the same DEK can continue decrypting existing data ciphertext.

**7. Is rewrapping the same as re-encrypting data?**  
No. Rewrap leaves data ciphertext/nonce/tag untouched. Re-encrypt uses a new DEK/scheme and produces new ciphertext.

**8. When is rewrap insufficient and re-encryption required?**  
When the raw DEK leaked, AES-GCM nonces were reused, the DEK is weak, or a new format/algorithm demands changing data encryption.

**9. Why should data AAD omit the KEK version if you want to rewrap without changing data ciphertext?**  
Because changing the KEK version alters AAD, invalidating the old AES-GCM data tag. Separate **stable data AAD** from **wrap AAD that can vary with KEK**.

**10. If an attacker alters a record's `wrappingKeyRef`, what must happen?**  
The resolver/policy or wrapping AEAD/encryption context must **reject**. Never arbitrarily try another key to open the ciphertext.

**11. Does protecting tenant ID inside AAD replace object authorization?**  
No. AEAD binds data integrity; **record read permissions** must still come from caller identity and server-side resource mappings.

**12. Which fields does an AES-GCM record need in order to Decrypt?**  
Exact DEK, nonce, ciphertext/tag, canonical AAD, and algorithm/tag length; for envelopes, also wrapped DEK and KEK reference or equivalent provider ciphertext format.

**13. Can a bad GCM tag be ignored for legacy records?**  
No. Tag failures indicate wrong key/nonce/AAD or tampering/corruption. Never return unauthenticated plaintext.

**14. Does deleting `keyRef` v1 from the registry automatically upgrade wrapped DEKs to v2?**  
No. You must **genuinely rewrap DEKs** and commit new metadata; deleting old mappings early breaks decryption.

**15. Does creating a new KEK automatically restore security to an already-exposed old DEK?**  
No. If the DEK leaked, rewrapping under a new KEK keeps the same raw DEK. Assess **replacing the DEK and re-encrypting**.

**16. If a KMS key is `Disabled`, can historical records still be decrypted?**  
Provider-dependent; in many systems `Disabled` blocks all operations. "Retired for new writes yet open for legacy decrypt" must be **enforced via policy/IAM/application or supported provider features**.

**17. Why shouldn't KEK v1 be destroyed as soon as live DB dashboards hit 0?**  
Backups, snapshots, object archives, delayed messages, or DR sites may still hold v1 wrapped DEKs.

**18. A rewrap worker read revision 10 while another worker wrote revision 11. Should the first worker write its result?**  
No, if writing overwrites newer state. Enforce **CAS/transactions**, re-read, and check migrated status.

**19. After rewrap, can success be confirmed solely by checking `wrappingKeyRef=v2`?**  
No. Verify wrapped DEK v2 actually unwraps and data ciphertext decrypts/verifies with that DEK.

**20. Why shouldn't you manually parse a provider-managed encrypted data key blob to extract its version?**  
The blob may be an **opaque format** with provider-managed metadata/authentication. Follow the API contract rather than editing or guessing unsupported layouts.

**21. Should a key reference be accepted from a client and passed straight into a KMS request?**  
Never without validation. `KeyRef` must be sourced/matched against trusted **record metadata, tenant, purpose, and registry**.

**22. Does envelope encryption using RSA-OAEP or KEM need key versions?**  
Yes. Recipient ciphertexts must be processed by the **private key matching the public key** used at encrypt/encapsulate time, with appropriate trust/protocol metadata.

**23. Does a KEM automatically authenticate the sender?**  
A base KEM does not prove sender identity. When sender authentication is needed, use an explicit protocol mechanism designed for it.

**24. Can raw KEKs be cached on every node to avoid KMS calls?**  
No, not in architectures requiring non-exportable KEKs. That widens secret exposure, hinders revocation, and breaks KMS/HSM custody boundaries.

**25. When restoring an old backup, what must be restored besides ciphertext?**  
Wrapped DEKs, nonces/tags/AAD/schemas, key/version registries, access to old KEK material, and appropriate provider permissions.

**26. If KMS returns `AccessDenied` post-rotation, should wildcard `Decrypt` permissions be granted?**  
No. Inspect principal, `keyRef`, region, policy, purpose, and approvals, then fix exact least-privilege rights.

**27. Why doesn't a successful `Decrypt` prove the application is secure?**  
The caller might lack permission to that record. KMS checks key usage rights, whereas the app must enforce **object authorization** and data access controls.

**28. How do you know when an old key version is safe to destroy?**  
Inventory live/archive/backup/DR dependencies, verify migration, run restore tests, and get retention/risk approvals prior to destruction.

**29. When a key version is missing, what should the application do?**  
**Halt decryption cleanly**, log reason codes/correlation IDs, reconcile inventory/provider/backups, and never guess keys or alter metadata blindly.

**30. What is the single most important takeaway for decrypting with key version?**  
**Historical data must be opened with the exact key and context that protected it**, not whatever key happens to be active for new writes today—while still verifying data read authorization and integrity.

## 29. Quick Glossary

| Term | Meaning |
|---|---|
| **Envelope encryption** | Encrypting data with a DEK and protecting the DEK via KEK/public-key scheme |
| **DEK** | Data-encryption key, key directly encrypting plaintext |
| **KEK** | Key-encryption key, key wrapping/unwrapping DEKs |
| **Wrapped DEK** | DEK encrypted/protected under a KEK or suitable scheme |
| **Key ID** | Key identifier; not inherently secret material |
| **Material version** | Version of actual key bytes per provider/registry |
| **Logical key** | Key resource capable of spanning multiple material versions |
| **Alias/current pointer** | Mutable reference selecting the key for new-use |
| **Key resolver** | Component selecting the right key/material version for a record |
| **KMS/HSM** | Service/device guarding key material and executing cryptographic operations |
| **AEAD** | Authenticated encryption, supporting integrity and AAD per scheme |
| **AES-GCM** | AES AEAD mode using nonce and authentication tag |
| **Nonce** | Value required by a scheme; must not repeat under the same key when required |
| **AAD** | Additional authenticated data, verified without encryption |
| **Encryption context** | Context bound to encrypt/decrypt calls per KMS contract |
| **Cipher format version** | Version of record serialization/algorithm metadata |
| **Originator-use period** | Window permitting creation of new ciphertexts/DEK wraps |
| **Recipient-use period** | Window during which historical Decrypt/Unwrap remains needed |
| **Rewrap** | Replacing DEK protection layer, potentially keeping raw DEK and data ciphertext unchanged |
| **Re-encrypt** | Re-encrypting data, usually with a new DEK or AEAD scheme |
| **CAS (Compare and Swap)** | Conditional write keyed by expected version to avoid lost updates |
| **Key inventory** | Ledger of keys/versions, owners, policies, provenance, dependencies, and lifecycle |
| **Key compromise** | Loss of material secrecy/control or abuse of key usage permissions |
| **Decryption oracle** | Service tricked into opening ciphertexts outside caller authority |
| **Restore drill** | Real test validating recoverability of data and key dependencies |

## 30. Key Takeaways

**Decrypting with key version is essential to keeping encrypted data readable across multiple key lifecycles.** A record whose DEK was wrapped under KEK-v1 does not magically move to KEK-v3 when an alias/current pointer changes. Systems must store or recover the **exact key reference/material version and wrapping context**; for KMSs using self-describing ciphertexts, adhere to the API contract so the provider resolves the right old material.

The right flow is **authenticate and authorize record → validate record format/key reference → resolve exact KEK or provider blob → unwrap DEK → AEAD decrypt with original nonce/tag/AAD → audit and return authorized data**. Never guess key versions, never skip tag checks, and never let clients dictate out-of-scope KMS keys.

Across the lifecycle **create → provision → store → use → rotate → revoke → destroy**, separate **new-use** from **legacy-decrypt**, distinguish **DEK rewrap** from **data re-encryption**, and govern nonce/key budgets and version metadata. During migration, **commit atomically, verify readbacks, and reconcile live data against backups/DR**. During compromise, evaluate which DEKs/KEKs were genuinely exposed, since changing a KEK never removes risk from an already-leaked DEK.

**A key version can only be retired or destroyed safely once you know every piece of data still depending on it and have proven recovery paths work.** Combining key inventory, KMS/HSM, IAM, object authorization, AEAD integrity, and auditing lets systems rotate keys frequently while still protecting and reading historical data per policy.
