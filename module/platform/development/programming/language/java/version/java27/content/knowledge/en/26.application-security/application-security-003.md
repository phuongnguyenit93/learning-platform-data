# MessageDigest, MAC, Digital Signatures, and Their Intended Uses

In Java 27, three API groups that frequently appear in data security are **`MessageDigest`**, **`Mac`**, and **`Signature`**. All of them process bytes and produce an output related to message contents, yet they solve **three different problems**:

- **Hash (message digest):** produces a fingerprint of data without using a secret key.
- **MAC (Message Authentication Code):** uses a **shared secret key** to verify integrity and confirm that the sender possesses the key.
- **Digital signature:** the signer uses a **private key** and the verifier uses a **public key**; suited for cases where multiple parties need to verify content without holding the signing key.

Confusing them can lead a system to accept tampered data, store passwords insecurely, or treat a signature from an untrusted key as proof of identity. This lesson belongs to the **Java Application Security** chapter, module **JAVA_VERSION_JAVA27 — Java 27 and related concepts**. The content uses algorithms and APIs that remain appropriate in Java SE 27, preferring **SHA-256**, **HmacSHA256**, and **Ed25519**, and avoiding hash algorithms no longer suitable for new security applications such as MD5 or SHA-1.

After this lesson, you will know how to choose a mechanism based on the *threat model*, use JCA/JCE properly, generate and verify cryptographic values, handle bytes and keys safely, prevent replay, and distinguish integrity and authentication from encryption.

## 1. Choose the Right Tool Before Writing Code

| Scenario | Appropriate Tool | What Does the Verifier Need? | Key Limitation |
|---|---|---|---|
| Comparing a file against a **digest obtained from a trusted source** | `MessageDigest`, e.g., `SHA-256` | Trusted reference digest | Does not itself authenticate the source providing the digest |
| Authenticating a webhook between **two systems sharing a secret** | `Mac` with `HmacSHA256` | Same secret key | Any party holding the secret can also create a MAC |
| Distributing software packages for many parties to verify | `Signature` with `Ed25519` or compatible signature option | **Authenticated** public key | Does not prove identity without trust in the public key |
| Protecting content from being read by others | AEAD encryption such as AES-GCM | Valid decryption key | Hashes, MACs, and signatures **do not encrypt** content |
| Storing passwords for login | Dedicated password hashing such as **Argon2id** | Salt, parameters, and verifier | Do not use raw SHA-256 or plain HMAC instead of password hashing |

Decision diagram:

```mermaid
flowchart TD
    A["Primary goal?"] --> B{"Only need a data fingerprint?"}
    B -->|Yes| C["MessageDigest: SHA-256"]
    B -->|No| D{"Do parties share a secret key?"}
    D -->|Yes| E["Mac: HmacSHA256"]
    D -->|No| F{"One signer, many verifiers?"}
    F -->|Yes| G["Signature: Ed25519 / RSA-PSS"]
    F -->|No| H["Re-evaluate threat model and protocol"]
```

An application may need **multiple protection layers** at once: TLS protects transport, HMAC authenticates a webhook, and anti-replay defenses stop resending valid requests. No single hash operation replaces an entire security architecture.

## 2. JCA/JCE Architecture and Algorithm Names

The Java Cryptography Architecture (JCA) provides high-level APIs allowing applications to use a **cryptographic provider**. The Java Cryptography Extension (JCE) supplies additional services, including `javax.crypto.Mac` and `javax.crypto.Cipher`.

| API | Package | Role |
|---|---|---|
| `MessageDigest` | `java.security` | Hash a byte sequence |
| `Mac` | `javax.crypto` | Generate and verify a MAC based on a secret |
| `Signature` | `java.security` | Sign with private key, verify with public key |
| `KeyGenerator` | `javax.crypto` | Generate secret keys for symmetric/MAC algorithms |
| `KeyPairGenerator` | `java.security` | Generate private/public key pairs |
| `SecureRandom` | `java.security` | Generate cryptographically appropriate random values |
| `KeyStore` | `java.security` | API to store/access keys and certificates per provider/format |

Factories typically follow `getInstance("AlgorithmName")`:

```java
import java.security.MessageDigest;
import java.security.Signature;
import javax.crypto.Mac;

MessageDigest digest = MessageDigest.getInstance("SHA-256");
Mac mac = Mac.getInstance("HmacSHA256");
Signature signature = Signature.getInstance("Ed25519");
```

Algorithm names must match those supported by the JDK/provider. If no matching implementation exists, `getInstance(...)` throws `NoSuchAlgorithmException`. Never invent your own encryption or hash algorithm using XOR, string concatenation, or a homemade formula.

Per Oracle guidance, ordinary applications **do not need to hardcode provider names** such as `"SunJCE"` in `getInstance`. Provider configurations, security policies, and hardware modules can differ across environments; test the actual deployment on the target JDK.

## 3. Hashing with `MessageDigest`: A Fingerprint Without a Secret

A cryptographic hash function takes variable-length input and produces fixed-size output. SHA-256 produces a **256-bit = 32-byte** digest.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

byte[] message = "Java 27".getBytes(StandardCharsets.UTF_8);
byte[] hash = MessageDigest.getInstance("SHA-256").digest(message);

System.out.println(hash.length);                     // 32.
System.out.println(HexFormat.of().formatHex(hash));   // 64-character hex string.
```

Properties to understand:

- The **exact same byte sequence** and same algorithm produce the same digest.
- Changing even a single byte typically produces a very different digest, yet the digest **carries no information about who created it**.
- Digests have finite length, so **collisions exist mathematically**; security relies on it being computationally infeasible to find collisions for suitable modern algorithms.
- Hashing is not encryption. There is no “decrypt SHA-256” operation to recover the original data.
- If the input comes from a small predictable set, an attacker can **hash each candidate and compare**; being one-way does not prevent weak inputs from being guessed.

SHA-256 is a common choice for data fingerprints. SHA-384, SHA-512, or SHA-3 may fit specific compatibility/standards needs; do not choose MD5 or SHA-1 for **collision resistance** in new security systems.

### 3.1. `update(...)` Followed by `digest()`

You do not need to keep large content entirely in memory. You can feed chunks incrementally:

```java
MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
sha256.update("Java ".getBytes(StandardCharsets.UTF_8));
sha256.update("27".getBytes(StandardCharsets.UTF_8));

byte[] result = sha256.digest();
```

The result matches hashing a single byte array containing `"Java 27"` because the chunks were supplied **in the same order**.

After `digest()`, the `MessageDigest` object is **reset** to its initial state per the API. However, do not share an instance mid-update across multiple threads; their calls can interleave data. The simplest approach is creating a **separate instance per calculation** or managing lifecycle explicitly.

## 4. When Is Plain Hashing Not Enough?

Suppose a server publishes a file alongside `SHA-256(file)`. If an attacker can alter **both the file and the accompanying digest**, they simply compute a new hash for the forged file. The recipient still sees matching hashes with no proof that the content came from the real server.

```text
Good file        + SHA-256(good file)        → matches
Tampered file    + SHA-256(tampered file)    → still matches
                                               if both come from the attacker
```

Therefore:

- **Digests detect tampering** only when the expected digest value is obtained over a **trusted channel** or authenticated by another mechanism.
- Do not use `hash(secret + message)` as a homemade MAC. Naïve constructions can suffer from design flaws such as *length-extension* with applicable hash types; use standard HMAC.
- Do not use `SHA-256(password)` to store passwords, even with a concatenated salt; use a password hashing/KDF function with appropriate cost parameters.
- Digests do not provide **confidentiality** and do not replace TLS or AEAD encryption.

### 4.1. Comparing Digests

When comparing two digests as bytes, use:

```java
boolean matches = MessageDigest.isEqual(expectedDigest, calculatedDigest);
```

`MessageDigest.isEqual` is implemented to avoid timing dependence on byte content according to JDK implementation notes, under the length conditions documented there. It is more suitable than writing your own loop that exits on the first mismatching byte when checking MACs or digests. Do not infer that the entire request-handling path is constant-time solely from using one comparison function.

## 5. Computing SHA-256 for Large Files via Streaming

Chunk-reading pattern for large files:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256File(Path file)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] chunk = new byte[8192];

    try (InputStream in = Files.newInputStream(file)) {
        int count;
        while ((count = in.read(chunk)) != -1) {
            if (count > 0) {
                digest.update(chunk, 0, count);
            }
        }
    }
    return digest.digest();
}
```

`try-with-resources` closes the stream even if reading fails. An 8 KiB chunk is just an example, not a mandatory size. For sensitive data, manage the full lifecycle of input copies; clearing a variable reference does not by itself prove memory has been securely wiped.

If a file is modified **concurrently** while being read, the digest may reflect inconsistent content relative to business expectations. For releasing artifacts, finalize the file version or use appropriate storage/verification workflows before publishing digests or signatures.

## 6. MAC with `HmacSHA256`: Integrity and Key-Holder Authentication

A **MAC** uses a secret key `K` to produce a tag over message `M`:

```text
tag = HMAC-SHA256(K, M)
```

A recipient holding the **same key K** recomputes the tag and compares. If an attacker does not know the key, forging a valid tag for a modified message is assumed computationally infeasible when the algorithm and key are used properly.

What HMAC provides:

1. **Integrity:** modifying the MAC'd payload causes verification to fail, aside from negligible forgery probability.
2. **Shared-key authentication:** the message was created by a party **holding the secret**, though it does not necessarily prove which specific party among those sharing the key created it.
3. **No content confidentiality:** the payload remains readable if transmitted unencrypted.
4. **No automatic replay protection:** a valid `(payload, tag)` pair can be resent.

### 6.1. Generating HMAC Keys Properly

Prefer `KeyGenerator` over inventing weak secrets like `"secret123"`:

```java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
generator.init(256, new SecureRandom());
SecretKey key = generator.generateKey();
```

In this example, the key is 256 bits long and generated from a cryptographic random source. **Do not print keys**, embed them in source code, commit them to Git, log them, or store them alongside payloads where anyone can read them.

In real systems, the parties must receive the **same key through a secure secrets management process**; having each side independently call `generateKey()` yields different keys that cannot verify each other's MACs.

### 6.2. Generating and Verifying HMAC

```java
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

static byte[] hmacSha256(SecretKey key, byte[] bytes)
        throws java.security.GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key);
    return mac.doFinal(bytes);
}

static boolean verifyHmac(SecretKey key, byte[] bytes, byte[] receivedTag)
        throws java.security.GeneralSecurityException {
    if (receivedTag == null) {
        return false;
    }
    byte[] expectedTag = hmacSha256(key, bytes);
    return MessageDigest.isEqual(expectedTag, receivedTag);
}
```

Each call creates its own `Mac`, never sharing in-progress update state across threads. `Mac.doFinal(...)` processes the data and completes the computation. When streaming, you can call `mac.update(...)` multiple times and finish with `mac.doFinal()`.

Do not use `String.equals` to compare Base64 tags when the tag data is actually security-sensitive bytes. Decode Base64/hex per the specified format, validate input and length, and compare the **tag bytes**.

## 7. Comparing Hash and HMAC Under Attack

Suppose a webhook sends:

```text
order=42&amount=1500
```

**With only a public hash:** anyone can change `amount=1500` to `amount=9500` and compute the corresponding hash; the receiver cannot tell which content came from the trusted sender.

**With HMAC:** an attacker can modify the payload, but lacks the key to compute a valid tag for the new payload. The receiver must compute HMAC **over the exact received bytes** and reject when the tag mismatches.

```mermaid
sequenceDiagram
    participant A as Sender holding K
    participant X as Transport channel
    participant B as Receiver holding K
    A->>X: message + HMAC(K, message)
    X->>B: message + tag
    B->>B: Compute HMAC(K, received message)
    B->>B: Compare tag safely
    B-->>A: Accept / Reject
```

In a shared-secret model, both A and B can produce valid MACs. Therefore, HMAC **does not provide public verifiability** like digital signatures, and cannot prove which specific party signed if multiple parties can generate tags.

## 8. Digital Signatures with `Signature`: Private Key Signs, Public Key Verifies

Digital signatures use an **asymmetric key pair**:

- **Private key:** held only by the signer; used with `Signature.initSign(...)`.
- **Public key:** can be distributed to verifiers; used with `Signature.initVerify(...)`.
- **Signature bytes:** output of `sign()`, transmitted with data and protocol metadata.

```mermaid
sequenceDiagram
    participant P as Publisher: private key
    participant V as Verifier: trusted public key
    P->>P: Signature.initSign + update(data) + sign()
    P->>V: data + signature
    V->>V: Signature.initVerify + update(data) + verify()
    V-->>P: true / false
```

Receivers **do not need to know the private key** to check the signature. A single public key can be distributed to many customers for software releases, documents, or data signed by an identified publisher.

**However, the public key must be trusted.** If an attacker is allowed to replace the payload, signature, and accompanying public key, they can sign with their own key and make the intrinsic signature check return `true`. Binding a public key to a publisher's identity requires trust configuration (key pinning, certificates/PKI, trust stores, or an equivalent key authentication mechanism).

## 9. Ed25519 Signatures on Java 27

`Ed25519` is a modern digital signature algorithm officially supported by the JDK for several releases prior to Java 27. It has its own JCA algorithm name and is supplied by standard providers in common JDK distributions.

### 9.1. Generating a Key Pair

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;

KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
KeyPair pair = generator.generateKeyPair();
```

`Ed25519` fixes its parameters and curve, so the example does not require choosing an RSA key length or specifying a separate hash function. Generating keys inline here is to illustrate the API; production systems must plan for **protecting, storing, distributing, rotating, and revoking keys**.

### 9.2. Signing Data

```java
import java.security.PrivateKey;
import java.security.Signature;

static byte[] signEd25519(PrivateKey privateKey, byte[] bytes)
        throws java.security.GeneralSecurityException {
    Signature signer = Signature.getInstance("Ed25519");
    signer.initSign(privateKey);
    signer.update(bytes);
    return signer.sign();
}
```

### 9.3. Verifying a Signature

```java
import java.security.PublicKey;
import java.security.Signature;

static boolean verifyEd25519(PublicKey publicKey,
                             byte[] bytes,
                             byte[] signatureBytes)
        throws java.security.GeneralSecurityException {
    Signature verifier = Signature.getInstance("Ed25519");
    verifier.initVerify(publicKey);
    verifier.update(bytes);
    return verifier.verify(signatureBytes);
}
```

`verify(...)` returns `true` when the signature is valid **for the bytes supplied to `update` and the public key used**. Invalid signatures or keys can also throw exceptions per the provider contract. In real endpoints, treat both `false` and invalid data/signature errors as **verification failure**, without silently swallowing critical configuration or key store errors without logging and alerting.

**Do not manually SHA-256 hash before signing with Ed25519** and assume the result is still an Ed25519 signature over the original message. If you pass a digest into `Signature.update(...)`, you are actually signing **that digest** under a different protocol; Ed25519 defines its own message handling inside the algorithm. Parties must agree precisely on the message/format being signed.

## 10. Complete Example Running on JDK 27

Create `CryptoIntegrityDemo.java` to practice. Goal: compute a hash of a payload, create an HMAC with a random secret, create an Ed25519 signature with a private key, and prove that modifying the content causes the MAC/signature to be rejected.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public class CryptoIntegrityDemo {
    static byte[] sha256(byte[] payload) throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(payload);
    }

    static byte[] hmac(SecretKey key, byte[] payload)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        return mac.doFinal(payload);
    }

    static boolean verifyHmac(SecretKey key, byte[] payload, byte[] tag)
            throws GeneralSecurityException {
        if (tag == null) return false;
        byte[] expected = hmac(key, payload);
        return MessageDigest.isEqual(expected, tag);
    }

    static byte[] sign(PrivateKey key, byte[] payload)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(key);
        signer.update(payload);
        return signer.sign();
    }

    static boolean verify(PublicKey key, byte[] payload, byte[] signature)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(payload);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws GeneralSecurityException {
        byte[] original = "order=42&amount=1500"
                .getBytes(StandardCharsets.UTF_8);
        byte[] tampered = "order=42&amount=9500"
                .getBytes(StandardCharsets.UTF_8);

        byte[] digest = sha256(original);
        System.out.println("SHA-256 length: " + digest.length);

        KeyGenerator macKeys = KeyGenerator.getInstance("HmacSHA256");
        macKeys.init(256, new SecureRandom());
        SecretKey macKey = macKeys.generateKey();
        byte[] tag = hmac(macKey, original);

        System.out.println("MAC valid: " + verifyHmac(macKey, original, tag));
        System.out.println("MAC tampered: " + verifyHmac(macKey, tampered, tag));

        KeyPair keys = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();
        byte[] signature = sign(keys.getPrivate(), original);

        System.out.println("Signature valid: "
                + verify(keys.getPublic(), original, signature));
        System.out.println("Signature tampered: "
                + verify(keys.getPublic(), tampered, signature));
    }
}
```

Run:

```bash
java --version
java CryptoIntegrityDemo.java
```

Expected output:

```text
SHA-256 length: 32
MAC valid: true
MAC tampered: false
Signature valid: true
Signature tampered: false
```

The MAC key and signing key pair are **regenerated on every run**; the output prints booleans rather than secret/private keys. This is an example verifying **computational correctness**, not a production protocol with key rotation, trust stores, replay protection, or logging/metrics.

## 11. Three Value Types with Similar Sizes but Different Meanings

Do not guess from hex or Base64 length whether a string is a hash, an HMAC, or a digital signature.

| Value | Inputs to Computation | Secret Required to Create | What Others Verify With |
|---|---|---|---|
| `SHA-256(M)` | M | **None** | Same M + SHA-256 algorithm |
| `HMAC-SHA256(K, M)` | K + M | **Shared secret K** | Same K + M |
| `Ed25519.sign(privateKey, M)` | Private key + M | **Private key** | Trusted public key + M |

**Do not assume:** that a 32-byte MAC is a 32-byte public digest, or that a digital signature can be verified by “re-hashing and comparing two strings.” Validity depends on the **algorithm**, **key**, **message format**, and **key distribution protocol**.

## 12. Exactly Which Bytes Are Signed?

In crypto APIs, data passed to `update`/`doFinal` is **`byte[]`**; two messages that are “semantically identical” do not necessarily share the same byte representation.

Common sources of divergence:

- Charset: UTF-8 versus UTF-16 or system default charset.
- JSON with the same fields but different **key order, whitespace, or escaping**.
- Decimals formatted as `1`, `1.0`, or `1.00`; Unicode with different normalization forms.
- HTTP bodies transcoded, compressed, or decompressed by a proxy or framework before verification.
- Ambiguous component concatenation order: `("ab", "c")` and `("a", "bc")` both yield `"abc"`.

### 12.1. Prefer Signing/MACing the Raw Body When Specified by the Protocol

For example, when receiving JSON webhooks: if the provider defines HMAC over the **raw request body**, you must use the exact **original body bytes** before any parser reformats them. Never parse and re-serialize JSON and hope the HMAC still matches.

When an application **designs its own** protocol, specify field order, byte order, encoding, and byte lengths; use a well-designed standard format instead of concatenating strings without boundaries.

### 12.2. Domain Separation and Structured Metadata

To prevent the same tag from being misused across contexts, MAC or sign metadata identifying **purpose**, **protocol version**, and **relevant business context**. For instance, a custom protocol might construct the message in order:

```text
ASCII("webhook/v1") + 0x00
+ timestamp (8 bytes, big-endian)
+ nonceLength (4 bytes, big-endian) + nonceBytes
+ bodyLength (4 bytes, big-endian) + bodyBytes
```

Both sides must agree on the *exact same byte format*. Do not include the secret inside the public message; the secret is used solely through `Mac.init(key)`. `nonce` needs a uniqueness scope matching the anti-replay policy.

**Note:** this is an illustrative model for a custom protocol. In practice, prefer security-reviewed protocols/libraries or the provider's webhook specification, avoiding custom incompatible structures.

## 13. MACs and Digital Signatures Do Not Prevent Replay by Themselves

Suppose a request `transfer=500` has a valid HMAC. An attacker **does not need to modify a single byte** to resend the observed request verbatim. MAC verification will still return `true` because neither content nor tag changed.

To prevent replay, you need a **protocol-level defense**:

1. Include a timestamp or expiration info inside the **MAC'd/signed portion**.
2. Bound allowable clock skew and total processing window.
3. Include a MAC'd/signed nonce or request ID; record processed IDs in a **store with appropriate consistency**.
4. Reject previously used IDs within the anti-replay window, including **concurrent** requests arriving across multiple servers.
5. For operations that move money or mutate critical state, design **idempotency** or transactions to avoid double execution.

Do not check only timestamps if the system can accept multiple requests within the same time window. Do not trust a client-supplied nonce merely because it looks random; the server still needs a **used/unused** rule scoped to the authenticated key/sender.

Replay protection is an **application protocol** responsibility, not a property automatically conferred by calling `mac.doFinal(...)` or `signature.verify(...)`.

## 14. Key Management Matters Just as Much as the Algorithm

A sound algorithm paired with a **compromised key** no longer fulfills authentication goals. Principles:

| Asset | Operational Requirement |
|---|---|
| **HMAC secret** | Generated via cryptographic randomness, kept secret on both sender and receiver, access tightly restricted |
| **Signature private key** | Kept exclusively by signer, prefer KeyStore/HSM/key-management service, never logged or committed |
| **Signature public key** | Can be public, but requires mechanisms to verify **key ownership and trust** |
| **Key ID (`kid`)** | Bound to a key version to select the right key on verification; does not itself make the key trustworthy |
| **Key rotation** | Support current and previous keys during a controlled transition window; revoke compromised keys |
| **Key backup / recovery** | Follow security policy; avoid copying private keys to less secure environments |

`java.security.KeyStore` helps manage keys and certificates per implementation/provider, but placing a private key into a KeyStore file does not by itself provide protection equivalent to an HSM. OS permissions, secrets managers, KeyStore password management, monitoring, and operational procedures still determine the protection level.

Algorithm and key ID fields in messages must be **checked against an allowlist/policy**. Never let clients pick weak algorithms arbitrarily, or accept `alg=none` to bypass verification; that is a logic flaw, not a JCA feature.

### 14.1. Signature Verification Alone Does Not Authenticate the Signer's Identity

`Signature.verify(publicKey, ...) == true` proves the signature is valid **under that specific public key**, not which organization owns the public key. You need an appropriate chain of trust:

- Public keys distributed via a trusted channel or **pinning**.
- If using X.509, verify the certificate chain, validity period, key usage, and revocation policy where required.
- For TLS/HTTPS, use the TLS stack's standard peer/hostname verification; never disable certificate validation just to “make it work.”

Signatures can support auditing and attribution, but one should not claim **absolute legal non-repudiation** if the private key could be leaked or signing procedures lack controls.

## 15. Digital Signatures Are Not Encryption

Comparing three goals that are frequently confused:

| Security Goal | Typical Tool | Hides Content? |
|---|---|---|
| Detecting changes relative to a trusted reference | SHA-256 digest | No |
| Verifying integrity and possession of a shared secret | HmacSHA256 | No |
| Verifying signature from a private-key holder | Ed25519 / RSA-PSS | No |
| Protecting content in transit | TLS/HTTPS | Yes, per protocol configuration |
| Encrypting application data with tag verification | AES-GCM or suitable AEAD | Yes |

A validly signed file **can still be read by anyone**. If you want content confidentiality, you need encryption. Conversely, encrypting without proper protocol authentication can risk ciphertext tampering/forgery; modern AEAD or TLS is therefore designed to combine confidentiality and data authentication.

Do not use `Signature` to “encrypt with the private key” or invent an RSA encryption model by swapping key roles; that reflects a misunderstanding between digital signing and encryption.

## 16. Modern Algorithms and Selection for Java 27

| Need | Usually Suitable Algorithm / API | Avoid in New Designs |
|---|---|---|
| General data hashing | `SHA-256`, `SHA-384`, `SHA-512` | `MD5`, `SHA-1` when collision resistance is needed |
| MAC between two parties sharing a key | `HmacSHA256`; consider HMAC-SHA-384/512 as required | Concatenating `secret || message` and hashing |
| New signatures, EdDSA compatible | `Ed25519` | Rolling your own signature algorithm; weak-hash signatures |
| Signatures needing RSA infrastructure compatibility | `RSASSA-PSS` with explicitly configured, agreed parameters | Short RSA moduli, ambiguous PSS configuration |
| Signatures compatible with existing PKI | `SHA256withECDSA` with supported strong curves | Legacy/weak curves; wrong signature encoding |
| Password protection | `Argon2id`, or dedicated option approved by policy | `SHA-256(password)`, `MD5(password)`, plain HMAC |

With `RSASSA-PSS`, both sides must agree on **hash**, **MGF1 hash**, **salt length**, and other parameters, not just a single algorithm name string. With `Ed25519`, there is no need to invoke a separate `MessageDigest` before signing.

JDK providers support many algorithms; **availability depends on provider and environment policy**. Beyond cryptographic strength, consider partner protocols, key storage capabilities, hardware support, compliance requirements, and algorithm agility plans over time.

## 17. Why Not Use `MessageDigest` to Store Passwords?

Storing `SHA-256(password)` is the wrong tool for a new login system: SHA-256 is deliberately designed to be **fast**, so if the database leaks, an adversary can test huge numbers of guessable passwords at low cost.

Proper password hashing requires:

- A **distinct, random salt** per password to prevent reusing precomputed results across accounts.
- A **deliberately slow / resource-intensive function** with tunable parameters matched to server capacity and security policy.
- **Storing algorithm, salt, work factor, and verifier** in an upgradable format; never storing the raw password.
- Periodic parameter review, login attempt rate limiting, transport protection, and MFA where needed.

Per the OWASP Password Storage Cheat Sheet, **Argon2id** is the preferred choice for new systems when available via a trusted library. Scrypt or PBKDF2 with HMAC-SHA-256 may be considered depending on implementation/compliance requirements. Standard Java offers `SecretKeyFactory` for `PBKDF2WithHmacSHA256`, but **neither it nor a hand-rolled `MessageDigest` should be treated as an automatic substitute for a complete password management library**; cost parameters, salts, and verification flows must be properly designed.

**Distinguishing salt and key:** salts generally need not be secret and are stored alongside the verifier; HMAC keys must remain secret. Attaching a public salt to SHA-256 **does not** turn a hash into a MAC.

## 18. Real-World Scenarios: Which Mechanism to Use?

### 18.1. Verifying a Download

A publisher posts a file's SHA-256 through a trusted channel. The downloader computes `sha256File(path)` and compares it with the reference digest. If the digest is fetched from the same **unauthenticated** download source, the comparison only checks consistency between two artifacts from that same source and does not protect against an attacker replacing both.

To verify software publisher authenticity, the publisher can **sign the artifact/manifest** and distribute the public key through a trusted system.

### 18.2. Authenticating Webhooks

The webhook provider and receiving service share an **HMAC secret**. The sender MACs **body bytes + specified metadata**, sending the tag, timestamp, and request ID. The receiver verifies the HMAC before processing, enforces a deadline, and deduplicates request IDs to mitigate replay.

Never parse and re-serialize JSON before computing HMAC if the specification specifies raw bytes.

### 18.3. Distributing Updates to Many Devices

The publisher holds the **private signing key** and signs updates or manifests. Devices hold the **trusted public key** to verify; there is no need to share a private key with every device. The system still needs version pinning, anti-rollback, key rotation, and revocation policies.

### 18.4. Protecting Customer Data Confidentiality

If the goal is preventing unauthorized reading, hash/MAC/signature is not enough. Use **TLS** for network communication or encrypt data with an authenticated scheme such as AES-GCM, alongside proper key and access management.

## 19. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Sending payload and SHA-256 over the same untrusted channel and treating it as authentication | Attacker can replace both | Use MAC or signature and a trust anchor |
| Hashing `secret + message` as a “DIY HMAC” | Cryptographic and protocol design risks | Use `Mac.getInstance("HmacSHA256")` |
| Choosing MD5/SHA-1 for signing or collision checks in new apps | Collision resistance no longer sufficient | SHA-256 or higher, or modern signature algorithms |
| Using `SHA-256(password)` to store passwords | Vulnerable to offline password cracking | Argon2id or dedicated password hashing |
| Putting shared secrets/private keys in Git, logs, or URLs | Leaks ability to forge MACs/signatures | Secret manager, KeyStore/HSM, least privilege |
| Calling `Signature.verify` with an attacker-supplied public key and trusting it | Math passes, identity is wrong | Pinning, certificates/PKI, trusted key distribution |
| Computing HMAC over re-serialized JSON | Different bytes break tags or violate contract | MAC the exact specified raw bytes/format |
| Verifying HMAC properly while ignoring timestamp/nonce | Valid requests can still be replayed | Anti-replay store, deadlines, and idempotency |
| Using `Arrays.equals` or early-exit comparison loops | Can introduce content-dependent timing differences | `MessageDigest.isEqual` for tag/digest bytes |
| Sharing an in-progress `Mac`/`Signature` instance across threads | Corrupted state, wrong verification | Dedicated instance per operation or proper synchronization |
| Automatically accepting whatever algorithm a request specifies | Downgrade or bypass risk | Algorithm allowlist and key-selection policy |
| Interpreting a valid signature as “the content is encrypted” | Data remains readable | TLS/AEAD when confidentiality is needed |
| Retrying a MAC-authenticated transaction without idempotency | Action may execute twice | Request ID, dedup / safe transaction handling |

## 20. Exercises and Test Matrix

### Exercise 1 — Does a Hash Authenticate?

A system downloads both `invoice.pdf` and `invoice.sha256` from an unverified server. Explain why a matching hash does not prove the file was issued by the real partner. Propose how to obtain the digest via a trusted channel or use a digital signature over a manifest.

### Exercise 2 — Payload Modification

In `CryptoIntegrityDemo`, change `amount=1500` to `amount=9500` while **keeping the tag and signature unchanged**. Determine the results of `verifyHmac` and `verifyEd25519`. Why can `sha256(tampered)` still be computed?

### Exercise 3 — Shared Key vs. Public Key

Design a webhook API between two services using `HmacSHA256`. If you need to provide verifiability to **1,000 customers** without giving each customer the ability to forge tags, discuss the benefits of **digital signatures** and the challenges of public key authentication.

### Exercise 4 — Byte Canonicalization

Two JSON documents `{"a":1,"b":2}` and `{"b":2,"a":1}` have the same business meaning but different bytes. If the protocol signs the raw body, will the signature of the first verify the second? If you want to sign canonicalized data, how must canonicalization be specified?

### Exercise 5 — Replay Protection

A webhook arrives with a valid HMAC, fresh timestamp, and a nonce processed once. An immediate replay still carries a valid MAC. Design the nonce storage (scoped per sender/key), retention duration, and atomic check-and-mark operation when multiple servers receive requests concurrently.

### Test Matrix

| Scenario | Expectation |
|---|---|
| Hash of identical bytes, same algorithm | Returns identical digest |
| Hash of different bytes | Typically different digest; never treat as proof of authenticity |
| MAC with right key and payload | `verifyHmac == true` |
| MAC with same tag but altered payload | `false` |
| MAC with right payload but wrong key | `false` |
| Missing or malformed MAC tag | Safely rejected without leaking unhandled exceptions to caller |
| Signature with right public key and payload | `true` |
| Valid signature but altered payload | `false` or safely rejected on provider error |
| Signature with right payload but different public key | Rejected |
| Valid but untrusted public key | Must not be treated as publisher identity authentication |
| Valid HMAC/signature but duplicate request ID | Rejected or returns idempotent result per design |
| Signature/HMAC of large body | Processed in chunks with size limits, not unbounded allocation |

## 21. Security Design Checklist for Java 27

1. Is the goal a **fingerprint**, **shared-secret authentication**, **publicly verifiable signature**, **encryption**, or **password storage**?
2. Have you chosen an appropriate algorithm: SHA-256, HmacSHA256, Ed25519/RSA-PSS, or purpose-built password KDF?
3. Have you specified the exact **byte encoding, framing, metadata, and version** that parties will hash/MAC/sign?
4. Are HMAC keys and private keys generated and managed securely, never residing in source code or logs?
5. From what trust anchor are public keys authenticated? Are key rotation and revocation in place?
6. Does the receiver verify **before executing** business work? Are encoding/decoding, parsing, and error handling resource-bounded?
7. Are tags and digests compared with an appropriate byte API such as `MessageDigest.isEqual`?
8. Is there **anti-replay** using timestamps, nonces/request IDs, and idempotency where needed?
9. Have you avoided arbitrary algorithm configuration or downgrades driven by attacker-controlled data?
10. Have you distinguished integrity/authenticity from confidentiality and avoided using hashes/MACs in place of TLS/AEAD?
11. Have you used dedicated password hashing with per-record salts and work factors rather than raw SHA-256 for passwords?
12. Have you tested payload tampering, key mismatch, signature mismatch, malformed inputs, timeouts/replay, and key rotation?

**Conclusion:** `MessageDigest` provides **public digests**, `Mac` provides **shared-secret authentication**, and `Signature` provides **verification using the signer's public key**. Practical security depends not only on the algorithm but also on **trusted keys, consistent byte formats, replay resistance, and operational lifecycle**. With Java 27, leverage standard cryptographic APIs, avoid rolling your own algorithms, and clearly identify the type of protection required before choosing a mechanism.

## 22. Official References

- [Java SE 27 — MessageDigest](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/MessageDigest.html): `getInstance`, `update`, `digest`, `isEqual`, and reset semantics.
- [Java SE 27 — Mac](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/Mac.html): HMAC, `init`, `update`, `doFinal`, and `HmacSHA256`.
- [Java SE 27 — Signature](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Signature.html): `initSign`, `initVerify`, `update`, `sign`, and `verify`.
- [Java SE 27 — KeyGenerator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KeyGenerator.html): generating cryptographic secret keys.
- [Java SE 27 — KeyPairGenerator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyPairGenerator.html): generating public/private key pairs.
- [Java SE 27 — SecureRandom](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/SecureRandom.html): cryptographic randomness.
- [Java SE 27 — KeyStore](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyStore.html): managing keys, certificates, and entry types.
- [Java SE 27 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html): Ed25519, HmacSHA256, and provider support.
- [Java SE 27 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html): algorithm names used in JCA/JCE.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, scrypt, PBKDF2, and password protection principles.
