# EdDSA: Digital Signatures and Integrity Verification Goals in Java

> **Scope:** Java 15 introduced the **Edwards-Curve Digital Signature Algorithm (EdDSA)** into the Java Cryptography Architecture via **JEP 339**. `Ed25519` and `Ed448` remain supported digital signature algorithms on modern JDKs. This lesson focuses on **data integrity**, **key-based** origin authentication, the difference from encryption, and how to use the `Signature` API correctly and safely.

## 1. Why Are Digital Signatures Needed?

Consider a transaction record:

~~~text
transactionId=tx-42
recipient=account-7
amount=100
currency=VND
~~~

If the data is only sent or stored as plain text, the recipient cannot tell simply by reading the content whether the amount, recipient account, and transaction ID were approved by the issuer, or whether the bytes were altered during transmission or storage.

A **digital signature** is cryptographic proof created with a **private key** over an **exact message**. The recipient uses the corresponding **public key** to verify:

- **Integrity:** whether the message being verified has the exact bytes signed by the holder of the private key. When bytes change, the original signature will no longer verify successfully under standard cryptographic security assumptions.
- **Key-based origin authentication:** a valid signature proves a relationship with the private key corresponding to the **public key used for verification**. To authenticate the *identity of a partner, organization, or user*, you must also verify that the public key was actually issued to an authorized principal.

Do not conclude that `verify(...) == true` automatically means "this data was issued by company X" without an established **trust relationship** for the public key. An attacker can generate their own key pair, sign forged data, and supply their own public key; verification may succeed with that public key, yet it **does not prove the legitimate partner**.

### A Signature Does Not Hide Data

EdDSA **does not encrypt the message**: the content can be transmitted in readable form. If you need content confidentiality in transit, use properly authenticated TLS; if you need confidentiality for stored data, use an appropriate encryption mechanism. Digital signatures and encryption solve **different requirements** and can be combined when needed.

## 2. Two-Party Model: Sign with Private Key, Verify with Public Key

~~~text
SIGNER                                      VERIFIER

privateKey                                  trusted publicKey
messageBytes                                      |
     |                                            |
     v                                            v
EdDSA Sign --------------> signatureBytes ---> EdDSA Verify
     |                                            ^
     +---------------> messageBytes --------------+
                                                  |
                                                  v
                                     valid true / false / error
~~~

Components:

1. **Message bytes:** the exact byte sequence fed into the algorithm, such as the UTF-8 encoding of a clearly formatted text.
2. **PrivateKey:** used only by the party authorized to sign; must be protected.
3. **Signature bytes:** the signature returned by `Signature.sign()`.
4. **PublicKey:** used for verification; **does not** require knowledge of the private key.
5. **Trust policy:** maps the public key to the signer, signing permissions, message types, and validity period.

If a signature is invalid, the system must **reject** it; it must never alter the bytes or switch to a sender-supplied public key to try to force a `true` result.

## 3. EdDSA, Ed25519, and Ed448 in Java 15

**EdDSA** is a family of digital signature algorithms based on Edwards curves, specified in **RFC 8032**. JEP 339 brought the required algorithms into Java SE/JDK 15. Two common variants:

| Property | Ed25519 | Ed448 |
| --- | --- | --- |
| Curve | edwards25519 | edwards448 |
| Java algorithm name | `"Ed25519"` | `"Ed448"` |
| Pure signature length per RFC 8032 | **64 bytes** | **114 bytes** |
| Nominal security strength per RFC | About 128 bits | About 224 bits |
| Hash function defined in the algorithm | SHA-512 | SHAKE256 |
| Purpose | Digital signature | Digital signature |

The name `"EdDSA"` is also a standard algorithm name in JCA, but when you need to guarantee the exact curve, use the specific name `"Ed25519"` or `"Ed448"` in both `KeyPairGenerator` and `Signature`.

Initialization example:

~~~java
// Illustrative snippet inside a method that handles security exceptions.
KeyPairGenerator keyGenerator =
        KeyPairGenerator.getInstance("Ed25519");
KeyPair pair = keyGenerator.generateKeyPair();

Signature signature = Signature.getInstance("Ed25519");
~~~

The classes above belong to `java.security`. This snippet generates a new key pair for demonstration; in production, private keys must be managed with appropriate identity binding, signing permissions, rotation, and protection.

**Distinguish three easily confused algorithms:**

- **Ed25519:** signing and verifying digital signatures.
- **X25519:** key exchange / key agreement, **not** signatures. Do not use `KeyAgreement.getInstance("X25519")` for signing.
- **ECDSA:** a different signature family with different rules and encoding; the algorithm `SHA256withECDSA` is not equivalent to Ed25519.

### Ed25519 Is Deterministic

Pure Ed25519 per RFC 8032 is a **deterministic** signing algorithm: the same private key and the same message bytes produce the same signature. That **does not** make **key pair** generation predictable: key generation still requires secure randomness.

Determinism also **does not mean replay protection**. A valid message and signature can be replayed intact if the protocol does not check a requestId, nonce, or expiration.

Do not invent a signing variant by hashing the message first with SHA-256 and then calling Ed25519. RFC 8032 already specifies internal hashing; Ed25519ph is a separate prehash variant and is **not equivalent** to signing a SHA-256 digest with pure Ed25519.

## 4. Java Signature API: Lifecycle of One Signing Operation

`java.security.Signature` is the primary API in the Java Cryptography Architecture:

~~~java
// Illustrative snippet: PrivateKey privateKey and byte[] bytes are already available.
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(bytes);
byte[] signatureBytes = signer.sign();
~~~

Flow:

1. **`getInstance("Ed25519")`:** locates a security provider supporting this algorithm; may throw `NoSuchAlgorithmException` if unavailable.
2. **`initSign(privateKey)`:** places the engine in signing state with the private key; may throw `InvalidKeyException` if the key is unsuitable.
3. **`update(bytes)`:** feeds the exact data to be signed in order.
4. **`sign()`:** completes the signature and returns a `byte[]`.

Do **not** use a private key as a "decryption key" or treat `Signature` as a cipher. The returned signature is in the EdDSA algorithm format, not encrypted content.

### Symmetric in Data, Asymmetric in Keys for Verification

~~~java
// Illustrative snippet: PublicKey trustedPublicKey,
// byte[] bytes, and byte[] signatureBytes are already available.
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(trustedPublicKey);
verifier.update(bytes);
boolean valid = verifier.verify(signatureBytes);
~~~

Here:

- The **public** key must be one already trusted by the recipient to verify the partner or issuer.
- `update` must receive the **exact same sequence of bytes** as the signing side.
- `verify` returns `true` when verification succeeds and `false` when invalid; key, provider, or format errors may also throw an **exception**.
- An exception is not "partial success"; the system should **fail closed**.

`Signature` is a stateful engine. Avoid sharing a single instance as a singleton across multiple requests or threads without synchronization per the provider contract; the simplest approach is to create a separate engine instance per operation.

## 5. Runnable Java: Original Message, Tampered Message, Wrong Key, and Base64

Save the file **`EdDsaIntegrityDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Arrays;
import java.util.Base64;

public class EdDsaIntegrityDemo {
    static byte[] sign(PrivateKey key, byte[] message)
            throws GeneralSecurityException {
        Signature s = Signature.getInstance("Ed25519");
        s.initSign(key);
        s.update(message);
        return s.sign();
    }

    static boolean verify(
            PublicKey key, byte[] message, byte[] signature)
            throws GeneralSecurityException {
        Signature s = Signature.getInstance("Ed25519");
        s.initVerify(key);
        s.update(message);
        return s.verify(signature);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("Ed25519");
        KeyPair owner = generator.generateKeyPair();

        String content = "Hóa đơn #42: amount=100 VND";
        byte[] original =
                content.getBytes(StandardCharsets.UTF_8);

        byte[] signed = sign(owner.getPrivate(), original);
        System.out.println("signature bytes: " + signed.length);
        System.out.println("original valid: "
                + verify(owner.getPublic(), original, signed));

        byte[] changed = content.replace("100", "900")
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("tampered valid: "
                + verify(owner.getPublic(), changed, signed));

        byte[] withNewline = (content + "\n")
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("newline changed valid: "
                + verify(owner.getPublic(), withNewline, signed));

        KeyPair another = generator.generateKeyPair();
        System.out.println("different key valid: "
                + verify(another.getPublic(), original, signed));

        String transport =
                Base64.getEncoder().encodeToString(signed);
        byte[] restored =
                Base64.getDecoder().decode(transport);
        System.out.println("Base64 roundtrip valid: "
                + verify(owner.getPublic(), original, restored));

        byte[] signedAgain = sign(owner.getPrivate(), original);
        System.out.println("deterministic: "
                + Arrays.equals(signed, signedAgain));
    }
}
~~~

Compile and run with JDK 17+ using a provider that supports Ed25519:

~~~bash
javac EdDsaIntegrityDemo.java
java EdDsaIntegrityDemo
~~~

**Expected stdout:** (the other key pair is generated randomly; collision probability is negligible)

~~~text
signature bytes: 64
original valid: true
tampered valid: false
newline changed valid: false
different key valid: false
Base64 roundtrip valid: true
deterministic: true
~~~

Explanation:

- **64 bytes** is the Ed25519 signature length per RFC 8032.
- With the matching public key and exact message bytes, `verify` returns `true`.
- Changing `amount=100` to `amount=900` alters the bytes, causing the original signature to no longer verify.
- Appending even a single LF byte (`\n`) causes verification to fail.
- A public key from a **different** key pair cannot verify a signature created by the original private key.
- Encoding the signature to Base64 and decoding it back to the original bytes **does not affect** verification; Base64 is strictly a **transport encoding**.
- Pure Ed25519 produces the same signature when re-signing the same bytes with the same private key.

In practice, the public key trusted by the system must be **distributed, stored, and managed** according to an identity policy. Generating a new key pair on each run is solely for learning the API.

When compiling with a compiler that supports targeting the Java 15 API level:

~~~bash
javac --release 15 EdDsaIntegrityDemo.java
~~~

JEP 339 is a finalized Java 15 feature and does not require `--enable-preview`.

## 6. Integrity Applies to **Bytes**, Not Visible Content

EdDSA signatures are computed over a **byte sequence**. Strings that look nearly identical can still have different bytes:

- `LF` versus `CRLF` line endings.
- Two Unicode representations (`NFC`/`NFD`) of the same accented character.
- UTF-8 versus a different charset.
- Leading/trailing whitespace, tabs, or a BOM.
- Two JSON serializations with different key ordering or escaping.
- Two representations of numbers, timestamps, or URLs that have the same meaning but different bytes.

Example:

~~~java
String a = "A\nB";
String b = "A\r\nB";
boolean same = Arrays.equals(
        a.getBytes(StandardCharsets.UTF_8),
        b.getBytes(StandardCharsets.UTF_8)); // false
~~~

The snippet above is a **fragment inside a method**, assuming `Arrays` and `StandardCharsets` are imported.

`Signature.verify` does not normalize newlines, normalize Unicode, canonicalize JSON, or trim whitespace. If one side signs **raw bytes** while the other side parses and re-serializes before verifying, verification can fail even though a human reader sees equivalent content.

### Design Approach A: Sign the Exact Payload Bytes

~~~text
Data source
    -> serialize once into exact form -> payloadBytes
    -> sign(payloadBytes) -> signature
    -> transmit payloadBytes + signature + keyId
    -> verify(payloadBytes, signature, trusted publicKey)
    -> parse data after verification
~~~

This design is relatively simple and easy to debug. Do not modify payload bytes in transit. `keyId` only helps look up a key; it does not guarantee identity if looked up in the wrong registry.

### Design Approach B: Sign a Defined Canonical Form

If the protocol needs to match parsed and normalized data, it must specify **canonicalization** in detail: encoding, Unicode rules, field ordering, number encoding, string escaping, nulls, whitespace, line endings, and which fields may be omitted or retained.

**Conceptual diagram** example:

~~~text
business object
 -> canonical serializer per shared specification
 -> canonicalBytes
 -> Ed25519 signature over canonicalBytes
 -> recipient reconstructs exact canonicalBytes
 -> verify
~~~

Do not assume that "sorting keys and calling `toString()`" produces reliable canonical JSON. When signing JSON in canonical form, consider a well-defined canonicalization mechanism appropriate for the protocol (such as the JSON Canonicalization Scheme). Every participating party must apply **the exact same rules** and test edge cases involving Unicode, large numbers, escaping, and newlines.

**Rule:** never normalize "for readability" on only one side when it is not specified in the data contract. That is a common source of signature verification failures.

## 7. Signatures Do Not Replace Replay Protection or Authorization

A signature does not inherently carry a trusted timestamp, nor does it mark "this transaction has already been processed once."

Example of a valid request:

~~~text
version=1
requestId=req-123
recipient=account-7
amount=100
issuedAt=2026-11-08T00:00:00Z
expiresAt=2026-11-08T00:05:00Z
~~~

If the recipient merely calls `verify` and then executes the transfer, an attacker can replay **the exact signed message and signature**. Every byte remains unchanged, so verification can still return `true`.

You must bind **and sign** business-relevant fields:

- `requestId`/nonce/idempotency key: marks the request as already used.
- `issuedAt`/`expiresAt` and clock policy: limits validity duration.
- `recipient`, `amount`, `currency`: prevents modifying a critical field while keeping the signature valid over the rest.
- `messageType`, `protocolVersion`, `audience`, `tenantId`, `resourceId` if applicable: restricts the context in which the signature is valid.

After successful verification, the system must still **authorize the signer's permissions**, check expiration, reject already-processed `requestId` values, and enforce appropriate idempotency/atomicity. Checking timestamps without storing request state can still allow replays within the validity window.

### Domain Separation

The same key is sometimes used for multiple message types; the risk is that a signature for a message with identical bytes in protocol A is accepted in protocol B.

At the **application layer**, use unambiguous message encoding and a static prefix/context defined inside the **signed bytes**, such as `version` + `messageType` + body length. Do not merely attach a label outside the signature and assume that label is protected.

Do not alter the Ed25519 cryptographic formula yourself; the goal is to **format the message** unambiguously before `Signature.update`.

## 8. Comparing EdDSA with Hashes, HMAC, Encryption, and TLS

| Mechanism | Primary capability | What it does not provide by itself |
| --- | --- | --- |
| Hash such as SHA-256 | Digest to check whether data changed | If an attacker modifies the payload and recomputes the hash, **there is no sender authentication** |
| HMAC | Integrity authentication using a **shared secret** | Does not support public verification without revealing the shared secret |
| EdDSA signature | Verifies a message with a **public key**; private key is used to sign | Does not encrypt, and does not by itself verify identity or prevent replay |
| Properly configured TLS | Confidentiality and integrity of a network connection | Does not inherently provide a payload signature that persists after forwarding or storage |
| Encryption/AEAD | Content confidentiality; AEAD also protects integrity under a secret key | Not a publicly verifiable signature from a signer |
| Checksum/CRC | Detects accidental data corruption | Does not resist intentional modification |

**Use EdDSA when** multiple parties need to verify a release, message, or artifact without being given the private key: signed software manifests, messages verified after storage, documents/messages exchanged with third parties, or records with a managed issuer.

**You do not necessarily need EdDSA** when an application only needs to detect accidental transmission errors; in protocols based on a shared secret, HMAC may be appropriate. The decision depends on goals and trust model, not on a slogan like "signing is always safer."

## 9. Public Keys Must Be Trusted in Advance

An attack scenario:

1. The application expects data from **Partner A**.
2. The attacker generates an Ed25519 key pair and signs a forged payload.
3. The attacker sends the payload, signature, and **the attacker's own public key**.
4. The application calls `verify(payload, signature, suppliedPublicKey)` → `true`.
5. The application accepts it as "signed by Partner A" → **wrong**, because key ownership was never verified.

Proper application-layer solution:

- Distribute public keys over an authenticated channel, trust store, certificate/pinning, or trusted key registry.
- `keyId` is only a **key lookup identifier**; resolve it to a public key in an **authorized** registry, never trusting an arbitrary new key supplied by an incoming message.
- Bind keys to signer identity, tenant/audience, message type, algorithm version, signing permissions, and validity status.
- Maintain policies for key rotation, revocation, compromise response, and rules for re-verifying historical signatures.
- Write audit logs at an appropriate level while avoiding logging private keys or sensitive data.

### Protecting Private Keys

Private keys are critical assets:

- Never hardcode private keys in source code, commit them to Git, or write them to logs.
- Use access-controlled storage, secret managers, KeyStore, HSM, or KMS appropriate to the algorithm and operational requirements.
- Restrict which users or processes can invoke signing; do not grant every service permission to produce issuer signatures.
- Establish procedures for rotation, revocation, and incident response upon suspected compromise.
- Never mistake `Base64.encode(privateKeyBytes)` for secure encryption; Base64 only changes representation.

A cryptographically valid signature does not automatically guarantee **legal non-repudiation**: that also depends on principal identification, key access controls, revocation history, trusted timestamps, and operational/legal processes.

## 10. Signatures and Key Encoding: Base64 Is Not Encryption

`Signature.sign()` returns the signature `byte[]`. It can be encoded as Base64 when transmitted over JSON or HTTP:

~~~java
String value = Base64.getEncoder().encodeToString(signatureBytes);
byte[] restored = Base64.getDecoder().decode(value);
~~~

This is an **illustrative snippet inside a method** and requires importing `java.util.Base64`.

- For **Ed25519**, a raw signature is **64 bytes** long.
- For **Ed448**, a raw signature is **114 bytes** long.
- The Base64 length differs from the raw byte length due to encoding; do not infer the algorithm solely from text appearance when the protocol already defines standard metadata.
- A signature does not contain the original message, and Base64 provides no secrecy.

When exporting or importing Java keys, do not assume `PublicKey.getEncoded()` is always a raw 32-byte Ed25519 public key. JCA key objects typically use **X.509 SubjectPublicKeyInfo** for public keys and **PKCS#8** for private keys, with headers and algorithm identifiers. When importing, use `KeyFactory` with `X509EncodedKeySpec`/`PKCS8EncodedKeySpec` according to the actual format; some keys inside an HSM cannot be exported.

**Never use `SecretKeySpec` for EdDSA private/public keys**: EdDSA is an asymmetric algorithm, not an HMAC key.

## 11. Pitfalls with Large Data and Arbitrary Prehashing

`Signature.update(...)` has overloads that accept partial buffers. For large files, you can read in chunks instead of allocating a single array for the entire file:

~~~java
// Illustrative snippet inside a method handling IOException/SignatureException.
// Assumes signer.initSign(privateKey) and InputStream input already exist.
byte[] buffer = new byte[8192];
int count;
while ((count = input.read(buffer)) != -1) {
    if (count > 0) {
        signer.update(buffer, 0, count);
    }
}
byte[] signed = signer.sign();
~~~

The verifying side must pass the **exact byte sequence in the exact same order**, even if chunk sizes differ.

**Do not manually compute SHA-256 first and call Ed25519 expecting compatibility with a signer of the original message:**

~~~java
// Warning: this illustrative snippet signs the digest, not the original message.
byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(messageBytes);
signer.update(digest);
~~~

If you pass the digest to `update`, the algorithm **signs the digest bytes themselves**. That differs from directly signing the message bytes as defined by pure Ed25519. Ed25519ph/Ed448ph in RFC 8032 are **separate variants**; they must not be equated with manually hashing via SHA-256.

A provider may buffer data internally, so the chunked `update` API **does not guarantee** every implementation uses constant memory for arbitrary payloads. Test the provider and workload when handling very large files.

## 12. Verification Flow Following Fail-Closed Principles

A system should follow a clear, ordered pipeline:

~~~text
1. Receive payload + signature + keyId + protocolVersion
2. Enforce size, structure, and format limits
3. Determine the algorithm from the system's allowlist/policy
4. Look up the TRUSTED publicKey by keyId and check permissions/validity
5. Reconstruct the EXACT bytes that were signed
6. Signature.initVerify(publicKey), update(bytes), verify(signature)
7. verify=false or exception -> REJECT
8. verify=true -> check audience, expiry, nonce/requestId, authorization
9. Only if all pass -> execute business logic / idempotency atomically
~~~

Do not allow the sender to freely choose a weak algorithm or swap keys arbitrarily via an `alg` field in the payload. Select the algorithm from an allowlist and bind it to the key policy, version, and message type. If metadata such as tenant, expiration, or amount affects decisions, it must be **unambiguously included in or bound to the signed bytes**.

## 13. Common Bugs, Symptoms, and Fixes

| Symptom | Typical cause | Fix |
| --- | --- | --- |
| `verify()` returns false even though text looks identical | Different newlines, charset, Unicode form, or JSON escaping | Compare exact bytes; standardize serialization |
| `verify()` succeeds on attacker's forged payload | Public key is not bound to a trusted signer | Use a trust store, certificate, or registered keys |
| Signature is valid but request is processed twice | Missing replay protection | Use nonce/requestId, expiry, and idempotency |
| `NoSuchAlgorithmException` | Provider lacks Ed25519 | Choose a JDK/provider supporting the standard name |
| `InvalidKeyException` | Key does not match the algorithm or curve | Use the proper Ed25519 key pair and encoding |
| `SignatureException` or malformed signature | Corrupted or invalid signature bytes | Fail closed; enforce length limits and check transport |
| Using `X25519` with `Signature` | X25519 is for key agreement | Use `Signature.getInstance("Ed25519")` |
| Computing `SHA-256(message)` before Ed25519 | Signs digest instead of protocol message | Sign the bytes defined by the protocol |
| Mistaking Base64 for encryption | Signature/content remains public | Encrypt separately when confidentiality is required |
| Private key committed to repository or logged | Attacker can forge signatures | Proper key management, rotation, and revocation |
| Allowing any action simply because `verify=true` | Missing authorization, timestamp, or resource checks | Enforce policy checks after signature verification |
| Signing only some fields and omitting `recipient` | Unsigned fields can be tampered with | Sign all critical fields |
| Algorithm taken unchecked from input | Algorithm confusion / downgrade | Use an allowlist and key policy |
| Sharing one `Signature` object across concurrent requests | Engine state gets corrupted | Use a separate instance per operation or synchronize safely |

## 14. Tests Needed Before Production Use

1. **Happy path:** exact bytes, matching public key, valid signature → `true`.
2. **Modified data:** alter one character, one byte, or a meaningful field → verification fails.
3. **Wrong key:** verify with a different public key → fails.
4. **Invalid signature:** alter or truncate the signature → fails or throws an exception handled as failure.
5. **Encoding:** LF/CRLF, precomposed/decomposed Unicode, UTF-8, whitespace → verify against the contract.
6. **Base64:** roundtrip encode/decode preserves signature bytes.
7. **Replay:** valid message/signature with an already-used `requestId` → rejected by the business layer.
8. **Expiration:** valid signature with an expired `expiresAt` → rejected.
9. **Key rotation:** old/new keys resolved via `keyId` and policy status.
10. **Malformed input:** corrupted Base64, unknown `keyId`, oversized message, disallowed algorithm → fail closed.
11. **Cross-provider:** when interoperating across different systems, use **RFC 8032 test vectors** and business test datasets to verify interoperability.

Do not test only `verify=true`. Security tests must confirm that all **critical failure conditions** are rejected.

## 15. Self-Assessment Questions

**Q1.** An attacker changes `amount=100` to `amount=900` after the message was signed. If `amount` is included in the signed data, what happens?

**Answer:** The original signature will no longer verify successfully against the trusted public key and the modified data, under Ed25519 security assumptions.

**Q2.** An attacker generates their own Ed25519 key pair, signs a forged message, and sends their public key along with the message. Does `verify=true` prove the message was issued by the real partner?

**Answer:** **No**. It only concludes that the signature matches the **supplied public key**. You must establish a trusted public key bound to the partner via a mechanism outside the signature itself.

**Q3.** Does an EdDSA signature inherently prevent replay attacks?

**Answer:** No. You need a `requestId`/nonce, expiration, and receiver-side state/idempotency; the relevant fields must be signed.

**Q4.** Why can changing `LF` to `CRLF` cause verification to fail even though the text looks identical?

**Answer:** EdDSA signs **exact bytes**. A single LF byte differs from two CRLF bytes. The verifier must check the exact byte representation or apply the exact same predefined canonicalization.

**Q5.** Is `MessageDigest.getInstance("SHA-256")` sufficient to guarantee a message came from the real partner?

**Answer:** No. A hash has no private key or secret to authenticate the sender; an attacker can alter the message and recompute the hash.

**Q6.** What is the most important difference between HMAC and EdDSA regarding verification by third parties?

**Answer:** HMAC requires the verifier to know the shared secret; EdDSA allows verification using the public key without sharing the private key.

**Q7.** Should you call `Signature.getInstance("SHA256withEd25519")` to get a "stronger hash"?

**Answer:** No. Use the standard name `Ed25519` and the RFC 8032 procedure. Do not assume an arbitrary composite algorithm name is equivalent or supported by a provider.

**Q8.** Why does `Base64.encode(signature)` not increase security?

**Answer:** Base64 is a reversible text representation of bytes; it adds no secrecy, grants no trust, and does not alter the signature.

**Q9.** After a key is compromised, does `verify=true` on an old document prove for certain that the document was signed before the compromise?

**Answer:** No. A signature does not prove signing time by itself; you need trusted processes, verifiable timestamps/audit trails, revocation status, and validation policies.

## 16. Authoritative Documentation Still Applicable

- **JEP 339 — EdDSA in Java 15:** https://openjdk.org/jeps/339
- **RFC 8032 — Ed25519, Ed448, and test vectors:** https://www.rfc-editor.org/rfc/rfc8032
- **Oracle Java SE 17 — `java.security.Signature`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html
- **Oracle Java SE 17 — `KeyPairGenerator`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyPairGenerator.html
- **Oracle Java SE 17 — Security Standard Algorithm Names:** https://docs.oracle.com/en/java/javase/17/docs/specs/security/standard-names.html
- **Oracle Java SE 17 — JDK Providers Documentation:** https://docs.oracle.com/en/java/javase/17/security/oracle-providers.html

**Conclusion:** EdDSA is a **digital signature** mechanism that uses a private key to sign and a public key to verify the **integrity and key-based origin** of a message. It **does not replace** encryption, identity management, authorization, or replay protection. A sound design requires choosing standard algorithms, protecting private keys, distributing trusted public keys, signing the exact bytes, and implementing complete business validation checks.
