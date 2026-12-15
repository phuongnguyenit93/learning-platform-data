# Generating ML-KEM Key Pairs and Selecting Providers via JCA

## 1. Why understand both ML-KEM and Java providers?

A modern key-exchange system must do more than simply call "generate key"—it must know **which algorithm generated the key, which parameter set was chosen, which security provider performed the work**, and whether the receiver actually recovers the same **shared secret** as the sender. This is especially important when migrating applications from classical key-exchange mechanisms to mechanisms designed to resist quantum-computer attacks.

**ML-KEM** (*Module-Lattice-Based Key-Encapsulation Mechanism*) is a key-encapsulation mechanism standardized in **NIST FIPS 203**, based on the **Module Learning with Errors** problem. Conceptually, it comprises three operations:

1. **Key generation:** the receiver creates a `public key` and a `private key`.
2. **Encapsulation:** the sender uses the receiver's **public key** to generate a **shared secret** and an **encapsulation message** (commonly called a KEM ciphertext).
3. **Decapsulation:** the receiver uses its **private key** and the encapsulation message to obtain the corresponding shared secret.

In module `JAVA_VERSION_JAVA24`, **JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism** integrates **ML-KEM as an official feature of JDK 24**. On JDK 25 LTS, JDK 26, and JDK 27, applications continue using the standard classes `java.security.KeyPairGenerator`, `java.security.spec.NamedParameterSpec`, `java.security.KeyFactory`, and `javax.crypto.KEM`.

**Core topic:** *Generating ML-KEM key pairs and selecting providers via JCA*. Consequently, this lesson focuses on `KeyPairGenerator.getInstance(...)`, the ML-KEM-512/768/1024 parameter sets, choosing or pinning a `Provider`, inspecting the actual provider, and walking through a closed KEM round trip to confirm the key pair works.

### Learning objectives

After this lesson, you will be able to:

- Generate key pairs using `KeyPairGenerator.getInstance("ML-KEM")` with `NamedParameterSpec.ML_KEM_768`.
- Explain why **ML-KEM-768 is a parameter set name**, not a 768-bit public key or a 768-bit AES key.
- List registered ML-KEM services in JCA, inspect `generator.getProvider()`, and understand provider precedence.
- Distinguish the provider of **`KeyPairGenerator`** from the provider actually selected when **`KEM`** creates an `Encapsulator`/`Decapsulator`.
- Perform `encapsulate`/`decapsulate` and verify the shared secret in a safe example.
- Distinguish ML-KEM, ML-DSA, HKDF, AES-GCM, X25519, and public key authentication mechanisms.
- Test across JDK/provider/HSM changes, handle non-exportable keys, and choose parameter sets based on protocol requirements.

## 2. Standardization status: final in JDK 24, not preview

| Component | Standardization Milestone | Through JDK 27 |
| --- | --- | --- |
| **KEM API** (`javax.crypto.KEM`) | [JEP 452](https://openjdk.org/jeps/452) — **JDK 21**, final | Standard API remains usable; does not require `--enable-preview`. |
| **ML-KEM implementation** | [JEP 496](https://openjdk.org/jeps/496) — **JDK 24**, final | Standard Oracle/OpenJDK providers continue to support `ML-KEM` and all three parameter sets. |
| **FIPS 203** | [NIST FIPS 203](https://csrc.nist.gov/pubs/fips/203/final), published **August 13, 2024** | Foundational ML-KEM algorithm specification; check official errata/updates during crypto reviews. |
| **NamedParameterSpec.ML_KEM_512/768/1024** | Constants added in **JDK 24** | Present in current `java.security.spec.NamedParameterSpec`. |
| **KDF API / HKDF** (`javax.crypto.KDF`) | JDK 24 **preview** (JEP 478), **final in JDK 25** (JEP 510) | Use HKDF to derive session keys per protocol; do not confuse JDK 24 preview flags with ML-KEM. |

**Review date: November 29, 2026.** JDK 24 is a **non-LTS** release, but the ML-KEM feature standardized there carries forward cleanly into JDK 25 LTS–27. On **JDK 24**, the code in this lesson **does not require `--enable-preview` for ML-KEM**. Do not confuse this with the KDF API, which was still preview in JDK 24.

ML-KEM does not mean "every Java protocol automatically switches to post-quantum by default." **Applications must choose and integrate the algorithm within a supported protocol.** The fact that the JDK provides `KeyPairGenerator` and `KEM` does not by itself create a post-quantum TLS handshake, authenticate peers, or prevent man-in-the-middle attacks.

## 3. How does KEM work before diving into the API?

```mermaid
sequenceDiagram
    participant R as Receiver
    participant S as Sender
    R->>R: KeyGen: public + private
    R->>S: Authenticated public key
    S->>S: Encapsulate(public)
    Note over S: Shared secret S
    S->>R: Encapsulation message
    R->>R: Decapsulate(private, message)
    Note over R: Shared secret S
    Note over R,S: Identical keying material, fed into KDF + AEAD per protocol
```

**The receiver holds the private key.** The sender **does not need the receiver's private key** to establish the shared secret. It needs only an **accurate, authenticated public key** along with a compatible algorithm and parameter set.

| Material | Owner / Creator | Publishable? | Notes |
| --- | --- | --- | --- |
| **ML-KEM public key** | Generated by receiver | **Yes, once bound to a valid identity** | Requires authentication, certification, or trusted distribution to prevent key substitution. |
| **ML-KEM private key** | Held by receiver | **No** | Protect with an appropriate KMS/HSM/secret store; never log or send to the sender. |
| **Encapsulation message (KEM ciphertext)** | Generated by sender | **Yes, can travel in the clear** | Not an application-plaintext ciphertext; requires protocol framing and authentication. |
| **Shared secret** | Obtained by both sides after encapsulate/decapsulate | **No** | Typically passed to a KDF to derive AES-GCM / traffic-protection keys. |
| **Transcript/role/context** | Determined by both sides per protocol | Usually not secret | Participates in binding and domain separation; do not invent ad-hoc values when a protocol specifies them. |

ML-KEM **does not sign data**, **does not authenticate the sender's identity**, and **does not directly encrypt user data**. A secure channel requires public key / peer authentication, proper key derivation, and authenticated encryption.

## 4. The three FIPS 203 parameter sets: 512, 768, 1024

FIPS 203 defines three parameter sets with **different security levels, data sizes, and computational costs**.

| Parameter Set | NIST Security Level | Raw Public Key | Raw Private Key | Raw Ciphertext | Shared Secret |
| --- | --- | ---: | ---: | ---: | ---: |
| **ML-KEM-512** | Category **1** | 800 B | 1,632 B | 768 B | 32 B |
| **ML-KEM-768** | Category **3** | 1,184 B | 2,400 B | 1,088 B | 32 B |
| **ML-KEM-1024** | Category **5** | 1,568 B | 3,168 B | 1,568 B | 32 B |

These numbers are **raw FIPS 203 sizes**, not the lengths of `PublicKey.getEncoded()` or `PrivateKey.getEncoded()`: JCA typically wraps public keys in `X.509/SubjectPublicKeyInfo` and private keys in `PKCS#8`, adding metadata so encoded sizes can be larger.

**Do not assume "ML-KEM-768 = 768-bit key."** The number 768 identifies a parameter set defining the lattice configuration, not a secret key length. All three parameter sets produce a **32-byte shared secret** per the standard, while offering different security margins against attack.

On the Oracle/OpenJDK **SunJCE** provider:

- Calling `KeyPairGenerator.getInstance("ML-KEM")` **without `initialize`** defaults to **ML-KEM-768**.
- You should **explicitly initialize** `NamedParameterSpec.ML_KEM_768` so policy never depends on provider defaults, even when they match SunJCE's current default.
- `ML-KEM-512`, `ML-KEM-768`, and `ML-KEM-1024` are also valid algorithm names when requesting `KeyPairGenerator`.
- Choosing 512/768/1024 should follow **protocol and security requirements**, checking interoperability, network/handshake overhead, and compliance.

## 5. JCA service providers: who actually generates the key pair?

**Java Cryptography Architecture (JCA)** separates the **engine API** from the **service provider implementation**:

```mermaid
flowchart TD
    A["Application: KeyPairGenerator.getInstance('ML-KEM')"] --> B["JCA/JCE provider lookup"]
    B --> C["Preferred provider: SunJCE / other vendor"]
    C --> D["KeyPairGeneratorSpi ML-KEM"]
    D --> E["KeyPair (PublicKey, PrivateKey)"]
    E --> F["KEM.newEncapsulator / newDecapsulator"]
    F --> G["Selects KEM provider based on key if unpinned"]
```

The relevant engines serve **distinct roles**:

| JCA Engine | Typical Call | Purpose |
| --- | --- | --- |
| **`KeyPairGenerator`** | `getInstance("ML-KEM")` | Generate public/private key pairs. |
| **`KeyFactory`** | `getInstance("ML-KEM")` | Reconstruct/validate key structures from key specifications such as `X509EncodedKeySpec`. |
| **`KEM`** (`javax.crypto`) | `getInstance("ML-KEM")` | Create encapsulator/decapsulator instances for matching key pairs. |
| **`SecureRandom`** | `new SecureRandom()` | Supply entropy for key-pair generation and encapsulation; must come from a strong source. |
| **`KDF`** (JDK 25+) | `getInstance("HKDF-SHA256")` | Derive context-bound keys from the shared secret. |
| **`Cipher`** | `getInstance("AES/GCM/NoPadding")` | Encrypt and authenticate application data with the chosen/derived key. |
| **`Signature`** | `getInstance("ML-DSA")` | Sign and verify signatures; **not** an ML-KEM capability. |

### 5.1. Default provider vs. explicit provider

`KeyPairGenerator.getInstance("ML-KEM")` lets JCA select a supporting provider based on configured priority order, usually **SunJCE** in standard Oracle/OpenJDK builds. `generator.getProvider()` reveals which provider **was selected for key generation**.

You can pin a provider with `KeyPairGenerator.getInstance("ML-KEM", "SunJCE")`, but **avoid hardcoding `SunJCE` in shared libraries** unless specifically required:

- Provider names and implementations may differ across Oracle/OpenJDK builds, other distributions, or HSM-backed deployments.
- Default selection can take advantage of higher-priority providers for hardware acceleration or policy enforcement.
- A provider supporting `KeyPairGenerator` **does not necessarily** support `KEM` or `KeyFactory` for the same key type.
- Provider selection order can also be affected by security configuration properties such as `jdk.security.provider.preferred`; do not treat `Security.getProviders()` order as the whole picture.
- If security or compliance requires a specific provider, **configure it intentionally, verify the active provider, test on the exact target runtime image**, and fail fast if the provider lacks algorithm support.

**Never register custom providers or mutate global provider ordering inside business logic** as trial-and-error workarounds. Doing so alters the security surface for the entire JVM.

### 5.2. Verifying providers at runtime

In code:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-KEM");
System.out.println("KeyPairGenerator provider: "
        + generator.getProvider().getName());
```

From the JVM CLI:

```bash
java -version
java -XshowSettings:security:providers -version
```

Depending on the JDK vendor/launcher, `-XshowSettings:security:providers` prints information about registered security providers. This is an **inspection step**, not a substitute for actually calling `getInstance`: a listed provider might not implement the exact service or algorithm you need.

## 6. Standalone example: generating an ML-KEM-768 key pair and verifying KEM

Create **`MLKEMJcaDemo.java`**. This example uses **standard APIs available since JDK 24**, with no external libraries and no preview flags. It generates a key pair, prints the selected providers, uses the public key for encapsulation and the private key for decapsulation, and compares the shared secrets **without printing secret bytes**.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.spec.NamedParameterSpec;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public final class MLKEMJcaDemo {
    public static void main(String[] args) throws Exception {
        // Choose the ML-KEM algorithm family and a specific parameter set.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-KEM");

        generator.initialize(
                NamedParameterSpec.ML_KEM_768, new SecureRandom());

        KeyPair receiverKeys = generator.generateKeyPair();

        System.out.println("Key generator: " + generator.getAlgorithm());
        System.out.println("Key provider: "
                + generator.getProvider().getName());
        System.out.println("Public algorithm: "
                + receiverKeys.getPublic().getAlgorithm());
        System.out.println("Private algorithm: "
                + receiverKeys.getPrivate().getAlgorithm());

        // For the KEM algorithm, the KEM provider may be chosen per key.
        KEM kem = KEM.getInstance("ML-KEM");

        KEM.Encapsulator sender =
                kem.newEncapsulator(receiverKeys.getPublic());
        KEM.Encapsulated packet = sender.encapsulate();

        KEM.Decapsulator receiver =
                kem.newDecapsulator(receiverKeys.getPrivate());

        SecretKey senderSecret = packet.key();
        SecretKey receiverSecret =
                receiver.decapsulate(packet.encapsulation());

        // SunJCE allows exporting the shared secret in this example.
        // HSMs/other providers may return non-exportable keys.
        byte[] left = senderSecret.getEncoded();
        byte[] right = receiverSecret.getEncoded();
        if (left == null || right == null) {
            throw new IllegalStateException(
                    "Non-extractable key: use provider-aware validation");
        }

        boolean matches = MessageDigest.isEqual(left, right);
        System.out.println("Encapsulator provider: "
                + sender.providerName());
        System.out.println("Decapsulator provider: "
                + receiver.providerName());
        System.out.println("Encapsulation bytes: "
                + packet.encapsulation().length);
        System.out.println("Secret length: " + left.length);
        System.out.println("Shared secrets match: " + matches);

        if (!matches) {
            throw new AssertionError("KEM secret mismatch");
        }

        // Demo only: inspect result only. Never log or transmit secrets.
        java.util.Arrays.fill(left, (byte) 0);
        java.util.Arrays.fill(right, (byte) 0);
    }
}
```

Run on **JDK 24, 25 LTS, 26, or 27** with an ML-KEM implementation:

```bash
java -version
javac --release 24 MLKEMJcaDemo.java
java MLKEMJcaDemo
```

Output looks like:

```text
Key generator: ML-KEM
Key provider: SunJCE
Public algorithm: ML-KEM
Private algorithm: ML-KEM
Encapsulator provider: SunJCE
Decapsulator provider: SunJCE
Encapsulation bytes: 1088
Secret length: 32
Shared secrets match: true
```

This is the **expected example output on Oracle/OpenJDK SunJCE with ML-KEM-768**, not a contract requiring every JCA provider to print the exact same names. Other vendors may use different key names, formats, or encodings; the 1,088-byte ciphertext and 32-byte shared secret reflect **FIPS 203** sizes for the selected parameter set.

**Key takeaways from the example:**

1. `KeyPairGenerator` generates the key pair, **not** the shared secret directly.
2. `NamedParameterSpec.ML_KEM_768` makes the **exact parameter set** an explicit part of the protocol.
3. `KEM.getInstance("ML-KEM")` acquires the KEM engine; when unpinned, actual provider selection at `newEncapsulator`/`newDecapsulator` can depend on key type and provider capabilities.
4. `packet.encapsulation()` is the **message sent to the receiver**; `packet.key()` is the **sender-side secret** and must never be sent over that channel.
5. `receiver.decapsulate(...)` uses the private key from the matching key pair; on a valid protocol run, both sides obtain the same shared secret.
6. Using `MessageDigest.isEqual` to compare bytes is **for tests only**; in a real protocol, feed the shared secret into KDF/AEAD and never print it to logs.
7. For **non-exportable** keys, this example fails clearly; do not try to force `getEncoded()` or bypass HSM protections. Use provider-supplied comparison or integration tests instead.

**Zeroization warning:** `Arrays.fill(left, 0)` only clears the two `byte[]` copies held by the application. `SecretKey`, the KEM implementation, and heap/JVM memory may retain internal copies; do not treat this cleanup as proof that all traces of the secret are gone. Production code must manage key lifecycles per its threat model.

### 6.1. Why not use `KeyPairGenerator.initialize(768)`?

`KeyPairGenerator.initialize(int keysize)` has **algorithm-specific** semantics. The `768` in "ML-KEM-768" is a standardized parameter set name, **not an RSA modulus size or secret bit length**. Using **`NamedParameterSpec.ML_KEM_768`** is explicit and avoids guessing how a provider interprets an integer key size. It is the mechanism documented in JCA standard names and JDK guides.

### 6.2. Second style: selecting the parameter set name when obtaining the engine

Oracle/OpenJDK SunJCE supports:

```java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-KEM-1024");
KeyPair receiver = generator.generateKeyPair();
```

The first statement requests **the service for the 1024 parameter set**. This is valid on providers that register that service name; test availability before relying on it in multi-vendor libraries. `receiver.getPublic().getAlgorithm()` may still return **`"ML-KEM"`**, since that is the key's **algorithm family name**, so `getAlgorithm()` cannot reliably report the parameter set.

**Recommended in multi-provider documentation and projects:** use `KeyPairGenerator.getInstance("ML-KEM")` followed by `initialize(NamedParameterSpec.ML_KEM_768)` and inspect the provider. Fixed parameter-set names like `ML-KEM-768` are convenient when the provider/JCA guarantees per-parameter services.

## 7. Listing providers that support ML-KEM cleanly

JCA lets you inspect registered `Provider` instances and their `Provider.Service` entries. When debugging "algorithm not found" errors, this helps distinguish:

- Machines running an older JDK **without ML-KEM support**.
- Current providers that do not implement `KeyPairGenerator`, `KEM`, or `KeyFactory` services.
- A service existing while a **specific parameter set or key type** is unsupported.
- Runtime environments with different providers than your IDE or CI.
- A provider present in the list but **not prioritized or selected** for actual calls.

File **`ListMlKemProviders.java`** (standalone):

```java
import java.security.Provider;
import java.security.Security;
import java.util.Locale;
import java.util.Set;

public final class ListMlKemProviders {
    private static final Set<String> ENGINES =
            Set.of("KeyPairGenerator", "KeyFactory", "KEM");

    public static void main(String[] args) {
        for (Provider provider : Security.getProviders()) {
            for (Provider.Service service : provider.getServices()) {
                String type = service.getType();
                String algorithm =
                        service.getAlgorithm().toUpperCase(Locale.ROOT);

                if (ENGINES.contains(type)
                        && algorithm.startsWith("ML-KEM")) {
                    System.out.printf(
                            "%s | %s | %s%n",
                            provider.getName(),
                            type,
                            service.getAlgorithm());
                }
            }
        }
    }
}
```

Run:

```bash
javac --release 24 ListMlKemProviders.java
java ListMlKemProviders
```

On an Oracle/OpenJDK build with SunJCE, you will see services such as:

```text
SunJCE | KeyPairGenerator | ML-KEM
SunJCE | KeyFactory | ML-KEM
SunJCE | KEM | ML-KEM
```

**Do not treat this printed list as exhaustive or immutable:** providers may also publish `ML-KEM-512`, `ML-KEM-768`, `ML-KEM-1024`, appear in different orders, or expose **aliases** that do not appear as separate `Provider.Service` entries. This snippet only lists **registered services with published names** and does not test actual key-generation capability.

To verify a specific provider, **instantiate the engine and generate a key pair** in an integration test rather than relying solely on service metadata.

### 7.1. Dynamic provider selection by policy

For standard applications:

```java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-KEM");
```

For environments **requiring a specific provider** after verifying services and compliance:

```java
// Example pinning to SunJCE; not recommended as a universal default.
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-KEM", "SunJCE");
generator.initialize(NamedParameterSpec.ML_KEM_768);
```

If `SunJCE` is not registered: `NoSuchProviderException`. If the provider does not implement `ML-KEM`: `NoSuchAlgorithmException`. If the provider does not support the requested parameter set: `InvalidAlgorithmParameterException` or an implementation-specific exception.

In HSM deployments, the designated provider may support keypair generation without allowing private key export. **Never require every provider to return `PrivateKey.getEncoded()`**; doing so defeats keeping keys inside hardware.

## 8. Distinguishing the `KeyPairGenerator` provider from the `KEM` provider

This is a critical distinction in JCA/JCE:

**`KeyPairGenerator`:** `getInstance("ML-KEM")` picks a key-pair generation service/provider immediately. `generator.getProvider().getName()` confirms that provider.

**`KEM`:** if you call `KEM.getInstance("ML-KEM")` **without specifying a provider**, the engine can **defer provider selection until `newEncapsulator(publicKey)` or `newDecapsulator(privateKey)`**. The actual providers can differ between the two calls depending on the public/private key types and provider capabilities.

Proper diagnostics:

```java
KEM kem = KEM.getInstance("ML-KEM");
KEM.Encapsulator sender = kem.newEncapsulator(publicKey);
KEM.Decapsulator receiver = kem.newDecapsulator(privateKey);

System.out.println("Encap provider: " + sender.providerName());
System.out.println("Decap provider: " + receiver.providerName());
```

Here `publicKey` and `privateKey` are assumed to be valid existing key instances. Do not mistakenly try `kem.getProvider()` as with `KeyPairGenerator`; **to inspect the provider chosen for KEM, call `providerName()` on the encapsulator/decapsulator**.

### 8.1. Why is provider selection delayed?

A key may be:

- A Java software key generated by **SunJCE** with an exportable encoded form.
- An opaque private key stored on an **HSM**, where Java holds only a provider handle with no raw private bytes.
- A key from a third-party provider requiring a KEM service compatible with that key type.

If `KEM.getInstance("ML-KEM")` committed to a provider **too early**, it might choose an implementation unable to use the key. *Delayed provider selection* lets the engine match a suitable service once the **input key type** is known. Checking only `KeyPairGenerator.getProvider()` is therefore **insufficient** to prove the entire encapsulation/decapsulation flow stays within an intended provider or compliance boundary.

### 8.2. When should you pin the provider for both steps?

If your architecture mandates a **single designated crypto provider**, you can bind both:

```java
KeyPairGenerator kpg =
        KeyPairGenerator.getInstance("ML-KEM", "SunJCE");
KEM kem = KEM.getInstance("ML-KEM", "SunJCE");
```

With an HSM provider, however, do not assume both services exist under the same provider name. **Verify the service/provider matrix** and distinguish compliance goals from performance goals. When one side of a network uses provider A and the other uses provider B, **compatibility at the FIPS 203, key-format, and protocol levels** determines whether they interoperate; provider names do not have to match across systems.

## 9. Storing and reconstructing public keys via `KeyFactory`

The receiver typically publishes its public key (e.g., in a certificate or trusted configuration), and the sender must load it in Java. When the provider supports encoded keys, **`KeyFactory`** converts bytes encoded under a standard key specification back into a `PublicKey`.

**Integration method snippet**, reusing the key pair from Section 6:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

// Both variables below are assumed to exist in an application method.
byte[] encodedPublic = receiverKeys.getPublic().getEncoded();
if (encodedPublic == null) {
    throw new IllegalStateException("Public key not exportable");
}

KeyFactory factory = KeyFactory.getInstance("ML-KEM");
PublicKey reconstructed =
        factory.generatePublic(new X509EncodedKeySpec(encodedPublic));

// This PublicKey can be passed to KEM.newEncapsulator(...)
System.out.println("Decoded algorithm: "
        + reconstructed.getAlgorithm());
```

This approach expects **X.509 SubjectPublicKeyInfo/DER public keys**, not **raw FIPS 203 public-key bytes**. If you need to exchange raw bytes, use an **import/export mechanism defined by the provider and protocol**, rather than wrapping raw bytes directly in `X509EncodedKeySpec` and expecting it to parse.

For exportable private keys, Java commonly uses `PKCS8EncodedKeySpec`, but **do not export private keys just for demonstration**; on an HSM, `PrivateKey.getEncoded()` may intentionally return `null`. For persistence, choose a compatible KMS, HSM, or KeyStore rather than writing private keys to plaintext files or logs.

### 9.1. Public key authentication: an unskippable step

Publishing a public key **does not make it trustworthy**. If an attacker substitutes the receiver's public key with their own, the sender will encapsulate to the attacker. Because ML-KEM **does not authenticate identity**, you need a mechanism such as:

- PKI/certificates with protocol-appropriate chain and identity validation.
- Keys provisioned or pinned over a trusted channel.
- A securely designed protocol providing signature and transcript authentication.
- TLS 1.3 or a supported HPKE/hybrid KEM implementation where applicable.

**Do not invent a custom handshake protocol just because you have `KeyPairGenerator` and `KEM`.** This is an API exercise, not a complete production protocol design.

## 10. ML-KEM with KDF, AES-GCM, and post-quantum cryptography

Generating a key pair is only **the first step**. In a secure protocol, the shared secret from `KEM` usually becomes **input keying material** for **HKDF**, whose derived keys then drive **AES-GCM** or another suitable AEAD cipher.

```mermaid
flowchart LR
    A["KeyPairGenerator ML-KEM"] --> B["Receiver public/private key"]
    B --> C["KEM encapsulate / decapsulate"]
    C --> D["Shared secret 32 bytes"]
    D --> E["HKDF + context / transcript"]
    E --> F["Traffic key / role-specific key"]
    F --> G["AES-GCM or AEAD"]
    H["Public key / peer authentication"] --> C
```

**Key distinctions:**

- **ML-KEM** is a **Key Encapsulation Mechanism** (FIPS 203); it does not directly protect application payloads.
- **ML-DSA** is a **digital signature** algorithm (FIPS 204, JEP 497 in JDK 24); it cannot encapsulate keys.
- **HKDF** is a **KDF**, not a substitute for key exchange or signatures; in JDK 24, `javax.crypto.KDF` is preview, whereas in JDK 25+ it is final.
- **AES-GCM** provides **authenticated encryption**; it requires nonces never to repeat under the same key, and tags must be verified.
- **KEM ciphertext** is the message sent from sender to receiver during encapsulation, **not the ciphertext of application data**.
- Having a shared secret does not imply **peer authentication** or key confirmation; the protocol must handle those.

**Do not use `packet.key().getEncoded()` directly as an AES key in general applications** merely because the shared secret is 32 bytes. Protocols normally require HKDF, transcript binding, domain separation, key rotation, and directional key separation. Follow the protocol specification for structure and labels.

### 10.1. Hybrid key exchange is not arbitrary byte concatenation

Some modern protocols combine **ML-KEM** with **X25519/ECDHE** to protect against weaknesses in either a newly standardized algorithm or classical assumptions under a given threat model. However, how shared secrets, transcripts, and labels are combined must follow an **analyzed specification**, not simply concatenating `mlkemSecret || x25519Secret` with an invented hash formula.

In JDK 27, SunJSSE documentation lists **hybrid named groups** for TLS; having an ML-KEM provider **does not automatically enable every hybrid mode** or ensure peer support. When deploying TLS, rely on the library's negotiation and trust management rather than replacing application code with a raw `KEM` demo.

## 11. Selecting parameter sets and providers for production

A sound decision rests on **security level, compliance, network compatibility, HSM capabilities, and operational cost**.

| Scenario | Consideration / Choice | Risk if Ignored |
| --- | --- | --- |
| Protocol mandates security matching ML-KEM-768 | Select `NamedParameterSpec.ML_KEM_768`, verify provider and peer. | Two sides pick incompatible parameter sets, breaking key/ciphertext interoperability. |
| Bandwidth- or packet-size-constrained platform | Measure public key/ciphertext on the wire and framing overhead. | Large handshakes cause fragmentation or timeouts. |
| FIPS-validated / HSM provider required | Use a provider with the right cryptographic boundary and certification status; test actual services. | Standard algorithm support **does not automatically mean** the module/provider is FIPS validated. |
| Multi-vendor JDK cloud deployment | Call `getInstance("ML-KEM")` and verify the provider in smoke tests. | Hardcoding `SunJCE` breaks portability on different JDK distributions. |
| Private keys must be non-exportable | Use an HSM/KMS/PKCS#11 provider with **real** ML-KEM support. | Calling `getEncoded()` either leaks keys or fails. |
| High-volume key establishment | Benchmark keygen, encapsulate, decapsulate, and allocations. | Choosing an overly heavy parameter set violates SLA latency/CPU budgets. |
| Long-term archival security | Review rotation policy, algorithm agility, protocol, and threat model. | Future algorithm migration fails if wire formats are unversioned. |
| Sender and receiver use different providers | Test public key import/export, FIPS 203 encoding, and KEM interop. | Confusing X.509 encoding with raw FIPS 203 bytes breaks key loading. |

### 11.1. Never treat a provider name as a security certification

`SunJCE` is a JDK-provided implementation, not a blanket label meaning "certified for every regulation." `KeyPairGenerator.getProvider().getName()` returns only the **provider name**. If a product requires FIPS or PKCS#11 certification, verify the exact module version, operating mode, boundary, and validation certificate with your vendor and compliance team.

Never embed provider names into network wire formats as a requirement for communication. Wire messages should declare the **algorithm, parameter set, and encoding** per the protocol; two compliant providers can interoperate even when their names differ.

## 12. Testing and common pitfalls when switching JDKs or providers

### 12.1. Minimum test matrix

| Test Case | Condition | Expectation |
| --- | --- | --- |
| **Keygen parameter set** | Generate keypairs with `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024` | Provider accepts supported parameter sets; key pairs have the expected types. |
| **Provider selection** | `getInstance("ML-KEM")` | Log `getProvider()` and verify against policy allowlist if required. |
| **Provider pinning** | `getInstance("ML-KEM", providerName)` | Fail fast if the provider/service is unavailable; never silently fall back to a weaker algorithm. |
| **KEM end-to-end** | Encapsulate with public key, decapsulate with matching private key | Both shared secrets match without printing secret bytes. |
| **Wrong private key** | Encapsulation for key A, decapsulation with private key B | Must not be accepted as a valid session; KDF/AEAD verification must fail. |
| **Tampered ciphertext** | Flip 1 byte in the encapsulation message | Do not assume every provider throws an exception; verify decapsulation behavior and protocol authentication. |
| **Wire format** | Export/import public key via `KeyFactory` | Reconstructs key accurately using supported encoding and provider. |
| **Opaque HSM key** | `PrivateKey.getEncoded() == null` | KEM flow still works if supported by provider without exporting private bytes. |
| **Provider mismatch** | `KeyPairGenerator` on provider A, `KEM` on provider B | Succeeds if providers interoperate; otherwise fails clearly with no uncontrolled fallback. |
| **JDK matrix** | JDK 24, 25 LTS, 26, 27 | No `--enable-preview` needed for ML-KEM; service names and encodings tested. |
| **CSPRNG** | Properly initialized `SecureRandom` | Never use deterministic RNG or fixed seeds in production. |
| **Compliance** | Production security configuration enabled | Provider, version, approved mode, and key policy match environment requirements. |
| **Performance** | Warm-up and repeated runs on representative workloads | Compare keygen, encap, decap latencies and allocations; never rely on single-shot runs for SLAs. |

### 12.2. Crucial property of invalid ciphertexts

ML-KEM applies **implicit rejection** to certain invalid ciphertexts: decapsulation **can return a pseudorandom fallback shared secret** instead of immediately throwing an exception. Expecting "any modified byte throws an exception" is therefore incorrect in general.

What the protocol must guarantee is that **derived shared secrets mismatch**, causing **key confirmation or AEAD authentication to fail** whenever a message is altered or the wrong private key is used. Never log raw shared secrets for debugging, and avoid exposing differing decapsulation results through unnecessary timing or error oracles.

**Never treat the demo's shared-secret equality check as MITM protection:** an attacker can swap the public key before the sender encapsulates. Authenticate the public key before use.

### 12.3. Troubleshooting table

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `NoSuchAlgorithmException: ML-KEM` | JDK too old, provider lacks the service, or disabled in security config. | Use JDK 24+ with ML-KEM; inspect registered providers and services. |
| `NoSuchProviderException` | Pinning an unregistered provider name. | Configure the provider properly; avoid unnecessary hardcoding. |
| `InvalidAlgorithmParameterException` | Parameter set unsupported by the provider. | Pass `NamedParameterSpec.ML_KEM_512/768/1024` matching provider support. |
| `InvalidKeyException` creating `KEM.Encapsulator` | Wrong public key type, parameter set, or unsupported key format. | Check key provenance, provider, and key format; run interop tests. |
| `InvalidKeyException` creating `KEM.Decapsulator` | Invalid private key or provider cannot handle opaque key. | Select a KEM provider compatible with where the key was generated/stored. |
| `InvalidKeySpecException` | Passing raw FIPS 203 bytes as X.509/PKCS8, or malformed encoded key. | Use `X509EncodedKeySpec`/`PKCS8EncodedKeySpec` with the matching encoded format. |
| `getEncoded() == null` | Provider intentionally prohibits exporting private or secret keys. | Avoid exporting; perform operations inside the provider/HSM. |
| `Shared secrets match: false` in demo | Mismatched keys, corrupted ciphertext, provider bug, or improper protocol transform. | Verify key pair, wire format, and provider; never work around with hardcoded keys. |
| No `KEM.getProvider()` method | KEM selects its provider when creating the encapsulator/decapsulator. | Call `providerName()` on those objects. |
| `key.getAlgorithm()` prints `ML-KEM` instead of `ML-KEM-768` | Keys report the **algorithm family** name; parameter set is separate metadata. | Track the parameter set at initialization/protocol metadata; do not infer from `getAlgorithm()`. |
| "ML-KEM is enabled so TLS is quantum-protected" | Having the API does not mean the handshake negotiated it. | Verify TLS named groups, peer support, policy, and protocol audits. |
| Errors transferring keys between providers | Key object is provider-specific or encoding/format is unsupported. | Test interoperability using standard public key formats and secure private key handling. |

## 13. Operations, key lifecycle governance, and safe logging

### 13.1. Key protection rules

- **Private keys** and **shared secrets** are sensitive: keep them out of logs, debug dumps, exception messages, metric labels, and ad-hoc serialization.
- **Public keys** may be distributed, but must be bound to an **authenticated identity**; use certificates or trusted trust stores where appropriate.
- Never store private keys in source code, plaintext files, or public container/image layers.
- With HSMs/KMSs, test **key generation, non-extractability, KEM service support, auditing, and rotation** on real hardware.
- Log **key ID, algorithm, parameter set, provider, and version**, never secret bytes. Use stable key IDs for private key lookup and enforce validity windows and rotation.
- Never reuse a single key pair across unrelated protocols without a security proof; follow key-usage and lifecycle policies.
- Treat zeroing temporary `byte[]` buffers as **best effort**, not guaranteed erasure of copies inside providers.
- For KEM secrets, use KDF/AEAD per the protocol to **separate keys by purpose**; never reuse the same bytes across all roles.

### 13.2. Monitoring without leaking sensitive data

What to track:

| Metric | Safe to Log | Never Log |
| --- | --- | --- |
| JDK/provider | JDK vendor/build, provider name/version, algorithm, parameter set | Private keys or raw shared secrets |
| Performance | Keygen/encap/decap latencies, timeout/error counts | Raw ciphertext or private-key bytes unnecessarily |
| Protocol | Handshake outcome, selected algorithm, key ID, privacy-safe authenticated peer ID | Raw application secrets or plaintext |
| Resources | CPU, memory, provider/hardware availability | HSM credentials/PINs or key blobs |
| Errors | Exception type, stage of failure, sanitized error codes | Full dumps containing keys or confidential transcripts |

A log entry saying "Provider: SunJCE" **does not prove** the key stayed inside an HSM or proper security boundary. Verify the active KEM provider, key policy, and provider audit logs.

### 13.3. When upgrading JDK or providers

1. Pin JDK versions and providers in your test matrix; never assume the default provider stays fixed forever.
2. Run a **keygen → encapsulate → decapsulate** self-test on deployment, checking the expected parameter set.
3. Test **public key** export/import without requiring **private key** export.
4. Test dedicated providers and missing/unavailable provider cases without silently falling back to weaker algorithms.
5. Test key rotation, messages stored before rotation, key IDs, and decryption/verification of older sessions per retention policy.
6. Validate cryptographic protocol negotiation / hybrid key exchange at the TLS or application layer, not only JCA unit tests.
7. For JDK 24 programs using only ML-KEM, do not retain unnecessary preview flags; if also using JDK 24 preview `javax.crypto.KDF`, treat those flags as a separate KDF concern.
8. Monitor **NIST FIPS 203** errata/guidance and JDK/vendor security advisories.

## 14. Practice exercises by difficulty

1. Run `MLKEMJcaDemo` with `NamedParameterSpec.ML_KEM_512` and `ML_KEM_1024`. Print **provider name, ciphertext length, and secret length** (never print the secret).
2. Compare `KeyPairGenerator.getInstance("ML-KEM")` (uninitialized, solely to observe the provider default) against `initialize(NamedParameterSpec.ML_KEM_768)` on SunJCE; explain why explicit initialization is still recommended.
3. Run `ListMlKemProviders` across two JDK distributions; compare registered services and actual `getInstance` outcomes.
4. Call `getInstance("ML-KEM", "ProviderNotInstalled")` and observe the exception type; do not add a weak fallback.
5. Inspect `sender.providerName()` and `receiver.providerName()`. Why can't you infer them solely from `generator.getProvider()` in every system?
6. Save `receiverKeys.getPublic().getEncoded()` to a test buffer, reconstruct it via `KeyFactory` and `X509EncodedKeySpec`, and encapsulate using the reconstructed public key.
7. Test using a **different private key** or modifying the encapsulation message; explain why you **must not rely on a decapsulation exception** to detect attacks.
8. Design an integration test for a non-exportable private key (simulated HSM or test double) verifying that your code never calls `getEncoded()` on the private key.
9. Draw a diagram separating **ML-KEM → HKDF → AEAD**, clearly marking confidential vs. public data and sender vs. receiver roles.
10. Draft a key rotation and provider migration policy: specify which metadata must be versioned to identify the key, parameter set, and wire encoding.
11. Benchmark all three parameter sets on your target JDK/CPU/HSM: keygen latency, encap/decap throughput, p95/p99, and handshake message size.
12. Write a short explanation of why `ML-DSA` cannot replace `ML-KEM` and why ML-KEM does not authenticate public keys.

## 15. Official sources and key takeaways

- [OpenJDK JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism](https://openjdk.org/jeps/496): milestone for **final ML-KEM support in JDK 24**.
- [NIST FIPS 203 — Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final): three parameter sets, algorithms, and post-quantum security model. Check current errata on the standard page.
- [Oracle JDK 24 — Security Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): SunJCE/ML-KEM, provider precedence, and default parameter set.
- [Oracle JDK 27 — Security Providers](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html): current list of SunJCE ML-KEM `KeyPairGenerator`, `KeyFactory`, and `KEM` services, plus guidance against hardcoding providers unnecessarily.
- [Oracle JDK 24 — `KeyPairGenerator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/KeyPairGenerator.html): `getInstance`, `initialize(AlgorithmParameterSpec, SecureRandom)`, `getProvider`, and `generateKeyPair`.
- [Oracle JDK 27 — `NamedParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/NamedParameterSpec.html): `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`; constants available since JDK 24.
- [Oracle JDK 27 — `KEM`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KEM.html): `getInstance`, `newEncapsulator`, `newDecapsulator`, delayed provider selection.
- [Oracle JDK 27 — `KEM.Encapsulator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KEM.Encapsulator.html): `encapsulate()` and `providerName()`.
- [Oracle JDK 27 — `KEM.Decapsulator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KEM.Decapsulator.html): `decapsulate()` and `providerName()`.
- [Oracle JDK 27 — `KeyFactory`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyFactory.html), [`X509EncodedKeySpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html): importing encoded public keys.
- [Oracle JDK 27 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): service lookup, providers, KEM, and crypto workflows.
- [Oracle JDK 24 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): `ML-KEM`, `ML-KEM-512/768/1024` names, and key algorithm naming rules.
- [OpenJDK JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): HKDF/KDF as a standard API from JDK 25.
- [NIST SP 800-227 — Recommendations for Key-Encapsulation Mechanisms](https://csrc.nist.gov/pubs/sp/800/227/final): guidance on implementing and using KEMs in security protocols.

**Remember:** ML-KEM per **FIPS 203** is **officially supported starting in JDK 24 (JEP 496)**, while `javax.crypto.KEM` has been final since JDK 21. To generate a key pair, use **`KeyPairGenerator.getInstance("ML-KEM")`**, **`initialize(NamedParameterSpec.ML_KEM_768, new SecureRandom())`**, and **`generateKeyPair()`**. In JCA, **let provider selection follow configuration** unless specifically required, and verify via **`generator.getProvider()`**; during encapsulation/decapsulation, inspect **`Encapsulator.providerName()`** and **`Decapsulator.providerName()`** because KEM may defer provider selection per key. Public keys must be **authenticated**, private keys and shared secrets must be **kept secret**, and ML-KEM must be paired with a **KDF, AEAD, and reviewed protocol** to build a secure communication channel.
