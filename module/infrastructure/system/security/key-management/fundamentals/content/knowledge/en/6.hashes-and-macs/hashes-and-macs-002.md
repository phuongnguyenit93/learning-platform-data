# SHA-256 (Secure Hash Algorithm 256-bit)

## 1. What is SHA-256?

**SHA-256** is a **cryptographic hash function** belonging to the **SHA-2** family. It takes input data of variable length and produces a **fixed-length hash/digest value of 256 bits = 32 bytes**.

~~~text
Any input data (byte[])
             |
             v
           SHA-256
             |
             v
      256-bit digest (32 bytes)
~~~

For example, the ASCII string **abc** has the following SHA-256 value in hexadecimal format:

~~~text
Input (UTF-8): "abc"
SHA-256:
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
~~~

The digest above has **64 hex characters** because each byte is represented by two hex characters. That is merely a **display format for 32 bytes**, not 64 bytes of new hash data.

SHA-256 appears in file integrity verification, content-addressed data structures, digital signatures, HMAC, key derivation functions, and many security protocols. In the **Hashes and MACs** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, SHA-256 is the foundation for understanding how to combine **hashes, symmetric/asymmetric keys, digital signatures, KMS/HSM, envelope encryption, access control, and auditing**.

> **Core distinction:** SHA-256 **is not an encryption algorithm, does not use a secret key, and does not authenticate the sender by itself**. To protect a message against an attacker modifying both the data and the digest, you must use **HMAC, digital signatures, or another appropriate authentication mechanism**.

## 2. Security properties of SHA-256

| Property | Meaning | Illustration |
|---|---|---|
| **Deterministic** | The same input byte sequence yields the same digest | Re-hashing the same intact file yields the same result |
| **Fixed-length output** | The digest is always 256 bits | Hashing a 1 KB or 1 GB file both produce 32 bytes |
| **Preimage resistance** | Given only the digest, it is very hard to find an input that produces that digest | A digest cannot be treated as compression that can be decoded |
| **Second-preimage resistance** | Given a message, it is very hard to find another message yielding the same digest | Hard to substitute a specific document while keeping the hash unchanged |
| **Collision resistance** | Hard to find **any two** distinct messages that share the same digest | Prevents intentionally crafting a pair of documents with the same hash |
| **Avalanche effect** | Changing a few input bits typically causes the digest to change substantially | A single differing byte can produce a completely different hex string |

Under a generic attack model, SHA-256 has a 256-bit output:

- **Finding a preimage** via ideal brute force requires roughly **2²⁵⁶** trials.
- **Finding a collision** via an ideal birthday attack requires roughly **2¹²⁸** trials.
- **Finding a second preimage** for a short message is typically described as roughly **2²⁵⁶** in the generic model; message length and algorithm structure can affect detailed analysis.

These numbers are **theoretical security reference levels**, not guarantees that every application using SHA-256 achieves that security level. Authentication flaws, weak passwords, leaked HMAC keys, non-canonical JSON, missing certificate checks, or KMS permission abuse can break a system without needing to find a collision.

### 2.1. Do two different inputs always produce two different digests?

**No.** SHA-256 maps an infinite number of byte sequences into a finite set of **2²⁵⁶** digests, so in principle there exist pairs of distinct inputs sharing the same hash. The security property is that it is **hard to find** a useful collision, not that collisions do not exist.

A 256-bit digest also **does not prove the data was created by a specific principal**: anyone who knows the data can compute the exact same SHA-256.

### 2.2. Does a one-way hash mean keeping data secret?

**No.** Low-entropy inputs can be guessed by trying candidates:

~~~text
Attacker knows SHA256("123456")?
  Try "12345"  -> SHA-256 -> mismatch
  Try "123456" -> SHA-256 -> match
~~~

Therefore, storing **SHA-256(password)** is insufficient to protect user passwords; you need **salted and computationally expensive password hashing/KDF**, such as **Argon2id**, scrypt, or PBKDF2 according to system requirements and policies.

## 3. How does SHA-256 process data?

SHA-256 is a hash function built on a **Merkle–Damgård iterative construction**, with a compression function processing data blocks. At an architectural level:

1. Read the **exact input byte sequence**.
2. **Padding:** append a 1 bit, necessary 0 bits, and the standard encoding of the original message length so the total length is a multiple of **512 bits**.
3. Split the padded message into **512-bit (64-byte) blocks**.
4. Initialize a **256-bit state**, divided into eight 32-bit words.
5. For each block, build a message schedule and execute **64 rounds** of 32-bit bit/word transformations, combining the state with algorithm constants.
6. After the final block, combine the eight state words to form the **256-bit digest**.

~~~mermaid
flowchart LR
    A["Input bytes"] --> B["Padding + length"]
    B --> C["Split into 512-bit blocks"]
    I["256-bit initial state"] --> D["64-round compression function / block"]
    C --> D
    D --> E["State after all blocks"]
    E --> F["256-bit digest"]
~~~

Standard SHA-256 defines how message length is represented (a 64-bit length field during padding) and operates only on inputs within specified limits. Applications normally use **standard cryptographic libraries**; do not implement bitwise rounds yourself for production use.

Technical points to remember:

- **SHA-256** and **SHA-512** both belong to the SHA-2 family, but they do not differ solely by digest truncation.
- **SHA-256** is an **unkeyed** hash algorithm; it does not know who supplied the data.
- **SHA-256 is a hashing mechanism**, not a **cryptographically secure random number generator (CSPRNG)** or a key management mechanism.
- Hashing a character string actually hashes the **bytes** after character encoding. Two different Unicode representations can produce different hashes even if they look identical.

## 4. Distinguishing hashes, checksums, MACs, encryption, and digital signatures

| Mechanism | Has a secret key? | Primary capability | Authenticates the creator? |
|---|---|---|---|
| **SHA-256** | No | Digest, collision/preimage resistance under cryptographic model | **No** |
| **CRC32 / regular checksum** | No | Detect accidental errors in transmission/storage | No; not designed against intentional tampering |
| **HMAC-SHA-256** | **Yes, symmetric key** | Message authentication between parties sharing the key | Can authenticate a **key-holding party**, but cannot independently distinguish parties holding the same key |
| **AES-GCM** | **Yes, symmetric key** | Encryption and authentication of ciphertext/AAD (AEAD) | Authenticates under key and context, not a standalone digital signature |
| **ECDSA with SHA-256** | **Yes, private key to sign**; public key to verify | Digital signature verifying a message via public key | Yes, when the public key is bound to a trusted identity |
| **KDF based on HMAC-SHA-256** | Has input secret per KDF purpose | Derive new keys | The KDF itself is not a message authentication mechanism |

**Example:** A storage object has a SHA-256 digest, and the client downloads both the file and the digest from the same compromised server. An attacker can **replace both the file and the digest**. The SHA-256 check still passes because the digest matches the new data. Proving authenticity requires a **digest from a trusted channel, a digitally signed manifest, an HMAC, or another protection mechanism**.

## 5. Integrity checking with SHA-256

An appropriate use case is **checking whether a file matches an already trusted reference digest**.

~~~text
Trusted publisher:
  file.zip -> SHA-256 -> expectedDigest

Recipient:
  download file.zip -> SHA-256 -> actualDigest

Check:
  actualDigest == expectedDigest ?
      Yes -> file bytes match the reference digest
      No  -> file is wrong or has been modified
~~~

Recommended procedure:

1. Obtain the **reference digest from an authenticated source**, such as a signed manifest verified with a trusted public key.
2. Hash the **exact byte sequence of the file**, not the filename or arbitrarily transformed contents.
3. Compare the full digest in a standardized hex/base64 format.
4. Confirm that **file, version, algorithm, timestamp, and purpose** match trusted metadata.
5. If the digest mismatches, **do not** proceed to load/execute/install the data as if it were authenticated.

When comparing a public digest against a reference value, standard comparison suffices for basic matching. When comparing an **authentication tag/MAC**, use a comparison designed to minimize execution-time leakage.

### 5.1. Can a content hash be used as an identifier?

SHA-256 is commonly used in **content-addressable storage** or deduplication: identifying data by content hash. This is a convenient mechanism to verify identical bytes, but it does not by itself determine **ownership, access permissions, sender identity, or source trustworthiness**.

If the checked data has low entropy, publishing the digest can allow guessing the content by trying candidates. Do not treat a digest as an **absolute anonymization code** for emails, phone numbers, passwords, or sensitive data.

## 6. SHA-256 in asymmetric digital signatures

Digital signature algorithms typically sign a **hash value of the message** according to the algorithm standard. For example, in Java:

- **SHA256withECDSA**: the provider hashes the message with SHA-256 and then uses ECDSA to generate the signature.
- **RSASSA-PSS with SHA-256**: uses SHA-256 within the RSA-PSS signing scheme with consistent parameters, including MGF and salt length per protocol.
- Some **KMS/HSM Sign** APIs accept the **full message** and hash it internally; others accept a **pre-computed digest**. You must know clearly which input the API expects to avoid double hashing.

~~~mermaid
flowchart LR
    M["Message m"] --> H["SHA-256(m)"]
    H --> S["Signing algorithm + private key"]
    S --> SIG["Signature"]
    M --> V["Verifier"]
    SIG --> V
    P["Trusted public key"] --> V
    V --> A{"Signature valid?"}
    A -->|Yes| K["Check permissions, expiration, context"]
    A -->|No| R["Reject"]
~~~

**Do not equate SHA-256 with ECDSA.** SHA-256 produces a digest and requires no key; ECDSA uses a private key to sign and a public key to verify. Even when verification returns true, the application must still check **certificates, identity, revocation status, expiration, business permissions, and replay protection**.

### 6.1. Which exact bytes must be signed?

For example, the following two JSON strings carry the same business meaning but have different byte sequences:

~~~json
{"amount":1000,"currency":"VND"}
~~~

~~~json
{ "currency": "VND", "amount": 1000 }
~~~

Their SHA-256 values will differ. A signature over the first string **does not automatically verify for the second**. The system must define **canonicalization** or sign an explicitly normalized byte format. This is especially critical when multiple languages or services sign/verify the same transaction.

The signed message should bind **transaction ID, version, identity or tenant, purpose, timestamp, and business nonce** if the protocol needs protection against context swapping or replay.

## 7. HMAC-SHA-256: when a hash needs secret-key authentication

**HMAC (Hash-based Message Authentication Code)** constructs a **secret-keyed MAC** from a hash function like SHA-256. **HMAC-SHA-256** produces a 256-bit (32-byte) tag unless truncated as specified by the protocol.

Conceptual notation:

\[
\operatorname{HMAC}_K(m)
= H\big((K' \oplus \mathrm{opad}) \parallel
H((K' \oplus \mathrm{ipad}) \parallel m)\big)
\]

Where H is SHA-256, K' is the key normalized according to HMAC rules, ipad/opad are padding constants, and m is the message byte sequence. **The HMAC library performs the entire calculation; applications must not manually assemble bytes from the formula.**

~~~text
                 Secret HMAC key K
                         |
Message m -------------> HMAC-SHA-256 ----> Tag (32 bytes)
                                                 |
Recipient with K -------> HMAC-SHA-256(m) -------+--> Compare tag
                                                     match / mismatch
~~~

Typical scenario: a webhook between two backends sharing a secret. The sender computes the HMAC over the exact content bytes; the recipient recomputes it and processes the request only when the tag is valid.

**HMAC-SHA-256 differs from SHA-256(message):**

| Criterion | SHA-256 | HMAC-SHA-256 |
|---|---|---|
| Secret input | None | Key K |
| Who can compute the result? | Anyone with the message | Anyone holding key K |
| Proves sender identity via shared secret? | No | Can prove the sender knows K within the trust model |
| Resists intentional tampering | No, if adversary can alter both data and digest | Yes, if K is secret and the protocol is used properly |
| Use cases | Digests, content checks, signature/KDF components | API authentication, webhook signatures, KDF |
| Key lifecycle management | No separate SHA-256 key | Must generate, provision, store, rotate, revoke, and destroy the **HMAC key** |

### 7.1. HMAC keys and access control

An HMAC key is a **symmetric secret key**, not the SHA-256 digest itself. In production deployments:

- Generate keys with a **CSPRNG** of sufficient entropy, e.g., **32 random bytes** for HMAC-SHA-256 if aligned with policy.
- Provision via a **secret store, KMS, or HSM** bound to authenticated service identities; never hard-code in source/repositories/images.
- Attach **key ID/version, purpose, environment, partner/tenant**, and usage permissions.
- Avoid arbitrarily reusing the same secret across **HMAC, AES-GCM, JWT, and other purposes**. When multiple keys are needed from one high-quality secret, use a KDF and protocol-defined domain separation.
- Separate **GenerateMac/VerifyMac** permissions if offered by KMS, as well as policy administration, rotation, and deletion permissions.
- Audit anomalous operations without writing **secret keys, bearer tokens, or sensitive payloads** to logs.

### 7.2. HMAC does not prevent replay on its own

A valid HMAC for a message **remains valid when replayed intact**. To prevent replay, you must include MAC-authenticated information such as **timestamp, request nonce, request ID, protocol version, or sequence number** and check the **time window/used state** on the receiving side.

Example MAC-signed data structure:

~~~text
"v1\n" ||
timestamp_utc || "\n" ||
request_id || "\n" ||
tenant_id || "\n" ||
method || "\n" ||
path || "\n" ||
hex(SHA256(raw_body))
~~~

This is only an **illustrative protocol pattern**. Applications must define byte encoding rules, field order, escaping, lengths, canonicalization, and how request IDs are validated; do not treat arbitrary string concatenation as a security standard. An HMAC-authenticated timestamp/nonce only stops replays when the recipient **actually validates** the time and uniqueness.

## 8. Length-extension risk: why not just concatenate secret with SHA-256?

SHA-256 has an iterative structure and processes messages block by block. With a **homemade MAC** design such as:

~~~text
Tag = SHA256(secret_key || message)
~~~

an attacker with the tag and message content can exploit **length-extension** in certain models if they can guess the secret's length, producing a valid tag for an extended message containing appropriate padding without knowing the secret.

**Common misconception:** The attacker does not need to break SHA-256; the issue is **misusing SHA-256 as an improper MAC**.

Do not replace it with **SHA256(message || secret)** and assume it is a safe MAC; simple concatenation formulas lack the guarantees, standardization, and security analysis of HMAC, and still depend on collision/input-format vulnerabilities.

**The right way:** use **HMAC-SHA-256** via standard APIs; never build a MAC by prepending or appending a secret to the message. HMAC is designed to avoid this class of length-extension flaws.

Similarly, **SHA-256(data || salt)** is not an authentication mechanism if the salt is public; a salt is not an HMAC key and does not act as a shared secret.

## 9. SHA-256 in KDFs and passwords: same name, different purpose

SHA-256 also appears in some **Key Derivation Functions (KDFs)**. Distinguish **deriving keys from cryptographic secrets** from **hashing user passwords**.

| Need | Suitable tool | Why |
|---|---|---|
| Compute document digest | **SHA-256** | Requires no secret, used to verify bytes |
| Authenticate messages between two services sharing a secret | **HMAC-SHA-256** | Secret-keyed MAC |
| Derive multiple keys from one high-quality cryptographic secret | **HKDF-SHA-256** | Extract/expand, domain separation via salt/info |
| Store user passwords | **Argon2id** or suitable password KDF | Resists bulk password guessing via computational/memory cost |
| Environments requiring PBKDF2 | **PBKDF2-HMAC-SHA-256** with proper salt and iteration count | Increases candidate password verification cost per configuration |
| Encrypt data | **AES-GCM** with DEK | SHA-256 neither encrypts nor decrypts |

### 9.1. HKDF-SHA-256

**HKDF** is based on HMAC and is typically described in two stages:

~~~text
IKM (input keying material) + salt
                |
          HKDF-Extract
                |
               PRK
                |
        HKDF-Expand(info, L)
                |
       Output Key Material
       |           |           |
     ENC key     MAC key    other key
~~~

**Info** can bind protocol version, purpose, tenant, or key role. Context binding helps **separate keys by purpose** instead of reusing the same raw key across multiple algorithms.

HKDF **does not automatically turn an easily guessed password into a strong key**. When the input is a user password, an appropriate password KDF is needed first. HKDF is normally used with input keying material that already has adequate entropy (e.g., secrets from a key-exchange protocol).

### 9.2. Why not store SHA256(password)?

Passwords usually have far lower entropy than the 256-bit output. Attackers can try millions of common candidates by hashing each and comparing. Adding a **salt** avoids shared hashes and reduces precomputed lookup table effectiveness, but **a single round of SHA-256 is still too fast** as a general password storage solution.

Systems should store a **unique per-account salt alongside the output of a properly configured password hashing/KDF**, plus algorithm metadata and parameters for future upgrades. Do not invent **SHA256(salt || password)** as an equivalent to Argon2id.

## 10. Java JCA: computing SHA-256 and verifying HMAC-SHA-256

Java provides **MessageDigest** for SHA-256 and **Mac** for HMAC-SHA-256. The following Java 17+ example runs standalone; the HMAC key is randomly generated for demonstration and exists only in the demo process's memory.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class Sha256AndHmacDemo {

    static byte[] sha256(byte[] input) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        return digest.digest(input);
    }

    static byte[] hmacSha256(byte[] secret, byte[] message)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    static boolean verifyMac(
            byte[] secret, byte[] message, byte[] receivedTag)
            throws Exception {
        byte[] expectedTag = hmacSha256(secret, message);
        // Reduce timing leak risk when comparing authentication tags.
        return MessageDigest.isEqual(expectedTag, receivedTag);
    }

    public static void main(String[] args) throws Exception {
        // Well-known test vector: SHA-256("abc").
        byte[] digest = sha256("abc".getBytes(StandardCharsets.UTF_8));
        String actualHex = HexFormat.of().formatHex(digest);
        String expectedHex =
            "ba7816bf8f01cfea414140de5dae2223b00361"
          + "a396177a9cb410ff61f20015ad";

        if (!expectedHex.equals(actualHex)) {
            throw new IllegalStateException("SHA-256 test vector mismatch");
        }

        // Demo shared secret for HMAC; never hard-code secrets.
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);

        byte[] message = "tenant=42;order=123;amount=5000"
            .getBytes(StandardCharsets.UTF_8);
        byte[] tag = hmacSha256(secret, message);

        boolean originalAccepted = verifyMac(secret, message, tag);
        byte[] tampered = "tenant=42;order=123;amount=9000"
            .getBytes(StandardCharsets.UTF_8);
        boolean tamperedAccepted = verifyMac(secret, tampered, tag);

        if (!originalAccepted || tamperedAccepted) {
            throw new IllegalStateException("HMAC verification error");
        }

        System.out.println("SHA-256 test vector OK");
        System.out.println("HMAC verification OK");

        // Reduce time the secret exists in a controllable byte array.
        Arrays.fill(secret, (byte) 0);
    }
}
~~~

**Explanation:**

1. **MessageDigest.getInstance("SHA-256")** computes an unkeyed hash. The result is **byte[32]**, which can be converted to hex for storage or display.
2. **Mac.getInstance("HmacSHA256")** is a MAC with a **secret key**. HMAC is not equivalent to calling MessageDigest and concatenating a key.
3. When verifying HMAC, **recompute the tag from the same secret and exact message bytes**. Use **MessageDigest.isEqual** to reduce comparison timing differences; still verify tag length, key version, and protocol policy.
4. **MessageDigest** and **Mac** are stateful objects; do not share a single instance across multiple threads without synchronization. The example creates a new instance per call.
5. **Copies of the secret inside SecretKeySpec/provider/JVM may persist** after clearing the original array; **Arrays.fill** does not guarantee clearing all secret material from memory. Production deployments need proper key protection mechanisms.
6. In real systems, the secret should live in **KMS/HSM or a secret store**; some KMS systems provide **GenerateMac/VerifyMac** APIs that compute HMAC without exporting key material. If applications compute HMAC locally, control the provisioning path and secret lifecycle.

### 10.1. Checking SHA-256 for large files via streaming

There is no need to load the entire file into RAM. Create a **MessageDigest** and update it in chunks:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class FileSha256 {
    public static String hash(Path path) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");

        try (InputStream in = Files.newInputStream(path)) {
            byte[] buffer = new byte[8192];
            int n;
            while ((n = in.read(buffer)) != -1) {
                if (n > 0) {
                    md.update(buffer, 0, n);
                }
            }
        }

        return HexFormat.of().formatHex(md.digest());
    }
}
~~~

The function above only **computes the digest**; it does not confirm that the file came from a trusted source. When comparing against a reference digest, the application must verify the digest source, file read permissions, and whether the file could be concurrently modified during processing.

## 11. SHA-256 in KMS/HSM systems and envelope encryption

Each data protection mechanism performs a distinct function:

~~~mermaid
flowchart TD
    D["Original data"] --> A["AES-GCM with DEK"]
    A --> C["Ciphertext + nonce + tag"]
    K["KMS/HSM holds KEK"] --> W["Wrap/unwrap DEK"]
    W --> E["Encrypted DEK"]
    C --> S["Storage repository"]
    E --> S
    D --> H["SHA-256 digest (if content verification needed)"]
    H --> M["Manifest / metadata"]
    P["Private signing key in KMS/HSM"] --> SIG["Sign manifest with appropriate signature algorithm"]
    M --> SIG
    SIG --> T["Signature for recipient verification"]
~~~

In the diagram:

- **DEK** (Data Encryption Key) is used with **AES-GCM** to protect confidentiality and authenticated integrity of data.
- **KEK** (Key Encryption Key) in KMS/HSM **wraps/unwraps** the DEK; the wrapping mechanism follows the KMS algorithm, not SHA-256 by default.
- **SHA-256** can create digests of content or manifests for byte verification and digital signature support.
- **ECDSA/RSA-PSS** can use SHA-256 as a component of the signing scheme to bind the manifest to the **signing private key**.
- **HMAC-SHA-256** can authenticate a message between components holding a shared secret.

**Never use SHA-256 as an "encryption key" by hashing a weak password once.** AES keys must have sufficient entropy and be provisioned/derived via appropriate mechanisms. Do not treat SHA-256 as a substitute for authenticated encryption: when AES-GCM is used properly, the GCM tag is a critical part of encrypted data integrity checking; an extra public digest **does not replace the tag**.

### 11.1. Key fingerprints and key identifiers

Systems sometimes use **SHA-256 of a public key** or public key encoding to create a fingerprint for identifying and matching public keys. However, **a fingerprint does not authenticate identity by itself**: it must be compared against a trusted source.

For **secret keys**, do not arbitrarily publish SHA-256(key material). A digest of a low-entropy secret can aid secret guessing; placing key metadata in logs must also be reviewed against policy. A **KMS-issued Key ID** and a **SHA-256 fingerprint** are distinct concepts.

## 12. Key lifecycle management for HMAC-SHA-256

SHA-256 itself has no secret key to rotate. However, **HMAC-SHA-256 requires a symmetric key K**, and this key must go through the full lifecycle:

~~~mermaid
flowchart LR
    G["Generate secret K via CSPRNG"] --> P["Provision via secure channel"]
    P --> U["MAC / Verify per permissions"]
    U --> R["Rotation: K1 to K2"]
    R --> T["Switch signer and verifier"]
    T --> V["Revoke K1 per policy"]
    V --> X["Destroy after resolving dependencies"]
~~~

| Stage | Questions to answer |
|---|---|
| **Generation** | Does K have adequate entropy? Is the CSPRNG or KMS/HSM trusted? |
| **Distribution** | Who receives the shared secret, over what authenticated channel, and where are copies stored? |
| **Storage** | Does the key reside in source, logs, images, backups, or unprotected config files? |
| **Usage** | Who has GenerateMac/VerifyMac permissions? Does HMAC protect the right data and context? |
| **Rotation** | Are there key IDs/versions, and how do signer and verifier transition without downtime? |
| **Revocation** | If K1 is exposed, how are tokens/webhooks tied to K1 blocked, and are there verifier caches or exported secrets? |
| **Destruction** | When can K1 be deleted without breaking historical messages needing verification? |

HMAC keys are typically **shared secrets**. When two sides both know the key, either side can compute a valid HMAC; HMAC does not provide independent attribution equivalent to a digital signature system where only one side holds the private key.

### 12.1. Rotation challenges in distributed systems

Suppose a webhook uses HMAC-SHA-256 with **K1**. When transitioning to **K2**:

1. Generate K2, store in KMS/secret store, and define least-privilege access permissions.
2. Provide key IDs/versions or version-identification mechanisms to both sender and recipient.
3. The recipient prepares to **verify K2** before the sender switches to **sign/MAC with K2**.
4. The sender begins using K2; maintain a controlled verification window for K1 only when appropriate for risk.
5. If K1 is **compromised**, you may need to **reject K1 immediately**, revoke associated sessions/tokens, and accept disruption to some messages.
6. Test thoroughly across all instances and caches, audit the cutover date, and destroy K1 when permitted.

Do not equate **updating an alias** with **replacing key material**. If K1 and K2 still hold the same secret, rotation does not reduce the impact of an exposed secret.

## 13. Common mistakes with SHA-256

| Mistake | Risk | Remediation |
|---|---|---|
| Using SHA-256 to "encrypt" data expecting decryption later | Hashes have no decrypt operation | Use AES-GCM or a standardized encryption mechanism |
| Using SHA-256(payload) as a webhook signature | Attackers alter both payload and hash | Use HMAC-SHA-256 or digital signatures |
| Using SHA256(secret \|\| message) as a MAC | Susceptible to **length-extension** | Use standard HMAC APIs |
| Storing SHA256(password) | Very easy to test candidate passwords at large scale | Argon2id or appropriate password KDF with unique salt |
| Treating a public digest as sender identity | Anyone can compute SHA-256 | Verify authenticated digest source or signature/MAC |
| Hashing strings across systems with different encodings | Digests diverge even if content looks identical | Normalize bytes, charsets, JSON canonicalization |
| Confusing 256-bit output with mandatory HMAC key length | Provisioning low-entropy secrets despite "enough characters" | Generate random high-entropy keys and manage lifecycle |
| Arbitrarily reusing the same secret for AES and HMAC | Mixes purposes / lacks domain separation | Derive separate keys via standard KDF and context |
| Logging HMAC secrets for debugging | Leaks ability to forge messages | Audit key ID/version and status; mask sensitive data |
| Assuming HMAC stops replays on its own | Valid messages can be replayed | Authenticated nonce/timestamp/request ID and anti-replay state |
| Checking only hashes without verifying signatures/trust policy | Accepts forged manifests | Verify with trusted public key and check certificates/permissions |
| Rotating KMS keys while accepting old HMAC versions indefinitely | Continues accepting potentially forged messages | Cutover plan, TTL, revocation, and verifier testing |
| Hashing a file while allowing it to be modified between read and use | Check result is not bound to used content | Design flow to read, verify, and consume the same trusted artifact |

## 14. Practical scenario: API receiving payment requests

Suppose **Partner A** sends a fund transfer request to the **Payment API**. Both sides share an HMAC-SHA-256 key provisioned over a secure channel.

**Initial design:**

~~~text
POST /payments
Body: {"orderId":"X1","amount":100000}
Header: X-Body-Hash: SHA256(raw_body)
~~~

Problem: if an attacker modifies the amount and recomputes the X-Body-Hash header, the API still sees matching hashes. The hash only checks byte equality against an **unauthenticated** value.

**Improved design:**

~~~text
POST /payments
X-Key-Id: partner-A-v3
X-Timestamp: 2026-11-28T02:00:00Z
X-Request-Id: 7d6e... (unique ID)
X-Signature: HMAC-SHA256(secret_v3, canonical_request_bytes)

canonical_request_bytes contains:
  version + method + path + timestamp + requestId
  + partnerId + hash(raw_body) per deterministic byte rules
~~~

The recipient must:

1. **Authenticate the partner and look up the authorized key ID/version**; never let the client pick an arbitrary secret.
2. Reconstruct **canonical_request_bytes** under the exact same byte contract, omitting no critical fields.
3. **Verify HMAC** with the partner's key and reject immediately on mismatch; do not process payments before verification.
4. Validate **timestamp** within the allowed window and ensure **requestId** has not been processed before; maintain anti-replay state.
5. Verify partner permissions, monetary limits, order uniqueness, business logic, and anti-fraud conditions.
6. Audit **partnerId, key version, requestId, timestamp, and outcome** without logging secrets or unnecessary sensitive financial information.

Even when the HMAC is valid, **payment authorization must still be checked separately**. HMAC proves the sender can use the corresponding shared secret; it does not prove the transaction is always authorized.

## 15. Testing and auditing SHA-256 / HMAC-SHA-256

| Test case | Expected result |
|---|---|
| SHA-256 of UTF-8 string **abc** | Matches published test vector |
| Hashing identical data bytes repeatedly | Produces identical results |
| Changing one input byte | Digest almost certainly differs; do not use this to "prove" collision resistance |
| HMAC with valid message and key | Verification succeeds |
| Modifying body while keeping old tag | Verification fails |
| Using a different key version | Verification fails unless key material accidentally matches |
| Blocking service's GenerateMac permission | Cannot create MAC via KMS per policy |
| Revoking HMAC key K1 | Verifier rejects K1 per policy and transition timing |
| Replaying exact request with valid HMAC and already-used requestId | Rejected by **anti-replay mechanism** |
| Logically equivalent JSON input with different bytes | System handles properly per agreed canonicalization rules |
| Client sends unauthenticated file digest and swaps both file and digest | Not treated as trusted origin proof |
| Unauthorized account retrieving HMAC secret | Denied and event is audited |

**Auditing** should determine which HMAC key was used, who had permission to use it, versions during rotation, spikes in verification failures, and anomalous behavior. Do not log **secret keys, sensitive plaintext, passwords, bearer tokens**, or entire payloads merely for easier tracing.

In addition to positive tests, test **fail-closed** behavior: missing tag, wrong algorithm, wrong key ID, malformed data, payload mismatch, skewed timestamp, duplicate requestId, and KMS unavailability. In protocols requiring authentication, never skip verification just because the key management service encounters an error.

## 16. Self-check questions

**Question 1. Does the SHA-256 of a file help decrypt that file?**

**Answer:** No. SHA-256 is a one-way hash function; decryption requires an appropriate encryption scheme and decryption key.

**Question 2. Is a SHA-256 digest always 64 bytes long?**

**Answer:** No. The digest is **32 bytes (256 bits)**; the **hex** representation uses 64 characters.

**Question 3. Why is SHA-256 of a password insufficient for storing passwords?**

**Answer:** SHA-256 is too fast for guessable data. You need password hashing/KDF designed to resist bulk password guessing, such as Argon2id, with salts and appropriate parameters.

**Question 4. Can SHA-256 guarantee an attacker did not modify downloaded data?**

**Answer:** Only when the reference digest comes from a **trusted source** and is properly bound to the file/version. If an attacker can modify both the file and the reference hash, digest checking will not detect tampering.

**Question 5. How do SHA-256 and HMAC-SHA-256 differ?**

**Answer:** SHA-256 hashes without a key; HMAC-SHA-256 uses a **secret key** to generate and verify a tag for message authentication.

**Question 6. Why not use SHA256(key \|\| message) as an HMAC?**

**Answer:** This concatenation can suffer from **length-extension** and lacks the guarantees of a standard MAC. Use HMAC-SHA-256.

**Question 7. Does HMAC-SHA-256 create a publicly verifiable digital signature?**

**Answer:** No. HMAC uses a shared secret; any party knowing the secret can generate tags. Asymmetric digital signatures like ECDSA use a private key to sign and a public key to verify.

**Question 8. When using Java's SHA256withECDSA, do you need to hash the message beforehand?**

**Answer:** Usually **no**: the algorithm name indicates the provider hashes with SHA-256 inside the Sign operation. If using an API accepting a digest, follow its exact contract to avoid double hashing.

**Question 9. Why is a valid HMAC still insufficient to process a financial transaction?**

**Answer:** HMAC does not check spending authorization, limits, order state, or replays on its own. Independent business controls and identity/scope validation are needed.

**Question 10. When replacing an HMAC key, which components must be updated?**

**Answer:** Secret provisioning and storage, signer, verifier, key ID/version, caches, permission policies, auditing, old-key acceptance window, and revocation plan.

**Question 11. Are HKDF-SHA-256 and SHA-256(password) equivalent?**

**Answer:** No. HKDF derives key material from suitable secrets; SHA-256(password) is a fast hash operation and does not satisfy secure password storage requirements.

**Question 12. Should SHA-256 of a public key be used as a key ID?**

**Answer:** A SHA-256 fingerprint can identify a public key by design, though a fingerprint does not authenticate identity on its own. With KMS, distinguish fingerprints from managed and authenticated **key IDs/versions**.

## 17. Key takeaways and application checklist

Before deploying SHA-256 in a security system, clarify:

- **Purpose:** do you need a digest to verify bytes, a MAC to authenticate messages, a digital signature to verify with a public key, or a KDF to derive keys?
- **Trust source:** where do the reference digest, public key, or shared secret come from, and are they authenticated?
- **Input:** do all parties agree on exact byte sequences, encoding, canonicalization, field ordering, and context?
- **Keys (if any):** how are HMAC keys/private signing keys generated, provisioned, stored, access-restricted, rotated, revoked, and destroyed?
- **Algorithms and APIs:** does the application correctly select SHA-256, HmacSHA256, SHA256withECDSA, or the corresponding KDF mode? Is there any risk of double hashing or misformatting?
- **Replay protection and business authorization:** do tokens, webhooks, and transactions verify timestamps, request IDs, permissions, and states?
- **Monitoring:** do audit logs capture key IDs/versions, identities, outcomes, and errors without leaking secrets or sensitive data?

**SHA-256 is a foundational tool for producing 256-bit digests; system security depends on using it in its proper role.** To authenticate messages use **HMAC-SHA-256** with managed keys, to digitally sign use **signature algorithms** with protected private keys, and to encrypt data use **AEAD such as AES-GCM**. Distinguishing these roles enables consistent design of the key lifecycle, **KMS/HSM, envelope encryption, access control, and auditing**.
