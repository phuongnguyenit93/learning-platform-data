# SHA-3 – Cryptographic Hash Family Based on the Sponge Construction

**SHA-3 (Secure Hash Algorithm 3)** is a family of **cryptographic hash functions** standardized in **NIST FIPS 202**. SHA-3 accepts input data of arbitrary length and produces a hash value (digest) of specified length; the extendable-output variants SHAKE can generate outputs of a requested length. SHA-3 is built on the **Keccak** design family and the **sponge** construction, which differs from the traditional design of SHA-2.

In the **Hashes and MACs** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, understanding SHA-3 helps you choose the right integrity-checking mechanism, distinguish **unkeyed hashes** from **keyed MACs**, use SHA-3 with digital signatures, and protect the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation through revocation and destruction. The material also connects to AES, asymmetric cryptography, KMS/HSM, envelope encryption, access control, and auditing.

> **Distinction upfront:** SHA3-256 is a **public hash function that uses no secret key**. Anyone who knows the data can compute the same digest. Therefore, plain SHA-3 **does not replace HMAC/KMAC, digital signatures, or data encryption**.

## 1. What problem does SHA-3 solve?

A cryptographic hash function turns a message into a digital fingerprint. For example, SHA3-256 always produces **256 bits (32 bytes)** of output, whether the data is a string of a few bytes or a large file.

A cryptographic hash function aims for three important properties:

| Property | Meaning | Practical relevance |
| --- | --- | --- |
| **Preimage resistance** | Given a digest, it is hard to find a message that hashes to that digest. | Digests cannot be treated as ciphertext that can be decrypted back to data. |
| **Second-preimage resistance** | Given an initial message, it is hard to find another message with the same digest. | Prevents swapping a known file for another file with the same hash value. |
| **Collision resistance** | It is hard to find any two distinct messages with the same digest. | Essential for many signing and integrity-checking workflows. |

**Two distinct inputs can still mathematically yield the same digest**, because the input space is unbounded while the output space is finite. "Collision resistance" means finding such a pair must incur prohibitive computational cost under the intended security model, not that collisions strictly cannot exist.

Hash functions also exhibit the **avalanche** effect: a tiny change in the input typically causes the digest to change significantly. However, observing two different digests **does not prove who** modified the data or who originally created it.

### 1.1. Hashing is not encryption

- **Hash:** computes a one-way digest, using no key to decrypt and recover the original data.
- **Encryption:** transforms plaintext into ciphertext and requires the corresponding key to decrypt.
- **MAC:** combines a **shared secret key** with a message to produce an authentication tag, detecting tampering and authenticating origin by a key-holding party.
- **Digital signature:** uses a **private key to sign** and a public key to verify; allows verifiers to validate without sharing a secret signing key.

SHA3-256 can hash data before or during digital signing per the appropriate algorithm/protocol, but the digest itself **is not a signature**.

## 2. Variants in FIPS 202

FIPS 202 standardizes four SHA-3 functions with fixed outputs and two **SHAKE** functions with extendable outputs (**XOF – Extendable-Output Function**).

| Algorithm | Output | Ideal collision resistance (approx.) | Common use cases |
| --- | ---: | ---: | --- |
| **SHA3-224** | 224 bits | 112 bits | Requirements calling for a 224-bit digest format. |
| **SHA3-256** | 256 bits | 128 bits | File digests, fingerprints, protocol components. |
| **SHA3-384** | 384 bits | 192 bits | Protocols/policies requiring longer digests. |
| **SHA3-512** | 512 bits | 256 bits | Workflows requiring 512-bit digests. |
| **SHAKE128** | Variable | Depends on output length; targets up to 128-bit security by design | Extracting protocol-specified output byte counts. |
| **SHAKE256** | Variable | Depends on output length; targets up to 256-bit security by design | Protocols needing flexible output lengths. |

For an **n-bit** output hash function, ideal birthday-attack collision work is typically on the order of **2^(n/2)**, while ideal preimage search is roughly **2^n** if no structural limits reduce security. This is intuition regarding digest length, not a guarantee that any system using SHA3-512 achieves "512-bit security" in every scenario.

**SHAKE does not have a single fixed digest length.** For example, SHAKE256 outputting 32 bytes and SHAKE256 outputting 64 bytes are related by the XOF property; the longer output continues the byte stream rather than being a different hash algorithm. Protocols must clearly specify the byte count to extract, algorithm identifier, and usage; parties must not change the byte length arbitrarily.

Extended algorithms based on SHA-3 in **NIST SP 800-185** include **cSHAKE**, **KMAC**, **TupleHash**, and **ParallelHash**. Among them, **KMAC** is a keyed MAC mechanism designed for applications needing message authentication; distinguish it from unkeyed SHA3-256.

## 3. How does SHA-3 differ from SHA-2?

SHA-2 (e.g., SHA-256, SHA-512) and SHA-3 are both standardized hash families widely used when implemented properly. SHA-3 was introduced to provide **a different underlying design structure**, increasing options and algorithmic diversity.

| Criterion | SHA-2 | SHA-3 |
| --- | --- | --- |
| Underlying design | Based on compression functions and corresponding hash structure. | **Keccak sponge**, absorbing data and then squeezing output. |
| Examples | SHA-256, SHA-384, SHA-512. | SHA3-256, SHA3-384, SHA3-512, SHAKE. |
| Digest length | Fixed per variant. | SHA3-* are fixed; **SHAKE** supports variable output lengths. |
| Classical length extension | Some variants like SHA-256 can be exploited if naively used as a MAC like hash(secret \|\| message). | SHA-3 sponge lacks classical length-extension vulnerabilities of that kind. |
| Usage as a MAC | Use **HMAC-SHA-256** or a standard MAC mechanism. | Use **HMAC-SHA3-256** or **KMAC** per appropriate protocol. |

**Do not conclude SHA-2 is "broken" just because SHA-3 exists.** Selection typically depends on security standards, protocol compatibility, provider performance, hardware capabilities, and algorithm management requirements.

**Do not use SHA3(secret \|\| message) as an ad-hoc MAC design** even though SHA-3 differs from SHA-2 regarding length extension. HMAC and KMAC have precise specifications covering key/format processing and security bounds; homemade protocols easily introduce bugs in domain separation, field concatenation, or metadata validation.

## 4. How does the sponge construction work?

SHA-3 uses a **1600-bit internal state** in Keccak-f[1600]. The state is logically split into:

- **Rate (r):** the portion participating in absorbing input data and generating output.
- **Capacity (c):** the remaining portion contributing to the construction's security level; for SHA-3's 1600-bit state, **r + c = 1600**.

The algorithm processes data in two phases:

1. **Absorb:** apply standard padding and domain-separation values, splitting the input into blocks sized to the rate. Blocks are fed into the state via XOR and the Keccak-f[1600] permutation.
2. **Squeeze:** extract bytes from the state; if more output is needed, continue permuting and extracting data. SHA3-* variants stop once enough digest bits are obtained; SHAKE can continue up to the requested length.

~~~mermaid
flowchart LR
    M["Input message"] --> PAD["Padding + domain separation"]
    PAD --> BLOCK["Split into blocks of rate r"]
    BLOCK --> ABSORB["Absorb: XOR + Keccak-f[1600]"]
    ABSORB --> SQUEEZE["Squeeze: extract output bytes"]
    SQUEEZE --> OUT["SHA3-* digest or SHAKE output"]
    SQUEEZE --> MORE{"Need more bytes?"}
    MORE -->|Yes| PERM["Permute state again"]
    PERM --> SQUEEZE
    MORE -->|No| STOP["Finish"]
~~~

For example, **SHA3-256** uses a **1088-bit rate** and **512-bit capacity**, yielding a 256-bit output. **SHA3-512** has a lower rate and higher capacity, yielding a 512-bit digest. Do not confuse **digest length** with **rate** or **capacity**.

**Domain separation** is crucial: the same Keccak permutation can serve multiple functions, but padding and domain separation ensure distinct standard functions cannot have their semantics conflated. Consequently, **SHA3-256 does not produce the same digest as Keccak-256 commonly seen in some blockchain ecosystems** for the same input. Avoid substituting an algorithm name with a similar-sounding one without verifying standards and test vectors.

## 5. Java 17 example: SHA3-256 and HMAC-SHA3-256

Java 17 provides the **MessageDigest** API for SHA3-256 via the **Java Cryptography Architecture (JCA)**. With a provider supporting the corresponding MAC algorithm, you can use **Mac** with the name **HmacSHA3-256**.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class Sha3Example {
    private static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmacSha3(byte[] key, byte[] message) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA3-256");
        mac.init(new SecretKeySpec(key, "HmacSHA3-256"));
        return mac.doFinal(message);
    }

    public static void main(String[] args) throws Exception {
        // 1. Unkeyed hash: anyone with the data can compute the digest.
        byte[] message = utf8("tenant=A;order=123;amount=4200");
        MessageDigest hash = MessageDigest.getInstance("SHA3-256");
        byte[] digest = hash.digest(message);
        System.out.println("SHA3-256: " + HexFormat.of().formatHex(digest));

        // 2. Keyed MAC: uses a shared secret, not a plain digest.
        byte[] macKey = new byte[32];
        new SecureRandom().nextBytes(macKey);
        byte[] tag = hmacSha3(macKey, message);

        // Simulate recipient receiving the tag and message over a protocol.
        byte[] receivedTag = tag.clone();
        boolean valid = MessageDigest.isEqual(
                hmacSha3(macKey, message), receivedTag);

        // A modified message with the old tag must fail verification.
        byte[] modified = utf8("tenant=A;order=123;amount=9900");
        boolean modifiedValid = MessageDigest.isEqual(
                hmacSha3(macKey, modified), receivedTag);

        System.out.println("Original HMAC valid: " + valid);       // true
        System.out.println("Modified HMAC valid: " + modifiedValid); // false

        // Clears only this byte[] copy, not guaranteed for all JVM copies.
        Arrays.fill(macKey, (byte) 0);
    }
}
~~~

**Explanation:**

- **MessageDigest.getInstance("SHA3-256")** computes an unkeyed digest; the digest can appear publicly.
- **Mac.getInstance("HmacSHA3-256")** initializes and uses a secret key to authenticate the message. This is **HMAC using SHA3-256**, which differs from KMAC despite both relating to SHA-3.
- **MessageDigest.isEqual(...)** compares two byte sequences while avoiding branching early on the first differing byte under typical usage. However, overall security still depends on other parts of the verification flow and input handling.
- The demo intentionally keeps the MAC key in application memory; production systems should fetch keys from a controlled secret management system or use a KMS/HSM with a corresponding MAC API. **Never log or hard-code keys**.

**Compatibility:** available algorithm names depend on the JDK/provider and security configuration. When choosing KMAC/SHAKE, do not assume every Java 17 provider includes the corresponding APIs or algorithm names by default; verify support before integrating.

### 5.1. SHA3-256 test vector

One way to check a SHA-3 configuration or implementation is by using public test vectors. For the ASCII text **abc** (with no trailing newline), the SHA3-256 value is:

~~~text
Input (UTF-8/ASCII): abc
SHA3-256:
3a985da74fe225b2045c172d6bd390bd855f086e3e9d525b46bfe24511431532
~~~

If your code produces a different digest, verify input bytes, encoding, line endings, algorithm name, and check whether **SHA-256**, **SHA3-256**, or **Keccak-256** was confused.

## 6. SHA-3, HMAC, and KMAC: choosing the right authentication level

Suppose Service A transmits data to Service B:

- If A sends only **message + SHA3-256(message)** over an unauthenticated channel, an attacker can modify the message and **recompute the digest**. A plain digest does not prove the message was issued by A.
- If A and B **share a MAC key** and verify **HMAC-SHA3-256**, a party without the key cannot easily forge a valid tag for a modified message.
- If third parties need public verification without knowing a shared secret, use **digital signatures** such as Ed25519/RSA-PSS/ECDSA per appropriate protocol.
- If **content confidentiality** is required, use **authenticated encryption** such as AES-GCM or an appropriate cryptographic solution; HMAC/SHA-3 does not hide plaintext.

| Solution | Has secret key? | Data confidentiality? | Who verifies? | Use case |
| --- | --- | --- | --- | --- |
| **SHA3-256** | No | No | Anyone | Digests, checking data against a trusted digest. |
| **HMAC-SHA3-256** | Yes, shared key | No | Party knowing the shared key | Message authentication and integrity. |
| **KMAC128/KMAC256** | Yes, shared key | No | Party knowing the shared key | Keccak/cSHAKE-based MAC per SP 800-185. |
| **Digital signature** | Private key to sign | No | Anyone with a trusted public key | Digital signature verification and signer attribution. |
| **AES-GCM** | Symmetric AES key | Yes | Party holding the proper AES key | Confidentiality and ciphertext authentication. |

**HMAC with SHA3-256 and KMAC256 are not output-compatible**: they are two different mechanisms. Both protocol parties must agree on **algorithm name, tag size, message format, key identifier, and authentication context**.

### 6.1. Context binding and replay protection

Even a correct HMAC **does not prevent replay on its own**: an old message and tag can be resent intact and verify successfully. You must include **request ID, sequence number, timestamp/expiry, or business nonce** and maintain duplicate-rejection state per policy.

MAC inputs must have a **canonical, unambiguous representation**. For instance, if fields are joined with a delimiter that field contents themselves might contain, two different field sets can produce the same byte string. Choose a canonical format with explicit encoding rules, length prefixes for fields, or a standardized structured format.

**Never accept tenant ID, ownership, or key ID from a client and treat a valid tag as authorization proof.** A MAC indicates that the tag creator knew the corresponding key and the bytes are authenticated; the application must still verify caller identity, object permissions, and expiration.

## 7. Role of SHA-3 in key management systems

Across the cryptographic key lifecycle, SHA-3 and its variants can participate in several steps, though **unkeyed** and **keyed** operations must remain distinct.

### 7.1. Public key fingerprints

SHA3-256 can compute fingerprints over a **well-defined public encoding** of a public key, such as SPKI DER. A fingerprint is an identifier for matching key pairs and versions; **it does not prove the key belongs to the claimed subject** without a trusted distribution source or out-of-band verification.

When rotating asymmetric key pairs, the new fingerprint can be recorded in inventory for reconciliation. For certificates, the **certificate** fingerprint and the **public key** fingerprint are two different values because the hashed bytes differ.

### 7.2. Authenticating metadata and audit logs

SHA3-256 can help detect changes if the **reference digest is stored and protected via a trusted source**. For example, after releasing a software package, the system signs a manifest containing the package's SHA3-256 digest. The recipient verifies the **manifest signature** before comparing the file digest.

Storing the digest in the same directory where an attacker has write access to both the file and the digest **does not ensure authenticity**. For audit logs, tamper-evident mechanisms, digital signatures, or MACs are required by design; merely hashing each log line does not stop someone with write access from rewriting every record.

### 7.3. KMS/HSM and MAC keys

A **KMS** provides key management APIs/policies; an **HSM** provides hardware protection for key material. Systems can store HMAC/KMAC keys inside access-controlled environments, but **do not assume every KMS/HSM supports HMAC-SHA3 or KMAC**. Service specifications dictate supported algorithms, key usages, exportability, and available MAC generate/verify APIs.

An application authorized to call a MAC-generation API **can still forge valid messages within the authentication policy** even if the key is non-exportable. Therefore, you must also protect **usage permissions**, restrict tenants, purposes, and call rates, and monitor audits.

### 7.4. SHA-3 does not replace envelope encryption

**Envelope encryption** protects data with a **symmetric DEK**, typically AES-GCM, then wraps the DEK under a **KEK** in KMS/HSM. SHA3-256 neither encrypts the DEK nor acts as a wrapping key. HMAC/KMAC can authenticate metadata or protocol messages if designed appropriately, but they do not replace **wrap/unwrap** mechanisms and data encryption.

Nor should a system arbitrarily compute SHA3-256(private key \|\| text) to "generate a DEK." Key derivation must use a **standard KDF** suited to the input secret type, context, length, and security model.

## 8. HMAC/KMAC key lifecycle management

Unlike plain SHA3-256, **HMAC/KMAC requires a secret key**. Consequently, MAC keys must follow a lifecycle similar to other cryptographic keys.

| Stage | Required tasks | Risk if done poorly |
| --- | --- | --- |
| **Generation** | Create high-entropy secrets via CSPRNG/KMS/HSM; choose proper length and supported MAC algorithm. | Weak, guessable keys, or reusing user passwords. |
| **Provisioning** | Assign key ID, version, owner, service/tenant, purpose, and usage policy. | Sharing keys across unrelated tenants, environments, or functions. |
| **Storage** | Use secret store/KMS/HSM; restrict exports, caching, backups, and read permissions. | Secrets leaked in Git, logs, configs, or dumps. |
| **Usage** | Restrict generate/verify MAC rights; use canonical messages, safe tag comparisons, and replay protection. | Abuse of MAC signing API, privilege bypass, or accepting old messages. |
| **Rotation** | Generate new key, publish key ID/version, switch new MAC generation, support time-limited verification of old tags. | System outage or accepting old MACs longer than necessary. |
| **Revocation** | Disable key/version and update verifiers based on incident severity. | Attackers retain ability to generate/submit valid tags. |
| **Destruction** | Inventory systems, caches, copies, and retention periods before deleting key material. | Old tags fail verification despite retention needs, or lingering key remnants remain. |

**Do not reuse the same secret across all purposes** such as HMAC, AES encryption, and business tokens. When multiple keys are needed, use independent keys or a **standard KDF with explicit domain separation**, avoiding secret material reuse across protocols with differing properties.

When rotating a MAC key from **M1** to **M2**, the sender can begin using M2 once the recipient knows M2 and its key ID. During the transition window, the recipient can accept M1 tags for **valid, unexpired messages**. If M1 is compromised, evaluate rejecting M1 earlier, invalidating affected sessions, and accepting the transition cost.

Destroying secret M1 differs from stopping M1 usage for **new MAC generation**; retention and audit plans govern how long historical messages still require M1 verification. For long-term evidentiary proof or public third-party verification, consider **digital signatures** and trusted evidence storage rather than relying on a destroyed shared MAC key.

## 9. Scenario: protecting events between Order Service and Billing Service

Suppose **Order Service** emits order events, and **Billing Service** consumes them for invoicing. Both services belong to a shared trust domain and are provisioned versioned HMAC keys.

1. **Key design:** create key **MAC-ORDERS-v1** via CSPRNG/KMS, restricting usage to the two services—or, when a signing intermediary exists, separating generate and verify permissions as platform capabilities permit.
2. **Data canonicalization:** events contain event ID, order ID, amount, currency, issued-at, expiry, and version. Use an unambiguous canonical format so all parties compute the exact same byte sequence.
3. **Tag generation:** Order Service applies HMAC-SHA3-256, attaches **key ID and algorithm ID** as protocol-bound context, and sends the message with the tag. Never send the secret.
4. **Verification:** Billing Service validates caller, allowed key ID source, pinned configured algorithm, expiration, and whether event ID was already processed; then verifies the MAC before posting to the ledger.
5. **Rotation:** create MAC-ORDERS-v2, pre-distribute to the verifier, and switch the sender to v2. Keep v1 verification active for a published window if policy allows.
6. **Auditing:** log key ID, version, service identity, event ID, timestamp, verification outcome, and rejection reason; never log keys, secret tokens, or sensitive payment info.

**Two limitations to remember:** HMAC does not encrypt the amount or billing info; protecting data in transit requires a transport layer or appropriate encryption. And because **both services know the secret**, an HMAC tag alone cannot publicly prove which service generated the tag if both hold MAC generation permissions. If signer proof is needed, use digital signatures and an appropriate trust model.

## 10. Common mistakes

| Mistake | Impact | Prevention |
| --- | --- | --- |
| Using SHA3-256(message) as a MAC tag | Attackers alter data and recompute the hash. | Use HMAC/KMAC or digital signatures depending on the problem. |
| Hash(secret \|\| message) as a homemade MAC | Hard-to-verify design, potential protocol flaws. | Choose standard HMAC-SHA3/KMAC. |
| Confusing SHA3-256 with Keccak-256 or SHA-256 | Different digests, cross-verification fails. | Pin algorithm names, use test vectors, and verify encoding. |
| Using a digest to prove public key ownership | Might accept a rogue key with a self-generated fingerprint. | Authenticate key source, certificates, or verify fingerprint via trusted channel. |
| Using SHA3-256 directly to store passwords | Lacks memory-hardness/adequate offline guessing resistance. | Use Argon2id, scrypt, or PBKDF2 per password policy. |
| Leaving context fields unauthenticated | Another party can swap key ID, tenant, or algorithm. | Canonicalize and bind metadata; enforce key usage policies. |
| Checking MAC only, without replay protection | Old valid messages can be reprocessed. | Check expiry, event ID, sequence number, and processed state. |
| Printing MAC secrets in logs or hard-coding in source | Key compromise allows forging many messages. | KMS/HSM/secret stores, access limits, audits, and key rotation. |
| Accepting whatever algorithm the client specifies | Can bypass authentication or force inappropriate algorithms. | Pin allowed algorithm list by protocol and key ID. |
| Rotating keys while forgetting verifier services | New tokens/events get rejected or old ones stay trusted too long. | Pre-distribute new keys, plan cutover, and monitor. |
| Sharing the same MAC key across multiple tenants or APIs | An incident in one domain affects others. | Separate keys by tenant, purpose, and environment. |
| Choosing SHA3-512 without protecting the secret | Larger digest size cannot save an exposed secret. | Protect both key material and MAC API call permissions. |

## 11. Self-check questions

1. How many digest bytes does SHA3-256 produce? Why is a digest not ciphertext that can be decrypted?
2. How do preimage, second-preimage, and collision resistance differ?
3. Do **SHA3-256** and **Keccak-256** always give the same digest? Why does domain separation matter?
4. How does SHAKE differ in output characteristics from SHA3-224/256/384/512?
5. If an attacker alters a message and recomputes SHA3-256, is there any way for the recipient to tell using only that digest?
6. Why is HMAC-SHA3-256 or KMAC needed instead of plain SHA3-256 to authenticate messages?
7. Does a valid MAC automatically prevent replay or prove a caller's tenant authorization?
8. When an HMAC key is exposed, what steps must be handled in the key lifecycle?
9. Can SHA-3 replace AES-GCM, digital signatures, and KEKs in envelope encryption?
10. If SHA3-256 is used as a fingerprint, what else is needed to trust that a public key belongs to the real recipient?

**Remember:** **SHA-3** is a strong cryptographic hash family with the **Keccak sponge** construction, comprising fixed-digest variants and flexible-output SHAKE variants. **Unkeyed hashes create fingerprints**, whereas **keyed HMAC/KMAC** authenticates messages under a shared-secret model. Secure systems still require combining symmetric encryption, digital signatures, access control, replay protection, KMS/HSM, and audited key lifecycle management.
