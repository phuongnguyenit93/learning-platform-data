# Hash integrity check: verifying integrity with hash functions

## 1. What problem does a hash integrity check solve?

A Java application distribution system provides the file **billing-service.jar** and publishes the file's SHA-256 value. After downloading, the operations team computes the SHA-256 of the received data and compares it against the published value. If the two values differ, the file differs from the one used to generate the reference value. This is a **hash integrity check**: checking whether a byte sequence matches a previously hashed byte sequence.

However, suppose an attacker can replace **both the JAR file and the SHA-256 value placed next to the file**. The downloader computes the new hash and still sees two matching values. The hash function worked properly, but the system **failed to authenticate the source of the reference hash value**. An unkeyed hash does not by itself prove who created the file or who published the reference value.

This is a pivotal point in key and data protection design:

> **A hash can determine whether content has changed relative to a reference digest; the trustworthiness of that conclusion depends on whether the reference digest is protected and authenticated.**

When there is a need to detect **intentional tampering by an attacker**, systems typically use **HMAC/MAC** with a secret key, a **digital signature** with a private key, or an authenticated **AEAD** mechanism, depending on sharing requirements and the threat model.

### Learning objectives

After this lesson, the learner will be able to:

1. Explain digests, SHA-256, and how to compute and compare hashes of data bytes.
2. Distinguish accidental transmission errors from tampering by an attacker capable of altering content.
3. Distinguish **plain hashes**, **HMAC**, **digital signatures**, and **AEAD authentication tags**.
4. Design a workflow to obtain a reference digest from a trusted source, authenticate a manifest, and verify an artifact.
5. Implement streaming file hash/HMAC verification in Java 17 without loading the entire file into memory.
6. Analyze the MAC key lifecycle, digital signatures, KMS/HSM, rotation, revocation, and audit logs.
7. Identify common mistakes: self-published hashes alongside untrusted files, MD5/SHA-1, wrong bytes, skipping signature verification, leaked secret keys, and replays.

## 2. Cryptographic hash functions and digests

A **cryptographic hash function** accepts data of arbitrary length and produces a fixed-length output value, called a **digest** or hash value.

~~~text
message bytes  ── SHA-256 ──► 256-bit digest (32 bytes)

Illustrative example:
  Data A  ── SHA-256 ──► H(A)
  Data A' ── SHA-256 ──► H(A')

If A and A' differ, H(A) and H(A') almost certainly differ.
~~~

A SHA-256 digest is usually represented as **64 hex characters**; that is merely how 32 bytes are displayed. The exact same byte content always produces the same digest if the algorithm and input rules do not change.

### 2.1. Important properties

| Property | Practical meaning |
| --- | --- |
| **Deterministic** | Same input bytes and same algorithm yield the same digest |
| **Preimage resistance** | Hard to find a message matching a given digest |
| **Second-preimage resistance** | Given message A, hard to find A' distinct from A with the same digest |
| **Collision resistance** | Hard to find any two distinct messages sharing the same digest |
| **Avalanche effect** | A small input change typically causes a large change in the digest; this is an observed characteristic, not a substitute for security proof |
| **Fixed-length output** | SHA-256 outputs a 256-bit digest regardless of file size |

Because the digest has fixed length while the input set is infinite, **collisions mathematically must exist**. What matters is whether it is **feasible to find a collision**.

With SHA-256 and assuming the function behaves as cryptographically expected, finding a collision via generic methods typically takes around **2^128** work, not 2^256; this is a consequence of the birthday effect. SHA-256's preimage security level is expected to be around 2^256 work under an appropriate generic model. One should not infer from digest length alone that every property shares the same security level.

### 2.2. Algorithms to use and avoid

| Algorithm | Digest | Usage guidance |
| --- | --- | --- |
| **SHA-256** | 256 bits | Common choice for integrity checks, manifests, and artifact hashing |
| **SHA-384 / SHA-512** | 384 / 512 bits | SHA-2 family; choose per standard, protocol, platform, and requirements |
| **SHA3-256 / SHA3-512** | 256 / 512 bits | SHA-3 family, different structure from SHA-2; use when protocols/policies support it |
| **BLAKE2/BLAKE3** | Configuration dependent | High-performance hashing applications; use only when ecosystem/format standards are agreed |
| **SHA-1** | 160 bits | **Do not choose for new adversarial integrity checks** due to practical collision attacks |
| **MD5** | 128 bits | **Do not use for cryptographic integrity goals** as collisions are broken; may only appear in legacy non-adversarial checksums |
| **CRC32/Adler-32** | 32 bits | Checksum for detecting accidental errors; **not a cryptographic hash** |

This does not mean SHA-256 is always mandatory in every protocol. What matters is **choosing a standardized, policy-approved algorithm**, while explicitly specifying the algorithm in metadata/manifests so verifiers cannot be forced into weak algorithms.

### 2.3. A digest carries no authorship information

If a party computes:

~~~text
digest = SHA256(fileBytes)
~~~

then anyone with `fileBytes` can compute the exact same digest. Therefore:

- A hash **does not prove** the file was created by a legitimate publisher.
- A hash **does not keep file contents secret**.
- A hash **does not prove** the file is fresh or not replayed from an older version.
- A hash **does not stop** an attacker from modifying both the file and the digest if they control where both are stored.

A hash becomes meaningful tamper-evident proof only when the **reference digest has an independently trusted source**, or the digest is inside a message properly **MACed/digitally signed**.

## 3. How does a hash integrity check work?

Basic workflow:

1. A **trusted source** identifies an original file or message and computes its digest with the chosen algorithm.
2. The recipient retrieves the **trusted reference digest** via an appropriate channel or protection mechanism.
3. The recipient computes the digest from the **exact byte sequence** of the received file.
4. The recipient compares the result against the reference digest using the same algorithm and format.
5. If they differ, **reject** using the file; if they match, the file matches the reference digest within the limits of the algorithm's guarantees and source trustworthiness.

~~~mermaid
flowchart TD
    A["Downloaded file"] --> B["Compute SHA-256 on actual bytes"]
    C["Reference digest from authenticated source"] --> D["Compare digests"]
    B --> D
    D --> E{"Match?"}
    E -->|"No"| F["Reject, log event, re-check source"]
    E -->|"Yes"| G["File matches reference version"]
    G --> H["Proceed to verify version, signature, and usage permissions per policy"]
~~~

**"Match" does not automatically mean "safe to execute."** A file could contain malware created by a compromised publisher itself. Hash checking is one layer in a chain of origin authentication, release policy, and patch management.

### 3.1. Two categories of risk to separate

| Scenario | Does a plain hash help? | Additional controls |
| --- | --- | --- |
| File suffers bit flips during transit or storage | **Yes**, if the original digest was stored properly | Monitoring, recovery from valid copy |
| Download is truncated or incompletely written | **Yes** | Length check and safe retry |
| User downloads wrong version with a different digest | **Yes**, if expecting the exact digest of the requested version | Version check, release channel |
| Attacker replaces file but **cannot alter reference digest** | **Yes**, provided SHA-256 remains secure | Protect the digest and entire digest-retrieval pipeline |
| Attacker alters **both file and digest** on a server | **Insufficient** | Digital signature or HMAC from a trusted principal, verified independently |
| Attacker replays a valid but outdated file | **No** | Check version, trusted timestamp, anti-rollback policy |
| Authorized publisher mistakenly signs a malicious file | Hash/signature may still be valid | Release process controls, review, source checks, and signing permissions |

### 3.2. Where must a trusted reference come from?

Valid models include:

- The digest is embedded inside an **already distributed and authenticated application** or controlled configuration.
- The digest is included in a **digitally signed manifest** from the publisher; clients verify the signature using a trusted public key.
- The digest is protected by **HMAC/MAC** with a key held only by authorized components.
- The digest is transmitted over an authenticated channel with tamper protection and source control; depending on the threat model, a separate signature may be needed for long-term guarantees.

**Insufficient case:** a website hosts `file.zip` and `file.zip.sha256` in the same directory, where an attacker has write access to both. Matching simply says **they are consistent**, not that they are the legitimate release.

### 3.3. Order of verification matters

For a software release system, a sound workflow is:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Artifact store
    participant C as Client / CI/CD
    P->>P: Compute SHA-256 of each artifact
    P->>P: Create manifest with name, size, hash, version
    P->>P: Sign manifest with controlled signing private key
    P->>S: Publish artifact + manifest + signature
    C->>S: Download artifact, manifest, signature
    S-->>C: Stored contents
    C->>C: Verify signature with trusted public key
    C->>C: Check version, artifact ID, and policy
    C->>C: Compute artifact SHA-256 and compare with authenticated manifest
    C->>C: Use artifact only when all checks pass
~~~

If the public key used to verify the signature is fetched from the same **untrusted** source and accepted arbitrarily, an attacker can swap both the key and the signature. Managing **trust anchors, key IDs, certificates, rotation, and revocation** is an integral part of attack-resistant integrity checks.

## 4. How do plain hashes, HMAC, digital signatures, and AEAD differ?

Although all can participate in integrity checks, they carry **different trust assumptions and authentication capabilities**.

| Mechanism | Secret data to protect | Who can produce valid proof? | Who can verify? | Typical use cases |
| --- | --- | --- | --- | --- |
| **Plain hash (SHA-256)** | No key | Anyone with the data | Anyone with the data and digest | Error detection, matching artifacts against trusted digests |
| **HMAC-SHA256** | Symmetric MAC key | Anyone holding the MAC key | Anyone holding the same MAC key | Service-to-service authentication with shared secrets, webhooks |
| **Digital signature (Ed25519, RSA-PSS, ECDSA)** | Private signing key | Holder of the private key or permission to call signing service | Anyone with an **authenticated** public key | Software distribution, signing manifests, audit records |
| **AEAD authentication tag (AES-GCM)** | Symmetric encryption key | Party with key and encrypt permission | Party with key and decrypt permission | Data requiring **encryption + authentication**, optionally binding AAD |

### 4.1. HMAC: authenticating a message with a secret key

**HMAC (Hash-based Message Authentication Code)** combines a cryptographic hash function with a secret key in a standardized construction. Conceptually:

~~~text
tag = HMAC-SHA256(secretMacKey, messageBytes)

Verify:
  candidateTag = HMAC-SHA256(secretMacKey, receivedMessageBytes)
  valid = ConstantTimeEqual(candidateTag, receivedTag)
~~~

If an attacker can alter the message but **lacks the MAC key**, they cannot easily forge a valid tag for the modified message, assuming HMAC and tag length are properly applied.

**Difference from a plain hash:** HMAC provides authentication of **shared-secret possession**. It does not prove which individual party sharing the key generated the tag, since both can compute valid tags. If publicly verifiable proof is needed without giving recipients the secret signing key, digital signatures are usually more appropriate.

Never build a MAC by concatenating **secret \|\| message** and hashing with SHA-256. Homemade constructions are prone to **length extension** or lack domain separation, and lack HMAC's guarantees. Use standard **HmacSHA256** APIs.

### 4.2. Digital signatures: checking integrity with a public key

The publisher holds a private key to sign a digest or message using a **standard digital signature algorithm**; recipients verify using an authenticated public key. In practice, signature APIs may hash the content internally or follow a specified signing mechanism; **do not arbitrarily pre-hash and sign** unless the API/protocol specifies it.

~~~text
Signer:    Sign(privateKey, signedManifestBytes) -> signature
Recipient: Verify(trustedPublicKey, signedManifestBytes, signature) -> true/false
           SHA256(downloadedArtifactBytes) == digestInManifest
~~~

The two steps—**verifying the manifest signature** and **matching the artifact digest**—solve different requirements: whether the manifest belongs to a trusted principal, and whether the artifact has the exact bytes committed by the manifest.

A digital signature does not by itself guarantee the manifest is **fresh** or describes an **authorized** release. Check versions, distribution channels, meaningful timestamps/expiry per policy, and anti-rollback where appropriate.

### 4.3. AEAD and associated data

**AES-GCM** and equivalent AEAD mechanisms authenticate ciphertext and **AAD (Additional Authenticated Data)** using an authentication tag. AAD can bind tenant ID, record ID, purpose, or format version without encrypting those fields.

Invoicing system example:

~~~text
Encrypt(DEK, nonce, plaintext, AAD=(tenantId, invoiceId, version))
    -> ciphertext + tag

Decrypt(DEK, nonce, ciphertext, tag, expectedAAD)
    -> plaintext or authentication error
~~~

This differs from an unkeyed hash placed next to ciphertext: the party holding the DEK and decrypting uses cryptographic authentication to check content **in the right context**. However, application-level authorization checks, **unique nonces under the same AES-GCM key**, KEK/DEK control, and never returning unauthenticated plaintext are still required.

**Do not use plain HMAC instead of AEAD** when data confidentiality is needed. Standard Encrypt-then-MAC schemes can be designed, but in new applications prefer AEAD supported by your libraries and ecosystem.

## 5. Designing digests/manifests to verify the exact data

Integrity checks often fail not because SHA-256 was broken, but because **creator and verifier did not hash the same object**.

### 5.1. Hash bytes, not "textual meaning"

Strings that look identical can have different bytes:

- Files using CRLF versus LF.
- JSON with reordered fields or added whitespace.
- Unicode strings with two different byte representations.
- Archives re-packed with different headers/timestamps despite identical extracted contents.
- A file undergoing encoding conversion during upload or download.

**For artifact integrity checks, hash the exact bytes of the released file** (do not read as a string and re-encode to UTF-8). If a protocol requires hashing **logical data** rather than file bytes, define clear and consistent canonicalization.

~~~text
Correct for artifacts:
  SHA256(raw bytes of file.jar)

Do not assume equivalent:
  SHA256(UTF8(readAllLines(file.jar)))
~~~

### 5.2. What metadata should go into a manifest?

Conceptual manifest example:

~~~json
{
  "schemaVersion": 1,
  "release": "2026.11.28",
  "artifact": "billing-service.jar",
  "sizeBytes": 18432000,
  "hashAlgorithm": "SHA-256",
  "digestHex": "<64 hex characters>",
  "signerKeyId": "release-signing-v4"
}
~~~

Values are illustrative only. The object **signed** is the manifest bytes in a defined format/standard; the signature is typically stored separately. The **signerKeyId** field merely selects a key **from an already trusted set**; it does not make an identity trustworthy if the key source is taken arbitrarily from the request.

A manifest may describe multiple files. Checks should cover:

- **Name or artifact ID:** the verified file is the right build artifact intended.
- **Length and algorithm:** validated from authenticated metadata to prevent downgrade to weak hashes.
- **Digest:** must match actual file bytes.
- **Version and release channel:** meets minimum version or system policy.
- **Signature or MAC:** manifest originates from an authorized release source.
- **Path rules:** avoid extracting/packaging files via unsafe paths or path traversal during download/unpacking.

### 5.3. Do not hash a file and later reopen a swapped file

If software checks the hash of file A, and another process replaces the contents at that same path before installation, the **verify-then-use** action suffers from a *time-of-check/time-of-use* (TOCTOU) flaw.

A safer design: download the file to a staging area controlled by a trusted process, verify the signature and digest, and install using the **exact verified content**; if reopening is unavoidable, design against substitution/races and enforce proper file permissions.

A valid hash at check time does not permanently lock the content for all subsequent uses.

## 6. Java 17 example: checking file SHA-256 and HMAC-SHA256

The Java snippet below uses **MessageDigest** to stream-hash a file and **Mac** to compute/verify HMAC. The code is self-contained for illustration without external libraries.

In this **demo**, the reference digest and tag are generated from the initial file to demonstrate verification outcomes. In a real system, a **trusted digest must come from an authenticated manifest/channel**, and an HMAC must be generated by a principal holding a **securely provisioned secret key**. Never read a digest sitting in the same attacker-controlled file store and treat it as origin proof.

~~~java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HashIntegrityCheckDemo {
    private static final int BUFFER_SIZE = 8192;
    private static final SecureRandom RNG = new SecureRandom();

    // Hash file bytes directly; do not convert to String.
    public static byte[] sha256File(Path file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[BUFFER_SIZE];

        try (InputStream input = Files.newInputStream(file)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count > 0) {
                    digest.update(buffer, 0, count);
                }
            }
        }
        return digest.digest();
    }

    // HMAC creates an integrity tag when creator and verifier share a key.
    public static byte[] hmacSha256File(Path file, byte[] secret)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));

        byte[] buffer = new byte[BUFFER_SIZE];
        try (InputStream input = Files.newInputStream(file)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (count > 0) {
                    mac.update(buffer, 0, count);
                }
            }
        }
        return mac.doFinal();
    }

    public static boolean matchesSha256(
            Path file, byte[] trustedDigest) throws Exception {
        if (trustedDigest == null || trustedDigest.length != 32) {
            throw new IllegalArgumentException("Invalid SHA-256 digest");
        }
        return MessageDigest.isEqual(trustedDigest, sha256File(file));
    }

    public static boolean matchesHmac(
            Path file, byte[] secret, byte[] expectedTag) throws Exception {
        if (expectedTag == null || expectedTag.length != 32) {
            return false; // Full-length HMAC-SHA256 tag in this format.
        }
        byte[] computed = hmacSha256File(file, secret);
        try {
            return MessageDigest.isEqual(expectedTag, computed);
        } finally {
            Arrays.fill(computed, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        Path demoFile = Files.createTempFile("hash-integrity-", ".txt");
        byte[] macKey = new byte[32];
        RNG.nextBytes(macKey);

        try {
            Files.write(demoFile,
                "invoice=154;amount=250".getBytes(StandardCharsets.UTF_8));

            // Demo only: original file acts as trusted reference.
            byte[] originalHash = sha256File(demoFile);
            byte[] originalMac = hmacSha256File(demoFile, macKey);

            System.out.println("Original SHA-256 matches: "
                + matchesSha256(demoFile, originalHash));
            System.out.println("Original HMAC matches: "
                + matchesHmac(demoFile, macKey, originalMac));

            // Simulate file tampering after references were created.
            Files.write(demoFile,
                "invoice=154;amount=999".getBytes(StandardCharsets.UTF_8));

            System.out.println("Modified SHA-256 matches: "
                + matchesSha256(demoFile, originalHash));
            System.out.println("Modified HMAC matches: "
                + matchesHmac(demoFile, macKey, originalMac));
        } finally {
            Arrays.fill(macKey, (byte) 0);
            Files.deleteIfExists(demoFile);
        }
    }
}
~~~

Expected output:

~~~text
Original SHA-256 matches: true
Original HMAC matches: true
Modified SHA-256 matches: false
Modified HMAC matches: false
~~~

### 6.1. Implementation notes

1. **Streaming read:** uses an 8192-byte buffer to handle large files without loading the whole file into RAM.
2. **Do not convert bytes to strings:** file digests must be computed over the exact bytes committed in the manifest.
3. **Comparison:** `MessageDigest.isEqual` compares byte arrays in a manner more appropriate than hand-written byte-by-byte loops when dealing with sensitive authentication data; input checks such as length validation must still be enforced.
4. **HMAC key:** the demo uses `SecureRandom` to generate 32 bytes for illustration. Production needs keys provisioned via **KMS/HSM or an appropriate secret management mechanism**, with proper scope and purpose.
5. **Temporary files:** the example deletes the file on completion. In real workflows, never reuse a file that an untrusted party could swap after verification.
6. **Key-clearing limitations:** `Arrays.fill` shortens how long the array remains in plaintext; **SecretKeySpec, the Mac provider, and the JVM may keep other copies**, so zeroing an array does not guarantee all material is wiped from memory.

When writing a real manifest verifier, you must also implement: extracting the digest from an **authenticated** manifest, parsing/validating hex format strictly, verifying the manifest's signature or MAC, validating artifact ID/version, preventing path traversal, and preventing file replacement after verification. The example intentionally avoids bundling those steps into a mock end-to-end tool.

### 6.2. Using digital signature checks instead of HMAC when many parties verify

If a publisher signs a manifest with **Ed25519** or another standard signature algorithm, each client only needs the **authenticated public key** to verify. The private signing key stays within a separate protection boundary (potentially via KMS/HSM with controlled signing permissions), and downloaders do not need a shared secret key as with HMAC.

Choosing HMAC versus digital signatures depends on the secret-sharing model and publisher-proof requirements. **Never distribute an HMAC key to every public client**, because any client possessing that key can forge valid MACs for fake content.

## 7. HMAC, MAC keys, and the key management lifecycle

An HMAC key is a **symmetric secret key**. Even an algorithmically strong HMAC can be forged if an attacker obtains the key or compromises a workload permitted to call a MAC-generation API.

| Stage | Required practices | Risk if done poorly |
| --- | --- | --- |
| **Generation** | Generate sufficiently strong random HMAC keys via CSPRNG/KMS; assign IDs and purposes | Weak keys, using guessable passwords as keys |
| **Provisioning** | Issue only to proper principals/workloads over protected channels | Leaks via Git, CI/CD, config files, or unauthorized users |
| **Storage** | Secret manager, KMS/HSM with MAC API, or equivalent boundary | Key read alongside data or exported arbitrarily |
| **Usage** | Standard HMAC, key separation, verifying full message bytes and context | Valid tags applied to wrong message types or missing critical fields |
| **Rotation** | Attach key ID/version, switch new MAC generation to new key, maintain bounded old verification window | In-flight webhooks, artifacts, or queued messages fail verification |
| **Revocation** | Block MAC creation permissions, disable or replace compromised key, evaluate issued tags | Compromised actor continues forging valid tags |
| **Destruction** | Retain old keys only for required verification periods, then destroy under control | Losing ability to verify old content or retaining keys too long |
| **Auditing** | Log CreateMac/VerifyMac events, key ID, principal, outcome, and policy changes | Undetected abuse; logs accidentally leaking keys |

### 7.1. Controlling MAC creation permissions separately from MAC verification permissions

With ordinary HMAC, **knowing the key** permits both creating and verifying tags. Thus, someone holding the key to verify can also create new tags if given direct access to key material.

Some KMS/HSM services keep HMAC keys **non-exportable** and grant **GenerateMac** separately from **VerifyMac** via API. This permission split reduces direct key-material exposure when infrastructure and policies support it, though message types and usage purposes must still be controlled at the application layer.

Example roles:

- **event-publisher:** permission to create MACs for the designated event type and data domain.
- **event-consumer:** permission to verify MACs within its granted scope; no permission to generate MACs.
- **key-admin:** lifecycle administration rights; not implicitly allowed to read sensitive payloads or generate MACs.
- **auditor:** read access to metadata and logs; does not need key material.

Systems must constrain **key ID, resource, environment, purpose, and principal**. If every service calls GenerateMac with the same key, compromising one service can trick every other system into trusting forged tags.

### 7.2. Rotation when parties must verify older content

Suppose a webhook provider rotates from **mac-key-v1** to **mac-key-v2**:

1. Create key v2 in the protected store, declare key ID and policy.
2. Grant access to sender and verifier according to the agreed transition schedule.
3. Sender switches to generating tags with v2; messages carry key ID metadata properly bound inside the authenticated message.
4. Receiver accepts v1 tags for queued messages during a **bounded time window**, validating timestamp/nonce/event ID against replay.
5. Once the allowed window expires, disable the v1 verification path per policy; evaluate retaining historical evidence if needed.

If **key v1 was compromised**, continuing to accept v1 MACs during a normal transition window can be exploited to inject fake events. Trigger emergency revocation, evaluate received messages, and execute key replacement plans.

Never let clients submit arbitrary key URLs or key IDs forcing the server to load **untrusted keys**. Key IDs may only select from a **server-configured, authorized key set**.

## 8. Integrity checks in envelope encryption and data storage

Storage systems commonly use **envelope encryption**:

- **DEK (Data Encryption Key)** encrypts records/files using AES-GCM.
- **KEK (Key Encryption Key)** is managed in KMS/HSM to wrap/unwrap the DEK.
- **Nonce, authentication tag, wrapped DEK, key ID/version** are stored with the ciphertext in a defined format.
- **AAD** binds ciphertext to tenant, record ID, purpose, or schema version as needed.
- **IAM, KMS policies, and business authorization checks** determine who can create/unwrap a DEK.

~~~mermaid
flowchart TD
    A["Plaintext + trusted AAD"] --> G["AES-GCM with DEK"]
    D["DEK"] --> G
    G --> C["Ciphertext + nonce + authentication tag"]
    D --> W["Wrap DEK with KEK"]
    K["KEK in KMS/HSM"] --> W
    W --> E["Wrapped DEK"]
    C --> S["Data store"]
    E --> S
    S --> R["Decrypt: verify tag + AAD before using plaintext"]
~~~

**Do not replace AES-GCM's authentication tag with a SHA-256 of the ciphertext.** SHA-256 has no key, so anyone altering ciphertext can compute a new digest if the reference is unprotected. AES-GCM already provides authenticated integrity checking for ciphertext and AAD under the key/nonce/tag when properly implemented.

However, a backup system may also maintain a **hash of the backup file** to detect transit or storage corruption outside the encryption mechanism. This is an auxiliary check; it does not replace AEAD decryption and authentication.

### 8.1. How does DEK/KEK rotation affect integrity checks?

| Operation | Impact |
| --- | --- |
| **Rotate KEK** | Changes the KEK used for newly wrapped DEKs; existing data ciphertexts do not automatically change |
| **Rewrap DEK** | Changes the protection layer around the same DEK; data ciphertext can remain unchanged |
| **Re-encrypt with new DEK** | Ciphertext, nonce, and tag typically change; storage ciphertext digest also changes |
| **Change AAD/schema version** | Must reconstruct exact AAD for old records or migrate data |
| **Destroy KEK/DEK** | Can lose decryption capability even if ciphertext hashes still match |

A matching hash on a backup **does not prove the backup is recoverable**: you must also retain the right key version, wrapped DEK, nonce/tag, required context, and KMS access permissions, and test restoration periodically.

### 8.2. Hashes for checking key integrity?

Some systems use a fingerprint (digest of a **public key**) to verify public keys over an authenticated channel. Fingerprints help spot swapped keys, but **do not create identity binding** if the fingerprint also came from the same compromised source.

For **private keys, symmetric DEKs, KEKs, or HMAC keys**, do not publish plain hashes of the key as a verification mechanism: information leakage about the key, guessing exposure, and verification benefits depend on the threat model. Use **key IDs, KMS/HSM metadata, access controls, and securely designed internal integrity mechanisms** rather than publishing fingerprints of secret material.

## 9. Large files, Merkle trees, and block-level checks

For large files or distributed systems, you may not want to read the entire file every time a single piece is verified. A **Merkle tree** organizes data block digests into a hash tree.

~~~text
                   Root hash (authenticated)
                         |
                Hash(nodeL || nodeR)
                    /         \
              Hash(L1,L2)    Hash(L3,L4)
                 /   \          /   \
               H(C1) H(C2)    H(C3) H(C4)
~~~

A **Merkle proof** verifies that a block belongs to the dataset committed by the root hash without downloading every block. However, this only protects against attacks when the **root hash is trusted and authenticated**, such as inside a digitally signed manifest or a controlled ledger.

When designing a real Merkle tree, define precisely:

- Hash algorithm and how **leaf hashes** are distinguished from **internal node hashes** (domain separation).
- How chunks are split and how odd numbers of chunks are handled.
- Left/right ordering, byte concatenation rules, lengths, and node encoding format.
- Data scope, version, and trusted root hash.
- Update rules, anti-rollback protections, and size limits.

**A public Merkle root does not prove who created the data.** An attacker controlling both the tree and the root can recompute all digests; the system still needs a trusted root source.

### When to use streaming vs. hash trees?

| Need | Suitable approach |
| --- | --- |
| Download an artifact, verify once before execution | Streaming SHA-256 + authenticated reference digest |
| Verify a webhook between two services | Protocol HMAC or digital signature, checking full headers/body and replay protection |
| Verify a single chunk in a massive dataset | Merkle proof against an authenticated root |
| Verify long-term stored backups | Digest to detect bit rot + key/AEAD verification + restore tests |
| Verify software publisher for many clients | Digitally signed manifest, lifecycle-managed public keys, and anti-rollback policy |

## 10. Common security mistakes

### 10.1. Trusting a SHA-256 published alongside the file from an untrusted source

**Mistake:** downloading `file.jar` and `SHA256SUMS` from the same compromised server and observing a match.

**Problem:** an attacker can replace both.

**Remediation:** obtain the digest through a trusted source or **verify a digital signature on the manifest** before comparing hashes. Verify that the public key used for verification is bound to the legitimate publisher.

### 10.2. Using MD5 or SHA-1 against an active adversary

**Mistake:** still using MD5 or SHA-1 to verify critical artifacts because legacy systems support them.

**Problem:** practical collision attacks break tamper-resistance guarantees in workflows vulnerable to collision exploitation.

**Remediation:** migrate to SHA-256 or a policy/standard-approved alternative; sign manifests, manage formats, and ensure verifiers refuse weak algorithms requested by untrusted inputs.

### 10.3. Designing a custom MAC from SHA-256 and a secret

**Mistake:** computing `SHA256(secret || message)` as a "lightweight signature."

**Problem:** homemade constructions can suffer from **length-extension attacks** or other protocol bugs depending on structure. Adding delimiters or re-hashing does not produce a proven MAC.

**Remediation:** use **HmacSHA256** or a standard MAC mechanism; bind purpose, message type, and timestamp/nonce per protocol, and restrict key usage permissions.

### 10.4. Hashing only the body while forgetting context

**Mistake:** a webhook API generates an HMAC over the body, yet the server reads tenant ID and event type from headers **excluded from the authenticated message**.

**Problem:** an attacker can preserve the valid body/tag while tampering with unprotected headers to alter processing behavior.

**Remediation:** define exact **signed/MACed bytes** covering all security-relevant fields with unambiguous canonical encoding; separately validate tenant and business permissions.

### 10.5. Omitting replay protection

**Mistake:** transferring funds immediately upon valid HMAC or signature without checking event IDs or expiration.

**Problem:** an attacker can replay the **exact valid message + tag**. Integrity does not prove freshness.

**Remediation:** timestamp within a valid window, event ID/idempotency key, nonce, or sequence number with protocol state checking. These fields must be protected by the MAC/signature when security-critical.

### 10.6. Lacking authentication key management

**Mistake:** storing HMAC keys in a repository or letting any application call GenerateMac unrestricted.

**Problem:** anyone holding the key or MAC generation permission can forge valid tags; the HMAC algorithm remains strong, but the trust boundary is broken.

**Remediation:** use KMS/HSM or an appropriate secret manager, separate permissions, rotate, revoke, log, and enforce principal-based business authorization.

## 11. Practical scenario: verifying a Java release in CI/CD

An organization has a CI system building **billing-service.jar**. Operations needs confidence that the deployed artifact is the **approved version** and was not tampered with in transit from the artifact store to servers.

**Recommended model:**

1. **Build stage:** produce an immutable artifact; compute SHA-256 over the artifact bytes.
2. **Release metadata:** create a manifest containing artifact ID, version, size, SHA-256, and algorithm name.
3. **Signing stage:** a signing service with restricted **Sign** permission signs the manifest using a protected private key; do not grant broad signing rights to every build job.
4. **Distribution:** upload artifact, manifest, and signature to the repository. Distribution can be public because no secrets live in digests or public keys.
5. **Verification:** deployment agents retrieve the public key/CA from authenticated trust configuration; verify the manifest signature, allowed version, filename, digest, and size.
6. **Deployment:** consume the exact verified artifact content, preventing races between verification and use.
7. **Auditing:** log release ID, artifact digest, signing key ID/version, verification result, and deploying principal; never log private keys or access tokens.
8. **Rotation:** distribute the new public key to verifiers before switching the signer to a new private key; retain or retire old keys per versioning, anti-rollback, and retention policies.
9. **Incident response:** if a signing key is compromised, revoke permissions, assess affected manifests/releases, rotate keys, and re-release trusted artifacts per procedure.

~~~mermaid
flowchart LR
    B["CI Build"] --> H["Artifact SHA-256"]
    H --> M["Release manifest"]
    K["Private signing key in KMS/HSM"] --> S["Sign manifest"]
    M --> S
    S --> R["Artifact repository"]
    B --> R
    R --> V["Deploy agent: Verify signature + SHA-256 + version"]
    T["Authenticated public key / trust anchor"] --> V
    V --> D{"All checks pass?"}
    D -->|Yes| A["Deploy verified artifact"]
    D -->|No| X["Reject / investigate"]
~~~

**Even a valid signature cannot replace pipeline security:** if an attacker compromises the signing step itself or can request signatures on unapproved artifacts, agents will still see a valid signature. Separation of duties, signing policies, CI/CD hardening, and release provenance are essential.

## 12. Auditing, monitoring, and incident response

An integrity check process only has value when failures are **handled consistently**. Never ignore a hash mismatch just because an artifact still runs.

Events to monitor:

- SHA-256 mismatch against an authenticated digest.
- Invalid manifest signature, untrusted public key, or revoked signing certificate.
- Attempts to downgrade the verification algorithm to a prohibited one.
- Repeated HMAC verification failures, replayed requests, or nonexistent key IDs.
- Newly granted GenerateMac/Sign permissions, modified key policies, or unexpected rotation/disabling.
- Artifacts sharing the same version yet having different digests without an appropriate release policy.
- Backups whose digest matches, yet decryption/restore tests fail due to lost DEK/KEK or metadata.

**Safe logs** should contain request/build ID, artifact digest or appropriate prefix/identifier, key ID, algorithm type, verification status, request source, and timestamp. Never log private signing keys, HMAC secrets, plaintext DEKs, tokens, secret payload contents, or sensitive data simply for easier debugging.

When an artifact hash mismatch is detected:

1. **Quarantine the artifact**; do not deploy or test-run it in production.
2. Confirm that the reference digest or manifest signature is genuinely trusted and matches the right version.
3. Investigate transit/storage errors, potential file replacement, and signs of intrusion.
4. If signing key or MAC key compromise is suspected, revoke permissions, rotate keys, and scope what content could have been signed/MACed.
5. Restore from a verified artifact/copy, preserve forensic evidence, and assess impact on connected systems.

## 13. Hash integrity check design checklist

1. **Goal:** detecting accidental errors or defending against intentional tampering?
2. **Target:** checking exact file bytes, records, or canonical messages?
3. **Algorithm:** using SHA-256/SHA-2/SHA-3 or an approved choice, avoiding MD5/SHA-1 in adversarial designs?
4. **Trusted digest:** is the reference digest's source independent and authenticated?
5. **Release origin:** is HMAC or a digital signature needed on the manifest; how are public keys/secrets managed?
6. **Metadata:** are name, version, size, hash algorithm, purpose, and context included in the signed/MACed data?
7. **Anti-replay/rollback:** are policies checking version, freshness, and event IDs where required?
8. **Byte handling:** are encoding, newlines, canonicalization, and file-opening modes consistently controlled?
9. **Verify-before-use:** is file replacement prevented between verification and consumption?
10. **Keys:** are HMAC/signing keys generated, authorized, stored, used, rotated, revoked, and destroyed within KMS/HSM or an appropriate trust store?
11. **Key separation:** are MAC keys separated by purpose, workload, environment, and tenant as needed?
12. **Auditing:** do logs capture verification outcomes and key-change events without exposing secrets?
13. **Encrypted data:** are AEAD tags, AAD, nonces, and DEK/KEK verified and managed separately from backup file hashes?
14. **Recovery:** if a digest mismatches or an authentication key is compromised, is there a path to isolate, restore, re-sign, and assess affected data?

### Self-check questions

**Question 1.** A system downloads `file.zip` and `file.zip.sha256` from the same server. Both values match. Can you conclude an attacker did not modify the file?

**Answer:** Not yet. If an attacker can alter both the file and the digest file, they can recompute SHA-256. You need a digest from a trusted source or a manifest with a verified signature/MAC.

**Question 2.** Does a SHA-256 hash have a secret key? Can it authenticate who created a message?

**Answer:** It has no secret key and does not authenticate authorship. Anyone with the data can compute SHA-256; origin authentication requires another mechanism such as HMAC or digital signatures.

**Question 3.** Why is HMAC-SHA256 usually more appropriate than `SHA256(secret || message)`?

**Answer:** HMAC is a standardized MAC construction with security analysis that resists pitfalls of homemade hash concatenation, including length-extension risks in certain naive constructions.

**Question 4.** A webhook has a valid HMAC, yet it was already successfully delivered yesterday. Should the transaction be processed again today?

**Answer:** Not automatically. HMAC authenticates the content and MAC-generating key, not freshness. You must validate timestamps, event IDs, nonces, or idempotency state per protocol.

**Question 5.** Why might HMAC be unsuitable for publishing artifacts to millions of external users?

**Answer:** HMAC verifiers typically need the same secret; distributing it to every user would allow them to forge valid MACs as well. Digital signatures permit verification using non-secret public keys.

**Question 6.** A backup has a SHA-256 matching the original, but the backup's KEK has been destroyed. Can the plaintext be recovered?

**Answer:** No guarantee—it may be completely unrecoverable. The hash only confirms backup bytes have not changed; you need DEK/KEK and metadata to decrypt, authenticate AEAD, and test restores.

**Question 7.** If an attacker compromises an account permitted to request HSM Sign, is a non-exportable private key enough to guarantee no rogue artifacts are signed?

**Answer:** No. The attacker can abuse the Sign permission to ask the HSM to produce valid signatures over unauthorized manifests. Least-privilege IAM, release approval controls, audit logs, and abuse detection are required.

## Conclusion

A **hash integrity check** is an effective way to verify whether a byte sequence matches a reference digest. With SHA-256, transit errors or file tampering typically alter the digest and get detected. However, **an unkeyed hash does not authenticate origin by itself**: if an attacker controls both the data and the digest, comparison can still report a match.

To protect data and artifacts in real systems, clearly define the threat model and combine hashing with **HMAC or digital signatures when origin authentication is needed**, **AEAD when authenticated encryption is needed**, and processes to **generate, provision, store, use, rotate, revoke, and destroy keys** via KMS/HSM, IAM, and auditing. **Computing the digest properly is only the first half of the problem; the other half is proving the reference digest and key usage permissions are genuinely trustworthy.**
