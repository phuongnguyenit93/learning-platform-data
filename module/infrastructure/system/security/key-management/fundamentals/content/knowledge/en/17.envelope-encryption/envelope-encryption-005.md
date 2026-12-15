# DEK Wrapping — Wrapping Data Encryption Keys in Envelope Encryption

## 1. What Is DEK Wrapping?

**DEK wrapping** is the process of **protecting a Data Encryption Key (DEK)** with another key or protection mechanism, typically a **Key Encryption Key (KEK)**. The result is a **wrapped DEK**: data representing a protected DEK that can only be recovered through an authorized **unwrap** operation. The goal is to **avoid storing or distributing plaintext DEKs persistently** in databases, object storage, messages, or backups.

In **envelope encryption**, there are two layers of protection:

1. **Data layer:** the DEK is a symmetric key (e.g., AES-256) used to encrypt and authenticate payloads with **AES-GCM** or an approved AEAD.
2. **Key layer:** the KEK sits under the control of a **KMS/HSM** or an approved protection mechanism; it protects the DEK via **key wrapping** or an equivalent integrity-protected key encryption mechanism.

For example, a Java system stores encrypted invoices in a database. Each data domain has its own DEK; the application encrypts invoices with the DEK, then stores **ciphertext + nonce/tag + wrapped DEK + key reference**, never saving the plaintext DEK. When an authorized user reads, the system calls the KMS to recover the DEK under proper permissions, then decrypts the data and verifies the authentication tag.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic connects symmetric cryptography, asymmetric cryptography, digital signatures, **KMS/HSM, access control, auditing**, and the key lifecycle from **generation, provisioning, storage, usage, rotation, and revocation to destruction**. DEK wrapping reduces how much key material must reside inside the most sensitive management zone, yet **does not replace protecting plaintext DEKs in memory or data access authorization**.

> **Principle:** **Encrypt payloads with the DEK; wrap the DEK with the KEK.** Never confuse changing the KEK with changing the DEK; never treat a wrapped DEK as a secret format needing no metadata; and never treat a KMS "success" response as proof that the caller is authorized to read every business record.

## 2. Four Core Components and Trust Boundaries

| Component | Role | Protection Requirements |
| --- | --- | --- |
| **DEK** | Directly encrypts/decrypts data via AEAD | Secret; limit invocation counts and plaintext exposure duration |
| **KEK** | Wraps/unwraps the DEK; may be symmetric or an appropriate private key | Secret and strictly governed, typically in KMS/HSM; never distributed freely |
| **Wrapped DEK** | Protected representation of the DEK | Can be stored alongside ciphertext, but needs anti-substitution protection and exact key/context binding |
| **Envelope metadata** | Key ID/version, algorithm, nonce, tag, context, format | Must ensure integrity and unambiguous interpretation |

A record typically follows a conceptual structure:

~~~text
Envelope
  version
  payloadAlgorithm             -> AES-256-GCM
  keyWrapAlgorithm             -> AES-KW / KMS-managed / ...
  keyReference                 -> Authorized KEK ID or key version
  wrappedDek                   -> Wrapped DEK
  payloadNonce                 -> Separate nonce for payload encryption
  payloadCiphertextAndTag      -> Ciphertext and authentication tag
  bindingMetadata              -> tenant, recordId, purpose, schemaVersion
  wrapNonceAndTag              -> Present only when required by the wrapping scheme
~~~

**Note:** This is a **conceptual pattern**, not a single mandatory standard format across all KMSs. AES-KW has no external nonce in the way AES-GCM does; a KMS API may return an opaque ciphertext blob containing internal metadata and require an encryption context on unwrap.

### 2.1. Not All Three "Keys" Are the Same

- **DEK:** Key that opens the data ciphertext; may be generated per tenant, object, dataset, or session per design.
- **KEK:** Key that wraps the DEK; may have one or multiple versions, each protecting many DEKs.
- **KMS key resource / alias:** Resource identifier or service reference. An alias can change targets, whereas the **actual key ID/version** must be tracked for recovery and investigation.

In a KMS, the terms **"data key"**, **"KMS key"**, and **"encrypted data key"** carry distinct API meanings. Never assume every blob returned by a KMS is an AES key that can be passed directly into **`Cipher.init`**.

### 2.2. Data and Key Flow Diagram

~~~mermaid
flowchart TD
    OWNER["Application owner + Data owner<br/>data scope and key policy"] --> APP["Java application"]
    APP --> RNG["Generate fresh symmetric DEK<br/>CSPRNG / KMS GenerateDataKey"]
    RNG --> AEAD["AEAD: encrypt payload<br/>AES-GCM with fresh nonce"]
    RNG --> WRAP["Wrap DEK with KEK<br/>per KMS/HSM policy"]
    KEK["Managed KEK<br/>KMS/HSM"] --> WRAP
    AEAD --> STORE["Storage: ciphertext, tag, nonce,<br/>wrapped DEK, key reference, metadata"]
    WRAP --> STORE
    STORE --> READER["Authenticated reader<br/>with verified data permissions"]
    READER --> UNWRAP["KMS/HSM unwrap DEK"]
    KEK --> UNWRAP
    UNWRAP --> DECRYPT["AEAD decrypt + verify tag/AAD"]
    STORE --> DECRYPT
~~~

This diagram illustrates a **conceptual flow**, not claiming that every KMS always returns plaintext DEKs. Some provider architectures execute data operations inside the protected boundary or expose only key handles. Check the API capabilities of your specific system.

## 3. Threat Model: What Risks Does DEK Wrapping Protect Against?

### 3.1. Attacker Obtains Only the Database or Object Storage

Suppose an attacker steals **payload ciphertext, wrapped DEK, nonce, tag, and metadata**, but lacks the **KEK or KMS unwrap permissions**, while primitives, key strength, and nonce usage are sound.

In this model, the attacker cannot extract the raw DEK merely by reading the wrapped DEK field, preventing payload decryption. This is the primary benefit of envelope encryption when data and KEK live inside **two separate access boundaries**.

However, if the attacker holds **another plaintext copy**, raw DEKs from caches, or IAM grants to unwrap, wrapping no longer provides that barrier.

### 3.2. Attacker Compromises an Application Permitted to Unwrap

If a workload identity is permitted by the KMS to **Unwrap**, an attacker compromising the application can request DEK unwrapping and read plaintext within the API/permission scope.

Therefore, enforce:

- **IAM/KMS least privilege** by key resource, operation, workload, and environment.
- **Business authorization** before fetching ciphertext: user, tenant, record, and purpose.
- Binding **encryption context/AAD** to trusted metadata if supported by the mechanism.
- Limiting DEK caches, auditing Unwrap operations, and monitoring abnormal behavior.
- Blast-radius containment such as per-tenant or per-domain KEKs/DEKs when appropriate.

**The KMS does not automatically know which user may view which invoice** merely because the application passes a valid key ID.

### 3.3. Attacker Steals the Raw DEK or KEK

| Compromised Material/Privilege | Typical Risk | Remediation Direction |
| --- | --- | --- |
| **Raw DEK of a data domain** | Can open stolen ciphertexts within that domain | Stop new Encrypts, generate a new DEK, assess re-encrypting data |
| **Raw KEK** | Can unwrap DEKs protected by that KEK if wrapped blobs are held | Inventory scope, rotate KEK, assess exposed DEKs/ciphertexts—do not merely rewrap |
| **Permission to call KMS Unwrap** | Gains access to DEKs the principal may unwrap | Revoke grants/credentials, inspect logs and returned outputs |
| **Only wrapped DEK exposed** | Depends on primitive; with proper wrapping and safe KEK, does not directly leak DEK | Review permissions and metadata; check for swapping/read risks |
| **Application cache holding plaintext DEK** | Exposes data regardless of how well KMS protects the KEK | Shorten cache duration, protect processes/dumps, rotate as needed |

**Destroying a KEK after compromise does not erase the copy the attacker already stole.** If they captured the KEK and wrapped DEKs, historical data may still be readable outside KMS. Likewise, simply rewrapping **that same exposed DEK** under a new KEK does not restore confidentiality to old ciphertexts.

## 4. How Key Wrapping Differs from Data Encryption

The term **wrap** usually refers to an operation protecting **key material** with dedicated integrity/format checks. In Java JCE you encounter **`Cipher.WRAP_MODE`** and **`UNWRAP_MODE`**; in KMSs, providers may expose **`Encrypt/Decrypt`**, **`GenerateDataKey`**, **`ReEncrypt`**, or **`WrapKey`** depending on their design.

| Criterion | Encrypting Payload with DEK | Wrapping DEK with KEK |
| --- | --- | --- |
| **Primary input** | Application data of arbitrary length | DEK key material needing protection |
| **Key used** | DEK | KEK or suitable public key/KEM context |
| **Algorithm** | AEAD such as AES-GCM | AES-KW, AES-KWP, AEAD wrap, RSA-OAEP, or KMS-managed per requirements |
| **Output** | Ciphertext, authentication tag, nonce | Wrapped key blob and unwrap metadata |
| **Permissions** | Record read/write rights and DEK usage | KMS/HSM Wrap/Unwrap permissions on KEK |
| **Rotation** | Changing DEK typically requires **re-encrypting payload** | Changing KEK can require only **rewrapping DEK** |

**Never call encrypting payload with a DEK "DEK wrapping."** **Never call any Base64 string holding a DEK a wrapped DEK:** Base64 is encoding, providing zero confidentiality protection.

### 4.1. A Wrapped DEK Does Not Authenticate Reader Permissions

A validly generated ciphertext/tag can be **copied** by an attacker to another record. If the application skips tenant and record ID checks, the ciphertext can be misused out of context even though the DEK never leaked.

Therefore, **payload AAD** and, whenever possible, **wrapping context** must be bound unambiguously to **tenant, purpose, record key/ID, and format version**. These fields must come from a trusted source; never let clients choose a tenant and grant Unwrap based on that input.

## 5. Mechanisms Used to Wrap DEKs

No single wrapping algorithm fits every environment. What matters is **confidential key encryption, integrity verification, context control, protection against algorithm confusion, and operational soundness**.

| Mechanism | Characteristics | When to Use | What to Watch |
| --- | --- | --- | --- |
| **AES Key Wrap (AES-KW, RFC 3394)** | Purpose-built for wrapping key material in 64-bit multiples (with RFC minimum length) | AES DEKs of valid length supported by provider | No external AAD; specialized integrity check, not for arbitrary payloads |
| **AES Key Wrap with Padding (AES-KWP, RFC 5649)** | Allows wrapping key data of more flexible lengths | Key material not matching basic AES-KW length constraints | Provider/format and padding rules must be exact |
| **AES-GCM for wrapping DEK** | AEAD with nonce, tag, and AAD | When design needs explicit authenticated context via evaluated APIs | **Never reuse nonces under the same KEK**; store nonce/tag accurately |
| **RSA-OAEP** | Uses authenticated public key to encrypt a small secret | Protecting a DEK for a recipient with a matching private key | Plaintext size limits; OAEP parameters must match, avoid raw RSA |
| **KMS-managed envelope wrapping** | Service holds KEK, returns encrypted data key/blob | Systems using KMS/HSM as trust boundary | Blob may be opaque; IAM, encryption context, and key ID follow API |
| **HPKE/KEM-based envelope** | KEM/KeyAgreement + KDF + AEAD per protocol | Sharing DEKs across boundaries not sharing a KEK | Must authenticate recipient public key and use valid suite configuration |

### 5.1. AES-KW and AES-KWP: Not AES-GCM

AES-KW is designed to wrap blocks of key material meeting its size requirements; a **32-byte AES-256 DEK** is a standard case. Its output includes an **integrity check** and does not use an application-supplied nonce like AES-GCM.

**AES-KWP** extends support to other lengths using padding. When used, ensure unwrapping applies the **exact same algorithm** used for wrapping—never guess multiple algorithms or allow uncontrolled fallbacks.

AES-KW/KWP do not natively carry **tenant/record AAD** like AES-GCM. To bind a wrapped DEK to a specific tenant, use **supplementary context controls** such as authenticated metadata, KMS encryption context, or per-tenant KEK partitioning. Never claim AES-KW automatically binds all external metadata outside the blob.

### 5.2. Wrapping DEKs with AES-GCM Requires a Separate Nonce

If choosing AEAD wrapping, an AES-GCM KEK can encrypt the serialized DEK as plaintext along with a **wrap nonce, wrap tag**, and well-defined AAD.

**The wrapping nonce is not the payload nonce.** A system may have:

- **Payload nonce** for AES-GCM using the DEK.
- **Wrap nonce** for AES-GCM using the KEK.

These two nonces belong to **two encryption operations with two different keys** and must be managed per key; never reuse one nonce under the same KEK across multiple DEKs. For KEKs performing massive numbers of wraps, pay special attention to **uniqueness management and usage limits**.

### 5.3. Wrapping DEKs with a Public Key

In hybrid encryption, a recipient's public key can protect a DEK:

- **RSA-OAEP:** encrypts small DEKs fitting OAEP limits under an authenticated RSA public key.
- **HPKE:** uses KEM/KDF/AEAD per protocol suite and mode, not DIY "EC encrypt."

A DEK ciphertext created under a public key **does not prove it was sent to the intended recipient** if the public key was substituted. Rely on trusted public key sources such as PKI, trust registries, or protocol-level authentication. Public keys are not secret, yet **their authenticity is mandatory**.

## 6. Generating and Wrapping DEKs in a Real System

Two common architectures exist: **the application generates the DEK and sends it to a service to wrap**, or **the KMS generates the DEK and returns both plaintext DEK and encrypted/wrapped DEK** when supported by the API.

### 6.1. Model A — Application Generates the DEK

1. **Application authorization:** verify the write operation belongs to the right principal, tenant, environment, and purpose.
2. **Generate DEK:** create an AES key of sufficient strength using an approved CSPRNG/provider; never use timestamps or IDs as secrets.
3. **Encrypt payload:** generate an appropriate fresh nonce, build AAD from trusted data, encrypt with AEAD.
4. **Wrap DEK:** use a KEK or KMS/HSM per an approved wrapping mechanism.
5. **Persist envelope:** write payload ciphertext, tag, nonce, wrapped DEK, key reference, version, and metadata for future reading.
6. **Minimize raw DEK lifetime:** clear controllable copies; avoid logs, dumps, and prolonged caches. Never claim the JVM wipes every copy.

If the application must transmit a **raw DEK** to the KMS for wrapping, that widens the transit path requiring protection. Some designs require **generating the DEK inside the KMS** to narrow this surface.

### 6.2. Model B — KMS GenerateDataKey

Some managed KMSs provide an API akin to **GenerateDataKey**. When authorized and properly parameterized, the service returns:

- **Plaintext data key:** raw DEK for short-lived application use to encrypt the payload.
- **Encrypted data key / ciphertext blob:** the DEK protected under the corresponding KMS key.

The application uses the plaintext DEK briefly, saves the encrypted data key with the ciphertext, and **never saves the plaintext DEK**. On subsequent reads, it calls the appropriate KMS API to unwrap the key blob.

**Caution:** APIs, field names, and capabilities differ across providers. Some KMSs offer a mode **returning only the encrypted data key** or perform encryption server-side. Never assume all KMSs enforce the same plaintext length limits or encryption contexts.

### 6.3. Conceptual Write Sequence

~~~mermaid
sequenceDiagram
    participant U as User / upstream
    participant APP as Java service
    participant IAM as Authorization
    participant KMS as KMS/HSM
    participant DB as Database
    U->>APP: Write data for tenant A, record 42
    APP->>IAM: Check write access for tenant A / record 42
    IAM-->>APP: Allow
    APP->>KMS: GenerateDataKey(keyRef, trustedContext)
    KMS-->>APP: Temporary plaintext DEK + encryptedDataKey
    APP->>APP: AES-GCM encrypt(payload, nonce, trustedAAD)
    APP->>DB: Envelope v1: encryptedDataKey, ciphertext, nonce, tag, keyRef
    Note over APP: Minimize plaintext DEK lifetime; never log raw key
~~~

If the **KMS returns an error** or authorization fails, **never fall back to a static DEK** or plaintext storage just to keep the application "working."

## 7. Unwrapping DEKs and Decrypting Safely

Reading data adds steps beyond simply calling KMS Decrypt:

1. **Authenticate caller** and check permissions for tenant/record/action.
2. **Parse envelope** under a supported versioned format, validating field sizes, algorithms, and key references.
3. **Construct expected context** from the **server-verified** resource identity; never accept unvalidated tenant/purpose directly from the stored blob.
4. **Select KMS key or routing** against allowlisted key IDs/versions and validate environment/tenant boundaries.
5. **KMS/HSM unwrap DEK** using exact policy, operation, and encryption context when required by the protocol.
6. **Validate output:** algorithm, DEK size, and required logical invariants.
7. **AEAD decrypt payload** using expected nonce and AAD. Pass plaintext to the business layer only after authentication tag verification succeeds.
8. **Clean controllable copies** of raw DEKs, plaintext/buffers, and write audit metadata without logging secrets.

### 7.1. Never Auto-Fallback Across Every Key

An anti-pattern is: when Unwrap fails with KEK v3, the app automatically tries KEK v2, KEK v1, another tenant's key, or even a hardcoded secret until something works.

That behavior can:

- **Bypass revocation policies** on key v1.
- Increase the chance of using the wrong key/tenant when metadata is altered.
- Create an observable oracle for attackers and corrupt audit trails.
- Cause high latency/cost and destroy traceability of which version a record belongs to.

Instead, metadata must **unambiguously identify the key reference**, and policy permits only approved historical read paths. If a key is revoked, any special recovery flow must be isolated from normal APIs.

### 7.2. When the Wrapped DEK Is Modified

If a wrapped DEK has bit flips, AES-KW/AES-KWP or an AEAD/KMS mechanism with proper integrity checks must **reject the unwrap**. However, **swapping the entire wrapped DEK with another valid blob** under the same KEK might pass the wrap-layer check if context binding is absent.

For example, an attacker swaps record B's wrapped DEK onto record A. Payload decryption with the wrong DEK usually fails AES-GCM via the tag; nevertheless, the system still needs **unambiguous tenant/record/purpose, enforced AAD, and prevention against valid blobs being used in the wrong place**.

**DEK confidentiality, blob integrity, and record authorization are three distinct control layers.**

### 7.3. When the AES-GCM Tag Is Invalid

The application must **reject completely** and never return partial plaintext to business logic. In JCE, an error like **`AEADBadTagException`** signals authentication failure; never retry with ECB/CBC or drop AAD just to make a request succeed.

Logs may record **key ID/version, record correlation, operation, and policy result** safely. Never log DEKs, plaintext, AAD containing PII, or entire ciphertexts unnecessarily.

## 8. Designing Envelope Metadata, Key IDs, and AAD

An envelope is a **long-lived data format** surviving rotations, backups, migrations, and provider changes. Missing key IDs/versions or algorithms can render data unreadable as infrastructure evolves.

### 8.1. Versioned Record Pattern

~~~json
{
  "envelopeVersion": 1,
  "payloadAlgorithm": "AES-256-GCM",
  "wrappingScheme": "KMS-MANAGED",
  "kekReference": "approved-prod-kms-key-ref",
  "kekVersion": "key-version-3",
  "wrappedDek": "base64-of-opaque-blob",
  "payloadNonce": "base64-of-nonce",
  "payloadCiphertextAndTag": "base64-of-ciphertext-and-tag",
  "binding": {
    "tenantId": "tenant-a",
    "recordId": "invoice-42",
    "purpose": "encrypt-invoice",
    "schemaVersion": 1
  }
}
~~~

This is an **illustrative logical pattern**, not real API output or a mandatory serialization. Base64 values merely represent binary bytes. **Never treat metadata inside the blob as inherently trustworthy;** on read, verify bindings against the record, workload, and policy.

**Nonce/tag when using AES-KW:** AES-KW has its own wrapping format; the pattern omits wrap nonce/tag because the scheme is **`KMS-MANAGED`**. If using AES-GCM wrapping, store **wrap nonce/tag** as well and supply exact wrap AAD.

### 8.2. Why Is Versioning Needed?

A design may evolve in:

- DEK length and payload algorithm.
- KEK/version or KMS provider.
- Wrapping algorithm (AES-KW, AES-KWP, KMS ciphertext blob).
- How AAD/encryption context is constructed.
- Encoding, tag placement, nonce policy, extension fields.

**Versions must map to explicit decryption rules**, not guessing algorithms until one succeeds. Reject unsupported versions or algorithms; migrations must process historical records in a controlled manner.

### 8.3. Encryption Context/AAD Must Be Stable and Unambiguous

Example context:

~~~text
purpose = "invoice-at-rest"
tenant = "tenant-a"
record = "invoice-42"
schema = 1
~~~

With **AES-GCM**, AAD is included in tag computation **without being encrypted**, so avoid placing plaintext secrets into AAD unnecessarily. Some **KMS encryption contexts** also appear in audit logs and must not be treated as secrets.

When serializing AAD, avoid concatenating strings without delimiters or using delimiters that can appear in data. For example:

~~~text
"ab" + "c"  ==  "a" + "bc"
~~~

Two distinct field pairs yield identical bytes when concatenated directly. Use **clear field-length, field-name, and version encoding**. In Java, use **`ByteBuffer`** with canonicalized fields or a stable canonical format specification.

### 8.4. Key ID/Version Does Not Replace Authorization

Never grant KMS access simply because an attacker puts a **KMS key resource** into metadata. The key reference can serve as a **read hint**, yet policy must check:

- Key belongs to an **allowed account/region/environment**.
- Key purpose and owner match the data.
- Principal/tenant holds required business and KMS permissions.
- Key state is not revoked/compromised for the requested operation.
- Encryption context comes from a trusted source, never solely from unauthenticated input.

### 8.5. How Sensitive Is a Key ID?

Key IDs/aliases are usually not raw secrets. However, metadata can expose **tenant structure, services, regions, or rotation schedules**. Apply appropriate access controls, retention, and metadata classification; never dump full encryption contexts containing sensitive data into public logs.

## 9. Java 17: AES-KW Wrapping DEK and AES-GCM Encrypting Data

The following example demonstrates the full cycle at the **JCA/JCE** level: creating AES-256 KEK and DEK, wrapping the DEK with **`AESWrap`**, encrypting the payload with **`AES/GCM/NoPadding`**, unwrapping the DEK, and decrypting. The code keeps **key material in process memory** for illustration; **it is not a production architecture keeping non-exportable KEKs inside KMS/HSM**.

The snippet does not use a user password as a KEK. Keys are generated via **`KeyGenerator`** with `SecureRandom`; key IDs in the example are **illustrative metadata**, not KMS-enforced permissions.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.Key;
import java.security.KeyPair;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class DekWrappingDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int TAG_BITS = 128;
    private static final int NONCE_BYTES = 12;

    record Envelope(
            int formatVersion,
            String kekReference,
            byte[] wrappedDek,
            byte[] nonce,
            byte[] ciphertextAndTag
    ) {}

    static SecretKey generateAes256() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static byte[] trustedAad(String tenant, String recordId) {
        // Illustrates length-prefixed encoding. IDs must come from
        // authenticated metadata with a stable canonical form across versions.
        byte[] t = tenant.getBytes(StandardCharsets.UTF_8);
        byte[] r = recordId.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(4 + 4 + t.length + 4 + r.length)
                .putInt(0x44454B31) // "DEK1": AAD format v1
                .putInt(t.length).put(t)
                .putInt(r.length).put(r)
                .array();
    }

    static Envelope encrypt(
            byte[] plaintext,
            byte[] trustedAad,
            SecretKey kek
    ) throws Exception {
        SecretKey dek = generateAes256();
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher payload = Cipher.getInstance("AES/GCM/NoPadding");
        payload.init(
                Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        payload.updateAAD(trustedAad);
        byte[] ciphertextAndTag = payload.doFinal(plaintext);

        Cipher wrapping = Cipher.getInstance("AESWrap");
        wrapping.init(Cipher.WRAP_MODE, kek);
        byte[] wrappedDek = wrapping.wrap(dek);

        return new Envelope(
                1, "demo-kek-v1", wrappedDek, nonce, ciphertextAndTag);
    }

    static byte[] decrypt(
            Envelope envelope,
            byte[] expectedTrustedAad,
            SecretKey kek
    ) throws Exception {
        if (envelope.formatVersion() != 1 ||
                !"demo-kek-v1".equals(envelope.kekReference()) ||
                envelope.nonce().length != NONCE_BYTES) {
            throw new SecurityException("Invalid envelope metadata");
        }

        Cipher wrapping = Cipher.getInstance("AESWrap");
        wrapping.init(Cipher.UNWRAP_MODE, kek);
        Key recovered = wrapping.unwrap(
                envelope.wrappedDek(), "AES", Cipher.SECRET_KEY);
        if (!(recovered instanceof SecretKey dek)) {
            throw new SecurityException("Expected AES secret key");
        }

        Cipher payload = Cipher.getInstance("AES/GCM/NoPadding");
        payload.init(
                Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, envelope.nonce()));
        payload.updateAAD(expectedTrustedAad);
        return payload.doFinal(envelope.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        SecretKey demoKek = generateAes256();
        byte[] input = "Hoa don 42"
                .getBytes(StandardCharsets.UTF_8);
        byte[] aad = trustedAad("tenant-a", "invoice-42");

        Envelope saved = encrypt(input, aad, demoKek);
        byte[] output = decrypt(
                saved, trustedAad("tenant-a", "invoice-42"), demoKek);
        try {
            System.out.println("Round-trip OK: " +
                    MessageDigest.isEqual(input, output));
            System.out.println("Wrapped DEK bytes: " +
                    saved.wrappedDek().length);
        } finally {
            Arrays.fill(output, (byte) 0);
        }
    }
}
~~~

**Illustrative output (with a provider supporting AESWrap):**

~~~text
Round-trip OK: true
Wrapped DEK bytes: 40
~~~

**Explanation:** AES-KW per RFC 3394 on a **32-byte** AES-256 DEK typically produces a **40-byte wrapped blob**, consisting of the key data and the algorithm's integrity check block. This is a property of **AES-KW in this example**, not a universal size for all wrapped DEKs from KMSs or other algorithms.

### 9.1. Distinguishing the Two Keys and Two Operations

- **`demoKek`**: AES-256 KEK generated in Java for the demo. In production, KEKs should stay inside a KMS/HSM boundary per policy.
- **`dek`**: AES-256 DEK used solely for payload encryption.
- **`Cipher "AESWrap"`**: Uses `WRAP_MODE`/`UNWRAP_MODE` to wrap the DEK; never encrypts payloads directly.
- **`Cipher "AES/GCM/NoPadding"`**: Encrypts payload with a fresh nonce, tag, and AAD.
- **`trustedAad`**: Binds tenant/record and v1 format; must be built from application-verified data.

### 9.2. Boundaries of the Illustrative Code

1. **Never put `demoKek` into files, hardcoded env vars, or production configs.** In practice, use KMS/HSM wrap/unwrap APIs so raw KEKs never spread.
2. **Never treat the `Envelope` record as deeply immutable:** byte array fields can be mutated by other code; production requires defensive copies, size limits, and strict parsers.
3. **Never take tenant/record from the envelope itself as expected AAD;** callers must verify record permissions and construct expected context from a trusted source.
4. **Never apply `AESWrap` to payload data** or arbitrarily reuse DEKs for Sign/HMAC.
5. **Never assume `Arrays.fill` completely zeroizes provider key material:** `SecretKey`/providers can keep copies in JVM/native memory.
6. **Never skip the authentication tag on Decrypt errors.** With AEAD, any tag/AAD mismatch must be rejected.
7. **Never reuse payload nonces under the same DEK.** Random 96-bit generation is common, yet systems encrypting huge record counts under one DEK must manage usage limits/collision probabilities per policy.
8. **Never treat a round-trip demo as a provider security audit.** Production requires testing wrong AAD, modified ciphertext, wrong wrapped DEKs, different key versions, and provider/KMS failures.

## 10. KMS/HSM Integration: Unwrap APIs Differ from Local JCE

The JCE example above can access both **KEK and DEK** inside the Java process. In production, most systems require the KEK to remain **non-exportable**. The application then calls KMS/HSM via **SDKs, providers, or key handles**, rather than using a `SecretKeySpec` containing a raw KEK.

### 10.1. API Model with `GenerateDataKey`

Pseudocode showing task boundaries, **not a specific vendor's Java API**:

~~~text
function writeInvoice(authenticatedCaller, invoice):
    assertAuthorizedWrite(authenticatedCaller, invoice.tenant, invoice.id)

    trustedContext = canonicalContext(invoice.tenant, invoice.id, "invoice-v1")
    response = kms.generateDataKey(
        approvedKekReference,
        keySpec = "AES_256",
        encryptionContext = trustedContext
    )
    # response: temporary plaintext DEK + encrypted/wrapped DEK

    payloadNonce = newUniqueNonceFor(response.plaintextDek)
    payloadCiphertext = aesGcmEncrypt(
        response.plaintextDek, payloadNonce, trustedContext, invoice.bytes)

    saveAtomically(
        invoice.id, payloadNonce, payloadCiphertext,
        response.encryptedDataKey, approvedKekReference, envelopeVersion=1)

    destroyOrReleaseTemporaryBuffersAccordingToProvider()

function readInvoice(authenticatedCaller, invoiceId):
    assertAuthorizedRead(authenticatedCaller, invoiceId)
    envelope = loadEnvelope(invoiceId)
    validateSchemaAlgorithmKeyReference(envelope)
    trustedContext = canonicalContextFromAuthorizedRecord(invoiceId)

    plaintextDek = kms.unwrapDataKey(
        envelope.encryptedDataKey,
        expectedKeyReference = approvedKeyReference(envelope),
        encryptionContext = trustedContext
    )

    plaintext = aesGcmDecrypt(
        plaintextDek, envelope.payloadNonce,
        trustedContext, envelope.payloadCiphertext)
    return plaintextOnlyAfterTagVerification(plaintext)
~~~

**In real KMS APIs, operations and contexts vary.** For instance, one KMS uses **`Decrypt`** to unwrap an encrypted data key, another provider uses **`UnwrapKey`**, while an HSM may use a PKCS#11 mechanism. `expectedKeyReference`/`encryptionContext` here express policy; never assume every API exposes identical parameters.

### 10.2. When Does a Raw DEK Appear in the Application?

If the KMS returns a **plaintext data key**, the plaintext exists in the response, SDK libraries, and application at least while in use. This imposes constraints:

- Never log responses containing plaintext DEKs.
- Restrict **heap dumps, crash dumps, profiling, tracing, and debug attachments** that might capture secrets.
- Avoid a **system-wide shared DEK cache** without an explicit risk model and time limits.
- Never forward plaintext DEKs to other services via message queues simply because they need to decrypt.
- Control workload permissions for **KMS Decrypt/Unwrap** and ciphertext reads.

If the requirement states "raw DEKs must never leave secure hardware," a `GenerateDataKey` model returning plaintext to Java **does not satisfy that requirement literally**. Evaluate in-HSM/KMS encryption services or key handles alongside real throughput/cost/API limits.

### 10.3. KMS Encryption Context and IAM Conditions

Some KMSs support **encryption context**: **non-secret** key-value pairs authenticated alongside cryptographic wrapping and usable in policy conditions.

Example server-constructed context:

~~~text
application = "billing"
environment = "production"
tenant = "tenant-a"
purpose = "invoice"
~~~

On unwrap, the exact context must be supplied per provider rules. If context mismatches, the operation fails integrity verification.

However:

1. Context **does not prove the caller is authorized to access the record**; the application must authenticate and authorize first.
2. Context is typically **unencrypted** and may appear in audits; never include PII or secrets directly unless necessary and approved.
3. If **blindly trusting client-sent context**, an attacker could select another tenant's context within an overly broad IAM app.
4. Test context consistency across **rotation, backup restore, migration, and schema evolution**.

### 10.4. IAM and Separation of Permissions

| Principal/Role | Permissions Potentially Needed | Permissions Generally Restricted |
| --- | --- | --- |
| **Writer service** | Generate data key/Encrypt or Wrap within its scope | Bulk Decrypt across other tenants; DeleteKey |
| **Reader service** | Decrypt/Unwrap blobs within scope and valid business rights | Unrelated Generate/Sign/Export |
| **Rotation worker** | Rewrap/migration per approved change ticket | Permanent key admin rights or all tenants |
| **Key administrator** | Create/disable/rotate policy per delegation | Reading all business data by default |
| **Security auditor** | Read metadata/audits, verify policies | Raw KEK/DEK or decrypting production data |
| **DR workload** | Specific recovery permissions during failover activation | Unwrapping all prod keys at all times |

**Least privilege cannot exist only in documentation.** Configure **KMS key policies, IAM grants, network boundaries, resource policies, auditing, and workload identities** so technical permissions match approved scope.

## 11. Rewrap, Rotate, and Re-Encrypt: Three Distinct Operations

### 11.1. Rewrap Replaces the DEK Protection Layer

Suppose:

~~~text
Ciphertext = AEAD_Encrypt(DEK_v1, plaintext, nonce-1, contentAAD)
WrappedDEK_old = Wrap(KEK_old, DEK_v1, wrapContext-old)
~~~

**Rewrap** produces:

~~~text
WrappedDEK_new = Wrap(KEK_new, DEK_v1, wrapContext-new)
~~~

**`DEK_v1` and payload ciphertext do not change.** If AES-GCM nonce/key usage was nearing limits, rewrap **does not reset those limits** because it is still `DEK_v1`.

This operation fits when rotating the **KEK while the DEK remains secure**, such as migrating between KMS keys or isolating environment policies. Depending on the platform, KMS may perform **server-side `ReEncrypt` from old key to new key** on the DEK ciphertext blob, yet remember **this only re-encrypts the key blob**, never automatically re-encrypting application payloads.

### 11.2. Re-Encrypt Replaces the DEK and Payload

If `DEK_v1` must be replaced:

1. Obtain authorization to open the old payload per policy.
2. Generate a **new `DEK_v2`** with approved entropy and algorithm.
3. Re-encrypt the payload under `DEK_v2` with a valid nonce/AAD and format.
4. Wrap `DEK_v2` under an approved KEK.
5. Atomically/transactionally update the versioned record and verify reads.
6. Retire the old version per retention/incident policy; address backups and replicas.

If **raw `DEK_v1` was exposed**, merely rewrapping `DEK_v1` under another KEK **does not restore confidentiality**. An attacker holding raw `DEK_v1` and old ciphertexts can still decrypt stolen data.

### 11.3. Rotating Key Material Inside One KMS Resource

Some KMSs support **automatic/manual rotation of key material within the same logical resource**, retaining the ability to decrypt ciphertexts created under prior material versions per service rules. Others require creating a **new key resource** and migrating encrypted data keys.

Thus distinguish:

- **Rotate material under the same KMS key resource:** key ID stays unchanged; the service manages internal versions.
- **Switch alias to a new key:** access name changes, but existing encrypted blobs do not automatically change.
- **Rewrap DEK:** wrapped key blob changes; payload remains unchanged.
- **Re-encrypt payload:** data is re-encrypted under a new DEK.
- **Revoke/destroy:** blocks operations or eliminates key material per policy—not another word for rotation.

**Do not automatically force rewrapping every DEK after every automatic KMS rotation** if KMS semantics guarantee historical blob decryption and policy does not require migration. Conversely, never delete an old KEK before proving all required data/backup read paths have been handled.

### 11.4. Safe Rewrap Workflow

~~~mermaid
flowchart TD
    INV["Inventory wrapped DEKs using old KEK"] --> PLAN["Classify tenant/record/retention<br/>and rollback requirements"]
    PLAN --> NEW["Create/approve new KEK,<br/>verify IAM and KMS APIs"]
    NEW --> UNWRAP["Unwrap old DEK<br/>or KMS ReEncrypt blob"]
    UNWRAP --> WRAP["Wrap same DEK with new KEK<br/>under verified context"]
    WRAP --> VERIFY["Verify format, unwrap via<br/>authorized path, and read payload"]
    VERIFY --> UPDATE{"Check version and<br/>update record atomically?"}
    UPDATE -->|"Conflict / error"| RETRY["Do not delete old path;<br/>controlled idempotent retry"]
    RETRY --> INV
    UPDATE -->|"Pass"| REPORT["Record inventory/audit/migration result"]
    REPORT --> DONE{"All required records and<br/>backups processed?"}
    DONE -->|"No"| INV
    DONE -->|"Yes"| RETIRE["Retire/destroy old KEK<br/>after retention and approvals"]
~~~

**Never delete the old wrapped DEK before the new one is tested.** At the same time, do not retain both indefinitely without knowing whether they remain recoverable.

### 11.5. Rewrap Must Handle Race Conditions

Suppose a rotation worker reads envelope v1 while another request updates the record to v2. The worker must not overwrite with stale metadata. Apply:

- **Optimistic version/concurrency control** on envelope records.
- **Idempotency** so retries do not create inconsistent copies.
- **Atomic updates** of wrapped DEK and key reference where supported by the backend.
- **Read-back verification** of metadata and decryption spot checks as needed.
- Auditing **old key ref → new key ref, record count, outcome**, without logging raw DEKs.

### 11.6. Short Comparison

| Action | DEK Changes? | Payload Ciphertext Changes? | Wrapped DEK Changes? | Typical Scenario |
| --- | :---: | :---: | :---: | --- |
| **Rewrap with new KEK** | No | No | Yes | KEK migration |
| **Re-encrypt under new DEK** | Yes | Yes | Yes | Raw DEK exposed, domain separation change |
| **KMS automatic key material rotation** | Not necessarily | No | Not necessarily | Provider-managed rotation |
| **Switch alias** | Not necessarily | No | Not necessarily | Routing to new key resource |
| **Disable KEK** | No | No | No | Block KMS operations without deleting blobs |
| **Destroy KEK/DEK** | Not rotation | No | Not necessarily | Crypto-erasure or end of lifecycle |

## 12. Designing DEK Wrapping for Multi-Tenant and Multi-Environment Systems

**Multi-tenant encryption** must determine key boundaries based on **isolation requirements, data classification, retention, queryability, and operational cost**.

### 12.1. Choosing DEK and KEK Scope

| Model | Benefits | Trade-Offs |
| --- | --- | --- |
| **One DEK per record/object** | Small blast radius, supports per-object crypto-erasure | More wrapped DEKs, metadata, and unwraps |
| **One DEK per tenant** | Easy tenant isolation and per-tenant erasure | Must track nonce/usage limits and record dependencies |
| **One DEK per data domain/batch** | Balances key volume and business-level control | Batch/backup lifecycle management is more complex |
| **Dedicated KEK per tenant/domain** | Bounds KMS permissions and allows per-domain migration | Large count of KMS resources/grants and governance cost |
| **Shared KEK with strict context + IAM** | Fewer resources, sufficient in some threat models | Requires meticulous control of IAM, context, and blast radius |

Do not claim every tenant must have its own KMS key or every record its own DEK. **The right design matches the threat model**, with provable permissions, data flows, and rotation/destruction capability.

### 12.2. A Test Environment Must Not Default to Unwrapping Prod DEKs

When copying an encrypted database from production to staging:

- Staging may hold **ciphertext and wrapped DEKs**, yet must **have zero prod KMS access** by policy.
- Never fix testing issues by granting staging broad prod KMS permissions.
- If using real data is approved, enforce an **approval/sanitization/re-encrypt workflow** using staging's key scope.
- If the goal is **production DR recovery**, DR is a separate workflow with explicit policies, identities, and failover conditions.

Proper key separation also prevents a DEK/AES-GCM nonce counter from being used uncoordinated across multiple environments.

### 12.3. Binding Tenant on Unwrap

KMS context can include tenant, yet **tenant must come from a trusted source**. For example, an HTTP client sending `tenantId=B` must never trick a service holding unwrap permissions for B into decrypting because record permissions were unchecked.

A safe flow:

1. Authenticate user/workload.
2. Fetch record and determine **verified tenant owner**.
3. Verify user permissions on the exact record/action.
4. Select wrapped DEK and key resource from inventory, never letting clients pick arbitrarily.
5. Use expected encryption context/payload AAD bound to the verified tenant/record.
6. Unwrap, decrypt, and return plaintext only after the AEAD tag verifies.

### 12.4. Encryption Context Is Not the Sole Authorization Label

Never treat a self-asserted context field like **`environment=prod`** as proof the caller is production. Rely on **IAM/workload identity and verified deployment configuration**, alongside KMS key policy.

**Encryption context provides cryptographic binding and policy filtering**, but does not solve cross-tenant authorization or raw DEKs exposed from process memory.

## 13. Revoking, Destroying, and Crypto-Shredding Wrapped DEKs

### 13.1. Destroying a DEK Can Render an Entire Ciphertext Set Unreadable

Suppose tenant A uses **DEK-A**, and all of A's ciphertexts are readable solely via wrapped DEK-A. If every recoverable copy of DEK-A is destroyed with no fallback path, that data becomes undecryptable through the managed system.

This is a form of **cryptographic erasure (crypto-shredding)**, provided you verify:

- No plaintext DEK-A remains in caches, dumps, local keystores, backups, or export packages.
- No copy of wrapped DEK-A exists under another KEK that can still unwrap it.
- No plaintext copy of the data exists outside the encryption layer.
- No legal hold or retention mandate requires recovery.
- No other tenant/data domain shares DEK-A.

**Deleting a database row holding a wrapped DEK does not prove all copies are gone;** snapshots, replicas, backups, or transaction logs may retain it.

### 13.2. Destroying a KEK Has a Massive Blast Radius

If a KEK protects thousands of DEKs, destroying it prematurely breaks unwrapping for **every dependent DEK**, including data that must be retained.

Before destroying a KEK:

1. Inventory all ciphertext blobs or wrapped DEKs referencing the target KEK/versions.
2. Rewrap where needed, verify live reads, and reconcile backups/DR.
3. Audit permissions, caches, exports, and systems outside the primary path.
4. Clear retention/legal holds, obtain independent approvals, and assess blast radius.
5. Track transitions **requested → pending → executed → verified** per API semantics.
6. Preserve destruction evidence within proper bounds; never log raw KEKs.

### 13.3. Copies Outside Your Control Persist

If an attacker stole the **raw KEK** and all wrapped DEKs prior to destruction, deleting the key in KMS post-incident **does not revoke those stolen copies**. Rewrapping old DEKs under a new KEK does not invalidate raw DEKs already unwrapped.

Similarly, if an attacker stole **raw DEKs and ciphertexts**, destroying DEKs inside the system stops future legitimate requests but **does not erase data the attacker already holds**.

### 13.4. Preserve Evidence Without Retaining Secrets

Destruction/migration records should keep **key ID/version, owner, tenant, reason, approval, data dependency inventory, KMS operation ID, effective time, verification result, and residual risk**. Never archive the raw key "to prove it once existed."

## 14. Performance, Caching, and DEK Usage Limits

A cryptographically sound design can still fail operationally if every single record read triggers high-latency, costly, or throttled KMS calls.

### 14.1. The KMS Call Volume Challenge

Suppose an app reads many records in one request. If **each record has its own DEK**, each read might require an unwrap unless optimized. This creates a **trade-off between isolation and KMS call counts**.

Strategies to evaluate:

- Use **per-dataset/per-tenant DEKs** where blast radius and nonce limits permit.
- Leverage **batch operations or KMS data key caching** if supported by SDK/provider and policy.
- Decrypt only the fields the business flow is authorized to read; avoid reading and unwrapping entire tables for convenience.
- Monitor **KMS latency, throttling, error rates, and cost** alongside cache hit rates.
- Implement **bounded backpressure/retries**; never retry endlessly and amplify outages when KMS is degraded.

**Performance optimization must never move raw KEKs into the app**, bypass KMS IAM, or extend plaintext DEK caches uncontrollably.

### 14.2. What Are the Risks of Data Key Caching?

Keeping plaintext DEKs in cache:

1. Increases how many DEKs leak if a process is compromised or heap-dumped.
2. **Revoking KMS permissions** does not immediately block DEKs still sitting in cache.
3. A DEK might exceed **byte/request counts or lifetime limits** set by policy.
4. A cache shared across tenants risks **key confusion** unless cache keys include key ID/version, tenant, purpose, and required context.
5. Stale caches may continue serving a DEK post-rotation or before revocation events propagate.

Therefore, enforce **max age, max uses, max encrypted bytes, cache partitioning, invalidation on revocation, and auditing** per the threat model. Without these safeguards, it is safer not to cache plaintext DEKs or to cache only very briefly.

### 14.3. AEAD Nonce Budgets

With **AES-GCM**, **nonces must be unique under the same DEK**. A system using a long-lived DEK across multiple instances must guarantee uniqueness, or choose **fresh narrow-scoped DEKs**.

Design examples:

- **Per-object DEK** with one fresh random nonce per object minimizes invocations per DEK, while still observing policy and algorithmic bounds.
- **Per-tenant DEK across billions of records** demands strict nonce allocation and security limit math; never let independent instances increment local counters from 0 under a shared DEK.
- **KEK rewrap** leaves the DEK unchanged and therefore **does not reset the nonce budget**.

If nonce uniqueness and usage limits cannot be guaranteed, redesign the DEK scope or pick an evaluated mode/protocol—never assume random IVs can never collide.

### 14.4. DEK Lifetime in Java

In Java, raw key bytes can linger in **`SecretKey`, SDK responses, `Cipher` providers, heap, native buffers, or memory snapshots**. Even when code wipes a byte array, **not all copies are guaranteed zeroized**.

Risk reduction steps:

- Never serialize `SecretKey` or plaintext-bearing KMS responses into loggers/traces.
- Restrict permissions to take heap dumps, attach debuggers, profile, or read process memory.
- Never place plaintext DEKs onto message buses/Redis for shared consumption across services.
- Avoid retaining plaintext DEKs beyond the request lifecycle unless strictly needed.
- Measure the impact of lowering cache TTLs; choose limits balancing performance and security policy.
- If HSM-only material is required, design around **key handles or providers** instead of `GenerateDataKey` returning raw keys to the JVM.

## 15. Backup, DR, and Recoverability After Rewrap

An envelope lives not only in the primary database, but also in **snapshots, object versions, transaction logs, warehouse exports, offline backups, and disaster recovery (DR) regions**.

### 15.1. Four Mandatory DR Questions

1. When restoring old ciphertexts and wrapped DEKs, **which KMS key version** can unwrap them?
2. Does the DR region/account have **effective permissions** to the needed key resource, or merely metadata pointing to an unreachable KMS?
3. During a primary region outage, is there an approved **KMS/HSM replication/restore mechanism**?
4. If a KEK was **revoked/destroyed**, could DR accidentally restore stale key policies, grants, or caches?

### 15.2. Snapshots Before and After Rotation

Suppose:

~~~text
T0: DB backup holds wrappedDEK_v1 under KEK_old
T1: Production DB has rewrapped to KEK_new
T2: KEK_old is destroyed
T3: Restore DB backup from T0
~~~

If the T0 backup still contains data that must be retained and **lacks a corresponding migration or unwrap mechanism**, at T3 that data becomes undecryptable. Thus conditions for destroying `KEK_old` must account for **backup retention and restore paths**, not just live rows in the primary database.

Possible approaches:

- Migrate/rewrap backups within a managed scope where feasible.
- Maintain an approved recovery mechanism throughout retention, with tight IAM and auditing.
- Design backups from the start with **DEKs wrapped under a dedicated recovery key** per policy.
- Destroy only once proved no duty remains to read old data or another valid recovery path exists.

**Keeping an uninventoried secret raw KEK "just in case we need to restore" is not a secure backup.** It breaks copy control and typically undermines crypto-shredding.

### 15.3. DR Must Not Have Blanket Access to All Production Keys

A DR workload may need Unwrap rights on **KEKs required for failover**, scoped by **bounds, triggers, duration, approvals, and logging**. Never grant decryption across all tenants to a principal simply because its name includes "backup."

If DR is isolated as a rehearsal environment using sanitized/re-encrypted data, it can use **different KEKs** from production. Both models must be accurately reflected in inventory.

### 15.4. Restore Must Reconcile Revocation State

Restoring an old backup can resurrect:

- Envelopes referencing revoked keys.
- Outdated IAM grants or key aliases.
- Previously persisted plaintext data key caches.
- Legacy context/schema metadata no longer valid.

Restore procedures must reconcile **trusted key registries, key states/tombstones, IAM, and current schema versions** before letting workloads read or write data.

## 16. Auditing, Monitoring, and Testing for DEK Wrapping

### 16.1. Evidence to Retain

| Audit/Inventory Field | Purpose |
| --- | --- |
| **Key ID/version, KEK reference** | Identifies which resource protects the DEK |
| **Wrapped DEK record reference** | Locates dependent ciphertexts without storing raw DEKs |
| **Owner, tenant, environment, purpose** | Establishes scope and accountability |
| **Algorithm/schema version** | Supports migration and policy evaluation |
| **Principal / action / timestamp** | Traces who called Wrap/Unwrap/Decrypt |
| **Policy decision / KMS result** | Detects misconfigured rights and API abuse |
| **Change/incident ID** | Links rotation, revocation, emergency response |
| **Migration progress and validation** | Proves DEK blobs rewrapped and data remains readable |
| **Backup/DR status** | Prevents destroying KEKs with historical dependencies |
| **Residual risk / exceptions** | Prevents overstating compliance beyond evidence |

**Never put raw DEKs/KEKs, plaintext, or secret tokens into audit logs.** If encryption context holds tenant IDs or business metadata, classify and set log retention appropriately.

### 16.2. Signals That Should Trigger Alerts

- **Unwrap** from unexpected workloads, accounts, regions, tenants, or hours.
- Sudden surge in Decrypt/Unwrap volume by a single principal.
- Wrapped DEK missing key ID/version, or key reference absent from inventory.
- Non-production workload querying production keys.
- Using a **retired/revoked** KEK for new Wraps.
- Spike in authentication tag failures after a migration batch.
- Envelopes still relying on old KEKs past the target rewrap deadline.
- Backup restore reviving deprecated encryption contexts or aliases.
- Sudden KMS policy edits: broader grants, Export, or Disable/Delete outside change tickets.

### 16.3. Mandatory Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Valid DEK wrap, unwrap with right KEK and context | Recovers exact DEK and decrypts payload cleanly |
| Flip one bit of wrapped DEK | Unwrap fails integrity verification |
| Wrong KEK | Unwrap fails without arbitrary fallback |
| Wrong encryption context/AAD | KMS or AEAD rejects; no plaintext returned |
| Change tenant/record ID in request | Authorization and context block access to other records |
| Modify payload ciphertext or tag | AEAD decrypt fails |
| Modify payload nonce | AEAD decrypt fails or data fails authentication |
| Unsupported envelope version/algorithm | Controlled rejection; no downgrade |
| Test workload calls prod KMS Unwrap | IAM/KMS denies |
| Revoked principal still calls Unwrap | Denied by KMS policy; cached entries handled |
| Rewrap `KEK_old` to `KEK_new` | Wrapped DEK changes; old payload still readable with same DEK |
| Re-encrypt under new DEK | New payload ciphertext, valid metadata/counters |
| Migration interrupted midway | Idempotent retry, version consistency, zero data loss |
| KMS outage or throttling | Fail closed, policy-compliant retry/backpressure, no plaintext fallback |
| Restore pre-rotation backup | Approved read path succeeds or explicitly marked no longer required |
| KEK slated for destruction still has readable wrapped DEKs | Pre-destruction gate blocks |
| Raw DEK found in heap/trace logs | Test/scanner alerts and leak is remediated |

### 16.4. Negative Testing Matters as Much as Round-Trip Tests

A demo only proves **`decrypt(encrypt(x)) = x`**. It **does not prove**:

- Blobs cannot be swapped across tenants.
- Authentication tags and nonces are handled safely.
- Attackers cannot inject arbitrary key IDs/versions.
- IAM blocks reading another tenant's data.
- Revoked keys are truly unusable.
- Backup/DR still restores after destroying old KEKs.

Acceptance requires **negative tests, access control tests, failure-mode tests, and restore drills**, not just a single passing unit test.

## 17. Case Study: DEK Wrapping for a Multi-Tenant Invoice System

A Java platform consists of:

- **Billing API** receiving and returning invoices per tenant.
- **Database** storing ciphertexts and envelope metadata; never plaintext DEKs.
- **Production KMS** holding KEKs and appropriate IAM policies.
- **Application owner** managing key inventory, key versions, rotation, incidents, and availability requirements.
- **Data owner** deciding invoice retention and data usage bounds.
- **SRE/DR** managing backups, rollbacks, and service recovery.

The platform chooses **dedicated DEKs per dataset/tenant** per risk classification. For tenant A, invoices are protected under DEK-A and its wrapped DEK; tenant B uses a separate key domain to contain blast radius.

### 17.1. Saving a New Invoice

**Step 1 — Authorization.** The API authenticates the caller and verifies permission to create invoices for tenant A. Tenant must never be determined solely from an unverified client-supplied header.

**Step 2 — Key generation.** The app calls KMS `GenerateDataKey` or generates a DEK per policy, obtaining a temporary raw DEK plus the wrapped key protected by the appropriate KEK.

**Step 3 — AAD.** Build AAD from verified fields: **tenant A, invoice ID, purpose, schema version**. Encoding must be unambiguous.

**Step 4 — Payload encryption.** Use **AES-GCM** with a fresh nonce under the DEK, producing ciphertext and authentication tag.

**Step 5 — Write envelope.** Store:

~~~text
invoiceId = inv-42
tenantId = tenant-a
envelopeVersion = 1
payloadAlgorithm = AES-256-GCM
keyWrapScheme = managed-kms
kekReference = billing-prod-kek-v3
wrappedDek = <opaque encrypted data key>
nonce = <12-byte AEAD nonce, encoded>
ciphertextAndTag = <encrypted payload + tag>
~~~

Bracketed values are **illustrative**, not real secrets. Never store the raw DEK under a secondary field name, nor push KMS responses holding plaintext DEKs to logs.

### 17.2. Reading an Invoice Back

1. An authorized user requests to read invoice `inv-42` of tenant A.
2. The application loads the envelope and validates version/algorithm/key reference against an **allowlist**.
3. The application constructs expected AAD/context from internal record ownership, never trusting arbitrary caller data.
4. KMS checks permissions and unwraps the right encrypted data key.
5. AES-GCM Decrypt verifies tag/AAD before returning invoice contents.
6. Result is returned only after full authorization; audit metadata is recorded.

If a tenant B client knows **A's `invoiceId`** without read permission, the system must reject **before or independently of** the KMS call. Never allow "try decrypting first and decide whether to return data afterward" as the sole access control.

### 17.3. Scheduled Rotation KEK v3 → v4

When KEK-v3 reaches its rotation schedule:

- The KMS team creates/enables KEK-v4 and scopes principal permissions properly.
- A rotation worker lists wrapped DEKs referencing KEK-v3.
- Per provider semantics, the worker **unwraps and rewraps** or uses **KMS ReEncrypt** to migrate **wrapped DEK blobs**, without necessarily reading/re-encrypting payloads.
- Every update must consistently save the **new `keyRef`/version**.
- Spot-check or fully test decryption per policy; reconcile migration outcomes and backup/DR.
- Retire/destroy KEK-v3 only after all still-needed data dependencies are cleared.

**Data does not become safer against an already-leaked DEK** merely because KEK-v4 went live. If the incident was **raw DEK exposure**, assess re-encrypting payloads with new DEKs.

### 17.4. Incident: Service Unwrap Permission Compromised

Suppose audits detect an API principal abusing Unwrap repeatedly:

1. **IR/Security** isolates the principal, revokes credentials/grants, and stops abnormal traffic.
2. **Application owner** provides the key inventory and list of ciphertexts/wrapped DEKs accessible to that principal.
3. Inspect **KMS logs and application logs:** which DEKs/records were actually returned or decrypted?
4. Do not automatically assume **KEK key bytes leaked**, as it may be API abuse only; equally, never consider a DEK safe if the API returned plaintext DEKs to the attacker.
5. Replace DEKs/re-encrypt data per assessed scope, tighten IAM, and verify AAD and record-level authorization.
6. Address affected backups, tokens/signatures if any; preserve evidence and residual risk.

### 17.5. Incident: Raw KEK Exposed

This carries a larger **blast radius**, proportional to the wrapped data scope. Besides revoking access and rotating the KEK, assess any **wrapped DEKs the attacker may have collected**. If the adversary holds the raw KEK and old blobs, they can unwrap DEKs; rewrapping blobs in the system today does not alter copies they already hold.

For data still requiring confidentiality, consider **new DEKs/re-encryption** and evaluate notification obligations per policy. Decisions must reflect actual data exposure risk, not merely a "rotated" status.

## 18. Common Anti-Patterns

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| **Storing raw DEK beside ciphertext** | Loses envelope encryption boundary separation | Store only wrapped DEK and required metadata |
| **Saving Base64 wrapped DEK and calling it encrypted** | Base64 does not protect key material | Use approved wrap/AEAD/KMS mechanisms |
| **Hardcoding a KEK in Java/config** | Single leak exposes vast numbers of DEKs | Keep KEK in KMS/HSM/keystore with tight permissions |
| **Using AES-ECB or raw RSA to wrap** | Lacks required protection/integrity checks | Standard AES-KW/KWP, AEAD, or exact RSA-OAEP |
| **Choosing AES-KW without checking DEK length** | Runtime errors or format incompatibility | Enforce algorithm constraints; use AES-KWP if appropriate |
| **Using AES-GCM wrapping while reusing nonces under KEK** | Severe confidentiality/integrity risk | Manage nonce uniqueness per KEK and track usage |
| **Arbitrarily reusing payload DEK as a KEK** | Blurs key purpose, expands blast radius | Separate key usages and permissions per policy |
| **Omitting key reference/version** | Cannot identify which KEK unwraps post-rotation | Versioned envelope metadata and inventory |
| **Letting clients pick arbitrary KMS key resources** | Cross-tenant/cross-environment access | Allowlist per workload and verified record |
| **Trusting `tenantId` in ciphertext metadata** | Attacker can swap tenant/context | Verify record owner independently; authenticated AAD |
| **Skipping AAD or tag on error** | Accepts out-of-context/corrupted data | Fail closed when AEAD authentication fails |
| **Trying all old keys when unwrap fails** | Bypasses revocation policy and hides metadata bugs | Select keys per policy; isolate recovery paths |
| **Treating rewrap as payload re-encryption** | Old DEK remains; raw DEK risk unaddressed | Distinguish KEK rotation from DEK replacement |
| **Assuming KEK rotation resets DEK nonce budget** | Can exceed DEK AEAD limits | Track usage per individual DEK |
| **Disabling KMS and falling back to plaintext writes** | Leaks secrets, loses access control | Approved KMS HA/DR; fail closed |
| **Caching plaintext DEKs indefinitely** | KMS revocation cannot block app-side use | TTL/usage limits, cache partitioning, invalidation |
| **Sharing DEKs between prod and test** | Non-prod leaks into prod; nonce collisions | Separate key domains and IAM/KMS boundaries |
| **Non-atomic rewrap** | Wrapped blob and key ref go out of sync, breaking reads | Concurrency control, transactional updates, readback |
| **Destroying KEK right after primary DB migrates** | Old backups still need KEK; restores fail | Inventory DR/snapshots/retention before destruction |
| **Deleting wrapped DEK equates to erasing data** | Backup copies and out-of-band plaintext remain | Scoped crypto-erasure backed by evidence |
| **Granting app admins blanket `DeleteKey`** | Accidental or malicious KEK loss across tenants | Separation of duties, dual control, change approval |
| **Logging KMS responses for debugging** | Can expose plaintext DEKs or sensitive context | Log minimal metadata with exact redaction |

## 19. DEK Wrapping Design Review Checklist

Before signing off for production, verify:

1. **Purpose:** Are DEKs used exclusively to encrypt payloads and KEKs to wrap DEKs, with no role confusion?
2. **Algorithm:** Is the wrapping mechanism explicitly chosen (AES-KW/KWP, AES-GCM, RSA-OAEP, or KMS-managed) with proper bounds?
3. **DEK generation:** Do DEKs have strong entropy, valid length, and generation via CSPRNG/KMS per policy?
4. **KEK custody:** Where is the KEK truly protected, and are non-exportability/backup/replication appropriate?
5. **Output:** Does the database keep only wrapped DEKs and ciphertexts, never plaintext DEKs or KEKs?
6. **Payload AEAD:** Are nonces unique per DEK, tags properly sized, and AAD/key usage limits enforced?
7. **Wrap integrity:** Does unwrapping with a wrong key, altered blob, or wrong context fail safely?
8. **Metadata:** Are version, algorithm, key ID/version, nonce/tag, wrapped DEK, and owner/tenant/purpose recorded?
9. **Canonical context:** Is AAD built from fields with explicit lengths/encoding from trusted sources?
10. **Authorization:** Are callers authenticated and checked at record level before permitting Decrypt/Unwrap?
11. **IAM:** Do workloads hold only necessary KEK/operation permissions, with no excess admin grants?
12. **Multi-tenant:** Are KEKs/DEKs partitioned per the threat model, never trusting self-asserted context to bypass access?
13. **Environment:** Are test/staging blocked from unwrapping prod blobs, with DR treated as an explicit workflow?
14. **Provider:** Are KMS/HSM SDKs and APIs used per actual semantics rather than assuming uniform vendor behavior?
15. **Raw DEK memory:** Are caching policies, lifetimes, log/dump protections, and buffer cleanup in place?
16. **Rotation:** Are automatic KEK material rotation, rewrap, re-encrypt, and alias updates clearly distinguished?
17. **Migration:** Do rewraps enforce transactions/concurrency control, idempotency, readback, and retry bounds?
18. **Compromise:** On raw DEK or KEK leak, are attacker-accessible ciphertexts evaluated rather than just rotating KEK?
19. **Backups:** Are keys/ciphertexts in snapshots, DR, and archives inventoried before destruction?
20. **Revocation:** Are revoked keys genuinely blocked at KMS and caches/workloads, verified via negative tests?
21. **Crypto-erasure:** When destroying DEKs/KEKs to erase data, are all recovery paths and legal holds verified?
22. **Audit:** Are key ID/version, principal, action, policy result, and change/incident IDs logged without raw keys?
23. **Testing:** Have wrong AAD, tags, blobs, key IDs, tenants, versions, KMS outages, and pre-rotation restores been tested?
24. **Operations:** Are owners, runbooks, KMS latency/quota monitoring, emergency procedures, and approval chains established?

## 20. Key Takeaways

- **DEK wrapping is the key-material protection layer** in envelope encryption: **DEKs encrypt data; KEKs protect DEKs**.
- **Wrapped DEKs can be stored alongside ciphertext**, yet still require metadata, key versions, context binding, IAM, and anti-substitution protections.
- **AES-KW, AES-KWP, AEAD wrapping, RSA-OAEP, and KMS-managed wrapping** have different semantics. Select the right primitive, provider, and key usage; never treat Base64 as key protection.
- **`GenerateDataKey`** in some KMSs returns both a raw DEK and an encrypted data key. In those cases, the raw DEK **still exists temporarily in the application** and must be protected.
- **Rewrap changes the KEK protecting the same DEK; re-encrypt generates a new DEK to re-encrypt the data.** An exposed raw DEK cannot be "fixed" by rewrapping.
- **AAD/encryption context and key IDs** help bind data accurately, yet **never replace authentication/authorization** across users, tenants, records, and workloads.
- **KMS/HSM, key inventory, least privilege, auditing, and dual control** help govern KEK blast radius, especially across multiple tenants.
- **Nonce uniqueness, caching, KMS quotas, backup/DR, rotation, revocation, and crypto-erasure** all directly govern whether a wrapped DEK remains safely usable throughout its lifecycle.

When designing **DEK wrapping**, always answer three questions: **"Where and for how long does the plaintext DEK exist?", "Who is authorized to unwrap which DEK under which KEK, for which data?", and "If a KEK/DEK must be rotated, revoked, or destroyed, can all still-needed ciphertexts and backups be handled safely?"** Only when backed by policy-grounded answers, a dependency map, and test results does the wrapping layer become a truly reliable part of your key management system.
