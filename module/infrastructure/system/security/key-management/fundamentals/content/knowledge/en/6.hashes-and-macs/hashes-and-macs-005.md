# Hashing is not encryption: Distinguishing hashes, MACs, and encryption

A Java application needs to store passwords, verify whether a downloaded file was tampered with, and protect customer records in a database. All three tasks involve cryptography, yet **you cannot use the same hash operation to replace encryption or authentication**. Hashing creates a fingerprint of data; encryption keeps data confidential so it can be decrypted back with a key; and a MAC verifies whether data was created or accepted by a party holding a shared secret key.

In the **Hashes and MACs** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, distinguishing these three mechanisms accurately determines how you design the key lifecycle—from generation, provisioning, storage, usage, rotation, and revocation to destruction. This lesson connects hash functions with HMAC, digital signatures, AES-GCM, KMS/HSM, envelope encryption, access control, and auditing to avoid misusing hashes as a form of fake "data encryption."

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why a **cryptographic hash is a one-way function** with no corresponding decrypt operation.
2. Distinguish **hashes, encryption, MAC/HMAC, and digital signatures** by purpose, key input, recoverability, and security guarantees.
3. Understand **preimage resistance, second-preimage resistance, and collision resistance**, and their limits when input data is predictable.
4. Choose the right approach for files, passwords, API webhooks, personal data, and records requiring confidentiality.
5. Write Java 17 examples using **SHA-256** and **HMAC-SHA-256** without inventing custom cryptographic algorithms.
6. Plan protection, distribution, and rotation of MAC keys alongside KMS/HSM, AEAD, and auditing.

## 2. What does a cryptographic hash do?

A **cryptographic hash function** is a deterministic function that takes a message of arbitrary length within algorithm limits and returns a summary value (*digest*), usually of fixed length for functions like SHA-256.

~~~text
                  H(message) = digest

 "invoice=123;amount=250000" -- SHA-256 --> 32-byte digest
 "invoice=123;amount=250001" -- SHA-256 --> a different digest

               There is no H.decrypt(digest)
~~~

For example, **SHA-256** produces a **256-bit (32-byte)** digest. Whether the data is a 1 KB file or a 1 GB file, SHA-256 still returns 32 bytes, provided the input can be processed. Because the input space is vastly larger than the digest space, **different inputs yielding the same digest inevitably exist**; a secure algorithm simply aims to make finding useful collisions computationally infeasible.

Common hash functions **do not take a secret key**. Anyone who has the data can compute its SHA-256, so publishing a digest **does not prove who created the data** and does not make the data confidential.

### 2.1. Why is hashing not encryption?

**Encryption** is designed so that a party with the **appropriate decryption key** can recover the plaintext. **Hashing** is designed to create a digest for verification, with no inverse algorithm that takes a digest and uniquely returns the original message.

| Question | Cryptographic hash, e.g., SHA-256 | Encryption, e.g., AES-GCM |
|---|---|---|
| Primary goal | Create fingerprints, component in integrity checks/signatures/MACs | Keep plaintext confidential and authenticate encrypted data |
| Uses a secret key? | **No** for standard SHA-256 | **Yes**, AES key |
| Can exact plaintext be recovered from output? | **No decrypt operation** | **Yes**, given the right key, parameters, and valid tag |
| Output size | SHA-256 is always 32 bytes | Ciphertext scales with data size, plus nonce/tag/metadata |
| Suitable for data that must be read back? | Cannot replace encryption | Yes, if authorized to decrypt |
| Proves sender identity? | **No** | AEAD tag proves creator/verifier share a key, not a standalone digital signature |
| When inputs are predictable | Attackers can guess and compare hashes | Cannot test decryption without the key in a sound security model |

The statement **"A hash cannot be decrypted"** does not mean "hashing data always protects secrecy." If the input space is small, an attacker can **guess messages, hash each candidate, and compare digests**. They do not mathematically invert SHA-256; they run a **dictionary/brute-force attack** over the input space.

### 2.2. Hashing differs from encoding and obfuscation

- **Base64/hex:** merely representations of bytes as strings; decodable without any key.
- **URL encoding:** character representation inside URLs; not security.
- **Hash:** has no inverse operation by design, though guessable inputs can still be searched.
- **Encryption:** has a decryption mechanism for principals possessing authorized keys.
- **Obfuscation:** disguising representation or logic to hinder readability; does not replace cryptography.

A field formatted as 64 hex characters could be a SHA-256 digest, or it could just be 32 random bytes encoded in hex. **You cannot determine the type of protection from string appearance alone.**

## 3. Three security properties of cryptographic hash functions

Let **H** be a hash function with an **n-bit** output:

| Property | Problem the attacker wants to solve | Expected general difficulty for ideal n-bit hash |
|---|---|---|
| **Preimage resistance** | Given digest y, find any x such that H(x)=y | Roughly 2^n trials in an ideal model |
| **Second-preimage resistance** | Given message x, find x' distinct from x where H(x')=H(x) | Roughly 2^n trials in an ideal model, under normal conditions |
| **Collision resistance** | Find any two inputs x != x' where H(x)=H(x') | Roughly 2^(n/2) trials due to the birthday bound |

For SHA-256, general collision work is expected around **2^128** trials, and general preimage work around **2^256** in an ideal model. These are general security baselines; **they provide no comparable guarantee for short passwords or predictable input structures**. Exact properties also depend on the algorithm and attack model.

### 3.1. Collisions are not the same as guessing plaintext

**Collision:** finding two distinct documents with the same digest without being constrained to one specific document. This can break systems that treat a digest as a unique, trusted representative of a document.

**Preimage/dictionary attack:** knowing the hash of a 6-digit PIN and trying 1,000,000 PINs sequentially is completely different from the general 256-bit preimage problem. An attacker does not need to break SHA-256 to guess a low-entropy PIN.

**Second preimage:** given a specific valid file, an attacker looks for a different file yielding that exact file's digest. This differs from freely crafting any two files with matching digests.

### 3.2. Which algorithms are appropriate?

| Algorithm | Current role | Notes |
|---|---|---|
| **SHA-256, SHA-384, SHA-512** (SHA-2) | Widely used for digests, digital signatures, HMAC, and many protocols | Use exact algorithm per policy/protocol |
| **SHA3-256, SHA3-512** | SHA-3 family, suitable alternative in supporting designs | Not byte-compatible with SHA-2 of the same bit length |
| **SHAKE128/SHAKE256** | Extendable-output function, selectable output length | Never assume "every hash has a fixed output" |
| **SHA-1** | Unsuitable for new applications requiring collision resistance | Practical collision attacks exist; avoid for signatures/adversarial integrity |
| **MD5** | Unsuitable as a cryptographic hash protecting data against adversaries | Practical collisions exist; do not use as a security trust mechanism |

MD5/SHA-1 may still appear in legacy systems or non-security checksums, but **never use their digests as tamper-resistant proof against active adversaries**. Nor should you choose "SHA-512" to directly hash passwords thinking a longer digest stops brute force: you need a **password hashing/KDF intentionally designed to slow guessing**.

## 4. Hashes, MACs, digital signatures, and AEAD solve different problems

~~~mermaid
flowchart TD
    D["Need to protect data"] --> Q{"Primary requirement?"}
    Q -->|"Fingerprint or detect differences, trusted digest source"| H["Cryptographic hash"]
    Q -->|"Authenticate messages between parties sharing a secret key"| M["MAC / HMAC"]
    Q -->|"Third parties verify authorship via public key"| S["Digital signature"]
    Q -->|"Keep confidential and authenticate ciphertext"| E["AEAD: AES-GCM"]
    Q -->|"Passwords needing later verification"| P["Password hashing: Argon2id / scrypt / PBKDF2"]
~~~

| Mechanism | Key input | Output | Protects secrecy? | What it actually authenticates |
|---|---|---|---|---|
| **SHA-256** | None | Digest | No | Does not authenticate creator on its own; only compares data to a trusted digest |
| **HMAC-SHA-256** | Secret symmetric key | MAC tag | No | Tag creator knows the shared key, within key distribution policy |
| **Ed25519 / RSA-PSS** | Private key to sign, public key to verify | Digital signature | No | Matches signing key; identity confirmed only if public key is bound to trusted source |
| **AES-256-GCM** | AES key, nonce, AAD | Ciphertext and authentication tag | **Yes** | Ciphertext/AAD unaltered under used key, if implemented properly |
| **Argon2id/scrypt/PBKDF2** | Password + salt + algorithm parameters | Derived password verifier/hash | Does not decrypt password | Verifies candidate password by recomputing derivation; does not replace session auth |

An **unkeyed** hash can be recomputed by an attacker after altering the data. Hence **a hash sent alongside a file from the same untrusted source does not prove the file was not maliciously modified**. To authenticate a file, you need a digest from a trusted channel, a digital signature, a MAC, or an appropriate authentication protocol.

## 5. MAC and HMAC: Adding a secret key to message verification

A **Message Authentication Code (MAC)** uses a secret key and a message to compute a **tag**. The verifier holding the corresponding key recomputes the tag and compares. Without the key, an attacker cannot easily forge a valid tag for a different message, under the MAC's security assumptions.

**HMAC** is a MAC construction using a cryptographic hash function according to standardized rules. **HMAC-SHA-256** uses SHA-256 internally with a secret key; it is **completely different** from computing SHA-256 of the message or manually concatenating **SHA256(secret \|\| message)**.

~~~text
Unkeyed:
    digest = SHA256(message)
    Anyone with the message can produce the digest.

With secret key:
    tag = HMAC_SHA256(macKey, message)
    Someone without macKey cannot arbitrarily forge a valid tag.

Recipient:
    expected = HMAC_SHA256(macKey, receivedMessage)
    constantTimeCompare(expected, receivedTag)
~~~

### 5.1. What HMAC provides and what it does not

| Guarantee | Provided? | Explanation |
|---|---|---|
| Message integrity against key-less adversary | **Yes**, when used properly | Changing content typically invalidates the HMAC tag |
| Authentication based on shared key possession | **Yes** | Only principals provisioned with the MAC key should be able to generate tags |
| Message confidentiality | **No** | Message remains readable unless separately encrypted |
| Proving one sender independently of the recipient | **No** | Both parties knowing the same key can generate tags; lacks asymmetric signature properties |
| Replay protection | **Not automatically** | Old message and tag remain valid without timestamp/nonce/message ID checks |
| Caller tenant identity or permissions | **Not automatically** | Requires IAM/workload identity, context binding, and policy checks |

Webhook example: sender and receiver share a securely provisioned **HMAC key**. Sender computes the tag over the **exact raw request body** (and specified context header fields). Receiver verifies the tag and checks timestamp, request ID, and time window against replay. Re-signing parsed and re-serialized JSON changes input bytes and causes tag mismatch.

### 5.2. HMAC, CMAC, and GMAC

- **HMAC:** hash-based MAC, e.g., HMAC-SHA-256; available via the **Mac** API in Java.
- **CMAC:** block-cipher-based MAC, such as AES-CMAC, with its own characteristics and usage rules.
- **GMAC:** the authentication portion of GCM without encrypting plaintext; **nonces must be unique per key**, matching GCM's security requirement.

Never arbitrarily use the same AES key for AES-GCM, GMAC, and another protocol without purpose-separation design. In systems with multiple operation types, separate keys or **derive subkeys with domain separation** using an appropriate protocol KDF.

## 6. Java 17 example: SHA-256 hashing and HMAC-SHA-256

This code uses Java's standard library to illustrate how the same message can be hashed without a key or authenticated using a secret HMAC key. The program creates an ephemeral HMAC key for learning; production environments need managed key material, owners, IDs/versions, and usage permissions.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class HashVsMacExample {
    private static byte[] sha256(byte[] message) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        return digest.digest(message);
    }

    private static byte[] hmacSha256(
            SecretKey macKey, byte[] message) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(macKey);
        return mac.doFinal(message);
    }

    public static void main(String[] args) throws Exception {
        byte[] original = "order=123;total=500000"
                .getBytes(StandardCharsets.UTF_8);
        byte[] changed = "order=123;total=900000"
                .getBytes(StandardCharsets.UTF_8);

        System.out.println("SHA-256: "
                + HexFormat.of().formatHex(sha256(original)));
        System.out.println("Digest changed: "
                + !MessageDigest.isEqual(
                        sha256(original), sha256(changed)));

        // Randomly generated HMAC key; never hardcode secrets.
        KeyGenerator keyGenerator = KeyGenerator.getInstance("HmacSHA256");
        SecretKey macKey = keyGenerator.generateKey();

        byte[] sentTag = hmacSha256(macKey, original);
        boolean accepted = MessageDigest.isEqual(
                sentTag, hmacSha256(macKey, original));
        boolean tamperedAccepted = MessageDigest.isEqual(
                sentTag, hmacSha256(macKey, changed));

        System.out.println("Original MAC valid: " + accepted);
        System.out.println("Tampered MAC valid: " + tamperedAccepted);

        // Never log macKey.getEncoded(), private keys, or passwords.
    }
}
~~~

Save as **HashVsMacExample.java**, run with JDK 17+:

~~~bash
javac HashVsMacExample.java
java HashVsMacExample
~~~

Expected output: **Digest changed: true**, **Original MAC valid: true**, **Tampered MAC valid: false**. With a plain hash, anyone can compute the SHA-256 of the modified message; with a MAC, a party without the secret key cannot forge the new tag.

**Implementation notes:**

1. **MessageDigest.getInstance("SHA-256")** only returns a digest; it does not encrypt and uses no key.
2. **Mac.getInstance("HmacSHA256")** uses a SecretKey; never concatenate a secret string with the message to mimic HMAC.
3. **MessageDigest.isEqual** compares tag bytes in a way that reduces timing leakage risks during comparison. It does not replace key protection or request authentication.
4. Both parties must agree on **message bytes**, encoding, fields, ordering, and formatting. For JSON, prefer raw bytes per contract or standardized canonical representation.
5. A valid tag does not prove a request is fresh. Without a protected nonce/timestamp/message ID and replay checks, an old request can be replayed.
6. The demo uses an **HMAC key in JVM memory** for clarity; KMS/HSM may provide **GenerateMac/VerifyMac** APIs or equivalents depending on the service.

### 6.1. Java checking a file's digest

For large files, hash **by streaming** rather than loading the entire file into RAM:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class FileSha256 {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: FileSha256 <path>");
        }
        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
        try (InputStream input = Files.newInputStream(Path.of(args[0]))) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                sha256.update(buffer, 0, count);
            }
        }
        System.out.println(HexFormat.of().formatHex(sha256.digest()));
    }
}
~~~

This digest can be compared against a SHA-256 value supplied by a **trusted source**. If both the file and the SHA-256 string were replaced by the same attacker, digest comparison can still "PASS" even for a malicious file. Therefore **hashes do not replace digital signatures on releases**.

## 7. Why not store passwords directly with SHA-256?

User passwords typically have far lower entropy than a random AES key. If you store **SHA256(password)**, an attacker obtaining the hash table can test millions of common candidates to find matching passwords. SHA-256 is designed to **compute fast**, so directly hashing passwords facilitates offline guessing attacks.

For **password storage**, use an appropriate **password hashing** mechanism, such as **Argon2id** (preferred when supported by the platform), **scrypt**, or **PBKDF2** with parameters tuned to the environment and current policies.

~~~mermaid
flowchart LR
    P["User password"] --> F["Password hashing / KDF"]
    S["Unique random salt per password"] --> F
    C["Memory/time/iteration params + version"] --> F
    F --> D["Password verifier / derived hash"]
    D --> DB[("Store with salt, parameters, and version")]
    V["Subsequent login"] --> X["Re-derive from entered password"]
    DB --> X
    X --> Y["Compare verifier and check auth policy"]
~~~

### 7.1. Salt and pepper

- **Salt:** a random value, **unique to each password verifier**; it can be stored alongside the hash. Salts prevent two users with the same password from producing identical verifiers when parameters match, and undermine precomputed/rainbow tables. **A salt is not a secret key.**
- **Pepper:** an additional secret managed by the application separately from the password database, when required by the architecture. Peppers need KMS/HSM/secret management protection, access control, and a separate lifecycle; **a pepper does not replace salts and password hashing**.
- **Work factor:** time/memory/iteration parameters impact guessing cost. Monitor hardware capability, DoS risk, authentication latency, and current guidance; never lock one static iteration count across all systems forever.

In password authentication systems, **encrypting passwords and decrypting to compare** usually introduces unnecessary risk because the system retains bulk plaintext recovery capability. Salted password verifiers with dedicated algorithms are the standard approach, barring very different problems with special business requirements.

### 7.2. Is hashing an email or phone number enough for privacy?

**No.** Emails, phone numbers, and identifiers are structured, often enumerable or guessable. `SHA-256(email)` can still be recovered by testing candidates. Plain hashing also creates **stable linkage tokens** if the same input is hashed identically across multiple datasets.

If a **matching** identifier is needed while curbing message guessing, consider **HMAC with a protected secret key** and use-case domain separation. Yet HMAC still permits record linkage under a shared key, and if the key leaks, guessable inputs can still be searched. For data that must be **read back**, use **encryption** with proper key management and decryption permissions.

## 8. Hashes in digital signatures, encryption, and key derivation

A hash can be a **component** of strong cryptographic protocols without itself being encryption:

### 8.1. Digital signatures

Some signature schemes like RSA-PSS or ECDSA use a hash function during signing/verification. The signer uses a **private key**; the recipient verifies using a **trusted public key**. Never call a SHA-256 digest sitting beside a file a "digital signature."

~~~text
SHA-256(message)                  -> digest, anyone can compute
Sign(privateKey, message/digest)  -> signature per exact algorithm
Verify(publicKey, message, signature) -> valid or invalid
~~~

With **Ed25519**, the signing algorithm has its own internal hashing procedure; applications must not assume every signing API expects a pre-hashed SHA-256 digest. Always use the right API and applicable signature format standard.

### 8.2. How do AES-GCM and MAC differ?

**AES-GCM** is AEAD: ciphertext is kept confidential under an AES key and the authentication tag verifies ciphertext/AAD. **HMAC** authenticates a message but **does not encrypt** it. With HMAC alone on plaintext, observers see the plaintext; with AES-GCM, parties without the key cannot read plaintext under a sound security model.

There is no need to tack an ad-hoc HMAC onto every AES-GCM ciphertext. If a protocol requires **Encrypt-then-MAC** or an extra digital signature, specify separate keys, context, ordering, protected byte scope, and standardized APIs. GCM already provides an authentication tag for ciphertext.

### 8.3. HKDF is not a hash to "encrypt keys"

**HKDF (HMAC-based Key Derivation Function)** uses HMAC in an **extract/expand** flow to derive subkeys from suitable input keying material (IKM) alongside salt and info. **HKDF is not encryption** and does not turn a weak password into high-entropy material. It is typically used to **derive distinct keys for distinct purposes** with domain separation.

For example, a shared secret from **ECDH/X25519** can pass through a protocol KDF to produce AES-GCM keys and other needed keys. Conversely, if a DEK was randomly generated in KMS, **envelope encryption** normally protects it via a KEK/wrapping mechanism; wrapping cannot be replaced by storing **SHA256(DEK)** because a digest cannot recover the DEK.

### 8.4. Hashes and controlling key material

In key management, digests are sometimes used as a **fingerprint/identifier** of a public key or artifact. A **public-key fingerprint** is only useful when the user compares it against a fingerprint obtained over a **trusted channel**. Hashes of private keys should not be logged or published arbitrarily: while strong random private keys are hard to deduce from digests, leaking information about secrets can be unnecessary and violate key management policies.

A **key ID/version** is metadata; it does not replace a key, grant usage permissions, or authenticate a public key just because it resembles a long hash.

## 9. HMAC key lifecycle in KMS/HSM

**SHA-256 needs no key secret**, whereas **HMAC-SHA-256 needs a secret MAC key**. When deploying HMAC across multiple services, key management questions arise: who creates the key, who can use it, how it is distributed, versioning, rotation, revocation, and how long old tags are accepted.

~~~mermaid
flowchart TD
    A["Generate HMAC key via CSPRNG or KMS/HSM"] --> B["Assign keyId, version, owner, purpose"]
    B --> C["Distribute/grant usage permissions securely"]
    C --> D["GenerateMac / VerifyMac or HMAC inside trust boundary"]
    D --> E["Audit caller, action, keyId, result"]
    E --> F["Create new MAC key version on rotation"]
    F --> G["Switch new tag creation to new key"]
    G --> H["Allow bounded verification of old tags if business needs"]
    H --> I["Revoke/disable and destroy once dependencies end"]
~~~

| Component | What is it? | Management requirement |
|---|---|---|
| **HMAC key** | Secret key material used to Generate/Verify MAC | Keep secret, limit principals and scope, version, rotate |
| **SHA-256 digest** | Unkeyed hash value | No secret-key management needed, though check info leakage on guessable inputs |
| **HMAC tag** | Message authentication value | Can travel with message; needs replay protection and verification key management |
| **keyId/keyVersion** | Metadata referencing MAC key | Tamper-resistant, choose only from allowed key registry |
| **Audit record** | Who used the key, when, outcome | Never log HMAC keys, secret tokens, or sensitive plaintext |

Some KMS/HSM systems allow **GenerateMac/VerifyMac** using non-exportable HMAC keys; supported APIs and key types depend on the provider. If applications hold HMAC keys in memory, protect key distribution paths and limit where plaintext keys exist. **Non-exportable** reduces key-byte exposure, yet a workload with overly broad GenerateMac permissions can still forge tags for fake messages.

### 9.1. Rotation and verifying old messages

Suppose a webhook API rotates from **mac-key-v3** to **mac-key-v4**:

1. Create and authorize v4; distribute the new key ID via a trusted channel.
2. Switch **GenerateMac** for new webhooks to v4.
3. During a bounded transition period, the verifier may **VerifyMac** using v3 for unexpired requests if policy permits.
4. Bind **key ID, timestamp, request ID, and body** in authenticated data; allow only registered key IDs and check against replay.
5. Disable v3 once the acceptance window closes; audit before destruction and clean up remaining key copies.

Never blindly try every MAC key indefinitely or allow callers to point to an arbitrary **key URL**. If an **HMAC key compromise** is detected, merely switching an alias while still accepting tags from the exposed key allows attackers to keep forging valid requests. Revoke and respond based on risk.

### 9.2. MACs and data encryption in envelope encryption

In **envelope encryption**, a **DEK** encrypts data via AES-GCM; a **KEK** in KMS/HSM protects the DEK. **Hash(DEK)** is not a wrapped DEK and cannot recover the DEK. If a protocol adds HMAC to authenticate metadata or messages, the **HMAC key** must be defined and managed independently by purpose or derived via standard methods—never randomly reuse DEK/KEK as MAC keys.

When a KEK rotates, DEKs can be **rewrapped** through supported workflows; ciphertext hashes cannot perform rewrapping. When a DEK is destroyed, ciphertexts can become undecryptable; plaintext or ciphertext digests **do not recover data**.

## 10. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| **SHA256(customerName)** called "name encryption" | Predictable data, cannot be read back; still leaks patterns/matching capability | If readable back, use AES-GCM/envelope encryption; protect DEK via KMS |
| Storing **SHA256(password)** without salt and cost | Easily cracked for common passwords if hashes leak | Argon2id/scrypt/PBKDF2, unique salt, and maintained parameters |
| Using MD5/SHA-1 as tamper-proof evidence | Collision risk, outdated design | SHA-2/SHA-3 and origin authentication via signature/MAC when needed |
| Sending file and SHA-256 from the same untrusted source | Attacker swaps both file and digest | Digital signature or digest from trusted channel |
| Calling **SHA256(secret + data)** an HMAC | Homemade MAC design with potential structural flaws | Use standard HMAC APIs |
| Using HMAC to "encrypt" webhook payloads | Contents remain readable | Separate AEAD encryption if confidentiality is needed |
| Using HMAC without validating timestamp/request ID | Valid old requests get replayed | MAC covers context plus anti-replay policy |
| Comparing tags with custom timing-leaking code | Can leak tag information via timing | Use verification APIs or appropriate safe byte comparison |
| Letting callers set keyId/algorithm unchecked | Wrong key selected or algorithm downgraded | Allowlist, trusted key registry, and principal policy |
| Reusing the same key for HMAC, AES-GCM, wrapping | Violates purpose separation, expands blast radius | Separate keys or KDF with proper domain separation |
| Logging HMAC keys/DEKs/private keys | Leaks key material, enabling forgery/unauthorized decryption | Forbid logging secrets; enforce permissions and monitoring |
| Thinking an AES-GCM tag is a digital signature | Confuses shared-key auth with independent authorship | Use asymmetric signatures when third-party checks are required |
| Destroying MAC keys while old webhooks still need verification | Loses ability to verify valid in-flight messages | Plan key versions and bounded transition windows |

## 11. Practical scenario: storing records and receiving webhooks

An enterprise runs three flows:

**Flow A – Storing customer records.** The application must read back addresses and phone numbers later. **Never use SHA-256 to replace original data**: that destroys readability and can leak predictable values. Instead, encrypt with **AES-GCM** using an appropriate DEK, protect the DEK via KEK/KMS, store nonce/tag/key reference, and check IAM before decrypting. If exact-match search is needed, design a dedicated, risk-assessed indexing mechanism rather than treating plain hashes as a security promise.

**Flow B – Receiving partner webhooks.** Request data may be visible to the recipient, but the recipient must verify the request came from a party provisioned with the HMAC key. Apply **HMAC-SHA-256** over specified bytes along with timestamp and message ID. Protect the HMAC key via secret management/KMS/HSM where supported, enforce policy-bound key IDs/versions, and block replays before processing transactions.

**Flow C – Releasing software packages.** Downloaders want assurance the file was not replaced. The publisher creates a **digital signature** over the artifact or manifest in a trusted format. Downloaders verify with the publisher's public key from a suitable trust anchor. SHA-256 can be displayed for lookup and verification, but an unauthenticated SHA-256 string alone does not prove the file is safe.

The three flows have different protection needs. Trying to use one hash function for all three causes serious design flaws even when SHA-256 code always returns valid digests.

## 12. Checklist for choosing hash, MAC, signature, or encryption

1. **Need to recover data?** If yes, use **encryption** with key management; do not use a hash in place of ciphertext.
2. **Only need to detect file changes?** Use a hash for matching, but ensure a **trusted digest source** if adversaries exist.
3. **Need to authenticate messages between two parties sharing a secret?** Use **MAC/HMAC** per protocol, with context, key ID/version, and anti-replay.
4. **Need third parties to verify authorship?** Use a **digital signature** with public-key trust; do not substitute digests or MACs.
5. **Need to store password verifiers?** Use **dedicated password hashing/KDF** with salt and work factor; never use direct SHA-256.
6. **Need confidentiality and data integrity?** Use AEAD such as **AES-GCM**, managing non-repeating nonces per key and exact AAD.
7. **Are inputs predictable?** Never treat plain hashes as anonymous; evaluate dictionary attacks, linkability, and HMAC/encryption needs.
8. **Are key purposes separated?** HMAC keys, DEKs, KEKs, and private signing keys each have proper policies and lifecycles.
9. **Is there a rotation/recovery plan?** Ensure old messages needing verification, old ciphertexts needing decryption, and backups are handled before key destruction.
10. **Are IAM/audits in place?** Restrict GenerateMac/VerifyMac, Sign/Decrypt/Unwrap, and keep key material out of logs, code, and CI/CD.

### Self-check questions

**Question 1.** Why can't you take a file's SHA-256 digest and "decrypt" back to the original file?

**Answer:** SHA-256 is a one-way function producing a 256-bit digest. There is no decryption key and many different inputs can share a digest; no inverse operation exists to uniquely recover the original file.

**Question 2.** An attacker knows the SHA-256 of a 6-digit PIN. Does SHA-256 still keep the PIN secret?

**Answer:** **No.** The attacker can test up to roughly one million PIN candidates and compare digests. This attacks the small input space without needing to break SHA-256.

**Question 3.** Why is SHA-256(file) sent alongside a file insufficient to prove the file came from a trusted publisher?

**Answer:** Anyone can alter the file and compute a new digest. You need a digest from a trusted channel or a valid digital signature tied to an authenticated publisher key.

**Question 4.** Does HMAC-SHA-256 encrypt webhook contents?

**Answer:** **No.** It creates a MAC tag for integrity/authenticity checks based on a shared secret key. Protecting payload confidentiality requires proper encryption.

**Question 5.** Does a valid HMAC tag mean a request cannot be replayed?

**Answer:** **No.** You must protect and verify timestamps, request IDs/sequences, expiration, and processing state per protocol.

**Question 6.** Can you store SHA256(DEK) to later replace a wrapped DEK in envelope encryption?

**Answer:** **No.** Hashing does not recover the DEK; you must use key-material wrapping/encryption or retain proper protocol derivation capability.

**Question 7.** If an HMAC key inside an HSM is non-exportable, is the risk of webhook forgery completely eliminated?

**Answer:** **Not yet.** A compromised workload with GenerateMac permission can still ask the HSM to create valid tags. Key usage permissions, scope restrictions, audit logging, and anomaly detection are required.

**Core takeaway:** **Hashing is not encryption.** Hashes produce unkeyed fingerprints; HMAC uses a **secret key** to authenticate messages; digital signatures use **private/public keys** for verification under trusted identity; and AES-GCM uses **symmetric keys** to encrypt and authenticate data. Only by choosing the right mechanism and managing keys and permissions across their lifecycle do you build a truly secure system.
