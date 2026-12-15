# Distinguishing Key Encapsulation Mechanisms from Key Agreement and Data Encryption

## 1. Objectives and current API status in Java

In the **ML-KEM Key Encapsulation** chapter of module `JAVA_VERSION_JAVA24`, the most important goal is distinguishing three operations: **key establishment**, **Diffie–Hellman-style key agreement**, and **message encryption**. After this lesson, you will be able to:

1. Accurately describe the roles of a **Key Encapsulation Mechanism (KEM)**: generating a key pair on the receiver side, encapsulating on the sender side, and decapsulating on the receiver side.
2. Distinguish KEM outputs—a **shared secret** and an **encapsulation message (KEM ciphertext)**—without confusing this ciphertext with encrypted application data.
3. Compare KEM with `KeyAgreement` (such as X25519/ECDH) and `Cipher` (such as AES-GCM) in Java.
4. Use standard APIs—`KeyPairGenerator`, `javax.crypto.KEM`, `KeyAgreement`, `Cipher`, and `Mac`—to observe the end-to-end data flow on **JDK 24**, without preview flags.
5. Explain why **public key / identity authentication**, a **KDF**, **AEAD**, proper key lifecycle management, and a **complete key-exchange protocol** are required.
6. Identify the difference between **JEP 496 (Java 24, ML-KEM primitive)** and **JEP 527 (Java 27, TLS 1.3 hybrid key exchange)**.

> **Status as of November 29, 2026:** `javax.crypto.KEM` has been a standard API since **Java 21 — JEP 452**. **Java 24 — JEP 496** adds the **ML-KEM** implementation of **NIST FIPS 203** via the `SunJCE` provider, under the names `ML-KEM`, `ML-KEM-512`, `ML-KEM-768`, and `ML-KEM-1024`. This is a **cryptographic implementation usable through standard APIs**, not a preview or incubator feature. Java 24 also introduced the **KDF API in preview (JEP 478)**; `javax.crypto.KDF` became **standard in Java 25 (JEP 510)**. **Java 27 — JEP 527** adds hybrid ML-KEM + ECDHE in SunJSSE **TLS 1.3**, with `X25519MLKEM768` preferred by default when both sides support it. **Having the ML-KEM API in Java 24 does not mean Java 24 TLS automatically uses ML-KEM.**

Java 24 is a non-LTS release past its regular update window. For new production systems, choose a vendor-supported JDK, verify the security provider, and test your protocol on the target JDKs. The FIPS 203 concepts and the distinction among KEM, key agreement, and AEAD continue to apply to current Java releases.

## 2. Three cryptographic tasks often grouped together as "key exchange"

| Task | Question Addressed | Primary Inputs | Outputs | Typical Java API |
|---|---|---|---|---|
| **KEM — key encapsulation** | How does the sender generate a **shared secret** that the receiver holding a private key can recover? | Receiver's public key, randomness; receiver holds private key | Shared secret on both sides and transmitted **encapsulation bytes** | `KEM`, `KEM.Encapsulator`, `KEM.Decapsulator` |
| **DH-style key agreement** | How do two parties use **their own key pair and the other party's public key** to agree on a shared secret? | Own private key, peer's public key | Shared secret on both sides | `KeyAgreement` + `KeyPairGenerator`, e.g., X25519 |
| **Symmetric data encryption** | How is **plaintext** transformed into **application ciphertext** using an established key? | Symmetric key, nonce/IV, plaintext, AAD (if any) | Encrypted payload and authentication tag | `Cipher` with `AES/GCM/NoPadding` |

**They do not replace one another.** Both KEM and key agreement fall under **key establishment** broadly. The difference lies in the **mechanism**: in a KEM, one party encapsulates to the other party's public key and sends an encapsulation message; in a DH protocol, both parties typically contribute secret key material, exchange public keys, and compute the secret via `doPhase`. Once a shared secret is established, a secure protocol normally feeds it into a **KDF** to derive keys for **AEAD** or other purposes.

They also differ from **digital signatures**:

- **ML-KEM (FIPS 203 / JEP 496):** establishes a shared secret, with properties designed to resist standardized classes of quantum attacks.
- **ML-DSA (FIPS 204 / JEP 497):** signs and verifies signatures to authenticate message origin and integrity.
- **AES-GCM:** encrypts data and detects tampering using an already established secret key.

A program that merely calls `KEM.encapsulate()` **has not authenticated identity**, **has not encrypted any payload**, and **is not a complete secure protocol**.

## 3. ML-KEM data flow: where are the two keys?

Two-party diagram for **Alice (sender)** and **Bob (receiver)**:

```text
BOB / RECEIVER                              ALICE / SENDER
------------------                          --------------------------
KeyPairGenerator("ML-KEM")
     |
     +-- public key -----------------------> Receives Bob's public key
     |
     +-- private key (KEPT SECRET)          KEM.newEncapsulator(publicKey)
                                                  |
                                           encapsulate() produces:
                                              + K_sender (secret)
                                              + c (encapsulation bytes)
                                                  |
Receives c <---------------------------------- sends c only
     |
KEM.newDecapsulator(privateKey)
     |
decapsulate(c)
     |
K_receiver (secret)

K_sender == K_receiver (when protocol/keys/ciphertext match)
      |
      +----> KDF with salt/context  ----> AES keys for each side
      |
      +----> AES-GCM: sender encrypts, receiver decrypts + verifies tag
```

**Never transmit `K_sender` or `K_receiver` over the network.** The sender sends only **`c = encapsulated.encapsulation()`** and whatever public metadata the protocol requires, such as version, algorithm, IV, and KDF salt. The receiver uses its **private key** to recover the secret.

**The KEM ciphertext `c` is not the ciphertext of a file, JSON payload, or HTTP request body.** It is a cryptographic message for **key establishment**. Even though FIPS 203 calls it a *ciphertext*, its purpose is not to encrypt arbitrary plaintext strings.

### Why shouldn't it be explained as "RSA-encrypting an existing AES key"?

The common phrasing "KEM encrypts an AES key to send it" can help picture the goal, but **it does not accurately describe the ML-KEM interface**. In the Java API:

- `encapsulate()` **creates a fresh shared secret** along with its encapsulation data.
- The sender does not pass an arbitrary application-chosen AES key as input to `encapsulate()`.
- The receiver decapsulates **those exact encapsulation bytes** to recover the corresponding shared secret.
- You typically pass the shared secret through a KDF to derive **AES keys, authentication keys, or per-direction keys**.

KEM differs from **key wrapping** (`AESWrap`) and from general **public-key encryption**. Never call `Cipher.getInstance("ML-KEM")` to encrypt payloads.

## 4. The three ML-KEM parameter sets and how to choose

NIST **FIPS 203** standardizes three parameter sets:

| Parameter Set | NIST Security Level | Public Encapsulation Key Size* | Encapsulation Message `c`* | Shared Secret |
|---|---:|---:|---:|---:|
| **ML-KEM-512** | Category 1 | 800 bytes | 768 bytes | 32 bytes |
| **ML-KEM-768** | Category 3 | 1,184 bytes | 1,088 bytes | 32 bytes |
| **ML-KEM-1024** | Category 5 | 1,568 bytes | 1,568 bytes | 32 bytes |

*These are **primitive raw sizes per FIPS 203**, not the X.509/PKCS#8 byte array lengths returned by `PublicKey.getEncoded()`/`PrivateKey.getEncoded()` (which may include metadata/DER).

The numbers **512/768/1024 are parameter set names**, **not** the shared secret length in bits, nor do they correspond directly to RSA-512/768/1024. Regardless of which set you choose, the FIPS 203 shared secret is **256 bits (32 bytes)**.

`ML-KEM-768` is the default choice for `KeyPairGenerator("ML-KEM")` in SunJCE on JDK 24–27. However, when designing a protocol, **select the parameter set explicitly** to avoid ambiguity across providers or configurations:

```java
KeyPairGenerator kpg = KeyPairGenerator.getInstance("ML-KEM");
kpg.initialize(NamedParameterSpec.ML_KEM_768);
KeyPair receiverKeys = kpg.generateKeyPair();
```

The constants `NamedParameterSpec.ML_KEM_512`, `ML_KEM_768`, and `ML_KEM_1024` were added in **Java 24**. Algorithm availability can depend on the vendor, provider, JDK image, and security policy; verify it during deployment.

**Practical selection:** higher security levels incur larger public keys, private keys, encapsulation messages, and computation costs. Do not automatically pick 1024 just because it is the largest number; security requirements and protocol compatibility are the main drivers. For standardized protocols such as hybrid TLS, use the **named groups supported by the protocol**, rather than inventing parameter sets in the handshake.

## 5. Java APIs you need to know

### 5.1. `KeyPairGenerator`: receiver's keys

```java
KeyPairGenerator kpg = KeyPairGenerator.getInstance("ML-KEM");
kpg.initialize(NamedParameterSpec.ML_KEM_768);
KeyPair kp = kpg.generateKeyPair();

PublicKey encapsulationKey = kp.getPublic();
PrivateKey decapsulationKey = kp.getPrivate();
```

`PublicKey` must be **authenticated as belonging to the intended receiver**, not simply accepted from any endpoint. `PrivateKey` must be protected with appropriate key management (HSM/KeyStore when supported by the provider, access control, rotation, and backups matching system requirements).

### 5.2. `KEM`: generating the shared secret and encapsulation message

```java
KEM kem = KEM.getInstance("ML-KEM");

// Sender, holding Bob's verified public key:
KEM.Encapsulator sender = kem.newEncapsulator(kp.getPublic());
KEM.Encapsulated result = sender.encapsulate();

SecretKey senderSecret = result.key();
byte[] wireEncapsulation = result.encapsulation();

// Receiver, holding Bob's private key and the received bytes:
KEM.Decapsulator receiver = kem.newDecapsulator(kp.getPrivate());
SecretKey receiverSecret = receiver.decapsulate(wireEncapsulation);
```

`KEM.getInstance`, `newEncapsulator`, `encapsulate`, `newDecapsulator`, and `decapsulate` are standardized API methods; ML-KEM was added as an **algorithm/provider implementation** in Java 24.

`KEM.Encapsulated` holds three components: `key()` (**secret**), `encapsulation()` (**public message transmitted on the wire**), and `params()` (algorithm-specific metadata). Never send the `KEM.Encapsulated` object or `key()` verbatim to the peer; **serialize only what the protocol explicitly permits**.

### 5.3. `KeyAgreement`: no `encapsulate()` step

In Diffie–Hellman-style X25519, both sides generate key pairs and compute the secret from **their own private key** and **the other side's public key**:

```java
KeyPairGenerator kpg = KeyPairGenerator.getInstance("X25519");
KeyPair alice = kpg.generateKeyPair();
KeyPair bob = kpg.generateKeyPair();

KeyAgreement a = KeyAgreement.getInstance("X25519");
a.init(alice.getPrivate());
a.doPhase(bob.getPublic(), true);
byte[] aliceSecret = a.generateSecret();

KeyAgreement b = KeyAgreement.getInstance("X25519");
b.init(bob.getPrivate());
b.doPhase(alice.getPublic(), true);
byte[] bobSecret = b.generateSecret();
```

This is an **illustrative snippet inside a method**. Both secret arrays will match when both parties have matching key material, but **never transmit them over the network**. This X25519 example is a **classical** key agreement mechanism and makes no claim of resisting a sufficiently powerful quantum computer. When used in a protocol, you still need public key authentication and a KDF before deriving session keys.

### 5.4. `Cipher`: AES-GCM using the derived secret

```java
SecretKey aesKey = ...; // AES key derived from a KDF, not an ML-KEM public key.
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(Cipher.ENCRYPT_MODE, aesKey, new GCMParameterSpec(128, nonce));
cipher.updateAAD(protocolContext);
byte[] applicationCiphertext = cipher.doFinal(plaintext);
```

`applicationCiphertext` is the **encrypted application data**, typically consisting of the ciphertext plus the GCM authentication tag. The receiver needs the **same AES key, nonce, and AAD** to verify the tag and decrypt. **A GCM nonce must be unique for every encryption under the same key**; reuse can compromise security. `AES/GCM/NoPadding` differs from `AES/ECB` and must not be replaced with an unauthenticated mode.

## 6. Complete Java 24 program: ML-KEM → HKDF → AES-GCM

This lab separates the roles of **Bob (receiver)** and **Alice (sender)** inside **a single process** to learn the APIs without building a custom network protocol. This is **not an audited network protocol**: the public key is passed directly in memory without certificate, signature, or PKI authentication.

Create **`MlKemAeadDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KEM;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class MlKemAeadDemo {

    private static final SecureRandom RNG = new SecureRandom();

    // Domain separation across key uses. Real protocols must bind
    // identities, version, algorithms, and transcript of both peers.
    private static final byte[] KDF_INFO =
            "demo-v1|ML-KEM-768|AES-256-GCM|app-to-receiver"
                    .getBytes(StandardCharsets.UTF_8);

    private static final byte[] AAD =
            "demo-v1|message-type=profile"
                    .getBytes(StandardCharsets.UTF_8);

    // HKDF-SHA256 (RFC 5869): Extract then Expand one block (32 bytes).
    // Uses standard Mac to run on JDK 24 WITHOUT enabling the preview KDF API.
    static SecretKey deriveAesKey(SecretKey shared, byte[] salt)
            throws GeneralSecurityException {

        byte[] ikm = shared.getEncoded();
        if (ikm == null) {
            throw new GeneralSecurityException(
                    "Non-exportable key: need provider-compatible KDF");
        }

        try {
            Mac extract = Mac.getInstance("HmacSHA256");
            extract.init(new SecretKeySpec(salt, "HmacSHA256"));
            byte[] prk = extract.doFinal(ikm);

            try {
                Mac expand = Mac.getInstance("HmacSHA256");
                expand.init(new SecretKeySpec(prk, "HmacSHA256"));
                expand.update(KDF_INFO);
                expand.update((byte) 1); // HKDF block counter
                byte[] okm = expand.doFinal(); // 32 bytes

                try {
                    return new SecretKeySpec(okm, "AES");
                } finally {
                    Arrays.fill(okm, (byte) 0);
                }
            } finally {
                Arrays.fill(prk, (byte) 0);
            }
        } finally {
            Arrays.fill(ikm, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        // Bob: generate an ML-KEM-768 key pair and retain the private key.
        KeyPairGenerator kpg = KeyPairGenerator.getInstance("ML-KEM");
        kpg.initialize(NamedParameterSpec.ML_KEM_768, RNG);
        KeyPair bobKeys = kpg.generateKeyPair();

        // Alice: Bob's public key is trusted in this demo.
        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulated result =
                kem.newEncapsulator(bobKeys.getPublic(), RNG)
                   .encapsulate();

        SecretKey senderSecret = result.key();
        byte[] encapsulation = result.encapsulation();

        // Alice generates public metadata for KDF/GCM.
        byte[] salt = new byte[32];
        byte[] iv = new byte[12];  // 96-bit nonce
        RNG.nextBytes(salt);
        RNG.nextBytes(iv);

        SecretKey aliceAesKey = deriveAesKey(senderSecret, salt);
        byte[] plaintext =
                "Thong diep ML-KEM -> HKDF -> AES-GCM"
                        .getBytes(StandardCharsets.UTF_8);

        Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
        encrypt.init(Cipher.ENCRYPT_MODE, aliceAesKey,
                new GCMParameterSpec(128, iv));
        encrypt.updateAAD(AAD);
        byte[] encryptedMessage = encrypt.doFinal(plaintext);

        // On the wire Alice sends: encapsulation, salt, iv,
        // encryptedMessage, protocol version, and public metadata.
        // NEVER send senderSecret or aliceAesKey.

        // Bob: decapsulate using Bob's PRIVATE KEY.
        SecretKey receiverSecret =
                kem.newDecapsulator(bobKeys.getPrivate())
                   .decapsulate(encapsulation);
        SecretKey bobAesKey = deriveAesKey(receiverSecret, salt);

        Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
        decrypt.init(Cipher.DECRYPT_MODE, bobAesKey,
                new GCMParameterSpec(128, iv));
        decrypt.updateAAD(AAD);
        byte[] recovered = decrypt.doFinal(encryptedMessage);

        if (!Arrays.equals(plaintext, recovered)) {
            throw new AssertionError("Payload mismatch");
        }

        System.out.println("KEM algorithm: " + kem.getAlgorithm());
        System.out.println("Encapsulation bytes: " + encapsulation.length);
        System.out.println("AES-GCM decryption succeeded: "
                + new String(recovered, StandardCharsets.UTF_8));
        // Never print secret keys, private keys, HKDF output, or sensitive
        // plaintext in a real application.
    }
}
```

Compile and run **on JDK 24**:

```bash
java --version
javac --version
javac MlKemAeadDemo.java
java MlKemAeadDemo
```

**No `--enable-preview` needed.** This example intentionally uses `javax.crypto.Mac` to implement a minimal HKDF-SHA256 using APIs already stable prior to JDK 24. `javax.crypto.KDF` and `HKDFParameterSpec` are **preview in JDK 24**, so they are avoided in an example meant to run without preview flags.

When run successfully with a SunJCE provider supporting ML-KEM, the output looks like:

```text
KEM algorithm: ML-KEM
Encapsulation bytes: 1088
AES-GCM decryption succeeded: Thong diep ML-KEM -> HKDF -> AES-GCM
```

`1088` is the encapsulation message size of **ML-KEM-768 per FIPS 203**. The byte length of `PublicKey.getEncoded()` may differ from the raw encapsulation public key length due to X.509/DER formatting. Do not infer the algorithm from an application-measured key size; the protocol must identify the parameter set explicitly.

**Why is the code split into three stages?**

1. `encapsulate` generates `senderSecret` and `encapsulation`: this is **KEM**.
2. `deriveAesKey` uses HKDF to derive an **AES-256 key from the shared secret**, separating purposes via `KDF_INFO`.
3. `Cipher.doFinal` produces the **payload** ciphertext and authentication tag: this is **AEAD**.

The receiver repeats step 1 via `decapsulate`, then runs the same KDF and `Cipher.DECRYPT_MODE`. If the payload, AAD, or IV is altered, AES-GCM typically throws `AEADBadTagException` in `doFinal`. If the **encapsulation bytes** are modified while keeping a valid length, **do not assume `decapsulate` will always throw**: ML-KEM uses **implicit rejection**, which can produce a different shared secret so that the AEAD verification step fails afterward. Do not treat a decapsulation exception as a sufficient attack-detection mechanism.

### Why isn't this example production-ready?

- Bob's public key is taken directly from `bobKeys` and is **not authenticated** via PKI or signatures.
- The protocol does not bind **Alice/Bob identities, version, negotiated algorithms, transcript, replay protection, version downgrade protection**, traffic directionality, or session key rotation.
- Each message in the example uses **a new encapsulation and random nonce**. If extended to a long-lived session, strict **per-AES-key nonce uniqueness** and explicit rekeying rules are required; a 12-byte random IV is not a substitute for proper protocol design at high volume.
- The demo calls `SecretKey.getEncoded()` to feed material into HKDF. Provider/hardware **non-exportable keys** may return `null`. In real deployments, prefer the **provider-compatible KDF API** on JDK 25+ or an HSM-compatible KDF mechanism.
- This snippet does not replace TLS 1.3 or a security-reviewed protocol. **Do not invent a custom key-transport protocol** when standard protocols exist.

## 7. Direct comparison with X25519 `KeyAgreement`

In this JDK 24 example, **X25519** uses two independent key pairs; each side combines its own private key with the peer's public key. Create **`X25519AgreementDemo.java`**:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.KeyAgreement;

public class X25519AgreementDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("X25519");
        KeyPair aliceKeys = generator.generateKeyPair();
        KeyPair bobKeys = generator.generateKeyPair();

        KeyAgreement alice = KeyAgreement.getInstance("X25519");
        alice.init(aliceKeys.getPrivate());
        alice.doPhase(bobKeys.getPublic(), true);
        byte[] aliceSecret = alice.generateSecret();

        KeyAgreement bob = KeyAgreement.getInstance("X25519");
        bob.init(bobKeys.getPrivate());
        bob.doPhase(aliceKeys.getPublic(), true);
        byte[] bobSecret = bob.generateSecret();

        try {
            System.out.println("Both derive same secret: "
                    + MessageDigest.isEqual(aliceSecret, bobSecret));
        } finally {
            Arrays.fill(aliceSecret, (byte) 0);
            Arrays.fill(bobSecret, (byte) 0);
        }
    }
}
```

```bash
javac X25519AgreementDemo.java
java X25519AgreementDemo
```

Expected output:

```text
Both derive same secret: true
```

Operational differences:

| Aspect | ML-KEM | X25519 Key Agreement |
|---|---|---|
| Keypair generation | Receiver generates the key pair needed to decapsulate | In this example, **both sides** generate a key pair |
| Data transmitted | Sender needs receiver's public key and sends **encapsulation bytes** | Both sides exchange public keys |
| Shared secret computation | `encapsulate()` / `decapsulate()` | `KeyAgreement.init()` / `doPhase()` / `generateSecret()` |
| Shared secret sent on the wire? | **No** | **No** |
| Algorithmic quantum resistance | **ML-KEM** is lattice-based, NIST FIPS 203 | **Pure X25519** is not algorithmically quantum-resistant |
| Built-in identity authentication? | **Not automatically** | **Not automatically** |
| Encrypts JSON/files/requests? | **Not directly** | **Not directly** |
| What is typically needed next? | KDF → AEAD + authentication/protocol | KDF → AEAD + authentication/protocol |

Broadly speaking, both establish a shared secret that can be used to protect data. However, **never call `KeyAgreement.getInstance("ML-KEM")`**: on JDK 24, ML-KEM lives under `KEM`, not the `KeyAgreement` engine.

## 8. KEM does not guarantee identity: authentication and MITM protection are required

An attacker can replace **Bob's public key** with their own public key in transit. Alice will validly encapsulate to the **fake key**, and the attacker will decapsulate the shared secret and read the payload if the protocol does not authenticate public keys.

```text
Alice --------------------> Bob
      "Here is Bob's public key"
        |
        X  Attacker substitutes attacker's public key
        |
Alice encapsulates -> attacker decapsulates the secret
```

**ML-KEM cannot tell Bob's legitimate public key apart from an attacker's public key.** Real systems therefore require one or more mechanisms:

- Certificate chains/PKI and hostname/identity verification as in TLS.
- Digital signatures over the **public key and transcript** in a standardized protocol; ML-DSA belongs to the signature family, and a system must validate trust chains and certificate policies.
- Public-key pinning or an authenticated key-distribution channel.
- **Replay** protection, **downgrade** protection, and binding of **algorithms, parameters, identities, and session** into the KDF/transcript.

**Never use an unauthenticated checksum or SHA-256 hash as a substitute for identity verification.** An attacker can simply attach the hash of their substituted public key and pass the check.

### Forward secrecy must be designed in; it does not appear automatically

If a receiver retains a **static** ML-KEM private key for years and that key is later compromised, an adversary who recorded past encapsulation messages can recover the corresponding shared secrets. **Standalone ML-KEM with a static receiver key does not automatically provide perfect forward secrecy.**

A protocol needs **ephemeral keys, key deletion, and session-lifetime limits**, combining mechanisms such as hybrid key establishment where appropriate. Do not simply swap RSA for ML-KEM and claim all past sessions now have forward secrecy.

## 9. ML-KEM and data encryption: AEAD remains indispensable

A practical end-to-end encryption architecture may include the following layers:

```text
[Authenticated peer public key]
             |
             v
[ML-KEM encapsulation] ----- wire: encapsulation message
             |
             v
[Shared secret key material]  (DO NOT send)
             |
             v
[HKDF + protocol context, salt, session binding]
             |
             v
[Traffic keys: client->server / server->client]
             |
             v
[AES-GCM or ChaCha20-Poly1305]
             |
             v
[Payload ciphertext + auth tag + nonce/AAD metadata]
```

**Why is a KDF needed?** A KDF can derive multiple **purpose-separated** keys, bind them to session/protocol context, and format them properly for downstream algorithms. On **JDK 24**, a standardized KDF API **was not yet finalized**: `javax.crypto.KDF` is preview under JEP 478, while stable `Mac` APIs can implement RFC 5869 HKDF. On **JDK 25+**, `javax.crypto.KDF` is standard per JEP 510 and should be preferred to reduce custom cryptographic code.

**Why use AEAD?** AES-GCM not only conceals content but also verifies **ciphertext integrity/authenticity under the shared key**. However, if an attacker substituted the public key during key establishment, they hold the matching key: AEAD **cannot fix missing identity authentication**.

**Why not reuse the same key in both directions?** For a bidirectional session, derive separate sender/receiver traffic keys bound to role, direction, transcript, and epoch. If using the same AES key across multiple messages, nonces **must never repeat**. Avoid using a long-lived exchange key for both data encryption and unseparated MACs.

## 10. Version compatibility: having the ML-KEM primitive does not mean hybrid TLS

| JDK | Status Related to ML-KEM / KDF / TLS |
|---|---|
| **JDK 21** | `javax.crypto.KEM` is **standard** (JEP 452), but **SunJCE lacks JEP 496 native ML-KEM** |
| **JDK 24** | JEP 496: SunJCE implements ML-KEM; JEP 497: ML-DSA; JEP 478 KDF API is **preview** |
| **JDK 25** | JEP 510: `javax.crypto.KDF` is **final/standard**. **Specific updates from some vendors** may receive hybrid TLS backports; do not infer solely from version 25.0.0 |
| **JDK 26** | ML-KEM, ML-DSA, and KDF remain available; verify the actual TLS implementation/build/provider |
| **JDK 27** | JEP 527: **hybrid TLS 1.3** via SunJSSE; `X25519MLKEM768` is preferred by default when **both peers support it** and it is not disabled |

Starting in **JDK 27**, SunJSSE supports these TLS 1.3 groups:

- `X25519MLKEM768`: X25519 ECDHE + ML-KEM-768, **preferred by default**.
- `SecP256r1MLKEM768`: ECDHE `secp256r1` + ML-KEM-768.
- `SecP384r1MLKEM1024`: ECDHE `secp384r1` + ML-KEM-1024.

The remaining two groups must be **enabled when appropriate** via provider configuration/priorities. Applications using `SSLParameters.setNamedGroups(...)` or `-Djdk.tls.namedGroups=...` may **accidentally disable hybrid groups** if they pass legacy lists.

In a TLS 1.3 connection on JDK 27, you can inspect the **actually negotiated group** via:

```bash
java -Djavax.net.debug=ssl:handshake -jar app.jar
```

Check `ServerHello` → `key_share` → `named group`; if you see `x25519mlkem768`, both sides actually agreed on that hybrid group. **Configuring a JVM to support hybrid does not guarantee every connection negotiates it**: peers, security providers, TLS version, named groups, and proxies/load balancers also affect the outcome.

**Security note:** TLS debug logging can emit extensive sensitive handshake/metadata logs. Enable it only under controlled conditions and never log secrets or keystore passwords. For Java 24 applications, having JCA ML-KEM **does not cause SunJSSE to automatically switch to JEP 527 hybrid TLS**; to protect transport traffic, deploy a runtime, provider, and protocol version that implement it and verify actual negotiation.

## 11. Which data may be transmitted, and which must remain secret?

| Data Type | Transmit Over Network? | Notes |
|---|---|---|
| Receiver's ML-KEM public key | **Yes**, after identity authentication | Java objects can encode to X.509/DER via `getEncoded()`; must match protocol format |
| Receiver's ML-KEM private key | **No** | Keep secure; manage lifecycle and access control |
| `KEM.Encapsulated.encapsulation()` | **Yes** | This is the KEM ciphertext/encapsulation message, not plaintext payload |
| `KEM.Encapsulated.key()` | **No** | Sender's shared secret |
| `KEM.Decapsulator.decapsulate(...)` result | **No** | Receiver's shared secret |
| KDF salt, protocol version, named group, transcript ID | **Usually yes** | Need not be secret, but must be bound/authenticated by the protocol |
| AES-GCM nonce/IV | **Yes** | Must be unique per key; need not be secret |
| AES-GCM ciphertext + tag | **Yes** | Receiver verifies tag before trusting plaintext |
| AES session/traffic key | **No** | Derived locally from shared secret; never serialize onto the wire |

### About `KeyFactory` and encoded public/private keys

JDK 24 also provides `KeyFactory.getInstance("ML-KEM")`, allowing key objects to be reconstructed from appropriate encoded formats. Example **illustrating only a public key delivered over an authenticated channel**:

```java
byte[] x509 = bobKeys.getPublic().getEncoded();
KeyFactory factory = KeyFactory.getInstance("ML-KEM");
PublicKey restoredPublic =
        factory.generatePublic(new X509EncodedKeySpec(x509));
```

This snippet requires imports for `java.security.KeyFactory`, `java.security.PublicKey`, and `java.security.spec.X509EncodedKeySpec`. **Do not treat `KeyFactory.generatePublic` as an identity verification step**: it only parses and validates key encoding per the provider, without proving the bytes belong to Bob. Private keys may use PKCS#8 in providers that support it, but private keys should not be exported without real need and matching storage controls.

## 12. Common errors and misconceptions

| Issue | Explanation and Fix |
|---|---|
| `NoSuchAlgorithmException: ML-KEM` | Older JDK, unsupported provider, altered security configuration, or stripped custom runtime missing the required provider. Check `java --version`, docs, and providers. |
| `KeyAgreement.getInstance("ML-KEM")` fails | **Wrong API**: use `KEM.getInstance("ML-KEM")`. |
| `Cipher.getInstance("ML-KEM")` fails | **Wrong purpose**: use ML-KEM for key establishment and `AES/GCM/NoPadding` for payload data. |
| `KeyPairGenerator.getInstance("ML-KEM")` gives `key.getAlgorithm()` as `"ML-KEM"` even with parameter set 768 | That is the **family algorithm name**; the parameter set is stored in the key/selected at generation time. Do not infer parameters from `getAlgorithm()` alone. |
| Calling KEM on Java 21 expecting SunJCE to have ML-KEM | The `KEM` API arrived in Java 21, but the **ML-KEM implementation belongs to JDK 24**. |
| Using `javax.crypto.KDF` without preview enabled on JDK 24 | The KDF API is **preview in JDK 24** and **final in JDK 25+**. This article's example uses stable `Mac`. |
| `decapsulate()` returns a `SecretKey` but payload fails to decrypt | Verify matching receiver private key, encapsulation bytes, KDF salt/info, IV, AAD, and ciphertext/tag. |
| Modifying one byte of encapsulation and expecting `DecapsulateException` every time | KEM uses **implicit rejection**; a valid-length tampered ciphertext can yield a **different secret**, and failure surfaces during AEAD verification. |
| Passing `encapsulation()` into AES as user plaintext | Confuses **KEM ciphertext** with **application ciphertext**. |
| Sending `result.key().getEncoded()` over the network | Exposes the shared secret and defeats KEM; transmit only `encapsulation()`. |
| Reusing a GCM IV/nonce twice under the same key | Severe risk to confidentiality and integrity; enforce strict nonce uniqueness rules. |
| Claiming "ML-KEM authenticated the receiver" | ML-KEM **does not authenticate identity**; PKI, signatures, or an equivalent authentication mechanism is required. |
| Claiming "ML-KEM on Java 24 enabled post-quantum TLS" | **Wrong version/protocol layer**: JEP 527 hybrid TLS 1.3 is in Java 27, with vendor/update-specific backports. |
| Treating `ML-KEM-1024` as a 1024-bit shared secret | All three parameter sets produce a 256-bit shared secret per FIPS 203. |
| Using a long-lived static ML-KEM private key and assuming PFS | Does not automatically provide forward secrecy; requires ephemeral/hybrid/key-rotation and protocol design. |
| Assuming all providers handle non-exportable keys or encodings identically | Providers/HSMs vary in capabilities; verify supported services and use compatible KDFs. |

## 13. Practice exercises

1. Draw a two-party diagram for Alice and Bob marking **public key, private key, encapsulation bytes, shared secret, AES key, IV, and encrypted payload**. Underline exactly which values are sent over the network.
2. Run `MlKemAeadDemo` on JDK 24; locate the three calls for **KEM**, **HKDF**, and **AES-GCM**. Why can `encapsulation.length` be 1088 while the shared secret is only 32 bytes?
3. Change `NamedParameterSpec.ML_KEM_768` to `ML_KEM_512`, then `ML_KEM_1024`; compare `encapsulation()` lengths and confirm AES-GCM still decrypts successfully.
4. Run `X25519AgreementDemo` and compare it with ML-KEM: which party holds private/public keys, which party sends encapsulation bytes, and which API methods are called?
5. Modify one byte of the **AES-GCM ciphertext** before calling `doFinal` on the receiver and observe the authentication exception.
6. Modify one byte of the **KEM encapsulation** while keeping the length unchanged. Why might `decapsulate` not throw immediately, yet AES-GCM rejects the ciphertext due to key mismatch?
7. Simulate an attacker substituting the public key before encapsulation. Why can Alice still encrypt successfully yet fail to send confidential data to Bob?
8. On JDK 24, explain why this lesson does not require `--enable-preview`. If you switch to the JEP 478 KDF API on JDK 24 itself, what is needed? What about on JDK 25+?
9. On JDK 27 with a compatible peer, capture a TLS 1.3 handshake log and check whether `ServerHello` negotiates `x25519mlkem768`. If not, inspect named groups, peer support, provider, and runtime build.
10. Propose a pre-release security checklist for an application: authentication, transcript binding, KDF context, AEAD nonces/keys, forward secrecy, auditing, versioning, and interoperability.

## 14. Application design and upgrade checklist

- [ ] Correctly distinguish KEM, DH-style key agreement, KDF, AEAD, and digital signatures.
- [ ] Know that the **`KEM` API is standard from JDK 21** and the **standard ML-KEM implementation was added in JDK 24 (JEP 496)**.
- [ ] Can correctly use `KeyPairGenerator("ML-KEM")`, `NamedParameterSpec.ML_KEM_768`, and `KEM.getInstance("ML-KEM")`.
- [ ] Understand that `encapsulate()` returns **shared secret + encapsulation message**, and the receiver uses its private key to decapsulate.
- [ ] Never transmit private keys, shared secrets, or AES keys over the network.
- [ ] Do not confuse `ML-KEM-768` with a 768-bit shared secret.
- [ ] Know that `KeyAgreement("X25519")` is a separate mechanism, not the ML-KEM API.
- [ ] Follow KEM with a purpose-separated KDF and AEAD (such as AES-GCM) with unique nonces per key.
- [ ] Peer public keys must be **authenticated**; standalone KEM provides neither authentication nor forward secrecy.
- [ ] Understand that a modified ML-KEM ciphertext can trigger **implicit rejection**, not necessarily throwing when length is valid.
- [ ] Know that **JDK 24 KDF API is preview (JEP 478)** while **JDK 25 KDF API is final (JEP 510)**.
- [ ] Know that hybrid TLS 1.3 with `X25519MLKEM768` belongs to **JEP 527 / JDK 27** or vendor-announced backports; ML-KEM API support does not ensure TLS handshakes use it.
- [ ] Have interop/provider/JDK tests verifying parameter sets, serialization, handshakes, and protocol security.
- [ ] Follow **NIST FIPS 203** and **NIST SP 800-227** when designing protocols instead of inventing custom ones from demo code.

## Official and current sources

1. [OpenJDK — JEP 496: Quantum-Resistant Module-Lattice-Based Key Encapsulation Mechanism](https://openjdk.org/jeps/496) — ML-KEM implementation in JDK 24.
2. [Oracle Java 24 — JDK Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — ML-KEM/ML-DSA, KDF preview, and JCA examples.
3. [Oracle Java 24 — `KEM` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html) — `KEM`, `Encapsulator`, `Encapsulated`, `Decapsulator`.
4. [Oracle Java 24 — KEM.Decapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Decapsulator.html) — `decapsulate`, `encapsulationSize`, `secretSize`, exceptions.
5. [Oracle Java 24 — `NamedParameterSpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`.
6. [Oracle Java 24 — Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — standard names for ML-KEM, X25519, AES, and KEM.
7. [Oracle Java 24 — JDK Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html) — `SunJCE` ML-KEM, default parameter set, and advice against hardcoding providers.
8. [Oracle Java 24 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-cryptography-architecture-jca-reference-guide.html) — KEM, KeyAgreement, AES-GCM, and key management.
9. [NIST FIPS 203 — ML-KEM Standard](https://csrc.nist.gov/pubs/fips/203/final) — three parameter sets and encapsulate/decapsulate definitions.
10. [NIST SP 800-227 — Recommendations for KEMs](https://csrc.nist.gov/pubs/sp/800/227/final) — authentication, KDFs, usage, and secure KEM design.
11. [OpenJDK — JEP 452: Key Encapsulation Mechanism API](https://openjdk.org/jeps/452) — standard `KEM` API since JDK 21.
12. [OpenJDK — JEP 478 (KDF Preview)](https://openjdk.org/jeps/478) and [JEP 510 (KDF API)](https://openjdk.org/jeps/510) — distinguishing Java 24 preview KDF from the final Java 25 API.
13. [Oracle Java 25 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html) — standard derivation API from Java 25.
14. [Oracle Java 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — hybrid key exchange, `jdk.tls.namedGroups`, TLS 1.3.
15. [Oracle JDK 27 — Release Notes on JEP 527](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — supported hybrid groups and `X25519MLKEM768` default when both peers support it.
