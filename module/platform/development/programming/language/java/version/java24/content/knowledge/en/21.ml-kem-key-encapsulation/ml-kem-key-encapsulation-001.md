# JEP 496: Quantum-Resistant ML-KEM Implementation in JDK 24

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** ML-KEM Key Encapsulation.
>
> **Goal:** understand why ML-KEM was introduced in JDK 24, the encapsulation/decapsulation model, the three FIPS 203 parameter sets, Java APIs that ensure cross-version compatibility, how to incorporate the shared secret into a sound cryptographic design, authentication limitations, and related changes in newer JDKs.

**Current status (November 29, 2026):** **JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism** adds a **standardized ML-KEM implementation per NIST FIPS 203** to **JDK 24**. Three parameter sets—**ML-KEM-512**, **ML-KEM-768**, and **ML-KEM-1024**—are provided through JCA/JCE, including `KeyPairGenerator`, `KeyFactory`, and `javax.crypto.KEM`. This is a **standard feature**, **not a preview feature**, and **does not require `--enable-preview`**. Support continues in newer JDK releases; availability in older LTS releases may vary depending on **vendor/backport**.

**Limitations to understand:** ML-KEM enables two parties to establish a **shared secret** while transmitting only a **public key** and an **encapsulation message** over an untrusted channel. ML-KEM **does not** encrypt application data directly, **does not** provide digital signatures or identity authentication, and having the algorithm in the JDK **does not** mean every TLS connection automatically switches to post-quantum cryptography. **JDK 27 is the release that integrates hybrid ML-KEM key exchange into SunJSSE TLS 1.3 (JEP 527)**; these two milestones must be distinguished during design and deployment.

## 1. The problem: key establishment against the threat of quantum computers

In many existing protocols, two parties need to establish a shared symmetric key to encrypt data using AES-GCM or another AEAD mechanism. The challenge is that the two parties do not yet share a secret when initiating the connection.

Traditional approaches using RSA key transport or ECDH key agreement rely on mathematical assumptions that a sufficiently powerful quantum computer, if built, could break. Sensitive data recorded **today** could be decrypted **later** (*harvest now, decrypt later*) if an attacker captures the transcript and breaks the key exchange in the future.

**ML-KEM** is a *Key Encapsulation Mechanism* based on **module lattice** problems, standardized in **FIPS 203** to resist known classes of quantum attacks. ML-KEM is the NIST standard name; older documentation may refer to its predecessor CRYSTALS-Kyber, but **do not assume every experimental Kyber format or implementation is bit-for-bit compatible with FIPS 203**.

Practical design points:

- Moving to ML-KEM protects the **secret establishment process**; it does not replace AES-GCM, mTLS, PKI, KDFs, session controls, or key management systems.
- Using ML-KEM properly reduces risk against a future quantum computer, but **does not prove a system is completely "quantum-safe."**
- A production protocol must include **public key authentication**, **transcript/context binding**, a **KDF**, and **data encryption/authentication**, rather than just a single `KEM.encapsulate()` call.

## 2. Distinguishing KEM from key agreement and conventional encryption

A **KEM** consists of three standard operations:

1. **Key generation** — the receiver generates an asymmetric key pair `(pk, sk)`.
2. **Encapsulation** — the sender uses `pk` to randomly generate a `sharedSecret` and an `encapsulation` (also called a *KEM ciphertext*).
3. **Decapsulation** — the receiver uses `sk` and the `encapsulation` to recover the **same sharedSecret**.

```text
   RECEIVER                                    SENDER
   ────────                                    ──────
   KeyGen ML-KEM
     ├── publicKey (pk) ────────────────────────> receives authenticated pk
     └── privateKey (sk) [kept secret]                 │
                                                       │ Encapsulate(pk)
                                                       ├── sharedSecret A [kept secret]
                                                       └── encapsulation / KEM ciphertext
                   <───────────────────────────────────────┘
     │
   Decapsulate(sk, encapsulation)
     └── sharedSecret B [kept secret]

   sharedSecret A == sharedSecret B
               │
               ▼
       KDF with salt/info/context
               │
               ▼
       AEAD key (e.g., AES-GCM)
               │
               ▼
     Protects data and protocol transcript
```

| Component | Can be sent over the network? | Meaning |
| --- | --- | --- |
| `publicKey` | Yes, **but source must be authenticated** | Used by the sender to encapsulate |
| `privateKey` | **No** | Used only by the receiver to decapsulate |
| `encapsulation` | Yes | KEM message allowing the receiver to recover the secret |
| `sharedSecret` | **No** | Input to a KDF or key schedule; never log or expose publicly |
| KDF `salt`, `info` | Usually public depending on design | Binds keys to a specific session, protocol, and context |
| AEAD ciphertext | Yes | Data encrypted and authenticated with the derived key |

Key difference from *KeyAgreement*: in a KEM, **the encapsulating party generates the shared secret and the encapsulation message** using the receiver's public key; the receiver uses its private key to recover it. Do not describe `KEM` as a `Cipher` that directly encrypts arbitrary plaintext.

## 3. What did JEP 496 add to Java 24?

`javax.crypto.KEM` is an API **introduced in JDK 21 (JEP 452)**, so **the KEM class itself is not a new component of JEP 496**. What is new in **JDK 24** is the ML-KEM implementation in the **SunJCE** provider and the corresponding algorithms and parameter sets exposed through JCA/JCE engines.

| Java Engine | ML-KEM Role | Names to Note |
| --- | --- | --- |
| `java.security.KeyPairGenerator` | Generate public/private keys | `"ML-KEM"`, or `"ML-KEM-512"`, `"ML-KEM-768"`, `"ML-KEM-1024"` |
| `java.security.spec.NamedParameterSpec` | Select parameter set when initializing key generator | `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024` |
| `javax.crypto.KEM` | Create encapsulator or decapsulator | `KEM.getInstance("ML-KEM")` |
| `KEM.Encapsulator` | Generate shared secret + encapsulation | `encapsulate()` |
| `KEM.Decapsulator` | Recover shared secret from encapsulation | `decapsulate(byte[])` |
| `KEM.Encapsulated` | Sender-side result | `key()`, `encapsulation()`, `params()` |
| `java.security.KeyFactory` | Decode/translate public/private keys | `"ML-KEM"` and appropriate encoded key specs |

JEP 496 uses Java Security **standard algorithm names**. You can request `KeyPairGenerator.getInstance("ML-KEM-768")` directly; for clarity of configuration and practical portability, this guide uses `KeyPairGenerator.getInstance("ML-KEM")` + `NamedParameterSpec.ML_KEM_768`.

**Do not hardcode the provider unnecessarily:** call `getInstance("ML-KEM")` rather than always specifying `"SunJCE"`. The default provider is chosen via JCA/JCE provider configuration; applications deployed with a FIPS provider, HSM, or specialized runtime must verify that the actual provider supports the corresponding engine and key representation.

### 3.1. This is a standard feature, not preview

On JDK 24:

```bash
java --version
javac --version
javac --release 24 MlKemDemo.java
java MlKemDemo
```

`--enable-preview` is not needed for **ML-KEM**. Do not confuse this with the **KDF API**: `javax.crypto.KDF` in **JDK 24** is part of **JEP 478 preview**, whereas `KEM` and ML-KEM are usable via standard APIs. **JDK 25 (JEP 510)** standardizes the KDF API, so how the key derivation layer is written can vary across runtimes; do not carry JDK 24 preview examples to another JDK without checking.

## 4. The three FIPS 203 parameter sets

NIST defines three parameter sets with different security levels and sizes:

| Parameter Set | NIST Security Level | Raw Public/Encapsulation Key (bytes) | Raw Private/Decapsulation Key (bytes) | Encapsulation Ciphertext (bytes) | Shared Secret (bytes) |
| --- | --- | ---: | ---: | ---: | ---: |
| **ML-KEM-512** | Category 1 | 800 | 1,632 | 768 | 32 |
| **ML-KEM-768** | Category 3 | 1,184 | 2,400 | 1,088 | 32 |
| **ML-KEM-1024** | Category 5 | 1,568 | 3,168 | 1,568 | 32 |

**The raw columns** follow FIPS 203 and are **not the lengths of `PublicKey.getEncoded()` or `PrivateKey.getEncoded()`** in Java. Those APIs typically return **X.509 SubjectPublicKeyInfo** or **PKCS #8** structures with metadata/ASN.1 overhead; in particular, the default PKCS #8 private key encoding also changes starting in JDK 27. **Do not** take `getEncoded().length` and compare it directly against the raw numbers to conclude a provider is wrong.

**The names 512/768/1024 do not indicate the bit length of the shared secret**; the shared secret for all three sets is **32 bytes**. NIST Category 1/3/5 security levels are classifications defined by NIST and should not be oversimplified as "512-bit", "768-bit", or "1024-bit security."

### 4.1. Which parameter set should you choose?

- **ML-KEM-512:** smaller keys/messages, the lowest of the three security levels standardized by FIPS 203; select only when it satisfies your security policy and threat model.
- **ML-KEM-768:** balances security level and overhead, and is used in many current **hybrid TLS 1.3** deployments (for example, `X25519MLKEM768`).
- **ML-KEM-1024:** higher security level in exchange for larger keys/ciphertexts and higher computational cost; suitable when policy requires it.

Choose based on **security policy, protocol standards, peer interoperability, and benchmarks**. Do not automatically decide "always use the largest because it must be best" if doing so exceeds handshake, MTU, memory, or network infrastructure limits.

## 5. Complete Java example: generating and recovering a shared secret

The following code **compiles on JDK 24** without preview flags. All operations run in **one process for demonstration**; in practice, the sender and receiver can be on different machines. The program **does not print secret keys**.

**File:** `MlKemDemo.java`

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class MlKemDemo {
    public static void main(String[] args) throws Exception {
        // Receiver: generate an ML-KEM-768 key pair.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-KEM");
        generator.initialize(NamedParameterSpec.ML_KEM_768);
        KeyPair receiverKeys = generator.generateKeyPair();

        // Sender: needs only the receiver's authenticated public key.
        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulator sender =
                kem.newEncapsulator(receiverKeys.getPublic());
        KEM.Encapsulated message = sender.encapsulate();

        // Transmit only the encapsulation bytes, never the shared secret.
        byte[] transmitted = message.encapsulation();
        SecretKey senderSecret = message.key();

        // Receiver: use the private key to recover the secret.
        KEM.Decapsulator receiver =
                kem.newDecapsulator(receiverKeys.getPrivate());
        SecretKey receiverSecret = receiver.decapsulate(transmitted);

        byte[] a = senderSecret.getEncoded();
        byte[] b = receiverSecret.getEncoded();
        try {
            if (!MessageDigest.isEqual(a, b)) {
                throw new IllegalStateException("Shared secrets differ");
            }
            System.out.println("KEM algorithm: " + kem.getAlgorithm());
            System.out.println("Encapsulation bytes: " + transmitted.length);
            System.out.println("Shared secret bytes: " + a.length);
            System.out.println("Both sides agree: true");
        } finally {
            // Clear the byte COPIES held by this example.
            Arrays.fill(a, (byte) 0);
            Arrays.fill(b, (byte) 0);
        }
    }
}
```

Compile and run **with the same JDK 24**:

```bash
javac --release 24 MlKemDemo.java
java MlKemDemo
```

With the standard provider, you can expect output like:

```text
KEM algorithm: ML-KEM
Encapsulation bytes: 1088
Shared secret bytes: 32
Both sides agree: true
```

The value **1,088 bytes** corresponds to the **ML-KEM-768** parameter set. The program only verifies that **both sides obtained the same secret**; it **does not** prove peer authentication, channel confidentiality, or replay protection. `MessageDigest.isEqual` is used to compare bytes in this test; in a production protocol, never transmit shared secrets to compare them.

**Why use `Arrays.fill`?** `getEncoded()` allocates bytes on the heap; zeroing temporary copies when done is useful hygiene, but **does not guarantee** erasing every copy of the secret that may exist in JVM, provider, or GC memory. To ensure key protection, choose an appropriate provider/HSM, key-handling model, and threat model. Never convert secrets to `String`, never log `getEncoded()`, and never store keys directly in metrics or tracing.

### 5.1. Changing the parameter set

Explicitly:

```java
var generator = KeyPairGenerator.getInstance("ML-KEM");
generator.initialize(NamedParameterSpec.ML_KEM_512);
// or NamedParameterSpec.ML_KEM_768 / ML_KEM_1024
```

Or using a specific algorithm name if supported by the provider:

```java
var generator = KeyPairGenerator.getInstance("ML-KEM-1024");
var pair = generator.generateKeyPair();
```

JDK 24 SunJCE defaults to **ML-KEM-768** if `KeyPairGenerator("ML-KEM")` is not initialized with parameters, but application code should **choose explicitly** so results do not rely on provider defaults or cause policy confusion.

## 6. Why KEM does not replace authentication and data encryption

KEM produces matching shared secrets A and B when the public/private keys and encapsulation correspond. However, **anyone who knows the public key can create a new encapsulation and know their own corresponding shared secret**. Therefore, KEM by itself **does not prove who the sender is**.

A secure application design must address:

1. **Public key authentication** (PKI, certificates, key pinning, an authenticated channel, or another explicit trust mechanism); otherwise, a man-in-the-middle can substitute a different public key.
2. **Key derivation** using a standard KDF with context separation and salt/label/transcript binding to derive purpose-specific session keys.
3. **Data encryption and authentication** using an AEAD cipher such as AES-GCM with proper IV/nonce discipline.
4. **Replay/session binding**: nonces, session IDs, transcript hashes, and key rotation as required by the protocol.
5. **Error handling**: malformed messages, payload truncation, and decryption failures; do not assume every modified ciphertext will always throw an exception at the KEM step.
6. **Hybrid design** if policy requires maintaining guarantees from both classical algorithms and ML-KEM.

```text
               [authenticated receiver public key]
                           │
                  ML-KEM encapsulate
                           │
                shared secret + ct_kem
                           │
               KDF + transcript/context
                           │
                      AEAD key
                           │
          AES-GCM encrypt(payload, unique nonce)
                           │
   send ct_kem + nonce + ciphertext + authentication tag
```

If an attacker modifies `ct_kem`, the receiver may obtain a **different** secret (for certain valid-length but mismatched ML-KEM inputs) without necessarily throwing `DecapsulateException` immediately. **Detect mismatches via protocol-layer or AEAD authentication**, rather than treating "decapsulation did not throw" as proof that the ciphertext is valid or the peer is authenticated.

## 7. Proper key derivation: differences between JDK 24 and JDK 25+

`KEM.Encapsulated.key()` and `KEM.Decapsulator.decapsulate(...)` return a KEM `SecretKey` whose algorithm name is **`"Generic"`** for the no-argument overload. It serves as **input keying material**, not automatically as an AES-GCM key bound to the protocol session.

Design-wise, you can use **HKDF-SHA256** to derive an AEAD key:

```text
IKM  = ML-KEM shared secret (32 bytes)
salt = public per-session salt (per protocol specification)
info = protocol label || version || handshake transcript / identities
OKM  = HKDF-SHA256(IKM, salt, info, keyLength)
AES key = OKM (policy-compliant length)
```

**API status:** on **JDK 24**, `javax.crypto.KDF` is **preview** (JEP 478). Do not mix it into the **standard non-preview** ML-KEM example in Section 5; if you actually use `KDF` on JDK 24, you must compile and run with `--enable-preview`, whereas on **JDK 25+** the API is standard (JEP 510).

Illustrative example **on JDK 25+** to derive AES-256 from the `ikm` bytes returned by KEM:

```java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

static SecretKey deriveAesKey(
        byte[] ikm, byte[] salt, byte[] context)
        throws Exception {
    KDF kdf = KDF.getInstance("HKDF-SHA256");
    var params = HKDFParameterSpec.ofExtract()
            .addIKM(ikm)
            .addSalt(salt)
            .thenExpand(context, 32);
    return kdf.deriveKey("AES", params);
}
```

This snippet is an **illustrative method inside a class with the corresponding imports**, not a standalone Java file. In production, `salt`, `context`, the AEAD algorithm, and transcript binding must be specified by a **reviewed standard protocol**. Do not invent a custom protocol merely by combining KEM and HKDF examples.

## 8. Reconstructing public/private keys from encoded data

In a real system, public keys are distributed via APIs, certificates, registries, or protocol messages; private keys must reside in an appropriate secret store. Java can use `KeyFactory` to reconstruct key objects from encoded forms.

Example showing **sharing only the public key**:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

// Receiver generated a pair and exported the public key in X.509/SPKI format.
byte[] publicKeyBytes = pair.getPublic().getEncoded();

// Sender receives bytes from an authenticated source.
KeyFactory factory = KeyFactory.getInstance("ML-KEM");
PublicKey restored =
        factory.generatePublic(new X509EncodedKeySpec(publicKeyBytes));
```

This snippet is **part of a method where `pair` already exists** and does not compile standalone. A public key may be public, but you must **authenticate its source** before using `restored` to encapsulate.

On the receiver side, if a private key needs to be persisted via JCA encoding:

```java
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.spec.PKCS8EncodedKeySpec;

// Format illustration only: NEVER write plain privateKeyBytes to logs or files.
KeyFactory factory = KeyFactory.getInstance("ML-KEM");
PrivateKey restoredPrivate = factory.generatePrivate(
        new PKCS8EncodedKeySpec(privateKeyBytes));
```

In this example, `privateKeyBytes` is an existing variable containing a PKCS #8 private key protected by a secure storage mechanism. **PKCS #8 only defines a serialization format; it does not encrypt or protect secrets by itself**. When storing private keys, use a keystore/encryption key, HSM, or appropriate protection mechanism, and enforce access, rotation, and audit policies.

### 8.1. PKCS #8 compatibility change in JDK 27

A **critical change to note when upgrading ML-KEM**: JDK 27 supports new private key encodings per **RFC 9935**, including `seed`, `expandedKey`, and `both`. For **ML-KEM private keys**, JDK 24–26 default to a form equivalent to **`expandedKey`**, whereas **JDK 27 changes the default to `seed`**.

Consequences:

- JDK 27 **can read** private keys generated in the older format.
- Older JDK releases **may fail to read** ML-KEM private keys encoded by JDK 27 using the new default.
- If keys must be exchanged with JDK 24–26 runtimes, JDK 27 provides the **`jdk.mlkem.pkcs8.encoding`** property (security property or system property) with the value `expandedKey`.
- You can use `KeyFactory.translateKey` to produce a representation encoded according to the configured property; test round-trips across JDKs and providers.

Example setting the **system property** in a JDK 27 process when emitting private keys compatible with older runtimes:

```bash
# Use only when PKCS #8 compatibility with older JDKs is required.
java -Djdk.mlkem.pkcs8.encoding=expandedKey -jar app.jar
```

Do not set this property merely to "enable ML-KEM"; it governs **private key encoding**, not algorithm strength or encapsulation behavior. For an application key format, record metadata including algorithm, parameter set, encoding version, provider, and supported runtime set.

## 9. ML-KEM and TLS: JEP 496 vs. JEP 527

An application can call `KEM.getInstance("ML-KEM")` on **JDK 24**, yet **JDK 24 JSSE/TLS still does not automatically negotiate ML-KEM in TLS 1.3**. JEP 496 provides the **cryptographic primitive**, not a TLS named group.

**Starting in JDK 27, JEP 527 — Post-Quantum Hybrid Key Exchange for TLS 1.3** integrates ML-KEM and ECDHE into **SunJSSE**:

| TLS 1.3 Named Group | Classical Component | Post-Quantum Component |
| --- | --- | --- |
| **X25519MLKEM768** | ECDHE X25519 | ML-KEM-768 |
| **SecP256r1MLKEM768** | ECDHE secp256r1 | ML-KEM-768 |
| **SecP384r1MLKEM1024** | ECDHE secp384r1 | ML-KEM-1024 |

In the default **JDK 27 SunJSSE** configuration, `X25519MLKEM768` is preferred and enabled by default. **Hybrid key exchange is negotiated only if both endpoints support and allow the corresponding group**; when the server or peer does not support it yet, the connection may select a classical group according to policy. Do not claim "JDK 27 = every TLS connection is guaranteed to use PQC."

If an application uses `javax.net.ssl` or `HttpClient` with SunJSSE, check:

- Is `jdk.tls.namedGroups` or `SSLParameters.setNamedGroups(...)` overriding defaults and **excluding hybrid groups**?
- Does TLS termination occur at a load balancer or proxy using a different library?
- Do both client and server support the hybrid group and TLS 1.3?
- Does the network infrastructure handle larger handshake packets caused by ML-KEM public keys?
- Does the protocol still enforce proper **certificate/peer authentication**?

Observation test with JDK 27:

```bash
java -Djavax.net.debug=ssl:handshake -jar tls-client.jar
```

In the handshake log, look for **the named group `x25519mlkem768` in `ServerHello.key_share`**, not just in `ClientHello`: the client **offering** it does not prove the server **selected** it. Protect and restrict TLS debug logs because they may contain sensitive details.

**Important:** hybrid TLS support may be **backported** to certain vendor-maintained LTS JDKs. Therefore, for production applications, check the **exact update version, vendor, and JSSE provider** rather than inferring support solely from the Java major version. Do not build a custom handshake if an existing vetted TLS protocol satisfies your requirements.

## 10. ML-KEM is not ML-DSA, RSA, or "generic encryption"

| Technology | Purpose | Included in JDK 24? | Notes |
| --- | --- | --- | --- |
| **ML-KEM (FIPS 203, JEP 496)** | Establish a shared secret via encapsulation | **Yes** | Requires a KDF + authenticated protocol to protect sessions |
| **ML-DSA (FIPS 204, JEP 497)** | Post-quantum digital signatures | **Yes** | `Signature` API and key generation, not a KEM |
| **DHKEM (RFC 9180)** | KEM based on classical Diffie-Hellman | Yes, in appropriate KEM API/provider | Not quantum-resistant by default |
| **AES-GCM** | AEAD for data encryption and integrity checks | Yes | Does not establish keys between two parties |
| **HKDF-SHA256** | Derive subkeys from keying material | KDF API preview in JDK 24, standard in JDK 25+ | Requires properly specified salt/info/context |
| **Hybrid ECDHE + ML-KEM in TLS 1.3** | Combines classical and post-quantum key exchange | **JDK 27 SunJSSE / JEP 527**, not JEP 496 alone | Depends on support from both peers and provider |

**Note on certification:** an implementation supporting **FIPS 203** does not automatically mean the runtime or provider is **FIPS 140-3 validated** in every deployment environment. If your organization requires regulatory certification or an HSM, verify the **specific cryptographic module/provider and configuration**.

## 11. Do not assume every ciphertext error causes decapsulation to fail

At the protocol level, distinguish:

- **Wrong `encapsulation` length**: `KEM.Decapsulator.decapsulate(...)` may throw `DecapsulateException` per the JCA contract when message size is invalid.
- **Correct-length but modified ciphertext**: ML-KEM uses a failure-handling mechanism that defends against certain attacks; decapsulation can produce a **different** shared secret and **not necessarily throw an exception** at the KEM layer.
- **Wrong private key or mismatched parameter set**: KEM may fail to initialize or derive an unrelated secret; authenticated key confirmation/AEAD checks must detect the mismatch.
- **Spoofed public key**: both parties can still establish a secret, but an attacker can impersonate the receiver if the public key is not authenticated.

Therefore, never treat `decapsulate` not throwing an exception as proof that the **sender is authenticated**, and never build a protocol that simply compares secret bytes over the network.

### 11.1. Structured error handling

```java
import javax.crypto.DecapsulateException;
import javax.crypto.KEM;

// Receiver snippet where kem, privateKey, and encapsulation are available.
try {
    var decapsulator = kem.newDecapsulator(privateKey);
    var key = decapsulator.decapsulate(encapsulation);
    // Use key in KDF / authenticated key schedule.
} catch (DecapsulateException badMessage) {
    // Invalid KEM message at the API layer.
    // Do not leak sensitive details in public responses.
    throw new SecurityException("Invalid key encapsulation", badMessage);
}
```

The snippet above does not handle every provider or key-setup exception and is not a standalone Java file. In production, standardize error behavior, validate message sizes before large allocations, apply rate limiting, and prevent information leaks via logs or response timing according to your threat model.

## 12. Proper testing: from API to system

### 12.1. Functional / API tests

1. Run the `KeyPairGenerator` → `encapsulate` → `decapsulate` cycle across **512/768/1024** and verify that both secrets match.
2. Verify that `encapsulation.length` is **768/1,088/1,568 bytes** respectively; verify that the shared secret is **32 bytes**.
3. For the same receiver public key, two `encapsulate` calls must produce fresh material from randomness; never assume two encapsulations are identical.
4. Use `KeyFactory` to round-trip public keys via `X509EncodedKeySpec` and private keys via `PKCS8EncodedKeySpec` across target JDKs.
5. Test truncated or invalid-length ciphertexts and handle `DecapsulateException`.
6. Test mutating a ciphertext while keeping the same length; verify that the **AEAD/key-confirmation layer** detects the secret mismatch rather than expecting KEM to always throw.
7. Inspect the actual provider via `sender.providerName()` and `receiver.providerName()` when troubleshooting. Do not hardcode provider names unless policy requires it.

### 12.2. Interoperability tests

- **JDK 24 ↔ JDK 25/26/27:** can a public key encoded by side A be decoded by side B? Is the ciphertext decapsulated correctly?
- **JDK 27 private-key PKCS #8:** test **`seed`** and **`expandedKey`** encodings when interoperating with JDK 24–26; do not let the default change break backup/restore.
- **JDK 27 JSSE:** verify the **negotiated** named group, not just enabled groups; test unsupported peers and custom `jdk.tls.namedGroups`.
- **Patched/backported LTS JDKs:** confirm support from the specific provider and release notes; do not assume all JDK 21/17 builds either have or lack ML-KEM.
- **Other security providers:** identical standard algorithm names do not mean every provider shares the same module validation, key storage, speed, or FIPS mode.

### 12.3. Performance / operations

| Metric | Why It Matters |
| --- | --- |
| Keypair generation time | May occur per certificate or session lifecycle; depends on workload |
| Encapsulation/decapsulation latency p50/p95/p99 | Impacts handshake or request setup |
| Public key/ciphertext/handshake sizes | Can increase network packets, fragmentation, and middlebox sensitivity |
| CPU by OS/architecture | SHA-3 and CPU intrinsics/AVX-512 affect performance across JDK builds |
| SecureRandom latency and entropy | Must be verified as suitable for production |
| Memory/heap/GC | Key/message buffers and provider operations incur memory cost |
| TLS negotiated groups and handshake errors | Shows whether quantum-resistant key exchange is **actually** used or falling back |

Oracle JDK 27 includes **SHA-3 intrinsics** improvements on certain x86_64 CPUs with AVX-512, accelerating ML-KEM/ML-DSA in corresponding benchmarks. **Do not assume every CPU or newer JDK speeds up by the same ratio**; measure on your actual vendor, build, and hardware.

## 13. Configuration, upgrades, and key management in production

A practical migration workflow:

1. **Inventory protocols and secret lifecycles**: inter-service TLS, message queues, file encryption, API gateways, certificate chains, HSMs, backups, and key rotation.
2. **Define the threat model and PQC policy**: protect long-lived sensitive data against *harvest now, decrypt later*; decide whether hybrid key exchange is mandatory.
3. **Verify runtime/provider capabilities**: `java --version`, `KeyPairGenerator.getInstance("ML-KEM")`, `KEM.getInstance("ML-KEM")`, parameter set support, and FIPS/HSM requirements.
4. **Select parameter sets per protocol**: do not unilaterally plug `ML-KEM-512` into a protocol expecting `ML-KEM-768` without negotiation/design alignment.
5. **Use standardized protocols** wherever possible: starting in JDK 27, SunJSSE supports hybrid TLS 1.3; applications should verify TLS termination and peer support instead of inventing custom handshakes.
6. **Design key protection**: private keys must never enter logs or plaintext configs; enforce permissions, rotation, backup/restore, and auditing.
7. **Test cross-version key encoding**: especially the JDK 27 PKCS #8 `seed` / `expandedKey` default change.
8. **Monitor errors and roll out incrementally**: track handshake failures, negotiated groups, p99 latency, CPU, and bandwidth; maintain an authorized rollback plan.
9. **Stay on supported JDK releases**: JDK 24 is non-LTS; prefer a release/vendor with security patches and the required PQC capabilities.

**Do not equate "ML-KEM is integrated" with "the entire stack is quantum-safe."** Certificate signatures (RSA/ECDSA/ML-DSA), DNS/TLS terminators, trust stores, key operations, and data at rest all affect your PQC roadmap.

## 14. Common misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`javax.crypto.KEM` debuted in JDK 24." | The KEM API has existed since **JDK 21**; the **ML-KEM implementation** was added in JDK 24 |
| "ML-KEM is only a preview feature." | **JEP 496 is standard**; `--enable-preview` is not required for ML-KEM |
| "ML-KEM directly encrypts files or HTTP bodies." | ML-KEM produces a **shared secret + encapsulation**; AEAD/KDF handles payload data |
| "Having a public key authenticates the peer." | Public keys must be **authenticated** via a trust chain or equivalent mechanism |
| "Using ML-KEM means TLS 1.3 is post-quantum by default in JDK 24." | **SunJSSE hybrid TLS** arrived in **JDK 27 / JEP 527** (or verified backports) |
| "ML-KEM-1024 produces a 1024-bit shared key." | The shared secret for all three sets is **32 bytes**; the set name is not the secret length |
| "`PKCS8EncodedKeySpec` encrypts the private key." | It is only an **encoding**; keys must be protected separately |
| "A modified ciphertext always throws `DecapsulateException`." | Not every modification throws; AEAD/key confirmation is required |
| "JDK 27 newly encoded private keys always load on JDK 24." | JDK 27 changed the default to **seed**; use a compatible format and test round-trips |
| "Having FIPS 203 means every provider is FIPS 140-3 validated." | Algorithm support and cryptographic module validation are two separate things |
| "Renaming CRYSTALS-Kyber to ML-KEM guarantees byte-for-byte compatibility." | You must verify **FIPS 203**, encoding, provider, and protocol interoperability |
| "Logging the shared secret for debugging is acceptable." | Never log secrets or private keys; use non-sensitive metrics, fingerprints, and authenticated tests |

## 15. Practice exercises

**Exercise 1 — Run the standard JDK 24 example.** Compile `MlKemDemo.java` with `--release 24` **without** enabling preview, and confirm a **1,088-byte** encapsulation and **32-byte** secret for ML-KEM-768.

**Exercise 2 — Compare parameter sets.** Run sequentially with `NamedParameterSpec.ML_KEM_512`, `ML_KEM_768`, and `ML_KEM_1024`; record ciphertext sizes and verify that the shared secret length remains constant. Compare against the FIPS 203 table.

**Exercise 3 — Errors and security.** Replace `encapsulation` with an array of the wrong length and catch `DecapsulateException`. Next, modify a single byte while preserving the length, and explain why protocol-layer authentication is still necessary.

**Exercise 4 — Key encoding.** Reconstruct a public key from `X509EncodedKeySpec` via `KeyFactory` and run encapsulation. If you have a JDK 27 test environment, examine the difference in `PrivateKey.getEncoded()` between `seed` and `expandedKey` and whether it decodes on JDK 24.

**Exercise 5 — KEM vs. KDF.** Explain why `KEM.Encapsulated.key()` cannot replace the entire HKDF + key schedule. On JDK 25+, try `KDF.getInstance("HKDF-SHA256")` with salt/info defined in a test protocol.

**Exercise 6 — Hybrid TLS.** On JDK 27 with two SunJSSE endpoints supporting `X25519MLKEM768`, enable handshake debugging and identify the **ServerHello negotiated group**. Disable hybrid on one peer and explain the fallback behavior.

**Exercise 7 — Policy trade-offs.** An organization must protect data for 20 years while a partner still uses a legacy TLS stack. Propose a plan for hybrid testing, certificate authentication, key protection, coordinated upgrades, and rollback monitoring.

**Exercise 8 — Versioned encoding.** Explain why an application tested only with private keys generated on JDK 24 can fail when loading a private key written by JDK 27 under its new default. Propose a controlled compatible key-export policy.

## 16. Official and currently applicable references

1. [OpenJDK JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism](https://openjdk.org/jeps/496): scope of the ML-KEM implementation in JDK 24.
2. [Oracle JDK 24 — Release Notes (JEP 496)](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): confirms ML-KEM as a JDK 24 change.
3. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/): SunJCE, KeyPairGenerator, KeyFactory, and KEM API; supported parameters.
4. [NIST FIPS 203 — Module-Lattice-Based Key-Encapsulation Mechanism](https://csrc.nist.gov/pubs/fips/203/final): official specification and raw key/ciphertext sizes.
5. [Oracle JDK 24 — KEM API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html) and [KEM.Decapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Decapsulator.html): encapsulation/decapsulation methods and error contracts.
6. [Oracle JDK 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) and [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): `ML_KEM_512/768/1024`, `ML-KEM`, proper JCA invocation.
7. [Oracle JDK 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): SunJCE ML-KEM, defaults, and provider selection.
8. [OpenJDK JEP 452 — Key Encapsulation Mechanism API](https://openjdk.org/jeps/452), [JEP 478 — KDF API (Preview)](https://openjdk.org/jeps/478), [JEP 510 — KDF API](https://openjdk.org/jeps/510): history of KEM/KDF to distinguish releases.
9. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): **PKCS #8 ML-KEM private-key encoding** change and JEP 527 hybrid TLS; compatibility notes for older JDKs.
10. [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) and [OpenJDK JEP 527](https://openjdk.org/jeps/527): hybrid named groups, configuration, and TLS 1.3 observability.
11. [RFC 9935 — Algorithm Identifiers for ML-KEM](https://www.rfc-editor.org/rfc/rfc9935.html): private key representation in seed/expanded/both forms; helps analyze JDK 27 changes.
12. [Oracle — Post-Quantum Cryptography in Long-Term Support JDK Releases (2026)](https://blogs.oracle.com/java/post-quantum-cryptography-in-long-term-support-jdk-releases): backport status by release/vendor; do not equate a Java major version with support across every update.

**Remember:** **JEP 496 brings FIPS 203 ML-KEM to JDK 24 via standard JCA/JCE APIs**. The receiver generates a key pair, the sender encapsulates using the public key, and the receiver decapsulates using the private key to obtain the **same 32-byte shared secret**. This secret must be used inside an **authenticated key schedule**, not sent over the network or treated as a complete protocol. During upgrades, verify **provider/parameter sets, JDK 27 private-key encoding, JEP 527 hybrid TLS, LTS JDK backport availability, and real-world interoperability** before declaring a system post-quantum ready.
