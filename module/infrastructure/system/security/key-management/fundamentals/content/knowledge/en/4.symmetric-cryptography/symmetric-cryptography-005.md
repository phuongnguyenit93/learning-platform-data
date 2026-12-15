# ChaCha20-Poly1305

> **Chapter:** Symmetric Cryptography  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What is ChaCha20-Poly1305 and what problem does it solve?

**ChaCha20-Poly1305** is an **authenticated symmetric encryption (AEAD — Authenticated Encryption with Associated Data)** mechanism combining two components:

- **ChaCha20:** a stream cipher that generates a pseudorandom byte stream from a secret key, nonce, and counter; plaintext is XORed with this stream to produce ciphertext.
- **Poly1305:** a message authentication code (MAC) algorithm using a one-time key, producing an authentication tag to verify integrity and authenticity among parties sharing the key.

The two components are **combined according to a defined AEAD specification**, rather than encrypting with ChaCha20 and appending an arbitrary MAC. The IETF construction is specified in **RFC 8439**; this is the variant commonly encountered in cryptographic libraries and the TLS 1.3 protocol.

Suppose a service stores shipping addresses or sends sensitive data over a network channel. Plain encryption can conceal contents, but if ciphertext is tampered with or swapped onto another object, the application must detect it. ChaCha20-Poly1305 simultaneously provides:

1. **Confidentiality:** someone without the key cannot feasibly recover plaintext from ciphertext.
2. **Integrity:** unauthorized modification of ciphertext, tag, or authenticated context data causes decryption to fail with negligible probability of acceptance under the algorithm's security assumptions.
3. **Authenticated associated data:** ciphertext can be bound to tenant, message type, record ID, or protocol version without encrypting those fields.

**Critical condition:** each encryption under a key must use a **non-colliding nonce**. Reusing a **(key, nonce)** pair is a severe flaw that can break both content confidentiality and authentication guarantees.

## 2. Inputs and outputs of ChaCha20-Poly1305 AEAD

| Component | Size / role | Must keep secret? |
| --- | --- | --- |
| **Key** | **256-bit (32-byte)** symmetric key | **Yes**; only authorized components may use it |
| **Nonce** | IETF variant uses **96 bits (12 bytes)**, must be unique under the same key | No; however it **must not be reused** with the same key |
| **Plaintext** | Data to conceal | Yes, per data policy |
| **AAD (Additional Authenticated Data)** | Metadata authenticated but not encrypted | Not necessarily; exact bytes must match on decryption |
| **Ciphertext** | Encrypted data of the same length as plaintext | Can be stored or transmitted, yet still requires data access control |
| **Authentication tag** | **128 bits (16 bytes)** in the RFC 8439 construction | No; must be verified before accepting results |

Conceptual model:

~~~text
(ciphertext, tag) = Seal(key, nonce, plaintext, AAD)

plaintext = Open(key, nonce, ciphertext, tag, AAD)
            or authentication error if data is invalid
~~~

To decrypt successfully, the application needs the **exact key, nonce, ciphertext, tag, and matching AAD byte sequence**. Never ignore authentication errors or use partially decrypted plaintext after tag verification fails.

### A nonce is not a key

The nonce can be stored alongside ciphertext; security does not rely on keeping the nonce secret. It relies on **nonce uniqueness per key**. A 12-byte nonce from a CSPRNG is often convenient in small examples, but in high-volume or multi-instance systems, assess collision probability and consider counter/identifier strategies guaranteeing uniqueness. Never use timestamps alone as nonces because multiple requests can occur at the same timestamp.

### AAD is authenticated but not encrypted

For example, a record containing ciphertext of an account number and metadata:

~~~json
{
  "tenantId": "tenant-42",
  "recordId": "record-1001",
  "algorithm": "ChaCha20-Poly1305",
  "keyVersion": "v3",
  "nonce": "<base64-of-12-bytes>",
  "ciphertextAndTag": "<base64>"
}
~~~

The application can use **tenant ID + record ID + data format** as AAD. When ciphertext is moved to another record where authenticated context changes, the tag becomes invalid. However, **client-supplied AAD is not a source of truth for authorization**. The server must verify user permissions and determine tenant/record from authenticated context, while normalizing AAD encoding so both directions yield identical byte sequences.

## 3. How do ChaCha20 and Poly1305 work together?

In the IETF variant, ChaCha20 uses a 256-bit key, 96-bit nonce, and 32-bit block counter. ChaCha20 processes data in **64-byte** keystream blocks; ciphertext is formed by XORing plaintext with the corresponding keystream.

A distinctive aspect of this AEAD is using ChaCha20 to derive a **one-time Poly1305 key per ciphertext**:

1. From the key and nonce, the **ChaCha20 block with counter = 0** generates material for the one-time Poly1305 key (first 32 bytes of the block; internal handling per RFC 8439).
2. Data is encrypted with ChaCha20 **starting at counter = 1**, so the keystream block reserved for Poly1305 is never reused.
3. Poly1305 computes the tag over AAD and ciphertext, including specified padding and length fields per the AEAD format.
4. The recipient recomputes the tag under the same key and nonce, accepting plaintext only if authentication succeeds.

~~~mermaid
flowchart TD
    K[256-bit Key] --> B0[ChaCha20 counter = 0]
    N[96-bit Nonce] --> B0
    B0 --> OTP[One-time Poly1305 key]
    K --> B1[ChaCha20 counter from 1]
    N --> B1
    P[Plaintext] --> B1
    B1 --> C[Ciphertext]
    C --> M[MAC framing: AAD + padding + ciphertext + lengths]
    A[AAD] --> M
    OTP --> T[Poly1305 produces 128-bit tag]
    M --> T
    C --> O[AEAD output]
    T --> O
~~~

In detail, the MAC input in RFC 8439 consists of AAD, zero-padding to a 16-byte boundary, ciphertext, corresponding padding, followed by two **64-bit little-endian** length fields for AAD and ciphertext. **Never implement this sequence manually** in application code: use a complete AEAD primitive from a maintained library to avoid byte-order, length, and tag-verification bugs.

**Technical limit:** the IETF variant has a 32-bit block counter; data encrypted under a single nonce invocation is bounded by the available ChaCha20 blocks (approximately just under 256 GiB). Libraries may enforce tighter limits. This is **not** a reason to encrypt hundreds of GiB as a single message; large data is normally split into records/chunks with ordering bounds, per-chunk nonces, and tags under a designed protocol.

## 4. Why is reusing a key and nonce a severe flaw?

ChaCha20 is a stream cipher: for a fixed key and nonce, it produces the exact same keystream. Encrypting two distinct plaintexts **P1** and **P2** with the same key/nonce pair yields:

~~~text
C1 = P1 XOR keystream
C2 = P2 XOR keystream

C1 XOR C2 = P1 XOR P2
~~~

An attacker possessing both ciphertexts can deduce relationships between the two plaintexts; if one plaintext is known or its structure is predictable, they can recover additional data. Furthermore, the one-time Poly1305 key is also **reused** under the same key/nonce pair, breaking the authentication mechanism's security assumption and introducing forgery risk.

This is a **correctness issue in algorithm usage**, and cannot be fixed by increasing key entropy from 256 bits to any larger length. **IETF ChaCha20-Poly1305 is not nonce-reuse resistant**; do not confuse it with AEAD modes specifically designed to mitigate harm when a nonce is reused.

### Two nonce management strategies

| Nonce generation approach | Pros | Risks to control |
| --- | --- | --- |
| **96-bit random from CSPRNG** | Easy to use for bounded message counts; no durable counter needed | Collision probability rises with encryptions under same key; must cap volume and rotate |
| **Per-key unique counter** | Can guarantee no collisions if allocated properly | Duplicates after restart/rollback, multiple machines sharing a counter, or counter overflow |
| **Instance + counter nonce partitioning** | Suitable for distributed systems when fully designed | Must allocate unique prefixes/namespaces and plan for restarts and failovers |

In multi-node systems, **never let each node start its counter at 0 under the same key**. If using counters, persist state durably or assign non-overlapping nonce spaces, guarding against snapshot rollbacks and topology changes.

A new key creates a **fresh nonce domain**. However, deciding when to switch keys must consider message volume, technical limits, and data protection policies rather than calendar dates alone.

## 5. What does ChaCha20-Poly1305 protect, and what does it not protect?

### Guarantees when used properly

- Conceals plaintext from observers seeing only ciphertext.
- Detects tampering of ciphertext and AAD via tag verification.
- Allows binding ciphertext to a defined context, such as tenant ID and record ID.
- Runs efficiently across many platforms without requiring dedicated AES hardware acceleration in many scenarios.

### What AEAD does not solve by itself

- **Replay:** an attacker can replay a valid AEAD message. Requires sequence numbers, transaction IDs, timestamps/time windows, and anti-replay state at the protocol layer if needed by the application.
- **Authorization:** knowing a key or having KMS permissions does not imply permission to read all data. Business-level access control per object is still required.
- **Identity attribution outside the protocol:** the tag proves data was created by a principal authorized to use the key, not which specific individual sent it when multiple parties share the key.
- **Digital signatures / non-repudiation:** AEAD uses a shared secret key and does not substitute for asymmetric signatures.
- **Compromised endpoint protection:** plaintext or keys residing in application memory can still be exposed.
- **Data erasure:** rotating a key does not erase previously read plaintext, caches, backups, or copies.

### Comparison with AES-GCM

| Criterion | ChaCha20-Poly1305 (IETF) | AES-GCM |
| --- | --- | --- |
| Cryptographic basis | ChaCha20 (stream cipher) + Poly1305 MAC | AES (block cipher) in GCM mode |
| Typical key size | 256 bits | 128, 192, or 256 bits per AES; common deployments use 128/256 |
| Typical nonce | 96 bits, **non-repeating under same key** | 96 bits is typical, **non-repeating under same key** |
| Typical authentication tag | 128 bits | Commonly 128 bits, with other configurable lengths per specific mechanisms |
| Performance | Can be advantageous on hardware without AES acceleration | Usually very fast on hardware with AES-NI/PMULL or equivalent acceleration |
| Integration | TLS 1.3, AEAD libraries, JCA/JCE support in suitable JDKs | TLS, storage systems, many KMS/HSM services |

Neither algorithm is **always faster or always safer in every environment**. Choice must rely on libraries, system configuration, compatibility requirements, applicable standards, and benchmarks on real hardware. For both, **nonce reuse** is a severe design flaw.

## 6. Java 17 example: encrypting and verifying with JCA

Java 11+ includes standard **ChaCha20-Poly1305** support via JCA/JCE in compatible providers. The example below runs on JDK 17 supporting the algorithm: generating a key with **KeyGenerator**, a 12-byte nonce with **SecureRandom**, authenticating AAD, and encrypting/decrypting via **Cipher**. Test data is synthetic, not real user info.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public class ChaCha20Poly1305Example {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_LENGTH = 12;

    static byte[] encrypt(
            SecretKey key, byte[] nonce, byte[] aad, byte[] plaintext)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        // In JCA, output contains ciphertext and authentication tag.
        return cipher.doFinal(plaintext);
    }

    static byte[] decrypt(
            SecretKey key, byte[] nonce, byte[] aad, byte[] ciphertextAndTag)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.DECRYPT_MODE, key, new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        // Throws AEADBadTagException if tag / AAD / ciphertext is invalid.
        return cipher.doFinal(ciphertextAndTag);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256);
        SecretKey key = generator.generateKey();

        // Each encryption under the same key must use a unique nonce.
        // Demo encrypts only once; production requires a full nonce strategy.
        byte[] nonce = new byte[NONCE_LENGTH];
        RANDOM.nextBytes(nonce);

        // Real applications need consistent, trusted AAD formatting.
        byte[] aad = "tenant-42|record-1001|format-v1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Du lieu mau"
                .getBytes(StandardCharsets.UTF_8);

        byte[] ciphertextAndTag = encrypt(key, nonce, aad, plaintext);
        byte[] restored = decrypt(key, nonce, aad, ciphertextAndTag);

        if (!Arrays.equals(plaintext, restored)) {
            throw new IllegalStateException("Decryption mismatch");
        }
        System.out.println("AEAD encryption/decryption: OK");

        // Test: modifying tag/ciphertext must cause decryption to fail.
        byte[] tampered = ciphertextAndTag.clone();
        tampered[tampered.length - 1] ^= 1;
        try {
            decrypt(key, nonce, aad, tampered);
            throw new AssertionError("Tampered message was accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Tampered data rejected: OK");
        }
    }
}
~~~

In this example, `nonce` **is reused when decrypting the exact ciphertext just created**, which is normal because decryption requires the exact nonce used during encryption. The prohibition is **never encrypting a new message with the same (key, nonce) pair**.

Notes when moving code to production:

1. **Never store plaintext keys alongside ciphertext.** The example keeps the key in memory only to demonstrate the API; real applications need KMS, envelope encryption, and access control.
2. **AAD must have unambiguous encoding** (e.g., protobuf/canonical binary with explicit field lengths), identical during encryption and decryption; avoid unseparated concatenation if distinct sets of values can yield identical byte sequences.
3. **Never swallow AEADBadTagException.** If the tag fails, reject the entire message; never retry with other keys or arbitrary AAD just to "make decryption work."
4. **Never log keys, sensitive nonce–key relationships, plaintext, or full decrypted data.** Nonces are not secret, but logging them can expose context metadata and create unnecessary observation surfaces.
5. **Guarantee non-colliding nonces across all instances sharing a key.** Independent SecureRandom per instance yields unpredictable values but does not guarantee absolute uniqueness as message volumes grow.
6. **Never manually truncate authentication tags.** Tag format and framing depend on the API/library; JCA returns ciphertext combined with the tag.

## 7. Application with KMS, HSM, and envelope encryption

For data at rest, a 256-bit secret key used for ChaCha20-Poly1305 can serve as a **DEK (Data Encryption Key)**. To avoid storing plaintext DEKs alongside data, architectures commonly use a **KEK (Key Encryption Key)** managed by KMS/HSM.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant KMS as KMS / HSM
    participant Store as Data Store
    App->>KMS: Request DEK creation / protection per permissions
    KMS-->>App: Ephemeral plaintext DEK + wrapped DEK
    App->>App: Generate unique nonce and AAD
    App->>App: ChaCha20-Poly1305 Seal(DEK, nonce, plaintext, AAD)
    App->>Store: Store ciphertext + tag + nonce + wrapped DEK + metadata
    Store-->>App: Read encrypted payload
    App->>KMS: Unwrap DEK per permissions
    KMS-->>App: Plaintext DEK if allowed
    App->>App: Open(DEK, nonce, ciphertext, tag, AAD)
~~~

**Important integration requirement:** many KMS services offer AES, RSA, or proprietary wrap/unwrap APIs; **never assume every KMS directly provides a ChaCha20-Poly1305 API**. You can use a securely generated 256-bit DEK for ChaCha20-Poly1305 inside the application while KMS/HSM protects that DEK via a provider-supported wrapping mechanism. Data-key generation contracts and wrapped DEK formats vary across services and must be verified for compatibility.

A stored payload may look like:

~~~json
{
  "formatVersion": 1,
  "algorithm": "ChaCha20-Poly1305",
  "kekId": "customer-data-key",
  "kekVersion": "v3",
  "wrappedDek": "<base64>",
  "nonce": "<base64>",
  "ciphertextAndTag": "<base64>",
  "aadContext": {
    "tenantId": "tenant-42",
    "recordId": "record-1001"
  }
}
~~~

Define **rules for encoding AAD into bytes** and store sufficient info to reconstruct identical AAD on future decryption. Include fields needing swap protection—such as format version, algorithm, object ID, and relevant metadata—in the authenticated context per design. Key identifiers and metadata supplied by the datastore must only be used after validity and authorization checks; allowing arbitrary key ID selection risks wrong-key usage or cross-tenant bypass.

### Rotating DEKs and KEKs

- **KEK rotation:** create a new wrapping key version; DEKs can be **rewrapped** under the new KEK without re-encrypting ChaCha20-Poly1305 data if the wrapping mechanism supports it.
- **DEK rotation:** data encrypted under an old DEK typically must be **decrypted and re-encrypted** with a new DEK and fresh nonce, producing a new tag.
- **DEK compromise incident:** rewrapping the old DEK **does not eliminate** the risk of decrypting previously captured ciphertext; assess replacing the DEK, re-encrypting data, revoking permissions, and handling copies.
- **Cryptoperiod:** the window allowed for encrypting new data under a DEK may end before the time needed to decrypt old data. Never destroy DEKs/KEKs while backups still depend on them without a recovery plan.

## 8. ChaCha20-Poly1305 in TLS 1.3

TLS 1.3 supports the cipher suite **TLS_CHACHA20_POLY1305_SHA256**. The cipher suite name indicates AEAD uses ChaCha20-Poly1305 and the hash function in the key schedule is SHA-256. **It does not mean TLS uses a single fixed ChaCha20 key forever.**

TLS 1.3 handles secret establishment, derives directional and stage-specific **traffic keys**, and manages nonces, record sequence numbers, record limits, and key updates per specification. Applications using standard TLS libraries **do not manually generate nonces or compute Poly1305 tags per TLS record**.

Server digital signatures and certificates provide **identity authentication**, whereas ChaCha20-Poly1305 protects session data using derived symmetric keys. Forward secrecy depends on the key agreement mechanism (such as (EC)DHE) and protection of ephemeral secrets, **not an automatic property of ChaCha20-Poly1305 itself**.

At the application layer, if data still needs protection **after TLS terminates at the server**, consider encryption at rest or dedicated end-to-end encryption. TLS does not replace DEK and KEK key management.

## 9. Common pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Reusing **(key, nonce)** when encrypting | Leaks plaintext relationships, breaks authentication guarantees | Allocate unique nonces or partition nonce spaces; rotate within limits |
| Using ChaCha20 without Poly1305 for an AEAD use case | Lacks equivalent integrity and authenticity checks | Use the full **ChaCha20-Poly1305** primitive |
| Using different AAD between encrypt/decrypt | Decryption always fails or reveals design flaws | Canonical AAD format; payload versioning |
| Trusting client-sent tenant ID as sufficient authorization | Allows decrypting or accessing wrong tenant | Bind tenant via authenticated identity and business permissions |
| Ignoring tag verification failures | Can process tampered messages | Reject entire message on authentication failure |
| Generating nonces from timestamps or resetting counters | Can collide under same key, especially across nodes | Bounded-usage CSPRNG or securely distributed counters |
| Storing plaintext DEKs in DB beside ciphertext | DB leak exposes both key and data | Envelope encryption, separate KMS/HSM and IAM |
| Treating KEK rotation as replacing a leaked DEK | Old ciphertexts remain at risk | Investigate incident, replace DEK / re-encrypt when needed |
| Missing key ID or format version | Undecryptable after rotation | Store complete metadata and verify compatibility |
| Treating large data as one unbounded AEAD message | Exceeds library/algorithm limits, hard to recover | Use chunked AEAD protocol with authenticated nonces, order, and finality |
| Using AEAD tags as digital signatures | No non-repudiation among parties sharing the key | Use asymmetric signatures when signer proof is needed |
| Assuming encryption blocks replay | Valid old messages can be resubmitted | Add protocol/application anti-replay protection |

## 10. Design scenario: multi-tenant customer data

A platform stores phone numbers and shipping addresses for multiple businesses. Data must be protected at rest in the database. The engineering team picks ChaCha20-Poly1305 for application encryption and uses KMS to protect DEKs.

**When writing a record:**

1. The API authenticates the caller and checks write permission for the exact tenant/record.
2. The service retrieves a DEK per policy; if sharing a DEK across multiple records, it enforces a cross-instance non-colliding nonce strategy. Alternatively, use a fresh DEK for a smaller scope to reduce uses per key.
3. The service encrypts plaintext with a fresh nonce; AAD binds tenant ID, record ID, and format version using a consistent byte encoding.
4. The service stores ciphertext with tag, nonce, wrapped DEK, key ID/version, and required metadata; never stores plaintext DEK.

**When reading:**

1. The API verifies read permissions from user identity, not solely from incoming request parameters.
2. The service reads the ciphertext and validated metadata; KMS authenticates the workload and enforces DEK unwrap permissions.
3. The service reconstructs AAD from the authenticated tenant and record, decrypts, and verifies the tag.
4. If the tag fails, the service rejects and writes appropriate audit records; never returns plaintext or "fixes" AAD from untrusted input.

**If a DEK is suspected compromised:** operations identifies affected records/tenants, blocks unauthorized access, investigates KMS audit logs, migrates necessary data to a new DEK, and handles lingering plaintext/key copies. Never merely rename a key version and assume old data is safe.

**When exporting large datasets:** do not split ciphertext into pieces and re-encrypt arbitrarily with the same nonce; if chunking, every chunk must have a non-colliding nonce, its own tag, a sequence number, and an overall authentication mechanism to detect dropped, duplicated, or reordered chunks.

## 11. Secure deployment checklist

- [ ] Using complete **ChaCha20-Poly1305 AEAD** from a trusted cryptographic library?
- [ ] Secret key is 256 bits, generated by a suitable CSPRNG or KMS workflow?
- [ ] 96-bit nonce **unique per key** across all nodes, including after restart/failover/restore?
- [ ] Library generates and verifies full 128-bit tag without swallowing `AEADBadTagException`?
- [ ] Exact same AAD bytes on both directions, tied to authenticated context in an unambiguous format?
- [ ] Anti-replay controls in place if the application transmits replayable operations?
- [ ] Key ID/version, algorithm/version, nonce, and wrapped DEK properly included in payload?
- [ ] DEKs and KEKs separated by purpose, least-privilege access, and managed by KMS/HSM where appropriate?
- [ ] Plans for DEK/KEK rotation, reading historical data, backups, and key destruction?
- [ ] No keys, plaintexts, or sensitive data in logs, traces, or shared memory dumps?
- [ ] Monitoring encryption volume per key, nonce collision risk, tag failures, and policy changes?
- [ ] For large data, chunking designed with order authentication instead of reusing nonces?
- [ ] Verified JDK/provider compatibility, ciphertext/tag framing, and system standard requirements?

## 12. Self-check questions

**1. How does ChaCha20 differ from Poly1305?**  
ChaCha20 is a stream cipher that hides plaintext. Poly1305 is a MAC that authenticates content; in AEAD, the one-time Poly1305 key is derived from ChaCha20 per RFC 8439.

**2. Why must a publicly stored nonce still be unique?**  
Nonces are not secret material. However, repeating the same key and nonce regenerates the ChaCha20 stream and one-time Poly1305 key, breaking confidentiality and authenticity.

**3. Is AAD encrypted?**  
No. AAD is authenticated alongside ciphertext but remains in plaintext. Control the source and formatting of AAD to bind ciphertext to the right object.

**4. Does ChaCha20-Poly1305 prevent message replay?**  
Not automatically. A valid ciphertext/tag can be replayed; protocols must check sequence numbers, timestamps, message IDs, or anti-replay state if required.

**5. Why might KMS KEK rotation fail to remediate a DEK compromise?**  
Because the old DEK remains the key directly decrypting the data. Rewrapping the DEK with a new KEK does not invalidate the DEK copy an attacker already extracted.

**6. Why does Java require `updateAAD()` before `doFinal()`?**  
AAD is authentication context that must enter the AEAD primitive before finalizing the message; decryption must supply the exact AAD used at encryption so the tag verifies.

**7. Does ChaCha20-Poly1305 replace digital signatures or API access controls?**  
No. The tag protects messages among principals sharing a key. Digital signatures and business permission checks address different needs.

## Key takeaways

**ChaCha20-Poly1305 is an AEAD using ChaCha20 to encrypt and Poly1305 to authenticate ciphertext and AAD.** The IETF variant typically uses a **256-bit key, 96-bit nonce, and 128-bit tag**. To stay secure, **never encrypt two messages with the same (key, nonce) pair**, verify the tag before accepting plaintext, design trusted AAD, handle replay where required, and manage keys across their full lifecycle. Combining ChaCha20-Poly1305 with DEK/KEK, KMS/HSM, least privilege, auditing, rotation, revocation, and recovery makes data protection architectures stronger at both the cryptographic and operational layers.
