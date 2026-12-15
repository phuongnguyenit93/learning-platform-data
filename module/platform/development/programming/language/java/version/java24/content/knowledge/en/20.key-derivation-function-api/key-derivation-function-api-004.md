# Configuring HKDF Using HKDFParameterSpec with Extract and Expand

> **Chapter:** Key Derivation Function API — **JAVA_VERSION_JAVA24**. This lesson walks through deriving keys from *input keying material* (IKM) with **HKDF**, declaring parameters via `HKDFParameterSpec`, and executing **extract**, **expand**, or **extract-then-expand** through `javax.crypto.KDF`. This is an important cryptographic tool when building protocols and applications on modern JDKs, alongside improvements in Stream Gatherers, the Class-File API, virtual threads, AOT, and post-quantum cryptography.

**Currency Note (November 2026):** In **JDK 24**, **JEP 478 — Key Derivation Function API (Preview)** provided `KDF` and `HKDFParameterSpec` in **preview**: compiling and running required `--enable-preview`. In **JDK 25**, **JEP 510 — Key Derivation Function API** standardized this API **without changing the API surface from the JDK 24 preview**. JDK 26–27 continue to include the methods taught here. Accordingly, for long-lived applications, prefer a maintained JDK 25+ release; exact JDK 24 commands are kept for learning and compatibility testing. This is **not** an incubator API, so do not use `--add-modules`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **IKM**, **salt**, **PRK**, **info**, **OKM**, and **L** in RFC 5869.
2. Explain the two phases **HKDF-Extract** and **HKDF-Expand**, along with output limits.
3. Instantiate `KDF.getInstance("HKDF-SHA256")` and build `HKDFParameterSpec` using `ofExtract()`, `addIKM(...)`, and `addSalt(...)`.
4. Use `extractOnly()`, `expandOnly(prk, info, length)`, and `thenExpand(info, length)` in the right scenarios.
5. Understand the difference between `KDF.deriveData(...)` (byte array) and `KDF.deriveKey("AES", ...)` (`SecretKey`).
6. Derive **purpose-separated** keys using `info` labels and avoid sharing one key across different algorithms.
7. Verify results with the **RFC 5869 A.1 test vector**, checking both PRK and OKM rather than relying on non-reproducible random data.
8. Avoid pitfalls regarding key length, weak passwords, salt, exporting/logging secrets, and provider dependencies.
9. Write compile commands for both JDK 24 preview and finalized JDK 25+.

**Prerequisites:** Basic familiarity with `byte[]`, `SecretKey`, and the Java Cryptography Architecture (JCA); JDK 24 or newer installed. Examples use JDK standard/preview APIs with no external libraries.

## 2. Why Not Use One Secret Directly for Every Purpose?

Suppose after a key exchange, both endpoints share a secret `sharedSecret`. The application needs an **AES-256 key** for encryption and an **HMAC-SHA256 key** to authenticate a separate data stream.

Design to avoid:

~~~text
sharedSecret
    ├── used directly as encryption key
    ├── used directly as authentication key
    └── used directly for a new session/purpose
~~~

The issue is not just byte formatting or length. Every protocol should enforce **key separation / domain separation** to reduce cross-function interference. Moreover, a secret from a key-exchange protocol might not have an ideal byte distribution for direct input into arbitrary algorithms.

**HKDF** (HMAC-based Extract-and-Expand Key Derivation Function, RFC 5869) is designed with two steps: **extract** produces a *pseudorandom key* (PRK) from IKM and salt, and **expand** produces *output keying material* (OKM) of the desired length.

~~~mermaid
flowchart TD
    A["IKM: input secret"] --> C["HKDF-Extract"]
    B["salt: random / protocol-defined<br/>need not be secret"] --> C
    C --> D["PRK: pseudorandom key"]
    D --> E["HKDF-Expand<br/>info = app:v1:aes-gcm"]
    D --> F["HKDF-Expand<br/>info = app:v1:hmac"]
    E --> G["OKM 32 bytes → AES-256 key"]
    F --> H["OKM 32 bytes → HMAC-SHA256 key"]
~~~

**Critical limitation:** HKDF **adds no extra entropy** to weak IKM. Never use a user password like `"123456"` as IKM and assume the derived key is strong; passwords require an appropriate **password-based KDF** such as Argon2id/scrypt/PBKDF2 per policy, with salt and brute-force resistance parameters. HKDF processes **keying material with sufficient entropy** and does not replace an authentication mechanism.

## 3. HKDF Parameters per RFC 5869

### 3.1. Extract

~~~text
HKDF-Extract(salt, IKM) -> PRK

PRK = HMAC-Hash(key = salt, message = IKM)
~~~

| Parameter | Meaning and Notes |
|---|---|
| **IKM** | *Input keying material*: source key material from key exchange, KEM, a random secret key, or a well-defined design source. Must be protected. |
| **salt** | Auxiliary value for the extract step; typically **non-secret**. Should be independent/chosen per protocol. If omitted, RFC specifies a default of `HashLen` zero bytes; this does not mean omitting salt is optimal. |
| **Hash** | Underlying HMAC hash, e.g., SHA-256. |
| **PRK** | *Pseudorandom key*, the extract output of exact length `HashLen` bytes. This is a **cryptographic secret**; do not log or transmit it carelessly. |

For example, with **HKDF-SHA256**, PRK is **32 bytes**. A random 16- or 32-byte salt often works well for self-designed example apps, but you must follow the **actual protocol** if implementing TLS/HPKE or an interoperable format.

### 3.2. Expand

~~~text
HKDF-Expand(PRK, info, L) -> OKM
~~~

| Parameter | Meaning and Notes |
|---|---|
| **PRK** | `SecretKey` input to the expand step, ideally the PRK from extract; RFC requires at least `HashLen` bytes. |
| **info** | Byte sequence describing **context/purpose/version/direction**. Usually non-secret, but must be consistently defined across the protocol. |
| **L** | **Number of bytes** of OKM to produce, **not bits**. |
| **OKM** | *Output keying material*: `L` bytes long, then used for its designated purpose. |

RFC 5869 limits `L <= 255 × HashLen`. With SHA-256, `HashLen = 32` bytes so the maximum is **8160 bytes**; with SHA-384 it is **12240 bytes**, and SHA-512 is **16320 bytes**. `HKDFParameterSpec` also requires `L > 0`.

In many applications, you only need an **AES-256 key**: `L = 32` **bytes**. Calling `thenExpand(info, 256)` intending "256 bits" is a bug: it requests **256 bytes**.

### 3.3. Combining Both Steps

**Extract-then-Expand** is the most convenient form when you already have IKM and want a derived key immediately:

~~~text
IKM + salt
   ↓ extract
PRK
   ↓ expand(info, L)
OKM
~~~

When **multiple keys from the same IKM + salt** are needed, you can extract once and expand multiple times with different `info` values. This makes purpose separation explicit.

## 4. Java API: What Roles Do `KDF` and `HKDFParameterSpec` Play?

Primary classes:

~~~java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;
import java.security.spec.AlgorithmParameterSpec;
~~~

| API | Role |
|---|---|
| `KDF.getInstance("HKDF-SHA256")` | Selects a KDF implementation via JCA's provider mechanism. |
| `HKDFParameterSpec.ofExtract()` | Creates a new builder for extract or extract-then-expand. |
| `Builder.addIKM(byte[] / SecretKey)` | Adds IKM; may be called multiple times. |
| `Builder.addSalt(byte[] / SecretKey)` | Adds salt; may be called multiple times. |
| `Builder.extractOnly()` | Finalizes an **extract-only** parameter spec. |
| `Builder.thenExpand(info, L)` | Finalizes an **extract-then-expand** parameter spec. |
| `HKDFParameterSpec.expandOnly(prk, info, L)` | Creates an **expand-only** parameter spec from an existing `SecretKey` PRK. |
| `KDF.deriveData(spec)` | Returns keying material as raw `byte[]`. |
| `KDF.deriveKey(algorithm, spec)` | Returns a `SecretKey` tagged with the requested algorithm name, e.g., `"AES"`. |

### Three Concrete Configuration Forms

~~~java
// Assuming byte[] ikm, salt, info and SecretKey prk already exist.
HKDFParameterSpec.Extract extract =
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .extractOnly();

HKDFParameterSpec.Expand expand =
        HKDFParameterSpec.expandOnly(prk, info, 32);

HKDFParameterSpec.ExtractThenExpand combined =
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);
~~~

This snippet illustrates code **inside a method that already has input variables**, not a standalone program. `extractOnly()` and `thenExpand()` **finish the builder** by returning an immutable configuration. There is no `HKDFParameterSpec.ofExpand()` method in JDK 24/25; use **`expandOnly(...)`**.

**Do not confuse configuration with execution:** Building an `HKDFParameterSpec` **does not derive a key**. Only when `kdf.deriveData(spec)` or `kdf.deriveKey(..., spec)` is called does the provider's implementation run the cryptographic computation.

## 5. Getting Started with JDK 24 Preview and Standard Java 25+

Check compiler/runtime:

~~~shell
java --version
javac --version
~~~

**JDK 24 — preview feature (JEP 478):**

~~~shell
javac --enable-preview --release 24 HKDFQuickstart.java
java --enable-preview HKDFQuickstart
~~~

You can use source-file launch mode:

~~~shell
java --enable-preview --source 24 HKDFQuickstart.java
~~~

**JDK 25/26/27 — standardized API (JEP 510):**

~~~shell
javac HKDFQuickstart.java
java HKDFQuickstart
~~~

Do not add `--enable-preview` solely to use `javax.crypto.KDF` on JDK 25+. If the project uses **other preview features**, evaluate their flags separately. In Maven/Gradle, configure compiler, toolchain, and runtime consistently; enabling preview on only one side is insufficient on Java 24.

**Note on Javadoc:** In JDK 25, `Since: 25` documents when the **API was standardized**. It does not negate its prior **preview in JDK 24**. Never copy JDK 24 instructions to conclude Java 27 still needs preview.

## 6. Complete Example: Extract-then-Expand Creating an AES-256 Key

Create **`HKDFQuickstart.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.security.spec.AlgorithmParameterSpec;
import java.util.Arrays;

import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HKDFQuickstart {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        // DEMO: simulate 32 bytes of high-entropy IKM.
        // In a real protocol, IKM may come from KEM/KeyAgreement.
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        random.nextBytes(ikm);
        random.nextBytes(salt);

        // Purpose label: fixed, versioned, and consistently UTF-8 encoded.
        byte[] info = "demo:v1:client:aes-256-gcm"
                .getBytes(StandardCharsets.UTF_8);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        AlgorithmParameterSpec parameters = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32); // 32 BYTES = 256 bits.

        SecretKey aesKey = hkdf.deriveKey("AES", parameters);

        System.out.println("Algorithm: " + aesKey.getAlgorithm());
        System.out.println("HKDF-SHA256: derived an AES-256 key");
        // Do not print aesKey.getEncoded() or full IKM/salt to logs.

        // Best effort: clear input buffers owned by the program.
        Arrays.fill(ikm, (byte) 0);
        Arrays.fill(salt, (byte) 0);
    }
}
~~~

Expected output:

~~~text
Algorithm: AES
HKDF-SHA256: derived an AES-256 key
~~~

### How Does Each Part Work?

1. `SecureRandom` creates fresh IKM and salt. This **only simulates** input material for a standalone demo; in a real connection, both endpoints must share the exact same key material, salt, info, and algorithm per protocol.
2. `KDF.getInstance("HKDF-SHA256")` selects HMAC-SHA256 KDF.
3. `ofExtract().addIKM(ikm).addSalt(salt)` describes the extract phase.
4. `thenExpand(info, 32)` attaches the expand phase, requesting 32 bytes of output.
5. `deriveKey("AES", parameters)` returns a `SecretKey` for use with AES; the name `"AES"` **does not mean the program has encrypted any data**.
6. `Arrays.fill` wipes arrays directly owned by the program on a **best-effort** basis. The API/provider may have made internal copies, and Java does not guarantee wiping every copy from memory; follow your system's secret-handling policy.

**Security limitation:** Deriving a key does not generate an IV/nonce for AES-GCM. When encrypting with this key, each encryption requires a nonce following the **no-repeat per key** rule, and the protocol must properly identify direction and session.

## 7. Separating the Two Phases: Extract-only Then Expand-only

This pattern is important when **one PRK is used to derive multiple keys** under distinct `info` labels. Create **`HKDFKeySchedule.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HKDFKeySchedule {
    private static byte[] label(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        SecureRandom random = new SecureRandom();
        random.nextBytes(ikm);
        random.nextBytes(salt);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        // Step 1: HKDF-Extract: produce 32-byte PRK.
        SecretKey prk = hkdf.deriveKey(
                "HmacSHA256",
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .extractOnly());

        // Step 2a: HKDF-Expand with encryption label.
        SecretKey aes = hkdf.deriveKey(
                "AES",
                HKDFParameterSpec.expandOnly(
                        prk, label("demo:v1:client:aes-gcm"), 32));

        // Step 2b: HKDF-Expand with a different authentication label.
        SecretKey hmac = hkdf.deriveKey(
                "HmacSHA256",
                HKDFParameterSpec.expandOnly(
                        prk, label("demo:v1:client:auth"), 32));

        System.out.println("PRK: " + prk.getAlgorithm());
        System.out.println("Encryption key: " + aes.getAlgorithm());
        System.out.println("Authentication key: " + hmac.getAlgorithm());
        System.out.println("Done, without exporting raw key bytes");

        Arrays.fill(ikm, (byte) 0);
        Arrays.fill(salt, (byte) 0);
    }
}
~~~

Result:

~~~text
PRK: HmacSHA256
Encryption key: AES
Authentication key: HmacSHA256
Done, without exporting raw key bytes
~~~

**Why use `deriveKey("HmacSHA256", extractSpec)` for PRK?** The extract output is HMAC keying material of length `HashLen`. Setting algorithm name `"HmacSHA256"` on the `SecretKey` describes the PRK in this example; `HKDFParameterSpec.expandOnly(...)` accepts it as a `SecretKey` PRK. When working with HSM/non-extractable keys, ensure the **provider supports** the non-exporting path and can consume that exact PRK object.

### How Do the Three Configurations Differ?

| Configuration | Operation Performed | Primary Inputs | Output |
|---|---|---|---|
| `ofExtract()...extractOnly()` | **Extract** only | `IKM, salt` | PRK of length `HashLen` |
| `expandOnly(prk, info, L)` | **Expand** only | `PRK, info, L` | OKM of length `L` |
| `ofExtract()...thenExpand(info, L)` | **Extract then Expand** | `IKM, salt, info, L` | OKM of length `L` |

**Never skip extract arbitrarily** unless the IKM is already a PRK or specified by the protocol as a suitable pseudorandom key. Calling `expandOnly` directly on weak/non-conforming `IKM` can weaken security guarantees.

## 8. Standard Test Suite RFC 5869 A.1 for HKDF-SHA256

A demo using `SecureRandom` generates a new key on every run, so it cannot verify **cryptographic correctness**. RFC 5869, Appendix A.1 provides a **public test vector**:

| Field | Value |
|---|---|
| Hash | SHA-256 |
| IKM | `0b` repeated **22 bytes** |
| salt | `000102030405060708090a0b0c` |
| info | `f0f1f2f3f4f5f6f7f8f9` |
| L | `42 bytes` |
| PRK | `077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5` |
| OKM | `3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865` |

These strings are **public test data**, not production secrets. Create **`HKDFRfc5869Test.java`**:

~~~java
import java.security.spec.AlgorithmParameterSpec;
import java.util.Arrays;
import java.util.HexFormat;

import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class HKDFRfc5869Test {
    public static void main(String[] args) throws Exception {
        HexFormat hex = HexFormat.of();

        byte[] ikm = hex.parseHex("0b".repeat(22));
        byte[] salt = hex.parseHex("000102030405060708090a0b0c");
        byte[] info = hex.parseHex("f0f1f2f3f4f5f6f7f8f9");

        byte[] expectedPrk = hex.parseHex(
                "077709362c2e32df0ddc3f0dc47bba63"
              + "90b6c73bb50f9c3122ec844ad7c2b3e5");

        byte[] expectedOkm = hex.parseHex(
                "3cb25f25faacd57a90434f64d0362f2a"
              + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
              + "34007208d5b887185865");

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        // 1. Extract-only → PRK.
        AlgorithmParameterSpec extract = HKDFParameterSpec.ofExtract()
                .addIKM(ikm).addSalt(salt).extractOnly();
        byte[] prk = hkdf.deriveData(extract);

        // 2. Expand-only from the PRK above.
        AlgorithmParameterSpec expand = HKDFParameterSpec.expandOnly(
                new SecretKeySpec(prk, "HmacSHA256"), info, 42);
        byte[] okmFromSteps = hkdf.deriveData(expand);

        // 3. Extract-then-expand in one call.
        AlgorithmParameterSpec combined = HKDFParameterSpec.ofExtract()
                .addIKM(ikm).addSalt(salt)
                .thenExpand(info, 42);
        byte[] okmCombined = hkdf.deriveData(combined);

        if (!Arrays.equals(expectedPrk, prk)) {
            throw new AssertionError("RFC 5869 PRK mismatch");
        }
        if (!Arrays.equals(expectedOkm, okmFromSteps)) {
            throw new AssertionError("RFC 5869 expand-only mismatch");
        }
        if (!Arrays.equals(expectedOkm, okmCombined)) {
            throw new AssertionError("RFC 5869 combined mismatch");
        }

        System.out.println("RFC 5869 A.1: PASS");
        System.out.println("PRK: 32 bytes; OKM: 42 bytes");

        // These bytes are public test vectors.
        Arrays.fill(prk, (byte) 0);
        Arrays.fill(okmFromSteps, (byte) 0);
        Arrays.fill(okmCombined, (byte) 0);
    }
}
~~~

Run on JDK 24:

~~~shell
javac --enable-preview --release 24 HKDFRfc5869Test.java
java --enable-preview HKDFRfc5869Test
~~~

Run on JDK 25+:

~~~shell
javac HKDFRfc5869Test.java
java HKDFRfc5869Test
~~~

Expected result:

~~~text
RFC 5869 A.1: PASS
PRK: 32 bytes; OKM: 42 bytes
~~~

**Significance of this test:** It checks both PRK and OKM, covering both the **two-step** and **combined** call paths. If the test fails, verify exact hex inputs, the byte count `L`, the hash name, and provider capabilities; never "adjust the expected hex to match the implementation."

## 9. `addIKM(...)` and `addSalt(...)` Can Be Called Multiple Times

Some protocols must combine pieces of keying material from different sources, such as a prefix/label plus a secret from a security device. `HKDFParameterSpec.Builder` supports supplying input parts as `byte[]` or `SecretKey`:

~~~java
// Illustrative snippet: byte[] prefix, ikmPart, salt, info already exist.
HKDFParameterSpec.ExtractThenExpand spec = HKDFParameterSpec.ofExtract()
        .addIKM(prefix)
        .addIKM(ikmPart)
        .addSalt(salt)
        .thenExpand(info, 32);
~~~

The Javadoc states that IKM values are **processed in the order added** and the implementation concatenates them into a single logical extract input. Likewise, `addSalt` may be called multiple times. A `byte[]` passed to the builder is converted into a `SecretKeySpec` with its data copied; empty arrays are ignored.

This is useful when part of the IKM is **non-exportable** from an HSM and represented as a `SecretKey`. However, whether this actually works depends on **provider support for that key**; there is no guarantee that every HSM/provider supports every combination.

### Be Careful with Multi-Part Concatenation

`addIKM(partA).addIKM(partB)` concatenates without inserting a delimiter. If two different pairings produce the exact same byte sequence, the outputs match. When designing a custom protocol, use a **structured format with explicit lengths**, such as length-prefixing and domain separators, rather than concatenating variable-length fields arbitrarily. In TLS/HPKE, follow **the exact encoding and labels specified by the protocol standard** rather than guessing.

**There is no need to call `addSalt` when a protocol specifies salt is omitted**, though you should not assume omitting salt is always as secure as an independent salt per the RFC. When salt is omitted, the API standardizes handling per the RFC contract.

## 10. `info`: Separating Keys by Role and Purpose

Suppose the same IKM and salt are used to generate two 32-byte keys:

~~~java
// Runs inside a method that already has KDF hkdf and SecretKey prk:
byte[] clientInfo =
        "protocol:v1:client-to-server:aes-256-gcm"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

byte[] serverInfo =
        "protocol:v1:server-to-client:aes-256-gcm"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

SecretKey clientKey = hkdf.deriveKey("AES",
        HKDFParameterSpec.expandOnly(prk, clientInfo, 32));

SecretKey serverKey = hkdf.deriveKey("AES",
        HKDFParameterSpec.expandOnly(prk, serverInfo, 32));
~~~

Each `info` represents a distinct purpose/direction, so from the same PRK the output keys are derived under separate contexts.

| Context | Example `info` | Meaning |
|---|---|---|
| Client → server direction | `protocol:v1:c2s:aes-gcm` | Separates client sending key. |
| Server → client direction | `protocol:v1:s2c:aes-gcm` | Separates server sending key. |
| HMAC | `protocol:v1:auth:hmac-sha256` | Avoids sharing the AES key for HMAC computation. |
| New version | `protocol:v2:...` | Separates keys across versions when required by protocol design. |

**Both sides must use the exact same `info` encoding**. Changing casing, delimiters, or character encoding yields different bytes. Prefer a versioned structure with a fixed charset/serialization.

**Never use `info` in place of salt.** Salt belongs to the **extract** phase, while `info` belongs to **expand**. Their roles are distinct. `info` is also **not an IV/nonce** and does not keep AES-GCM safe if a nonce is reused.

## 11. Selecting Algorithm and Output Length

Standard HKDF algorithm names provided by the JDK via JCA:

| KDF Algorithm | Underlying HMAC | `HashLen` | `L` Limit |
|---|---|---:|---:|
| `HKDF-SHA256` | HMAC-SHA256 | 32 bytes | 8160 bytes |
| `HKDF-SHA384` | HMAC-SHA384 | 48 bytes | 12240 bytes |
| `HKDF-SHA512` | HMAC-SHA512 | 64 bytes | 16320 bytes |

Do not pick SHA-512 simply because "the output key should be 512 bits": **the hash used for extract/expand** and **the target key length** are independent parameters. For example, `HKDF-SHA256` can still derive 32 bytes for AES-256 or 16 bytes for AES-128.

**When choosing `L`:** It must match the target algorithm. AES generally needs 16/24/32 bytes; HMAC-SHA256 can use a 32-byte key depending on the protocol. `deriveKey("AES", ...)` sets the algorithm name on `SecretKey` and does not alter `L`. If you request `L=31` for AES, a provider might build the key object, only for `Cipher` to reject it because it is not a valid AES key length.

### How the API Handles Length Errors

- `L <= 0`: HKDF factories/builders throw `IllegalArgumentException` for invalid length.
- `L > 255 × HashLen`: the HKDF implementation must reject it (typically during derivation) per the RFC rule.
- `expandOnly(prk, ...)` with a PRK that is too short (less than `HashLen`): rejected by the HKDF implementation.
- `info == null`: treated by the API as empty context information, though an explicit `byte[]` should be used when the protocol requires domain separation.

Do not rely on a single exception type for **every** configuration error: failures may occur either at spec creation or when `KDF.deriveKey/deriveData` delegates to the provider.

## 12. `deriveKey` vs. `deriveData`: Security Choices

### When to Use `deriveKey`?

~~~java
SecretKey aes = KDF.getInstance("HKDF-SHA256")
        .deriveKey("AES",
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 32));
~~~

Prefer `SecretKey` when the output is consumed directly by `Cipher`/`Mac`/a provider. It keeps logic centered on the key object; on some providers, the key material may not even exist in an easily exportable byte form.

**Do not misunderstand:** `SecretKey` by itself **does not guarantee the key stays in an HSM**, does not guarantee zeroization, and does not generate IVs/nonces. Those properties come from the provider, key type, and application design.

### When to Use `deriveData`?

~~~java
byte[] okm = KDF.getInstance("HKDF-SHA256")
        .deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 32));
~~~

`deriveData` fits when a raw byte array is explicitly required, or when verifying RFC test vectors. However, **raw key bytes become the application's responsibility to protect**: minimize copying, do not log them, do not store secrets in `String`, shorten memory retention, and wipe clearable buffers after use. In practice, the JVM does not promise that `Arrays.fill` erases every copy in memory.

**Never export keys just for debugging.** Printing `HexFormat.of().formatHex(okm)` can be convenient when testing public vectors, but must never be used on production IKM/PRK/OKM.

## 13. Security When Applying HKDF in Production

### 13.1. IKM Must Be Strong Enough

HKDF cannot turn weak passwords into high-entropy secrets. Proper IKM sources include:

- A shared secret from **KeyAgreement/KEM** authenticated and specified by the protocol.
- A random key generated by `SecureRandom`/HSM with appropriate entropy.
- A secret provisioned by a trusted key management system per protocol contract.

Never invent a key-exchange protocol around HKDF alone. HKDF **does not establish confidentiality between two parties by itself** and **does not authenticate the peer**.

### 13.2. Salt Should Be Independent by Design

RFC 5869 permits omitting salt but **recommends using salt when possible**. Salt may be public, yet should not come from unsuitable sources or be arbitrarily attacker-controlled outside analyzed protocol conditions.

- If two parties must derive the same key, they must use the **same salt**.
- If the application must re-derive a key after restarting, persist salt/metadata securely without **exposing IKM**.
- Using a fixed salt in a protocol can make sense when prescribed by a standard, but do not adopt it as a blanket default for every application.

### 13.3. Info Must Be Encoded Unambiguously

`"client:aes"` and `"server:aes"` are demo labels. In protocols with multiple variable-length fields, encode with length prefixes or a canonical format to prevent ambiguity. If a standard protocol defines specific HKDF-labeled expand formats (e.g., TLS 1.3 or HPKE), **use that exact specified format**.

### 13.4. Do Not Use the Same Key for All Operations

Use distinct `info` values for **encryption, authentication, client/server direction, version**, and—when required by security—session context. If reusing the same PRK, `info` must differ per purpose; the same PRK, info, and L will yield the **same OKM**, not a fresh random key.

### 13.5. Do Not Label a System "Post-Quantum Secure" Just for Using HKDF

The Key Derivation Function API is a **building block** for deriving key material in designs like HPKE and classical/post-quantum hybrid protocols. **HKDF is neither a KEM nor a post-quantum signature**. Resistance to quantum attacks depends on the key-exchange/KEM algorithm, authentication, parameters, and the overall protocol. When integrating ML-KEM or hybrid key exchange, follow the relevant standard/specification rather than concatenating bytes arbitrarily.

## 14. JCA Providers and Compatibility

`KDF` is a JCA engine, like `Cipher`/`Mac`, supporting multiple providers. Key principles:

1. `KDF.getInstance("HKDF-SHA256")` requires at least one provider registering this algorithm.
2. When no provider is specified, **provider selection can be delayed** until `deriveKey`/`deriveData`, supporting input keys bound to different providers/hardware.
3. Do not call `getProviderName()` before deriving if relying on flexible provider selection; doing so can **lock in a provider early** and prevent it from handling an HSM IKM.
4. `KDF` is **not guaranteed thread-safe by default**. Each thread/request should obtain its own instance or synchronize per the implementation documentation.
5. `HKDFParameterSpec.Builder` is **not thread-safe**; create a local builder per derivation.
6. Non-exportable `SecretKey` (`getEncoded() == null`) can be valid, provided the KDF provider actually supports that key type. Never force key export from an HSM just to fit a `byte[]` example.

**For long-term deployments:** Inventory the JDK distribution, provider list, FIPS mode (if applicable), keystore/HSM, and available algorithms in staging. Do not assume identical providers exist across every environment or device.

## 15. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| `cannot find symbol: class KDF` on Java 23 | This engine does not exist in that release's API | Use JDK 24 preview or JDK 25+ standard. |
| `KDF is a preview API` when compiling JDK 24 | Missing preview flag | `javac --enable-preview --release 24` and `java --enable-preview`. |
| Java 24 program compiles but fails at runtime with preview disabled | Enabled at compile time only, forgotten at runtime | Add `--enable-preview` when running on JDK 24. |
| `NoSuchAlgorithmException: HKDF-SHA256` | JDK/provider lacks support or environment differs | Check `java --version`, security providers, and exact algorithm name. |
| `IllegalArgumentException` on `thenExpand(..., 0)` | `L` must be greater than 0 | Specify the target key length in **bytes**. |
| Derivation rejected due to oversized `L` | Exceeds `255 × HashLen` | Reduce `L` and follow the RFC. |
| `expandOnly` rejects PRK | PRK missing/wrong type/wrong length or unsupported by provider | Obtain PRK from `extractOnly()` with matching hash; check provider. |
| AES key rejected with `InvalidKeyException` in `Cipher` | Requested `L` invalid for AES or provider policy differs | Use 16/24/32 bytes as required. |
| Two sides derive different keys | Mismatched IKM, salt, info, hash, L, or IKM part order | Standardize byte-level encoding, test RFC vectors, compare non-secret metadata. |
| Two purposes receive the same key | Reused `PRK + info + L` for both purposes | Use distinct `info` with domain separation; do not reuse keys. |
| Calling `deriveData` and logging raw keys | Unsafe logging design | Never log IKM/PRK/OKM; log only algorithm, length, and status. |
| Passing password directly to `addIKM` | Confused HKDF with password-hardening KDF | Use Argon2id/scrypt/PBKDF2 per policy first; design KDF appropriately. |
| `getProviderName()` breaks HSM code | Provider selected prematurely | Query provider only after derivation if relying on delayed selection. |
| Reusing a single `KDF` across virtual threads fails | `KDF` is not guaranteed thread-safe | Use per-task instances or synchronize per provider docs. |
| JDK 25 still passes `--enable-preview` for KDF | Copied JDK 24 instructions | Drop the flag if only using `KDF` on JDK 25+. |

## 16. Pre-Release Test Suite

A test suite should cover both **algorithmic correctness** and **protocol correctness**:

| Test | Expected Result |
|---|---|
| RFC 5869 A.1, Extract | PRK matches 32-byte reference vector |
| RFC 5869 A.1, Expand | OKM matches 42-byte reference vector |
| RFC 5869 A.1, Combined | OKM matches two-step result |
| Identical IKM/salt/info/L | Deterministic and reproducible OKM |
| Change `info` (other inputs fixed) | Expected OKM changes; verify with defined test cases |
| Change `salt` | Expected PRK and OKM change |
| Output `L=16`/`32` | Exact **byte** counts, valid for AES-128/AES-256 |
| `L=0` or `L > 8160` with SHA-256 | Configuration/derivation rejected |
| Expand with too-short PRK | Rejected |
| Key from HSM (if used in production) | KDF provider succeeds without exporting raw key |
| Run on JDK 24 | Compiles/runs with preview flags |
| Run on JDK 25+ | No preview flags needed for KDF alone |

**Do not conclude "security is proven" simply because RFC vectors match.** Test vectors verify arithmetic; overall security also depends on source entropy, key agreement, replay protection, key lifetime management, nonces, authorization, and protocol design. Sensitive systems require an independent threat-model review.

## 17. Practical Exercises

1. **Component analysis:** For `HKDF-SHA256`, explain IKM, salt, PRK, info, OKM, and why PRK is 32 bytes even when `L` can be 42 bytes.
2. **Switch modes:** Modify `HKDFQuickstart` to use `extractOnly` followed by `expandOnly`. Prove in a test that OKM matches `thenExpand` for identical parameters using `deriveData`.
3. **Test the RFC vector:** Run `HKDFRfc5869Test`; then intentionally flip one byte of `info` to see the expected OKM comparison fail.
4. **Lengths:** Use `L=16, 24, 32` and explain the corresponding AES keys. Try `L=0` and `L=8161` with HKDF-SHA256 in a test environment and observe where exceptions occur.
5. **Role separation:** Use one PRK to derive `client-to-server`, `server-to-client`, and `auth` keys with three distinct `info` labels. Define clear label encoding rules.
6. **Multiple IKMs:** Compare `addIKM(partA).addIKM(partB)` against `addIKM(concat(partA, partB))` when the two parts are byte-identical on concatenation. Explain the risk when lengths are not encoded.
7. **Salt:** Compare omitting `addSalt` versus passing different salts, and explain why salt should not be omitted outside protocol-specified cases.
8. **`deriveKey` vs. `deriveData`:** Explain why `SecretKey` is preferred in production and why `byte[]` is suitable for verifying test vectors.
9. **JDK/versions:** Write compile commands for JDK 24 with preview and JDK 25+ without preview; explain how JEP 478 differs from JEP 510 in standardization status.
10. **Cryptographic design:** An application passes a 6-character password directly into HKDF. Describe the flaw and propose a suitable password-hardening KDF, without claiming HKDF creates entropy.
11. **HSM/provider:** Explain why `SecretKey` should remain non-extractable and why you must not choose the provider early when relying on delayed provider selection.
12. **Threat model:** In a key-exchange system using ML-KEM, is using HKDF alone sufficient for post-quantum security? Explain the roles of KEM, KDF, authentication, and the overall protocol.

**Completion criteria:** You can write **both HKDF configuration variants** (combined and two-step), understand every input byte, pass RFC 5869 A.1, explain both **preview in Java 24** and **standardization in Java 25**, and handle keys safely.

## 18. Official References

1. OpenJDK, [JEP 478: Key Derivation Function API (Preview)](https://openjdk.org/jeps/478) — KDF API introduced as preview in JDK 24.
2. OpenJDK, [JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510) — standardized in JDK 25 with no core API changes from preview.
3. Oracle, [`KDF` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html) — `getInstance`, `deriveKey`, `deriveData`, and delayed provider selection.
4. Oracle, [`HKDFParameterSpec` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) — `ofExtract`, `expandOnly`, and the three configuration forms.
5. Oracle, [`HKDFParameterSpec.Builder` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html) — `addIKM`, `addSalt`, `extractOnly`, `thenExpand`.
6. Oracle, [JCA Reference Guide — JDK 24](https://docs.oracle.com/en/java/javase/24/security/java-cryptography-architecture-jca-reference-guide.html) — provider/KDF usage guide and key derivation.
7. Oracle, [`HKDFParameterSpec` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) — finalized API supporting the same factories.
8. Oracle, [`KDF` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html) — current API, provider selection, and thread safety.
9. Oracle, [`HKDFParameterSpec` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) — confirms the three parameter forms remain supported.
10. IETF/RFC Editor, [RFC 5869: HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869) — operations, length limit `L`, salt/info rules, and **Appendix A.1 test vector**.
11. Inside Java, [JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/) — KDF API JEP 510 finalized unchanged from JDK 24 preview.

> **Remember:** `HKDFParameterSpec.ofExtract().addIKM(ikm).addSalt(salt).thenExpand(info, L)` is the concise way to derive a key; `extractOnly()` followed by `expandOnly(prk, info, L)` enables deriving multiple keys separated by purpose. **`L` is always in bytes.** HKDF requires strong IKM and sound protocol design; it does not replace a password KDF and does not make a system a post-quantum KEM. **Java 24: preview; Java 25+: standardized.**
