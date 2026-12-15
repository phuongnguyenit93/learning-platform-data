# Associated Data (AAD): Authenticating Metadata Without Encrypting It

## 1. Why does encrypted data still need associated data?

Suppose a multi-tenant system stores invoices encrypted with **AES-256-GCM**. Each record contains encrypted content, a nonce, and an *authentication tag*. The application also keeps unencrypted columns such as **tenant ID**, **invoice ID**, and **schema version** for lookup, authorization, and selecting decryption rules.

An attacker with permission to modify data in the storage layer could deliberately **move ciphertext from invoice A into invoice B's row**, or alter the tenant ID in metadata. If the system verifies only the ciphertext contents without binding that ciphertext to its expected business context, the application might process a valid record under an illegitimate identity or location.

**Associated data**, often called **Additional Authenticated Data (AAD)** in many APIs, lets an authenticated encryption algorithm protect the integrity of **metadata that does not need encryption** alongside the encrypted payload. AAD can include tenant identifiers, document IDs, format versions, or key usage purposes. The algorithm incorporates AAD into authentication tag calculation.

**Core message:** AAD helps detect **ciphertext separated from its authenticated context**. AAD is **not secret**, does not replace access control checks, and does not automatically prevent replay.

After this lesson, learners will be able to:

- Explain what AAD is and how it differs from plaintext, ciphertext, nonce, and authentication tag.
- Understand how AAD affects **AEAD** modes such as AES-GCM and ChaCha20-Poly1305.
- Design AAD binding data to tenants, resources, purposes, and formats without byte-normalization bugs.
- Use **AES/GCM/NoPadding** in Java to supply AAD during both encryption and decryption.
- Analyze AAD's limits against context spoofing, replay, key exposure, and IAM/KMS/HSM mistakes.
- Connect AAD with key management strategies, envelope encryption, rotation, and auditing.

## 2. From symmetric encryption to AEAD

### 2.1. Encryption and authentication are two distinct properties

**Confidentiality** makes it hard for parties without the key to read plaintext. **Integrity/authenticity** detects message tampering and confirms the message was produced by a party authorized to use the corresponding key.

An algorithm that encrypts without authenticating may fail to detect tampering with ciphertext or metadata; depending on the encryption mode, modifying ciphertext can induce controlled changes in decrypted plaintext. **AEAD (Authenticated Encryption with Associated Data)** combines encryption and integrity/authenticity checks into a single mechanism.

Conceptual notation:

~~~text
Encrypt(key, nonce, plaintext, AAD) -> (ciphertext, tag)
Decrypt(key, nonce, ciphertext, tag, AAD)
     -> plaintext if authentication succeeds
     -> authentication error if data mismatches
~~~

Inputs and outputs to understand accurately:

| Component | Role | Must keep secret? |
| --- | --- | --- |
| **Key** | Secret used for encryption/authentication | **Yes** |
| **Plaintext** | Content to protect | Usually yes |
| **Ciphertext** | Encrypted content | No, though still requires access control and storage security |
| **Nonce/IV** | Per-encryption value per algorithm rules | Usually **no**; must satisfy uniqueness/non-repetition rules |
| **AAD** | Context bytes authenticated without encryption | **No**; avoid placing sensitive information in AAD |
| **Authentication tag** | Value verifying whether ciphertext and AAD match key/nonce | No, but must be preserved intact and verified |
| **Key ID/version** | Assists selecting the right key during decryption | Usually no, though should be safely bound to records per design |

An application may store **nonce, ciphertext, tag, and AAD or the fields used to reconstruct AAD** together. AAD being unencrypted does not mean it can be skipped on decryption.

### 2.2. How is AAD authenticated?

In AES-GCM, the authentication tag depends on key, nonce, ciphertext, **and AAD**. Consequently:

- If ciphertext changes, verification normally fails.
- If AAD changes while ciphertext and tag stay unchanged, verification fails.
- If using the **wrong key or nonce**, verification normally fails too.
- If all components match, verification succeeds **under the key in use**.

This guarantee relies on proper AEAD usage, **never reusing nonces with the same key**, secure key management, and strict tag checking. It does not mean AAD was kept secret, nor that every party with decryption access is a legitimate user.

~~~mermaid
flowchart TD
    K["Key in KMS/HSM or trusted app"] --> E["AEAD Encrypt"]
    N["Valid nonce"] --> E
    P["Invoice plaintext"] --> E
    A["AAD: tenant + invoice + version"] --> E
    E --> C["Ciphertext"]
    E --> T["Authentication tag"]
    C --> D["AEAD Decrypt"]
    T --> D
    K --> D
    N --> D
    A --> D
    D --> R{"Tag verification succeeds?"}
    R -->|Yes| O["Return plaintext to authorized caller"]
    R -->|No| X["Reject and emit appropriate audit event"]
~~~

The diagram illustrates identical AAD built from **trusted context at two points in time**. When using a library's AEAD interface, there is not necessarily a separate manual tag-calculation step in application code.

### 2.3. What AAD cannot do

- **Does not encrypt metadata.** AAD values remain readable if stored outside ciphertext, even though authenticated.
- **Does not prove user identity by itself.** A valid tag shows data matches the key and cryptographic parameters; authorization to view an invoice must be checked separately.
- **Does not automatically stop replay.** A valid bundle of ciphertext + nonce + tag + AAD can be re-sent/re-stored unless the application enforces freshness, versions, sequences, or state.
- **Does not stop someone holding encryption permissions from forging valid ciphertext/tags.** A service with overly broad Encrypt access can still produce valid data for abused contexts.
- **Does not fix algorithm/nonce/key flaws.** Nonce reuse in GCM under the same key remains a severe flaw regardless of how thorough the AAD is.
- **Does not automatically prevent moving an entire record** if the receiver accepts the same context. Compare AAD against the **requested and authorized** resource/tenant, rather than trusting database metadata alone.

## 3. Choosing what to put into associated data

AAD fits fields that **do not need confidentiality yet require integrity and binding to ciphertext**. If a field needs secrecy, place it inside the encrypted plaintext or apply separate protection policies.

| Field | Include in AAD? | Purpose and notes |
| --- | --- | --- |
| **Tenant ID** | Yes, if non-sensitive per policy | Binds ciphertext to tenant; verified tenant must come from server/identity |
| **Document/record ID** | Yes | Prevents swapping contents between resources when decryptor checks expected ID |
| **Data type / purpose** | Yes | Separates invoices from auth tokens, payment records, or other purposes |
| **Format version** | Yes | Detects version tampering or misapplying parsing rules |
| **Protocol/message type** | Yes | Binds contents to intended message/protocol type |
| **Key ID/version** | Possible | Binds key or version selection if needed by design; does not replace key-usage controls |
| **Timestamp, sequence number** | Possible | Supports protocol anti-replay; **authenticating a timestamp alone** does not block replay |
| **Secrets, access tokens, passwords** | Usually **no** | AAD is unencrypted; may appear in logs/metadata |
| **Sensitive personal data** | Avoid unless safe to expose | Classify data; if secrecy is required, put it in encrypted plaintext |
| **Nonce** | Usually a separate AEAD input | Need not duplicate nonce inside AAD by default; still govern nonce rules properly |

### Example A: preventing invoice swapping across tenants

When encrypting invoice 154 for tenant A:

~~~text
plaintext  = contents of invoice 154
AAD        = Encode("billing/v1", tenant="A", document="154")
key        = authorized AES-GCM key
nonce      = unique nonce under key
(ciphertext, tag) = AEAD.Encrypt(key, nonce, plaintext, AAD)
~~~

When tenant B requests to read an invoice with the same document ID, the server builds AAD from **authenticated tenant B** and the requested resource:

~~~text
Expected AAD = Encode("billing/v1", tenant="B", document="154")
~~~

If the server fetches tenant A's ciphertext/tag and attempts decryption with B's AAD under **the same key**, verification fails (when AEAD is used properly). If each tenant uses a distinct key, verification also fails due to key mismatch; key isolation and AAD complement each other.

**Common pitfall:** if the server reads tenant ID **only from a mutable database column** and feeds that straight into AAD, an attacker could relocate **the entire valid record** elsewhere. Therefore, AAD must be checked against **context external to the record** that the server authenticated and authorized.

### Example B: protecting format without replacing business validation

A ciphertext uses AAD containing format version **v2**. If metadata is altered to **v1** without changing ciphertext/tag, decryption fails provided both versions encode AAD properly. However, if a party holding Encrypt access creates an entirely new valid v1 record with a valid tag, AAD does not enforce whether v1 is still permitted. Applications need separate **version/algorithm allowlist policies**.

### Example C: network messages

In a custom message protocol, headers containing message type, protocol version, and sequence number can serve as AAD while payload is encrypted. That only provides **cryptographic binding**. Deciding which sequence numbers are valid, how wide a replay window is allowed, and which messages are actionable still belongs to protocol logic.

**TLS 1.3** uses AEAD with record framing and protocol-specified AAD values. When using TLS in Java, use standard TLS libraries; **never stitch AES-GCM, AAD, and handshake handling together yourself** to build a custom TLS.

## 4. AAD is bytes: normalizing data to avoid bugs

A frequent implementation bug occurs when two sides agree on **the same business meaning** yet generate **two different AAD byte sequences**. With AEAD, even a single-byte difference breaks tag matching.

Example of ambiguous string concatenation:

~~~text
tenant = "ab" , document = "c"   --> concat = "abc"
tenant = "a"  , document = "bc"  --> concat = "abc"
~~~

If a developer concatenates strings without delimiters or framing, two distinct contexts produce **identical AAD bytes**, defeating tenant/document binding.

### 4.1. Recommended AAD encoding rules

1. **Fixed field list and ordering:** e.g., namespace, version, purpose, tenant, document; never depend on map iteration order.
2. **Explicit data types:** integers, UTF-8 strings, and byte arrays have deterministic encoding rules; if Unicode normalization is needed, specify and apply it uniformly.
3. **Unambiguous framing:** encode each field with **length-prefix**, TLV, or a well-defined canonical standard.
4. **Format versioning:** adding new fields requires a backward-compatibility strategy; never silently alter v1 AAD.
5. **Trusted data sources:** tenant and document IDs used for verification must match business context; never trust client headers or unverified database columns blindly.
6. **Persist enough metadata:** decryptors must know how to pick key/nonce/version and reconstruct the original AAD. Omitting one field causes decryption failure.
7. **Binding and authorization:** even with valid AAD, the application must verify read/write access to the actual resource.

Example of an unambiguous encoding:

~~~text
AAD bytes =
  Length("invoice-service") || UTF8("invoice-service") ||
  Int32(1)                                    // AAD format version
  Length("invoice-content") || UTF8("invoice-content") ||
  Length(trustedTenantId) || UTF8(trustedTenantId) ||
  Length(documentId) || UTF8(documentId)
~~~

Here **Length** represents byte count per agreed encoding; **Int32** uses the same endianness across all parties. Never pass Unicode character counts as length if writing UTF-8 bytes. If business logic needs stable identifiers, standardize ID representation when creating objects.

### 4.2. Can JSON be used as AAD?

Yes, **if JSON bytes are produced deterministically** according to shared rules. These two JSON strings are semantically equivalent yet differ byte-for-byte:

~~~json
{"tenant":"A","document":"154"}
~~~

~~~json
{ "document": "154", "tenant": "A" }
~~~

Differing key orders, whitespace, escaping, or number/Unicode formatting alter the tag. Therefore either persist the exact AAD bytes used, use an agreed **canonical JSON** standard, or pick a deterministic binary encoding. **Never assume default JSON serializers from two libraries emit identical bytes.**

If storing exact AAD bytes alongside ciphertext, remember **AAD contents remain readable**. Moreover, to prevent record swapping, compare stored AAD against the **authenticated expected tenant/record**, or both AAD and ciphertext can be transplanted intact.

## 5. Java 17+ implementation: AES-GCM with AAD

The example below uses **Java Cryptography Architecture (JCA)** to illustrate encryption/decryption lifecycles with AAD. The program creates an AES-256 key to run the demo; production apps should obtain a **securely protected and provisioned DEK**, typically via KMS/envelope encryption.

The code **compiles cleanly** on Java 17+ without external libraries. Tenant/document values are assumed **already authenticated at the application layer**.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

import javax.crypto.spec.GCMParameterSpec;

public final class AssociatedDataDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;       // 96-bit nonce
    private static final int TAG_BITS = 128;
    private static final int AAD_VERSION = 1;

    public record EncryptedRecord(
        byte[] nonce, byte[] ciphertextAndTag, int aadVersion) {}

    public static EncryptedRecord encrypt(
            SecretKey dataKey,
            byte[] plaintext,
            String trustedTenantId,
            String documentId) throws Exception {

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);  // Demo: must not collide for same key.

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            dataKey,
            new GCMParameterSpec(TAG_BITS, nonce)
        );

        // Must supply AAD before processing plaintext/ciphertext.
        cipher.updateAAD(aad(trustedTenantId, documentId, AAD_VERSION));

        // In JCA, doFinal returns ciphertext || tag.
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new EncryptedRecord(nonce, ciphertextAndTag, AAD_VERSION);
    }

    public static byte[] decrypt(
            SecretKey dataKey,
            EncryptedRecord stored,
            String authorizedTenantId,
            String authorizedDocumentId) throws Exception {

        if (stored.aadVersion() != AAD_VERSION) {
            throw new IllegalArgumentException("Unsupported AAD version");
        }
        if (stored.nonce().length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid nonce length");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            dataKey,
            new GCMParameterSpec(TAG_BITS, stored.nonce())
        );

        // Pull tenant/document from authenticated and authorized request.
        // Never use forgeable metadata for self-authorization.
        cipher.updateAAD(
            aad(authorizedTenantId, authorizedDocumentId, stored.aadVersion())
        );

        // Wrong tag throws AEADBadTagException (or equivalent provider
        // authentication error). Use plaintext only after doFinal succeeds.
        return cipher.doFinal(stored.ciphertextAndTag());
    }

    private static byte[] aad(
            String tenantId, String documentId, int version) {

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            putString(out, "billing-service");
            out.writeInt(version);
            putString(out, "invoice-content");
            putString(out, tenantId);
            putString(out, documentId);
        } catch (IOException e) {
            throw new IllegalStateException("Unable to encode AAD", e);
        }
        return bytes.toByteArray();
    }

    private static void putString(DataOutputStream out, String value)
            throws IOException {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(encoded.length); // Byte length, big-endian.
        out.write(encoded);
    }

    public static void main(String[] args) throws Exception {
        // Demo only. Production requires KMS/HSM key management.
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey dataKey = generator.generateKey();

        byte[] invoice = "amount=250;currency=VND".getBytes(
            StandardCharsets.UTF_8);

        EncryptedRecord stored = encrypt(
            dataKey, invoice, "tenant-A", "invoice-154");

        byte[] restored = decrypt(
            dataKey, stored, "tenant-A", "invoice-154");
        System.out.println(
            "Correct context: " + Arrays.equals(invoice, restored));

        try {
            decrypt(dataKey, stored, "tenant-B", "invoice-154");
            throw new AssertionError("Expected authentication failure");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong tenant: authentication rejected");
        }

        try {
            decrypt(dataKey, stored, "tenant-A", "invoice-999");
            throw new AssertionError("Expected authentication failure");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong document: authentication rejected");
        }
    }
}
~~~

**Expected output:**

~~~text
Correct context: true
Wrong tenant: authentication rejected
Wrong document: authentication rejected
~~~

### 5.1. Detailed explanation

- **AES/GCM/NoPadding** is an AEAD mode: ciphertext and authentication tag are both bound to the matching context. No need to invent an extra HMAC on top of the ciphertext.
- **12-byte (96-bit) nonce** is the widely recommended size for AES-GCM; here drawn randomly via SecureRandom. Randomness **does not strictly guarantee non-collision**: high-volume, long-lived, or strict systems need a per-key unique nonce strategy and invocation caps under their model.
- **128-bit tag** is configured via GCMParameterSpec; Java's encryption `doFinal` output is **ciphertext followed by tag**. If storing the tag separately, split consistently.
- **updateAAD** must be called **after init and before processing data** in this JCA sequence. The decrypting side must pass the **exact same AAD bytes**.
- **Length-prefixing** and fixed field ordering remove ambiguity between tenant/document while binding purpose and version.
- **authorizedTenantId** must come from authenticated identity. **authorizedDocumentId** must pass business-layer read checks **before** decryption is permitted.
- **AEADBadTagException** indicates data failed verification against the provided key/nonce/AAD. API layers should return a generic error, avoiding leaking sensitive details or internal system hints.

This example checks only that changing AAD causes decryption to fail. It **does not** implement IAM, invoice ownership checks, secure storage, key-version resolution, anti-replay, or production key protection. Not every provider emits identical exception details; handle verification errors defensively.

### 5.2. Never expose plaintext before tag verification

In decryption APIs supporting **streaming**, some mechanisms may yield unauthenticated bytes before verifying the full tag. Applications must not display, persist, or transact on that data until verification completes. In the Java example, data is used only after **doFinal** succeeds.

If decryption fails, never "force open" by disabling tag verification or retrying with empty AAD. Accepting empty AAD as a fallback breaks the tenant/record binding the system relies on.

## 6. AAD and key management: DEK, KEK, KMS/HSM

AAD's goal is **binding context to a specific AEAD operation**. In **envelope encryption**, there are typically two operational tiers:

1. **DEK (Data Encryption Key):** encrypts invoices using AES-GCM. Data-tier AAD can include tenant, invoice ID, schema version, and purpose.
2. **KEK (Key Encryption Key):** resides in KMS/HSM to **wrap DEKs**. If the KMS API supports an **encryption context** or AAD mechanism, it can bind the wrapped DEK to tenant/purpose at the key-wrapping layer.

The two layers must be handled **independently**. Never assume KMS encryption context **automatically becomes application AES-GCM AAD** or vice versa.

~~~mermaid
sequenceDiagram
    participant A as InvoiceService
    participant K as KMS/HSM
    participant D as Database
    Note over A,K: Encrypt data
    A->>K: GenerateDataKey with KEK and KMS context
    K-->>A: Ephemeral plaintext DEK + wrappedDEK
    A->>A: AES-GCM(plaintext, DEK, nonce, data AAD)
    A->>D: Store nonce, ciphertext, tag, wrappedDEK, metadata
    Note over A,K: Read data
    A->>A: Authenticate tenant, resource, and read access
    A->>D: Read encrypted record
    D-->>A: nonce, ciphertext, tag, wrappedDEK, metadata
    A->>K: Unwrap/Decrypt with matching KMS context
    K-->>A: DEK if authorized
    A->>A: AES-GCM Decrypt with trusted data AAD
    A->>A: Accept plaintext only when tag is valid
~~~

### 6.1. Data layer: AES-GCM AAD

Suppose data is stored as:

~~~json
{
  "tenantId": "tenant-A",
  "documentId": "invoice-154",
  "formatVersion": 1,
  "kekId": "kms-billing-prod",
  "kekVersion": "v3",
  "wrappedDek": "<base64 wrapped data key>",
  "nonce": "<base64 nonce>",
  "ciphertextAndTag": "<base64 ciphertext with GCM tag>"
}
~~~

This illustrates structure, **not real ciphertext**. The application can reconstruct AAD from namespace, purpose, format version, and **authorized tenant/document**. If binding key ID/version too, specify exact byte encoding and how old records decrypt after rotation.

**Never keep plaintext DEKs** in this record. **Nonce, wrapped DEK, and metadata** are not inherently secret, though wrapped DEKs require proper wrapping and metadata must be authenticated/checked in the right places.

### 6.2. KMS layer: encryption context is not always identical to AAD

Some KMS APIs support an **encryption context** consisting of key-value pairs supplied when creating an encrypted data key and required again during unwrapping. Capabilities, encoding, IAM policies binding on context, data limits, and mismatch behaviors **depend on the provider and key type**.

Conceptual context example:

~~~json
{
  "service": "billing",
  "tenant": "tenant-A",
  "purpose": "invoice-data-key"
}
~~~

Never put **passwords, access tokens, sensitive personal details, or secret data** into encryption contexts; some systems write contexts to audit logs. Never trust user-supplied tenant values: bind to **authenticated identity and business policy**.

**KMS/HSM does not replace application AAD and IAM.** If an application service account holds overly broad Unwrap rights, an attacker compromising that identity can still extract DEKs. If a user is authorized on the wrong resource, a valid tag cannot repair broken authorization.

### 6.3. Key rotation and AAD versions

When changing KEK or DEK, older ciphertexts may still depend on older key versions and older AAD byte layouts. Distinguish operations:

| Operation | Impact on data and AAD |
| --- | --- |
| **Rotate KEK** | Can transition wrapped DEKs to new KEK; old data ciphertext/AAD do not change automatically |
| **Rewrap DEK** | Replaces wrapping layer of the same DEK; no need to re-encrypt data or alter data-layer AAD |
| **Replace DEK and re-encrypt** | Produces new ciphertext, nonce, and tag; supplies AAD per current format |
| **Change AAD format/version** | Must retain old AAD decoding rules or decrypt and re-encrypt data under the new format |
| **Revoke/delete old keys** | Can destroy ability to decrypt unmigrated ciphertexts and backups |

If a KEK or DEK **has been compromised**, adding AAD or changing format versions **does not re-protect old ciphertexts**. Investigate exposure scope, which keys leaked, and whether DEK replacement, re-encryption, or KMS permission revocation is needed.

## 7. Threat model: what does AAD stop, and what does it not stop?

| Scenario | How can AAD/AEAD help? | Additional controls needed |
| --- | --- | --- |
| Attacker edits 1 byte in bound metadata | When decryptor supplies expected AAD, tag fails | Trusted AAD sources, authentication error handling |
| Attacker edits ciphertext/tag | Verification fails per AEAD guarantee | Block unauthenticated data, monitor and restore valid copy |
| Swapping ciphertext between two invoices while keeping target invoice ID | If invoice ID is in AAD built from valid request, check fails | Authorization checks on invoice ID |
| Transplanting ciphertext + AAD + tag + nonce intact into an equally accepted context | AAD won't detect if expected context didn't change | Bind external owner/ID outside record and enforce access checks |
| Replaying an intact valid message | Tag remains valid; AAD does not prevent replay automatically | Protocol sequence/nonce, checked timestamps, idempotency IDs, or state |
| Compromised DEK | Anyone holding DEK can forge valid ciphertext/tag for arbitrary AAD | Rotation, re-encrypt affected data, key governance, investigation |
| Workload has overly broad Encrypt/Decrypt rights | Tag is valid even during abuse | IAM, business checks, quotas, anomaly alerts |
| Reusing nonce with same AES-GCM key | AAD cannot fix severe cryptographic failure | Unique nonce strategy, usage limits, and rotation |
| AAD contains sensitive info | AAD content remains readable | Classify data, encrypt confidential fields, protect logs |
| Server alters AAD field order/encoding | Different AAD bytes make valid data unreadable | Canonical encoding, versioning, compatibility testing |

### 7.1. Replay differs from message modification

Suppose a valid payment transaction includes a timestamp in AAD. An attacker replays **the exact ciphertext + nonce + tag + timestamp**. AEAD verification still succeeds because every input matches creation time. Only when the application **checks that the timestamp is within a valid window**, tracks processed transaction IDs, or validates sequence numbers can replay be rejected under business rules.

Putting a timestamp in AAD ensures the timestamp wasn't silently tampered with, yet **does not automatically make the timestamp fresh proof**.

### 7.2. AAD and identity authentication

If an application receives:

~~~text
GET /tenants/B/invoices/154
~~~

and the logged-in account belongs to tenant A, first **deny at the authorization layer**. Never call KMS/AEAD just to test whether it decrypts. Decryption succeeding or failing is a data integrity check, **not an invoice access-control system**.

If authorized for tenant B, the application must construct AAD from **validated tenant B and invoice 154**. Feeding request-supplied IDs directly into AAD before authorization risks unauthorized decryption or corrupted audit logs.

## 8. Error handling, observability, and auditing

AAD-related failures usually fall into two buckets: **data tampering** and **inconsistent implementation**. Both cause AEAD authentication failures. Do not always assume an attack from a single bad tag; investigate context.

Signals worth monitoring:

- Spike in **authentication failures** following a deployment, format upgrade, or serialization library change.
- Repeated queries from a workload attempting to decrypt another tenant's data or invalid IDs.
- Unusual surges in KMS DEK unwrapping, especially on the same data with differing contexts.
- Unexpected modifications to key policies, granted roles, rotation schedules, or key versions.
- Traffic still using deprecated AAD versions past allowed transition windows.

Logs can record: **request ID, key ID/version, error type, schema/AAD version, non-sensitive or properly redacted resource ID, principal/workload, timestamp**. **Never log plaintext, plaintext DEKs, KEKs, access tokens, sensitive personal data, or raw AAD bytes if they contain confidential info.** Protect logs from unauthorized reading/tampering/deletion and define retention periods.

For external APIs, return generic errors such as **unable to verify record** or **unable to process request**, per use case and policy. Avoid error messages revealing other tenants' data, plaintext content, or key structure.

If a bug stems from rolling out an AAD serialization change, inspect **format version, key selection, nonce, tag, and actual AAD bytes** in a test environment using non-sensitive sample data. Never create a fallback decryption path that drops AAD or skips tag checking to "rescue" data.

## 9. Implementation workflow for long-lived data with AAD

For Java systems using KMS/HSM and envelope encryption, a practical workflow follows these steps:

1. **Define trust boundaries:** which service creates invoices, who can read them, and which tenant/document IDs come from identity or verified ID stores.
2. **Select AAD fields:** namespace, purpose, version, tenant, document. Pick only fields needing integrity; avoid constantly mutating fields or secrets.
3. **Specify byte encoding:** length-prefixed or canonical format, field order and types, charset, Unicode rules, and empty vs. absent values.
4. **Pick standard AEAD:** e.g., AES-256-GCM with 128-bit tag; generate random DEKs, enforce per-DEK unique nonces.
5. **Protect DEKs:** wrap DEKs under KEKs managed by KMS/HSM, apply least-privilege IAM, and audit sensitive operations.
6. **Persist decryption metadata:** nonce, ciphertext/tag, wrapped DEK, key ID/version, AAD format version, and fields needed to reconstruct trusted context.
7. **Enforce business-layer checks:** authenticate principal/tenant and verify resource read permissions before calling KMS and decrypting.
8. **Decrypt and verify:** supply exact AAD bytes, accept results only after tag verification passes; handle errors uniformly.
9. **Design rotation/migration:** test decrypting historical data, migrated records, and backups prior to destroying old key/format versions.
10. **Monitor incidents:** track tag errors, cross-tenant attempts, Decrypt abuse, policy shifts, and leaked-key investigation plans.

### Comparison of AAD storage strategies

| Storage strategy | Pros | Risks and conditions |
| --- | --- | --- |
| Store exact AAD bytes alongside ciphertext | Easy to reproduce verification | Does not guarantee AAD matches expected tenant/document if trusting stored bytes alone; may expose metadata |
| Store fields and reconstruct AAD | Flexible querying, structured metadata | Requires canonical byte rules and field-source authorization; migrations need versioning |
| Build AAD from trusted server-side resource identifiers | Tightly binds ciphertext to requested resource | Requires stable ID/ownership sources; identifier changes may require re-encryption |
| Omit AAD (empty AAD) | AEAD still protects ciphertext | No extra cryptographic binding to business metadata |

**Empty AAD does not automatically make AEAD insecure:** if an application has no metadata needing binding, authenticated encryption still protects ciphertext. Problems arise when business logic **needs** ciphertext bound to context and the system leaves AAD blank or builds it wrong.

## 10. Common misconceptions

**"AAD is encrypted alongside plaintext."** False. AAD is **authenticated** but **not encrypted** by AEAD. To hide tenant or field values, protect them separately.

**"If changing AAD makes decryption fail, our authorization is solid."** False. Decryption failing proves a context mismatch under AEAD; authorization still requires verifying whether the user is permitted to view that tenant/record.

**"Putting tenant ID in AAD always stops all record-swapping attacks."** True only when the decryptor constructs **expected AAD from a trusted source**. If both ciphertext and tenant ID are swapped and the app trusts the swapped metadata, AAD may fail to stop it.

**"AAD makes timestamps anti-replay."** Authenticating a timestamp prevents modifying the timestamp without the key; it does not forbid resending an intact prior valid message.

**"Key ID stored in JSON is already authenticated."** Key ID merely selects a key. If binding key ID/version to a record is needed, define how it is authenticated and never trust arbitrary client-specified keys.

**"Every symmetric encryption has updateAAD."** False. AAD is a capability of appropriate **AEAD** primitives; AES-CBC APIs do not support it natively. Migrating CBC to AEAD requires format design, data migration, and proper error handling.

**"With AAD, nonces don't matter."** False. For AES-GCM, **reusing a nonce under the same key** can destroy both confidentiality and integrity.

**"If the tag fails, retry decryption without AAD."** That is a dangerous security downgrade if AAD enforces tenant/document binding. Reject and investigate the failure instead.

## 11. Checklist and self-check questions

### Checklist

1. Which metadata fields require **integrity** without needing encryption?
2. Does AAD contain any secret info or personal data that should stay hidden?
3. Are AAD bytes deterministically encoded by **schema, charset, order, length-prefix, and version**?
4. Are tenant/document IDs obtained from **authenticated and authorized sources**?
5. Do encryption and decryption supply **identical AAD bytes** under the right key/nonce?
6. Are **non-colliding nonces under the same AES-GCM key** and key usage caps enforced?
7. Are **ciphertext, tag, nonce, key ID/version, wrapped DEK, and AAD version** persisted for long-lived data?
8. Is authorization checked **before KMS Decrypt/Unwrap** and plaintext withheld until tag verification passes?
9. Is anti-replay/idempotency implemented at the business layer when messages represent transactions or events?
10. Are **rotation, AAD version migration, backup/restore, auditing, and bad-tag handling** planned?

### Question 1: Is AAD part of the encrypted plaintext?

**Answer:** No. AAD enters AEAD authentication, yet is not encrypted by that operation. Decryption must provide the exact same AAD to verify the tag.

### Question 2: Why might putting tenant ID from a database row into AAD fail to stop record swapping?

**Answer:** If an attacker can move ciphertext, tag, nonce, and tenant ID intact, the application might feed the spoofed/moved tenant ID as AAD and decrypt successfully. Systems must bind AAD to **tenant from authenticated identity and resource permissions**.

### Question 3: Does AAD containing a timestamp prevent replay?

**Answer:** AAD verifies the timestamp wasn't altered; however, a valid old message bundle can still be resent. Anti-replay needs time windows, state, sequences, idempotency, or protocol rules.

### Question 4: If delimiters or field order in AAD change, can old data still be decrypted?

**Answer:** Likely **no**, because different AAD bytes cause tag mismatch. Persist or determine the old format version, preserve old decoding rules, and plan migrations.

### Question 5: Does AES-GCM authenticating AAD help recover securely if a DEK leaks?

**Answer:** No. Anyone holding the DEK can produce valid new ciphertexts and tags for arbitrary AAD. Investigate, revoke access, rotate keys, and re-encrypt affected data as needed.

### Question 6: Does KMS encryption context automatically replace Java AES-GCM updateAAD?

**Answer:** No. KMS context protects/binds the **wrapped DEK** at the KMS layer; `updateAAD` protects the **payload ciphertext** at the application AEAD layer. Both scopes must be designed and verified separately.

## Conclusion

**Associated data (AAD) is metadata authenticated without encryption** inside an AEAD operation. When built from trusted context and encoded deterministically into bytes, AAD safeguards the link between ciphertext and **tenant, resource, version, purpose, or protocol headers**.

AAD delivers its value alongside **AES-GCM or suitable AEAD, unique nonces, KMS/HSM-protected DEKs/KEKs, least-privilege permissions, planned rotation, and auditing**. Principal/resource authorization and anti-replay remain responsibilities of the protocol and business layers. A secure key management system protects **key material**, **key usage permissions**, and **the context under which data may be decrypted** simultaneously.
