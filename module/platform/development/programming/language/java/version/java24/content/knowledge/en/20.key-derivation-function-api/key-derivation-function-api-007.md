# Parameter Validation, Exception Handling, and Test Vector Verification with the Key Derivation Function API

## 1. Objectives, Scope, and Status on Modern JDKs

A **Key Derivation Function (KDF)** takes **input keying material** (IKM) and several parameters to produce **new keying material** for distinct cryptographic purposes. In Java, the primary API is `javax.crypto.KDF`; the flagship implementation provided by the JDK is **HKDF** (*HMAC-based Extract-and-Expand Key Derivation Function*) per **RFC 5869**.

This lesson belongs to the **Key Derivation Function API** chapter in module **`JAVA_VERSION_JAVA24`**. It focuses on **input parameter validation, exception classification, and test vector verification**. The goal is to prevent a dangerous class of bugs where code **compiles and runs** yet produces keys incompatible with the protocol or handles errors by silently downgrading to a weaker algorithm.

You will be able to:

1. Identify the **exact API status** on Java 24 and modern JDKs.
2. Validate `IKM`, `salt`, `info`, the `Extract`/`Expand` operation mode, and length `L` **before** deriving.
3. Distinguish parameter-construction errors from errors raised **when the provider executes the KDF**.
4. Use **RFC 5869 Appendix A** to verify **PRK** (*pseudorandom key*) and **OKM** (*output keying material*) independently.
5. Keep keys confidential in logging, exception handling, and test design.
6. Turn test suites into verification gates when upgrading JDKs/providers.

### 1.1. Which Versions Require Preview?

| JDK | Status | Usage |
| --- | --- | --- |
| **Java 24** | **JEP 478 — Key Derivation Function API (Preview)** | Enable `--enable-preview` on the **JDK 24 compiler and runtime** |
| **Java 25** | **JEP 510 — Key Derivation Function API**, **standardized**, API unchanged from preview | Use `javax.crypto.KDF` and `HKDFParameterSpec` **without preview flags** |
| **Java 26–27** | Standard API remains in `java.base` | Apply Java 25+ patterns and testing; verify available providers at deployment |

**Guidance still in effect:** the full examples below **prioritize JDK 25+**, rather than making Java 24's preview flag a requirement for new apps. HKDF and the KDF API support modern encryption and hybrid cryptography designs, yet **KDF is not itself a post-quantum cryptography algorithm** and **does not replace key exchange, KEM, signatures, or AEAD**.

## 2. HKDF Components and Security Meaning

RFC 5869 defines the **Extract-then-Expand** model:

```text
     IKM (input secret)         salt (may be public)
              │                      │
              └──────────┬───────────┘
                         ▼
                  HKDF-Extract
                         │
                         ▼
             PRK (intermediate key)
                         │
       info (context label) + L (output byte count)
                         │
                         ▼
                   HKDF-Expand
                         │
                         ▼
             OKM (keying material)
```

With HMAC-SHA256:

- `HashLen = 32` bytes.
- `PRK = HMAC-SHA256(salt, IKM)`, **32 bytes** long.
- `OKM` is `L` bytes long, with `1 <= L <= 255 × 32 = 8160`.
- `info` describes the usage context/domain and **need not be secret**.
- `salt` normally **does not need to be secret**; prefer an independent value suited to the protocol. If no salt is provided, the RFC defines a default equivalent to `HashLen` zero bytes.

In the Expand phase, RFC 5869 defines:

```text
T(0) = empty
T(1) = HMAC(PRK, T(0) || info || 0x01)
T(2) = HMAC(PRK, T(1) || info || 0x02)
...
OKM  = first L bytes of T(1) || T(2) || ...
```

Here `||` denotes **byte-sequence concatenation**, not Java's logical OR operator. Do not implement HMAC/Expand manually in application code: use the JDK's `KDF` and verify against independent test vectors.

### 2.1. Four Parameters Easily Confused

| Parameter | Role | What to Validate |
| --- | --- | --- |
| **IKM** | Initial keying material with sufficient entropy from key exchange/root secret or a strong source | Trusted source, accurate byte encoding, length/entropy policy matching the protocol |
| **salt** | Extract parameter improving independence across derivations/contexts | Exact bytes, proper generation/storage/exchange policy; do not confuse with `info` |
| **info** | Domain separation: algorithm, protocol, role, version, key purpose | Proper encoding and framing; distinct contexts must produce distinct labels |
| **L** | Output **byte count** | `L > 0` and `L <= 255 × HashLen`; matches the target key size |

**Example:** `L = 32` means **32 bytes = 256 bits**, not 32 bits. `L = 42` in the RFC test vector **does not mean** 42 is a valid AES key length. When generating AES-128/192/256 keys, application policy must enforce **16/24/32 bytes**.

**Never feed low-entropy passwords directly into HKDF** assuming it turns a password into a brute-force-resistant secret. HKDF **is not a password-hardening KDF**; for user passwords, use an appropriate solution such as Argon2id/scrypt or PBKDF2 matching evaluated standards and threat models. Do not assume the JDK bundles all of those algorithms out of the box simply because `KDF` exists.

## 3. Current API: Separating Parameter Creation from Derivation

On **JDK 25+**, key types:

```java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;
import java.security.spec.AlgorithmParameterSpec;
```

Typical usage:

```java
// Illustrative snippet: ikm, salt, info are byte[] prepared per protocol.
KDF kdf = KDF.getInstance("HKDF-SHA256");

AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
    .addIKM(ikm)
    .addSalt(salt)
    .thenExpand(info, 32);

// Returns a key tagged with the target algorithm name.
SecretKey aesKey = kdf.deriveKey("AES", spec);

// If raw bytes are truly required:
byte[] okm = kdf.deriveData(spec);
```

### 3.1. Three Variants of `HKDFParameterSpec`

| Operation | Parameter Construction | Result |
| --- | --- | --- |
| **Extract-only** | `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).extractOnly()` | PRK of length `HashLen` |
| **Expand-only** | `HKDFParameterSpec.expandOnly(prkKey, info, L)` | OKM from an **existing PRK** |
| **Extract-then-Expand** | `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).thenExpand(info, L)` | OKM directly from IKM, salt, info |

`HKDFParameterSpec.Builder` can accept multiple IKM or salt segments via `addIKM`/`addSalt`; the provider processes them in insertion order. This helps for protocols combining label parts with HSM-resident keying material, though **changing byte-segment order changes the result**. The Builder is **not thread-safe**; construct a separate builder per derivation.

**Clarifying the two result forms:**

- `KDF.deriveData(spec)` returns **`byte[]`**. JDK documentation warns `UnsupportedOperationException` may be thrown if the derived material **is not permitted to be extracted** (e.g., provider/hardware restrictions).
- `KDF.deriveKey("AES", spec)` returns **`SecretKey`**; the string `"AES"` names the **target key's algorithm**, **not** the HKDF algorithm name. Never assume `SecretKey.getEncoded()` always returns bytes: hardware-resident keys can be opaque/non-extractable.

## 4. Layer-by-Layer Parameter Validation

### 4.1. Structural Validation at the Application Boundary

The **business/protocol validation layer** should run before invoking KDF:

1. KDF name matches the protocol, e.g., `HKDF-SHA256`.
2. IKM comes from an authenticated, untampered source with sufficient entropy for the usage model.
3. Salt complies with policy; an **empty salt** is permitted by the RFC, yet should not be used automatically if the protocol requires a specific salt.
4. `info` is deterministically encoded, e.g., **UTF-8** with explicit label/version/role; never rely on the platform default charset.
5. Output length `L` is valid for both HKDF and the target algorithm.
6. The same `IKM/salt/info/L` tuple is never inadvertently reused across purposes requiring separation.

**KDF cannot know** whether a key is "server-to-client" or "client-to-server," or whether a password has adequate entropy. If the wrong `info` label is passed with a valid `byte[]` type, derivation still **succeeds at the API level** while **failing at the protocol level**.

### 4.2. Validating HKDF Bounds Before Calling the Provider

For `HKDF-SHA256`:

```java
static void validateOutputBytes(int length) {
    final int hashLen = 32;
    final int max = 255 * hashLen; // 8160 bytes
    if (length < 1 || length > max) {
        throw new IllegalArgumentException(
            "HKDF-SHA256 output must be within [1, 8160] bytes"
        );
    }
}
```

This is a **helper method** to place inside an application class, not a standalone program. `HKDFParameterSpec.Builder.thenExpand(info, length)` checks `length > 0` when building the spec. **However, the hash-dependent upper bound is checked by the provider at derive time.** Validate early per your application contract **and** still handle `InvalidAlgorithmParameterException` from the provider.

| HKDF HMAC | `HashLen` | RFC Limit `255 × HashLen` |
| --- | ---: | ---: |
| `HKDF-SHA256` | 32 bytes | **8,160 bytes** |
| `HKDF-SHA384` | 48 bytes | **12,240 bytes** |
| `HKDF-SHA512` | 64 bytes | **16,320 bytes** |

This is the **output cap for a single HKDF-Expand call**, not an entropy budget "created" from the input. Requesting more bytes does not strengthen a weak IKM.

### 4.3. `null` and Empty Arrays Do Not Mean the Same Thing

| Case | API / Standard Behavior |
| --- | --- |
| `addIKM((byte[]) null)` | **`NullPointerException`** |
| `addSalt((byte[]) null)` | **`NullPointerException`** |
| `addIKM(new byte[0])` | Empty IKM segment is **ignored** by the builder |
| `addSalt(new byte[0])` | Empty salt segment is **ignored**; can represent an RFC empty salt |
| `thenExpand(null, L)` | Optional `info`: provider treats as **empty info** |
| `thenExpand(info, 0)` or `length < 0` | **`IllegalArgumentException`** immediately on spec construction |
| `expandOnly(null, info, L)` | **`NullPointerException`** due to missing PRK |
| `deriveData(null)` | **`NullPointerException`** |

That the Javadoc permits an **empty IKM** at the API level **does not make it safe for real protocols**. Applications should reject empty IKM explicitly when protocol/key policy requires high-entropy keying material.

### 4.4. Keeping Input Data Stable

When `byte[]` is passed to `HKDFParameterSpec.Builder.addIKM`/`addSalt`, the JDK wraps it in a `SecretKeySpec`, which **copies the contents**. `info` is also cloned when constructing the spec. This prevents a caller from mutating arrays after spec construction and altering derivation behavior.

However, API cloning does not mean secrets are wiped everywhere in the JVM. Those copies remain sensitive; never place them into `toString()`, logs, custom stack traces, or CI artifacts. For HSM-backed designs, prefer non-extractable `SecretKey` handles when supported by the provider.

## 5. Handling Exceptions According to Where They Occur

A KDF flow can fail **before derivation** (e.g., zero length) or **during provider selection/derivation** (e.g., length exceeding algorithm limit). Keep these two categories distinct.

| Failure Site | Exception | Typical Cause | Resolution |
| --- | --- | --- | --- |
| `KDF.getInstance("...")` | `NoSuchAlgorithmException` | No provider supports the KDF algorithm | Report incompatible configuration/crypto capability; never silently downgrade |
| `KDF.getInstance(..., "provider")` | `NoSuchProviderException` | Provider name is not registered | Verify providers/JDK runtime |
| `HKDFParameterSpec.Builder.addIKM/addSalt` | `NullPointerException` | Byte array/`SecretKey` is `null` | Fix upstream data or return an appropriate input error |
| `thenExpand(..., L)` | `IllegalArgumentException` | `L <= 0` | Validate `L` at the application boundary |
| `expandOnly(null, ...)` | `NullPointerException` | Missing PRK | Require a valid PRK |
| `deriveData(spec)` | `InvalidAlgorithmParameterException` | `L > 255 × HashLen`, too-short PRK, or spec incompatible with algorithm | Reject input configuration; never retry with another key/salt to "recover" |
| `deriveData(spec)` | `UnsupportedOperationException` | Provider does not allow raw byte extraction | Switch to `deriveKey` if consistent with non-extractable policy |
| `deriveKey(alg, spec)` | `NoSuchAlgorithmException` | Empty/invalid **target key algorithm** name | Use standard key names like `AES` and check application config |
| `deriveKey(alg, spec)` | `InvalidAlgorithmParameterException` | Invalid spec or alg/spec combination | Reject configuration and log non-secret diagnostics |
| `deriveKey(null, spec)` or `deriveData(null)` | `NullPointerException` | Programming/boundary error | Never substitute empty bytes or a default key |

**Do not rely solely on exception subtypes to classify malicious user data:** when a specific provider is misconfigured or hardware returns an error, the operational root cause may differ. Log at most **the operation, KDF algorithm name, intended length, categorized error code, and provider after selection**; **never log IKM, sensitive salt, PRK, OKM, or AES keys**.

### 5.1. Example of Intentional Error Handling

```java
// Illustrative method, placed inside a class with relevant imports.
static SecretKey deriveAesKey(byte[] ikm, byte[] salt, byte[] info)
        throws java.security.GeneralSecurityException {
    java.util.Objects.requireNonNull(ikm, "ikm");
    java.util.Objects.requireNonNull(salt, "salt");
    java.util.Objects.requireNonNull(info, "info");
    if (ikm.length == 0) {
        throw new IllegalArgumentException("IKM must not be empty");
    }

    int keyLength = 32; // 32 bytes = AES-256
    var spec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, keyLength);
    KDF kdf = KDF.getInstance("HKDF-SHA256");
    return kdf.deriveKey("AES", spec);
}
```

At the call site, distinguish:

```java
// Illustrative snippet, not a full program.
try {
    SecretKey aesKey = deriveAesKey(ikm, salt, info);
    // Use aesKey with configured Cipher, valid IV/nonce...
} catch (IllegalArgumentException | NullPointerException e) {
    // Input validation or programming bug: return appropriate error code.
    // Do not print full messages that could expose sensitive data.
    throw e;
} catch (java.security.GeneralSecurityException e) {
    // Algorithm/provider/crypto parameter error: fail closed.
    // Log a safe error code and alert operations; NEVER fall back to weak HKDF.
    throw e;
}
```

**In production APIs**, the error boundary should map checked exceptions to appropriate business/configuration errors without exposing internal details externally. The snippet above rethrows intentionally so causes are not hidden.

## 6. Independent Test Vectors per RFC 5869

A **test vector** is a set of **known input/output pairs** published in a specification. For HKDF, verifying **both PRK and OKM** is much more important than merely checking "does the output have the right length."

Checking only `okm.length == L` lets bugs such as **swapped salt/info, wrong UTF-8 encoding, bit-vs-byte confusion, using HMAC-SHA512 instead of SHA256, or skipping Extract** pass unnoticed.

### 6.1. Test Case 1 (RFC 5869 Appendix A.1)

| Field | Data |
| --- | --- |
| Hash | **SHA-256** |
| IKM | 22 consecutive bytes of `0b` |
| Salt (hex) | `000102030405060708090a0b0c` |
| Info (hex) | `f0f1f2f3f4f5f6f7f8f9` |
| L | **42 bytes** |
| PRK (hex) | `077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5` |
| OKM (hex) | `3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865` |

### 6.2. Test Cases 2 and 3

**Appendix A.2:** IKM, salt, and info are each **80 bytes**, `L = 82`. This is a great test for catching input-truncation bugs or hardcoded single-block lengths.

**Appendix A.3:** IKM remains **22 bytes of `0b`**, while **salt and info are both empty**, `L = 42`. Standard outputs:

```text
PRK = 19ef24a32c717b167f33a91d6f648bdf96596776afdb6377ac434c1c293ccb04
OKM = 8da4e775a563c18f715f802a063c5a31b8a11f5c5ee1879ec3454e5f3c738d2d9d201395faa4b61a96c8
```

**Very important:** "empty salt" in the RFC **does not mean passing `null` to `addSalt`**; omit `addSalt` or pass `new byte[0]`. Empty `info` can pass `new byte[0]`. Test vector comparisons must check **bytes**, not the string representation of a `SecretKey`.

## 7. Complete Test Program on JDK 25+

Create **`HkdfRfcVectors.java`**. The program runs the first three **SHA-256** test vectors of RFC 5869, verifying Extract, Extract-then-Expand, and Expand-only outputs.

```java
import java.security.GeneralSecurityException;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class HkdfRfcVectors {
    private static final HexFormat HEX = HexFormat.of();

    record VectorCase(
        String name,
        String ikmHex,
        String saltHex,
        String infoHex,
        int length,
        String expectedPrkHex,
        String expectedOkmHex
    ) {}

    static void assertEqual(String label, byte[] expected, byte[] actual) {
        if (!Arrays.equals(expected, actual)) {
            // Never log raw secrets in real applications.
            throw new AssertionError(
                label + " differs from test vector, expected="
                    + expected.length + " bytes, actual="
                    + actual.length + " bytes"
            );
        }
    }

    static void runVector(VectorCase tc)
            throws GeneralSecurityException {
        byte[] ikm = HEX.parseHex(tc.ikmHex());
        byte[] salt = HEX.parseHex(tc.saltHex());
        byte[] info = HEX.parseHex(tc.infoHex());

        // Since JDK 25, this API is standard; no --enable-preview required.
        KDF kdf = KDF.getInstance("HKDF-SHA256");

        byte[] prk = kdf.deriveData(
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .extractOnly()
        );
        assertEqual(
            tc.name() + " PRK",
            HEX.parseHex(tc.expectedPrkHex()),
            prk
        );

        byte[] okm = kdf.deriveData(
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, tc.length())
        );
        assertEqual(
            tc.name() + " OKM",
            HEX.parseHex(tc.expectedOkmHex()),
            okm
        );

        // Separate Expand from the PRK obtained in the Extract step.
        byte[] expanded = kdf.deriveData(
            HKDFParameterSpec.expandOnly(
                new SecretKeySpec(prk, "HKDF"),
                info,
                tc.length()
            )
        );
        assertEqual(tc.name() + " Expand-only", okm, expanded);

        System.out.println("PASS " + tc.name());
        // In production code, apply a secret-lifecycle management policy.
        Arrays.fill(ikm, (byte) 0);
        Arrays.fill(prk, (byte) 0);
        Arrays.fill(okm, (byte) 0);
        Arrays.fill(expanded, (byte) 0);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        runVector(new VectorCase(
            "RFC 5869 A.1",
            "0b".repeat(22),
            "000102030405060708090a0b0c",
            "f0f1f2f3f4f5f6f7f8f9",
            42,
            "077709362c2e32df0ddc3f0dc47bba63"
                + "90b6c73bb50f9c3122ec844ad7c2b3e5",
            "3cb25f25faacd57a90434f64d0362f2a"
                + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
                + "34007208d5b887185865"
        ));

        runVector(new VectorCase(
            "RFC 5869 A.2",
            "000102030405060708090a0b0c0d0e0f"
                + "101112131415161718191a1b1c1d1e1f"
                + "202122232425262728292a2b2c2d2e2f"
                + "303132333435363738393a3b3c3d3e3f"
                + "404142434445464748494a4b4c4d4e4f",
            "606162636465666768696a6b6c6d6e6f"
                + "707172737475767778797a7b7c7d7e7f"
                + "808182838485868788898a8b8c8d8e8f"
                + "909192939495969798999a9b9c9d9e9f"
                + "a0a1a2a3a4a5a6a7a8a9aaabacadaeaf",
            "b0b1b2b3b4b5b6b7b8b9babbbcbdbebf"
                + "c0c1c2c3c4c5c6c7c8c9cacbcccdcecf"
                + "d0d1d2d3d4d5d6d7d8d9dadbdcdddedf"
                + "e0e1e2e3e4e5e6e7e8e9eaebecedeeef"
                + "f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff",
            82,
            "06a6b88c5853361a06104c9ceb35b45c"
                + "ef760014904671014a193f40c15fc244",
            "b11e398dc80327a1c8e7f78c596a4934"
                + "4f012eda2d4efad8a050cc4c19afa97c"
                + "59045a99cac7827271cb41c65e590e09"
                + "da3275600c2f09b8367793a9aca3db71"
                + "cc30c58179ec3e87c14c01d5c1f3434f"
                + "1d87"
        ));

        runVector(new VectorCase(
            "RFC 5869 A.3",
            "0b".repeat(22),
            "",                // empty salt
            "",                // empty info
            42,
            "19ef24a32c717b167f33a91d6f648bdf"
                + "96596776afdb6377ac434c1c293ccb04",
            "8da4e775a563c18f715f802a063c5a31"
                + "b8a11f5c5ee1879ec3454e5f3c738d2d"
                + "9d201395faa4b61a96c8"
        ));

        System.out.println("All RFC 5869 SHA-256 vectors passed");
    }
}
```

Compile and run with **JDK 25 or newer**:

```bash
java --version
javac HkdfRfcVectors.java
java HkdfRfcVectors
```

Expected output:

```text
PASS RFC 5869 A.1
PASS RFC 5869 A.2
PASS RFC 5869 A.3
All RFC 5869 SHA-256 vectors passed
```

**Why is this test trustworthy?** The expected bytes come from **RFC 5869**, not computed by the API under test. Comparing PRK and OKM catches distinct bugs in the two phases; comparing against Expand-only confirms step separation. For public test vector values, `Arrays.equals` suffices to assert correctness. When comparing **two secrets** in protocol code, consider `MessageDigest.isEqual` and a proper timing-attack mitigation strategy rather than arbitrary `String.equals`.

Calling `Arrays.fill` in the demo shortens the lifetime of some byte arrays, but **does not guarantee wiping every copy** inside providers/the JVM. Do not treat it as absolute secure memory erasure.

## 8. Negative Testing: Right Exception, Right Phase

Do not test only happy paths. A strong suite intentionally supplies invalid parameters to verify the API **rejects** them per contract.

Create **`HkdfNegativeTests.java`**:

```java
import java.security.InvalidAlgorithmParameterException;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class HkdfNegativeTests {
    @FunctionalInterface
    interface CheckedAction {
        void run() throws Exception;
    }

    static void expect(
            String label,
            Class<? extends Throwable> expected,
            CheckedAction action) throws Exception {
        try {
            action.run();
        } catch (Throwable e) {
            if (expected.isInstance(e)) {
                System.out.println("PASS " + label);
                return;
            }
            throw new AssertionError(label + ": wrong exception", e);
        }
        throw new AssertionError(label + ": did not throw exception");
    }

    public static void main(String[] args) throws Exception {
        var ikm = HexFormat.of().parseHex("0b".repeat(22));
        var kdf = KDF.getInstance("HKDF-SHA256");

        expect("L=0 at builder", IllegalArgumentException.class,
            () -> HKDFParameterSpec.ofExtract()
                .addIKM(ikm).thenExpand(new byte[0], 0));

        expect("null IKM", NullPointerException.class,
            () -> HKDFParameterSpec.ofExtract()
                .addIKM((byte[]) null));

        expect("null salt", NullPointerException.class,
            () -> HKDFParameterSpec.ofExtract()
                .addSalt((byte[]) null));

        expect("L=8161 at provider",
            InvalidAlgorithmParameterException.class,
            () -> kdf.deriveData(HKDFParameterSpec.ofExtract()
                .addIKM(ikm).thenExpand(new byte[0], 8161)));

        expect("short PRK at provider",
            InvalidAlgorithmParameterException.class,
            () -> kdf.deriveData(HKDFParameterSpec.expandOnly(
                new SecretKeySpec(new byte[16], "HKDF"),
                new byte[0], 32)));

        expect("unsupported KDF", NoSuchAlgorithmException.class,
            () -> KDF.getInstance("HKDF-NONEXISTENT"));

        expect("empty target algorithm", NoSuchAlgorithmException.class,
            () -> kdf.deriveKey("", HKDFParameterSpec.ofExtract()
                .addIKM(ikm).thenExpand(new byte[0], 16)));

        expect("null spec", NullPointerException.class,
            () -> kdf.deriveData(null));

        System.out.println("All negative tests passed");
    }
}
```

Run:

```bash
javac HkdfNegativeTests.java
java HkdfNegativeTests
```

The cases above have been verified against the standard API on **OpenJDK 25.0.1**. In principle, `IllegalArgumentException` occurs when building the spec with `L <= 0`, whereas requesting `L = 8161` still builds a spec and is **rejected by the provider at derive time**. **Do not write tests requiring every third-party provider to emit identical exception message text**: assert the **contracted exception type**, and inspect logs/causes during investigation.

**Do not write tests expecting another provider to throw `UnsupportedOperationException` on raw extraction** unless you actually have a non-extractable key device or a provider supporting that case. Javadoc guarantees that exception **may occur**, not that `SunJCE` throws it on every operation.

## 9. Deriving an AES Key in an Application: Safer Example

RFC A.1 uses `L=42` to test the algorithm, which is **not an AES configuration**. When an application needs a 256-bit AES key from strong IKM, choose `L = 32` and a meaningful `info` label.

Create **`HkdfAesKey.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HkdfAesKey {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        // Demo: generate random root keying material with sufficient entropy.
        // Production may use a shared secret from a key-exchange protocol.
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        random.nextBytes(ikm);
        random.nextBytes(salt);

        byte[] info = "my-app:v1:encrypt:aes-256"
            .getBytes(StandardCharsets.UTF_8);

        try {
            var spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);

            SecretKey key = KDF.getInstance("HKDF-SHA256")
                .deriveKey("AES", spec);

            // Print non-secret metadata; NEVER print key.getEncoded().
            System.out.println("Derived key algorithm: " + key.getAlgorithm());
            System.out.println("Requested key length: 256 bits");
        } finally {
            Arrays.fill(ikm, (byte) 0);
        }
    }
}
```

**Additional controls required in production:**

- **Salt and info must remain consistent** across parties using the protocol; do not regenerate a random salt when re-deriving the same key without storing/transmitting the salt per protocol.
- **Never reuse the same key across unrelated purposes.** Give `info` explicit version, role, direction, and purpose labels for domain separation.
- If using `AES-GCM`, you still need a **proper nonce/IV that is never reused under the same key**; HKDF neither allocates nonces nor encrypts data.
- `SecureRandom` here only creates a **demo IKM**. If you already have a session secret from a protocol, use that source instead of replacing it with an arbitrary random value.
- `SecretKey` can be an opaque key; avoid extracting raw bytes unless the protocol or library genuinely requires them.

## 10. Provider Selection and Consistency Across Upgrades

`KDF.getInstance("HKDF-SHA256")` uses the **JCA providers** mechanism. The API implements **delayed provider selection**: when no provider is specified, selection can be deferred until `deriveKey` or `deriveData` is called, allowing selection of a provider that supports the supplied keying material (such as hardware keys).

Per the Javadoc, calling **`getProviderName()`** or **`getParameters()`** **before the first derive** may cause a provider to be chosen early and **locked permanently**; that provider might not support an HSM's non-extractable IKM. Therefore:

1. Instantiate `KDF` by algorithm; let the provider be chosen once the full spec/key material is present unless hard pinning is required.
2. **Do not insist on logging the provider before derive**; if needed for observability, query the name after derivation completes.
3. If the system mandates FIPS/HSM/a specific provider, configure/pin the provider per organizational policy and test it explicitly.
4. **Never assume `KDF` is thread-safe**: Javadoc states methods are not safe for concurrent access by default. Create an instance per thread/task or synchronize per provider contract.
5. Re-run test vectors and non-extractable tests whenever changing **JDK, provider, key hardware, or FIPS mode**.

**JDK 25** added HKDF to **SunPKCS11** in certain configurations; this **does not mean every PKCS#11 token supports the exact mechanism or key material**. Test on actual hardware/providers and never force raw extraction just to "verify" a key designed to be non-extractable.

## 11. Comprehensive CI/CD Testing Strategy

Correct cryptographic code must be verified at **both layers**:

### 11.1. Functional Test Suite

| Category | Check | Expected Result |
| --- | --- | --- |
| **RFC known-answer** | A.1 SHA-256 with non-empty salt/info | PRK/OKM match byte-for-byte |
| **Long data** | A.2 with 80-byte IKM/salt/info | PRK/OKM match RFC |
| **Empty salt/info** | A.3 | PRK/OKM match RFC |
| **Phase separation** | `extractOnly()` then `expandOnly()` | Matches `thenExpand()` |
| **Boundary** | `L=1`, `L=8160` | Exact byte counts on supporting providers |
| **Error boundary** | `L=0`, `L=8161` | Rejected at the right phase with the right exception type |
| **Null/encoding** | `addIKM(null)`, `addSalt(null)`, UTF-8, invalid hex | Never silently substituted with zero/another key |
| **Domain separation** | Same IKM/salt, different `info` | Outputs differ with overwhelming cryptographic probability; verify known values where needed |
| **Provider** | `SunJCE`/HSM/PKCS#11 if deployed | Correct algorithm, extractability, exceptions, and configuration |
| **Security** | Failure tests emit no key bytes to logs/artifacts | Zero secret leakage |

### 11.2. Positive Tests Are Insufficient—Add Negative and Stability Tests

- **Input parser:** if reading hex from test fixtures, `HexFormat.parseHex` must strictly validate every character; invalid hex strings must **fail** the test rather than silently ignoring bad bytes.
- **Provider portability:** the same RFC vector must produce identical bytes, unless the provider **does not support the algorithm**, in which case it must fail explicitly.
- **Regression:** if codec, encoding, or `addIKM`/`addSalt` call order changes, A.1/A.2 tests catch the mismatch.
- **Negative:** assert exact exceptions from builder/provider; never "fix" by silently truncating `L`.
- **Crypto hygiene:** tests never print IKM/PRK/OKM or runtime-generated secrets; public RFC vectors are the only exception for development.
- **Environment separation:** some providers exist only in production deployments; passing on `SunJCE` does not prove hardware provider compatibility.

**A public test vector proves correct algorithm implementation**, but **does not prove the entire protocol is secure**: you still need a threat model, sound IKM source, key lifecycle, nonce policy, and authentication/authorization.

## 12. Common Misconceptions

### "Since `KDF` exists, HKDF can be used directly on passwords"

**False.** HKDF adds no entropy and has no deliberate cost to resist password guessing like a password KDF. Evaluate an appropriate password KDF instead.

### "`L=32` is a 32-bit key"

**False.** `L` is measured in bytes. `32 bytes = 256 bits`.

### "`thenExpand` validates all bounds before returning the spec"

**False.** The builder rejects `L <= 0`, whereas the `255 × HashLen` limit and PRK length may be **checked by the provider during `deriveData/deriveKey`**.

### "Salt and info can be swapped because both are `byte[]`"

**False.** Salt enters **Extract**, while info enters **Expand**. Swapping them may still return a `byte[]` of the right length while **violating the RFC/protocol**.

### "`SecretKey.getEncoded()` always returns data"

**False.** Hardware/non-extractable keys may return `null`; use `deriveKey` and key-protection policies instead of mandating raw byte export.

### "Simply returning 42 bytes passes RFC 5869 A.1"

**False.** You must compare PRK and OKM **byte-for-byte** against the public test vectors.

### "Fall back to a weaker KDF if no provider has `HKDF-SHA256`"

**False.** Never silently switch to `HKDF-SHA1` or another algorithm when a provider is missing. Always **fail closed** and fix the configuration.

### "Logging full exceptions always makes debugging safe"

**Not always.** Some apps embed secret bytes into error messages or request metadata. Log minimal required metadata, protect traces, and scrub secrets from messages and log sinks.

### "JDK 24's API is preview, so KDF cannot be used long-term yet"

**No longer true.** `KDF` was **standardized in Java 25** (JEP 510); when upgrading new applications, prefer the standard API.

## 13. Exercises and Review Questions

1. **Boundary:** For `HKDF-SHA256`, calculate the maximum `L`. Is `L=0` blocked at the builder or the provider? Where does `L=8161` fail?
2. **RFC:** Given 22 bytes of `0b` as IKM, salt `000102...0c`, info `f0f1...f9`, and `L=42`, which values besides length must the test verify?
3. **Salt:** What is the difference between `addSalt((byte[]) null)` and omitting `addSalt`?
4. **API:** Compare `deriveData` and `deriveKey("AES", ...)` for a non-extractable hardware key.
5. **Ordering:** Why shouldn't `getProviderName()` be called before KDF uses an HSM-resident IKM?
6. **Reproducibility:** If both endpoints share IKM and salt but have distinct client/server roles, what must be done with `info` to prevent sharing one key?
7. **Migration:** A Java 24 project uses `javac --enable-preview --release 24` to call `KDF`. On Java 25+, must the flag be kept? Why?
8. **Algorithm errors:** Distinguish `NoSuchAlgorithmException` from `KDF.getInstance("...")` versus `KDF.deriveKey("...", ...)`.
9. **Security:** Why is passing a public known-answer vector still insufficient to conclude an application protects AES keys from exposure?

**Answer hints:** (1) `8160` bytes; builder blocks `0`, provider blocks `8161`; (2) compare **32-byte PRK** and **42-byte OKM**; (3) `null` throws `NullPointerException`, omitted salt is RFC-permitted; (4) `deriveKey` avoids requiring raw extraction; (5) delayed provider selection may lock in too early; (6) domain-separate `info` with role/direction/version labels; (7) no, the API is finalized; (8) missing KDF provider vs. invalid target key name; (9) vectors do not verify secret handling, lifecycle, or protocol security.

## 14. Running per JDK and Official References

### Java 24: Preview API for Historical Reference

If **actually using a JDK 24 compiler/runtime**:

```bash
javac --enable-preview --release 24 HkdfRfcVectors.java
java --enable-preview HkdfRfcVectors

# Or source-file mode:
java --enable-preview --source 24 HkdfRfcVectors.java
```

**Do not use `--enable-preview --release 24` with a JDK 25/26/27 `javac`**: preview flags only support the exact version of the running compiler. On JDK 25+, KDF is a **standard API** and needs no preview flag.

### Java 25 and Later: Standard Code

```bash
java --version
javac HkdfRfcVectors.java HkdfNegativeTests.java HkdfAesKey.java
java HkdfRfcVectors
java HkdfNegativeTests
java HkdfAesKey
```

**Reference sources:**

- [OpenJDK JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): preview status in Java 24.
- [OpenJDK JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): standardized in Java 25 with core API unchanged.
- [Oracle JDK 25 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, exceptions, and delayed provider selection.
- [Oracle JDK 25 — `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) and [`Builder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): parameter creation, `length` validation, and input behavior.
- [Oracle JDK 25 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/25/security/security-developer-guide.html): KDF/HKDF practices and provider framework.
- [Oracle JDK 26 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/KDF.html): confirms standard API continues to apply on newer JDKs.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869.html): algorithm, output limits, and **Appendix A test vectors** (A.1/A.2/A.3).
- [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/): confirms JEP 510 standardized the API unchanged and crypto ecosystem status.

**Remember:** On **JDK 25+**, `javax.crypto.KDF` and `HKDFParameterSpec` are **standard APIs**. To derive HKDF properly, validate **high-entropy inputs, salt/info/byte encoding, output length, and target key**, handle both **builder and provider exceptions**, and verify **PRK and OKM against RFC 5869 test vectors**. Never treat passing tests as an excuse to skip threat modeling, secret lifecycle management, or fail-closed behavior.
