# EdDSA: Distinguishing Digital Signatures, Key Exchange, and Encryption in Java 15+

## 1. Problem Statement and Objectives

When a Java application needs to exchange messages securely, three requirements are frequently confused:

1. **Who actually created or approved the message, and was the content altered?** This is the **digital signature** problem.
2. **How do two parties on different machines agree on a shared secret over a public channel?** This is the **key agreement / key exchange** problem.
3. **How do we prevent eavesdroppers from reading the content while detecting ciphertext tampering?** This is the **authenticated encryption** problem.

**EdDSA** (Edwards-Curve Digital Signature Algorithm) solves **problem 1**; it does not by itself solve problem 2 or 3. Java 15 introduced standard EdDSA support (JEP 339), including **Ed25519** and **Ed448**, via the Java Cryptography Architecture (JCA). This support remains active in modern Java.

For the other two problems, Java typically uses **X25519/X448 (XDH)** to agree on a shared secret, **HKDF** to derive appropriate keys, and **AES-GCM** to encrypt data and protect integrity. XDH has been in Java since before Java 15; it is **distinct** from EdDSA even though the names Ed25519 and X25519 reflect related curve families.

Learning objectives:

- Accurately distinguish the inputs, outputs, key types, and security properties of signatures, key agreement, and encryption.
- Create and verify **Ed25519** signatures using `KeyPairGenerator` and `Signature`.
- Agree on a shared secret with **X25519** using `KeyAgreement`; understand why keys must be derived via a KDF and why public keys must be authenticated.
- Encrypt and decrypt using `AES/GCM/NoPadding`, using nonces and AAD in their proper roles.
- Run a standalone Java 15 program demonstrating all three primitives and detecting two kinds of data tampering.
- Avoid dangerous misconceptions such as "signing is encryption," "X25519 authenticates the peer," "having a shared secret is enough," or "having an authentication tag prevents replay."

**Scope limit:** The program here is an in-process demonstration of cryptographic APIs, **not a complete authenticated communication protocol**. For production network connections, prefer TLS 1.3 or a security-reviewed protocol and reputable implementation rather than inventing your own protocol.

## 2. Quick Comparison Table

| Property | Digital Signature | Key Agreement | Authenticated Encryption |
| --- | --- | --- | --- |
| Question | "Who signed it, and was the data altered?" | "What secret do both parties agree on?" | "Who holds the key to read it, and is the ciphertext intact?" |
| Example algorithms | **Ed25519, Ed448** (EdDSA) | **X25519, X448** (XDH) | **AES-GCM** |
| Primary Java API | `java.security.Signature` | `javax.crypto.KeyAgreement` | `javax.crypto.Cipher` |
| Key types | **Private/public signing** key pair | Each side has a **private/public key-exchange** pair | **Symmetric secret key** |
| Output | Signature; verification returns true/false or throws an error | Shared secret bytes; usually fed into a KDF | Ciphertext + authentication tag |
| Prevents eavesdropping? | **No** | **No**, by itself it does not encrypt messages | **Yes**, with a secure key and unique nonce |
| Detects data tampering? | **Yes**, for signed data and a trusted key | **No** | **Yes**, for ciphertext and AAD under a valid key |
| Authenticates peer identity? | Only when the **public verification key** is properly bound to a trusted identity | **No**, bare XDH is vulnerable to man-in-the-middle | **No**, the tag proves key possession, not identity outside a protocol |

**HKDF (HMAC-based Extract-and-Expand Key Derivation Function)** is a **key derivation** step, not a signature or encryption algorithm. It transforms XDH secret material into symmetric keys of specified length and purpose using appropriate `salt` and `info`; however, HKDF **does not authenticate the peer**.

Remember the flow:

```text
Ed25519 private key + message
            |
            v
        Signature.sign() ---> signature
            |
Ed25519 public key + message + signature ---> Signature.verify()

Alice X25519 private + Bob X25519 public -----+
                                              |--> shared secret
Bob X25519 private + Alice X25519 public -----+
                                              |
                                              v
                                        HKDF (salt, info)
                                              |
                                              v
                                           AES key
                                              |
plaintext + AES key + unique nonce + AAD --> AES-GCM encrypt
                                              |
                                              v
                                       ciphertext + tag
                                              |
AES key + same nonce + AAD + ciphertext + tag --> AES-GCM decrypt
```

In this diagram, both X25519 computations produce the **same secret value** given matching inputs and keys. Alice and Bob never send their private keys and never transmit the shared secret directly over the network. Public keys, salts, and nonces can generally be sent publicly, but **public keys must be authenticated** to defend against an active man-in-the-middle attacker.

## 3. EdDSA/Ed25519: Signing and Verification, Not Encryption

### 3.1. Security Model of Digital Signatures

- Alice keeps her **private signing key** secret and never discloses it.
- Alice signs an exact byte sequence `message` with `Signature.sign()`, producing `signature`.
- Bob receives `message` and `signature`, and uses Alice's **public verification key** to call `Signature.verify(...)`.
- If the data is modified or the signature does not match the key, verification fails. However, "mathematical verification succeeded" **does not automatically prove the public key genuinely belongs to Alice**; Bob must trust the key-to-identity binding via certificates, public key pinning, an authenticated key directory, or another appropriate mechanism.

An Ed25519 signature **does not conceal message content**. Anyone without the private key can still read `message` if it is sent in the clear. Signatures provide **integrity and key-based authenticity**, not **confidentiality**.

Distinguish two statements:
- "Data verified with public key P": the cryptographic conclusion after `verify` succeeds.
- "Data definitely came from person/organization X": additionally requires **trust and key management binding P ↔ X**. A signature alone does not establish absolute legal non-repudiation.

### 3.2. Standard API Since Java 15

```java
KeyPair signingKeys = KeyPairGenerator.getInstance("Ed25519")
        .generateKeyPair();

Signature signer = Signature.getInstance("Ed25519");
signer.initSign(signingKeys.getPrivate());
signer.update(messageBytes);
byte[] signature = signer.sign();

Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(signingKeys.getPublic());
verifier.update(messageBytes);
boolean valid = verifier.verify(signature);
```

This is a **snippet inside a method** where JCA classes are imported and `byte[] messageBytes` is defined; the complete program is in Section 7.

In Java SE:
- `KeyPairGenerator.getInstance("Ed25519")` generates an Ed25519 key pair (distinct from an X25519 key pair).
- `Signature.getInstance("Ed25519")` obtains a suitable signature implementation from a provider.
- `initSign(privateKey)` / `initVerify(publicKey)` select the role; `update(...)` feeds the **exact bytes to sign or verify**.
- `sign()` generates the signature; `verify(signature)` reports whether the signature matches the data and public key.
- You can select Ed448 using the algorithm name **`Ed448`** when supported by the provider and required by application policy. `EdDSA` is the family name; using the specific name `Ed25519` or `Ed448` avoids parameter ambiguity.

**Do not hash manually with SHA-256 and then call Ed25519 to "add extra security."** Standard Ed25519 has internal hashing rules defined in RFC 8032. If a protocol truly requires a prehash or context variant, select the exact variant/parameters specified by the protocol; replacing message bytes with a digest changes **the signed message itself**, and does not automatically equate to Ed25519ph. Do not invent names like `SHA256withEd25519` instead of standard names.

### 3.3. Signing a Message Does Not Replace Session Authentication

If Alice signs a generic message while Bob fails to authenticate the X25519 public key used for key exchange, an attacker can still substitute the X25519 public key during the handshake. To use EdDSA to **authenticate a key exchange**, you must sign and verify the proper **handshake transcript**: algorithm/protocol version, identities, role ordering, XDH public keys, context, and critical parameters. Format the transcript unambiguously—avoiding ambiguous concatenation—and protect against replay per protocol.

Never assume that "having a signature somewhere" makes a key exchange secure.

## 4. XDH/X25519: Key Agreement Is Not EdDSA

**X25519** is a Diffie–Hellman key agreement function specified in **RFC 7748**, provided in Java via XDH/JCA (JEP 324). It **does not** create signatures and **does not** encrypt payloads directly.

Each party needs an X25519 key pair:

```java
KeyPair alice = KeyPairGenerator.getInstance("X25519")
        .generateKeyPair();
KeyPair bob = KeyPairGenerator.getInstance("X25519")
        .generateKeyPair();

KeyAgreement a = KeyAgreement.getInstance("X25519");
a.init(alice.getPrivate());
a.doPhase(bob.getPublic(), true);
byte[] aliceSecret = a.generateSecret();

KeyAgreement b = KeyAgreement.getInstance("X25519");
b.init(bob.getPrivate());
b.doPhase(alice.getPublic(), true);
byte[] bobSecret = b.generateSecret();
```

Both valid parties derive the same shared secret value. In a protocol, each party **exchanges only its public key** over the network; private keys stay local. `KeyAgreement.generateSecret()` outputs raw secret bytes, **not a data encryption pipeline**.

**Never use the shared secret directly as an AES key in a new design.** Use a standardized KDF such as HKDF to separate key purposes, lengths, protocol context, bidirectional traffic keys, and required bindings. A shared secret also requires origin authentication before trusting the communication.

### 4.1. Ed25519 Is Not X25519

Both names contain "25519," yet their functions and key types differ:

| Name | Purpose | What Java should call |
| --- | --- | --- |
| `Ed25519` | EdDSA digital signature | `Signature.getInstance("Ed25519")`, `KeyPairGenerator.getInstance("Ed25519")` |
| `Ed448` | EdDSA digital signature | `Signature.getInstance("Ed448")` |
| `X25519` | XDH key agreement | `KeyAgreement.getInstance("X25519")`, `KeyPairGenerator.getInstance("X25519")` |
| `X448` | XDH key agreement | `KeyAgreement.getInstance("X448")` |

Ed25519 uses the Edwards representation of the Curve25519 family; X25519 uses Montgomery coordinates for Diffie–Hellman. **Do not treat an Ed25519 `PrivateKey`/`PublicKey` as directly usable by `KeyAgreement.getInstance("X25519")`** and do not manually convert keys with ad-hoc byte manipulation. If a protocol defines specialized conversion rules, that is a standardized/audited protocol-specific design; for JCA and standard applications, generate **separate key pairs for each purpose**.

### 4.2. Bare XDH Does Not Prevent Man-in-the-Middle Attacks

A man-in-the-middle attacker can replace Alice's and Bob's X25519 public keys with the attacker's own public keys, causing Alice and Bob to agree on shared secrets with the **attacker** instead of with each other. Both `generateSecret()` calls will still succeed; no exception automatically warns of an unauthenticated identity.

For real deployments:
- Use an authenticated protocol like **TLS 1.3**, or a security-analyzed protocol.
- If authenticating with EdDSA, trust the public signing keys via an independent mechanism and sign/verify the entire key-agreement transcript.
- Use ephemeral exchange keys and protocol-specified authentication steps when forward secrecy is needed; erase or limit the lifetime of ephemeral private keys as capabilities permit.
- Never leak private keys, shared secrets, or AES keys in requests, logs, telemetry, or unprotected storage.

## 5. HKDF: Turning a Shared Secret into Symmetric Keys

**HKDF** per RFC 5869 has two stages:

1. **Extract:** `PRK = HMAC-SHA256(salt, sharedSecret)`.
2. **Expand:** derives keys from `PRK` along with `info` and a counter; for example, the first 32 bytes are `HMAC-SHA256(PRK, info || 0x01)`.

Here:
- **`sharedSecret`** is the X25519 output, never exposed to third parties.
- **`salt`** is a public value (32 random bytes in the demo), agreed upon or transmitted with metadata as needed; it does not have to be secret, but both sides must use the exact same salt for the session.
- **`info`** describes the purpose, version, protocol, or direction, providing *domain separation*. In production systems, encode context and transcript information strictly and consistently on both sides.
- **Output key** has the length required by the cipher, e.g., 32 bytes for AES-256.

In Java 15, HKDF-SHA256 can be built using `javax.crypto.Mac` (`HmacSHA256`). The complete program in Section 7 demonstrates **only a single 32-byte Expand block**; it is **not** a general-purpose HKDF library for arbitrary lengths. In production systems, prefer a KDF from a well-tested cryptographic/protocol library rather than copying a minimal snippet and treating it as a complete protocol.

**HKDF does not make a man-in-the-middle-compromised shared secret secure.** If X25519 is unauthenticated, no matter how properly you derive keys, the attacker will hold matching keys on each substituted leg.

## 6. AES-GCM: Authenticated Encryption, Not a Digital Signature

Once you have a proper AES key, **`Cipher.getInstance("AES/GCM/NoPadding")`** protects content using an AEAD (*Authenticated Encryption with Associated Data*) cipher.

Key inputs:

- **Secret key:** symmetric AES key, e.g., 256-bit derived via HKDF.
- **Nonce/IV:** 12 bytes (96 bits) generated with `SecureRandom` in the demo; **must never repeat under the same key**. Nonce reuse in AES-GCM can catastrophically break confidentiality and integrity.
- **Plaintext:** bytes to keep confidential.
- **AAD:** unencrypted bytes authenticated alongside the ciphertext, such as protocol version, message type, or context identifier.
- **Tag:** authentication tag (128 bits in the demo), typically appended by the provider to the `doFinal` output.

Outputs:

```text
AES-GCM Encrypt(key, nonce, AAD, plaintext)
               |
               v
        ciphertext + tag

AES-GCM Decrypt(key, same nonce, same AAD, ciphertext + tag)
               |
               +--> plaintext if tag is valid
               |
               +--> authentication failure if ciphertext/tag/AAD was tampered
```

Use `GCMParameterSpec(128, nonce)` to specify a 128-bit tag and nonce; call `cipher.updateAAD(aad)` **before** processing data. When tag verification fails during decryption, **never use unauthenticated plaintext** and never treat the exception as a valid empty message.

**A GCM tag is not a digital signature.** Any party holding the same AES key can produce a valid tag; it does not identify which key holder sent the data. GCM also **does not automatically prevent replay**: an attacker can resend a valid ciphertext + nonce + tag intact. Replay protection requires sequence numbers, session state, nonce policies, or an appropriate protocol.

**Nonces and salts are not secrets**, yet they must be transmitted reliably with the message and bound to the protocol. Never reuse a fixed nonce across multiple encryptions under the same AES key; never switch to `AES/ECB` or unauthenticated encryption to "simplify" things.

## 7. Complete Java 15 Program: Three Roles and Two Tampering Checks

This program runs **in a single process** to illustrate Alice and Bob; it does not establish an authenticated network channel. It performs:

1. Generating an Ed25519 signing key pair, signing a message, and verifying; modifying the message and verifying again.
2. Generating **two independent X25519 key pairs**, running agreement in both directions, and comparing the shared secrets.
3. Using HKDF-SHA256 with a shared salt and fixed info string to derive an AES-256 key on both sides.
4. Encrypting with AES-GCM using a random 12-byte nonce and AAD; decrypting with the recipient's key.
5. Flipping one bit in `ciphertext+tag` and verifying that decryption **rejects** the tampered data.

Save the file as **`CryptoRolesDemo.java`**:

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
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class CryptoRolesDemo {
    public static void main(String[] args) throws Exception {
        byte[] message = "Thong diep mau".getBytes(StandardCharsets.UTF_8);
        KeyPair signingKeys = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(signingKeys.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(signingKeys.getPublic());
        verifier.update(message);
        System.out.println("signature valid: " + verifier.verify(signature));

        verifier.initVerify(signingKeys.getPublic());
        verifier.update("Thong diep da sua".getBytes(StandardCharsets.UTF_8));
        System.out.println("modified message accepted: "
                + verifier.verify(signature));

        KeyPair alice = KeyPairGenerator.getInstance("X25519")
                .generateKeyPair();
        KeyPair bob = KeyPairGenerator.getInstance("X25519")
                .generateKeyPair();
        byte[] aliceSecret = agree(alice.getPrivate(), bob.getPublic());
        byte[] bobSecret = agree(bob.getPrivate(), alice.getPublic());

        System.out.println("X25519 secrets match: "
                + MessageDigest.isEqual(aliceSecret, bobSecret));

        byte[] salt = new byte[32];
        SecureRandom random = new SecureRandom();
        random.nextBytes(salt);
        byte[] aliceAes = hkdfAes256(aliceSecret, salt);
        byte[] bobAes = hkdfAes256(bobSecret, salt);
        System.out.println("HKDF keys match: "
                + MessageDigest.isEqual(aliceAes, bobAes));

        byte[] nonce = new byte[12];
        random.nextBytes(nonce);
        byte[] aad = "demo-v1".getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Hello, Java 15".getBytes(StandardCharsets.UTF_8);

        Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
        encrypt.init(Cipher.ENCRYPT_MODE,
                new SecretKeySpec(aliceAes, "AES"),
                new GCMParameterSpec(128, nonce));
        encrypt.updateAAD(aad);
        byte[] ciphertextAndTag = encrypt.doFinal(plaintext);

        Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
        decrypt.init(Cipher.DECRYPT_MODE,
                new SecretKeySpec(bobAes, "AES"),
                new GCMParameterSpec(128, nonce));
        decrypt.updateAAD(aad);
        byte[] recovered = decrypt.doFinal(ciphertextAndTag);
        System.out.println("decrypted: "
                + new String(recovered, StandardCharsets.UTF_8));

        byte[] modified = ciphertextAndTag.clone();
        modified[modified.length - 1] ^= 1;
        Cipher reject = Cipher.getInstance("AES/GCM/NoPadding");
        reject.init(Cipher.DECRYPT_MODE,
                new SecretKeySpec(bobAes, "AES"),
                new GCMParameterSpec(128, nonce));
        reject.updateAAD(aad);
        try {
            reject.doFinal(modified);
            System.out.println("modified ciphertext rejected: false");
        } catch (AEADBadTagException expected) {
            System.out.println("modified ciphertext rejected: true");
        }

        Arrays.fill(aliceSecret, (byte) 0);
        Arrays.fill(bobSecret, (byte) 0);
        Arrays.fill(aliceAes, (byte) 0);
        Arrays.fill(bobAes, (byte) 0);
    }

    private static byte[] agree(PrivateKey own, PublicKey peer)
            throws GeneralSecurityException {
        KeyAgreement agreement = KeyAgreement.getInstance("X25519");
        agreement.init(own);
        agreement.doPhase(peer, true);
        return agreement.generateSecret();
    }

    // HKDF-SHA256 (RFC 5869), one 32-byte Expand block.
    private static byte[] hkdfAes256(byte[] ikm, byte[] salt)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(salt, "HmacSHA256"));
        byte[] prk = hmac.doFinal(ikm);
        try {
            hmac.init(new SecretKeySpec(prk, "HmacSHA256"));
            hmac.update("lesson-x25519-aesgcm-v1"
                    .getBytes(StandardCharsets.UTF_8));
            hmac.update((byte) 1);
            return hmac.doFinal();
        } finally {
            Arrays.fill(prk, (byte) 0);
        }
    }
}
```

Compile and run with a JDK supporting target Java 15:

```bash
javac --release 15 CryptoRolesDemo.java
java CryptoRolesDemo
```

**Exact stdout** (verified on a modern JDK, compiled with `javac --release 15`):

```text
signature valid: true
modified message accepted: false
X25519 secrets match: true
HKDF keys match: true
decrypted: Hello, Java 15
modified ciphertext rejected: true
```

### Explaining the Output

- `signature valid: true`: signature matches `"Thong diep mau"` bytes and the corresponding Ed25519 public key.
- `modified message accepted: false`: verifying the old signature against `"Thong diep da sua"` returns `false`. This is an integrity check of the **signed message**, not decryption.
- `X25519 secrets match: true`: both sides computed the same shared secret from their own private key and the peer's public key. **No identity assurance** of the peer is provided in this demo.
- `HKDF keys match: true`: identical shared secret, salt, and info yield the same 32-byte AES key.
- `decrypted: Hello, Java 15`: AES-GCM recovers plaintext when given the matching key, nonce, AAD, and ciphertext+tag.
- `modified ciphertext rejected: true`: flipping one bit in ciphertext+tag causes GCM authentication to fail; on the demo's JDK/provider, `AEADBadTagException` is thrown.

**Why is the output deterministic despite random keys?** The program never prints private keys, shared secrets, signatures, AES keys, salts, nonces, or ciphertexts. Those random bytes change on every run, while the boolean checks and recovered plaintext remain deterministic.

**Proper providers are required:** The JDK used for testing includes `Ed25519`, `X25519`, `HmacSHA256`, and `AES/GCM/NoPadding`. Other Java distributions may have different policies or providers; in real deployment environments, check which algorithms are supported by the configured providers. Never treat `NoSuchAlgorithmException` as a reason to downgrade to a weaker algorithm.

### 7.1. HKDF in the Demo Uses One Block, Not General HKDF

In `hkdfAes256(...)`:

```text
PRK    = HMAC-SHA256(salt, ikm)
AESKey = HMAC-SHA256(PRK, UTF8("lesson-x25519-aesgcm-v1") || 0x01)
```

HMAC-SHA256 outputs 32 bytes, matching the AES-256 key size used here. If a system needs multiple keys, bidirectional keys, or other lengths, it must implement the full RFC 5869 HKDF-Expand specification (multiple blocks, counter) and protocol domain separation; **do not casually tweak a counter byte and share material improperly across keys**.

Calling `Arrays.fill(...)` in the example is merely a best-effort zeroing of byte arrays directly accessible to the code. It **does not guarantee** wiping all copies of keys inside the JVM, `KeyPair` objects, providers, or system memory. Real code needs key storage, lifecycle, and destruction policies suited to the libraries and hardware in use.

## 8. Combining All Three Primitives into a Real Protocol

A custom application protocol must answer questions that the program in Section 7 **does not** solve:

| Question | Why does it matter? | Approach |
| --- | --- | --- |
| How is Alice's Ed25519 public key trusted? | If an attacker swaps the verification key, their signature can also verify as `true` | PKI/verified certificates, pinning, protected key registry |
| Which X25519 public key truly belongs to the Alice ↔ Bob session? | X25519 produces a shared secret without peer authentication | Sign/verify the transcript or use an authenticated key exchange (AKE) protocol |
| Are roles, protocol version, and negotiated algorithms distinguished? | Prevents role confusion, context confusion, and downgrade attacks | Transcript includes version, identities, algorithm IDs, both XDH public keys, and appropriate nonces/randomness |
| When do AES keys rotate? | Limits exposure if a key leaks or approaches nonce limits | KDF separates directions and sessions; rekey/rotate per protocol |
| How are GCM nonces managed? | Reusing a nonce with the same key is a severe failure | Counters/nonce schemes proven unique; avoid multiple workers reusing the same key+nonce pair |
| What if an attacker replays an old ciphertext? | The GCM tag on an old ciphertext can still be valid | Sequence numbers, replay windows, session state, timestamps, or protocol-level replay checks |
| What non-secret metadata must be protected? | Altering headers or session config can change data meaning | Use `updateAAD(...)` and/or sign the transcript in a deterministic format |
| In what format is key material sent over the wire? | Raw bytes, encoded public keys, and protocol framing differ | Standardize encoding and parsing; JCA `PublicKey.getEncoded()` typically uses X.509 SubjectPublicKeyInfo rather than raw 32 bytes |

### Example Authenticated Handshake Model (Design Level)

Suppose Alice and Bob already have a way to **trust Ed25519 identity public keys**. A simple conceptual model for combining them:

```text
Alice generates ephemeral X25519 keypair A
Bob   generates ephemeral X25519 keypair B

Construct an unambiguous length/field-delimited transcript:
  protocol-id, version, Alice/Bob roles,
  identity IDs, A.public, B.public,
  nonce/algorithm negotiation

Alice signs the transcript with her Ed25519 identity private key
Bob verifies the signature with Alice's trusted Ed25519 identity public key
(If mutual authentication is needed, Bob also signs and Alice verifies.)

Both sides compute X25519 A.private x B.public / B.private x A.public
Derive AES keys with HKDF, binding transcript/protocol/direction
Encrypt payloads with AES-GCM using unique nonces; AAD binds metadata
Track sequence numbers, prevent replay, and handle authentication failures
```

**This is an architectural sketch, not a formally verified protocol specification.** Any real protocol must rigorously specify step ordering, verification conditions, unambiguous encoding, downgrade resistance, error handling, nonce limits, and forward secrecy properties. For HTTP or client–server connections, **TLS 1.3** already addresses these aspects at the protocol layer; do not build a "homebrew TLS" out of raw JCA primitives.

**Forward secrecy** does not appear automatically just because "X25519" is used. It requires ephemeral keys, session authentication, and proper lifecycle/deletion of ephemeral private keys per protocol. Ed25519 and X25519 are also not **quantum-resistant** algorithms; if your system has post-quantum requirements, evaluate supported protocols and algorithms suited to your current environment.

## 9. Common Misconceptions

1. **"EdDSA encrypts plaintext with the private key."** False. EdDSA produces a signature; the original data remains readable unless encrypted separately.
2. **"Verify true means the sender identity is guaranteed."** Insufficient. The public verification key must be authenticated and bound to the expected identity.
3. **"X25519 is just Ed25519 under a different API name."** False. Their purposes, key types, and operations differ. Generate separate key pairs for each algorithm.
4. **"The shared secret is the encrypted message."** False. The shared secret is input for key derivation; it does not protect payloads without separate encryption.
5. **"X25519 prevents man-in-the-middle attacks on its own."** False. Unauthenticated public keys can be replaced in transit.
6. **"HMAC-SHA256/HKDF automatically authenticates the peer."** False. A KDF only transforms secret/keying material; it does not bind trusted identity unless designed into the protocol.
7. **"Using the shared secret directly as an AES key is convenient and fine."** Avoid this in new designs; use a protocol-defined KDF to separate keys, purposes, directions, and contexts.
8. **"AES-GCM only needs a key; a fixed nonce is fine."** False. **Never reuse a `(key, nonce)` pair**.
9. **"A GCM tag is the sender's digital signature."** False. Any party possessing the same symmetric key can generate a valid tag.
10. **"GCM encryption prevents replay attacks automatically."** False. Valid ciphertexts can be replayed; protocol-level replay protection is required.
11. **"You can decrypt and ignore `AEADBadTagException`."** False. If tag authentication fails, the data is untrusted and must never be used as valid plaintext.
12. **"Base64-encoding a message encrypts it."** False. Base64 is an encoding; it provides neither secrecy nor authenticity.
13. **"You can sign only the X25519 public key without extra metadata."** Insufficient for most protocols. You must bind both keys, roles, version, and context to prevent key-swap or downgrade attacks.
14. **"Just using JCA primitives makes the protocol secure."** False. JCA supplies correct cryptographic primitives, while session security depends on authentication, KDFs, nonces, transcripts, replay protection, key lifecycles, and implementation.
15. **"Logging all secrets makes debugging easier and is okay."** False. Keep private signing keys, private XDH keys, derived keys, and shared secrets out of logs and telemetry; log only test statuses or permitted non-sensitive metadata.

## 10. Checklist for Choosing the Right API

When designing a feature requiring security:

1. **Need to prove origin and detect data tampering?** Choose `Signature.getInstance("Ed25519")` (or Ed448 as required), and manage the signing private key and trusted verifying public key.
2. **Need two parties to agree on a shared secret?** Choose `KeyPairGenerator.getInstance("X25519")` and `KeyAgreement.getInstance("X25519")`, paired with proper peer/public-key authentication.
3. **Need an AES key from a shared secret?** Derive it with HKDF and align salt, info, context, and data format on both sides.
4. **Need plaintext confidentiality and ciphertext tampering detection?** Choose an AEAD such as `Cipher.getInstance("AES/GCM/NoPadding")`, align key/nonce/tag and AAD contracts, and guarantee nonce uniqueness per key.
5. **Need an end-to-end protocol?** Consider TLS 1.3 or an audited design; ensure handshake authentication, transcript formatting, anti-replay, key separation, and error handling.
6. **Storing or transmitting keys over a network?** Use standard encodings and structures; never transmit private keys and never treat a "public" key as "already authenticated."
7. **Need tests?** Test valid signatures and modified messages; verify both XDH sides produce identical secrets; verify both KDF sides produce identical keys; verify GCM decryption works and tampered ciphertext or AAD is rejected; also test peer-key substitution and nonce reuse handling at the protocol level.

Do not repurpose a signature primitive as encryption, or force an API into another role simply because the algorithms share elliptic-curve mathematics.

## 11. Self-Check Questions with Answers

**Q1.** Alice signs a file with Ed25519 and sends both the file and signature over the Internet. Can an eavesdropper read the file's contents?

**Answer:** **Yes**, if the file is not encrypted. Ed25519 lets Bob verify authenticity under a trusted public key and file integrity, but it does not conceal the file's bytes.

**Q2.** Alice and Bob use X25519 and both compute the same shared secret. Does that prove they are actually talking to each other?

**Answer:** **No**. X25519 derives a secret from whatever key pairs were supplied; if an attacker substitutes public keys, both parties may establish connections with the attacker. Peer key / handshake authentication is required.

**Q3.** Why is HKDF needed after X25519?

**Answer:** To derive from the shared secret one or more keys of defined length, purpose, and context, separating roles via `salt`/`info`. HKDF does not replace public key authentication.

**Q4.** Can `Signature.getInstance("Ed25519")` be used with a key pair generated by `KeyPairGenerator.getInstance("X25519")`?

**Answer:** **No**. Those are two distinct key types and algorithms with different purposes. Use an Ed25519 key pair for digital signatures; use an X25519 key pair for key agreement.

**Q5.** Can you use a fixed GCM nonce for every encryption when the key stays the same?

**Answer:** **No**. Reusing a nonce in AES-GCM with the same key is a severe security flaw; you need a nonce strategy that guarantees uniqueness per key.

**Q6.** An AES-GCM message decrypts and passes tag verification. Does that automatically prove Bob received it from **the specific sender Alice**?

**Answer:** **No** without session authentication. The tag proves the creator held the matching key, not which party among key holders sent it. Key exchange/identity authentication is required.

**Q7.** An attacker resends an intact ciphertext, nonce, tag, and AAD that were previously valid. Does AES-GCM automatically detect the replay?

**Answer:** **No**. The tag can still be valid. Replays must be detected using sequence numbers, session state, or protocol-level mechanisms.

**Q8.** In the demo program, if you modify `message` before calling `Signature.verify` while keeping the original signature, what is the result?

**Answer:** `false` (for the tampered input shown in the program). If you modify `ciphertext+tag` before AES-GCM decryption, the provider in the test throws `AEADBadTagException`.

**Completion criteria:** You can explain the distinct roles of **EdDSA signatures**, **XDH key exchange**, **HKDF key derivation**, and **AES-GCM authenticated encryption**; avoid misusing keys or APIs; and clearly identify the remaining concerns of **trust, MITM, nonces, replay, and protocol design**.

## 12. Current Official Documentation and Standards

- [OpenJDK JEP 339 – Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339): EdDSA in Java 15, Ed25519/Ed448, and API scope.
- [OpenJDK JEP 324 – Key Agreement with Curve25519 and Curve448](https://openjdk.org/jeps/324): X25519/X448 for XDH, distinct from signatures.
- [Java SE 15 – Standard Algorithm Names](https://docs.oracle.com/en/java/javase/15/docs/specs/security/standard-names.html): names for `Signature`, `KeyPairGenerator`, `KeyAgreement`, `Cipher`, and `Mac`.
- [Java SE 15 – JDK Providers Documentation](https://docs.oracle.com/en/java/javase/15/security/oracle-providers.html): EdDSA/XDH implementations and parameters in built-in providers.
- [Java SE 25 – Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): cross-reference for algorithm names still documented in modern Java.
- [Java SE 25 – `java.security.Signature`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): signing/verifying and `Signature` state handling.
- [Java SE 25 – `javax.crypto.KeyAgreement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KeyAgreement.html): `init`, `doPhase`, `generateSecret`.
- [Java SE 25 – `javax.crypto.Cipher`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/Cipher.html): AES-GCM, AAD, `doFinal`, and nonce requirements.
- [RFC 8032 – Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032): definition of Ed25519 and Ed448.
- [RFC 7748 – Elliptic Curves for Security](https://www.rfc-editor.org/rfc/rfc7748): X25519, X448, and key exchange.
- [RFC 5869 – HKDF](https://www.rfc-editor.org/rfc/rfc5869): Extract/Expand rules with salt and info.
- [NIST SP 800-38D – Galois/Counter Mode (GCM)](https://csrc.nist.gov/pubs/sp/800/38/d/final): GCM mode and security requirements for choosing IVs.

**Key takeaway:** **EdDSA signs data; XDH agrees on a shared secret; HKDF turns secrets into keys; AES-GCM encrypts and authenticates ciphertext.** They can be combined, but never substituted for one another. A genuinely secure connection additionally requires **public key trust, handshake authentication, nonce/key management, and replay protection**.
