# JEP 478: Key Derivation Function API in Preview

> **Current Status — Nov 29, 2026.** [JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478) was introduced in **Java 24** as a **preview** feature. However, in **Java 25 LTS**, the API was **finalized by [JEP 510](https://openjdk.org/jeps/510)** and remains present in **JDK 26/27**. Because this module only teaches knowledge that **still applies today**, the examples below use the **standard API on JDK 25+**, without adding `--enable-preview`. The lesson title refers to its status *when JEP 478 appeared*, **not** that the KDF API is still in preview in newer JDKs.

## 1. Why Does Java Need a Key Derivation Function API?

An application may receive **input keying material (IKM)** from a protected source, such as a shared secret from a key agreement algorithm, a key encapsulation mechanism (KEM), or a master secret with sufficient entropy. From the IKM, the application needs to **derive subkeys** for multiple purposes:

- An **AES-GCM** key to encrypt data.
- An **HMAC-SHA256** key to authenticate messages under a custom protocol.
- Different keys for the **client → server** and **server → client** directions.
- A distinct key per session or per context, avoiding direct reuse of the root IKM across multiple places.

If you manually combine `MessageDigest`, `Mac`, byte sequences, and multiple hash passes without following a standardized KDF, the system easily runs into bugs involving **domain separation, output length, salt/info parameters**, or confusion between key derivation steps.

The **KDF API** provides an *engine class* following the Java Cryptography Architecture (JCA) model: the application selects a **KDF algorithm**, passes the appropriate **derivation parameters**, and receives a **`SecretKey`** or derived byte array. Algorithm implementations are handled through **security providers**, similar to `Cipher`, `Mac`, and `KeyAgreement`.

### Where Does KDF Fit in the Cryptographic Flow?

```text
High-entropy IKM source
 (KEM / ECDH / securely generated master secret)
              │
              ▼
      HKDF-Extract(IKM, salt)
              │
              ▼
           PRK
     (pseudorandom key)
              │
      ┌───────┴─────────┐
      ▼                 ▼
HKDF-Expand(PRK,    HKDF-Expand(PRK,
 "app:aes:v1",32)    "app:mac:v1",32)
      │                 │
      ▼                 ▼
   AES key           HMAC key
 (SecretKey)       (SecretKey)
```

**A KDF does not create entropy out of thin air.** If the IKM is predictable, such as the password `"123456"`, deriving with HKDF does not turn the input into a strong secret. **HKDF is not password hashing/password-stretching**: user passwords require a dedicated KDF that slows down offline attacks, such as **Argon2id** when a trusted, policy-compliant implementation is available, or a properly configured PBKDF2 solution aligned with compatibility/security policy requirements.

### After This Lesson, You Will Be Able To

1. Distinguish **Java 24 preview JEP 478** from **Java 25+ final JEP 510**.
2. Understand the roles of `javax.crypto.KDF`, `KDFParameters`, `HKDFParameterSpec`, and security providers.
3. Know when to use `deriveKey("AES", spec)` versus `deriveData(spec)`.
4. Design `IKM`, `salt`, `info`, and output length for HKDF-SHA256 according to RFC 5869.
5. Compile and run Java 25+ examples without preview flags, and verify results against **RFC 5869 test vectors**.
6. Avoid misusing HKDF for passwords, leaking key material, reusing the same context, or confusing KDF with ML-KEM/ML-DSA.

## 2. Status Across Java Versions

| JDK | Status | API and Usage Guidance |
|---|---|---|
| **Java 24** | **JEP 478 — Preview** | Introduced the KDF API and HKDF support; applications written specifically for the JDK 24 preview must compile/run with `--enable-preview`. |
| **Java 25 LTS** | **JEP 510 — Final** | Standardized the KDF API; **no preview flag needed**. The core design and API from JEP 478 were preserved in this finalization. |
| **Java 26 / Java 27** | **Standard API, continued support** | `javax.crypto.KDF` and `HKDFParameterSpec` remain available; verify providers and algorithms on the target JDK distribution. |
| **Java 21 LTS** | No standard `javax.crypto.KDF` API yet | Java 25 source calling `KDF` cannot be compiled with `--release 21`; if staying on a JDK 21 baseline, a separate trusted cryptographic library/solution is required. |

**Current usage recommendation:** if the application already targets a **JDK 25 LTS** baseline or newer, use the standard `KDF` API. Do not insert `--enable-preview` merely because KDF examples originated from JEP 478. Different JDK versions may change provider preferences or add new algorithms; always test on the exact target JVM distribution.

JEP 478 was created in the context of expanding post-quantum cryptography APIs, but **JEP 478 does not implement ML-KEM or ML-DSA itself**. Java 24 also includes [JEP 496 (ML-KEM)](https://openjdk.org/jeps/496) and [JEP 497 (ML-DSA)](https://openjdk.org/jeps/497), which are **two separate capabilities**. A KDF helps process key material after key exchange/encapsulation, rather than replacing key-exchange or signature primitives.

## 3. Components of the Standard KDF API

On JDK 25+, the key types include:

| Type/Method | Package | Purpose |
|---|---|---|
| `KDF` | `javax.crypto` | *Engine class* instantiated via `KDF.getInstance(algorithm)`; performs derivation. |
| `KDFParameters` | `javax.crypto` | Interface representing **KDF initialization parameters** (distinct from per-derivation parameters). |
| `AlgorithmParameterSpec` | `java.security.spec` | General interface for **derivation parameters** passed to `deriveKey`/`deriveData`. |
| `HKDFParameterSpec` | `javax.crypto.spec` | Standard parameter specs for **HKDF-Extract**, **HKDF-Expand**, and **Extract-then-Expand**. |
| `HKDFParameterSpec.Builder` | `javax.crypto.spec` | Builds `Extract` / `ExtractThenExpand`; supports `addIKM`, `addSalt`. |
| `SecretKey` | `javax.crypto` | Represents the derived secret key, ready to pass directly into `Cipher`/`Mac`. |
| `Provider` | `java.security` | Algorithm implementation unit; selected by JCA/JCE according to provider policy. |

### Two Different Output Forms

```java
KDF hkdf = KDF.getInstance("HKDF-SHA256");

// Returns a SecretKey typed for the intended target algorithm.
SecretKey aesKey = hkdf.deriveKey("AES", derivationSpec);

// When the protocol genuinely requires derived data as byte[].
byte[] raw = hkdf.deriveData(derivationSpec);
```

This is an **illustrative snippet**: `derivationSpec` must be constructed beforehand. `deriveKey("AES", ...)` produces a `SecretKey` whose **key algorithm name is AES**; it **does not perform AES encryption itself**. `deriveData` returns **raw bytes** and may be rejected by a provider with `UnsupportedOperationException` if the key material resides in hardware/a third-party boundary and is **non-extractable**.

**Note:** `"HKDF-SHA256"` is the **key derivation algorithm** name, whereas `"AES"` is the **output key algorithm** name. Do not call `KDF.getInstance("AES")` or confuse `deriveKey("HKDF-SHA256", ...)` with selecting an AES key.

### HKDF Algorithm Names Available in JDK 25+

According to Java Security Standard Algorithm Names and the SunJCE provider, the standard algorithms are:

| Name for `KDF.getInstance` | Hash/HMAC Used in HKDF | `HashLen` | Single-Expand Output Limit |
|---|---|---|---|
| `HKDF-SHA256` | HMAC-SHA256 | 32 bytes | 255 × 32 = **8,160 bytes** |
| `HKDF-SHA384` | HMAC-SHA384 | 48 bytes | 255 × 48 = **12,240 bytes** |
| `HKDF-SHA512` | HMAC-SHA512 | 64 bytes | 255 × 64 = **16,320 bytes** |

HKDF follows [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869); the length `L` is in **bytes**, not bits. For example, an **AES-256 key = 256 bits = 32 bytes**, so the final parameter is `thenExpand(info, 32)`.

**Do not interpret the 8,160-byte limit as "generate one maximum-length key."** The goal is to derive just enough key material for the protocol. When multiple subkeys are needed, apply **context/domain separation** via `info` and a well-defined protocol format, rather than arbitrarily slicing a long byte array and assuming the resulting keys are interchangeable.

## 4. HKDF per RFC 5869: Extract and Expand

HKDF consists of two steps:

1. **Extract:** uses `salt` and `IKM` to produce `PRK = HMAC-Hash(salt, IKM)`, where `PRK` is `HashLen` bytes long. Salt is auxiliary input and normally **does not need to be secret**.
2. **Expand:** uses `PRK`, `info` (label/context), and length `L` to produce **output keying material (OKM)**, which can be used as a secret key.

```text
Input:
  IKM  = root secret with sufficient entropy
  salt = context/salt data (prefer random when the protocol permits)
  info = purpose label + protocol version + direction + context identifier
  L    = number of output bytes required

Extract:
  PRK = HMAC-Hash(salt, IKM)

Expand:
  OKM = HKDF-Expand(PRK, info, L)

Output:
  SecretKey or byte[] (via deriveKey/deriveData)
```

### Distinct Roles of the Parameters

| Parameter | Origin and Role | Risk if Misused |
|---|---|---|
| **IKM** | A secret with sufficient entropy, from key agreement/KEM/master secret. | HKDF cannot rescue an overly weak or compromised secret; never feed predictable passwords directly into HKDF. |
| **Salt** | Input to the Extract step; can use a random value per protocol rules. | Do not confuse salt with a secret; both sides need the **same salt** to compute the same key. Do not regenerate salt and expect to decrypt old data. |
| **Info** | Sets context/domain separation for each subkey. | Reusing `info` for two purposes with the same IKM/salt/length can inadvertently **derive the exact same key**. |
| **Length (L)** | Number of output **bytes** required; must fit the target algorithm and RFC limit. | Confusing bits with bytes or exceeding the limit causes errors or a different key strength than intended. |

**Do not use `info` or `salt` as a substitute for authentication, protocol freshness, or an AES-GCM nonce.** In particular, **the AES-GCM nonce/IV is a separate encryption parameter**—never assume "we already have a salt, so we don't need a nonce."

In this educational example, we use `SecureRandom` for IKM and salt so no real password is embedded in source code. In real protocols, IKM usually comes from an authenticated key-exchange mechanism; entropy and trust boundaries must be established independently.

## 5. Complete Example on JDK 25+: HKDF-SHA256 Deriving an AES-GCM Key

This example **runs on JDK 25+** and covers: generating random IKM → adding salt and info → deriving an AES-256 key → using the key with `Cipher` → verifying decryption. The program **does not print** the IKM, derived key, or sensitive ciphertext.

Create **`HkdfAesDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.spec.AlgorithmParameterSpec;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfAesDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private static byte[] randomBytes(int length) {
        byte[] result = new byte[length];
        RNG.nextBytes(result);
        return result;
    }

    private static SecretKey aesKey(byte[] ikm, byte[] salt)
            throws GeneralSecurityException {
        // Fixed label with an explicit purpose and no secrets.
        byte[] info = "demo:v1:aes-gcm:key"
                .getBytes(StandardCharsets.UTF_8);

        AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);   // AES-256: 32 bytes

        KDF kdf = KDF.getInstance("HKDF-SHA256");
        return kdf.deriveKey("AES", spec);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] ikm = randomBytes(32);
        byte[] salt = randomBytes(32);
        byte[] nonce = randomBytes(12); // IV for a single AES-GCM encryption

        try {
            SecretKey key = aesKey(ikm, salt);
            byte[] plaintext = "Hello from Java 25"
                    .getBytes(StandardCharsets.UTF_8);

            Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
            encrypt.init(Cipher.ENCRYPT_MODE, key,
                    new GCMParameterSpec(128, nonce));
            byte[] ciphertext = encrypt.doFinal(plaintext);

            Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
            decrypt.init(Cipher.DECRYPT_MODE, key,
                    new GCMParameterSpec(128, nonce));
            byte[] recovered = decrypt.doFinal(ciphertext);

            System.out.println("KDF = HKDF-SHA256");
            System.out.println("Key algorithm = " + key.getAlgorithm());
            System.out.println("GCM round trip = "
                    + MessageDigest.isEqual(plaintext, recovered));

            // Different label => key material for a different purpose.
            byte[] macInfo = "demo:v1:mac:key"
                    .getBytes(StandardCharsets.UTF_8);
            AlgorithmParameterSpec macSpec = HKDFParameterSpec.ofExtract()
                    .addIKM(ikm)
                    .addSalt(salt)
                    .thenExpand(macInfo, 32);
            byte[] macMaterial = KDF.getInstance("HKDF-SHA256")
                    .deriveData(macSpec);
            System.out.println("MAC material bytes = " + macMaterial.length);

            // Best-effort cleanup of byte[] arrays directly held by the program.
            Arrays.fill(macMaterial, (byte) 0);
            Arrays.fill(plaintext, (byte) 0);
            Arrays.fill(recovered, (byte) 0);
        } finally {
            Arrays.fill(ikm, (byte) 0);
            Arrays.fill(salt, (byte) 0);
            Arrays.fill(nonce, (byte) 0);
        }
    }
}
```

**Bash (Linux/macOS):**

```bash
java -version
javac --release 25 HkdfAesDemo.java
java HkdfAesDemo
```

**PowerShell (Windows):**

```powershell
java -version
javac --release 25 HkdfAesDemo.java
java HkdfAesDemo
```

Expected output (contains no secrets):

```text
KDF = HKDF-SHA256
Key algorithm = AES
GCM round trip = true
MAC material bytes = 32
```

### Why Is This Example Safer Than Printing Keys to the Screen?

- **IKM/salt:** `new SecureRandom()` generates values for the demo run rather than hardcoding them in source or logs. **Salt can be public**, while IKM is secret.
- **`info`:** two distinct labels separate the AES and HMAC contexts. Use consistent UTF-8 encoding, and include a version/protocol identifier in real protocols.
- **`deriveKey("AES", ...)`:** returns a `SecretKey` to pass **directly** into `Cipher`, without having to call `key.getEncoded()` and wrap it again in `SecretKeySpec`.
- **`deriveData(...)`:** use only when **raw derived bytes** are truly needed; the example prints the length without exposing the value.
- **`nonce`:** AES-GCM requires that every encryption under the **same key** use a **non-repeating** IV/nonce. A random 12-byte value suffices to illustrate a single encryption; real applications need a nonce management policy aligned with message volume and protocol standards.
- **`Arrays.fill`:** can shorten the lifetime of **specific `byte[]` copies directly managed by your code**, but **does not guarantee wiping all copies** inside `SecretKey`, `HKDFParameterSpec`, the JVM, JIT, or providers. For high-assurance key protection, use an appropriate hardware-backed keystore/provider.

**Practical limitation:** each run of the example generates a **new** IKM and salt, so you cannot use a key from one run to decrypt ciphertext from a previous run. In a production protocol, you must have a mechanism to exchange/store the salt and ensure both sides share the **same IKM**, protocol labels, and parameters, while also **authenticating the peer**. Do not turn this example into a full storage encryption protocol on its own.

### Why Use Two `KDF` Instances?

The example calls `KDF.getInstance("HKDF-SHA256")` separately for `SecretKey` creation and raw data derivation. Per the Javadoc, **`KDF` is not guaranteed to be thread-safe by default**. In practice it can be reused sequentially if the provider permits, but using separate instances makes operation boundaries clearer and avoids accidentally sharing a single `KDF` across concurrent workers.

## 6. Three Ways to Configure `HKDFParameterSpec`

The `HKDFParameterSpec` interface standardizes the three operation forms in RFC 5869:

| Form | Parameter Construction | Result / Function |
|---|---|---|
| **Extract-only** | `HKDFParameterSpec.ofExtract().addIKM(ikm).addSalt(salt).extractOnly()` | Produces **PRK** from IKM and salt. |
| **Expand-only** | `HKDFParameterSpec.expandOnly(prk, info, length)` | Derives OKM from an **existing PRK**. |
| **Extract-then-Expand** | `HKDFParameterSpec.ofExtract().addIKM(ikm).addSalt(salt).thenExpand(info, length)` | Executes both steps sequentially in **one call**. |

For applications needing a session key from IKM and salt, **Extract-then-Expand** is usually preferred to reduce mishandling of PRK and keep code concise. The two separated forms are useful when a protocol genuinely needs to **retain the PRK for multiple Expand calls** or when part of the IKM resides in a security hardware device.

### Extract-only Derivation

```java
KDF kdf = KDF.getInstance("HKDF-SHA256");
var extractSpec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .extractOnly();

byte[] prk = kdf.deriveData(extractSpec); // 32 bytes with SHA-256
```

This is a **snippet**; `ikm`/`salt` (inputs with sufficient entropy) and imports as in Section 5 must be declared. `PRK` is **secret key material**, not public data; do not log it or store it in plaintext.

### Expand-only Derivation

```java
// If prk is a byte[] obtained from a valid prior Extract step:
SecretKey prkKey = new SecretKeySpec(prk, "HmacSHA256");
var expandSpec = HKDFParameterSpec.expandOnly(
        prkKey, "demo:v1:another-purpose"
                .getBytes(StandardCharsets.UTF_8), 32);
SecretKey derived = KDF.getInstance("HKDF-SHA256")
        .deriveKey("AES", expandSpec);
```

`SecretKeySpec` is in package `javax.crypto.spec`. This snippet illustrates the **API relationship**; avoid extracting PRK into a `byte[]` if a provider/HSM can operate directly on a non-extractable `SecretKey`. `expandOnly` requires a PRK of sufficient length (at least `HashLen`), while `thenExpand` checks the bounds `L <= 255 × HashLen` and `L > 0`.

### Support for Multiple IKM or Salt Pieces

`HKDFParameterSpec.Builder` provides these overloads:

```java
.addIKM(byte[] part)
.addIKM(SecretKey part)
.addSalt(byte[] part)
.addSalt(SecretKey part)
```

These methods can be called multiple times; their purpose is to support **multi-part input keying material** (for example, combining a component inside a hardware token with an in-memory component), avoiding unnecessary export of secrets to `byte[]`. The builder preserves the order in which parts are added, and the implementation processes them per the HKDF contract.

**Do not concatenate secrets from multiple sources in an ad-hoc way and assume it is secure hybrid cryptography.** When implementing **hybrid KEM/TLS/HPKE**, follow the **formats/labels and combiner specified by the protocol**, rather than simply calling `addIKM` in an arbitrary order.

## 7. Distinguishing `KDFParameters` from `AlgorithmParameterSpec`

Both types relate to "parameters," but they serve **different** roles:

```java
// Level 1: engine/provider initialization parameters, if the algorithm requires them.
KDF kdf = KDF.getInstance("HKDF-SHA256");

// Level 2: IKM, salt, info, and length for a specific derivation call.
AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

SecretKey key = kdf.deriveKey("AES", spec);
```

`KDF.getInstance(String, KDFParameters)` (and its provider overloads) are for **initializing** KDFs that actually require an initial parameter set. Common HKDF algorithms typically do not require passing separate `KDFParameters`; **`HKDFParameterSpec` is an `AlgorithmParameterSpec` for the derive step**, not an instance of `KDFParameters` to force into `getInstance`.

| When | API |
|---|---|
| Selecting the KDF algorithm | `KDF.getInstance("HKDF-SHA256")` |
| Explicitly choosing a provider | `KDF.getInstance(algorithm, provider)` |
| Configuring KDF initialization parameters, if needed | `KDF.getInstance(algorithm, KDFParameters)` |
| Configuring IKM/salt/info and output byte length | `HKDFParameterSpec` / `AlgorithmParameterSpec` |
| Obtaining a `SecretKey` for `Cipher`/`Mac` | `kdf.deriveKey("AES", spec)` or appropriate key algorithm name |
| Obtaining raw bytes when the protocol truly requires them | `kdf.deriveData(spec)` |

Separating these layers prevents API errors when migrating from Java 24 preview code to the Java 25+ final API: **do not "pass `HKDFParameterSpec` to `getInstance`"** where the overload expects `KDFParameters`.

## 8. Interoperability Testing with RFC 5869: Beyond Checking Key Length

A test checking that `deriveData` returns 32 or 42 bytes **is not enough** to verify that the algorithm uses salt, info, hash, and IKM ordering correctly. **RFC 5869 Appendix A.1** provides public test data with expected **PRK** and **OKM** values for HKDF-SHA256.

Test Vector 1:

| Parameter | Public Test Value |
|---|---|
| `IKM` | 22 bytes, each byte equal to `0x0b` |
| `salt` | `000102030405060708090a0b0c` |
| `info` | `f0f1f2f3f4f5f6f7f8f9` |
| `L` | 42 bytes |
| `PRK` | `077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5` |
| `OKM` | `3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865` |

Only **hex strings from public test vectors** should be exposed in examples. In real systems, **never** print hex values of PRK/OKM, keys, or IKM to stdout, application logs, metrics, or exception messages.

Create **`HkdfRfc5869Test.java`**:

```java
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfRfc5869Test {
    static void assertSame(String name, byte[] actual, byte[] expected) {
        if (!MessageDigest.isEqual(actual, expected)) {
            throw new AssertionError(name + " does not match RFC 5869");
        }
        System.out.println(name + ": PASS");
    }

    public static void main(String[] args) throws Exception {
        HexFormat hex = HexFormat.of();

        byte[] ikm = new byte[22];
        Arrays.fill(ikm, (byte) 0x0b);
        byte[] salt = hex.parseHex("000102030405060708090a0b0c");
        byte[] info = hex.parseHex("f0f1f2f3f4f5f6f7f8f9");

        byte[] expectedPrk = hex.parseHex(
                "077709362c2e32df0ddc3f0dc47bba63"
                + "90b6c73bb50f9c3122ec844ad7c2b3e5");
        byte[] expectedOkm = hex.parseHex(
                "3cb25f25faacd57a90434f64d0362f2a"
                + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
                + "34007208d5b887185865");

        var extract = HKDFParameterSpec.ofExtract()
                .addIKM(ikm).addSalt(salt).extractOnly();
        byte[] prk = KDF.getInstance("HKDF-SHA256")
                .deriveData(extract);
        assertSame("RFC 5869 A.1 PRK", prk, expectedPrk);

        var extractThenExpand = HKDFParameterSpec.ofExtract()
                .addIKM(ikm).addSalt(salt)
                .thenExpand(info, 42);
        byte[] okm = KDF.getInstance("HKDF-SHA256")
                .deriveData(extractThenExpand);
        assertSame("RFC 5869 A.1 OKM", okm, expectedOkm);

        Arrays.fill(prk, (byte) 0);
        Arrays.fill(okm, (byte) 0);
        Arrays.fill(ikm, (byte) 0);
    }
}
```

Compile and run:

```bash
javac --release 25 HkdfRfc5869Test.java
java HkdfRfc5869Test
```

Output when the implementation conforms to the standard:

```text
RFC 5869 A.1 PRK: PASS
RFC 5869 A.1 OKM: PASS
```

**Why test both stages?** If PRK is wrong, inspect **IKM/salt/Extract**. If PRK is right but OKM is wrong, inspect **info, length, Expand**. This serves as a durable **known-answer test (KAT)** when switching JDKs, providers, or HSMs.

In integration test suites, also include SHA-384/SHA-512 vectors or cases with longer IKM/salt/info, verify **same inputs → same output**, **changing info → different output**, and exceptions on invalid parameters. Never generate reference test vectors from the very implementation under test: doing so may only verify that bugs are reproduced consistently.

## 9. JCA/JCE Provider: Select the Algorithm Without Hard-Binding an Implementation

The call:

```java
KDF kdf = KDF.getInstance("HKDF-SHA256");
```

requests a **KDF engine** for the standardized algorithm name. JCA searches registered **security providers**, such as **SunJCE** in Oracle/OpenJDK and **SunPKCS11** when configured with a compatible PKCS#11 device.

### Provider Selection Can Be Delayed

According to the Java 25/27 Javadoc, if no explicit provider is specified, **actual provider selection may be delayed** until `deriveKey` or `deriveData` is called. The purpose is to select an implementation capable of operating on the **key material in use**, such as a non-extractable `SecretKey` held in hardware.

```text
KDF.getInstance("HKDF-SHA256")
          │
          ▼
   Is there a provider supporting the algorithm name?
          │
          ▼
   Final provider not necessarily locked yet
          │
          ▼
deriveKey("AES", spec) / deriveData(spec)
          │
          ▼
   Select provider compatible with
   parameters and key material
          │
          ▼
   Return SecretKey or byte[]
```

**Common pitfall:** calling `kdf.getProviderName()` or `kdf.getParameters()` **before deriving** can **lock in the provider early**, losing the ability to dispatch to another provider that supports hardware-resident secrets. When logging is needed, read the provider name **after** derivation and log only the **algorithm/provider name**, never keys or parameter specs containing secrets.

```java
SecretKey key = kdf.deriveKey("AES", spec);
System.out.println("KDF provider = " + kdf.getProviderName());
```

This is a **snippet** and requires `spec` to be a valid `AlgorithmParameterSpec`. Actual provider names depend on the JDK, preference order, policy, and hardware; **do not** assert a single hardcoded provider name in cross-platform compatibility checks.

### When Should You Pin a Provider?

```java
KDF kdf = KDF.getInstance("HKDF-SHA256", "SunJCE");
```

This overload exists, but it is **not recommended as the default for shared libraries**: it binds the application to one specific provider, which may be absent on another runtime or lack support for non-extractable keys on an HSM.

Pin an explicit provider only when:

- Security/compliance policy mandates an audited module/provider.
- The application has an explicit hardware integration contract and handles `NoSuchProviderException` and `NoSuchAlgorithmException`.
- You genuinely require provider-specific behavior and have a deployment plan if the provider is unavailable.

**JDK 25 also added HKDF-SHA256/SHA384/SHA512 support to SunPKCS11** per the Java 25 security notes, though usability with a **physical PKCS#11 device depends on the token/driver/configuration**. Do not infer from "SunPKCS11 has HKDF" that "every key in any HSM can be derived or exported."

### Thread Safety and Lifecycle

Per the `KDF` documentation, **instances must not be assumed thread-safe by default**. If multiple requests derive keys concurrently, create a separate instance per task or synchronize according to the provider's contract; creating a `static final KDF` and invoking it from multiple threads without an explicit concurrency guarantee is risky.

Likewise, **`HKDFParameterSpec.Builder` is not thread-safe**. Never share a Builder while adding IKM/salt across requests; construct an immutable spec per operation.

## 10. Error Handling and Parameter Validation

| Situation | Typical Error / Symptom | Correct Action |
|---|---|---|
| `KDF.getInstance("HKDF-SHA999")` has no provider | `NoSuchAlgorithmException`. | Use standard algorithm names; verify providers/algorithms on the target JDK. |
| `deriveKey("AES", spec)` with invalid spec | `InvalidAlgorithmParameterException`. | Validate IKM/salt/info/length; never silently fall back to a weaker algorithm. |
| `thenExpand(info, 0)` | `IllegalArgumentException` at spec creation (non-positive length). | Enforce length validation at the protocol boundary before calling the builder. |
| HKDF-SHA256 requests `L > 8160` bytes | Invalid per RFC 5869 limits; provider rejects at derive time. | Redesign derivation per reviewed cryptography design; do not bypass limits. |
| Provider only supports non-extractable output and `deriveData` is called | May throw `UnsupportedOperationException`. | Use `deriveKey` and continue operating via `SecretKey`/supporting provider. |
| `KDF.getInstance(..., "NoSuchProvider")` | `NoSuchProviderException` (with provider-name overload). | Check provider registration/config; fail closed if the provider is mandatory. |
| `IKM` is a weak password | Derivation may succeed **but is insecure** against offline guessing. | Choose a password hashing/password KDF with appropriate memory/cost and salt. |
| `info`/salt drifts unintentionally between sender and receiver | Both sides derive **different keys**; decryption or verification fails. | Define explicit binary encoding, versioning, and protocol transcript. |

**Never handle exceptions by downgrading algorithms.** For example, if `HKDF-SHA256` is unavailable, never fall back to `MD5`, SHA-1, or an ad-hoc hash just to keep the system running. If a provider fails, record non-sensitive diagnostic info and abort the security operation per policy.

### Validate Inputs at the Protocol Boundary

```java
static void validate(byte[] ikm, byte[] salt, byte[] info, int length) {
    if (ikm == null || ikm.length < 32) {
        throw new IllegalArgumentException("IKM does not meet policy");
    }
    if (salt == null || salt.length < 16) {
        throw new IllegalArgumentException("Salt does not meet policy");
    }
    if (info == null || info.length == 0) {
        throw new IllegalArgumentException("Missing domain separation label");
    }
    if (length != 32) {
        throw new IllegalArgumentException("This protocol needs 32 bytes");
    }
}
```

This is a **sample policy for a custom protocol**, not a limit enforced by the `HKDFParameterSpec` API. RFC 5869 accepts various lengths and an empty salt in certain cases; rules like "IKM at least 32 bytes" and "salt at least 16 bytes" **do not prove high input entropy**. A secret consisting of 32 `'a'` characters is still weak. Validating origin and entropy must be part of **security design**, not merely length checks.

## 11. Three KDF Categories That Must Not Be Equated

The phrase "key derivation" appears in many protocols, but **security goals and assumptions differ dramatically**:

| Category | Appropriate Examples | When to Use | What Not to Assume |
|---|---|---|---|
| **HKDF from high-entropy IKM** | `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512` via `KDF` | Splitting/formatting key material from a shared secret, KEM/ECDH, or master key. | Cannot resist brute-forcing weak passwords solely via fast hash/HMAC. |
| **Password-based KDF / password hashing** | Argon2id (approved library), PBKDF2-HMAC-SHA256 (JCA `SecretKeyFactory` when compatibility is required) | Storing password verifiers or deriving from low-entropy passwords requiring salt and cost/memory parameters. | Do not substitute HKDF directly; `KDF.getInstance("Argon2id")` does not exist by default in the standard JDK. |
| **Key exchange / encapsulation** | `KeyAgreement` (e.g., ECDH), `KEM` with ML-KEM when required by protocol | Establishing a shared secret between parties under an appropriate authentication mechanism. | `KDF` **does not exchange** secrets over a network, generate/verify public keys, or act as a digital signature. |

### Does the KDF API Mean Every KDF Is Built In?

**No.** `javax.crypto.KDF` is an **extensible engine**. A specific algorithm can only be used if an **installed provider supports it** along with the required input parameters. **JDK 25 SunJCE** provides `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`; that is **not** a guarantee that every JDK will automatically include every password-hashing or future KDF algorithm.

For instance, **PBKDF2WithHmacSHA256** is available through `SecretKeyFactory` in the JDK, whereas **Argon2id** requires an approved independent implementation when no supporting provider is present. If asked how to store passwords, choose a **password hashing scheme** and cost parameters per current security guidance rather than the `HkdfAesDemo` code in this lesson.

### Relationship to Post-Quantum Cryptography

Java 24 introduced major post-quantum algorithms including **ML-KEM** and **ML-DSA** (independent of JEP 478). A modern protocol pipeline can look like:

```text
ML-KEM / hybrid key establishment
        │
        ▼
Shared secret / IKM
        │   + protocol-defined salt, info, transcript
        ▼
KDF / HKDF
        │
        ▼
Symmetric traffic keys
        │
        ▼
Authenticated encryption (such as AES-GCM)
```

This diagram shows the **roles of primitives**, not a protocol that can be safely built from a single code snippet. When using TLS 1.3, HPKE, or hybrid KEMs, use **vetted protocols/libraries**, because labels, salts, shared-secret concatenation order, and transcript binding must conform to standards; do not replace them with strings like `"aes"`/`"mac"` when a protocol specifies its own format.

## 12. Domain Separation, Key Lifecycle, and Data Management

### Why Should `info` Be Designed as Part of the Protocol?

HKDF is **deterministic** for the same algorithm, IKM, salt, info, and length. If the **same parameter combination** is accidentally used to produce two keys, they will be identical even if the application intends to use them for two separate functions.

Suppose a system has two communication directions:

```text
Protocol:      example-protocol/v2
IKM:           authenticated_shared_secret
salt:          session_salt
info 1:        example-protocol/v2|client-to-server|aes-gcm
info 2:        example-protocol/v2|server-to-client|aes-gcm
L:             32 bytes for each AES-256 key
```

The two distinct labels perform **domain separation**. Real applications should use an encoding with **unambiguous field lengths/types** (length-prefixing or a canonical format), avoiding ambiguous concatenations such as `"ab"+"c"` and `"a"+"bc"` yielding the same byte sequence. If a protocol already defines its own labels/format, preserve that protocol's exact definition.

### Lifecycle Rules

1. **Never store IKM or derived keys in logs:** do not print `Arrays.toString(key.getEncoded())`, hex, Base64, or debug objects with secret fields.
2. **Minimize access scope:** only components that genuinely need a key should hold the `SecretKey`; prefer non-extractable key handles when supported by the environment.
3. **Never reuse an AES-GCM key/nonce pair:** a derived key may encrypt multiple messages if the protocol and nonce strategy allow it, but the **nonce must remain unique per key**.
4. **Define key reconstruction:** if persisted data must be decrypted later, protect the master secret/IKM and store sufficient non-secret metadata (salt, KDF algorithm, info version, nonce, etc.) per policy.
5. **Plan for key rotation:** design formats that recognize `key version`/`algorithm` and migration paths, rather than changing `info` or `salt` on existing data and expecting the key to stay the same.
6. **Zero copies where possible:** `Arrays.fill` is only best-effort; on the Java heap there is no guarantee every copy of a secret is wiped immediately. High-assurance protection requires provider/HSM mechanisms and a threat model review.
7. **Do not use key bytes as IDs:** identifiers and key material are distinct concepts. Use an independent public identifier to look up keys; never use a prefix of a key as a correlation token without security analysis.

### Do Not Put Secrets in `info` to "Increase Security"

`info` is **context** allowing protocol-compliant key reconstruction, and is typically public or part of the transcript. There is no reason to make `info` secret; security primarily comes from the IKM and proper exchange/storage of the IKM. If an application accidentally logs `info`, embedding secrets inside it creates extra exposure risk without solving a weak-entropy source.

## 13. Testing During Upgrades and Provider Transitions

To integrate KDF into CI/CD, separate **unit tests**, **known-answer tests**, **integration tests**, and **security reviews**.

| Test Case | Expected Result | When to Prioritize |
|---|---|---|
| RFC 5869 A.1 `PRK` and `OKM` | Exact byte-for-byte match with public vectors. | Every JDK/provider upgrade or crypto config change. |
| Identical IKM/salt/info/length | Derives identical key material regardless of run time. | Verifying determinism and key reconstruction. |
| Changing only `info` | Output changes in the test case (negligible chance of random collision). | Confirming domain separation is actually wired into the spec. |
| Changing only `salt` | Output differs from fixed test input. | Verifying salt is properly fed into Extract. |
| Lengths 16/32/42 bytes | Output equals `L`, with no bit/byte truncation errors. | Testing AES-128/256 and RFC test vectors. |
| Length `L=0` or `L>8160` with SHA-256 | Rejected by builder/provider; no silent truncation. | Boundary validation. |
| No provider for algorithm name | Fail closed; clear error without leaking secrets. | Custom JDKs, minimal runtime images, HSM deployments. |
| `deriveKey` with hardware-backed secret | Succeeds if provider supports it; does not force secret export. | HSM/PKCS#11 production. |
| `deriveData` with non-extractable material | May be rejected; application handles cleanly. | Migrating from software provider to HSM. |
| Concurrent tasks | No unsynchronized sharing of mutable `KDF`/Builder. | Servers using virtual threads, request fan-out. |
| Re-derivation after deploy/restart | Matches using properly protected secret and stored salt/info version. | Long-term data encryption. |

**Do not treat "same provider name" as sufficient proof** of compatibility: the same provider name can change behavior/capabilities across patch releases, and hardware-held key types enforce different constraints than software keys. Rely on test vectors and end-to-end protocol tests.

### Minimal Runtime Images

If an application uses `jlink` to build a custom runtime image, cryptographic providers may reside in different modules. `SunJCE` lives in `java.base`, whereas **SunPKCS11** integration requires the `jdk.crypto.cryptoki` module and appropriate hardware configuration. If the image omits a provider module or lacks token configuration, `KDF.getInstance(...)` or derive calls may behave differently from the full JDK.

**Verification workflow:** build the image → run **`HkdfRfc5869Test` inside the runtime image** → verify required providers → run integration tests against hardware/devices if used. Never check only `java --list-modules` while skipping actual derivation execution.

### Differences Under FIPS or Hardware-Backed Secrets

In environments with FIPS/PKCS#11 requirements, an algorithm "being present in the JDK" **does not automatically mean** it is approved under **your system's specific mode/configuration**. Compliance depends on the provider, version, module/device, and validation process; confirm with your security team and the chosen provider's documentation. Never silently fall back from a hardware key to a software key if policy mandates non-extractable secrets.

## 14. Common Mistakes

| Misconception / Snippet | Problem | Correct Approach |
|---|---|---|
| "`KDF` is still preview in JDK 27 because the lesson mentions JEP 478 preview." | Confuses Java 24's status with today; **JEP 510 finalized it in Java 25**. | Use the JDK 25+ API without `--enable-preview`. |
| "`KDF.getInstance(\"AES\")` generates an AES key." | `AES` is the target key algorithm, **not the KDF name**. | Call `getInstance("HKDF-SHA256")` then `deriveKey("AES", spec)`. |
| "Pass `HKDFParameterSpec` to `getInstance(String, KDFParameters)`." | `HKDFParameterSpec` specifies **derive** parameters, not engine-initialization `KDFParameters`. | Pass it to `deriveKey`/`deriveData`. |
| "HKDF turns a weak password into a strong key." | HKDF is fast and adds no entropy; offline attackers can still guess passwords. | Use dedicated password hashing / password KDFs. |
| "Salt and AES-GCM nonce are the same thing." | Salt is an Extract input; nonce/IV belongs to AEAD encryption. | Manage nonces separately and never reuse them under the same key. |
| "Changing the output algorithm name `"AES"` to `"HmacSHA256"` gives domain separation." | The key algorithm label **does not replace `info`**; identical IKM/salt/info can yield identical bytes. | Set distinct `info` labels per usage and protocol. |
| "`deriveData` can always export secret bytes." | Providers/HSMs may forbid exporting key material. | Use `deriveKey` and operate within the provider. |
| "Reading the provider before derive just for logging is harmless." | May **lock in the provider early**, failing for non-extractable key material. | When needed, call `getProviderName` **after derive**. |
| "Sharing one `static KDF` across all threads is definitely safe." | Javadoc **does not guarantee thread safety** unless the implementation states so. | Separate instances per task or synchronize per provider contract. |
| "Printing derived bytes makes debugging easier." | Risks **key leakage** into logs/telemetry/traces. | Use public RFC test vectors; log algorithm/length/status, never secrets. |
| "Having the KDF API means the system automatically has ML-KEM/Argon2/TLS hybrid." | KDF is a standalone engine; other primitives need their own providers, protocols, and APIs. | Verify each capability individually and use appropriate protocols/libraries. |

## 15. Questions and Exercises

1. Which JDK introduced JEP 478, and which JEP **finalized** it? Does compiling `KDF` on Java 25 require `--enable-preview`?
2. Distinguish `KDF.getInstance("HKDF-SHA256")` from `kdf.deriveKey("AES", spec)`. What role does each algorithm string play?
3. In HKDF, what roles do IKM, salt, info, and L serve? Which parameter must possess sufficient entropy?
4. Why does `thenExpand(info, 32)` produce 256 bits of key material rather than 32 bits? What is the maximum `L` in bytes for HKDF-SHA256?
5. A user enters a guessable password; why shouldn't `HKDF-SHA256` be used directly to store password hashes? Describe a better approach.
6. Starting from `HkdfAesDemo`, change the `info` labels for encryption keys in the client→server and server→client directions while keeping IKM/salt the same. How do you verify the outputs differ?
7. Run `HkdfRfc5869Test`; modify a single byte of `salt`. Will PRK/OKM still match RFC A.1? Why?
8. When `deriveData` is rejected for a non-extractable key, what should you do? Why shouldn't you export the key from the HSM into the JVM just to "make it run"?
9. Distinguish `KDFParameters` from `AlgorithmParameterSpec` across the two phases of engine initialization and derivation.
10. In a multi-threaded or virtual-thread server, why shouldn't a single `KDF` or `HKDFParameterSpec.Builder` be shared arbitrarily?
11. List three mandatory checks when upgrading the runtime from JDK 25 to JDK 27 or switching to a PKCS#11 provider.
12. Why is `Arrays.fill(secret, (byte)0)` not proof that all copies of key material have been erased from the JVM?

## 16. Official Documentation and Related Standards

- [OpenJDK — JEP 478: Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): historical **Java 24** milestone introducing the KDF API in preview.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): confirms the KDF API was **preview** in Java 24, distinct from ML-KEM/ML-DSA algorithms added in the same release.
- [OpenJDK — JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510): finalized the **KDF API in Java 25**.
- [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/): confirms **final without API changes**, HKDF, and its role in future cryptographic mechanisms.
- [Oracle — `javax.crypto.KDF`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, delayed provider selection, and thread safety.
- [Oracle — `javax.crypto.KDF`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html): confirms KDF remains a **standard API**, with methods and contracts still applicable on newer JDKs.
- [Oracle — `javax.crypto.KDFParameters`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDFParameters.html): KDF engine initialization parameters.
- [Oracle — `HKDFParameterSpec`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): Extract, Expand, and Extract-then-Expand forms.
- [Oracle — `HKDFParameterSpec.Builder`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): `addIKM`, `addSalt`, `extractOnly`, `thenExpand`, and `L` bounds.
- [Oracle — Java Cryptography Architecture (JCA) Reference Guide, JDK 25](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): engine/provider model and derivation workflow.
- [Oracle — Java Security Standard Algorithm Names, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): standard names `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512`, and `SecretKey` algorithms.
- [Oracle — JDK Providers Documentation, JDK 25](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): SunJCE algorithms, `java.base` module, and why providers should not be pinned unnecessarily.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): HKDF specification, Extract/Expand, output limits, and the **Appendix A.1 test vector** used in this lesson.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): reference for password hashing/memory-hard derivation needs, **not** an algorithm provided by default by JDK `KDF`.
- [OpenJDK — JEP 496: Quantum-Resistant ML-KEM](https://openjdk.org/jeps/496) and [JEP 497: Quantum-Resistant ML-DSA](https://openjdk.org/jeps/497): two post-quantum primitives independent of KDF.

**Takeaway:** **JEP 478 was preview only during Java 24**; **JEP 510 finalized the KDF API in Java 25**, and JDK 27 continues to support it. `KDF.getInstance("HKDF-SHA256")` selects the derivation algorithm, `HKDFParameterSpec` specifies **IKM + salt + info + length**, and `deriveKey("AES", spec)` returns a `SecretKey` for the target algorithm. HKDF requires **high-entropy IKM** and is not password hashing; `info` provides domain separation, and salt does not replace the AES-GCM nonce. To use it safely on modern JDKs, verify with RFC 5869, control provider behavior, protect key material, and avoid inventing custom cryptographic protocols from illustrative snippets.
