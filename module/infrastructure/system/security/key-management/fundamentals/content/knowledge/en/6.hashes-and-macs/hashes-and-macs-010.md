# Collision resistance — Collision resistance of cryptographic hash functions

## 1. What is collision resistance?

**Collision resistance** is a security property of a **cryptographic hash function**: it must be computationally infeasible for an adversary to find **two distinct messages** that produce the **same hash value**.

For a hash function H, a **collision** is a pair of messages m₁ and m₂ satisfying:

~~~text
m₁ ≠ m₂
H(m₁) = H(m₂)
~~~

Crucially, the adversary **gets to choose both messages**. They do not need to recover an original message from a digest; they merely need to produce two distinct inputs sharing a digest. A hash function with strong collision resistance makes intentionally finding such a pair exceed feasible computational resources under expected technology and threat models.

For example, a software release system hashes an update package and digitally signs that digest. If an adversary can craft a benign update and a malicious update sharing the same digest, they might trick the signer into approving the benign version and then swap in the malicious one while the signature still matches the digest. Hence, **collision resistance is especially critical in digital signature and data-commitment designs**.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this concept connects to key management in two areas: selecting hash algorithms paired with **digital signing keys**, and distinguishing public hash functions from **secret-keyed MAC/HMAC**. Hashes do not encrypt data by themselves; hashes, digital signatures, HMAC, KMS/HSM, and envelope encryption address different security properties.

> **Remember:** "Finding no collisions in a few trials" does not prove a hash function is collision-resistant. You must rely on vetted algorithms, digest lengths, protocol security levels, and migration plans when algorithms weaken.

### Do identical digests guarantee identical data?

**No.** Identical data always produces the same hash given the same algorithm and byte representation. The converse is not strictly guaranteed: **equal hashes are not mathematical proof that two inputs are identical**.

A hash function takes arbitrary-length messages yet outputs finite-length results. By the **pigeonhole principle**, when more possible inputs exist than representable digests, **collisions inevitably exist**. The security objective is making it infeasible to **find** collisions, not claiming collisions do not exist.

## 2. Distinguishing collision, preimage, and second-preimage resistance

Three common properties of cryptographic hash functions involve **different attacker goals**.

| Property | Input available to the attacker | Goal | Ideal difficulty for n-bit hash |
| --- | --- | --- | --- |
| **Preimage resistance** | A digest y | Find any message m such that H(m) = y | Roughly 2^n trials |
| **Second-preimage resistance** | A specific message m₁ | Find m₂ distinct from m₁ where H(m₂) = H(m₁) | Roughly 2^n under ideal model and normal messages |
| **Collision resistance** | No pre-specified message required | Find **any** m₁ distinct from m₂ such that H(m₁) = H(m₂) | Roughly 2^(n/2) due to birthday attack |

These figures are **estimates for an ideal hash function**, not absolute certification results for every real algorithm. Algorithm structure, message sizes, usage patterns, and published attacks can alter practical difficulty.

### Three scenario examples

1. **Preimage:** An adversary knows the SHA-256 of a sufficiently strong random message and wants to find an input producing that digest.
2. **Second-preimage:** An adversary is given a specific signed contract and must craft a different contract sharing that exact contract's hash.
3. **Collision:** An adversary freely prepares both distinct contracts sharing the same hash, then tries to present the benign one to the signer.

The third scenario grants the adversary **far more freedom**, so for an ideal n-bit hash function, collision attacks can be dramatically faster than preimage attacks.

**Never infer:** "SHA-256 has 256 bits, so it takes 2^256 trials to find a collision." Under an ideal model and generic birthday attack, collision-finding work is on the order of **2^128**.

## 3. Birthday attacks explain the limits of collision resistance

### 3.1. Why don't you have to try every digest?

Suppose a hash outputs **n bits**, meaning 2^n possible digest values. We hash q distinct messages and check whether any two outputs match. Under an approximate independent random-output model, the probability of a collision is:

~~~text
Pr[at least one collision]
    ≈ 1 - exp( -q(q - 1) / (2 · 2^n) )
~~~

When q is small relative to the square root of the digest space, we can approximate:

~~~text
Pr[collision] ≈ q(q - 1) / (2 · 2^n)
~~~

The probability reaches roughly 50% when q is around **1.18 × 2^(n/2)**. This is the **birthday paradox**: rather than matching one fixed target digest, the attacker only needs **any pair** of matches among computed outputs.

For example, if an application takes the **first 32 bits of SHA-256** as a "unique identifier," generating only around **77 thousand** random values yields nearly a 50% chance of at least one collision. Therefore, short digests can work for bucketing or convenience purposes, but **must not be treated as collision-free security identifiers**.

### 3.2. Digest bit length and collision resistance level

| Digest length n | Number of digest values | Ideal generic collision work (approx.) |
| --- | --- | --- |
| **32 bits** | 2^32 | 2^16 trials (tens of thousands) |
| **64 bits** | 2^64 | 2^32 trials |
| **128 bits** | 2^128 | 2^64 trials |
| **160 bits** | 2^160 | 2^80 trials **if considering only the birthday bound** |
| **256 bits** | 2^256 | 2^128 trials |
| **384 bits** | 2^384 | 2^192 trials |
| **512 bits** | 2^512 | 2^256 trials |

**Important note:** The 160-bit row does not mean **SHA-1** still offers 80-bit collision security: SHA-1 has practical collision attacks **faster than the birthday bound**. The table only describes generic computation under an ideal hash model.

Additionally, trial counts, memory, collision-detection methods, and real attack costs depend on models and resources. Use **2^(n/2)** work to understand relative digest strength, not as the sole criterion for approving an algorithm.

### 3.3. Truncating a hash reduces collision resistance

Suppose a system computes SHA-256 yet stores only the first 64 bits:

~~~text
fullDigest = SHA-256(message)       # 256 bits
shortId    = first64(fullDigest)    # reduced to 64 bits
~~~

**The collision resistance of shortId is bounded by the 64-bit output**, so the birthday bound drops to roughly **2^32**. The original function having 256 bits cannot rescue an overly truncated design.

If a digest is used as a **convenience identifier**, a calculated collision probability with collision-handling logic may be acceptable. If a digest serves as a security component in **signatures, certificates, data commitments, or artifact verification**, choose algorithms and output lengths meeting required security levels.

## 4. Accidental collisions vs. adversarial collisions

An **accidental collision** occurs unintentionally when large volumes of data are hashed. An **adversarial collision** is deliberately engineered by an adversary to bypass a check or verification mechanism.

For security systems, the second case is far more dangerous because adversaries can craft specially structured messages. Several attack classes to recognize:

- **Generic birthday search:** Hashing many inputs and searching for any pair with matching digests.
- **Identical-prefix collision:** An attacker finds two messages sharing a given prefix but differing afterward, yielding the same digest; feasibility depends on the algorithm.
- **Chosen-prefix collision:** An attacker chooses **two different prefixes** and computes suitable suffixes so both complete messages produce the same digest. This attack can be especially dangerous for structured documents or certificates, because the two contents can convey completely different meanings.
- **Second-preimage attack:** A specific message already exists; the adversary is constrained to find a second message matching that exact digest. This **is not the same** as freely preparing both inputs for a collision attack.

Not every colliding pair of inputs can forge a document: systems also verify formats, signatures, issuance policies, timestamps, and business logic. Nevertheless, **the existence of these attack classes is why hash functions lacking collision resistance must not be used for new digital signatures**.

### Hashing is not encryption

Hashes are computed from data using a public function requiring no secret key. **There is no "SHA-256 decrypt" operation** to recover the message. Nor is there anything stopping others from computing the SHA-256 of content they already know.

Consequently:

- Hashes provide fingerprints for comparison, yet **do not authenticate sender origin on their own**.
- Hashes do not hide data contents; a digest of low-entropy data allows others to test candidate values.
- Hashes do not protect against data tampering if an adversary **can alter both the data and the reference digest simultaneously**.

## 5. Choosing an appropriate hash algorithm

| Hash function | Digest length | Status / practical recommendation |
| --- | --- | --- |
| **MD5** | 128 bits | **Collision resistance broken**; do not use for new signatures or adversarial integrity checks |
| **SHA-1** | 160 bits | **Practical collisions and chosen-prefix attacks exist**; do not use for new signatures/certificates needing collision resistance |
| **SHA-256** | 256 bits | Common choice; no practical collision attacks known breaking general security goals |
| **SHA-384** | 384 bits | Suitable when larger digests and security margins are needed; verify protocol compatibility |
| **SHA-512** | 512 bits | Long digest; ideal collision security roughly 256 bits |
| **SHA3-256** | 256 bits | SHA-3 family with structure distinct from SHA-2; usable when platform/protocol supports it |
| **SHA3-512** | 512 bits | SHA-3 option with longer digest; verify exact application spec |

**Never treat digest length as a sufficient guarantee.** Even with 160 bits, SHA-1 no longer meets birthday-bound collision resistance due to exploited weaknesses. Conversely, there is no need to force SHA-512 everywhere if SHA-256 satisfies security levels, protocol constraints, and current requirements.

When designing new systems, prefer **SHA-256/SHA-384, SHA-512, or SHA-3** per policy, environment, and accompanying signature algorithms. This document does not replace your organization's cryptographic guidelines, compliance standards, or updated security assessments.

### What if legacy systems still use SHA-1 or MD5?

Recommended steps are **inventorying usages**—separating places where hashing acts merely as a non-adversarial checksum from places verifying signatures, certificates, artifacts, or data commitments—and creating a replacement plan. Where collision resistance is required, **stop using them for new signatures**. Migrating to newer algorithms may require updating manifest formats, verification protocols, digital signatures, or certificate policies.

Do not automatically assume every historical item hashed with SHA-1 was forged; evaluate attack models, how signatures were created, timestamps, audit evidence, and whether re-verification under stronger algorithms is possible. Still, do not assume old signatures/hashes carry the same assurance as modern solutions.

## 6. Why does collision resistance matter for digital signatures and certificates?

In many signature schemes, messages are hashed prior to or inside the signing workflow. Verifiers use the same hash function and signature algorithm to verify.

~~~mermaid
sequenceDiagram
    participant A as Data preparer
    participant S as Signing system with private key
    participant V as Verifier
    A->>S: Send message authorized for signing
    Note over S: Compute digest and sign per standard algorithm
    S-->>A: Digital signature
    A->>V: Message and signature
    Note over V: Compute digest, verify with public key
    V-->>A: Accept or reject
~~~

### Dangerous collision scenario

Suppose an adversary can craft:

~~~text
Document_A = "Benign document" + adjustment A
Document_B = "Malicious document" + adjustment B

Document_A != Document_B
H(Document_A) == H(Document_B)
~~~

If the signing system uses a mechanism vulnerable to collisions in H, the adversary can try to **submit Document_A for a valid signature**, then substitute Document_B with the same digest. Signature verification could be fooled under the right attack conditions.

This is a **risk model**, not a claim that arbitrary documents can share a SHA-256 today. With modern algorithms and properly designed signing systems, crafting such pairs must remain practically infeasible under security assumptions.

### Controls beyond picking the hash

1. **Use standard signature algorithms:** Such as RSA-PSS, ECDSA with an appropriate digest, or Ed25519 per the algorithm's definition. Never build a DIY "sign the hash" scheme using raw RSA math.
2. **Select securely supported digests:** Never use MD5/SHA-1 for new signatures requiring collision resistance.
3. **Constrain messages to be signed:** Validate origin, format, permissions, target, document type, version, and approval state. An HSM with a non-exportable private key can still be abused as a **signing oracle** if its API signs arbitrary data unchecked.
4. **Define byte representation:** Sign/verify the **exact same byte sequence**. Handle UTF-8 encoding, Unicode normalization, line endings, and canonical JSON/XML if required by protocol; avoid ambiguous serialization.
5. **Manage certificates and public keys:** Enforce trust chains, validity periods, revocation status, and evidence-retention policies for historical signatures.
6. **Manage private keys:** Separate owners/custodians, restrict `Sign` rights, maintain audits, and establish rotation/revocation flows when algorithms or keys are suspected weak.

### Hashing for artifact integrity: is the digest source trustworthy?

Checking `SHA-256(file_downloaded) == digest_from_manifest` only authenticates origin if the **reference manifest/digest is protected and authenticated** through a trusted channel or signature. If an attacker can alter both the file and the manifest, they simply recompute the malicious file's hash. In that case, collision resistance isn't the weakness: the design **lacks digest-source authentication**.

In a secure release pipeline, manifests can be signed with a private signing key protected in KMS/HSM. Recipients verify the signature and compare the artifact digest; this step relies on **hash collision resistance**, **signature security**, and **key/certificate trust management**.

## 7. Collision resistance vs. MAC/HMAC: alike or different?

A **MAC** (*Message Authentication Code*) uses a **secret key K** to compute an authentication tag. Key holders can verify the message was not altered by anyone lacking the key, within the MAC's security model.

**HMAC** (*Hash-based Message Authentication Code*) is a MAC construction built from a hash function and a secret key. With HMAC-SHA-256:

~~~text
tag = HMAC-SHA256(K, message)
valid = Verify_HMAC(K, message, tag)
~~~

Distinguish them clearly:

| Property | Public hash SHA-256 | HMAC-SHA-256 | Digital signature |
| --- | --- | --- | --- |
| Secret key? | No | **Yes**, shared key K | Yes, private signing key |
| Primary purpose | Digest, fingerprint, protocol component | **Origin authentication among key holders** and integrity | Verification via public key; suited for signing schemes |
| Can anyone compute output from message? | Yes | Only parties with K | Only parties authorized to sign with private key |
| Who verifies output? | Anyone can compute hash | Parties with K | Parties with public verification key |
| Role of collision resistance? | Core property when used in signatures/commitments | MAC security **is not evaluated solely by underlying hash collision resistance** | Signing algorithm and companion hash must meet respective requirements |
| Keeps content confidential? | No | No | No |

### Do not equate underlying hash collisions with HMAC forgery

HMAC uses a **secret key** and a two-layer transformation. Finding a public collision in an underlying hash function **does not automatically prove** an attacker can forge a valid HMAC for an unsigned message without knowing the key. HMAC security is evaluated under hash/PRF assumptions, key provisioning, tag length, and adversarial models.

That **is not advice to keep using HMAC-MD5/HMAC-SHA1 in new designs**. Choosing HMAC-SHA-256 or policy-approved modern MAC algorithms aligns standards, cuts technical debt, and avoids relying on algorithms weakened in other respects.

**Never implement a MAC by concatenating keys and hashing**:

~~~text
# Do not use as arbitrary MAC designs:
SHA256(secret || message)
SHA256(message || secret)
~~~

Homemade constructions can suffer from length-extension, missing context separation, encoding bugs, or lack of security proofs. Use **standard HMAC**, AES-CMAC, or protocol-specified MAC mechanisms.

### Is a truncated HMAC tag the same as a truncated digest?

Not completely. For public hashes, the **collision resistance** of a k-bit digest is bounded by roughly **2^(k/2)** via the birthday bound. For **MACs**, the central problem is **forging a tag for an unauthenticated message without knowing K**; guessing probability per independent attempt is roughly 2^(-t) in an ideal model with a t-bit tag, while also depending on query limits, protocols, and verification policies.

Therefore, never default to `2^(tagBits/2)` as the answer for HMAC forgery difficulty. When truncating tags, follow **minimum-length rules, verification rate limits, and algorithm/protocol-specific rules** rather than cutting arbitrarily.

### HMAC does not replace encryption

HMAC ensures **integrity and authentication** among key holders, yet **does not hide content**. When both confidentiality and data integrity are needed, prefer **AEAD** such as AES-GCM or ChaCha20-Poly1305 with proper nonce rules; do not stitch together custom encryption-and-MAC schemes when standard protocols exist.

## 8. Java example: SHA-256 and HMAC-SHA-256

The Java example below illustrates the difference between an unkeyed digest and a keyed MAC. It runs on any JDK supporting `SHA-256` and `HmacSHA256` in JCA/JCE. The key is randomly generated **strictly for demonstration** and not persisted to disk.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.GeneralSecurityException;
import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class CollisionResistanceDemo {

    static byte[] hash(byte[] message) throws GeneralSecurityException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        return digest.digest(message);
    }

    static byte[] hmac(SecretKey key, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        return mac.doFinal(message);
    }

    static boolean verify(SecretKey key, byte[] message, byte[] expectedTag)
            throws GeneralSecurityException {
        if (expectedTag == null || expectedTag.length != 32) {
            return false; // Example requires full 32-byte HMAC-SHA-256
        }
        byte[] actualTag = hmac(key, message);
        return MessageDigest.isEqual(actualTag, expectedTag);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator keyGenerator = KeyGenerator.getInstance("HmacSHA256");
        keyGenerator.init(256);
        SecretKey macKey = keyGenerator.generateKey();

        byte[] original = "tenant=shopA;invoice=123;amount=100"
                .getBytes(StandardCharsets.UTF_8);
        byte[] changed = "tenant=shopA;invoice=123;amount=900"
                .getBytes(StandardCharsets.UTF_8);

        byte[] d1 = hash(original);
        byte[] d2 = hash(changed);
        System.out.println("SHA-256 digest length: " + d1.length);
        System.out.println("Same digest for these two inputs: "
                + MessageDigest.isEqual(d1, d2));

        byte[] tag = hmac(macKey, original);
        System.out.println("Original MAC valid: "
                + verify(macKey, original, tag));
        System.out.println("Changed message MAC valid: "
                + verify(macKey, changed, tag));

        // Never print key byte[] or store secrets in source code.
    }
}
~~~

Expected output:

~~~text
SHA-256 digest length: 32
Same digest for these two inputs: false
Original MAC valid: true
Changed message MAC valid: false
~~~

**Note:** `d1 != d2` only shows that **two specific messages** did not collide. It **does not prove** SHA-256 has no collisions or that every other pair of messages differs. Nor is the program a cryptographic security test of the algorithm.

In production, never generate a new HMAC key per request when parties require persistent verification. Keys must be created/managed, issued to authorized parties, tied to **key IDs/versions**, and covered by rotation policies. Authenticated data must have a **consistent byte representation**, such as canonical JSON or length-prefixed serialization; `tenant=...;amount=...` in the example is illustrative only, not a complete secure protocol format.

### Why use `MessageDigest.isEqual`?

Comparing authentication tags with ordinary byte loops can short-circuit on the first differing byte position, opening timing-leakage risks in certain attack models. `MessageDigest.isEqual` is the proper API for comparing digests/tags in Java. **Still enforce protocol tag length** and avoid returning overly detailed error messages to adversaries.

## 9. Managing HMAC keys and signing keys in KMS/HSM

Public SHA-256 hashing **has no key material to provision, rotate, or destroy**. Conversely, HMAC is a **secret-keyed** MAC, and digital signatures rely on a **private signing key**. When combining hashes and keys, key management requirements apply to the keyed component.

| Asset | Has secret key material? | Who needs permissions? | Lifecycle to manage |
| --- | --- | --- | --- |
| **Public SHA-256 digest** | No | Anyone needing to hash/verify | Algorithm versioning, digest length, format updates |
| **HMAC key** | Yes | Services creating/verifying MACs per policy | Generation, authorization, protection, rotation, revocation, destruction |
| **Private signing key** | Yes | Services authorized to sign; administering custodians | Key pairs, certificates, key usage, rotation, and signature evidence retention |
| **Public verification key** | Not secret | Verifiers | Trusted distribution, identity binding, certificate status |
| **Envelope encryption DEK/KEK** | Yes | Encrypt/decrypt services, KMS per permissions | Old ciphertexts, key versions, backups, and safe destruction |

### 9.1. How do KMS/HSM help?

- Generate HMAC/signing keys with suitable random sources if the product supports those key types.
- Restrict export of private keys or HMAC keys; some services support **GenerateMac/VerifyMac** and **Sign/Verify** via key handles.
- Grant least-privilege access to application identities; separate **MAC/sign creation rights** from **policy/rotation/deletion admin rights**.
- Audit events capturing `keyId`, caller, action, time, outcome, and permission changes; avoid logging sensitive plaintext, secrets, or private keys.
- Manage versions, disabling or scheduled deletion, and recovery options per provider mechanics.

**Never assume every KMS supports HMAC** or exposes identical `GenerateMac`/`VerifyMac` APIs. Some KMS systems manage only AES or asymmetric keys with specific algorithm sets. Check supported catalogs, API limits, and key-state semantics in the chosen product.

### 9.2. Assigning owners, custodians, and key users

| Role | Decisions or operations | What to avoid |
| --- | --- | --- |
| **Key owner** | Approve purpose, data scope, allowed apps, retention, and rotation | Granting oneself key usage without independent oversight |
| **Key custodian** | Create/configure keys, manage KMS/HSM, enforce permissions and lifecycle per approval | Holding unauthorized MAC/signing rights |
| **Key user / service** | Call permitted `GenerateMac`, `VerifyMac`, `Sign`, or `Verify` on exact keys | Modifying key policy, exporting key material, deleting keys |
| **Auditor** | Review approval evidence, usage/admin logs, and review results | Changing permissions or performing sensitive operations |

In HMAC, **parties sharing the key can create tags**; thus a valid tag **does not prove only the specific sender** generated it when multiple parties share the key. When third parties must publicly verify and tie signing accountability to one principal, consider **digital signatures** with proper certificate and private-key management.

### 9.3. Rotation must not break verification of old data

Suppose webhooks use `HMAC-SHA-256` with key `v1`; later the system switches to `v2`:

1. **Generate and provision `v2`** securely. Both sides may need a controlled overlap window.
2. **New messages use `v2`**; attach key ID/version in envelope or metadata per protocol, and bind metadata into authenticated data when needed.
3. **Old messages** may still need verification with `v1` during delivery queues, retries, or retention. Retain old verification rights only for approved scope and duration.
4. **Revoke/destroy `v1`** once dependencies end and backups/retention are handled; if compromised, trigger emergency response instead of waiting for normal rotation schedules.

Never automatically migrate old tags to a new key by "recomputing HMACs" without verified authority and proof the original data was authentic. A tag authenticates **only under the key/version that created it**.

## 10. Collision resistance in encryption, AEAD, and envelope encryption

Modern security architectures typically combine techniques with distinct roles:

~~~mermaid
flowchart TD
    D[Data to protect] --> E[AEAD with DEK: AES-GCM]
    E --> C[Ciphertext + nonce + tag]
    K[KEK in KMS/HSM] --> W[Wrap or unwrap DEK]
    W --> C
    D --> H[SHA-256 if fingerprint/manifest needed]
    H --> M[Digest]
    M --> S[Digital signature via private signing key]
    S --> V[Recipient verifies with public key]
    A[Identity, key policy, audit] --> K
    A --> S
~~~

- **Collision resistance** of SHA-256 matters when digests act as trusted components of signatures/manifests/data commitments.
- **AEAD** like AES-GCM protects **confidentiality and integrity of ciphertext/AAD** under symmetric keys and proper nonces. GCM tags **are not SHA-256 digests**; GCM security cannot be inferred from SHA-256's collision resistance.
- **DEKs (Data Encryption Keys)** encrypt data. **KEKs (Key Encryption Keys)** in KMS/HSM wrap DEKs, forming **envelope encryption**. DEK/KEK management requires lifecycles, permissions, and old-data decryption capability.
- **Digital signatures** use private keys so others can verify message origin and integrity. Hash choices in signing schemes must be appropriate; not every signing algorithm exposes the same "sign digest" API.
- **HMAC** suits authentication among parties sharing a key; if public verification by parties lacking secrets is required, digital signatures are a different tool.

### Distinguishing three types of "integrity"

| Problem | Potentially suitable method | Key condition |
| --- | --- | --- |
| Detecting accidental transit errors | Checksum or plain hash | Understand collision bounds and reference data |
| Detecting adversarial tampering among secret holders | Appropriate HMAC or AEAD | Secret key secure; verify tag; proper nonce if applicable |
| Verifying artifacts/releases from a principal | Digital signature over manifest/digest per standard | Protected private key, trusted public key/cert, collision-resistant hash |

**Using a public hash** while skipping manifest origin authentication is not equivalent to a MAC, even with SHA-512.

## 11. Risks of encoding, canonicalization, and domain separation

Even when a hash function has strong collision resistance, a program can produce identical digests for two objects **interpreted differently by the application** if object-to-byte conversion is poorly designed.

### 11.1. Ambiguous concatenation is not a hash collision

Suppose an application computes:

~~~text
H( userId || amount )
~~~

Without **length prefixes, escaped delimiters**, or deterministic serialization, different value pairs can produce **the exact same byte sequence before hashing**, such as:

~~~text
userId="12", amount="34" => bytes "1234"
userId="1",  amount="234" => bytes "1234"
~~~

Two inputs differ **at the business-object level**, yet the message passed to the hash function is **identical**. This **is not a cryptographic hash collision** because H's input bytes did not differ. Switching from SHA-256 to SHA-512 will not fix this bug.

Remediation: use canonical serialization, length-prefixed formats, fixed field types and ordering, and consistent encoding. For JSON/XML, canonicalization rules must be specified on both signing and verifying sides. With multiple message types, add **domain separation** and protocol versions to prevent cross-purpose digest/tag misuse.

### 11.2. Domain separation

Separate contexts explicitly, for example:

~~~text
hashForInvoice = SHA256(encode("invoice-signature/v1", invoiceBytes))
hashForToken   = SHA256(encode("token-binding/v1", tokenBytes))
~~~

Here `encode` must be an **unambiguous field encoding**. Domain separation prevents reusing the same digest in contexts that could interact dangerously; it **does not turn an algorithm with broken collision resistance back into a safe one**.

## 12. Practical scenario: signing a release manifest

Suppose a platform team builds a release pipeline for `billing-service.jar`. The goal is letting deployers verify the received package is truly the approved build, even if download sources or transit paths could be tampered with.

**Recommended flow:**

1. Build system produces the artifact and verifies release approvals.
2. Compute **SHA-256** over the **exact packaged artifact bytes**. The manifest stores digest, version, artifact ID, algorithm, and verification metadata.
3. Canonicalize manifest representation in a uniform format, then use an authorized **private signing key** in KMS/HSM to sign with an approved signature algorithm.
4. Deployers verify the **manifest signature** with a trusted public key/certificate; match downloaded artifact digest against the authenticated manifest digest.
5. Audit artifact ID, key ID/version, timestamp, system identity, approvals, and verification outcomes; never store private keys in build artifacts.

~~~mermaid
sequenceDiagram
    participant CI as Pipeline
    participant HSM as KMS/HSM
    participant Repo as Artifact Repository
    participant Deploy as Deployment Agent
    CI->>CI: Build and approve artifact
    CI->>CI: SHA-256 over artifact bytes
    CI->>HSM: Sign(canonical manifest, key ID)
    HSM-->>CI: Signature
    CI->>Repo: Artifact + manifest + signature
    Deploy->>Repo: Download components
    Repo-->>Deploy: Artifact + manifest + signature
    Deploy->>Deploy: Verify manifest with trusted public key
    Deploy->>Deploy: Compare artifact SHA-256 with manifest
    Deploy->>Deploy: Accept or reject release
~~~

**Security analysis:**

- If the manifest is unsigned/unauthenticated, an attacker can swap both artifact and digest: **no hash collision needed**.
- If a hash function with broken collision resistance is used in signing, adversaries risk preparing differing content pairs sharing a digest to deceive signing/matching.
- If the private signing key is stolen or the `Sign` API is abused, no matter how strong SHA-256 is, adversaries can produce valid signatures over malicious data.
- If an artifact is repacked after digest computation (e.g., changing ZIP/JAR timestamps), the hash changes; sign/verify the exact **final bytes** and standardize reproducible/canonical builds where needed.
- When rotating private signing keys, distribute new public keys/certificates and preserve enough evidence to verify historical artifacts per policy.

## 13. Common mistakes and fixes

| Mistake | Risk / consequence | Remediation |
| --- | --- | --- |
| Claiming strong hashes "never collide" | Designs ignore collision probabilities and attack scope | Understand finite hashes, birthday bounds, and practical strength |
| Assuming SHA-256 has 256-bit collision security | Misjudges birthday attack effort | Ideal collision strength is roughly **128 bits** |
| Using MD5/SHA-1 in new signatures | Practical collisions undermine trustworthiness | Migrate to SHA-256/SHA-3 or approved algorithms |
| Truncating digests too short for security proof | Collisions become feasible | Maintain length matching security targets |
| Matching file hash against co-located unauthenticated hash | Adversary replaces both file and digest | Authenticate manifests/channels or use digital signatures |
| Hand-rolling MAC via `SHA256(secret \|\| message)` | Unanalyzed scheme; length-extension/protocol risks | Use standard HMAC or proven MACs |
| Equating hash collisions with HMAC forgery | Misjudges keyed-MAC properties | Separate collision resistance from unforgeability; protect K and tags |
| Using HMAC while keeping key in source code | Unauthorized parties can still forge tags | Secret manager/KMS/HSM, least-privilege IAM, rotation |
| Hashing/signing un-delimited concatenated strings | Distinct objects become identical bytes | Canonical serialization, length prefixes, schemas, and domain separation |
| Comparing MAC tags with early-exit byte loops | Possible timing side-channel leaks | Use safe digest comparison API and sound verification flow |
| Rotating HMAC keys while ignoring pending old tags | Valid retries/webhooks rejected or old keys kept too long | Key versions, transition windows, controlled retirement and destruction |
| Believing SHA-512 fixes leaked private keys | Misunderstands threat model | Restrict `Sign` permissions, protect private keys, and audit independently |

## 14. Hash/MAC and key management design checklist

1. **Purpose:** Is the hash detecting accidental errors, acting as a fingerprint, feeding signatures, or authenticating messages? Should HMAC/digital signatures replace public hashing?
2. **Algorithm:** Are SHA-256/SHA-384/SHA-512/SHA-3 used at proper security levels? Are MD5/SHA-1 eliminated from critical signing or attestation flows?
3. **Digest length:** Is there truncation? Does real collision resistance match data volume and expected adversaries?
4. **Property distinction:** Does the team recognize **collision**, **second-preimage**, **preimage**, and birthday attacks as distinct problems?
5. **Digest origin:** Is the reference digest/manifest authenticated via a trusted channel or signature? Are users comparing against untrusted checksums?
6. **Encoding:** Does hash/MAC input have uniform, unambiguous byte representation, binding schemas/versions and domain separation when needed?
7. **HMAC:** Is key K generated and kept secret, separated by purpose/tenant as needed, with restricted MAC generate/verify rights and controlled tag lengths?
8. **Digital signatures:** Is the private signing key in KMS/HSM or an appropriate vault, with restricted `Sign`, validated signing inputs, and trusted public key/cert distribution?
9. **Lifecycle:** Are owners/custodians, key inventory, rotation, revocation, disabling, retention, and destruction defined for **HMAC/signing keys**? Does rotation handle historical tags/signatures properly?
10. **Data encryption:** With envelope encryption, are DEK/KEK and AEAD tags managed separately by function, without confusing SHA digests with AEAD encryption/authentication?
11. **Auditing:** Are key IDs/versions, callers, actions, outcomes, and permission changes logged without exposing private keys/HMAC keys or sensitive data?
12. **Incident response:** Are plans ready to replace weakened hashes and compromised keys, update verifiers, audit old artifacts, and scope impact?

### Takeaway

**Collision resistance** demands it be very hard to find **two distinct messages with the same hash**. For an ideal **n-bit** hash, generic birthday attacks take around **2^(n/2)** work; thus SHA-256 is considered to have roughly **128-bit** ideal collision resistance, while **MD5 and SHA-1 are no longer suitable for new signature applications requiring this property**. Public hashes **do not authenticate origin by themselves**; **HMAC uses secret keys** to authenticate messages among key holders; **digital signatures** use private keys so public-key holders can verify. Secure designs combine hash choices with **KMS/HSM, management of HMAC/private signing keys, access control, rotation, revocation, destruction, and auditing**, while clearly separating the roles of hashes, MACs, AEAD, and envelope encryption.
