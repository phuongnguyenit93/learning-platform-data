# Do Not Use ECB for Sensitive Data

> **Chapter:** Symmetric Cryptography  
> **Module scope:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understanding the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; combining symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to protect keys and data.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain how **Electronic Codebook (ECB)** operates on data blocks and why its **deterministic** nature leaks repeating patterns.
2. Analyze the consequences of using AES-ECB for files, images, database records, or sensitive fields, even when the AES algorithm and key lengths are strong.
3. Recognize ECB in designs, configurations, and Java/JCA code; understand why **padding**, periodic key rotation, or hiding the algorithm name does not solve the core issue.
4. Know when to use **authenticated encryption with associated data (AEAD)** such as AES-GCM, the requirement never to reuse nonces under the same key, and authentication tag verification.
5. Design data encryption flows using **DEK/KEK, KMS/HSM, and envelope encryption**, while distinguishing data encryption from access control and auditing.
6. Plan migration of legacy ECB-encrypted data to safer mechanisms without losing the ability to read historical records or backups.

## 2. What is ECB?

**ECB (Electronic Codebook)** is a *mode of operation* for block ciphers. With AES, **each block is 128 bits (16 bytes)**, regardless of whether the AES key is 128, 192, or 256 bits long.

ECB splits plaintext into fixed-size blocks. Every block is encrypted **independently** with the same key:

```text
Plaintext:  P1          P2          P3          P4
            |           |           |           |
          AES(K)      AES(K)      AES(K)      AES(K)
            |           |           |           |
Ciphertext: C1          C2          C3          C4
```

With key `K` and single-block encryption `E_K`:

\[
C_i = E_K(P_i)
\]

For multi-block plaintext with appropriate padding on the final block:

\[
\operatorname{ECB}_K(P_1 \| P_2 \| \dots \| P_n)
= E_K(P_1) \| E_K(P_2) \| \dots \| E_K(P_n)
\]

**Decisive consequence:** if two plaintext blocks are equal and encrypted **under the same key**, their corresponding ciphertext blocks are also equal:

\[
P_i = P_j \implies E_K(P_i) = E_K(P_j)
\]

ECB has no per-message IV/nonce or mechanism to randomize identical blocks. This determinism is the root cause of structural leakage.

### 2.1. Example of identical blocks

Let `A` represent an identical 16-byte block and `B` another 16-byte block:

| Position | Plaintext | AES-ECB ciphertext under same key |
| --- | --- | --- |
| Block 1 | A | X |
| Block 2 | B | Y |
| Block 3 | A | X |
| Block 4 | A | X |
| Block 5 | B | Y |

An observer viewing ciphertext sees the sequence `X - Y - X - X - Y`. They do not need the key or the full contents of `A` and `B` to learn: positions 1, 3, and 4 hold identical plaintext; positions 2 and 5 also match.

For **sensitive data**, that structure itself is valuable information: repeating patterns, form layouts, shared record prefixes, statuses, or user attributes.

### 2.2. Why can it leak even though AES remains strong?

**AES** is a block cipher algorithm designed to resist many forms of cryptanalysis. **ECB** is a way of using AES to encrypt multi-block data. A strong block cipher **does not automatically guarantee every mode of operation using it is safe for message encryption**.

Two statements can be simultaneously true:

- An attacker cannot easily deduce the AES key from a set of ciphertexts.
- An attacker can still distinguish identical plaintext blocks, discern layout, or swap ciphertext blocks when the system lacks integrity verification.

**Never conclude that ECB always leaks the entire plaintext verbatim.** The primary risk is leaking equality and data structure; how much further data is recovered depends on format, plaintext predictability, and an attacker's ability to observe or submit data into the system.

## 3. Why is ECB unsuitable for sensitive data?

### 3.1. Leaking repeating patterns and structure

When images, forms, or files contain many identical blocks, the corresponding ciphertext blocks also match. If blocks remain aligned in an observable format, the overall shape or layout stays recognizable.

A famous illustration uses a penguin image: encrypting the image's pixel data with ECB leaves the large pattern visible because uniform color regions create repeating blocks. This is a **visualization of the phenomenon**, not a claim that every ECB file reveals a crisp picture; encrypting compressed or differently structured data can obscure visual shapes without **making ECB secure**.

In business data, repeating patterns appear in:

- Forms with fixed fields or whitespace/padding.
- Files containing headers, templates, repeated structures, or fixed-stride records.
- Low-cardinality status columns (e.g., `ACTIVE`/`SUSPENDED`), if packaged/encrypted identically under a shared key.
- Batches of records for the same tenant sharing identical format prefixes/metadata.
- Objects or files stored with matching contents under the same key.

### 3.2. Equality leakage across short records

Even when each value spans only **one block**, ECB remains deterministic: identical plaintext under the same key yields identical ciphertext (assuming matching padding/serialization).

Suppose a service encrypts a `status` or `countryCode` field with the same AES-ECB key:

```text
user 101: ACTIVE   → ciphertext X
user 102: DISABLED → ciphertext Y
user 103: ACTIVE   → ciphertext X
user 104: ACTIVE   → ciphertext X
```

Anyone reading the database can compute ciphertext frequencies without decrypting, identify records sharing identical values, and correlate changes over time. Given a few known plaintext/ciphertext pairs or the ability to submit chosen inputs to the service, they can map out sensitive values. This is especially concerning for **small-domain data** such as status flags, categorical gender codes, account tiers, or geographic regions.

Choosing **AES-256 instead of AES-128** does not eliminate ECB's determinism. A longer key does not randomize outputs for equal plaintexts.

### 3.3. No integrity authentication

ECB inherently **has no authentication tag** and detects neither ciphertext tampering nor block swapping. An attacker can replace or reorder ciphertext blocks. Upon decryption, the system outputs the corresponding plaintext blocks, which may still parse as syntactically valid in some formats.

Block-level illustration:

```text
Original ciphertext:   C_A | C_B | C_C
Swapped ciphertext:    C_A | C_X | C_C
Decrypted plaintext:   P_A | P_X | P_C
```

Actual outcomes depend on block boundaries, padding, data formats, and application-layer validation. Still, **ECB provides no cryptographic authentication proving ciphertext has not been altered**.

Note: encryption-only modes such as **CBC or CTR do not guarantee integrity by themselves either**. Never "fix" ECB by switching to raw CBC/CTR while forgetting tampering protection. For new applications, generally choose **AEAD**.

### 3.4. Lookup tables for predictable inputs

Where input data has few choices, an attacker with **permission to encrypt chosen inputs** can compare ciphertexts to infer which category an encrypted record holds.

For instance:

- The system uses AES-ECB with a shared key to store `role = user | admin | auditor`.
- A public-facing encryption endpoint accepts those values.
- The attacker compares the returned ciphertext against ciphertexts in a leaked database.

Real-world feasibility still depends on padding, context, authorization checks, encryption workflow, and plaintext length/format. Nonetheless, ECB facilitates direct comparison whenever those align.

**Never use ECB to "hide" small-domain enumerated values.** If business logic requires equality search over protected data, design specifically for that goal while accounting for leaked information.

### 3.5. ECB does not hide relationships across copies

Encrypting the same data block multiple times **under the same key** produces identical ciphertext. An observer can spot duplicate contents, see which records share identical values across exports or snapshots, and link objects meant to remain isolated.

In particular, sharing one key widely across **multiple users, tenants, data types, or environments** widens the observation surface and breach blast radius.

## 4. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "ECB is safe because it uses AES-256" | **False** | AES cipher strength does not eliminate ECB's repeating-pattern leakage. |
| "I enabled PKCS5Padding so blocks differ" | **False** | Padding affects only the final block; it does not randomize identical blocks. |
| "Compressed files are safe with ECB" | **Inconclusive** | Compression may reduce visible patterns, yet provides no guarantee against equality leaks or chosen-plaintext attacks. |
| "Encrypting just one block makes ECB harmless" | **False in general** | Under the same key, equal single-block values still emit identical ciphertext; lacks authentication. |
| "ECB has no IV so no risk of misusing IVs" | **Misguided** | Lacking an IV is part of why randomization is missing; pick a proper mode and manage nonces/IVs correctly. |
| "Rotating keys weekly erases ECB patterns" | **False** | Within each window using the same key, patterns leak; old ciphertexts retain that property. |
| "Prepending a random string before data equals AEAD" | **False** | A random prefix adds no authentication and fails to protect subsequent blocks uniformly. |
| "AES/CBC/PKCS5Padding suffices because ciphertext doesn't repeat like ECB" | **Insufficient** | CBC requires strict IV and separate integrity protection; AEAD usually fits application messages better. |
| "ECB is only dangerous for images" | **False** | Files, JSON payloads, DB columns, tokens, and short records all leak info. |
| "The key sits in an HSM so ECB is fine" | **False** | An HSM protects keys, not ECB's structural leaks when encrypting data. |

### 4.1. Are there any technical scenarios where ECB is used?

ECB is unsuitable for **encrypting multi-block sensitive messages, files, or records**. Still, a single-block cipher invocation may appear **inside standardized, proven cryptographic constructions**, such as primitives built atop the AES block cipher. Do not spot the string "ECB" inside an internal cryptographic library and jump to conclusions without checking the **exact API and purpose**.

Legacy systems may also hold ECB data for individual fields. That is no reason to recommend ECB for new development. When handling historical data, confine legacy decryption strictly to a controlled migration path.

## 5. Choosing replacement encryption modes

For **messages and application data requiring confidentiality and integrity**, prefer **AEAD (Authenticated Encryption with Associated Data)** when suitable solutions and libraries exist.

| Mechanism | Confidentiality when properly implemented | Detects tampering natively in mode? | Notes |
| --- | --- | --- | --- |
| **AES-ECB** | Limited single-block confidentiality, leaks patterns across blocks | **No** | Avoid for sensitive data |
| **AES-CBC + padding** | Can protect confidentiality with proper IVs | **No** | Needs vetted separate authentication; padding oracle risk if flawed |
| **AES-CTR** | Can protect confidentiality with non-repeating counter/nonce | **No** | Ciphertext malleable in structured ways; nonce/counter reuse especially dangerous |
| **AES-GCM** | Yes, with proper key and nonce management | **Yes** | AEAD; protects ciphertext and AAD via authentication tag |
| **ChaCha20-Poly1305** | Yes, with proper key and nonce management | **Yes** | AEAD; well suited for many software environments |
| **AES-XTS** | Intended for block/sector storage devices | **No general AEAD integrity** | Used in disk encryption designs, not a general substitute for message encryption |

**Choose mode by purpose.** For example, full-disk encryption may use XTS per storage platform standards due to sector-level access; do not force AES-GCM onto raw disk sectors without proper metadata, nonce, tag, and atomic-update architecture. For DB records, files, or objects encrypted by applications, AES-GCM is usually far easier to verify than ECB.

### 5.1. What does AEAD provide?

**AEAD** provides two properties when implemented properly:

1. **Confidentiality:** parties lacking the proper key cannot feasibly recover plaintext from ciphertext.
2. **Integrity/authenticity of encrypted data:** when ciphertext or **AAD** is modified without the key, proper decryption must **fail authentication**, rejecting tampered contents.

**AAD (Additional Authenticated Data)** is integrity-protected but unencrypted data, such as object ID, content type, schema version, or tenant context. AAD does not replace business authorization: the application must still check whether the caller may read the object, using authenticated identity and trusted metadata sources.

### 5.2. Critical conditions for AES-GCM

- Use AES keys generated by a **CSPRNG** or approved KMS/HSM; follow policy key lengths, such as 256 bits.
- **Never reuse the same nonce with the same key.** This is a vital security requirement; AES-GCM nonce reuse can destroy confidentiality and authenticity.
- A **96-bit (12-byte) nonce** is standard; design unique nonce generation across multiple instances, restarts, and concurrent tasks.
- When generating random nonces, still evaluate collision odds, **cap encryptions under the same key**, and obey standard/library bounds. Random does not mean guaranteed unique.
- Verify the authentication tag, typically **128 bits**, before accepting plaintext.
- Pass the **exact AAD bytes** on decryption, keeping serialization invariant across versions.
- Store nonce, ciphertext, tag, wrapped DEK, and version metadata alongside the object in a recoverable format.

### 5.3. Why is replacing ECB with GCM not just editing one string?

For instance, changing:

```java
Cipher.getInstance("AES/ECB/PKCS5Padding");
```

to:

```java
Cipher.getInstance("AES/GCM/NoPadding");
```

**is insufficient**. AES-GCM requires generating/managing nonces, generating and verifying tags, persisting metadata, supplying AAD if designed to use AAD, handling authentication errors, and planning historical data decryption. Existing ECB ciphertexts **cannot be decrypted directly with GCM**; they must be decrypted under the old mode first before re-encrypting under the new mode.

In Java, calling `Cipher.getInstance("AES")` can invoke provider-dependent default modes/padding; never rely on defaults or assume consistency across providers. Always **specify the full transformation** with an approved mode.

## 6. Java illustration: replacing ECB with AES-GCM

The example below uses **Java Cryptography Architecture (JCA)** to encrypt a message with AES-GCM. It illustrates **data encryption/decryption given a provided DEK**; it does not implement KMS, IAM, auditing, or backup workflows.

**Assumption:** each object receives a **fresh DEK** from KMS or an approved generator. That is a straightforward way to bound blast radius and prevent overusing one key. In real applications, carefully check nonce generation policies and key usage limits.

```java
import java.security.GeneralSecurityException;
import java.security.InvalidKeyException;
import java.security.SecureRandom;
import java.util.Objects;

import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class SafeAesGcm {
    private static final int AES_256_KEY_BYTES = 32;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    private static final SecureRandom RANDOM = new SecureRandom();

    private SafeAesGcm() {}

    public record EncryptedBlob(byte[] nonce, byte[] ciphertextAndTag) {
        public EncryptedBlob {
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(ciphertextAndTag);
            nonce = nonce.clone();
            ciphertextAndTag = ciphertextAndTag.clone();
        }

        @Override
        public byte[] nonce() {
            return nonce.clone();
        }

        @Override
        public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    public static EncryptedBlob encrypt(byte[] dek, byte[] plaintext, byte[] aad)
            throws GeneralSecurityException {
        validateDek(dek);
        Objects.requireNonNull(plaintext);
        Objects.requireNonNull(aad);

        // Example uses random nonce assuming per-object dedicated DEK.
        // If reusing a DEK, enforce a non-colliding nonce strategy.
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            new SecretKeySpec(dek, "AES"),
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);
        return new EncryptedBlob(nonce, cipher.doFinal(plaintext));
    }

    public static byte[] decrypt(byte[] dek, EncryptedBlob blob, byte[] aad)
            throws GeneralSecurityException {
        validateDek(dek);
        Objects.requireNonNull(blob);
        Objects.requireNonNull(aad);

        byte[] nonce = blob.nonce();
        if (nonce.length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid AES-GCM nonce");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            new SecretKeySpec(dek, "AES"),
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);

        // If nonce, ciphertext, tag, AAD, or DEK is wrong, doFinal fails
        // authentication (typically AEADBadTagException). Return no plaintext.
        return cipher.doFinal(blob.ciphertextAndTag());
    }

    private static void validateDek(byte[] dek) throws InvalidKeyException {
        if (dek == null || dek.length != AES_256_KEY_BYTES) {
            throw new InvalidKeyException("Expected a 32-byte AES-256 DEK");
        }
    }
}
```

### 6.1. Explaining critical lines

- `"AES/GCM/NoPadding"` picks an AEAD mode instead of ECB. `NoPadding` **does not mean skipping integrity checks**; GCM handles arbitrary-length data and outputs a tag.
- `SecureRandom` generates the nonce; **the demo model assumes one DEK per object**. If reusing a DEK across multiple calls, control collision odds and enforce usage limits.
- `GCMParameterSpec(TAG_BITS, nonce)` sets a 128-bit tag and 12-byte nonce.
- `cipher.updateAAD(aad)` binds unencrypted metadata to ciphertext. **Both encryption and decryption require identical AAD bytes**.
- `cipher.doFinal(plaintext)` on encrypt returns ciphertext concatenated with authentication tag per this JCA interface convention.
- `cipher.doFinal(blob.ciphertextAndTag())` on decrypt verifies the tag; failures must **fail closed**.
- Record `EncryptedBlob` clones arrays to reduce risk of external callers mutating nonce/ciphertext after passing data.

### 6.2. Parts the system still must implement

This Java snippet **is not enough for a complete security service**. Production flows still need:

1. **Object authentication and authorization:** which user can read/write which record; never confuse KMS call permissions with permission to read all data.
2. **Key management:** DEKs from approved sources; KEKs in KMS/HSM; wrapped DEKs stored alongside ciphertext; key references and version metadata.
3. **Plaintext DEK lifecycle:** present only in components requiring processing for minimal duration; keep out of `String`, logs, telemetry, or crash dumps wherever avoidable. Clearing app-owned buffers helps yet **cannot guarantee wiping every copy** created by JVM/libraries/native code.
4. **Canonical AAD builder:** avoid ambiguous concatenation; include schema/version; never trust client-supplied `tenantId` as authorized by default.
5. **Storage and recoverability:** ciphertext, nonce, tag, wrapped DEK, algorithm, and metadata must stay consistent; test historical data and backups.
6. **Incident observability:** log key reference, identity, action, and outcome appropriately; never log secrets. Detect unusual unwrap spikes or KMS permission edits.
7. **Nonce policy and usage limits:** never share one DEK infinitely across instances without controlling nonces.

## 7. Connecting to DEK, KEK, KMS/HSM, and envelope encryption

In key management, eliminating ECB must pair with **proper key usage design**. Picking AES-GCM in code is insufficient if DEKs are hardcoded or one account can unwrap every DEK arbitrarily.

### 7.1. Recommended model for sensitive files or records

- **DEK (Data Encryption Key):** symmetric key directly encrypting data with AES-GCM.
- **KEK (Key Encryption Key):** key wrapping/protecting DEKs. Applications may refer to top-tier KEKs as *master keys*.
- **KMS:** manages KEKs, permissions, states, lifecycle, and API logs.
- **HSM:** module protecting key material and cryptographic operations inside a secure hardware boundary; KMS may use HSMs underneath.
- **Wrapped DEK:** protected DEK stored alongside ciphertext per policy and format design.

```mermaid
flowchart TD
    A["Authenticated workload + object permission"] --> B["KMS controls KEK"]
    B -->|"Create/unwrap DEK per policy"| C["DEK in processing session"]
    D["Plaintext data"] --> E["AES-GCM encrypt with nonce + AAD"]
    C --> E
    E --> F["Ciphertext + tag"]
    B --> G["Wrapped DEK"]
    F --> H[("Database / Object Storage")]
    G --> H
    I["Nonce, AAD schema, key reference, format version"] --> H
```

On read, the application must **verify object authorization**, load ciphertext and metadata, use its valid identity to ask KMS to unwrap the DEK, then decrypt **with exact nonce/tag/AAD**. If the authentication tag is invalid, never return plaintext.

KMS/HSM solves critical **key management** problems, yet cannot make AES-ECB a safe mode. Conversely, **proper AES-GCM** with DEKs leaked to logs or unrestricted IAM unwrap rights still exposes data.

### 7.2. Keys must align with data scope

A DEK can scope to a file, object, record, tenant, or partition. Broad scope lowers overhead yet enlarges blast radius on key compromise. Narrow scope contains damage yet increases wrapped DEKs, metadata, and KMS calls.

For sensitive data, choosing **one DEK per object** simplifies usage limits and isolates data. Not every system needs per-record DEKs; weigh security requirements, performance, cost, and operability.

Never reuse DEKs across **development, staging, and production**. In multi-tenant platforms, ensure one tenant has no path via KMS to unwrap another tenant's DEK, even if ciphertext is accessed via a storage-layer bug.

### 7.3. What metadata should be stored?

An AEAD-encrypted object might use an illustrative format like:

```json
{
  "formatVersion": 2,
  "algorithm": "AES-256-GCM",
  "keyReference": "kms://prod/orders/kek",
  "wrappedDek": "<base64-wrapped-dek>",
  "nonce": "<base64-12-byte-nonce>",
  "ciphertextAndTag": "<base64-ciphertext-and-tag>",
  "aadSchema": "order-record-v2",
  "objectId": "order-3578",
  "tenantId": "tenant-25"
}
```

This is sample metadata only, holding no real key values. **Never store plaintext DEKs** in data fields or logs. When fields enter AAD, use deterministic versioned serialization and **never blindly trust client-supplied metadata**.

### 7.4. When sensitive data needs to be searchable

One reason teams sometimes pick ECB is "identical plaintext always yields identical ciphertext so equality queries are easy." That is a **dangerous security trade-off**, especially for small-domain fields.

Depending on business needs, consider:

- Separating **data encryption** (AEAD) from a **purpose-built search index**.
- For certain exact-match needs, building a keyed **HMAC index** with dedicated keys and access governance; evaluate frequency leakage, guessability if keys/endpoints are abused, and index key rotation policies.
- Using tokenization or data-protection-aware search platforms matching the threat model, alongside access controls and logging.

Never treat those techniques as equivalent in secrecy to **randomized encryption** in every scenario. Equality indexes **intentionally leak equality** by design; accept and govern that leakage explicitly instead of hiding behind ECB.

## 8. How key lifecycle affects the decision to replace ECB

When migrating a system off AES-ECB using legacy DEKs, mode upgrades must align with **key lifecycle management**.

| Phase | Controls needed when replacing ECB |
| --- | --- |
| **Generation** | Generate DEK/KEK via CSPRNG, KMS/HSM, or approved tooling; never hardcode |
| **Provisioning** | Bind keys properly to app, environment, tenant, purpose, and IAM policies |
| **Usage** | New write paths use only approved modes; valid nonces/AAD; stop calling ECB for new data |
| **Storage** | Persist wrapped DEKs, nonces/tags, and metadata; separate DB read rights from unwrap rights |
| **Rotation** | Define when to replace DEKs vs. rewrap under new KEKs; test historical decryption |
| **Revocation** | Block suspected compromised workloads/identities from calling KMS; assess copied plaintext DEKs |
| **Recovery** | Maintain legacy data and backup readability during migration, then retire dependencies cleanly |
| **Destruction** | Confirm required data and backups no longer depend on legacy DEKs/KEKs before destroying them |

**Rotating KEKs and rewrapping DEKs does not alter ECB ciphertext.** Changing only the key-wrapping layer leaves repeating patterns intact in old ciphertexts. To eliminate ECB exposure on stored data, **decrypt old data via an authorized path and re-encrypt with an approved mode**, ideally using a fresh DEK too.

If legacy DEKs were ever compromised, switching to GCM while **reusing compromised DEKs** does not restore confidentiality. Generate fresh DEKs, audit accessed data and historical copies, and restrict future usage.

## 9. Plan for migrating ECB data to AEAD

Changing algorithms/modes in a system with live data requires a migration plan to prevent outages, data loss, or stranded old records.

### 9.1. Step 1 — Inventory scope

Determine:

- Which systems and columns/fields use ECB; exact legacy algorithm, keys, padding, provider, and encoding.
- Which applications write or read ECB data, including background jobs, reports, integrations, and backups.
- Record/object counts, volume, data classification, and owners.
- Whether ECB shares a single key, per-tenant keys, or per-object keys; which KEKs/DEKs are involved.
- Whether independent integrity checks exist; legacy data **lacks native authentication tags**.
- Whether legacy data has business constraints to validate after decryption.
- Which ciphertext-equality searches rely on ECB determinism.

In Java, occurrences like `AES/ECB/PKCS5Padding`, `AES/ECB/NoPadding`, `DES/ECB`, or `Cipher.getInstance("AES")` require **inspection**. Unspecified modes depend on the provider; verify actual runtime behavior instead of guessing from names.

### 9.2. Step 2 — Design a versioned new format

Create a data format sufficient for stable decryption:

```text
version | algorithm | key-reference | wrapped-DEK | nonce | ciphertext+tag | AAD-schema
```

Example convention:

- **Version 1:** AES-ECB, supporting **controlled legacy reads only** during transition.
- **Version 2:** AES-GCM, handling new writes and reads; carries nonce, tag, wrapped DEK, and AAD schema.

Do not guess old vs. new records from ciphertext length or arbitrary prefixes if an explicit, trusted **formatVersion** can be stored. Never pick decryption algorithms from client-supplied strings outside an approved policy.

### 9.3. Step 3 — Deploy a "read old, write new" pipeline

```mermaid
flowchart TD
    A["Receive object read request"] --> B{"Format version?"}
    B -->|"v2"| C["KMS unwraps matching DEK"]
    C --> D["AES-GCM decrypt + verify tag/AAD"]
    D --> E["Return plaintext after permission check"]
    B -->|"v1"| F["Authorized legacy path only"]
    F --> G["ECB decrypt per legacy format/key"]
    G --> H["Validate business invariants and origin"]
    H --> E
    I["Write new or updated object"] --> J["Generate fresh DEK + nonce"]
    J --> K["AES-GCM encrypt, store v2 + wrapped DEK"]
```

During migration:

1. **All new writes** use v2/AEAD format.
2. **v1 reads** exist only behind controlled legacy paths with telemetry and a retirement timeline.
3. **Never feed unauthenticated v1 data** into sensitive business logic without validating format, business invariants, and data provenance where feasible.
4. Set limits, alerts, and dashboards tracking remaining v1 objects.
5. Never let parse errors, padding errors, or legacy-path response differences become an **oracle** leaking info to attackers over public APIs.

### 9.4. Step 4 — Batch migrate and verify

A controlled migration should:

1. Select a test cohort covering normal records, edge cases, Unicode data, large files, empty values, and historical rows.
2. Read v1 ciphertext and **decrypt inside a trusted component** using the exact legacy key/mode/padding.
3. Validate decrypted data. Because legacy ECB lacks authentication, successful decryption does not prove data wasn't altered.
4. Generate a **fresh DEK** per design, create nonce and AAD, and AEAD-encrypt into v2; store metadata with ciphertext.
5. Persist results **atomically or with checkpoint/recovery** so objects never end up with new ciphertext paired with stale wrapped DEK/metadata.
6. Test-decrypt v2 and compare against original valid plaintext without logging sensitive contents.
7. Record checkpoints, results, and metrics; handle idempotent retries and concurrent updates.
8. Migrate records incrementally, reconcile counts, and monitor v1/v2 ratios trending downward per plan.
9. Test backups, restores, replicas, and secondary readers before turning off the v1 decrypt path.

**Mind backups and replicas:** backups taken pre-migration still hold ECB ciphertext; retain legacy decryption capabilities strictly restricted for valid retention windows, and destroy legacy keys only when no dependencies survive.

### 9.5. Step 5 — Decommission ECB at the right time

Once zero active v1 records remain and backup/retention needs are satisfied:

- Block all **ECB encryption** in code, config, and new dependencies.
- Restrict and remove **legacy decryption** from regular request paths per schedule.
- Revoke old key permissions; retain decrypt-only solely if archival data genuinely requires reading.
- Audit DEK exposure, IAM, KMS grants, and key storage locations.
- Update runbooks, docs, audits, and static-analysis/build rules to catch any reintroduction of ECB.
- Approve destroying legacy DEKs/KEKs after proving zero remaining dependencies.

**Never delete legacy keys or code solely because live migration dashboards hit 100%** before testing DR and long-term backups.

## 10. Real-world scenario: relationship leakage among customer profiles

Suppose a CRM stores `loyaltyTier` holding `BRONZE`, `SILVER`, `GOLD`, or `PLATINUM`. Developers encrypted that column with AES-ECB under a shared key.

### 10.1. What can leak?

When the database is read without authorization, identical plaintexts yield identical ciphertexts. Even without knowing upfront which ciphertext means `GOLD`, an attacker can:

- Observe the distribution/share of records holding identical statuses.
- Group customers sharing the same tier.
- Track tier upgrades/downgrades across snapshots.
- Correlate known auxiliary info to label common ciphertexts.

If an API lets a user set a profile to a chosen tier and inspect ciphertext via another leak, the attacker builds a lookup mapping. **The cipher wasn't "cracked" to recover the AES key**; the system leaked information via mode and data design.

### 10.2. Architectural fix

Solution:

1. Give each object or data group a clearly scoped DEK.
2. Encrypt tiers with AEAD and per-DEK unique nonces; bind object/tenant via AAD.
3. Store wrapped DEKs protected by a KEK in KMS.
4. Separate DB permissions from KMS unwrap rights; enforce object permissions in the application.
5. If filtering by tier is required, design a search/analytics mechanism matching requirements, **analyze its leakage profile**, and restrict access; never rely on ECB.
6. Migrate historical records, verify results, narrow legacy key access, and audit.

### 10.3. Residual risk assessment

Even after replacing ECB with AES-GCM, if an API dumps full customer profiles to any logged-in user, data still leaks. Or if KMS lets an arbitrary service account unwrap any DEK, an attacker compromising that account still decrypts everything.

**Secure encryption is one layer**, requiring access control, separation of duties, monitoring, backup security, and key lifecycle governance.

## 11. Testing and auditing after eliminating ECB

Items to verify:

| Target | Recommended check | Expected outcome |
| --- | --- | --- |
| **Crypto configuration** | Scan for ECB/legacy transformations in code, configs, and dependencies | Zero write paths for sensitive data using ECB |
| **AES-GCM execution** | Test valid encrypt/decrypt, bad tag, bad nonce, wrong AAD, modified ciphertext | Valid reads succeed; tampered inputs fail decryption |
| **Nonces** | Review nonce allocation across instances, restarts, retries, re-encryption | No path reusing nonces under the same DEK by design |
| **Metadata** | Re-read data across versions, algorithms, key references, nonces, tags | Complete and consistent across versions |
| **DEK/KEK** | Inspect wrapped DEKs, KMS call rights, and object access checks | No plaintext keys stored, no broad unwrap permissions |
| **Migration** | Reconcile v1/v2 counts, verify decrypted outputs, retries | Zero missing, duplicated, or unreadable records |
| **Backup/DR** | Restore pre- and post-migration snapshots with matching keys | Valid recovery; keys destroyed only after dependencies end |
| **Auditing** | Log policy edits, KMS usage, and decryption failures at metadata level | Anomalies detectable without exposing plaintext/keys |
| **Tenant isolation** | Attempt user/tenant A reading tenant B ciphertext | Rejected at business/KMS layers per design |
| **Incident response** | Drill suspected DEK or KMS credential compromise | Permissions revocable, DEKs replaceable, data re-encryptable with evidence preserved |

### 11.1. Failures to monitor

- Unusual spikes in **KMS unwrap/decrypt** calls or requests from unexpected environments.
- Config reverts from AEAD to ECB or `AES/ECB` appearing in pull requests.
- Decryption failures from **invalid authentication tags**; investigate data/config bugs or tampering without logging plaintext.
- Systems still writing format v1 records past cutover date.
- v1 data remaining in backups while legacy key destruction is triggered.
- Secrets or raw DEKs appearing in telemetry, build artifacts, or crash dumps.

For some KMS platforms, logging granularity for data operations varies by API and provider. Audit policies should state **actual observability** and compensating controls rather than claiming "every operation is logged" unverified.

## 12. Self-test exercises

**Question 1.** Two files contain the exact same 16-byte segment repeated three times, encrypted with AES-ECB under one key. What does an observer inspecting ciphertext know for certain?

**Hint:** Equal plaintext blocks at those positions produce equal ciphertext blocks. This leaks repeating patterns; it does not mean the attacker knows every plaintext byte verbatim or can deduce the AES key.

**Question 2.** A team changes `AES/ECB/PKCS5Padding` to `AES/CBC/PKCS5Padding` and considers all risks solved. How do you evaluate this?

**Hint:** CBC requires strict IV rules and **does not self-authenticate ciphertext**. Prefer a supported AEAD or a vetted encrypt+authenticate design; verify migration and metadata too.

**Question 3.** A sensitive field is always one block long, encrypted with ECB under one key across one million records. No blocks repeat **within** a single record. Is it safe?

**Hint:** No. Records with equal plaintexts still yield identical ciphertexts **across records**, leaking equality/frequency; integrity protection is also missing.

**Question 4.** A developer adopts AES-GCM but uses a fixed all-zero nonce for every encryption under the same DEK. Is security sufficiently improved?

**Hint:** No. **Nonce reuse under the same key** is a severe GCM flaw breaking confidentiality and authenticity. Proper nonce management and key usage caps are required.

**Question 5.** Operations rotates only the KEK wrapping the DEK for old ECB data. Ciphertexts in the DB stay unchanged. Was the pattern-leak risk removed?

**Hint:** No. Rewrapping the DEK changes only the key-protection wrapper, not the encryption mode or ciphertexts. Old data must be decrypted and re-encrypted with an approved mode, typically using a fresh DEK.

**Question 6.** An app uses AES-GCM with AAD containing a client-supplied `tenantId`. The server never checks whether the user belongs to that tenant. Does encryption replace access control?

**Hint:** No. AAD authenticates whatever context bytes were passed into encryption; the app must derive tenant/permissions from authenticated identity and trusted sources.

**Question 7.** The new system migrated 100% of live records to AES-GCM; last year's backups still hold ECB ciphertext. Should legacy keys be deleted immediately?

**Hint:** No. Review retention, restore needs, legacy readers in DR environments, and test backup restoration; destroy keys only when zero valid dependencies remain.

**Question 8.** A team uses AES-256-ECB because KMS protects the key inside an HSM. Is this reasoning valid?

**Hint:** No. HSM/KMS protects key material and usage APIs, but cannot cure ECB's structural leakage or missing authentication tags on messages.

## 13. Core knowledge summary

- **ECB encrypts each block independently:** under the same key, identical plaintext blocks emit identical ciphertext blocks. This determinism exposes repeating patterns, equality, and structure of sensitive data.
- **Strong AES does not rescue improper ECB designs:** key length, padding, or storing keys in an HSM cannot eliminate the mode's leakage properties.
- **ECB provides no integrity protection:** it detects neither tampering nor block swapping; raw CBC/CTR also lack built-in authentication.
- **For new application data, prefer an approved AEAD**, such as AES-GCM or ChaCha20-Poly1305; properly manage keys, **per-key unique nonces**, authentication tags, and AAD.
- **Protect DEKs with KEK/KMS/HSM and access control:** never store plaintext keys, restrict unwrap rights, separate duties, and audit. Never mistake encryption for business authorization.
- **Changing a config string alone cannot fix old ECB data:** version formats, maintain controlled legacy read paths, decrypt and **re-encrypt with AEAD**, and verify data/backups before destroying old keys.
- **Migration is part of the key lifecycle:** generation, provisioning, storage, usage, rotation, revocation, recovery, and destruction must be planned alongside dependent data.

### References for deeper study

- **NIST SP 800-38A:** block cipher modes of operation including ECB, CBC, CFB, OFB, and CTR; clarifies each mode's limits.
- **NIST SP 800-38D:** Galois/Counter Mode (GCM), detailing IV/nonce and authentication requirements.
- **NIST SP 800-57 Part 1:** key management principles, key usage, cryptoperiods, and key lifecycle.
- **OWASP Cryptographic Storage Cheat Sheet:** practical guidance on choosing algorithms/modes and storing encrypted data.
- **OWASP Key Management Cheat Sheet:** key controls from generation, storage, and authorization to revocation and destruction.

These references provide design principles; final implementation choices must match library support, KMS/HSM capabilities, risk tolerance, and system policies.
