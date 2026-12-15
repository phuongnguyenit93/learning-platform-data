# Key Encryption Key

> **Chapter:** Envelope encryption  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What Is a Key Encryption Key (KEK)?

A **Key Encryption Key (KEK)** is a **key used to protect another cryptographic key**, typically via **key wrapping** or an approved key encryption method. In **envelope encryption**, the KEK protects the **data encryption key (DEK)**, while the DEK directly encrypts business data.

Suppose a billing platform needs to encrypt 10 million documents. Instead of sending every document to an HSM to be encrypted with a single long-lived root key, the system can:

1. Generate an appropriate random **DEK** for a document or a bounded data scope.
2. Encrypt the document using the DEK with an **AEAD** algorithm such as AES-GCM.
3. Use a **KEK in KMS/HSM** to wrap the DEK.
4. Store **ciphertext + wrapped DEK + metadata**, without storing the raw KEK or raw DEK alongside the ciphertext at rest.
5. On read, verify data access permissions, unwrap the right DEK with the appropriate KEK, then verify the AEAD tag and decrypt.

The KEK is a vital link in the **key hierarchy**: it reduces the number of places where high-value keys must be managed and enables planned replacement of the DEK protection layer. However, a KEK **does not replace authorization**, **does not automatically produce safe nonces**, and **cannot restore confidentiality to already exposed data**.

**Core distinction:** KEK is a **key role**; an AES key becomes a KEK only when granted the purpose and permissions to wrap/protect other keys. Naming a key `master-key` or `root-key` does not itself prove the key has an appropriate security boundary or key usage.

### Learning Objectives

After this lesson, you will understand the DEK–KEK architecture, key-wrapping algorithms, placing KEKs in KMS/HSM, key ID/version and encryption context metadata, the key lifecycle from generation to destruction, access control and auditing, the difference between **rewrap** and **re-encrypt**, along with a **Java 17** example demonstrating AES Key Wrap combined with AES-GCM.

## 2. Where Does the KEK Sit in Envelope Encryption?

~~~mermaid
flowchart TB
    Owner[Key owner + key generation / usage policy] --> KMS
    subgraph KMS["KMS / HSM: boundary holding or executing KEK"]
        KEK[KEK v3: Wrap / Unwrap DEK]
    end
    Data[Plaintext belonging to tenant A] --> AEAD[AEAD Encrypt with DEK]
    RNG[CSPRNG / GenerateDataKey] --> DEK[Random DEK]
    DEK --> AEAD
    DEK --> Wrap[Key wrap operation]
    KEK --> Wrap
    Wrap --> Wrapped[Wrapped DEK]
    AEAD --> CT[Ciphertext + authentication tag + nonce]
    Wrapped --> Store[(Storage)]
    CT --> Store
    Context[Key ID / version / algorithm / tenant / AAD] --> Store
~~~

The diagram depicts **logical relationships**; it does not imply every KMS exposes raw DEK return APIs or performs every wrapping operation in hardware. Some architectures handle the entire DEK inside an HSM, while others hold plaintext DEKs temporarily in **trusted application memory**. Verify actual APIs and protection boundaries.

### 2.1. Why Use Two Key Layers?

**Separation of duties:** DEKs specialize in encrypting data; KEKs specialize in protecting keys. Applications can use high-performance AEAD for bulk data without requiring the KMS/HSM to perform every record encryption.

**Centralized control:** KEKs can reside in a KMS/HSM with dedicated `Wrap/Unwrap` permissions, auditing, rotation, quotas, and destruction policies. Data read permissions must still be enforced by the application.

**Rotating the protection layer:** during planned KEK rotation when DEKs are not compromised, DEKs can be **rewrapped** under the new KEK without re-encrypting all content.

**Scope limitation:** the system can generate separate DEKs per object, tenant, or record group. If one DEK leaks, impact is limited to the data actually depending on that DEK, assuming no other attack vectors exist.

**Point of caution:** a single KEK shared across too many DEKs/tenants becomes a high-impact target. The key hierarchy must be designed with appropriate **scope, permissions, and recoverability**.

## 3. KEK, DEK, and Common Key Types

| Concept | Primary Function | What Does It Protect? | Key Considerations |
| --- | --- | --- | --- |
| **DEK (Data Encryption Key)** | Encrypt/decrypt data | Business plaintext/ciphertext | Nonce uniqueness, AEAD tag, lifetime |
| **KEK (Key Encryption Key)** | Wrap/unwrap or encrypt other keys | DEKs, permitted key objects | Key usage, IAM, key version, protection boundary |
| **Root/master key** | Top-tier key in the hierarchy | KEKs or derived keys, depending on design | Broad impact, quorum, HSM, recovery |
| **Wrapping key** | Key used with a wrapping algorithm | Wrapped keys | Usually a form of KEK |
| **Transport public key** | Protects keys in transit to a recipient | DEK or keying material | Corresponding private key provides unwrap/decrypt path |
| **HMAC key** | Authenticate/generate MACs | Messages | Not automatically usable as KEK unless profile allows |
| **Private signing key** | Create digital signatures | Digests/messages per scheme | Does not replace key wrapping or DEK |
| **Password-derived key** | Derived from password/passphrase | Can protect a lower-level DEK/KEK | Low password entropy; requires proper KDF and salt |

### 3.1. A KEK Is Not Automatically the "Strongest Key"

A KEK must have **strength appropriate** to the DEK, protection duration, and wrapping mechanism. Yet the name reveals nothing about key size, strength, or attack resistance. For instance, an AES-128 KEK protecting an AES-256 DEK can **cap overall security at the KEK layer**, depending on threat model and algorithm.

For keys needing long-term confidentiality, do not simply record `keySize=256`; verify **algorithm, mode/key-wrap mechanism, key origin, protection boundary, quotas, and usage period**.

### 3.2. Multi-Tier Key Hierarchy

You may encounter:

~~~text
Root key / HSM root of trust
    |
    +-- Organization-level KEK (or master wrapping key)
         |
         +-- Per-tenant / service / purpose KEK
              |
              +-- Wrapped DEK #1 -> ciphertext record #1
              +-- Wrapped DEK #2 -> ciphertext record #2
              +-- Wrapped DEK #3 -> ciphertext record #3
~~~

This is an **illustrative structure**, not a rule that every KMS must have three tiers. A managed KMS may hide internal key hierarchy; the application only sees a **logical key ID, version, and permitted APIs**.

**Each hierarchy tier adds lifecycle and dependency management needs.** Destroying an upper-tier key while lower-tier keys remain wrapped under it can wipe out recoverability for huge datasets.

## 4. Cryptographic Properties Required of a KEK

A KEK is useful only when the **DEK protection method is secure**. Do not apply "any encryption" and assume it qualifies as standard key wrapping.

### 4.1. Confidentiality and Integrity of the Wrapped Key

**Confidentiality:** anyone without authorization to use the KEK cannot easily recover the DEK from the wrapped DEK.

**Integrity:** if the wrapped key is modified, unwrapping must **detect the error** rather than returning an arbitrary key value that the application uses unknowingly.

**Context binding:** it must be clear **which tenant, purpose, key ID/version, and record** the DEK is protected for, preventing a valid wrapped DEK from being used in an unauthorized context.

**Authorization:** even when the ciphertext key blob is valid, KMS/HSM may refuse unwrap if the principal lacks permissions or tenant/context mismatches policy.

**Do not treat the built-in integrity check of AES Key Wrap as authenticating all business metadata.** A valid wrapped DEK can still be copied to another record or tenant unless the application implements proper binding and authorization.

### 4.2. Key Usage and Key Separation

A KEK should be created with purpose **`WRAP/UNWRAP` or equivalent**. Do not reuse the same secret material as an AES-GCM data DEK, an HMAC key, and a KEK unless explicitly designed and approved by policy; **key separation** reduces cross-protocol misuse risks.

If deriving distinct keys from a high-entropy root secret, use a proper KDF like **HKDF with context separation**; never concatenate `rootKey + tenantId`, hash it, and call it a secure hierarchy.

### 4.3. Nonce Does Not Mean KEK

In AES-GCM, the **nonce/IV is not a key**; it is typically stored alongside ciphertext and must **never repeat under the same DEK**. With **AES-KW per RFC 3394**, the mechanism provides its own integrity check and **does not take a random nonce per wrap** in the basic API. The two layers have distinct requirements and must not be conflated.

## 5. Mechanisms Used by a KEK to Wrap Keys

| Mechanism | When Used | What Must Be Checked |
| --- | --- | --- |
| **AES Key Wrap (AES-KW, RFC 3394)** | Wrapping keys with inputs of suitable block-aligned size | Input size, unwrap integrity checks, provider support |
| **AES Key Wrap with Padding (AES-KWP, RFC 5649)** | Key data to wrap does not meet basic AES-KW size constraints | Provider/format, padding, and integrity |
| **AEAD wrapping with AES-GCM** | Need ciphertext authentication and custom AAD | Nonce uniqueness, tag, context binding, and key usage |
| **RSA-OAEP key transport/wrapping** | Sender uses public key to protect a key for recipient | Hash/MGF, key length, private key protection, size limits |
| **KMS encrypt/wrap API** | Keep KEK managed inside KMS/HSM | Provider semantics, ciphertext blob, encryption context, IAM |
| **HSM native key object wrapping** | Move/backup key objects via approved token mechanism | Export policy, templates, key attributes, wrapped transfer |

**Do not choose AES-ECB or unauthenticated AES-CBC to "encrypt DEKs" in a DIY manner.** Never XOR a DEK with a long-term key and call it wrapping. Wrapped key formats must carry algorithm versioning and clear error checks.

### 5.1. AES-KW per RFC 3394

AES-KW is dedicated to wrapping **keying material**. Its basic form requires wrapped key data to have an appropriate size (multiple of 64 bits, minimum 128 bits); AES-128/AES-256 DEKs satisfy this. It includes an integrity check over the wrapped data, but **does not offer arbitrary tenant/record AAD the way AES-GCM does**.

**Example:** an AES-256 KEK is used with AES-KW to wrap an AES-256 DEK, then `wrappedDek` is stored alongside `kekVersion`. On unwrap, if the data was altered, the provider must report a verification/integrity error per the mechanism.

**Do not wrap arbitrary data payloads with AES-KW and treat it as general-purpose AEAD.** AES-KW is designed for key material with specific size/format constraints.

### 5.2. AES-KWP and Arbitrary-Length Inputs

AES-KWP includes padding and verification rules for data lengths that do not fit basic AES-KW constraints. Do not pad a DEK with zero bytes yourself and wrap with AES-KW without a standardized format and length verification rules; use an approved mechanism.

### 5.3. AES-GCM for Protecting Key Material

If using AEAD to encrypt a DEK, the provider/caller must guarantee **nonces are never reused with the same KEK**. **Key ID/version, purpose, tenant, and format version** can be placed in AAD using stable, unambiguous encoding.

**Do not put the raw KEK into AAD, logs, or metadata.** AAD is authenticated but **not encrypted/confidential**; include only necessary metadata, never secrets.

### 5.4. Asymmetric Wrapping

An RSA-OAEP public key can also protect a DEK for the holder of the corresponding private key. Depending on terminology, this public key acts as a **key wrapping/transport key**; the private key handles unwrap/decrypt. With asymmetric mechanisms, key hierarchy, lifecycle, and compromise risks must distinguish a **widely distributed public key** from a **strictly protected private key**.

**RSA-OAEP is not a variant of AES-KW.** Choosing RSA-OAEP, hybrid KEM/DEM, or KMS-supported mechanisms must adhere to protocol standards and provider capabilities; never invent key transport from textbook RSA.

## 6. Generating KEKs Securely

Key generation policy must define **algorithm, strength, generation boundary, export policy, key usage, owner, and cryptoperiod** before generating KEK material.

### 6.1. Generate Inside an Appropriate Protection Boundary

For long-lived or broad-scope KEKs, **KMS/HSM** is generally preferred to manage key material and restrict `Wrap/Unwrap` permissions. If policy requires the KEK to be **non-extractable**, it should be generated inside an approved boundary with export attributes **enforced by the provider**.

**A KEK generated inside the JVM and imported into an HSM does not have the same provenance as a KEK generated inside the HSM.** The key may have existed in heap, dumps, files, VM snapshots, or other copies prior to import.

### 6.2. Entropy Sources

- Use an approved **CSPRNG/DRBG** or KMS/HSM generator as supported.
- Never use `Math.random()`, `java.util.Random`, timestamps, PIDs, or usernames to create secret keys.
- Never equate "32 bytes" with "256 bits of entropy" if the source is predictable.
- Never silently fall back to a weak RNG when the provider/HSM is unavailable.
- For compliance requirements such as FIPS, evaluate the **certified module, version, mode, and operation scope**, not just the provider name.

### 6.3. Creation Metadata

Record **key ID/version, owner, tenant scope, algorithm/size, purpose, provider key reference, origin, `createdAt`, `activationAt`, `policyRevision`, approvalRef, and audit evidence**. Never store a **raw KEK** in inventory, YAML, Git, logs, or tickets.

### 6.4. Do Not Share a KEK Without Bounds

One KEK across all tenants, environments, and purposes expands the **blast radius**. Decisions to split KEKs by tenant, service, region, data classification, or purpose should reflect threat model, quotas, cost, and recovery capabilities. There is no universal "maximum DEKs per KEK" across all KMSs/ciphers; inspect algorithmic bounds, provider limits, and cryptoperiods.

## 7. Encryption Workflow Using KEK and DEK

A practical workflow typically spans three boundaries: **authorization**, **key operations**, and **data encryption**.

~~~mermaid
sequenceDiagram
    participant Client as Caller
    participant App as Data service
    participant Auth as Tenant/IAM policy
    participant KMS as KMS/HSM with KEK v3
    participant DB as Data store
    Client->>App: Request to store tenant A data
    App->>Auth: Check record write permission
    Auth-->>App: Allow/deny + trusted context
    App->>KMS: GenerateDataKey or Wrap(DEK) per policy
    KMS-->>App: Wrapped DEK + temporary DEK if API supports
    App->>App: AEAD Encrypt with DEK, nonce, and AAD
    App->>DB: Ciphertext + tag + nonce + wrapped DEK
    App->>DB: KEK keyId/version + format + context
    App-->>Client: Record reference, do not return raw key
~~~

**Step 1 — Authentication and authorization.** Caller may write only to permitted tenants/resources. Never let clients send a forged `tenantId` to select another tenant's KEK.

**Step 2 — Obtain/generate DEK.** The DEK must have proper entropy and profile-compliant key length; generated by application CSPRNG or supplied by KMS per API. When the provider returns a plaintext DEK, it should live only temporarily in trusted memory.

**Step 3 — Encrypt data with AEAD.** Use an appropriate nonce/IV, ensuring **(DEK, nonce) pairs never repeat** in AES-GCM/ChaCha20-Poly1305, and verify the tag on decryption. Bind AAD to data context when required by the architecture.

**Step 4 — Wrap DEK with KEK.** Call the policy-permitted key reference/version or alias. If the KMS supports **encryption context**, bind appropriate context per its semantics.

**Step 5 — Persist.** Store ciphertext, tag, nonce, wrapped DEK, algorithm/format version, KEK key reference/version, and metadata needed for recovery. **Never store raw DEK or KEK at rest alongside ciphertext.**

**Step 6 — Audit.** Record `operationId`, principal, key reference/version, purpose, tenant, result, and policy revision; never log plaintext, DEK, KEK, or credentials.

### Order of Operations Can Vary

Some KMSs support **GenerateDataKey**, returning both the wrapped DEK and a temporary plaintext DEK. If the application generates its own DEK, it can call **WrapKey/Encrypt** to receive the wrapped DEK. Each path differs in **where key material is generated, entropy responsibility, quotas, and plaintext exposure zones**, so never assume every provider shares identical APIs and semantics.

## 8. Decryption Workflow and Protecting the Unwrap Path

Decryption involves two distinct checks: **authorized access to data** and **ability to unwrap the DEK**. A flawed application can inadvertently turn KMS/HSM into a **decryption oracle** if it unwraps any wrapped DEK supplied by a caller.

~~~mermaid
sequenceDiagram
    participant Client as Caller
    participant App as Data service
    participant Policy as Resource + tenant policy
    participant Store as Storage
    participant KMS as KMS/HSM
    Client->>App: Read tenant A record X
    App->>Policy: Check read permission on X
    Policy-->>App: Allow/deny
    App->>Store: Fetch ciphertext + wrapped DEK + metadata
    Store-->>App: Record + KEK version + nonce + tag
    App->>App: Validate format and trusted context
    App->>KMS: Unwrap with key/version and policy context
    KMS-->>App: Temporary DEK or operation result
    App->>App: AEAD Decrypt + verify tag/AAD
    App-->>Client: Plaintext if all checks pass
~~~

### Key Rules

1. **Authorization before Unwrap:** verify the user/workload is authorized for the **actual record**, not based on a client-sent `keyId`.
2. **Exact version:** historical ciphertext must reference the KEK version that protected the DEK, or use a blob/format the provider can route safely.
3. **Validate metadata:** algorithm identifier, lengths, nonce, tag, key reference, tenant, and record context must be valid.
4. **Verify AEAD tag:** any authentication failure must refuse returning plaintext; never use unauthenticated decryption modes.
5. **Do not leak keys/plaintext in errors:** never echo wrapped keys, raw DEKs, KEKs, PINs, or sensitive stack traces to clients.
6. **Do not use revoked keys:** status in KMS/HSM and application policy must be checked close to time of use, avoiding stale caches/TOCTOU.

**If someone possesses both the raw KEK and wrapped DEK, KMS IAM can no longer stop them from unwrapping offline.** Thus the KEK must be protected at the key-material layer, not solely at the API layer.

## 9. Ciphertext Metadata and Proper Context Binding

An envelope encryption record needs **enough information for future decryption** without exposing secrets. Illustrative JSON example:

~~~json
{
  "formatVersion": 2,
  "tenantId": "tenant-42",
  "recordId": "invoice-0081",
  "dataAlgorithm": "AES-256-GCM",
  "dataKeyScope": "PER_RECORD",
  "dekMaterial": "NOT_STORED_IN_PLAINTEXT",
  "nonceB64": "<base64-of-12-byte-nonce>",
  "ciphertextAndTagB64": "<base64-of-aead-output>",
  "wrappingAlgorithm": "KMS_PROVIDER_BLOB",
  "kekKeyId": "billing-kek",
  "kekVersion": "v3",
  "wrappedDekB64": "<base64-of-wrapped-dek>",
  "contextVersion": 1,
  "aadFields": ["tenantId", "recordId", "formatVersion"]
}
~~~

**Do not use this exact structure as a production format.** This is a conceptual schema; `KMS_PROVIDER_BLOB` is a descriptive value, not a standard algorithm name. Strings in `<...>` are placeholders, not valid ciphertext bytes.

### 9.1. What Is AAD?

**AAD (Additional Authenticated Data)** is data authenticated alongside ciphertext in AEAD that is **not necessarily encrypted**. **Tenant ID, record ID, format version, and purpose** can be used to bind ciphertext to its context.

For example, if `tenantId` is in AAD, changing metadata from tenant A to tenant B while keeping the ciphertext/tag will cause AEAD verification to fail **if the application builds AAD consistently from a trusted identity source**.

### 9.2. Canonical Serialization

Never concatenate `tenantId + recordId` if fields can create ambiguous strings. You can use:

- A **length-prefixed** binary format.
- Fixed schema version, consistent UTF-8 encoding.
- Canonical encoding with explicit rules for field order, `null`, Unicode, and numbers.
- Exact AAD reconstruction between encryption and decryption.

**AAD does not replace authorization.** A client unauthorized for tenant B might still submit valid metadata of B; the application must independently verify **principal → tenant/resource**.

### 9.3. Binding at the KEK Layer

Basic AES-KW does not support AEAD-style AAD; do not assume `wrappedDek` is tightly bound to a tenant. If binding is required directly at **KMS wrap/unwrap**, use **encryption context/authenticated metadata** when supported by the provider and **enforce the same context** on decryption, or select a suitable wrapping format/protocol.

At the same time, data ciphertext needs its own AEAD tag/AAD; never assume authenticating only the wrapped DEK suffices to protect the whole record.

## 10. Java 17: AES Key Wrap for DEK and AES-GCM for Data

This example illustrates **two cryptographic layers** using Java 17 JCA/JCE:

- `AESWrap` (AES-KW, as supported by provider) uses an **AES-256 KEK** to wrap/unwrap an **AES-256 DEK**.
- `AES/GCM/NoPadding` uses the **DEK** to encrypt a message with a 96-bit random nonce and 128-bit authentication tag.
- **AAD** binds ciphertext to tenant/record and format version.
- Never print raw keys/plaintext to logs; tests verify tampered ciphertext rejects decryption.

**For local learning/testing only.** The KEK is generated inside the JVM to illustrate the API, **failing production requirements that KEKs stay inside KMS/HSM and be non-extractable**. In production, replace the wrapping layer with an approved provider/KMS, IAM, key versions, auditing, and scale-appropriate nonce control.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class EnvelopeKekDemo {
    static final SecureRandom RNG = new SecureRandom();
    static final int GCM_TAG_BITS = 128;
    static final int NONCE_BYTES = 12;

    record Payload(
            String kekVersion,
            byte[] wrappedDek,
            byte[] nonce,
            byte[] ciphertextAndTag) {}

    static SecretKey newAes256Key() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static byte[] aadFor(String tenantId, String recordId) {
        // Fixed example. Production: length-prefixed/canonical encoding,
        // disallowing untrusted input from injecting ambiguous delimiters.
        String context = "format=1\ntenant=" + tenantId
                + "\nrecord=" + recordId;
        return context.getBytes(StandardCharsets.UTF_8);
    }

    static Payload encrypt(
            byte[] plaintext, SecretKey kek, String kekVersion,
            String tenantId, String recordId) throws Exception {
        SecretKey dek = newAes256Key();

        // AES-KW is dedicated to keying material.
        Cipher wrapper = Cipher.getInstance("AESWrap");
        wrapper.init(Cipher.WRAP_MODE, kek);
        byte[] wrappedDek = wrapper.wrap(dek);

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(GCM_TAG_BITS, nonce));
        cipher.updateAAD(aadFor(tenantId, recordId));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        // Do not write raw DEK/KEK into payload.
        return new Payload(
                kekVersion, wrappedDek, nonce, ciphertextAndTag);
    }

    static byte[] decrypt(
            Payload payload, SecretKey kek, String expectedKekVersion,
            String tenantId, String recordId) throws Exception {
        if (payload == null || kek == null || expectedKekVersion == null
                || !expectedKekVersion.equals(payload.kekVersion())
                || payload.nonce() == null
                || payload.nonce().length != NONCE_BYTES
                || payload.wrappedDek() == null
                || payload.wrappedDek().length == 0
                || payload.ciphertextAndTag() == null
                || payload.ciphertextAndTag().length < 16) {
            throw new IllegalArgumentException("Invalid envelope metadata");
        }

        Cipher wrapper = Cipher.getInstance("AESWrap");
        wrapper.init(Cipher.UNWRAP_MODE, kek);
        SecretKey dek = (SecretKey) wrapper.unwrap(
                payload.wrappedDek(), "AES", Cipher.SECRET_KEY);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(GCM_TAG_BITS, payload.nonce()));
        cipher.updateAAD(aadFor(tenantId, recordId));
        return cipher.doFinal(payload.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        SecretKey kek = newAes256Key(); // DEMO ONLY: production uses KMS
        byte[] data = "Invoice record for tenant-42"
                .getBytes(StandardCharsets.UTF_8);
        Payload payload = encrypt(
                data, kek, "kek-v3", "tenant-42", "invoice-0081");

        byte[] recovered = decrypt(
                payload, kek, "kek-v3", "tenant-42", "invoice-0081");
        if (!Arrays.equals(data, recovered)) {
            throw new AssertionError("Decrypt mismatch");
        }

        // Alter record context while keeping blob -> AEAD rejects.
        boolean contextRejected = false;
        try {
            decrypt(
                    payload, kek, "kek-v3",
                    "tenant-42", "another-record");
        } catch (AEADBadTagException expected) {
            contextRejected = true;
        }
        if (!contextRejected) {
            throw new AssertionError("AAD tampering was accepted");
        }

        // Do not print raw key, DEK, plaintext, ciphertext, or PIN.
        System.out.println("KEK wrapping + AEAD verification: PASS");
        System.out.println("Wrapped DEK bytes: "
                + payload.wrappedDek().length);
    }
}
~~~

### 10.1. Results and Compatibility Conditions

**`Cipher.getInstance("AESWrap")`** is a transformation name supported by common JCA providers, but do not assume **every HSM/JDK/provider** supports it identically. Check algorithms, key sizes, wrapping mechanisms, and integrity conditions in the deployment environment. If the provider lacks support, **do not silently fall back to AES/ECB**.

**`Cipher.WRAP_MODE`** differs from **`ENCRYPT_MODE`**: wrapping returns an encrypted form of the appropriate key object; unwrapping returns a `Key` of the specified algorithm/type. If the wrapped blob was altered, integrity verification errors should be raised by the provider via an appropriate exception.

**`GCMParameterSpec(128, nonce)`** expects a 128-bit tag and 12-byte nonce. In the demo, the nonce is randomly generated for each encryption with a **fresh DEK**. Production requires a nonce strategy and limits on ciphertexts under the same DEK, especially across multiple nodes or VM snapshot restores.

**The demo uses fixed tenant/record data.** If building AAD with arbitrary inputs, use canonical encoding instead of string concatenation with `\n`; otherwise, values containing newlines can cause ambiguity.

### 10.2. What the Code Does Not Yet Address

1. **No KMS/HSM or non-extractability:** the KEK is created in the JVM and can be extracted if the process is compromised.
2. **No IAM or tenant authorization:** `tenantId` is just a string, proving nothing about caller rights to the record.
3. **No persistent storage, backup, or key inventory:** `kekVersion` is not an attested provider key reference.
4. **No full resource-bounded input validation:** production must enforce size limits on blobs, nonces, AAD, and metadata.
5. **Does not solve complete zeroization:** `SecretKey` and providers may retain key bytes in memory; Java does not guarantee wiping all copies. For production, limit lifetimes and use KMS/HSM appropriately.
6. **Does not simulate key compromise/rotation:** rewrap, re-encrypt, and revocation are separate workflows.
7. **`Payload` holds mutable byte arrays:** the demo record lacks defensive copying; production must control mutation, data sizes, and safe serialization/deserialization.

**Key lesson:** simply holding a raw KEK in application RAM to perform unwrapping expands the KEK exposure zone. Production models typically place the **KEK outside the application process**, letting the application receive **short-lived DEKs** when required by the architecture.

## 11. KEK in KMS/HSM: Where Does the Key Reside?

In production systems, a **long-lived KEK** is usually well-suited to management by **KMS or HSM** because it may protect many DEKs. However, the label "KMS-backed" or "HSM-backed" does not automatically define every data path and permission.

### 11.1. Common Models

| Design | Where Is the KEK Kept? | Where Is the DEK During Encryption? | What Must Be Verified |
| --- | --- | --- | --- |
| **Managed KMS wrapping key** | In service/provider per key class | Temporary plaintext DEK may exist in application | IAM, encryption context, key state, quotas, provenance |
| **HSM key object wrapping** | Inside HSM token/partition | May reside in HSM or application depending on workflow | PKCS#11 attributes, non-extractability, backups |
| **Local software KEK** | Inside process/secret store/file | Inside same process or service | Host threat model, key export, memory/dumps, rotation |
| **KEK derived from root secret** | Depends on root custody and KDF | DEK where designed | Context separation, root compromise, key version |
| **Asymmetric key transport** | Private unwrap key in KMS/HSM or recipient | Public wrap key may be distributed | Public-key binding, private key usage, OAEP params |

### 11.2. Non-Extractable Does Not Block API Misuse

A KEK whose raw bytes cannot be exported can still be **abused via the `Unwrap/Decrypt` API** if an attacker compromises a legitimate principal. The attacker can then extract many DEKs over time despite never seeing the KEK.

Therefore, enforce **IAM least privilege, tenant/resource authorization, minimum required operations, rate limiting, monitoring, and fast credential revocation**. Distinguish a **raw KEK exposure** incident from a **KMS API abuse** incident; both can lead to data disclosure, yet remediation steps differ.

### 11.3. KEK Import and BYOK

A KEK generated externally and imported into KMS is an **imported key**, not **generated inside KMS/HSM**, even though it is subsequently held in managed storage. Record **origin, key type, wrapping/import protocol, source copies, export policy, and audit evidence**.

If policy requires KEKs to be generated inside an HSM and be non-extractable, a key that once existed in a PEM/hex file or application RAM does not satisfy the generation-origin requirement simply by being imported later.

## 12. Key Inventory for KEKs and Wrapped DEKs

**A KEK without a reliable key inventory** turns rotation, recovery, and revocation into guesswork. Inventory should distinguish the **logical KEK** from **each key material version**.

### 12.1. Fields to Store

| Category | Example | Purpose |
| --- | --- | --- |
| Identity | `keyId`, `keyVersion`, `alias` | Right key material on wrap/unwrap |
| Scope | `ownerTeam`, `tenantScope`, `environment` | Reduce cross-tenant misuse |
| Algorithm | `algorithm`, `wrappingMechanism`, `keyUsage` | Prevent using KEK for wrong purpose |
| Custody | `providerKeyRef`, `generationBoundary`, `exportPolicy` | Verify KMS/HSM controls |
| Time | `createdAt`, `activationAt`, `newUseUntil`, `oldUseUntil` | Manage cryptoperiod |
| State | `lifecycleState`, `primaryForNewUse`, `revokedAt` | Stop new use and drive incident response |
| Governance | `policyRevision`, `approvalRef`, `custodian` | Trace decisions |
| Dependencies | `wrappedDekCount`, `dependentServices`, `backupRefs` | Rewrap, restore, destroy |
| Audit | `lastUsedAt`, `operationId`, `providerAuditRef` | Investigate and detect drift |

### 12.2. Example KEK Governance Record

~~~json
{
  "keyId": "billing-kek",
  "keyVersion": "v3",
  "keyClass": "KEY_ENCRYPTION_KEY",
  "algorithm": "AES-256",
  "wrappingPurpose": ["WRAP", "UNWRAP"],
  "ownerTeam": "billing-security",
  "tenantScope": "production/billing",
  "providerKeyRef": "kms://example/billing-kek/v3",
  "generationBoundary": "MANAGED_KMS_HSM",
  "exportPolicy": "NON_EXTRACTABLE",
  "lifecycleState": "PRE_ACTIVE",
  "primaryForNewUse": false,
  "createdAt": "2026-11-28T08:00:00Z",
  "activationAt": "2026-12-01T00:00:00Z",
  "newUseUntil": "2027-03-01T00:00:00Z",
  "oldUseUntil": "2027-09-01T00:00:00Z",
  "policyRevision": 18,
  "approvalRef": "KEY-ROTATION-281",
  "providerAuditRef": "kms-operation-1027"
}
~~~

This example is an **illustrative schema**, not a specific provider's API. `kms://...` is a placeholder. Attributes like `MANAGED_KMS_HSM` or `NON_EXTRACTABLE` should be recorded as **verified** only when supported by provider evidence for the exact key class and operation.

**Consistent timestamps:** `activationAt` is in the future relative to `createdAt`, so the sample record is **`PRE_ACTIVE`** and not yet primary. A newly created key is not automatically allowed to wrap new data.

## 13. Cryptoperiod: How Long Is a KEK Allowed to Wrap and Unwrap?

A key may **expire for creating new protection** while still being required to open old data. This is why we separate:

- **Originator-usage period:** window during which the KEK may **Wrap/Encrypt new DEKs**.
- **Recipient-usage period:** window during which **Unwrap/Decrypt of existing DEKs** is permitted per policy.

~~~text
Time UTC -------------------------------------------------------------------->

Created       Activation          Stop new Wrap          Stop old Unwrap
   |              |                     |                        |
   v              v                     v                        v
 Pre-active    ACTIVE: WRAP NEW     RETIRED: UNWRAP OLD        CLOSED
               + UNWRAP OLD        (only if policy allows)
                  |<-- new-use -->|<----- old-use extension ----->|
~~~

### 13.1. Time Boundaries

A consistent convention uses half-open intervals:

\[
\text{wrapNewAllowed} \iff activationAt \le now < newUseUntil
\]

\[
\text{unwrapOldAllowed} \iff activationAt \le now < oldUseUntil
\]

However, these two conditions alone are **insufficient**; add **state, permissions, purpose, tenant, policy revision, and compromise/revocation status**. At exactly `newUseUntil`, stop wrapping new DEKs with that version.

**Do not assume KMS has a "disabled yet still unwraps old" mode.** Some providers block **all operations** when a key is disabled. Design key lifecycle and migration plans around actual API semantics.

### 13.2. KEK Rotation and Key Versions

A logical key like `billing-kek` may have `v2` and `v3`. Version `v3` is chosen for new wraps, while `v2` remains permitted to unwrap old DEKs during transition. The **`current` alias** can point to `v3`, yet old wrapped DEKs must reference the right version or carry a ciphertext blob with metadata for safe provider routing.

**Changing an alias does not mean changing key material.** Rotation requires new key material, updated policy if needed, and backup verification; on compromise, stronger actions may be necessary.

## 14. KEK Rotation: Rewrap vs. Re-Encrypt

### 14.1. Normal Rotation

When a KEK approaches the end of its **originator-usage period** with no signs of key material compromise:

1. Create a **new KEK** via CSPRNG/KMS/HSM per policy with its own key ID/version.
2. Register it in inventory and verify algorithm, owner, purpose, IAM, backup/DR.
3. Activate the new KEK and switch **primary for new wrap**.
4. Stop using the old KEK for **wrapping new DEKs**, while retaining a policy-compliant path for unwrapping historical data.
5. **Rewrap** old wrapped DEKs to the new KEK over a trusted channel.
6. Update key versions/references and verify consistency across payload, database, and backups.
7. Test restore, close out old permissions, and destroy the old KEK once dependencies clear per retention.

### 14.2. What Is Rewrap?

**Rewrap** replaces the KEK protection layer around the same DEK:

~~~text
Before:
  ciphertext = AEAD_Encrypt(DEK_v1, data)
  wrappedDek = Wrap(KEK_v2, DEK_v1)

After:
  ciphertext = AEAD_Encrypt(DEK_v1, data)  # unchanged
  wrappedDek = Wrap(KEK_v3, DEK_v1)       # new wrapper
~~~

This avoids re-encrypting terabytes of data when the **DEK remains trusted**. Still, the application must verify transactions, auth, integrity, and ensure wrapped DEKs are never lost due to failed migrations.

### 14.3. What Is Re-Encrypt?

**Re-encrypt** replaces the **DEK** and creates new ciphertext:

~~~text
Before:
  ciphertext_v1 = AEAD_Encrypt(DEK_v1, data, nonce_v1)

After:
  DEK_v2 <- CSPRNG/KMS
  ciphertext_v2 = AEAD_Encrypt(DEK_v2, data, nonce_v2)
  wrappedDek_v2 = Wrap(KEK_v3, DEK_v2)
~~~

When a **DEK is exposed or suspected weak**, rewrapping the same DEK does not resolve confidentiality. Evaluate replacing the DEK and re-encrypting affected data. Data already read by an attacker **cannot regain confidentiality** through rotation alone.

### 14.4. Controlled Migration Diagram

~~~mermaid
flowchart TD
    A[Old KEK nearing end of new-use period] --> B[Key owner approves rotation plan]
    B --> C[Generate new KEK in KMS/HSM]
    C --> D[Activate new primary for Wrap]
    D --> E[Inventory wrapped DEKs + backups]
    E --> F{Evidence of DEK/KEK compromise?}
    F -->|No| G[Rewrap DEK under new KEK]
    F -->|Yes / risk not ruled out| H[Assess DEK replacement + re-encrypt]
    G --> I[Update key version / test decrypt]
    H --> I
    I --> J[Verify restore, tenant scope, audit]
    J --> K{Dependencies on old KEK remain?}
    K -->|Yes| E
    K -->|No| L[Retire/Destroy per retention]
~~~

**Be cautious with KMS re-encrypt APIs:** some providers support rewrapping from an old ciphertext blob to a new blob **without exposing the plaintext DEK outside the provider**, while others lack this operation. Never turn this into a blanket assumption across all systems.

## 15. When a KEK Is Compromised: Understanding Exact Incident Scope

This is one of the most critical aspects of key management. A compromised KEK can endanger **all DEKs wrapped under it** that an attacker can collect, yet actual damage depends on **wrapped DEK copies, API permissions, encrypted data, and time of exposure**.

### 15.1. Different Scenarios

| Scenario | What Does the Attacker Have? | Consequences to Assess | Typical Actions Considered |
| --- | --- | --- | --- |
| **Raw KEK exposed** | KEK bytes and possibly wrapped DEKs | Can unwrap collected blobs offline | Containment, rotate KEK; evaluate new DEKs/re-encrypt |
| **KEK + old wrapped DEKs exposed** | KEK and wrapped DEK copies prior to migration | Rewrapping current records **does not revoke** old copies | Assess collected data/ciphertext, replace DEKs when needed |
| **KMS API abused** | Credentials calling `Unwrap`, not necessarily raw KEK | Can retrieve DEKs via API within permissions at attack time | Revoke credentials, block access, inspect audit, assess returned DEKs |
| **DEK exposed** | Raw DEK for a set of ciphertexts | Can decrypt data under that DEK | Replace DEK and re-encrypt, address exposed data |
| **Wrapped DEK tampered** | Ability to edit blobs or metadata | Unwrap/tag may fail; DoS or confusion risk | Integrity validation, AAD/context binding, auth |
| **Single tenant compromised** | Permissions or data of that tenant | Can spread to other tenants if shared KEK/IAM is misconfigured | Tenant isolation, policy/role review, consider per-tenant KEK |

### 15.2. Why Rewrap Does Not Erase Attacker Copies

Suppose an attacker holds:

~~~text
oldKEK = KEK_v2
oldWrappedDEK = Wrap(KEK_v2, DEK_A)
oldCiphertext = AEAD_Encrypt(DEK_A, message)
~~~

After the incident, the application creates `KEK_v3` and stores `Wrap(KEK_v3, DEK_A)`. **The `oldWrappedDEK` already copied by the attacker remains in their possession.** Having `KEK_v2`, they can still recover `DEK_A` and decrypt `oldCiphertext`. No metadata revocation API makes an adversary forget those bytes.

Therefore, when a KEK is exposed alongside wrapped DEKs, **assess which DEKs and data may have lost confidentiality**; when risk requires, replace DEKs, re-encrypt, and verify copies/backups. **Rotation does not delete data already copied/read earlier.**

### 15.3. Containment Workflow

1. Identify **key ID/version**, owner, tenant/service, and everywhere the key material existed.
2. Block risky `Wrap/Unwrap` permissions, revoke compromised principals/sessions, and isolate API paths.
3. Distinguish **raw KEK export** from **API misuse** and **metadata/ciphertext blob exposure alone**.
4. Inspect KMS/HSM audits: operations, principals, key versions, ciphertext contexts, timestamps.
5. Generate new KEKs/DEKs as needed; never reuse exposed material under another alias.
6. Assess ciphertexts, wrapped DEKs, backups, and copies the attacker may have collected.
7. Execute migration, run negative tests, monitor stale caches, and close the incident with evidence.

**Never permanently delete the old KEK before identifying legitimate dependent data**, unless the organization deliberately accepts crypto-erasure under an appropriate workflow and risk model.

## 16. IAM, Key Owner, and Separation of Duties

A high-tier KEK is a sensitive asset, so **usage permissions** and **administrative permissions** must be separated.

| Role | Permitted Responsibilities/Actions | Should Not Have by Default |
| --- | --- | --- |
| **Key owner** | Define purpose, key policy, cryptoperiod, rotation/revocation | Raw KEK, unrestricted unwrap/delete permissions |
| **KMS/HSM custodian** | Create/backup/rotate per approval | Permission to read tenant data or sign business transactions |
| **Data service** | Scoped wrap/unwrap by workload, tenant, and purpose | Export KEK, alter root key policy |
| **Security approver** | Assess risk, sensitive approvals, incident handling | Delete audits or bypass IAM |
| **Data owner** | Retention, data classification, data access permissions | Control private/secret keys outside policy |
| **Auditor** | Read logs/metadata and verify compliance | Unnecessary Decrypt/Unwrap of data |

### 16.1. IAM at KMS/HSM Differs from Data Access Permissions

An application principal holding `Unwrap` **must not decrypt every ciphertext** without business authorization on the record. KMS may not know the application's authorization system. Enforce **least privilege, tenant/resource authorization, and key usage** at both layers.

### 16.2. Quorum Approval

Actions such as **exporting/importing root KEKs, changing policies to permit key extraction, recovering root material, or destroying a KEK protecting critical data** may require **M-of-N approval**, such as agreement from both Key Owner and Security alongside backup/retention confirmation.

**Quorum is not just two clicks in a UI.** The KMS/HSM or execution broker must **block the actual operation** without approvals and also protect permissions to change thresholds/approver lists. For **emergency containment**, an independent authorized revoke/disable path may exist so containment does not wait on data-destruction quorums.

### 16.3. Break-Glass and Response Time

If an attacker is invoking `Unwrap` illicitly, runbooks must allow blocking the principal or API path **immediately**, with auditing and post-action review. **Destroying a root KEK** is a separate decision: it can cause data loss and requires dependency preflight and proper approvals.

## 17. Backups, High Availability, and Crypto-Erasure

KEKs must be protected against exposure while also **protected against accidental loss** if data/backups still rely on them.

### 17.1. Backing Up KEKs Securely

An HSM/KMS may support **replication, backup, secure transfer, or disaster recovery** per provider capabilities. Do not assume non-extractable means "cannot be backed up"; likewise, do not deduce from backup availability that raw KEKs can be exported freely.

Verify:

- Does the backup mechanism use **protected/wrapped key material** via an official scheme?
- Who holds **recovery credentials/root of trust**, and is dual control enforced where needed?
- Does backup/restore preserve **key versions, attributes, permissions, and audit traceability**?
- Do copies reside in approved data zones/regions and comply with retention?
- Are **restore rehearsals** run to prove historical ciphertexts still decrypt?

### 17.2. Availability and Performance

If every decrypt request must call KMS to unwrap a DEK, the system bears KMS **latency, quotas, network, and availability**. Short-lived **DEK caching** in trusted memory can be considered if the threat model allows, yet caching lengthens DEK lifetime in the application, expands memory compromise impact, and delays immediate revocation.

No single cache configuration is "universally safe" for every environment. Choose TTL, scope, best-effort zeroization, metrics, and key versions per policy.

### 17.3. What Is Crypto-Erasure?

**Cryptographic erasure** renders data undecryptable by eliminating the keys needed to decrypt it, **assuming no recoverable key copies remain and data was properly protected by design**.

Destroying a KEK can render wrapped DEKs unopenable, but cannot guarantee crypto-erasure if:

- Copies of the KEK or DEK exist in backups, RAM dumps, or with an attacker.
- Another copy of the DEK remains in plaintext.
- Data encrypted under another key/version still exists.
- The HSM/KMS key is merely `Disabled` while key material remains intact.

**Do not confuse revoke, disable, retire, and destroy.** Each carries different semantics and recovery risks.

## 18. Monitoring and Auditing for KEKs

A well-managed KEK layer requires visibility into **who is wrapping/unwrapping, whether the right versions are used, whether dependent data remains, and whether anomalies occur**.

### 18.1. Illustrative Audit Event

~~~json
{
  "eventType": "KEK_UNWRAP",
  "keyId": "billing-kek",
  "keyVersion": "v3",
  "principal": "billing-data-service",
  "tenantScope": "production/billing",
  "resourceRef": "invoice-0081",
  "operationId": "unwrap-20261128-001",
  "policyRevision": 18,
  "providerKeyRef": "kms://example/billing-kek/v3",
  "result": "SUCCESS",
  "recordedAt": "2026-11-28T10:00:00Z"
}
~~~

This is an illustrative event, not a standard cloud provider log. Never log raw KEK/DEK, plaintext, passwords, tokens, or wrapped DEKs unnecessarily. Key IDs, tenant metadata, and access patterns can also be sensitive and require audit read access control.

### 18.2. Useful Alerts

| Metric | Why Monitor? |
| --- | --- |
| **Unwrap volume spike** | Potential API abuse or bulk DEK extraction |
| **Unexpected principal** | Unauthorized workload calling KMS |
| **Cross-tenant key usage** | KEK used outside its intended data scope |
| **Old KEK used for new wrap** | Node has not switched primary or policy cache is stale |
| **Revoked KEK accessed** | Bypass path or unsynchronized permissions |
| **Key version mismatch** | Wrapped DEK points to wrong key version |
| **Wrapping integrity failure** | Corrupted/tampered blob or wrong key/context |
| **KMS throttling/latency** | Impacts availability, may trigger retry storms |
| **Rewrap backlog** | Many DEKs/backups still depend on old KEK |
| **Missing provider audit** | Hard to reconcile actor and executing key |
| **Backup restore failure** | Risk of data loss upon retire/destroy |
| **Policy revision drift** | IAM/alias/key state inconsistent across nodes |

### 18.3. Testing Denied Access

Include negative tests using test accounts and keys:

- Principal lacking `Unwrap` must be rejected by KMS/HSM.
- Tenant A cannot read tenant B's record even via the same backend service.
- Retired key versions can no longer **wrap new data**.
- Revoked/disabled keys cannot be used out of policy.
- Tampered wrapped DEK or invalid AEAD tag must reject without returning plaintext.
- API paths bypassing approval/quorum must be blocked.
- KMS unavailability must not fall back to raw KEKs in files as a "quick fix."
- `current` alias must not cause historical records to unwrap under the wrong version.

## 19. Real-World Scenario: Rotating the KEK of a Multi-Tenant Storage System

A SaaS company stores documents for thousands of tenants. Each document is encrypted with a **dedicated DEK**, and DEKs are wrapped by **per-tenant KEKs** in KMS. Some tenants have 7-year data histories and backups in another region.

### Phase A — Current State

Key inventory records:

~~~text
tenant-A / billing-kek / v2
  state: ACTIVE
  role: WRAP_NEW + UNWRAP_OLD
  wrapped DEKs: 2,400,000
  backups: region-1, region-2
  owner: billing-security

tenant-B / billing-kek / v4
  state: ACTIVE
  role: WRAP_NEW + UNWRAP_OLD
  wrapped DEKs: 900,000
  backups: region-2
~~~

These two entries merely illustrate counts and scope. **An identical logical key alias across tenants must not be assumed to share material** when key references are separate.

### Phase B — Normal Rotation for Tenant A

The owner prepares KEK `v3` for tenant A in KMS and ensures **key generation, IAM, rotation approval, activation time, provider reference, and backup recovery** follow policy. Once `v3` is Active, new data is wrapped under `v3`; `v2` is no longer primary for new wraps.

A job **rewraps** old DEKs from `v2` to `v3`, validating record state via transactions/versions. If a worker retries a job after a timeout, it must recognize **already-rewrapped blobs** instead of wrapping endlessly or overwriting metadata incorrectly.

### Phase C — Backups and Encrypted Data

Do not scan only the primary database. Backups and snapshots still containing wrapped DEKs under `v2` must be migrated or retained under policy to allow recovery per retention. After migration, run a **restore rehearsal**, verify arbitrary tenant A records, and validate blobs/AAD.

Only when no dependencies remain or an authorized crypto-erasure decision exists should `v2` be retired/destroyed per procedure. Never delete a KEK merely because the primary database rewrap metric reports `100%`.

### Phase D — Hypothetical Incident

Later, a principal authorized to unwrap tenant A is found to have been compromised for one hour. Security revokes credentials/sessions and checks KMS audits to see **which DEKs were unwrapped or exposed**. If the attacker had only API access without obtaining the raw KEK, risk may center on retrieved DEKs; if they obtained the **raw KEK alongside wrapped DEKs**, the scope may be much wider.

The organization decides where to **replace DEKs and re-encrypt**, where to rotate permissions/KEKs, and assesses exfiltrated data. **Never declare "we rewrapped, so data is no longer exposed."**

### Phase E — Audit and Improvement

The owner tracks **KEK versions, activation timestamps, rewrap backlogs, restore errors, IAM drift, and anomalous unwraps**. Operations updates playbooks to distinguish KEK material compromise from KMS principal compromise.

**Lesson learned:** KEKs establish a strong governance layer, yet real security depends on **trusted metadata, strict access control, key separation, verified migration, and incident response that never confuses rewrap with re-encrypt**.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using one AES key as both DEK and KEK for all data | Expands exposure scope, violates purpose separation | Separate KEK and DEK per policy |
| Generating KEK with `Random` or timestamps | Predictable keys | CSPRNG/KMS/HSM |
| Hardcoding KEK in Git or config | Attacker obtains key material | KMS/HSM, secret handling, and IAM |
| Using AES-ECB to wrap DEK | Lacks proper protection and integrity | Standard AES-KW/KWP or KMS wrapping |
| Using AES-GCM to wrap while reusing nonces under the same KEK | Can break security | Nonce strategy/limits or standard wrapping mechanism |
| Assuming AES-KW automatically binds tenant/record | Blob reused in wrong context | Authorization + proper context/AAD binding |
| Letting client send `keyId` and unwrapping arbitrarily | KMS turns into a decryption oracle | Resource/tenant authorization and allowed key mapping |
| Switching `current` alias without storing version | Unable to unwrap historical records | Stable key ID/version on payload |
| Creating new KEK while reusing compromised material | Compromise persists | Fresh key material and incident response |
| Rewrapping compromised DEK without re-encrypting | Attacker still holds DEK | Replace DEK and ciphertext when needed |
| KEK + old wrapped DEKs exposed, then only rewrapping current ones | Attacker holds old wrapped keys | Assess exposed data and replace DEKs |
| Destroying KEK before checking backups | Loss of decryption capability | Dependency inventory and restore tests |
| Assuming non-extractable HSM cannot be abused | Attacker invokes `Unwrap` via API | IAM, quotas, app auth, and audit |
| Assuming every disabled KMS key still unwraps old data | Recovery fails | Verify provider semantics and retention |
| Logging raw DEK/KEK or plaintext as evidence | Expands secret exposure | Log only metadata and key references |
| Skipping AEAD tag verification | Returns tampered/forged plaintext | AEAD decrypt must verify before use |
| Not controlling nonces under the same DEK | AEAD security at risk | Nonce uniqueness and usage limits |
| Wrong tenant AAD or non-canonical metadata | Confusion or verification failures | Format/version/canonical encoding |
| Falling back to in-process KEK on HSM timeout | Security downgrade | Approved fail-closed/DR |
| Treating every unwrap error as key-not-found and trying arbitrary keys | Confusion, oracle, wider error surface | Controlled error handling, exact key reference |

## 21. Key Encryption Key Implementation Checklist

- [ ] Clearly defined **KEK as a wrapping key**, distinct from data DEKs and private signing keys?
- [ ] KEK has **owner, tenant scope, purpose, generation policy, key version, and cryptoperiod**?
- [ ] KEK generated via **CSPRNG** or KMS/HSM, matching exportability/security boundaries?
- [ ] Uses **AES-KW/AES-KWP, approved AEAD wrap, or provider KMS wrap API**, never custom ECB/XOR?
- [ ] If using AEAD to wrap, are nonce uniqueness and AAD format strictly managed?
- [ ] If using AES-KW, is it understood that basic AES-KW **lacks tenant/record AAD**?
- [ ] DEKs have sufficient entropy and are separated by purpose/tenant/object or approved scope?
- [ ] AES-GCM/ChaCha20-Poly1305 data encryption uses proper **nonces, tags, and usage limits**?
- [ ] Encryption/decryption enforces **tenant/resource authorization** beyond KMS IAM?
- [ ] Ciphertext stores proper **algorithm version, KEK key ID/version, wrapped DEK, nonce/tag, and context**?
- [ ] AAD is constructed from **trusted metadata sources** with consistent serialization?
- [ ] KEK never outputs raw bytes to files, environment variables, crash dumps, logs, or tickets?
- [ ] IAM separates `Wrap/Unwrap`, admin policy, delete, and key generation under least privilege?
- [ ] Root KEK export/delete/recovery actions require quorum approval/SoD per risk tier when needed?
- [ ] Plans cover **activation, rotation, retired/decrypt-old, revocation, and destruction** per actual API?
- [ ] Rotation distinguishes **rewrap DEK** from **new DEK + re-encrypt**?
- [ ] Before destruction, **wrapped DEKs, ciphertexts, backups, snapshots, and restore dependencies** are inventoried?
- [ ] Separate runbooks exist for **raw KEK compromise**, **API abuse**, and **DEK compromise**?
- [ ] Audits record actual key ID/version, principal, operation, tenant, and result without logging secrets?
- [ ] Tested **wrong tenant, wrong key version, tampered wrapped DEK, wrong AAD, revoked key, no fallback**?
- [ ] HA/DR, backup/restore rehearsals, rate limits, and alerts for unwrap spikes are in place?
- [ ] Policy distinguishes **Disable, Retire, Revoke, Destroy, and Crypto-erasure**?

## 22. Self-Check Questions

**1. How does a KEK differ from a DEK?**  
The DEK encrypts business data; the KEK protects the DEK or other keying material. The two types should have separate key usages and lifecycles.

**2. Why does envelope encryption typically use separate DEKs wrapped by a KEK?**  
It separates bulk encryption from high-level key governance, allows protecting KEKs inside KMS/HSM, and enables rotating the wrapping layer while the DEK remains trusted.

**3. Does AES-KW automatically authenticate tenant/record IDs?**  
No. Basic AES-KW checks integrity of the wrapped key but has no contextual AAD like AEAD. Context/authorization must be enforced at the appropriate layer.

**4. When should AES-KWP be used instead of AES-KW?**  
When the keying material to wrap does not meet basic AES-KW size requirements and the provider supports the padded mechanism.

**5. What must be verified on decryption for DEK-encrypted data?**  
Resource/tenant read authorization, key/version, format, AAD/nonce, and the AEAD **authentication tag** before returning plaintext.

**6. If a KEK is exposed, is creating a new KEK and rewrapping DEKs sufficient?**  
Not automatically. If an attacker holds the old KEK and old wrapped DEKs, they can still recover the DEKs. Assess new DEKs/re-encryption and potentially exfiltrated data.

**7. When a DEK is compromised while the KEK remains safe, what is the appropriate action?**  
Evaluate replacing the DEK and re-encrypting affected data. Merely rewrapping the same DEK does not make it secret again.

**8. Is a non-extractable KEK inside an HSM guaranteed safe from misuse?**  
No. An attacker can compromise a credential authorized to call `Unwrap` and extract DEKs via the API. IAM and business authorization are required.

**9. Should an old KEK be deleted right after switching the alias to a new key?**  
No. Backups/ciphertexts may still hold wrapped DEKs under the old version; check dependencies, rewrap, and verify restores per retention.

**10. Does AAD replace tenant access control checks?**  
No. AAD authenticates ciphertext context but does not prove the caller is authorized to read the data.

**11. Why should a KEK not be generated inside the JVM for systems requiring an HSM?**  
Key material has existed in process/heap memory and could be captured via dumps or host compromise. Non-extractability must be enforced inside the approved boundary.

**12. If the KMS fails, can a hex-encoded KEK stored in an environment variable be used to keep the service running?**  
Never fall back that way silently. Use approved fail-safe, HA, or DR strategies without downgrading security.

## Key Takeaway

**A Key Encryption Key (KEK) is a key dedicated to protecting other keys, especially DEKs in envelope encryption.** A KEK allows separating **data encryption via DEKs** from **key material governance and Wrap/Unwrap permissions in KMS/HSM**. Proper design requires a secure wrapping mechanism such as **AES-KW/KWP, AEAD wrapping, or an appropriate KMS provider API**, combined with **key IDs/versions, authenticated metadata, tenant authorization, nonce discipline, and auditing**. Across the **key lifecycle**, manage **generation, activation, cryptoperiods, rotation, revocation, and destruction**; during rotation distinguish **rewrap** from **re-encrypt**, and during compromise remember **attackers may retain old KEKs/DEKs/wrapped DEKs**. Combining **Key owners, separation of duties, quorum approvals, backup/DR, key inventory, and incident response** turns the KEK into a verifiable layer of defense—rather than a high-value secret nobody knows how to replace or revoke.
