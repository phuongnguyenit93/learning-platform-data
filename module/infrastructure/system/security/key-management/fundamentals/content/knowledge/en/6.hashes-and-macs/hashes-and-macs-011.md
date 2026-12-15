# Preimage resistance: one-way inversion resistance of cryptographic hash functions

> **Chapter:** Hashes and MACs  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

**Preimage resistance** is the property of a **cryptographic hash function** that makes finding a matching input from a **known hash value** computationally infeasible. It is one of the foundations for building integrity verification systems, key derivation functions, message authentication codes, and digital signatures. However, this property is often misunderstood as "having a hash means the original data can never be found," or "using SHA-256 is secure enough for passwords."

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, understanding preimage resistance helps distinguish **unkeyed hash functions** from **secret-keyed MACs**, enabling proper management of the key lifecycle across HMAC, KMS/HSM, digital signatures, and envelope encryption. Secure key management from **generation → provisioning → storage → usage → rotation → revocation → destruction** must accompany the right algorithm choices and threat model.

After this lesson, you will be able to:

- Define **preimage**, **second-preimage**, and **collision resistance** accurately; distinguish the attacker's goal in each case.
- Explain generic attack difficulty for an \(n\)-bit hash function and the impact of digest truncation.
- Distinguish an **algorithm's preimage resistance** from the **predictability of inputs** such as PINs, passwords, and tokens.
- Explain why a plain hash does not automatically provide **authentication**, **data confidentiality**, or **replay protection**.
- Use SHA-256 and HMAC-SHA-256 in Java 17 at an illustrative level; recognize the security limits of the code.
- Connect the protection of **HMAC keys, KDFs, digital signatures**, KMS/HSM, and permission/audit management with preimage resistance.

## 1. Mathematical definition and intuition

A cryptographic hash function accepts variable-length input and returns a fixed-length digest. For a function with an \(n\)-bit output:

\[
H:\{0,1\}^{*}\rightarrow\{0,1\}^{n}
\]

For example, SHA-256 returns **256 bits (32 bytes)** whether the input is a short string or a large file within the algorithm's supported limits.

**The preimage problem:** given a **target digest \(y\)**, find any message \(m\) such that:

\[
H(m)=y.
\]

A hash function is called **preimage-resistant** when an attacker with feasible resources cannot find such an \(m\) with non-negligible probability of success under the corresponding security model.

Two very important details:

1. The attacker only needs to find **any input** yielding the same digest, not necessarily recover the exact original input that was hashed.
2. Because the input domain is larger than the output domain, many inputs **can in principle share the same digest**; a hash function is not keyed encryption that inverts uniquely.

### 1.1. Intuitive example

Suppose a system publishes:

```text
message = "approve-invoice-2026"
digest  = SHA-256(message)

Attacker knows only the digest.
Preimage goal: find any messageCandidate such that
SHA-256(messageCandidate) == digest.
```

With a randomly chosen, high-entropy message and a strong hash function, there is no feasible generic way to reconstruct an input from the digest. However, if the message comes from **a small guessable list**, an attacker simply **tries items in the list**, hashes each, and compares against the known digest. This does not break the SHA-256 algorithm.

## 2. Distinguishing three security properties of hash functions

Three seemingly similar problems have different goals. Let \(H\) be a cryptographic hash function:

| Property | What is the attacker given or allowed to choose? | Goal |
|---|---|---|
| **Preimage resistance** | A target digest \(y\) | Find **any** \(m\) such that \(H(m)=y\) |
| **Second-preimage resistance** | A **fixed** message \(m_1\) | Find \(m_2\ne m_1\) such that \(H(m_2)=H(m_1)\) |
| **Collision resistance** | Freedom to choose **both messages** | Find \(m_1\ne m_2\) such that \(H(m_1)=H(m_2)\) |

### 2.1. Why does this ordering matter?

**Preimage:** suppose the verifier holds a fixed target digest; the attacker wants to find corresponding data.

**Second preimage:** given a valid document and its digest; the attacker wants to craft a different document that still shares that same digest.

**Collision:** the attacker proactively builds two distinct documents with the same digest, potentially getting the system to sign or trust the benign one and then swapping in the malicious one. Because the attacker chooses both sides, the collision problem in the generic model is typically far easier than preimage.

```mermaid
flowchart TD
    Y["Fixed digest y"] --> PRE["Preimage: find m such that H(m)=y"]
    M1["Fixed m1"] --> SEC["Second preimage: find m2 != m1 and H(m2)=H(m1)"]
    FREE["Free to pick m1 and m2"] --> COL["Collision: find two distinct messages with same digest"]
```

Do not infer that an algorithm with a **collision attack** automatically has a **preimage attack** of the same complexity. For example, practical collision attacks on SHA-1 are a major reason SHA-1 is unsuitable for many new signature applications; that does not mean every SHA-1 digest can be easily inverted. For new designs, choose suitable modern hash families such as SHA-256/SHA-384/SHA-512 or SHA-3 per standards and system requirements.

## 3. Attack difficulty: why does digest size matter?

For an ideal hash function with an \(n\)-bit digest, well-distributed outputs, and targets chosen under the generic model, standard benchmarks are:

| Generic attack type | Expected work order of magnitude | For 256-bit digest |
|---|---|---|
| **Preimage** | \(O(2^n)\) trials | Around \(2^{256}\) |
| **Second preimage** | \(O(2^n)\) in normal generic cases | Around \(2^{256}\) |
| **Collision** (birthday attack) | \(O(2^{n/2})\) | Around \(2^{128}\) |

These are **theoretical/generic complexity benchmarks**, not promises of real-world speed or absolute guarantees across all message lengths, algorithm structures, and attack variants. Some hash families have special second-preimage cases for extremely long messages or analytical conditions differing from the ideal model.

### 3.1. Illustrating the gap between preimage and collision

- **Preimage**: must match **one specific target** out of \(2^n\) possible outputs.
- **Collision**: can test many messages and only needs **any two outputs to match**. Due to the birthday effect, this can occur after roughly \(2^{n/2}\) samples.

Therefore, for SHA-256, do not say "256 bits means every property has 256-bit security": **generic collision resistance** corresponds to roughly **128 bits**, whereas **preimage** in the ideal model is roughly **256 bits**.

### 3.2. Truncating digests changes security levels

Suppose an application stores only the **first 64 bits** of SHA-256 as a matching code:

\[
H_{64}(m)=\operatorname{Truncate}_{64}(\operatorname{SHA256}(m)).
\]

When evaluating the truncated 64-bit output, generic benchmarks are **preimage around \(2^{64}\)** and **collision around \(2^{32}\)**, rather than the full 256-bit digest level. For truncated MACs, tag guessing also depends on trial counts, query limits, rejection policies, and specific designs.

Never take a few bytes of a SHA-256 digest and assume every security goal retains SHA-256's full strength.

## 4. Preimage resistance does not mean inputs are hard to guess

This is the single largest source of errors when storing authentication data.

**SHA-256 may strongly resist generic preimage attacks**, yet if the input is a **4-digit PIN**, an attacker only has to check at most **10,000 possibilities**. They do not need any mathematical flaw in SHA-256.

Example:

```text
System stores: SHA-256("0427")
Attacker obtains stored digest.

for pin in "0000" .. "9999":
    if SHA-256(pin) == storedDigest:
        print("Found candidate:", pin)
        break

=> Every possibility in the 10,000-PIN space can be checked rapidly.
```

A hash does not increase the inherent entropy of its input. If inputs come from a small dictionary, common names, predictable patterns, or weak passwords, sequential guessing remains feasible.

### 4.1. Three layers to distinguish

| Security layer | Question | Control |
|---|---|---|
| **Hash strength** | Can generic preimages be found much faster than brute force? | Modern cryptographic algorithm, adequate digest size |
| **Input entropy** | Can an attacker guess from a small set? | Strong passwords, secrets/tokens from CSPRNG, and provisioning policy |
| **Cost per guess** | If digests leak, can an attacker test billions of candidates per second? | Dedicated password hashing/KDF, salts, and proper cost parameters |

**Hashing a random 256-bit token** to store a verification value behaves very differently from **hashing a user-chosen password**. High-entropy tokens make preimage guessing infeasible; weak passwords do not "gain entropy" from SHA-256.

## 5. Password hashing: why not use plain SHA-256?

For user-chosen passwords, adversaries can steal the digest database and test candidates **offline** without hitting login rate limits. SHA-256 is engineered to run fast, making it inappropriate for password storage.

Use a dedicated **password hashing** function, such as **Argon2id** with memory, time, and parallelism parameters chosen for the environment, or an ecosystem- and policy-approved algorithm/mode (e.g., scrypt, bcrypt, PBKDF2 with safe parameters).

Conceptual flow:

```text
Registration:
    salt = CSPRNG.randomSalt()             // Unique salt per password
    verifier = Argon2id(password, salt, costParameters)
    database.save(salt, costParameters, verifier)

Login:
    stored = database.load(userId)
    candidate = Argon2id(passwordInput,
                         stored.salt,
                         stored.costParameters)
    accept = constantTimeCompare(candidate, stored.verifier)
```

**Salts** are typically stored publicly alongside the verifier. Per-password salts undermine precomputation/rainbow tables and prevent identical passwords from producing identical verifiers when parameters match. Salts **do not replace** password hashing cost, nor need to stay secret like keys. A **pepper**, if used, is a **system-wide secret** managed in a secrets manager/KMS/HSM per deployment architecture, separate from the verifier database.

Never put plaintext passwords in logs, and never invent "iterated SHA-256 a few times" when standard password hashing libraries exist. Cost parameters must be benchmarked on real hardware and upgraded as needed, paired with online login attempt limits.

### 5.1. Preimage resistance does not protect source data from dictionary guessing

Even when a digest cannot be mathematically inverted, attackers can **guess inputs and hash to compare**. That is why you must ask "how much entropy does the input have?" before claiming publishing a digest is safe.

An email address, phone number, or predictable customer code can also be identified by comparing hashes against candidate lists. Hashing sensitive identifiers **does not automatically make them anonymous data**; linkability/re-identification and access models must be analyzed.

## 6. Hashes are not encryption, MACs, or digital signatures

| Mechanism | Uses a secret key? | Primary goal | What it does not guarantee on its own |
|---|---|---|---|
| **SHA-256/SHA-3 hash** | No | Digest for comparison/change detection, cryptographic building block | Does not provide origin authentication, does not encrypt content |
| **AES-GCM** | Yes, symmetric key | Confidentiality and integrity/authentication under a shared key | Does not prove individual sender identity across multiple key holders; does not stop replay |
| **HMAC-SHA-256** | Yes, secret HMAC key | Message authentication/integrity among key holders | Does not create public signatures/non-repudiation; does not encrypt content |
| **Digital signature** (Ed25519, RSA-PSS, ECDSA) | Private key to sign, public key to verify | Authentication and integrity verifiable with a trusted public key | Does not keep plaintext confidential; trust and key/cert lifecycle still required |

**Hashing is not encryption:** there is no "decrypt SHA-256." When original content must be recovered, use **encryption** with proper keys and metadata. When verifying whether a third party modified an object, comparing against a hash fetched from **the same untrusted store** is usually insufficient: an attacker can alter both data and digest.

For example, downloading a file and a SHA-256 string from **the same compromised server**: if the attacker modifies both the file and the hash string, comparison still passes. Digests must be delivered via a **trusted channel** or **signed/MACed** in a secure design when defending against intentional tampering.

## 7. Relationship between preimage, second-preimage, and digital signatures

In many signature mechanisms, messages are hashed beforehand or processed internally with a hash function by the signature algorithm. Document signing systems must care about multiple hash properties, not only preimage resistance:

- **Second-preimage resistance** helps prevent replacing a known document with another document sharing the same digest.
- **Collision resistance** helps prevent attackers from proactively crafting two documents with the same digest before obtaining a signature on one.
- **Preimage resistance** plays a role in certain cryptographic constructions and does not by itself imply security of the whole signature.

**Digital signatures also require secure signature algorithms, purpose-bound keys, public keys bound to trusted identities, and complete format/message checks.** You cannot conclude "SHA-256 resists preimages, so the signing protocol is safe" while ignoring collisions, signing schemes, key management, or public-key substitution.

## 8. Java 17 example: SHA-256 and digest checking

In Java 17, `MessageDigest` provides hash functions; **SHA-256 is unkeyed**:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class Sha256Demo {
    static byte[] sha256(String input) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        return md.digest(input.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        byte[] digest = sha256("approve-invoice-2026");
        System.out.println(HexFormat.of().formatHex(digest));
        System.out.println("Digest bits: " + digest.length * 8);
    }
}
```

The code only shows how to **compute a digest**. You cannot infer input "unguessability" solely from a 256-bit digest length. When comparing two secret digests or MACs, select a comparison function with appropriate timing characteristics; for public file SHA-256 values, normal byte comparisons depend on the threat model.

### 8.1. Illustrating the difference between preimage and dictionary guessing

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Locale;

public final class SmallSearchSpaceDemo {
    private static byte[] hash(String value) throws Exception {
        return MessageDigest.getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        // Demo target: a very low-entropy 4-digit PIN.
        byte[] target = hash("0427");

        for (int candidate = 0; candidate < 10_000; candidate++) {
            String guess = String.format(Locale.ROOT, "%04d", candidate);
            if (MessageDigest.isEqual(target, hash(guess))) {
                System.out.println("Found candidate: " + guess);
                break;
            }
        }
    }
}
```

This example uses fake data to illustrate a **tiny candidate domain**, not an attack breaking SHA-256. Never store `SHA-256(password)` for real passwords; use standard password hashing such as Argon2id/PBKDF2 with proper parameters.

## 9. How do preimage resistance and HMAC relate?

**HMAC** (*hash-based message authentication code*) is a way to construct a **secret-keyed MAC** from a cryptographic hash function. For example, **HMAC-SHA-256** uses SHA-256 internally, yet its primary goal is generating an **authentication tag** that parties lacking the key cannot easily forge.

Unlike a plain hash:

```text
Hash:
  digest = SHA-256(message)          // Anyone can compute

HMAC:
  tag    = HMAC-SHA256(key, message) // Requires knowing the secret key
  valid  = verifyHmac(key, message, tag)
```

Even when the message and tag are public, an adversary should not be able to forge a valid tag for **a new message** with significant probability if HMAC is properly configured and the key stays secret.

### 9.1. Preimage resistance does not equal MAC unforgeability

This is an essential distinction:

| Property | Subject | Security question |
|---|---|---|
| **Preimage resistance** | Unkeyed hash function \(H\) | Given \(y\), can one find \(m\) such that \(H(m)=y\)? |
| **MAC unforgeability** | MAC mechanism with key \(K\) | Without knowing \(K\), can one create an accepted tag for a new message? |
| **Key recovery resistance** | Keyed mechanism | From known messages/tags, can one recover \(K\) or enough information to forge? |

SHA-256's preimage resistance **does not prove** that every formula prepending a key becomes a safe MAC. For example, the homemade construction `SHA-256(secretKey || message)` suffers **length-extension** risks under conditions matching SHA-256's Merkle–Damgård structure: an attacker can extend a MACed message of this form and compute the corresponding value without knowing the key if the protocol handles extended messages exploitably.

**HMAC-SHA-256** is standardized to avoid such issues and has its own security analysis. Use standard HMAC or AEAD-integrated MACs instead of inventing formulas like `hash(key + message)`.

### 9.2. HMAC does not encrypt and does not create public digital signatures

A MACed message can still be plaintext. HMAC only helps parties knowing the same key verify **integrity and shared-key authenticity**. Because verifiers also hold the key, they could generate valid tags themselves: HMAC **does not provide signature proof independently verifiable via public keys** like Ed25519, ECDSA, or RSA-PSS.

If multiple partners must verify webhooks independently, sharing one HMAC key across many places increases exposure risk. Use **per-partner HMAC keys** or digital signatures with securely distributed public keys when the model fits.

## 10. Java 17 example: HMAC-SHA-256 and tag verification

The example below highlights the difference between **SHA-256 that anyone can compute** and **HMAC requiring a secret key**. The HMAC key is generated via CSPRNG and the code uses `Mac` built into JCA:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256Demo {
    private static final String ALGORITHM = "HmacSHA256";

    private static byte[] calculateTag(byte[] key, byte[] message)
            throws Exception {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(key, ALGORITHM));
        return mac.doFinal(message);
    }

    public static void main(String[] args) throws Exception {
        byte[] key = new byte[32]; // 256-bit HMAC key for demo
        new SecureRandom().nextBytes(key);

        byte[] message = "webhook:v1|order=42|paid=true"
                .getBytes(StandardCharsets.UTF_8);
        byte[] tag = calculateTag(key, message);

        // Verifier uses the same secret key.
        byte[] expectedTag = calculateTag(key, message);
        boolean valid = MessageDigest.isEqual(tag, expectedTag);

        byte[] changed = "webhook:v1|order=42|paid=false"
                .getBytes(StandardCharsets.UTF_8);
        byte[] changedTag = calculateTag(key, changed);
        boolean tamperedAccepted =
                MessageDigest.isEqual(tag, changedTag);

        System.out.println("Tag valid: " + valid);
        System.out.println("Old tag accepts modified data: "
                + tamperedAccepted);

        // Can overwrite app-held array, though provider may still
        // hold copies of the key in memory.
        Arrays.fill(key, (byte) 0);
    }
}
```

Expected result: the tag for the original message is accepted; that tag is **invalid** for the modified message with overwhelming probability.

**Implementation limits and notes:**

1. Issuer and verifier must use the **exact same message bytes**, encoding standard, algorithm, key version, and tag length. JSON serialized with different field orders produces a different tag even if business logic treats them as identical objects.
2. `MessageDigest.isEqual` reduces certain timing-comparison risks; still validate tag length/format and design anti-timing protections application-wide.
3. This demo **has no replay protection**. An attacker resending the intact valid message and tag still passes MAC verification. For real webhooks, enforce **timestamps, nonces/message IDs, TTLs, and processed state** in the verifier, binding those fields inside MACed content.
4. Long-lived HMAC keys need key IDs, access controls, rotation, and proper storage. Never hard-code keys or let keys enter logs, source repositories, or container images.
5. `Mac` must not be shared unconditionally across threads as an immutable object; instantiate per operation or use proper thread safety. This code is illustrative, not a production authentication framework.
6. Zeroing a `byte[]` does not guarantee clearing all copies of the key inside the provider/JVM. Minimize key residency duration and copy counts as much as possible.

## 11. Can an HMAC tag be guessed?

Even with a strong MAC, a party lacking the key can still **guess random tags** and test them. With an ideal \(t\)-bit tag, the probability of guessing right in **one independent trial** is around \(2^{-t}\), before factoring in mechanism limits and trial counts.

If a system keeps only the **first 32 bits** of HMAC-SHA-256 to save bandwidth, an attacker has roughly \(2^{-32}\) success probability per guess in an ideal model, and many trials escalate risk. Never equate "HMAC uses SHA-256" with "a 32-bit tag still has 256-bit security."

Choose tag lengths per **standards/protocols and threat models**, while enforcing attempt limits, monitoring verification errors, and blocking brute force where appropriate. Some protocols define valid tag truncation alongside bounded key lifetimes; never chop tags arbitrarily.

### 11.1. Anti-forgery does not equal anti-replay

Suppose an adversary cannot forge new tags yet captures:

```text
message = "transfer|order=42|amount=100000"
tag = HMAC(key, message)
```

Resending the **exact same message and tag** remains valid under HMAC. A **replay protection** layer is needed to block duplicate execution. This is a protocol/application issue, not a lack of preimage resistance in SHA-256.

## 12. How does HMAC key management differ from hash management?

Plain SHA-256 hashing has no **secret key** to store, distribute, or rotate. **HMAC has a key**, so its lifecycle and protection policies mirror other symmetric keys.

| Stage | Unkeyed SHA-256 | Keyed HMAC-SHA-256 |
|---|---|---|
| **Generation** | Choose algorithm, input/encoding, and digest length | Generate high-entropy random key via CSPRNG/KMS/HSM; define usage scope |
| **Provisioning** | No key distribution | Grant GenerateMac/VerifyMac permissions or distribute key per trust model |
| **Storage** | Data/digests and metadata only | Protect HMAC key in KMS/HSM or controlled secret store |
| **Usage** | Any party computes digest from same input | Only parties with key/right API permissions create/verify tags |
| **Rotation** | Switch digest algorithm/format when needed | Create new key version, transition creators and verifiers per plan |
| **Revocation** | No key to revoke | Revoke API permissions, disable key version, or stop accepting old tags |
| **Destruction** | Delete digests per data policy | Destroy key only after historical verification needs and retention end |

### 12.1. Generating keys with sufficient entropy

For HMAC-SHA-256, a **32-byte** random key is a common practical choice when strong protection is required. Never take a weak user password as an HMAC key assuming SHA-256 will protect the key on its own. When the initial input is only a password, apply a KDF matching the entropy and purpose.

**Separate keys by purpose, application, and environment**: a webhook key must not double as a session-derivation key or another tenant's key. Reusing one key across too many contexts widens blast radius on compromise.

### 12.2. Non-exportable HMAC keys and KMS/HSM

Some KMS/HSM systems support **GenerateMac/VerifyMac** operations or equivalent MAC functionality using keys protected inside the service boundary, depending on product and key type. When supported by the API, workloads can **request MAC generation/verification without receiving raw HMAC key bytes**.

If a service fetches the raw key and computes HMAC locally, the key resides in that process's memory. If the workload is compromised, adversaries can copy the key and use it **outside** KMS. Distinguish clearly between **API-call permissions** and **key-material read permissions**.

**Non-exportable** does not mean unabusable: an attacker holding an IAM identity with `GenerateMac` permission can still ask the service to create unauthorized tags. IAM/key policies, business authorization, and usage-count auditing remain critical.

### 12.3. Separating roles of issuer and verifier

If two partners compute/check HMACs locally using the same key, both hold the secret and both can generate tags. When the verifier must **be unable to sign on the issuer's behalf**, consider **asymmetric digital signatures**: issuer holds the private key, verifier only needs a trusted public key.

If KMS/HSM APIs separate **GenerateMac** and **VerifyMac** rights, the two operations can be granted separately to workloads within the same trust zone; exact guarantees depend on key exportability and provider execution paths.

## 13. KDFs, HKDF, and the limits of preimage resistance

A **Key Derivation Function (KDF)** creates new keys or secrets from input key material and context. A common example is **HKDF**, typically using HMAC in two steps: **Extract** and **Expand**.

```text
input key material --HKDF-Extract(salt)--> pseudorandom key
pseudorandom key --HKDF-Expand(info, length)--> derived key
```

- HKDF's **salt** can usually be public; **info/context** separates keys by application, purpose, transmission direction, or version.
- HKDF produces output suitable for key derivation **when input has adequate entropy** and is properly designed, but **does not increase entropy** of weak passwords.
- **HKDF is not a password hashing KDF** engineered to slow offline password guessing; handling passwords normally requires Argon2id/scrypt/PBKDF2 with proper cost beforehand or per verified architectures.
- Derived keys must carry explicit **purposes and lifecycles**: AES-GCM encryption keys need nonce management; HMAC keys need MAC-creation access controls; DEKs/KEKs need recovery and rotation plans.

Knowing the underlying hash function is preimage-resistant is **not enough** to conclude a key-derivation flow is secure if input entropy is low, domain separation is missing, or intermediate material leaks.

## 14. Combining hashes, MACs, digital signatures, and envelope encryption

A data-management platform often addresses **three distinct needs**: authenticating who created a message, keeping data confidential, and managing keys used for those operations.

```mermaid
flowchart TD
    MSG["Message or data"] --> HASH["SHA-256: compute digest"]
    MSG --> MAC["HMAC-SHA-256: create tag with MAC key"]
    MSG --> AEAD["AES-GCM: encrypt with DEK"]
    HASH --> SIGN["Private key signs via KMS/HSM or signer"]
    MACKEY["HMAC key/GenerateMac in KMS-HSM"] --> MAC
    DEK["Symmetric DEK"] --> AEAD
    KEK["KEK in KMS/HSM"] --> WRAP["Wrap DEK"]
    DEK --> WRAP
    AEAD --> STORE["Store ciphertext, nonce, tag"]
    WRAP --> STORE
    SIGN --> VERIFY["Trusted public key to verify"]
```

The diagram depicts **design options**, not an implication that every system must simultaneously apply HMAC, digital signatures, and encryption to every message. Pick tools per need:

- **SHA-256**: data fingerprint/digest, integrity checking when digest comes from a trusted channel; commonly an internal building block of signatures/KDFs/MACs.
- **HMAC**: parties share a secret key to authenticate messages; fits webhooks and service-to-service links with clear key-sharing models.
- **Digital signatures**: one side holds a private key, many sides verify via public keys; fits public verification and split signer/verifier roles.
- **AES-GCM/envelope encryption**: protects **data confidentiality and integrity**, using DEKs for data and KEKs to protect DEKs.

Never encrypt data with SHA-256. Never treat a plaintext digest as "ciphertext." Never use an HMAC key as a DEK or a signing key as an AES key. Every key must have managed **purpose, algorithm, permissions, cryptoperiod, and auditing**.

## 15. Practical scenario: authenticating payment webhooks

Suppose a payment system sends webhooks to `orders-service`. Both parties share an **HMAC key** for a specific partner, rotated by version.

Design flow:

1. Sender and receiver agree on **HMAC-SHA-256**, encoding standard, canonical message format, how `keyId` is attached, timestamps, and message IDs.
2. Sender constructs the properly formatted message, computes HMAC with the active key, and transmits message and tag over HTTPS.
3. Receiver locates the key from a **keyId bound to a trusted partner**, checks timestamp/TTL, recomputes HMAC over the **exact raw bytes received**, and compares tags safely.
4. Receiver checks **message ID is unseen** or within replay window before executing business mutations, and verifies order/transaction states.
5. Verification outcomes are logged with metadata: partner, keyId, request ID, timestamp, status. Never log raw HMAC keys, tokens, or plaintext credentials.

Illustrative MACed data layout:

```text
stringToAuthenticate =
    "webhook:v1" + "\n" +
    partnerId + "\n" +
    keyId + "\n" +
    timestamp + "\n" +
    messageId + "\n" +
    rawBodyBytes

tag = HMAC-SHA256(partnerKey, canonicalBytes)
```

This is **pseudocode for message layout**; real implementations must explicitly specify byte encoding, field lengths/ordering, and delimiters to prevent ambiguity. For raw bodies, never run arbitrary JSON conversions that alter bytes between sides. Key IDs are key-selection parameters, **not standalone proof of a valid sender**; pick only from pre-configured key/partner catalogs.

During rotation, the sender switches to the new key; the receiver can temporarily accept the **old version for a short controlled window** to handle in-flight messages. When a key is compromised, stop trusting the old key based on risk rather than waiting out a grace period. **HMAC does not prevent replays on its own** even with a 256-bit tag.

## 16. Common incidents and response

| Incident | Assets at risk | Priority actions |
|---|---|---|
| Database leaks verifiers created with SHA-256 of 4-digit PINs | Weak PINs can be guessed offline | Block access, scope impact, force PIN/credential changes, migrate to proper password hashing |
| SHA-256 digests of low-entropy data published | Contents can be deduced via dictionary | Review security model, restrict digest publication, or use keyed mechanisms where appropriate |
| HMAC key written to logs/repositories | Anyone with key can forge valid MACs | Revoke/rotate key, purge copies, rotate configs, and audit for forged tags |
| IAM role with `GenerateMac` permission compromised | Unauthorized MACs forged despite non-exportable key | Revoke sessions/grants, inspect MAC audits, isolate workload; rotate key if risk warrants |
| HMAC tag truncated down to a few bytes | Raises tag-guessing risk across repeated trials | Enforce standard length, rate limit attempts, update protocol/tag version as needed |
| Receiver accepts duplicate webhooks | Transactions processed twice despite valid MAC | Replay windows, message IDs, processed-state tracking, idempotency |
| Matching SHA-256 fetched only from same untrusted source | Adversary alters both data and digest together | Deliver digests via trusted channel or signature/MAC |
| Collision-weak hash algorithm used for new signatures | Risk of altering signed messages via applicable attacks | Migrate to accepted hash/scheme and evaluate historical signatures |

**Note on revocation:** deleting a key from a secret store or updating IAM does not strip an attacker who already copied the HMAC key of the **ability to compute MACs**. Rotate the key and configure verifiers to stop trusting tags made under the old key per risk level. Conversely, **destroying MAC verification keys too early** can make retained messages/records unverifiable.

## 17. Anti-patterns to avoid

| Anti-pattern | Why it is wrong | Remediation |
|---|---|---|
| "SHA-256 is irreversible so store passwords with SHA-256" | Weak passwords still get cracked rapidly via dictionaries | Salted, costed password hashing like Argon2id |
| "Hashing an email guarantees anonymity" | Emails occupy an enumerable/linkable value space | Analyze re-identification, minimize data, or apply appropriate protections |
| Building custom MAC via `SHA256(key \|\| message)` | Lacks standard MAC guarantees and can suffer length extension | Use HMAC or standardized MACs |
| Sharing one HMAC key across all partners, tenants, environments | One leak creates broad blast radius | Separate keys by purpose/partner, versions, and permissions |
| Logging HMAC keys or tokens for debugging | Logs become a key/credential leak vector | Log metadata, restrict access, and protect logs |
| Returning overly informative tag-comparison errors | Gives signals to attackers, timing/side-channel risk | Safe tag comparison, generic errors, and rate limiting |
| Granting every service GenerateMac on all KMS keys | Compromised workload can forge unauthorized tags | Least privilege by principal, key ID, action |
| Reading client-sent `kid` and fetching arbitrary keys off the internet | Attacker controls trusted key source | Controlled keyId–partner map, trust allowlist |
| Truncating digests/tags too short while claiming 256-bit security | Guessing/collision resistance scales with actual kept bits | Evaluate tag/digest length per threat model |
| Using HMAC to "encrypt" data | MAC does not hide plaintext | AEAD such as AES-GCM when confidentiality is needed |
| Using digests alone to verify files from a compromised source | Attacker alters both file and hash | Digital signatures/MAC or independent trusted digest source |
| Using HMAC without replay protection | Valid old tags can be resent | Timestamps, nonces/message IDs, replay windows, and business checks |

## 18. Checklist when designing hashes or MACs

1. **What is the goal?** Digest lookup, change detection, message authentication, password storage, or data confidentiality? Pick hash, HMAC, password KDF, signature, or encryption for the right job.
2. **Do inputs have enough entropy?** Random tokens differ completely from human-chosen passwords/PINs; never use preimage resistance to hide tiny value domains.
3. **Which algorithm?** Choosing modern standard-compliant hashes/MACs, avoiding homemade formulas and overly truncated tags/digests?
4. **How are messages represented?** Canonical encoding, field lengths, domain separation, and identical input bytes between signer/verifier?
5. **Is there a secret key?** If using HMAC, is the key generated from CSPRNG/KMS, where is it stored, and who can read it or call GenerateMac/VerifyMac?
6. **Is key scope constrained?** Separating keys by partner, tenant, purpose, and environment; avoiding one key serving too many roles?
7. **How are keys rotated?** Key IDs/versions, grace periods when appropriate, compromise revocation strategy, and historical verification support?
8. **Is replay controlled?** Valid HMAC/tags are not enough; timestamps, message IDs, replay windows, or idempotency?
9. **Is verification protected?** Safe tag comparison, rate limiting, no key or data leaks via logs/errors?
10. **Is auditing complete?** Recording workload identity, key ID, action, status, and administrative events without logging raw keys/passwords/tokens?
11. **Does it align with encryption and signatures?** Using AEAD for confidentiality, signatures for public verification, and KMS/HSM plus envelope encryption to protect DEKs?
12. **Are incident scenarios tested?** Testing leaked HMAC keys, lingering old verifiers, leaked low-entropy digests, and compromised IAM accounts abusing KMS?

## 19. Self-check questions

**1. Preimage resistance says SHA-256 is absolutely impossible to invert, right?**  
No. This property describes the **computational difficulty** of finding an input for a given digest. It does not imply absolute impossibility or protect low-entropy inputs.

**2. Do preimage and collision have the same generic difficulty for a 256-bit digest?**  
No. In an ideal model, preimage takes roughly \(2^{256}\) trials, whereas collision via the birthday effect takes roughly \(2^{128}\).

**3. Is SHA-256(password) appropriate for storing passwords?**  
No. Plain SHA-256 is far too fast against offline password guessing. Use dedicated password hashing with salts and appropriate cost parameters.

**4. Can SHA-256(message) serve as a signature authenticating the sender?**  
No. Anyone knowing the message can compute the hash. Requires HMAC with a secret key or a digital signature with a private key and trusted public key.

**5. Does HMAC-SHA-256 keep webhook plaintext confidential?**  
No. HMAC only authenticates/detects tampering; hiding content requires proper encryption such as TLS for transit or AEAD for stored/payload encryption.

**6. If an HMAC key is non-exportable inside an HSM, can tags never be forged?**  
No. A compromised account holding `GenerateMac` permission can still request unauthorized tags. IAM, business controls, auditing, and incident response remain necessary.

**7. Why isn't HMAC alone enough to block duplicate webhooks?**  
Because valid messages and tags can be replayed intact; freshness and processed-state checks are required alongside MAC verification.

**8. When rotating an HMAC key, should the old key always be destroyed immediately?**  
It depends on policy and historical verification needs. Normal rotation may require a controlled transition window; on compromise, evaluate dropping trust in the old key faster. Neither retain old keys indefinitely nor destroy them before identifying valid dependencies.

## 20. Key takeaways

**Preimage resistance** means it is hard to find any input yielding a known target digest; it **differs** from **second-preimage resistance** and **collision resistance**. For an ideal \(n\)-bit hash, generic bounds are roughly \(2^n\), \(2^n\), and \(2^{n/2}\) respectively, yet **real input entropy** and system design can make guessing data vastly easier.

Never treat SHA-256 as encryption, complete password hashing, or principal-bound message authentication. **HMAC** adds a **secret key** for authentication, while **digital signatures** use private/public keys for public verification; **AES-GCM/envelope encryption** protects data requiring confidentiality. When using HMAC, manage keys via CSPRNG, KMS/HSM where appropriate, access control, purpose separation, auditing, rotation, and revocation. Connecting hash properties accurately with the **cryptographic key lifecycle** produces systems that are both algorithmically sound and operationally resilient.
