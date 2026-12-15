# ML-KEM-512, ML-KEM-768, and ML-KEM-1024 Parameter Sets

## 1. Objectives and support status on Java 24

**ML-KEM** (*Module-Lattice-Based Key-Encapsulation Mechanism*) is a lattice-based **shared-secret encapsulation and recovery** mechanism (*key encapsulation mechanism*, KEM) standardized by NIST in **FIPS 203** in 2024. It belongs to a class of cryptography designed to resist attacks using sufficiently large-scale quantum computers. In **Java 24**, **JEP 496** adds ML-KEM to the standard security components of the JDK, with three parameter sets:

- **`ML-KEM-512`** — NIST **security category 1**.
- **`ML-KEM-768`** — NIST **security category 3**.
- **`ML-KEM-1024`** — NIST **security category 5**.

The goal of the **ML-KEM Key Encapsulation** chapter in module **`JAVA_VERSION_JAVA24`** is to accurately identify the **three parameter sets**, understand differences in security levels and key/ciphertext sizes, select the right parameters via **`NamedParameterSpec`**, and verify the **KeyGen → Encaps → Decaps** flow using JCA/JCE APIs.

> **Current status (November 2026):** ML-KEM under JEP 496 **has been an official feature since JDK 24**, and remains available in newer releases such as Java 25/26/27. **Neither `--enable-preview` nor `--add-modules` is needed** just to use ML-KEM. `javax.crypto.KEM` has existed since Java 21, but **SunJCE added the ML-KEM algorithm starting in Java 24**. JDK 24 is a non-LTS release past Oracle's regular update window; for new projects, use a supported JDK (such as Java 25 LTS) and verify the provider of your specific JVM distribution. Do not confuse this status with `javax.crypto.KDF`, which was **preview in Java 24** and standardized in Java 25.

**What ML-KEM does not do:** It **does not authenticate the identity** of sender or receiver, **is not a digital signature** (that problem class belongs to ML-DSA), **does not directly encrypt bulk data**, and **does not make an application secure merely by calling an API**. A complete protocol also needs authenticated public-key distribution, key derivation, authenticated encryption, key lifecycle management, and protection against downgrade attacks.

## 2. How the KEM model works

ML-KEM has **three** standard operations:

1. **KeyGen**: the receiver generates an **encapsulation key** (public key) and a **decapsulation key** (private key).
2. **Encaps**: the sender uses the receiver's **authenticated public key** to produce a **KEM ciphertext** (*encapsulation message*) and a **shared secret**.
3. **Decaps**: the receiver uses the **private key** and the KEM ciphertext to recover the **corresponding shared secret**.

```text
       RECEIVER                                      SENDER
 ┌─────────────────────┐                     ┌────────────────────────┐
 │ ML-KEM.KeyGen       │                     │ Receive public key     │
 │ public ek / private dk│                   │ (verify identity!)     │
 └───────┬─────────┬───┘                     └──────────┬─────────────┘
         │         │                                    │
      public ek ───────────────────────────────────────►│
         │         │                                    ▼
         │         │                         ML-KEM.Encaps(ek)
         │         │                           ┌────────┴──────┐
         │         │                           │               │
         │         │                        shared K      ciphertext c
         │         │                           │               │
         │         │                           │  ◄────────────┘
         │         ▼                           │  send c publicly
         │    ML-KEM.Decaps(dk, c)             │
         │         │                           │
         │      shared K' ◄──── K' = K ────────┘
         │
         └─ secret key dk NEVER leaves over the network
```

On the happy path without tampering, **`K' = K` with overwhelming probability**. Ciphertext `c` and encapsulation public key `ek` may be transmitted publicly, while `dk` and `K` must be kept secret.

**Use accurate terminology:** A KEM produces a **shared secret**; it does not provide a full *mutually authenticated* key exchange session. If an attacker replaces the receiver's public key, the sender can encapsulate to the attacker. Therefore, **public key authentication** via certificates, signatures, or a verified mechanism is mandatory in real designs.

## 3. Comparison of the three parameter sets per NIST FIPS 203

This is the core reference table of the lesson. The sizes below are **raw ML-KEM data formats per FIPS 203**, not Java object sizes or certificate file sizes:

| Property | `ML-KEM-512` | `ML-KEM-768` | `ML-KEM-1024` |
| --- | ---: | ---: | ---: |
| **NIST security category** | **1** | **3** | **5** |
| Public encapsulation key `ek` | **800 bytes** | **1,184 bytes** | **1,568 bytes** |
| Private decapsulation key `dk` | **1,632 bytes** | **2,400 bytes** | **3,168 bytes** |
| Ciphertext / encapsulation message `c` | **768 bytes** | **1,088 bytes** | **1,568 bytes** |
| **Shared secret `K`** | **32 bytes** | **32 bytes** | **32 bytes** |
| NIST reference security target | AES-128 key search | AES-192 key search | AES-256 key search |

Source: **NIST FIPS 203, Tables 2 and 3**; these figures are also confirmed in **RFC 9936 (2026), Appendix B**.

### Understanding 512, 768, and 1024 accurately

- **`512/768/1024` is not the shared secret bit length**. All three produce a **256-bit (32-byte)** secret.
- Neither does it mean the public key is only 512/768/1024 bits long; `ek` alone is 800/1,184/1,568 **bytes**.
- **Security category 1/3/5** are **reference levels** as defined by NIST's post-quantum evaluation framework. Do not oversimplify this to "ML-KEM-1024 guarantees exact 256-bit quantum security" across every attack model.
- Parameter set name, security level, and shared secret length are **three distinct properties**. Never use `secret.length == 32` to guess which parameter set was used.

### Network transmission overhead

If a scenario needs to transmit both the **public encapsulation key** and **KEM ciphertext** in raw FIPS form within a single session, the theoretical payload total (excluding protocol metadata, certificates, ASN.1, signatures, framing, or TLS overhead) is:

| Parameter Set | `ek + c` (bytes) | Delta vs. 512 |
| --- | ---: | ---: |
| `ML-KEM-512` | 800 + 768 = **1,568** | — |
| `ML-KEM-768` | 1,184 + 1,088 = **2,272** | **+704 bytes** |
| `ML-KEM-1024` | 1,568 + 1,568 = **3,136** | **+1,568 bytes** |

When the public key is long-lived, pre-distributed, or safely cached, the per-encapsulation transmission cost is primarily the corresponding ciphertext. When the public key sits inside a certificate or other ASN.1 structure, the **actual wire size is larger** than these raw figures.

**Trade-off:** raising the security category enlarges keys and ciphertexts and typically increases CPU and memory cost. Do not default to `ML-KEM-1024` as best for every application; base the choice on policy, protocol requirements, client resources, and latency/bandwidth budgets.

## 4. Mathematical parameters behind the names

FIPS 203 specifies ML-KEM using two fixed constants and five variable parameters:

| FIPS 203 Parameter | `ML-KEM-512` | `ML-KEM-768` | `ML-KEM-1024` |
| --- | ---: | ---: | ---: |
| `n` — polynomial degree | 256 | 256 | 256 |
| `q` — modulus | 3329 | 3329 | 3329 |
| `k` — matrix dimension / module rank | **2** | **3** | **4** |
| `η₁` — noise distribution for certain vectors | 3 | 2 | 2 |
| `η₂` — noise distribution for other components | 2 | 2 | 2 |
| `dᵤ` — compression bits for `u` component | 10 | 10 | 11 |
| `dᵥ` — compression bits for `v` component | 4 | 4 | 5 |
| Minimum RBG strength requirement | 128 bits | 192 bits | 256 bits |

Where:

- **`n = 256`** and **`q = 3329`** are identical across all three variants; going from 512 → 1024 does not double the polynomial degree.
- **`k`** determines the dimension of vectors/matrices in the *module learning with errors* (MLWE) problem; increasing `k` is the primary driver of larger key sizes and computation.
- **`η₁`, `η₂`** define the noise distributions used in internal steps.
- **`dᵤ`, `dᵥ`** govern the number of bits used to compress ciphertext components.
- **RBG strength** is a requirement on the **random bit generator source**, **not** the shared secret length or a guarantee that any arbitrary `SecureRandom` instance meets that level.

**In Java applications, never pass custom `k/η/d` values to assemble a "custom" ML-KEM.** FIPS 203 approves **three whole parameter sets**; use `NamedParameterSpec.ML_KEM_512`, `ML_KEM_768`, or `ML_KEM_1024`. Re-implementing ML-KEM in application code to tweak parameters can break interoperability and security guarantees.

## 5. Which parameter set should you choose for production?

There is no single "fastest yet universally secure" option. Start from your **threat model, security policy, and interoperability protocol**:

| Use Case | Recommended Choice | Notes |
| --- | --- | --- |
| Constrained devices/bandwidth where **category 1** meets policy | **`ML-KEM-512`** | Saves public key/ciphertext size; do not use when integration standards mandate a higher category. |
| General applications needing balanced security/size/performance | **`ML-KEM-768`** | A pragmatic starting point when allowed by the protocol; this is also SunJCE's default when uninitialized, though explicit selection is still recommended. |
| Long-lived data/keys where policy requires **category 5** | **`ML-KEM-1024`** | Larger public keys, ciphertexts, and CPU cost; test on constrained clients, handshakes, and memory budgets. |
| Protocol or partner mandates a specific variant | **Exact mandated variant** | Never downgrade unilaterally or swap for a "stronger" one if it breaks message compatibility. |
| Systems requiring both classical and post-quantum security | **Standardized hybrid construction** | Never combine two shared secrets with ad-hoc addition or XOR outside a specification. |

**Defaults must be intentional.** JDK 24 SunJCE uses `ML-KEM-768` when an `ML-KEM` generator is not initialized with parameters, but that is a **provider default**, not a protocol guarantee. When interoperating with other systems, pin parameters with `NamedParameterSpec` and record/publish the appropriate algorithm identifier.

### Security category does not replace full-protocol evaluation

Choosing ML-KEM-1024 does not automatically make TLS, a custom KEM session, or the derived AES key "category-5 secure" if:

- Public keys are unauthenticated, enabling **man-in-the-middle** attacks.
- The KDF, key schedule, or symmetric encryption algorithm/key length fails to meet the target.
- Negotiation allows **downgrades** to weaker parameter sets.
- Private keys leak via logs, insecure backups, storage timing, access flaws, or side channels.
- The system uses long-lived keys without periodic rotation or proper certificate management.

**Key takeaway:** The parameter set governs the properties of **ML-KEM**, not every guarantee of the overall application.

## 6. Which APIs map the three parameter sets in Java 24?

JEP 496 adds ML-KEM support to familiar JCA/JCE engines:

| Java API | Role |
| --- | --- |
| `java.security.KeyPairGenerator` | Generates public/private keys for a selected ML-KEM set. |
| `java.security.spec.NamedParameterSpec` | Represents the **parameter set**: `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`. |
| `javax.crypto.KEM` | Creates an encapsulator from a public key and a decapsulator from a private key. |
| `javax.crypto.KEM.Encapsulated` | Carries the `SecretKey`, ciphertext/encapsulation message, and any other required info. |
| `java.security.KeyFactory` | Reconstructs/translates keys via key specifications or appropriate key encodings. |
| **`SunJCE`** (in Oracle/OpenJDK 24) | Provider shipping ML-KEM implementations; verify support on other environments. |

These are **official APIs since Java 24**, not preview code. Both `KEM` and `KeyPairGenerator` use the algorithm name **`"ML-KEM"`** with keys belonging to a specific parameter set:

```java
import java.security.KeyPairGenerator;
import java.security.spec.NamedParameterSpec;
import javax.crypto.KEM;

KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-KEM");
generator.initialize(NamedParameterSpec.ML_KEM_768);

KEM kem = KEM.getInstance("ML-KEM");
```

This is a **snippet inside a method** handling checked exceptions, not a standalone runnable file. Generating key pairs with `NamedParameterSpec.ML_KEM_512` or `ML_KEM_1024` works identically.

### Selecting via parameter-set-specific algorithm names

In addition to `"ML-KEM"`, Java Security Standard Algorithm Names publishes:

```java
KeyPairGenerator.getInstance("ML-KEM-512");
KeyPairGenerator.getInstance("ML-KEM-768");
KeyPairGenerator.getInstance("ML-KEM-1024");
```

These names are supported by **SunJCE**, but for general-purpose code, the **`getInstance("ML-KEM")` + `initialize(NamedParameterSpec...)`** pattern is easier to parameterize and test. **`keyPair.getPublic().getAlgorithm()` may return just `"ML-KEM"`**, rather than `"ML-KEM-768"`. Do not rely on `getAlgorithm()` alone to determine the parameter set.

### Do not pass `512/768/1024` as an RSA-style key size

```java
// Do NOT infer RSA-style key sizes:
// generator.initialize(768);

// Correct: select the FIPS 203 parameter set:
generator.initialize(NamedParameterSpec.ML_KEM_768);
```

Here, `512/768/1024` identify **an entire lattice parameter set**, not a customizable `keysize` in bits as in RSA or AES.

## 7. Complete Java example: testing all three parameter sets

Create **`MlKemParameterSetsDemo.java`**:

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class MlKemParameterSetsDemo {
    private static final SecureRandom RANDOM = new SecureRandom();

    private static void test(
            NamedParameterSpec parameters,
            int expectedCiphertextBytes) throws GeneralSecurityException {

        // Receiver: generate a key pair for the exact parameter set.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-KEM");
        generator.initialize(parameters, RANDOM);
        KeyPair pair = generator.generateKeyPair();

        // Sender: use the receiver's public key.
        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulator encapsulator =
                kem.newEncapsulator(pair.getPublic());
        KEM.Encapsulated output = encapsulator.encapsulate();

        SecretKey senderSecret = output.key();
        byte[] ciphertext = output.encapsulation(); // Public ciphertext ONLY

        // Receiver: use the private key and ciphertext.
        KEM.Decapsulator decapsulator =
                kem.newDecapsulator(pair.getPrivate());
        SecretKey receiverSecret =
                decapsulator.decapsulate(ciphertext);

        // These checks validate KEM wire format;
        // DO NOT use publicKey.getEncoded().length here.
        if (ciphertext.length != expectedCiphertextBytes
                || encapsulator.encapsulationSize()
                        != expectedCiphertextBytes
                || decapsulator.encapsulationSize()
                        != expectedCiphertextBytes
                || encapsulator.secretSize() != 32
                || decapsulator.secretSize() != 32) {
            throw new AssertionError(
                    "KEM sizes do not match FIPS 203: "
                            + parameters.getName());
        }

        // Demo only: SunJCE software provider allows export.
        // Do not force hardware-backed keys to export in production.
        byte[] senderBytes = senderSecret.getEncoded();
        byte[] receiverBytes = receiverSecret.getEncoded();
        try {
            if (senderBytes == null || receiverBytes == null) {
                throw new IllegalStateException(
                        "Provider does not allow exporting secret for test");
            }
            if (senderBytes.length != 32
                    || receiverBytes.length != 32
                    || !MessageDigest.isEqual(
                            senderBytes, receiverBytes)) {
                throw new AssertionError("Shared secrets do not match");
            }

            System.out.printf(
                    "%-12s | ciphertext=%4d B | secret=%2d B | OK%n",
                    parameters.getName(),
                    ciphertext.length, senderBytes.length);
        } finally {
            if (senderBytes != null) {
                Arrays.fill(senderBytes, (byte) 0);
            }
            if (receiverBytes != null) {
                Arrays.fill(receiverBytes, (byte) 0);
            }
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        System.out.println("JDK: " + Runtime.version());

        test(NamedParameterSpec.ML_KEM_512, 768);
        test(NamedParameterSpec.ML_KEM_768, 1088);
        test(NamedParameterSpec.ML_KEM_1024, 1568);
    }
}
```

### Compiling and running with JDK 24

```bash
java -version
javac -version
javac --release 24 MlKemParameterSetsDemo.java
java MlKemParameterSetsDemo
```

The two version checks should show **Java 24** if you want to reproduce JEP 496 specifically. **Do not add `--enable-preview`** for this example. On JDK 25/26/27 where SunJCE supports ML-KEM, you can compile and run with the corresponding toolchain, e.g., `javac --release 25 ...` and `java ...` on JDK 25.

Expected output:

```text
JDK: 24...
ML-KEM-512   | ciphertext= 768 B | secret=32 B | OK
ML-KEM-768   | ciphertext=1088 B | secret=32 B | OK
ML-KEM-1024  | ciphertext=1568 B | secret=32 B | OK
```

`JDK: 24...` represents the build version, which varies by runtime rather than matching character-for-character. **No secret key bytes or ciphertext bytes are logged**; only length metadata and `OK` status are printed.

**Why use `MessageDigest.isEqual`?** It compares byte arrays while taking execution-time considerations into account for testing secrets in a software provider. Even so, this **does not turn the demo into a secure authentication protocol**, and in production you do not export shared secrets merely to compare them. Two parties on separate machines must **derive and use the shared secret** through the protocol's authenticated key schedule.

### Distinguishing outputs returned by `getEncoded()`

- `KEM.Encapsulated.encapsulation()` is the **KEM ciphertext `c`**, matching the exact FIPS 203 length for each variant.
- `SecretKey.getEncoded()` in this SunJCE demo returns the **raw 32-byte shared secret**. Other providers may **disallow exporting** keying material.
- `PublicKey.getEncoded()` for an ML-KEM key in JCA is typically **X.509 SubjectPublicKeyInfo**, containing ASN.1/algorithm-identifier bytes **in addition to the 800/1,184/1,568 bytes of the raw encapsulation key**.
- `PrivateKey.getEncoded()` is typically **PKCS#8 PrivateKeyInfo**, which adds an outer wrapper and does not necessarily match the raw FIPS 203 `dk` length by default. For private keys in an HSM, `getEncoded()` may return `null`.

**Never write a unit test like `pair.getPublic().getEncoded().length == 1184`**: that confuses *ASN.1 key encoding* with the *raw encapsulation key*. To verify raw FIPS sizes, use an appropriate parser/encoding per the specification, or check `encapsulationSize()`/`ciphertext.length` when testing KEM operations.

## 8. Why is the shared secret 32 bytes despite different security levels?

ML-KEM per **FIPS 203** fixes the shared secret at **256 bits** across all three parameter sets. `ML-KEM-1024` raises the hardness of recovering the secret from public key and ciphertext information compared to `ML-KEM-512`; doing so **does not require** expanding the KEM output to 1024 bits.

```text
               Different Parameter Sets
  ML-KEM-512          ML-KEM-768          ML-KEM-1024
  category 1          category 3          category 5
       │                   │                   │
      Encaps              Encaps              Encaps
       │                   │                   │
       ▼                   ▼                   ▼
      32 B                32 B                32 B
  shared secret       shared secret       shared secret
```

For example, a protocol can feed those 32 bytes as **input keying material** to **HKDF** to derive separate AES and HMAC keys for each direction of communication. Do not reuse the same shared secret across multiple purposes by arbitrarily slicing bytes without a proper key schedule; use **`salt`/`info` and domain separation** as specified by the protocol.

**Version note:** Java 24 includes `javax.crypto.KDF` and HKDF as **preview** (JEP 478), requiring preview flags if used in the same program. From Java 25 (JEP 510), KDF is official and needs no preview flag. To demonstrate **standard ML-KEM without preview dependencies**, the Section 7 example uses only `KEM` and omits `KDF`.

## 9. Handling invalid ciphertexts and implicit rejection

**ML-KEM implements implicit rejection** per FIPS 203. Distinguish **two classes of issues**:

| Input | Behavior to Understand | Security Conclusion |
| --- | --- | --- |
| Valid ciphertext, matching private key | `Decaps` recovers the sender's shared secret except with negligible failure probability | This is the normal KEM path. |
| **Wrong-length** ciphertext or unacceptable format | `KEM.Decapsulator.decapsulate(...)` may throw `DecapsulateException`; Javadoc requires length to match `encapsulationSize()` | Structurally invalid input can be rejected **before** use as keying material. |
| **Correct-length but altered** ciphertext | ML-KEM applies implicit rejection: it typically **returns a shared secret that does not match** the sender's rather than signaling an explicit authentication error | **Never rely on "no exception thrown" to conclude the message is genuine.** |
| Wrong or attacker-substituted public key | Sender encapsulates to a key not owned by the receiver | Requires **key authentication** and protocol-layer key confirmation / authenticated encryption. |

**Implicit rejection is important for defending against decryption-error oracle attacks.** Do not replace it with application logic that attempts to emit a specific "ciphertext was tampered" error before the protocol authenticates the peer. The receiver should validate size, parameter type, and resource limits, then let protocol authentication (e.g., AEAD tag, handshake verification) detect mismatched keys.

### Example checking wrong length (illustrative snippet)

```java
import javax.crypto.DecapsulateException;

byte[] truncated =
        Arrays.copyOf(ciphertext, ciphertext.length - 1);

try {
    decapsulator.decapsulate(truncated);
    throw new AssertionError("Must reject wrong-length ciphertext");
} catch (DecapsulateException expected) {
    System.out.println("Wrong-size ciphertext rejected");
}
```

This is a **method-body snippet** using `ciphertext` and `decapsulator` from the Section 7 example, not a standalone Java file. **Do not use this pattern to "test authentication" of a valid-length ciphertext**; KEM framing and protocol authentication are separate responsibilities.

## 10. Provider selection and compatibility issues

In JDK 24, ML-KEM is implemented in the **`SunJCE`** provider of standard Oracle/OpenJDK distributions; other providers may supply their own implementations.

```java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    boolean hasKpg =
            provider.getService("KeyPairGenerator", "ML-KEM") != null;
    boolean hasKem =
            provider.getService("KEM", "ML-KEM") != null;

    if (hasKpg || hasKem) {
        System.out.printf(
                "%s: KeyPairGenerator=%s, KEM=%s%n",
                provider.getName(), hasKpg, hasKem);
    }
}
```

This is illustrative code **inside a method**. Registering an algorithm in a provider does not guarantee it supports every key type, hardware slot, or parameter set for a given operation; run smoke tests with real key material and the actual provider configuration.

### Automatic selection vs. pinning a provider

- `KeyPairGenerator.getInstance("ML-KEM")` and `KEM.getInstance("ML-KEM")` use **JCA provider selection**, suitable for portable code.
- `KeyPairGenerator.getInstance("ML-KEM", "SunJCE")` or `KEM.getInstance("ML-KEM", "SunJCE")` **pins the provider**: do this only when required for testing, certification, or controlling a specific implementation.
- `KEM` may choose the provider at `newEncapsulator(publicKey)` or `newDecapsulator(privateKey)` when unpinned; a single `KEM` instance can resolve to different providers for the two key types. Inspect `encapsulator.providerName()` and `decapsulator.providerName()` **when diagnostics are genuinely needed**, rather than assuming identical provider ordering across every JDK.
- An algorithm being standardized in **FIPS 203** does not mean any given SunJCE/HSM implementation is **FIPS 140 certified**. Compliance requirements depend on the exact module, version, configuration, and organizational policy.

### Standardized ML-KEM is **not identical** to pre-standard "Kyber"

ML-KEM evolved from **CRYSTALS-Kyber**, but **FIPS 203 made adjustments** to the algorithm, format, and input checks compared to pre-standard Kyber variants. Therefore:

- **Do not** treat a 2022–2023 library's `Kyber768` as binary-equivalent to JDK 24's `ML-KEM-768`.
- **Do not** feed "Kyber round 3" ciphertexts or keys into `KEM.getInstance("ML-KEM")` expecting them to decapsulate; verify the standard format and version.
- When migrating systems with legacy keys, implement an appropriate **protocol/key management migration plan**; do not manually patch byte arrays to force compatibility.

These recommendations are echoed in **RFC 9936 (2026)** and newer PQC migration guidance, so they remain relevant across JDK upgrades.

## 11. Selecting parameter sets for secure deployment

### 11.1. Authenticating and transmitting public keys

A protocol must publish/receive an **encapsulation public key** along with a way to authenticate the key's owner. If transported via `PublicKey.getEncoded()`, it is typically **X.509 SubjectPublicKeyInfo**: the receiver must parse it with an appropriate `KeyFactory`, check the algorithm identifier, verify the certificate/signature, and guard against downgrades.

`ML-KEM` **does not sign data**. Certificates require a **separate signature algorithm** (such as ML-DSA per FIPS 204, or another policy-approved signature scheme). Never attempt to create a self-signed "ML-KEM signature" because the algorithm does not support signing.

### 11.2. Proper key usage after KEM

The **final 2025 edition of NIST SP 800-227** recommends designing KEMs into systems with appropriate security components. For a real protocol:

1. Verify the identity/public key and negotiated parameter set.
2. Encapsulate/decapsulate using the exact matching variant.
3. Derive keys following a **standardized key schedule** with domain separation and context.
4. Encrypt data with **AEAD** or a protocol-specified primitive (e.g., AES-GCM) using proper nonce/IV handling.
5. Authenticate messages, protect against replay and downgrade, and handle errors safely.
6. Manage key lifecycles: generate from sufficient entropy, store securely, revoke, and rotate.

**Do not invent a hybrid KEM.** If you need to combine secrets from X25519 and ML-KEM, use a **standardized hybrid construction** for the target protocol (such as an organization-supported TLS profile), rather than combining with arbitrary `XOR`, `+`, or `Arrays.copyOf(...)`.

### 11.3. Sizing for high-scale systems

For 1,000 concurrent handshakes, **KEM ciphertexts alone** require at least:

| Parameter Set | Ciphertext for 1,000 Sessions (raw) |
| --- | ---: |
| `ML-KEM-512` | **768,000 bytes** |
| `ML-KEM-768` | **1,088,000 bytes** |
| `ML-KEM-1024` | **1,568,000 bytes** |

These multiplications only **illustrate KEM ciphertext transmission cost**, excluding certificates, handshakes, transport headers, fragmentation, buffer allocations, retransmissions, and protocol framing. Benchmark CPU, allocations, memory, and p95/p99 latency on target devices—especially mobile/IoT and bandwidth-constrained environments.

## 12. Testing and error handling

### 12.1. Minimum test matrix

| Test Case | Expectation |
| --- | --- |
| `ML-KEM-512` — KeyGen, Encaps, Decaps | **768-byte** ciphertext, equal shared secrets, **32 bytes**. |
| `ML-KEM-768` — KeyGen, Encaps, Decaps | **1,088-byte** ciphertext, **32-byte** secret. |
| `ML-KEM-1024` — KeyGen, Encaps, Decaps | **1,568-byte** ciphertext, **32-byte** secret. |
| Wrong-length ciphertext | `DecapsulateException` or equivalent provider structural error. |
| Valid-length but modified ciphertext | **Do not rely on an exception for authentication**; the application must detect it at the protocol layer. |
| Running on JDK 23 or earlier with SunJCE ML-KEM | **No** standard JEP 496 ML-KEM available; requires an appropriate JDK/provider. |
| Output of `getPublic().getEncoded()` | Do not compare directly against **800/1,184/1,568** because it may be X.509 SPKI. |
| Non-SunJCE provider | Verify algorithm, parameter set, encoding, and real key handling. |
| Repeating Encaps with the same public key | Must produce **fresh ciphertext/shared secret**; never reuse prior results for independent sessions. |
| Mismatched parameter sets across endpoints | Protocol must reject/fail incompatibility; do not force cross-decapsulation. |

### 12.2. Common errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `NoSuchAlgorithmException: ML-KEM` | JDK too old or provider does not offer ML-KEM | Check `java -version` and registered `KeyPairGenerator/KEM` services. |
| `InvalidAlgorithmParameterException` on `initialize` | Unsupported parameter or wrong spec passed | Use `NamedParameterSpec.ML_KEM_512/768/1024` appropriately. |
| `InvalidKeyException` on `newEncapsulator` or `newDecapsulator` | Key type, provider, encoding, or parameter set mismatch | Inspect key type, parameters, provider, key-loading path, and FIPS 203 alignment. |
| `DecapsulateException` | Wrong ciphertext length or decapsulation error | Verify `encapsulationSize()` and protocol framing; never log secrets or private keys. |
| Both sides obtain different secrets without error | Ciphertext modified/mismatched or protocol error | Check protocol-layer authentication/key schedule; remember **implicit rejection**. |
| Private key `getEncoded()` returns `null` | Non-exportable key (HSM/token) | Use `PrivateKey` directly within a compatible provider; do not attempt to export secrets. |
| `getPublic().getEncoded().length != 1184` for ML-KEM-768 | Inspecting **SPKI ASN.1** encoding rather than raw `ek` | Distinguish raw FIPS bytes from JCA public key structures. |
| Passing pre-standard Kyber keys into ML-KEM | Differs from FIPS 203 algorithm/format | Perform proper migration and standardized key encoding/identification; do not mix. |
| `--enable-preview` added unnecessarily | Confused ML-KEM with Java 24 `KDF` preview | Remove preview flag if using only JDK 24 ML-KEM/KEM. |
| Saying "ML-KEM-1024 generates a 1024-bit secret" | Confused parameter set name with output length | All three generate a **32-byte shared secret**. |

### 12.3. Proper comparative benchmarking

Break measurements down into **KeyGen**, **Encaps**, and **Decaps** instead of lumping everything into a single run. For each set:

- Hold **JDK vendor/build, provider, CPU, OS, RNG, heap/GC, and JIT settings** constant across tests.
- Separate **provider/VM startup time** from steady-state execution after warm-up.
- Use **JMH** or a proper benchmark harness to prevent JIT dead-code elimination, run multiple iterations, and report median/p95 where meaningful.
- Measure **actual protocol wire bytes**, not just raw FIPS ciphertexts.
- Test **interoperability** with FIPS 203 implementations using standard test vectors; never use custom deterministic seeds for production keys.
- Maintain **security hygiene**: never log keying material, preserve RNG entropy, mitigate side channels, and test end-to-end decryption/authentication.

**Never claim "ML-KEM-512 is X times faster" without actual measurements.** Speedups and trade-offs depend on JVM, hardware, backend, and provider, and security requirements set boundaries that performance optimizations must not violate.

## 13. Exercises and checklist

**Exercise 1 – Reading the FIPS table:** Fill in the public key and ciphertext sizes for `ML-KEM-768`. Answer: **1,184 / 1,088 bytes**, while the secret remains **32 bytes**.

**Exercise 2 – Choosing a parameter set:** A protocol mandates category 5, but the development team wants to use `ML-KEM-512` to save bandwidth. Is that valid? **No**, unless the protocol/policy is revised after an approved security review.

**Exercise 3 – Modifying code:** Change `NamedParameterSpec.ML_KEM_768` to `ML_KEM_1024` and confirm `encapsulation().length` changes from **1088** to **1568**, while `secretSize()` remains **32**.

**Exercise 4 – Encoding:** Why does `getPublic().getEncoded()` not equal the raw public encapsulation key length? Because it is typically **SPKI containing ASN.1 metadata and an algorithm identifier**.

**Exercise 5 – Implicit rejection:** A ciphertext has the right length and `decapsulate` does not throw an exception. Can you conclude the sender is authenticated? **No**; protocol authentication / key confirmation is required.

**Exercise 6 – Versions:** Does Java 24 require `--enable-preview` for ML-KEM? **No**; however, it does if the same program uses Java 24's preview `javax.crypto.KDF`.

**Exercise 7 – Different algorithms:** Can ML-DSA be used instead of ML-KEM to establish a shared secret? **No**. ML-DSA is a digital signature mechanism; ML-KEM is an encapsulation mechanism.

### Pre-deployment checklist

- [ ] Select the right **ML-KEM-512/768/1024** parameter set per security requirements and compatibility profile.
- [ ] Understand **NIST categories 1/3/5** without deriving them from shared secret length.
- [ ] Know raw FIPS 203 sizes; **do not confuse them with ASN.1 `getEncoded()`**.
- [ ] Explicitly specify `NamedParameterSpec.ML_KEM_*` on `KeyPairGenerator`.
- [ ] Run `KEM.newEncapsulator`/`newDecapsulator` smoke tests against the target provider.
- [ ] Use a secure RNG and key generation performed by an evaluated implementation.
- [ ] **Authenticate public keys** and defend against man-in-the-middle and downgrade attacks.
- [ ] Derive session keys and apply AEAD per a **standard protocol**, without ad-hoc crypto composition.
- [ ] Never log private key components, shared secrets, or KDF input keying material.
- [ ] Test length errors and understand ML-KEM **implicit rejection**.
- [ ] Keep FIPS 203 ML-KEM tests separate from pre-standard Kyber variants.
- [ ] Measure latency, CPU, handshake sizes, and real compatibility on a supported JDK.

## Official and active references

1. [NIST — FIPS 203, Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final): official ML-KEM standard; Tables 2/3 define parameters and key/ciphertext sizes.
2. [OpenJDK — JEP 496: Quantum-Resistant Module-Lattice-Based Key Encapsulation Mechanism](https://openjdk.org/jeps/496): adds ML-KEM `KeyPairGenerator`, `KeyFactory`, and `KEM` in Java 24.
3. [Oracle/Java team — JDK 24 Security Enhancements](https://seanjmullan.org/blog/2025/04/07/jdk24): ML-KEM-768 example and APIs added in SunJCE.
4. [Oracle Java SE 24 — `NamedParameterSpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html): constants `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`.
5. [Oracle Java SE 24 — `javax.crypto.KEM`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html), [`KEM.Encapsulator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Encapsulator.html), and [`KEM.Decapsulator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Decapsulator.html): key encapsulation API, provider selection, secret/ciphertext sizes, and exceptions.
6. [Oracle Java SE 24 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): `ML-KEM`/`ML-KEM-512/768/1024` names for KPG/KEM.
7. [Oracle Java SE 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): SunJCE implementation, default parameter set, and ML-KEM services.
8. [NIST — SP 800-227, Recommendations for Key-Encapsulation Mechanisms (Final 2025)](https://csrc.nist.gov/pubs/sp/800/227/final): guidance on KEM design/deployment, authentication, and key management.
9. [IETF — RFC 9936 (2026): Use of ML-KEM in CMS](https://www.rfc-editor.org/rfc/rfc9936.html): security categories, raw key/ciphertext sizes, and compatibility warnings regarding pre-standard Kyber.
