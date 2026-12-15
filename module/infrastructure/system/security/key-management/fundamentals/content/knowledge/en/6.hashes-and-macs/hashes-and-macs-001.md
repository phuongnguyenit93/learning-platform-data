# Cryptographic hash

In the **Hashes and MACs** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, a **cryptographic hash function** is an algorithm that transforms a message of arbitrary length within its allowed input domain into a **digest** of specified length. For example, SHA-256 returns 256 bits (32 bytes) for both a one-byte message and a multi-gigabyte file. This value supports change detection, content identification, HMAC construction, digital signatures, and key derivation mechanisms.

A cryptographic hash function **is not an encryption algorithm** and **has no secret key** of its own. This property creates a critical boundary: merely recomputing the SHA-256 of a file checks whether the file matches a digest, but **does not prove that the digest or the file came from a trusted source** if an attacker can replace both. To authenticate origin, the system needs a **keyed MAC/HMAC**, a **digital signature**, or an independent trust mechanism.

This lesson covers principles, security properties, common algorithms, attacks and design mistakes, Java examples, and how hashing connects to the symmetric/asymmetric key lifecycle, KMS/HSM, envelope encryption, access control, and auditing.

## 1. Learning objectives

After this lesson, you will be able to:

- Describe digests, determinism, output length, **preimage**, **second-preimage**, and **collision** resistance; explain the meaning of the birthday bound.
- Distinguish **unkeyed hashes** from **HMAC**, digital signatures, AES encryption, and password hashing functions.
- Understand when to use SHA-256/SHA-384/SHA-512, SHA-3, or other algorithms; why MD5 and SHA-1 are unsuitable for many modern purposes requiring collision resistance.
- Identify risks of **length-extension**, hashing the wrong data representation, trusting unauthenticated digests, storing passwords with raw SHA-256, and mistakenly hashing secrets.
- Use `MessageDigest` in Java, stream files, represent digests consistently, and verify against expected values from a trusted source.
- Identify the role of hash functions in digital signatures, HMAC/KDF, KMS/HSM, and key management policies.

## 2. How does a hash work?

Let `H` be a hash function, `M` be the input byte sequence, and `d` be the digest:

```text
                     Hash function
Input M (n bytes) -------------------->  digest d (fixed length)
            H(M) = d

Example:
Input  : UTF-8 bytes of "abc"
H      : SHA-256
Output : ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
          (64 hex characters = 32 bytes = 256 bits)
```

A hash function has the following characteristics:

1. **Determinism:** the same algorithm and the same input **byte sequence** always produce the same digest. Different encodings, line endings, or field orders can produce different digests.
2. **Specified output length:** SHA-256 always returns 256 bits; **extendable-output functions (XOF)** such as SHAKE have an output length selected by parameter.
3. **Computational efficiency:** large files can be hashed by streaming without holding the entire file in RAM.
4. **Hard to invert under the cryptographic model:** digests are not designed to recover the original input. This **does not mean** a digest protects low-entropy inputs.
5. **Avalanche effect:** a small change in the input usually causes many bits of the digest to change; however, this effect is **not sufficient proof** of collision resistance.

Even with the same algorithm, the resulting digest also depends on **byte formatting**. For example, Unicode strings can have visually equivalent representations yet produce different UTF-8 bytes if not normalized. When two parties need the same digest, there must be a clear contract on UTF-8, Unicode normalization, field ordering, element delimiters, and serializer structure.

### 2.1. Digest, hash, checksum, fingerprint, and key ID

| Concept | Meaning | Common confusion to avoid |
| --- | --- | --- |
| **Hash function** | Algorithm mapping an input to a digest; e.g., SHA-256. | Not a secret or a key. |
| **Digest / hash value** | Specific output of a hash function on data. | A public digest does not prove data origin by itself. |
| **Checksum / CRC** | Transmission/storage error-checking mechanism, typically optimized to detect accidental errors. | CRC32 lacks intentional collision-resistance guarantees like a cryptographic hash. |
| **Fingerprint / thumbprint** | Value typically computed from a public key, certificate, or artifact to compare content identity. | To authenticate, it must be compared against a fingerprint obtained from a trusted channel. |
| **Key ID / `kid`** | Label/reference selecting a key in KMS, JWKS, or a system. | Not necessarily computed via a hash; knowing an ID does not grant permission to use the key. |
| **HMAC tag** | MAC generated from a **hash combined with a secret key** following the standard HMAC construction. | Different from an unkeyed SHA-256 digest; the key must be kept secret. |

## 3. Three core security properties

Properties must be evaluated based on the algorithm, output bit length, threat model, and input source. Do not use the term "irreversible" in an absolute sense: a function with finite output always has multiple inputs that can map to the same digest.

### 3.1. Preimage resistance

Given a digest `h`, it is computationally infeasible for an attacker to find **any** `M` such that `H(M) = h`. For an ideal hash function producing an `n`-bit digest, typical brute-force work to find a preimage is around `2^n` trials.

However, if `M` is chosen from a small list, such as the password `123456`, an attacker can compute the digests of candidates and compare them. **SHA-256's preimage resistance does not turn a weak password into safe secret data just by hashing it once.**

### 3.2. Second-preimage resistance

Given a specific message `M_1`, it is hard to find `M_2 != M_1` such that:

```text
H(M_2) = H(M_1)
```

This property matters when a record's digest has been locked in: an attacker cannot easily substitute different content while still matching the old hash, within the algorithm's limits. For an ideal `n`-bit hash, general complexity is typically around `2^n`; special structures and message ranges can create exceptions to simple estimates.

### 3.3. Collision resistance

It is hard to find **any two distinct messages** `M_1` and `M_2` satisfying:

```text
M_1 != M_2
H(M_1) = H(M_2)
```

Because there are more possible inputs than outputs, collisions **inevitably exist by the pigeonhole principle**; the requirement of a cryptographic hash is that an attacker cannot easily find a pair. Due to the **birthday paradox**, an ideal `n`-bit hash provides collision resistance of roughly `2^(n/2)` work, not `2^n`.

| Example | Digest length | Ideal collision-resistance work estimate | Notes |
| --- | --- | --- | --- |
| 64-bit digest | 64 bits | Around `2^32` trials | Too small for many scenarios against an active attacker. |
| SHA-256 | 256 bits | Around `2^128` trials | Commonly used when ~128-bit classical collision resistance is needed. |
| SHA-384 | 384 bits | Around `2^192` trials | Longer digest, higher storage/transmission cost. |
| SHA-512 | 512 bits | Around `2^256` trials | Does not mean every system using SHA-512 achieves 256-bit overall security. |

These values are only **brute-force estimates for an ideal hash model**, not descriptions of a successful attack or whole-system strength. Outdated algorithms can be attacked faster than the birthday bound.

### 3.4. Why "changing even one character" matters

An artifact digest can detect transmission errors or modified data, but its effectiveness depends on the digest being **independently authenticated**. If an attacker replaces both `app.jar` and `app.jar.sha256` on the same compromised server, re-hashing only proves that the two files **match each other**, not that this is a release approved by the developer.

## 4. Common hash algorithm families

| Algorithm | Digest | Suitable scenarios | Notes |
| --- | --- | --- | --- |
| **SHA-256 (SHA-2)** | 256 bits | Artifact integrity, component of HMAC/HKDF/signatures per protocol, content addressing. | Widely supported and a common choice for many new systems. |
| **SHA-384, SHA-512 (SHA-2)** | 384, 512 bits | Certain signature profiles, certificates, higher security policies, 64-bit environments. | Not automatically better in every aspect; follow protocol and length targets. |
| **SHA3-256, SHA3-512** | 256, 512 bits | Alternative family to SHA-2, sponge-based design. | Output does not match SHA-2 even at the same bit length. |
| **SHAKE128, SHAKE256** | Selectable length | XOF, certain cryptographic protocols or derivations per specific standards. | Must specify output length, domain separation, API, and encoding. |
| **BLAKE2 / BLAKE3** | Variant and parameter dependent | High-performance hashing, content addressing, and protocol-supported applications. | Availability across Java libraries/providers varies; not included by default in JCA. |
| **SHA-1** | 160 bits | Only remains in some legacy compatibility systems. | Practical collision attacks exist; do not choose for new designs requiring collision resistance. |
| **MD5** | 128 bits | May appear in legacy identifiers/checksums without security goals. | Unsuitable for signatures or integrity against intentional tampering due to practical collisions. |

**Algorithm selection** is a decision based on protocol, risk level, library support, and security policy; avoid implementing primitives yourself. For example, `SHA256withECDSA` uses SHA-256 as defined by the provider's ECDSA signature specification; `Ed25519` has its own internal hashing procedure and should not arbitrarily have SHA-256 prepended at the application layer.

**Do not equate password hashing with SHA-256.** Argon2id, scrypt, bcrypt, or PBKDF2 are **password hashing / key stretching** algorithms with cost parameters and different goals from general data hashing; see Section 8.

## 5. What can a hash protect against and what can it not?

```mermaid
flowchart TD
    A["Data M"] --> HASH["SHA-256(M)"]
    HASH --> D["Digest d"]
    B["Recipient has M' and d"] --> REHASH["Compute SHA-256(M')"]
    D --> CMP{"Digest matches?"}
    REHASH --> CMP
    CMP -->|"No"| BAD["Data does not match expectation"]
    CMP -->|"Yes"| MATCH["Data matches received digest"]
    MATCH --> TRUST{"Is digest from trusted source?"}
    TRUST -->|"No"| NOAUTH["Origin not authenticated"]
    TRUST -->|"Yes"| VERIFIED["Basis to verify integrity against trust anchor"]
```

| Scenario | Is SHA-256 alone enough? | Explanation |
| --- | --- | --- |
| Checking if a file changed compared to a **trusted digest** | **Yes** for hash-level integrity comparison. | Must ensure the expected digest has not been swapped. |
| Authenticating a webhook sent by a partner | **No.** | Requires HMAC with a shared secret or asymmetric signature, plus replay protection. |
| Verifying an artifact published by a release team | **No, if the hash is fetched from the same location as the artifact.** | Requires a signature over the manifest/hash and the right trust store/key. |
| Keeping record contents confidential | **No.** | Use encryption such as AES-GCM with a securely managed DEK. |
| Proving a user knows a password | **No, if storing SHA-256(password) directly.** | Requires salted password hashing with appropriate cost, combined with an authentication flow. |
| Cache lookup by content for low-sensitivity data | **Possibly.** | Hashes help identify content, though collision risks, access control, and metadata leakage must still be assessed. |
| Proving audit logs were not deleted/reordered | **No, if each line only has an independent hash.** | Requires a hash chain/Merkle tree structure, trust anchor, signature/MAC, tamper-resistant storage, and permission governance. |

**Risk example:** an application stores `SHA256(customerEmail)` and publishes it as an anonymized identifier. Email addresses have a structured search space; an attacker can test an email list and compare digests. The digest can still be identity-linkable data. When identity protection is needed, evaluate the use case, minimize storage, and use tokenization or HMAC with a protected key where appropriate; even HMAC does not automatically solve all re-identification or data-linkage risks.

## 6. The length-extension problem and why HMAC differs from raw hash

Some **Merkle–Damgård** hash functions, such as SHA-256 and SHA-512, have a structural property allowing an attacker who knows `H(M)` and the length of `M` to compute the digest corresponding to `M || padding || extra` **without knowing the full M**. This is the basis of the **length-extension attack** in improperly constructed MAC protocols.

**Insecure** design example:

```text
tag = SHA256(secretKey || message)
```

If the server uses `tag` as a MAC without controlling format/length, an attacker can extend the message using the hash function's structure in certain cases. Do not design a MAC by concatenating a secret and a message and hashing; other concatenation variants also have pitfalls regarding structure, length, and data normalization.

**HMAC** is a MAC construction designed to use a hash function together with a **secret key**:

```text
HMAC(K, M) = H((K' XOR opad) || H((K' XOR ipad) || M))
```

Where `K'` is the key processed to the hash function's block size, and `ipad` and `opad` are standard constants. The formula illustrates the **two-pass domain-separated hash** structure, but use `javax.crypto.Mac` / standard HMAC APIs; do not implement the formula yourself in applications.

| Characteristic | Raw SHA-256 | HMAC-SHA256 |
| --- | --- | --- |
| Secret input required | No. | Yes: secret key `K`. |
| Can an observer forge a value for a new message? | Yes. | Cannot produce a valid tag without knowing or having permission to use the key. |
| Used to detect data tampering | Yes, if digest is a trusted anchor. | Yes, while also authenticating a key-holding party. |
| Can it uniquely identify which of two shared-secret holders created the tag? | Not applicable. | No; any party holding the secret can create the MAC. |
| Requires key lifecycle, rotation, revocation, IAM? | No key for raw hash. | **Yes**, because security depends on the secret. |

**Do not infer that every application using HMAC-SHA1 is broken solely because SHA-1 has collision attacks**: HMAC's security goals and construction differ from raw hashing. Nevertheless, new designs typically choose HMAC-SHA256 or algorithms compliant with current protocols and policies.

### 6.1. One-time hashing does not equal a digital signature

With **ECDSA/RSA-PSS**, the hash function is typically a component of the signing algorithm; signing uses a **private signing key**, and the recipient verifies with a **trusted public key**. Computing `SHA256(message)` cannot replace a signature, and **signature verification** is not merely comparing two digests.

With **Ed25519**, the library performs the hashing procedure as specified by the algorithm; do not arbitrarily add a `SHA256` step to the content before signing unless the protocol explicitly requires the corresponding prehash variant.

When KMS/HSM APIs support signing, read the input type carefully: some APIs accept a **message** and hash it internally, while others accept an already hashed **digest**. Passing the wrong type can cause the verifier to sign/check a different object or inadvertently double-hash.

## 7. Hashes in digital signature, artifact, and audit architectures

### 7.1. Signing a manifest instead of only publishing a checksum

A Java release pipeline can compute the SHA-256 of `app.jar` and place the digest in a manifest, then **sign the manifest** using a signing key in KMS/HSM:

```mermaid
sequenceDiagram
    participant Build as Build pipeline
    participant KMS as KMS/HSM
    participant Repo as Artifact storage
    participant Deploy as Deployment verifier
    Build->>Build: SHA-256(app.jar) -> digest
    Build->>Build: Manifest = name, version, digest, policy context
    Build->>KMS: Sign(manifest or digest per API)
    KMS->>KMS: IAM + private signing key control
    KMS-->>Build: Signature + key ID
    Build->>Repo: app.jar + manifest + signature
    Deploy->>Repo: Fetch artifact and metadata
    Repo-->>Deploy: app.jar + manifest + signature
    Deploy->>Deploy: Verify manifest signature with trusted public key
    Deploy->>Deploy: Compute SHA-256(app.jar), compare signed digest
    Deploy->>Deploy: Check version, publisher, anti-rollback policy
```

This combination creates a chain of trust: **the signature authenticates the manifest**, and **the hash binds the manifest to the artifact bytes**. If only `app.jar` and `app.jar.sha256` exist in an untrusted repository, an attacker can swap both. If the manifest is signed but the build pipeline is compromised and can sign malicious code, the signature can still be valid; build process controls, `Sign` permissions, approvals, and auditing remain crucial.

### 7.2. Hash chains and Merkle trees for logs

A **hash chain** can link records sequentially:

```text
h0 = trustedAnchor
h1 = H(encode(h0, record1))
h2 = H(encode(h1, record2))
h3 = H(encode(h2, record3))
...
```

When a middle record is modified, subsequent hashes no longer match the original chain. However, if an attacker has full access to edit the log and **recompute the entire chain**, they can produce a valid new chain. Therefore, the final hash must be anchored to an **independent trusted location**, checkpoints must be signed/MACed, or append-only storage and corresponding protections must be used. The structure must also address tail truncation, insertion, and record reordering.

A **Merkle tree** aggregates element hashes into a single root, allowing proof that an element belongs to a committed set via a hash path. The root only has evidentiary value when received over a trusted channel; it does not provide origin authentication on its own.

In both cases, encoding normalization, **leaf/node** domain separation, length handling, and missing-data handling are real design requirements. Do not build a tamper-evident log system simply by concatenating strings into SHA-256 if there is an active threat model.

## 8. Hashes in password hashing and key derivation

### 8.1. Why not store `SHA256(password)`?

Passwords typically have low entropy, and users tend to pick common dictionary words. SHA-256 is optimized to compute **fast**, enabling an attacker to test many passwords per second once they obtain a digest dump.

A more appropriate password storage flow:

1. For each user, generate a **unique random salt** using a CSPRNG per algorithm requirements.
2. Use a **dedicated password hashing algorithm** such as Argon2id (when supported and properly configured), scrypt, bcrypt, or PBKDF2 according to policy and infrastructure capacity.
3. Choose cost parameters (memory/time/iterations/parallelism) strong enough to resist guessing within operational latency budgets and DoS protections.
4. Store **algorithm ID, version, cost parameters, salt, and password hash**; the salt does not need to be kept secret. A **pepper**—a separate secret managed via KMS/HSM—may be used when required.
5. At login, recompute using the stored metadata and compare safely; support gradual parameter/algorithm upgrades over the password lifecycle.

**Salts** prevent precomputed digest tables and avoid identical digests for users sharing the same password; salts **do not replace** high-cost password hashing algorithms. A **pepper** is a real secret with a lifecycle: access control, rotation, recovery, and exposure/destruction impact must all be managed.

### 8.2. HKDF: deriving keys from input key material

**HKDF** typically uses an internal HMAC to derive subkeys from **input key material (IKM)** with suitable entropy. Inputs usually include a salt and `info` containing labels/purpose scope; output key material is used for different algorithms.

```text
Shared secret from ECDH or high-entropy root DEK
       |
       v
HKDF-Extract(salt, IKM) -> PRK
       |
       v
HKDF-Expand(PRK, info="payment/v1/aes-gcm", length) -> K_enc
       |
       + HKDF-Expand(PRK, info="payment/v1/mac", length) -> K_mac
```

Serialization of salt, `info`, purpose, and version must be clearly specified. **Do not use the same subkey for AES and HMAC** just because both need a secret. Nor should HKDF be treated as a way to "turn a weak password into a strong key" equivalent to Argon2id/PBKDF2: HKDF is not designed to slow down password-guessing attacks.

### 8.3. Hashes do not replace encryption

A customer's identifier, address, and payment profile need confidentiality. SHA-256 hashing can verify **a byte version of a document**, but it does not allow decrypting the data for later use. To maintain both confidentiality and integrity checking, **AES-GCM** with a managed DEK wrapped by a KEK via **envelope encryption** can be used. This is fundamentally different from feeding plaintext into SHA-256.

Some systems store a **hash of the ciphertext** to compare copies or verify transmission. This does not replace AEAD tags, access control, or rollback detection—especially if both the hash and ciphertext reside in an area an attacker can modify.

## 9. Java 17 example: SHA-256 on strings and files

**Java Cryptography Architecture (JCA)** provides `MessageDigest` for provider-supported hash algorithms. This example uses Java 17, UTF-8, and `HexFormat`, demonstrating standard SHA-256 test vector verification and streaming file digest computation:

```java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class Sha256Demo {
    private static final String SHA256_ABC =
            "ba7816bf8f01cfea414140de5dae2223b00361a396177"
          + "a9cb410ff61f20015ad";

    static byte[] sha256(byte[] input) throws NoSuchAlgorithmException {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        return md.digest(input);
    }

    static byte[] sha256File(Path path) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream input = Files.newInputStream(path)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                md.update(buffer, 0, count);
            }
        }
        return md.digest();
    }

    public static void main(String[] args) throws Exception {
        byte[] input = "abc".getBytes(StandardCharsets.UTF_8);
        byte[] digest = sha256(input);
        System.out.println("SHA-256(abc): " + HexFormat.of().formatHex(digest));

        // Known expected value, NOT fetched from the same untrusted
        // source as the data being verified.
        byte[] expected = HexFormat.of().parseHex(SHA256_ABC);
        if (!MessageDigest.isEqual(expected, digest)) {
            throw new SecurityException("SHA-256 mismatch");
        }

        byte[] changed = sha256("abd".getBytes(StandardCharsets.UTF_8));
        System.out.println("Different message: " +
                !MessageDigest.isEqual(digest, changed));

        if (args.length == 1) {
            byte[] fileDigest = sha256File(Path.of(args[0]));
            System.out.println("File SHA-256: " +
                    HexFormat.of().formatHex(fileDigest));
        }
    }
}
```

When run with no arguments, the digest of `abc` must match the SHA-256 vector at the top and `Different message` prints `true`. When passed a file path, `sha256File` reads in 64 KiB chunks and updates the same `MessageDigest`, without loading the entire file into RAM.

**Limitations of the example:**

- `SHA256_ABC` is a fixed test vector, not a simulation of a trusted digest distribution channel in production.
- Digest comparison **does not authenticate origin** if an attacker can replace both the file and the expected digest.
- `MessageDigest` is a stateful object; avoid sharing the same instance across multiple threads. Create a separate instance or manage its lifecycle properly.
- `MessageDigest.isEqual` is more suitable than stopping at the first differing byte in contexts where minimizing timing leakage matters, but comparing digests **does not turn raw SHA-256 into HMAC**.
- Do not pass digests arbitrarily into file paths or SQL; validate file sizes, data sources, access permissions, and business requirements in real deployments.
- For **ECDSA signatures**, do not pre-hash and pass the digest into `SHA256withECDSA` because the provider typically hashes the message internally. With **KMS Sign**, verify whether the API takes a message or a digest to avoid erroneous hashing.

## 10. How do hashes, KMS/HSM, and the key lifecycle relate?

**SHA-256 itself has no secret key**, so there is no "SHA-256 key rotation" operation. However, hashes frequently appear inside **keyed** constructs that **require lifecycle management**:

| Application | Where does the secret key reside? | Role of hash | Key management tasks required |
| --- | --- | --- | --- |
| **HMAC-SHA256** for webhooks | Secret key of sender and verifier, or in KMS. | Component producing the MAC/tag. | Generate secrets securely, distribute, restrict access, rotate, verify old tags during transition, revoke on compromise. |
| **RSA-PSS / ECDSA** manifest signing | Private signing key in keystore/KMS/HSM as appropriate. | Hashes message per signature algorithm contract. | Protect private key, separate sign/delete permissions, distribute trusted public key/cert, rotate and handle old keys. |
| **ECDH + HKDF** for session keys | ECDH private key/IKM and intermediate secret. | HKDF is typically built on HMAC. | Authenticate peer, limit ephemeral private key lifetime, use proper salt/info, never log shared secrets. |
| **AES-GCM + envelope encryption** | DEK encrypts data; KEK wraps DEK via KMS/HSM. | Hash may support out-of-band integrity, artifact ID, or derivation algorithms. | Manage DEK/KEK, nonce/tag, unwrap permissions, rewrap/re-encrypt, backup, and destruction. |
| **Password hashing** | User-known password, pepper if used. | Password hashing constructs use cryptographic primitives by design. | Salt/cost/algorithm version, manage pepper, never store plaintext passwords. |
| **Hash chain audit** | May involve a signing key/MAC key to anchor checkpoints. | Links/aggregates records. | Control log write/read permissions, anchor trust root, rotate signing/MAC keys, and retain audit evidence. |

### 10.1. Managing HMAC keys across the lifecycle

Example of a partner signing webhooks with **HMAC-SHA256**:

```text
Day 1:
  keyId = webhook-v1
  Sender creates HMAC using secret v1
  Receiver verifies using secret v1

During rotation:
  Sender switches to creating new HMACs using secret v2, sends keyId=v2
  Receiver temporarily accepts v1 and v2 per defined window/policy
  Each secret is issued only to the required party and scope

After transition:
  Receiver stops accepting v1
  Secret v1 is disabled/destroyed per policy and backup inventory
```

You must verify the **exact bytes** signed, `keyId` from a trusted key registry, HMAC format, and include a **timestamp/nonce or idempotency key** for replay protection. A valid HMAC on an old message does not stop an attacker from replaying that message. In multi-tenant/multi-partner setups, do not look up keys solely by a client-asserted `keyId` without binding partner, environment, and permissions.

For KMS/HSM, providers may support **GenerateMac/VerifyMac** with non-exportable keys, or require applications to store secrets in a secrets manager. Capabilities vary by product; do not assume every KMS supports HMAC or accepts large payloads in MAC APIs.

### 10.2. Auditing hash operations vs. keyed operations

An internal SHA-256 computation on data **requires no permission to use a cryptographic key**. Conversely, APIs like `Sign`, `GenerateMac`, `Decrypt`, and `DeriveKey` can expose values or forge cryptographic evidence if abused, so they require **least-privilege IAM**, quotas/rate limits, and audit logging.

Useful logs can include `actor`, `operation`, `keyId`, `keyVersion`, `algorithm`, `requestId`, `outcome`, and timestamp. Never log secrets, private keys, sensitive plaintext, secret salts/peppers, or raw tokens unnecessarily. Even a hash of a secret is **not inherently safe to publish** if the secret has low entropy or can be looked up.

## 11. Common design mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Using `MD5` or `SHA-1` as hashes to protect artifacts against intentional tampering. | Known collision attacks can break assumptions. | Use SHA-256 or a modern algorithm compliant with standards and policies. |
| Checking file SHA-256 against a digest downloaded from the **same untrusted repository**. | An attacker can replace both the file and the digest. | Verify a manifest signature or obtain the digest from an independent trusted channel. |
| Treating hashes as encryption or anonymization for low-entropy data. | Vulnerable to dictionary guessing/reversal and identity linkage. | Encryption/tokenization or risk-analyzed identity protection; never use raw hashes for secrets. |
| Storing `SHA256(password)` without salt or cost. | High-speed offline attacks, rainbow tables/dictionaries. | Argon2id/scrypt/bcrypt/PBKDF2 per policy, unique salt, and appropriate cost. |
| Building a custom MAC via `SHA256(secret || message)`. | Susceptible to length-extension and structural flaws. | Use standard HMAC or an evaluated MAC with separate key management. |
| Assuming a matching digest means a valid sender. | No origin authentication; message and digest can both be swapped. | HMAC or digital signature, bound to key/issuer and context. |
| Failing to canonicalize bytes when signing or hashing JSON. | Both sides get different digests despite identical logical content, or face ambiguity. | Define canonical encoding, version, and sign the exact protocol byte sequence. |
| Truncating digests too short to save storage. | Reduces collision resistance per the birthday bound. | Choose length based on threat model, algorithm, and protocol requirements. |
| Pre-hashing with SHA-256 before `SHA256withECDSA` or misusing KMS message/digest APIs. | Signs wrong data or double-hashes, causing interoperability failures. | Follow API contracts and specified signature data formats. |
| Storing only `H(logLine)` and claiming logs cannot be forged. | Anyone with log-editing rights can recompute hashes. | Hash chain + signed/MACed anchors or tamper-evident log store, access controls, and auditing. |
| Rotating an HMAC secret while keeping only the new secret despite valid in-flight requests. | Rejects legitimate transactions or loses historical verification capability. | Design transition windows, key IDs, lifetimes, idempotency, and destruction policies. |
| Reusing one secret across HMAC, AES, and other services. | Exposure in one domain widens blast radius; lacks purpose separation. | Generate independent keys or derive via KDF with explicit domain separation. |

## 12. Design checklist for cryptographic hashes

1. **Purpose:** Is the hash used for integrity checking, fingerprinting, supporting signatures, HMAC, KDF, or password hashing? Was the right primitive chosen for each purpose?
2. **Algorithm:** SHA-256/SHA-384/SHA-3 or a standard-compliant compatible algorithm; are MD5/SHA-1 avoided where collision resistance is needed?
3. **Trusted anchor:** Where does the expected digest come from? Is it signed, MACed, or protected via a separate channel?
4. **Exact bytes:** Are encoding, normalization, field ordering, delimiters, versioning, and metadata structure defined consistently?
5. **Attacker model:** Can an attacker modify both data and digest, craft colliding inputs, replay old messages, or swap public keys?
6. **Authentication:** If origin authentication is required, are HMAC/digital signatures used instead of raw SHA-256? Are key ID, issuer, algorithm, and permissions verified?
7. **Passwords:** Is salted/costed password hashing with a parameter upgrade plan used instead of direct SHA-256?
8. **Key protection:** Are HMAC keys, private signing keys, and KDF IKMs managed with appropriate IAM, secrets manager, or KMS/HSM, with rotation and destruction schedules?
9. **Implementation:** Is large data streamed, resource usage bounded, digest/tag comparison done safely, and are secrets/plaintext kept out of logs?
10. **Operations:** Are keyed operations audited, checkpoint trust anchors established, rotation/incident response planned, and historical data verification tested?

## 13. Self-check questions

1. Why is the SHA-256 of a large file still 32 bytes? Does that mean two different files can never share the same digest?
2. How do preimage, second-preimage, and collision resistance differ in an attacker's goal? How does the birthday bound affect a 256-bit digest?
3. Why are the SHA-256 of `app.jar` and an `app.jar.sha256` file on the same server insufficient to prove a release is trustworthy?
4. Why should `SHA256(secret || message)` not replace HMAC-SHA256?
5. Why is hashing passwords directly with SHA-256 still dangerous even though SHA-256 has strong preimage resistance?
6. A system uses ECDSA, HKDF, and AES-GCM in three different places. How does hashing participate, and where do the secrets/keys actually need management?
7. When rotating a webhook's HMAC secret, what must you account for to block replayed messages while allowing valid requests during the transition window?
8. If an administrator has full permission to edit logs, is a SHA-256 chain of log lines enough to prevent tampering? What additional measures are needed to increase trust?

**Remember:** A cryptographic hash creates a **cryptographic fingerprint for a byte sequence** with properties making inversion and collision-finding hard within algorithm bounds, but **it does not by itself create secrecy, origin authentication, or access control**. When properly combined with HMAC, digital signatures, KDFs, and authenticated encryption, hashing becomes a foundational component of a secure key management system—where secret keys must be protected, access-controlled, audited, rotated, and destroyed according to their proper lifecycle.
