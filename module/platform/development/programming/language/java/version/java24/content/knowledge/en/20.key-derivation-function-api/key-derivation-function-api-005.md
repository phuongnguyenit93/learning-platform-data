# Deriving a `SecretKey` or Keying Data of the Appropriate Length

## 1. The Problem: From an Initial Secret to Purpose-Specific, Properly Sized Keys

A cryptographic protocol typically starts with **input keying material (IKM)**, such as a shared secret obtained from a key agreement or key encapsulation step, and needs to produce **symmetric keys tailored to specific purposes**. For instance, from the same session secret, an application may need an **AES-256** key for encryption and an independent **HMAC-SHA-256** key for message authentication. Slicing, concatenating, or hashing secret bytes directly without a specification often leads to cross-purpose key reuse or invalid key lengths.

The **Key Derivation Function API** in `javax.crypto.KDF` provides a common interface for asking a cryptographic provider to **derive a key tagged with an algorithm name (`SecretKey`)** or **keying data as a `byte[]`**. The JDK integrates **HKDF** per [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869), using algorithm names such as `HKDF-SHA256`. HKDF combines **IKM**, **salt**, **info**, and **output length in bytes**.

This lesson is in the **Key Derivation Function API** chapter of module **JAVA_VERSION_JAVA24**, titled **"Deriving a `SecretKey` or Keying Data of the Appropriate Length"**. It focuses on choosing `deriveKey` vs. `deriveData`, converting between bits and bytes, HKDF limits, usage risks, and adoption across modern JDKs.

> **Current Version Milestone (Nov 29, 2026):** **JEP 478 — Key Derivation Function API (Preview)** introduced `KDF` and `HKDFParameterSpec` into **Java 24 as preview**: compiling and running required `--enable-preview`. **JEP 510** brought the **finalized API into Java 25**, keeping the Java 24 preview API design unchanged. The API remains available on **JDK 26–27** and **requires no preview flag** on those releases. Use the preview flag only when building/running **Java 24-specific examples**; keeping new projects on the older preview release is not recommended.

| Java | `javax.crypto.KDF` Status | Compile/Run Configuration |
| --- | --- | --- |
| **Java 24** | **JEP 478 — Preview** | `javac --enable-preview --release 24`; `java --enable-preview` |
| **Java 25** | **JEP 510 — Standard API** | Normal `javac` and `java` |
| **Java 26, Java 27** | **Standard API remains supported** | No `--enable-preview` needed for KDF |

**After this lesson**, you will be able to explain how HKDF works, choose suitable lengths for AES/HMAC, write Java 24 code runnable with `--enable-preview`, distinguish `SecretKey` from raw bytes, verify results with RFC 5869 test vectors, and evaluate security when migrating to JDK 25+.

Primary sources: [JEP 478](https://openjdk.org/jeps/478), [JEP 510](https://openjdk.org/jeps/510), [Java 24 `KDF` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html), [Java 24 `HKDFParameterSpec` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html), [JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/).

## 2. How HKDF Works: Extract and Expand

HKDF is the **HMAC-based Extract-and-Expand Key Derivation Function** standardized in RFC 5869. It has two phases with distinct meanings:

1. **Extract:** takes IKM and salt; computes a **pseudorandom key (PRK)** whose length matches the hash/HMAC output. With `HKDF-SHA256`, PRK is **32 bytes**.
2. **Expand:** takes PRK, context-binding `info`, and requested length `L` bytes; produces **output keying material (OKM)** of exact length `L`, provided `L` is within HKDF's bounds.

```mermaid
flowchart TD
    A[IKM: initial secret] --> E[HKDF-Extract]
    B[Salt: random or protocol-defined] --> E
    E --> P[PRK: pseudorandom key]
    P --> X[HKDF-Expand]
    C[Info: protocol / version / purpose] --> X
    D[Length L: number of BYTES to generate] --> X
    X --> O[OKM: L bytes of keying material]
    O --> K[deriveKey: algorithm-tagged SecretKey]
    O --> R[deriveData: raw byte array]
```

### 2.1. Three Easily Misunderstood Parameters

| Component | Security Role | Practical Rule |
| --- | --- | --- |
| **IKM** | Secret containing entropy, e.g., a key-agreement secret or trusted root secret | Must come from a well-designed source/protocol; never pass a weak password string and expect HKDF to strengthen it |
| **Salt** | Makes the Extract phase more independent of context, improving input distribution robustness | Normally **does not need to be secret**; when the protocol allows, generate randomly with `SecureRandom`. Both sides must use the **same salt** to derive the same key |
| **Info** | **Domain separation**: binds the key to a protocol, version, direction, and purpose | Use explicit, stable labels distinct for each purpose; encode as UTF-8 or the protocol's defined encoding |

**HKDF does not create new entropy.** If the IKM has low entropy, a 32-byte output **does not become** a strong 256-bit secret. Length `L` is the **output size**, not a direct measure of the root secret's strength.

**Domain separation example:** With the same IKM and salt, these two `info` strings must differ:

```text
myapp:v1:client-to-server:aes-256-gcm
myapp:v1:server-to-client:aes-256-gcm
```

Another application might add `encryption` / `authentication` labels or key usage IDs. Do not join multiple fields with a delimiter that could appear inside user data without escaping or length-prefixing: for example, `"a:b" + ":" + "c"` collides with `"a" + ":" + "b:c"`. Protocols must define an unambiguous encoding.

## 3. Two Output Methods: `deriveKey` and `deriveData`

In JDK 24 (and later JDKs), the primary entry point is:

```java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;
import java.security.spec.AlgorithmParameterSpec;

KDF kdf = KDF.getInstance("HKDF-SHA256");

AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

SecretKey aesKey = kdf.deriveKey("AES", spec);
// Or: byte[] raw = kdf.deriveData(spec);
```

Here `ikm`, `salt`, and `info` are `byte[]` arrays supplied by the caller. The number `32` **is in bytes**, yielding **256 bits** of keying material.

| API | Returns | When to Use | What to Verify |
| --- | --- | --- | --- |
| `kdf.deriveKey("AES", spec)` | `SecretKey` with algorithm name `AES` | Direct use with `Cipher`, no need to export raw bytes | `spec` must request a **valid AES byte count**; the name `AES` does not adjust `L` |
| `kdf.deriveKey("HmacSHA256", spec)` | `SecretKey` for HMAC | Use with `Mac`, avoiding raw byte arrays when unnecessary | Key length must follow protocol and security policy |
| `kdf.deriveData(spec)` | `byte[]` | Protocol explicitly requires octets or further byte-level manipulation | Caller manages byte count, storage, lifecycle, and wiping sensitive data |

**There is no "`deriveKey` automatically picks 256 bits from `"AES"`" API.** With HKDF, output length resides in `thenExpand(info, length)` or `expandOnly(prk, info, length)`. `deriveKey` determines the **returned object type and target key algorithm name**, rather than choosing an appropriate key size for your application.

### 3.1. When Should You Avoid `getEncoded()`?

A `SecretKey` may come from a provider or hardware device that **forbids exporting secret material**. In that case, `key.getEncoded()` can return `null`. Therefore, **never call `getEncoded()` merely to prove `deriveKey` succeeded**, and avoid converting keys into `byte[]` when `Cipher` or `Mac` accepts `SecretKey` directly. With `deriveData`, the output is intentionally a byte array, and you are responsible for protecting it.

### 3.2. Choosing the Output Form

```text
Have valid IKM + salt + info + length L (bytes)?
    │
    ├── Using directly with Cipher/Mac/JCA
    │     └── KDF.deriveKey("AES" / "HmacSHA256", spec)
    │             └── keep as SecretKey
    │
    └── Protocol requires a key byte sequence
          └── KDF.deriveData(spec)
                └── manage byte[], distribute/store/wipe securely
```

## 4. Choosing the Right Length: Bits, Bytes, and HKDF Limits

### 4.1. Bits and Bytes Must Be Converted Accurately

```text
lengthBytes = keyLengthBits / 8

AES-128: 128 bits / 8 = 16 bytes
AES-192: 192 bits / 8 = 24 bytes
AES-256: 256 bits / 8 = 32 bytes
```

| Target Purpose | Common Length | Illustrative `L` Parameter | Notes |
| --- | --- | --- | --- |
| **AES-128** | 128 bits | **16** bytes | AES accepts 16/24/32 bytes; 16 does not mean HKDF-SHA128 |
| **AES-192** | 192 bits | **24** bytes | Choose per cipher/provider capability and protocol |
| **AES-256** | 256 bits | **32** bytes | `deriveKey("AES", ...)` + `thenExpand(info, 32)` |
| **ChaCha20** | 256 bits | **32** bytes | If JCA/provider and protocol require ChaCha20, use the matching algorithm name |
| **HMAC-SHA-256 key** | Often 256 bits | **32** bytes in examples | HMAC supports various key lengths; 32 bytes is a common practical choice, not a mandatory rule for every HMAC |
| **Raw protocol keying data** | Defined by protocol spec | e.g., **42** or **48** bytes | Use only when endpoints agree on semantics and how the material is split |

**Do not confuse with other sizes:** AES-GCM typically uses a **12-byte (96-bit) nonce** and a **16-byte (128-bit) authentication tag**; those values are **not** the AES key length. For instance, AES-256-GCM still requires a **32-byte key**, despite a 12-byte nonce and 16-byte tag. GCM nonces must be **non-repeating under the same key**; manage them separately per protocol rather than slicing part of an HKDF key as a fixed nonce.

### 4.2. RFC 5869 Bounds

HKDF-Expand requires:

\[
1 \leq L \leq 255 \times \mathrm{HashLen}
\]

For the SunJCE algorithms on current JDKs:

| HKDF | HashLen | Maximum L per RFC 5869 |
| --- | ---: | ---: |
| `HKDF-SHA256` | 32 bytes | **8,160 bytes** |
| `HKDF-SHA384` | 48 bytes | **12,240 bytes** |
| `HKDF-SHA512` | 64 bytes | **16,320 bytes** |

`HKDFParameterSpec.Builder.thenExpand(info, length)` requires `length > 0`. Non-positive values are rejected immediately in the builder (e.g., `IllegalArgumentException`); values exceeding `255 × HashLen` or invalid parameters are rejected by the provider at derivation time (typically `InvalidAlgorithmParameterException`).

**Do not pick a hash algorithm just to "squeeze out a huge key."** HKDF is meant to produce a bounded set of structured keys/contexts; if you need a large random stream or specialized key schedule, use a properly standardized design/protocol. A longer output never increases the entropy of the IKM.

### 4.3. `extractOnly` Does Not Take `L`

`HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).extractOnly()` creates a **spec for the Extract step**, so the PRK length is **determined by the hash**, not by a caller-supplied `L`. For example, `HKDF-SHA256` yields a 32-byte PRK, and `HKDF-SHA512` yields a 64-byte PRK. To choose the final output length, use **Extract-then-Expand** or `expandOnly` with an appropriate PRK.

## 5. Java 24 Example — Deriving an AES-256 `SecretKey` and Using It with AES-GCM

The following example generates IKM and salt with `SecureRandom`, derives an AES-256 key under an `info` label, and **passes the `SecretKey` directly to `Cipher`**. It neither prints the key nor calls `getEncoded()`. The AES-GCM section performs a **single encryption** to demonstrate that key length, nonce, and tag are **distinct** parameters.

Create `DerivedAesKey24.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.HKDFParameterSpec;

public class DerivedAesKey24 {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        byte[] ikm = new byte[32];   // Random secret for demo; not a password
        byte[] salt = new byte[32];  // Salt stored/transmitted per protocol
        byte[] nonce = new byte[12]; // Separate nonce for AES-GCM
        random.nextBytes(ikm);
        random.nextBytes(salt);
        random.nextBytes(nonce);

        try {
            byte[] info = "demo:v1:encryption:aes-256-gcm"
                    .getBytes(StandardCharsets.UTF_8);

            KDF hkdf = KDF.getInstance("HKDF-SHA256");
            SecretKey aesKey = hkdf.deriveKey(
                    "AES",
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(info, 32));  // 32 BYTES = 256 bits

            byte[] message = "Illustrative message"
                    .getBytes(StandardCharsets.UTF_8);

            Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
            encrypt.init(Cipher.ENCRYPT_MODE, aesKey,
                    new GCMParameterSpec(128, nonce)); // 128-BIT tag
            byte[] ciphertextAndTag = encrypt.doFinal(message);

            Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
            decrypt.init(Cipher.DECRYPT_MODE, aesKey,
                    new GCMParameterSpec(128, nonce));
            byte[] recovered = decrypt.doFinal(ciphertextAndTag);

            System.out.println("Key algorithm: " + aesKey.getAlgorithm());
            System.out.println("HKDF output requested: 32 bytes");
            System.out.println("Round trip: "
                    + Arrays.equals(message, recovered));
        } finally {
            Arrays.fill(ikm, (byte) 0);
            Arrays.fill(salt, (byte) 0);
            Arrays.fill(nonce, (byte) 0);
        }
    }
}
```

On **JDK 24**, use the preview flags:

```bash
java --version
javac --version
javac --enable-preview --release 24 DerivedAesKey24.java
java --enable-preview DerivedAesKey24
```

Expected output:

```text
Key algorithm: AES
HKDF output requested: 32 bytes
Round trip: true
```

**Security explanation:**

- `SecureRandom` generates IKM and salt for the demo. In a real application, IKM typically comes from a **secret established by a key-establishment protocol**, not necessarily a fresh standalone random array on every run.
- Salt **need not be secret**, yet two sides wishing to derive the same key must share the **same IKM, salt, info, HKDF algorithm, and L**—not just the same password or request ID.
- In `new GCMParameterSpec(128, nonce)`, **128 is the tag length in bits**. `nonce.length == 12`, while **a 32-byte AES key is requested via HKDF**.
- If encrypting multiple messages with the same `aesKey`, the system must maintain a **unique nonce per encryption**, including across restarts/retries. This example is not a complete nonce-management protocol.
- `Arrays.fill` shortens the time raw arrays hold clear values in memory, yet **does not guarantee wiping all copies on the heap, inside providers, or outside the JVM**. For production data, consider KMS/HSM key management and restrict logging/dumps.

On **JDK 25, 26, or 27**, the API is finalized: the exact same source compiles and runs with `javac DerivedAesKey24.java` and `java DerivedAesKey24` **without preview flags**. The `24` suffix only identifies the module example, not that the design is deprecated.

## 6. Java 24 Example — Deriving Raw `byte[]` with `deriveData`

In some protocols, the transport layer or a cryptographic library expects **octets** rather than a `SecretKey`. In that case `deriveData` is the right API; you must manage the length and memory holding secrets yourself.

Create `DerivedBytes24.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

public class DerivedBytes24 {
    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        SecureRandom random = new SecureRandom();
        random.nextBytes(ikm);
        random.nextBytes(salt);

        byte[] output = null;
        try {
            // Separate purpose, distinct from the AES label in the prior example.
            byte[] info = "demo:v1:protocol-export:context-1"
                    .getBytes(StandardCharsets.UTF_8);
            int outputLengthBytes = 48; // sample protocol requires 48 octets

            KDF hkdf = KDF.getInstance("HKDF-SHA256");
            output = hkdf.deriveData(
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(info, outputLengthBytes));

            if (output.length != outputLengthBytes) {
                throw new IllegalStateException("Unexpected HKDF length");
            }
            System.out.println("Derived raw bytes: " + output.length);
            // Pass directly to the trusted protocol component;
            // do not log or convert to String or Base64 for debugging.
        } finally {
            if (output != null) {
                Arrays.fill(output, (byte) 0);
            }
            Arrays.fill(ikm, (byte) 0);
            Arrays.fill(salt, (byte) 0);
        }
    }
}
```

Run on **Java 24**:

```bash
javac --enable-preview --release 24 DerivedBytes24.java
java --enable-preview DerivedBytes24
```

Result:

```text
Derived raw bytes: 48
```

A case where `deriveData` **is appropriate**: the protocol defines an export field of exactly 48 octets. **Do not arbitrarily slice 48 bytes into multiple keys** unless the protocol defines that split: use distinct `info` labels and **derive independently** when multiple keys are needed, or follow a standard protocol's key schedule.

### 6.1. Deriving a Separate MAC Key Instead of Reusing the AES Key

If HMAC-SHA256 is needed alongside AES, derive **two separate keys** with distinct domain labels:

```java
// Snippet placed in a method with valid ikm and salt, throws Exception.
KDF hkdf = KDF.getInstance("HKDF-SHA256");

SecretKey aes = hkdf.deriveKey("AES",
        HKDFParameterSpec.ofExtract().addIKM(ikm).addSalt(salt)
                .thenExpand("app:v1:enc".getBytes(StandardCharsets.UTF_8), 32));

SecretKey mac = hkdf.deriveKey("HmacSHA256",
        HKDFParameterSpec.ofExtract().addIKM(ikm).addSalt(salt)
                .thenExpand("app:v1:mac".getBytes(StandardCharsets.UTF_8), 32));
```

This is an **illustrative snippet inserted into code that already has imports**, not a standalone file. Import `KDF`, `SecretKey`, `HKDFParameterSpec`, and `StandardCharsets`. In practice, **AES-GCM already provides authenticated encryption**, so a **separate HMAC over the same ciphertext is usually unnecessary**; this snippet illustrates **key separation** for a protocol using both mechanisms, not a recommendation to roll your own encrypt-then-MAC scheme.

## 7. `extractOnly` and `expandOnly`: When to Use Them Instead of `thenExpand`?

`HKDFParameterSpec` supports **all three forms** of RFC 5869:

| Spec | Role | Output |
| --- | --- | --- |
| `ofExtract().addIKM(...).addSalt(...).extractOnly()` | Performs **HKDF-Extract** only | PRK of length **HashLen**, no arbitrary `L` |
| `expandOnly(prk, info, L)` | Performs **HKDF-Expand** only given a valid PRK | `L` bytes, capped at `255 × HashLen` |
| `ofExtract().addIKM(...).addSalt(...).thenExpand(info, L)` | Performs **Extract + Expand** back-to-back | `L` bytes — recommended for most final key-derivation examples |

The two-step form is only for cases where a protocol explicitly defines storing or passing PRK:

```java
// Illustrative code inside a method with ikm, salt, info, throws Exception.
byte[] prkBytes = KDF.getInstance("HKDF-SHA256").deriveData(
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm).addSalt(salt).extractOnly());
try {
    // Do not keep PRK copies outside the required scope.
    javax.crypto.SecretKey prk =
            new javax.crypto.spec.SecretKeySpec(prkBytes, "HKDF");
    byte[] okm = KDF.getInstance("HKDF-SHA256").deriveData(
            HKDFParameterSpec.expandOnly(prk, info, 32));
    try {
        // Use okm per protocol ...
    } finally {
        Arrays.fill(okm, (byte) 0);
    }
} finally {
    Arrays.fill(prkBytes, (byte) 0);
}
```

This code requires `import java.util.Arrays;` and the corresponding `KDF`/`HKDFParameterSpec` imports. It shows the **API shape**, not advice to save PRKs on disk. **Unless a protocol strictly requires separating the two phases, prefer `thenExpand(...)`**: less code and fewer chances to duplicate PRK/secret material.

Javadoc allows `addIKM(SecretKey)` / `addSalt(SecretKey)` and multiple calls to supply multi-part keying material; this is particularly useful when a provider handles **non-exportable keys** on a cryptographic device. This does not guarantee every provider supports every `SecretKey` type: handle `NoSuchAlgorithmException` and `InvalidAlgorithmParameterException` properly.

## 8. Verifying with RFC 5869 Test Vectors: Avoiding "Runs Cleanly Yet Derives Wrong Keys"

In cryptography, checking **length** is not enough; you must compare **output bytes** against a **standard test vector**. RFC 5869 Appendix A.1 provides an HKDF-SHA256 vector with `L=42`, a 22-byte IKM filled with `0x0b`, salt `000102...0c`, and info `f0f1...f9`.

Create `HkdfRfcVector24.java`:

```java
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

public class HkdfRfcVector24 {
    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[22];
        Arrays.fill(ikm, (byte) 0x0b);
        byte[] salt = HexFormat.of().parseHex(
                "000102030405060708090a0b0c");
        byte[] info = HexFormat.of().parseHex(
                "f0f1f2f3f4f5f6f7f8f9");

        byte[] expected = HexFormat.of().parseHex(
                "3cb25f25faacd57a90434f64d0362f2a" +
                "2d2d0a90cf1a5a4c5db02d56ecc4c5bf" +
                "34007208d5b887185865");

        byte[] actual = KDF.getInstance("HKDF-SHA256").deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 42));

        if (actual.length != 42
                || !MessageDigest.isEqual(actual, expected)) {
            throw new AssertionError("RFC 5869 vector mismatch");
        }
        System.out.println("RFC 5869 A.1 OK: " + actual.length + " bytes");
        // This vector is public and used strictly for testing, not a secret.
    }
}
```

Run on **Java 24**:

```bash
javac --enable-preview --release 24 HkdfRfcVector24.java
java --enable-preview HkdfRfcVector24
```

Output when the provider conforms to RFC 5869:

```text
RFC 5869 A.1 OK: 42 bytes
```

**Only with public test vectors** is inspecting hex output during debugging acceptable. Never carry the habit of printing raw bytes into code handling real IKMs and secret keys. Across different providers or hardware, run standard test vectors and protocol integration tests rather than merely checking `getAlgorithm()` or array length.

## 9. Providers, Concurrency, and Key Lifecycle

### 9.1. Provider Selection Can Be Delayed

`KDF.getInstance("HKDF-SHA256")` uses the **JCA provider** mechanism. When no provider is specified, per the Java 24 Javadoc, concrete provider selection may be **delayed until `deriveKey` or `deriveData`** to find a provider compatible with the algorithm, parameters, and keying material (especially non-exportable hardware keys).

Do not call `getProviderName()`/`getParameters()` before deriving just to log the provider name if doing so **forces early provider selection** and prevents supporting the actual IKM. When HSM/FIPS providers are mandatory, configure and test algorithms/providers explicitly rather than assuming every `HKDF-SHA256` implementation supports every key type.

### 9.2. Do Not Arbitrarily Share One `KDF` Across Multiple Threads

The `KDF` Javadoc notes that its methods **are not guaranteed thread-safe by default**. In a web server using platform or virtual threads, each task can instantiate its own `KDF`, or apply synchronization per the provider's contract. **Never share a single unsynchronized instance** as a micro-optimization without verified thread safety; `HKDFParameterSpec.Builder` is also not thread-safe.

### 9.3. Protecting Secret Material

- **Never log** IKM, PRK, OKM, `SecretKey.getEncoded()`, or raw secrets as hex/Base64, or embed them in URLs or exception messages.
- **Keep lifetimes short** for arrays holding IKM/OKM; use `Arrays.fill` in `finally` where appropriate, while understanding the Java heap/GC/providers may retain other copies.
- **Avoid storing secret keys in `String`** because strings are immutable and cannot be deterministically wiped; use key APIs/cryptographic containers suited to your system architecture.
- **Separate keys by purpose** via `info`; never reuse one AES key across protocol directions or unrelated purposes merely because all of them are 32 bytes.
- **Manage salt/parameters** in the key schedule: reconstructing the exact key requires the exact IKM, salt, info, hash, and length; salt is not a password and offers no protection if the source secret is leaked.
- **Test key rotation and versioning**: include version/protocol labels in `info` or protocol messages instead of silently changing them between services and causing endpoints to derive mismatched keys.

### 9.4. Why Is HKDF Not Password Hashing?

HKDF is designed for **keying material with sufficient entropy**. A **human-chosen password** typically lacks sufficient entropy, and HKDF is not designed with high CPU/RAM costs to slow brute-force attacks. Never replace Argon2id/scrypt/PBKDF2 (with parameters matched to your threat model) with:

```java
// CODE INTENTIONALLY FLAWED IN SECURITY DESIGN:
// byte[] ikm = password.getBytes(StandardCharsets.UTF_8);
// KDF.getInstance("HKDF-SHA256").deriveKey("AES", ...);
```

The `KDF` API is extensible to other algorithms via providers, but **do not assume OpenJDK 24–27 ships Argon2id by default via `KDF.getInstance("Argon2id")`**. For password-derived encryption keys, use a **dedicated password KDF** and manage salt/work factor per current cryptographic guidance; when required by the system, use `SecretKeyFactory` or an appropriate provider.

**HKDF also does not make a system quantum-resistant on its own.** Java 24 includes post-quantum algorithms such as ML-KEM/ML-DSA and other security capabilities; HKDF can participate in the **key schedule after KEM/key agreement** when specified by a protocol, but post-quantum security derives from the **full protocol and shared-secret source**, not from calling `KDF` in isolation.

## 10. Error Table and Diagnostic Guide

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `cannot find symbol: KDF` or preview warning on JDK 24 | `--enable-preview` not enabled, or JDK older than 24 | Check `java/javac --version`; compile with `--enable-preview --release 24`, run with `--enable-preview` |
| Compiling Java 25+ while still passing preview flags for KDF | Unnecessarily reusing historical commands | Drop preview flags if only using the finalized KDF API |
| `NoSuchAlgorithmException` on `KDF.getInstance(...)` | Wrong algorithm name, unsupported security provider, or mismatched runtime/JDK | Use `HKDF-SHA256`/384/512 per provider; check provider list and security policy |
| `IllegalArgumentException` at `thenExpand(..., 0)` | Output length must be **greater than 0** | Pick an appropriate `L` in **bytes** |
| `InvalidAlgorithmParameterException` in `deriveData/deriveKey` | Invalid HKDF parameters, output exceeding `255 × HashLen`, or provider rejects key material | Inspect IKM, PRK, salt, info, L, HMAC algorithm, and provider |
| AES key rejected at `Cipher.init` | `L` is not 16/24/32 bytes, wrong algorithm/provider/policy | Derive 16/24/32 bytes matching the AES variant |
| `SecretKey.getEncoded() == null` | Key is non-exportable or provider provides no raw encoding | Keep `SecretKey` and pass it directly to `Cipher`/`Mac` |
| Two services derive different keys | Mismatched IKM, salt, info, L, algorithm, encoding, or field order | Standardize key schedule/protocol version; use RFC vectors and integration tests |
| Same IKM produces identical keys for two purposes | Reused `salt/info/L` | Design clear domain separation per usage and direction |
| AES-GCM authentication error `AEADBadTagException` | Key, nonce, ciphertext/AAD/tag mismatch, or tampered data | Check message framing, nonce uniqueness, AAD, and key parameters; never ignore tag failures |
| KDF code works on one thread but fails intermittently under load | Sharing non-thread-safe `KDF`/Builder or provider quirk | Create per-task instances or synchronize properly; test under the actual provider |
| Encryption uses a key derived from a weak password | HKDF is not a password-hardening KDF | Choose a dedicated password KDF with proper brute-force resistance parameters |

## 11. Implementation and Testing Checklist on Modern JDKs

1. **Verify target JDK:** Java 24 preview (JEP 478); Java 25+ standard (JEP 510). Do not keep preview instructions when running on finalized releases.
2. **Validate IKM source:** from `SecureRandom`/key agreement/KEM or a valid root secret; never believe a 32-byte output creates 256 bits of entropy from a weak password.
3. **Pick `HKDF-SHA256`/`SHA384`/`SHA512`** per protocol/provider; calculate `HashLen` and `L_max = 255 × HashLen`.
4. **Specify `L` in bytes:** AES-128/192/256 correspond to 16/24/32; never pass `256` into `thenExpand` for AES-256.
5. **Choose output API:** `deriveKey("AES", spec)` when using JCA; `deriveData(spec)` only when the protocol requires raw bytes.
6. **Separate purposes:** distinct `info` per key usage, protocol version, and both directions; unambiguous encoding.
7. **Handle salt properly:** record/transmit per protocol, generate randomly where appropriate; do not treat salt as a secret requirement.
8. **Control key lifecycle:** never log keys/PRK/OKM; use `try/finally` to clear raw arrays where feasible while understanding Java heap limitations.
9. **Verify test vectors:** run RFC 5869 A.1, unit tests for L=16/24/32, 0/out-of-bounds values, and negative tests for unsupported providers.
10. **Test with real algorithms:** use `SecretKey` in `Cipher`/`Mac`, verify key length per use case, and ensure protocol-compliant nonce/tag/AAD; do not only assert `getAlgorithm()`.
11. **Support multiple runtimes:** test provider selection, hardware key support, security/FIPS policies, and do not assume every `SecretKey` exposes `getEncoded()`.
12. **Controlled re-derivation:** identical IKM/salt/info/L/algorithm must reproduce outputs; when upgrading JDK/providers, re-verify test vectors and integration results.

## 12. Official Documentation and Current Resources

1. [OpenJDK — JEP 478: Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): decision introducing the KDF API in **Java 24 as preview**.
2. [Oracle JDK 24 — Javadoc `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html): signatures of `getInstance`, `deriveKey`, `deriveData`; provider selection and thread safety.
3. [Oracle JDK 24 — Javadoc `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html), [`Builder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): `ofExtract`, `addIKM`, `addSalt`, `extractOnly`, `thenExpand`, `expandOnly`, and `L` limits.
4. [Oracle JDK 24 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-cryptography-architecture-jca-reference-guide.html): examples creating an AES key and distinguishing `deriveData` / `deriveKey`.
5. [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): Extract/Expand semantics, `255 × HashLen` limit, salt/info, and Appendix A test vectors.
6. [OpenJDK — JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510) and [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/): **Java 25 standard API milestone, unchanged from the Java 24 preview**.
7. [Oracle JDK 25 — Javadoc `KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html), [Oracle JDK 27 — Javadoc `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): confirms the API and bounds still apply today.
8. [Oracle Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html): names `HKDF-SHA256`/`HKDF-SHA384`/`HKDF-SHA512`, `AES`, `HmacSHA256`, and other JCA algorithms.
9. [Oracle Java Security Developer's Guide — SunJCE Provider](https://docs.oracle.com/en/java/javase/26/security/security-developer-guide.html): HKDF algorithms provided by SunJCE; verifying provider support per release.
