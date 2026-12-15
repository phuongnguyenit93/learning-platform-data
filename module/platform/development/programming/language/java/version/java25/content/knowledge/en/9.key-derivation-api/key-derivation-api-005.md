# Distinguishing Extract, Expand, and Combined Extract-then-Expand Steps

## 1. Why Understand the Three Key Derivation Modes?

An application often starts with a root secret (a shared secret from key exchange, material from a security device, or a managed key source). From that source, the system must create separate keys for each purpose: encrypting data, authenticating messages, protecting a session, or isolating components within a protocol. Manually slicing byte strings, concatenating strings arbitrarily, or calling HMAC inconsistently makes it easy to introduce unintended relationships between keys or break compatibility with the peer.

Java 25 brings the **Key Derivation Function API** into the platform via **JEP 510**. This API is now an official feature and no longer requires preview flags. In Java SE 25, HKDF per RFC 5869 has the standard names `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`. With HKDF, the process is divided into two steps with distinct purposes:

- **Extract**: normalizes input keying material (IKM) into a pseudorandom key (PRK).
- **Expand**: uses PRK and application context to generate output keying material (OKM) of the required length.
- **Extract-then-Expand**: executes both steps consecutively in a single call, the common choice when starting from a shared secret or IKM not yet normalized into a PRK.

The lesson **Distinguishing Extract, Expand, and Combined Extract-then-Expand Steps** belongs to the **Key Derivation API** chapter of module **JAVA_VERSION_JAVA25**. The module explores Java 25 capabilities still applicable in modern development, including compact source files, module imports, flexible constructor bodies, `ScopedValue`, KDF API, AOT cache, JFR, and JDK upgrade evaluation. This lesson focuses on choosing the right HKDF mode and calling the current Java 25 API.

### After This Lesson, You Can

1. Explain the roles of IKM, salt, PRK, info, and OKM.
2. Choose `extractOnly` when creating a reusable PRK for multiple Expand operations.
3. Choose `expandOnly` when a sufficiently strong PRK already exists and only context-bound keys are needed.
4. Choose `thenExpand` to execute Extract and Expand back-to-back for a single purpose.
5. Use `KDF.getInstance`, `deriveKey`, `deriveData`, and `HKDFParameterSpec` in Java 25.
6. Distinguish key objects from raw bytes, verify providers, and check output length limits.
7. Avoid using HKDF as a password hashing algorithm or designing custom cryptographic protocols.

> **Current scope:** examples use `javax.crypto.KDF` and `javax.crypto.spec.HKDFParameterSpec`, finalized in Java 25. Do not use method names from older previews, do not enable `--enable-preview`, and do not implement HMAC/HKDF loops manually in application code.

## 2. Background: What Do KDF and HKDF Solve?

### 2.1. A KDF Is Not an Ordinary Hash Function

A hash function such as SHA-256 takes data and produces a digest. A KDF has a different goal: **deriving cryptographic keying material from an input source and context**, via a cryptographically analyzed process.

For example, after a Diffie–Hellman key exchange, two parties obtain the same shared secret. That shared secret is a critical input, yet protocols generally should not use the exact same byte sequence directly for all purposes. A KDF can generate separate encryption and authentication keys with explicit contexts.

| Component | Role | Example |
|---|---|---|
| IKM (Input Keying Material) | Input secret to process | Shared secret from ECDH/X25519, secret from KEM |
| Salt | Helper value for the Extract step; usually need not be secret | Random salt or public nonce per protocol |
| PRK (Pseudorandom Key) | Normalized result of Extract | Intermediate key of length HashLen |
| Info | Application/protocol context for Expand | `app-v1/encryption/aes-256-gcm` |
| OKM (Output Keying Material) | Derived bytes/key for the final purpose | 256-bit AES key, HMAC key |

**Do not confuse IKM with a user password.** HKDF is designed for keying material with adequate entropy; it does not slow down password guessing and is not password hashing or a dedicated password KDF. For passwords, use appropriate password hashing/password-based derivation such as Argon2id, scrypt, or PBKDF2 per system requirements; in JCA, PBKDF2 is provided via `SecretKeyFactory` rather than `KDF`'s three HKDF algorithms.

### 2.2. HKDF Is a Two-Stage KDF

RFC 5869 defines HKDF according to the HMAC-based Extract-and-Expand model:

```mermaid
flowchart LR
    IKM[Input Keying Material] --> X[Extract]
    Salt[Salt] --> X
    X --> PRK[Pseudorandom Key]
    PRK --> E[Expand]
    Info[Info / context] --> E
    Length[Output length L] --> E
    E --> OKM[Output Keying Material]
```

The two steps solve two different tasks:

- **Extract** concentrates entropy from IKM into a PRK matching the format/length of the chosen HMAC hash function.
- **Expand** generates one or more context-bound outputs from that PRK.

The RFC allows skipping Extract when the input is already a sufficiently strong PRK per protocol requirements. However, never skip the step arbitrarily just because IKM "looks random"; base that decision on the protocol specification and key generation source.

### 2.3. Formulas for Reading Results Accurately

Given a selected HMAC hash function (e.g., SHA-256), let `HashLen` denote the hash output size in bytes. RFC 5869 describes:

```text
HKDF-Extract(salt, IKM) -> PRK

PRK = HMAC-Hash(salt, IKM)

HKDF-Expand(PRK, info, L) -> OKM

N = ceil(L / HashLen)
OKM = first L bytes of T(1) | T(2) | ... | T(N)
```

In Extract, `salt` is the HMAC key and `IKM` is the data fed into HMAC. Do not swap these two arguments. In Expand, `PRK` is the HMAC key; `info` binds the result to a specific purpose/context.

Important bounds:

- Input PRK for Expand must be at least `HashLen` bytes.
- `L` must be greater than 0.
- `L` must not exceed `255 × HashLen` per RFC 5869.
- With HKDF-SHA256, `HashLen = 32` bytes, so the output limit is 8,160 bytes.
- `info` can be empty per the RFC, though applications should generally supply a context label separating purposes.

### 2.4. Salt and Info Do Not Share the Same Role

| Property | Salt | Info |
|---|---|---|
| Step used in | Extract | Expand |
| Secret? | Usually no; the RFC defines salt as a non-secret value | Does not need to be secret |
| Purpose | Supports PRK extraction, increases independence across uses | Separates results by application, protocol, and purpose |
| Example | Nonce or random salt per protocol | `service-A/v2/encryption-key` |
| Repeatable? | Depends on protocol design; do not reuse arbitrarily if protocol states otherwise | Must differ between purposes needing separation |

Salt does not replace IKM and is not a "second password." Info is not a secret key; it is context data fed into Expand to achieve domain separation. If the same PRK is used to generate an AES key and an HMAC key, two distinct info labels must be used.

## 3. Key Derivation Function API in Java 25

### 3.1. Core Types

| API | Package | Responsibility |
|---|---|---|
| `KDF` | `javax.crypto` | Instantiate a KDF algorithm implementation and invoke derivation |
| `HKDFParameterSpec` | `javax.crypto.spec` | Describe Extract, Expand, or Extract-then-Expand mode |
| `HKDFParameterSpec.Builder` | `javax.crypto.spec` | Build Extract or ExtractThenExpand specs |
| `HKDFParameterSpec.Extract` | `javax.crypto.spec` | Inputs for Extract-only |
| `HKDFParameterSpec.Expand` | `javax.crypto.spec` | PRK, info, and length for Expand-only |
| `HKDFParameterSpec.ExtractThenExpand` | `javax.crypto.spec` | Inputs for both steps |
| `SecretKey` | `javax.crypto` | Represents a derived key object or one used as IKM/PRK |

Creating an HKDF instance:

```java
import javax.crypto.KDF;

KDF hkdf = KDF.getInstance("HKDF-SHA256");
```

Standard algorithm names in Java SE 25:

| Name | Underlying HMAC/Hash | HashLen |
|---|---|---:|
| `HKDF-SHA256` | HMAC-SHA-256 | 32 bytes |
| `HKDF-SHA384` | HMAC-SHA-384 | 48 bytes |
| `HKDF-SHA512` | HMAC-SHA-512 | 64 bytes |

In Oracle JDK 25, provider documentation lists all three HKDF algorithms in `SunJCE`. Another Java implementation may offer different providers/algorithms; verify on the actual runtime using `KDF.getInstance(...)`. Do not hard-code a provider name in general-purpose applications unless there is a specific hardware deployment or cryptographic policy requirement.

### 3.2. Two Ways to Receive Output

```java
SecretKey key = hkdf.deriveKey("AES", derivationSpec);
byte[] raw = hkdf.deriveData(derivationSpec);
```

- `deriveKey(alg, spec)` returns a `SecretKey` with a target algorithm such as `AES`, `HmacSHA256`, or `Generic`.
- `deriveData(spec)` returns a byte array of output keying material. The method may throw `UnsupportedOperationException` if material cannot be extracted (e.g., keys held in hardware that cannot be exported).

**Prefer `deriveKey`** when the output is a key to be passed on to `Cipher`, `Mac`, or another JCA API. The `SecretKey` form allows the provider to retain an appropriate representation, including non-exportable keys. Only use `deriveData` when the application truly requires raw bytes and the provider permits extraction.

### 3.3. Creating Parameter Specs

Java 25 offers three input forms for HKDF:

```java
// Extract-only
HKDFParameterSpec.Extract extractSpec =
    HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .extractOnly();

// Expand-only
HKDFParameterSpec.Expand expandSpec =
    HKDFParameterSpec.expandOnly(prk, info, 32);

// Extract-then-Expand
HKDFParameterSpec.ExtractThenExpand combinedSpec =
    HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);
```

`extractOnly`/`thenExpand` do not perform cryptographic computation immediately; they build the spec describing the inputs. Derivation runs only when the spec is passed to `deriveKey` or `deriveData`.

The builder allows calling `addIKM` and `addSalt` multiple times, accepting both `byte[]` and `SecretKey`. This is useful when IKM is assembled from multiple components or when part resides in a non-exportable cryptographic device. Added parts are preserved in order and the HKDF implementation combines them per RFC rules.

## 4. Extract-only: Normalizing IKM into PRK

### 4.1. Purpose

Extract-only performs the step:

```text
PRK = HMAC-Hash(salt, IKM)
```

The resulting PRK has length equal to `HashLen` of the HKDF algorithm. With HKDF-SHA256, PRK is 32 bytes.

Choose Extract-only when:

- IKM may not be uniformly distributed or came from a key exchange.
- You need an intermediate PRK to run multiple Expand operations with different info values.
- The protocol explicitly defines a separate Extract stage and multiple subkey derivation stages.
- You want to keep PRK as a `SecretKey` for continued use with the provider without converting it into a byte array.

If IKM is already a sufficiently strong PRK per protocol, Expand-only may be used. This is a protocol decision, not an arbitrary optimization.

### 4.2. Java 25: Creating PRK with `extractOnly`

```java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class ExtractExample {

    public static SecretKey extractPrk(
            byte[] ikm,
            byte[] salt) throws Exception {

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        HKDFParameterSpec.Extract params =
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .extractOnly();

        // "Generic" is the SecretKey algorithm for general-purpose keying material.
        return hkdf.deriveKey("Generic", params);
    }
}
```

`Generic` is a general-purpose `SecretKey` algorithm name, commonly used to represent keying material serving as input to another derivation. Do not use this PRK directly as an AES key or HMAC key; PRK is an **intermediate key** meant for Expand.

If raw bytes are needed only in a test/lab, `hkdf.deriveData(params)` can be called instead of `deriveKey("Generic", params)`. When using raw bytes, the application is responsible for storing and clearing copies appropriately; non-exportable key objects may render `deriveData` unavailable.

### 4.3. Is Salt Mandatory?

RFC 5869 allows omitting salt. When no salt is given, HKDF-Extract uses a zero string of length `HashLen`. In the API, a spec can be built without calling `addSalt`:

```java
HKDFParameterSpec.Extract params =
    HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .extractOnly();
```

However, if the protocol defines a salt or can generate a suitable salt, follow that protocol. Do not drop salt merely because the API permits it. Salt usually does not need to be kept secret and can be transmitted alongside session data by design.

### 4.4. Multi-part IKM and Salt

The builder allows appending multiple parts:

```java
HKDFParameterSpec.Extract params =
    HKDFParameterSpec.ofExtract()
        .addIKM(protocolLabel)
        .addIKM(sharedSecret)
        .addIKM(additionalSecret)
        .addSalt(peerNonce)
        .addSalt(localNonce)
        .extractOnly();
```

The HKDF implementation combines IKM and salt parts in the order added. This is especially useful when part of the IKM is a non-exportable `SecretKey` from a hardware provider. Never assemble parts in an arbitrary order: order, labels, and encoding must match the protocol specification on both sides.

### 4.5. What Does Extract Not Do?

Extract does not:

- Encrypt data or produce ciphertext.
- Create new entropy from an input source with zero entropy.
- Replace a secure key exchange.
- Increase password-guessing cost like password hashing.
- Directly produce a group of final purpose-specific keys.

Extract only creates a PRK from IKM and salt per HKDF. If the IKM source is compromised or lacks sufficient entropy, Extract cannot make it stronger than the original source.


## 5. Expand-only: Creating Output from an Existing PRK

### 5.1. Purpose

Expand-only performs:

```text
OKM = HKDF-Expand(PRK, info, L)
```

This mode suits cases where the application **already has a PRK** from a prior Extract step or from a protocol that explicitly specifies PRK creation. It does not accept IKM or salt; it takes PRK, info, and output length.

Use Expand-only when:

- A single Extract produced a PRK, and multiple subkeys are subsequently needed.
- Both sides already share a PRK per the protocol and need to derive keys with different labels.
- The input IKM is already a sufficiently strong pseudorandom key per the protocol contract, so Extract is unnecessary.
- You want to separate the secret normalization step from generating individual purpose-bound keys.

**Never pass a raw shared secret into the PRK position just to skip Extract.** PRK must meet HKDF Expand requirements; typically it is the output of Extract.

### 5.2. Java 25: Calling `expandOnly`

Assuming `prk` was created via Extract-only or securely supplied by a protocol:

```java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class ExpandExample {

    public static SecretKey expandAesKey(
            SecretKey prk,
            byte[] info) throws Exception {

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        HKDFParameterSpec.Expand params =
            HKDFParameterSpec.expandOnly(prk, info, 32);

        return hkdf.deriveKey("AES", params);
    }
}
```

`HKDFParameterSpec.expandOnly(prk, info, 32)` describes an Expand operation producing 32 output bytes. `deriveKey("AES", params)` requests the result represented as a `SecretKey` with algorithm `AES`.

If raw output bytes are needed instead of a key object, use `deriveData(params)`. With non-exportable keys, the raw data method may be unavailable; use `deriveKey` to retain the key as a `SecretKey` if supported by the provider.

### 5.3. `info` Creates Domain Separation

One PRK can produce multiple outputs. To avoid using the same output for multiple purposes, place purpose labels into `info`:

```java
byte[] encryptionInfo =
    "orders-service/v1/encryption/aes-256-gcm"
        .getBytes(StandardCharsets.UTF_8);

byte[] authenticationInfo =
    "orders-service/v1/authentication/hmac-sha256"
        .getBytes(StandardCharsets.UTF_8);

SecretKey encryptionKey =
    hkdf.deriveKey("AES",
        HKDFParameterSpec.expandOnly(prk, encryptionInfo, 32));

SecretKey authenticationKey =
    hkdf.deriveKey("HmacSHA256",
        HKDFParameterSpec.expandOnly(prk, authenticationInfo, 32));
```

Both Expand calls share the same PRK but differ in `info` and target algorithm. This produces outputs bound to separate contexts. The labels in the example are illustrative; in a real protocol, both sides must agree on the **exact byte sequence** of info, including encoding, field order, version, and role if applicable.

Do not use only "encryption" and "authentication" labels if the protocol also needs to distinguish client/server, direction, epoch, or session. Domain separation must follow the protocol specification rather than inventing an arbitrary string and expecting compatibility with another implementation.

### 5.4. Expand Length Limits

With HKDF, output length `L` must be:

- Greater than 0.
- Not exceeding `255 × HashLen`.
- Compatible with the key size of the target algorithm.

For example, HKDF-SHA256 has HashLen 32 bytes, so the RFC maximum is `255 × 32 = 8,160` bytes. That **does not mean** you should create an 8,160-byte AES key; each target algorithm has its own valid key sizes. For AES-256, request 32 bytes; for HMAC-SHA-256, choose key length per policy and protocol specification.

### 5.5. When Should Expand-only Not Be Used?

Do not use Expand-only when you only have a password or a secret of unknown entropy without a proper normalization process. Also do not use it to "compensate" for a short or weak IKM. If the input is not already a PRK, perform proper Extract-then-Expand per the protocol.

## 6. Extract-then-Expand: Executing Both Steps in One Call

### 6.1. Purpose

Extract-then-Expand is the common default pattern when starting from IKM. It performs:

```text
PRK = HKDF-Extract(salt, IKM)
OKM = HKDF-Expand(PRK, info, L)
```

Choose the combined mode when:

- The input is a shared secret just obtained from key agreement or KEM.
- The application needs a final key for a specific purpose.
- There is no need to retain PRK as intermediate state for multiple later steps.
- You want the API to clearly express a complete derivation with salt, info, and output length.

### 6.2. Java 25: `thenExpand`

```java
import java.nio.charset.StandardCharsets;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class CombinedExample {

    public static SecretKey deriveAesKey(
            byte[] ikm,
            byte[] salt) throws Exception {

        byte[] info = "orders/v1/encryption/aes-256-gcm"
            .getBytes(StandardCharsets.UTF_8);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        HKDFParameterSpec.ExtractThenExpand params =
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);

        return hkdf.deriveKey("AES", params);
    }
}
```

Breakdown:

1. `ofExtract()` creates the builder for Extract inputs.
2. `addIKM(ikm)` supplies input keying material.
3. `addSalt(salt)` adds salt.
4. `thenExpand(info, 32)` finishes the Extract-then-Expand spec with context and output length.
5. `deriveKey("AES", params)` executes the entire derivation and returns the AES key.

There is no need to manually call HMAC to get PRK and manually run an HMAC loop for Expand. The API and provider take care of implementing HKDF for the chosen algorithm.

### 6.3. Complete Lab Example Creating an AES-256 Key

The snippet below uses random bytes as IKM to illustrate calling the API. In real applications, IKM usually comes from a defined secret source such as a key agreement/KEM shared secret or keying material managed by a security system; never replace a protocol by generating a fresh random array on every encryption.

```java
// File: HkdfAesKeyDemo.java — Java 25, no preview required.
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfAesKeyDemo {

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        // Test IKM only; production needs a protocol-compliant keying material source.
        byte[] ikm = new byte[32];
        random.nextBytes(ikm);

        // Salt does not need secrecy; store/transmit if the protocol must re-derive.
        byte[] salt = new byte[32];
        random.nextBytes(salt);

        byte[] info =
            "demo-service/v1/aes-256-gcm".getBytes(StandardCharsets.UTF_8);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        HKDFParameterSpec.ExtractThenExpand params =
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);

        SecretKey aesKey = hkdf.deriveKey("AES", params);

        System.out.println("KDF: " + hkdf.getAlgorithm());
        System.out.println("Derived key algorithm: " + aesKey.getAlgorithm());
        System.out.println("Derived AES key ready");
        // Never print aesKey.getEncoded() or secret values to logs.
    }
}
```

This example only verifies that the API can produce an AES `SecretKey`. It does not encrypt data, does not prove two parties synchronize salt/info, and does not replace a full key management protocol. In production, salt, context, and session info must be stored/transmitted per the protocol; do not use an unshared fresh salt and expect both sides to derive the same key.

### 6.4. When Is Combined Mode the Right Choice?

If each handshake yields a shared secret and needs one session key, Extract-then-Expand is usually the cleanest expression to audit. If the same PRK must generate multiple subkeys with different contexts, split Extract and run multiple Expand calls. Both approaches yield the exact same result when using **the same algorithm, IKM, salt, info, and length**.

## 7. Comparing the Three Modes and How to Choose

| Criterion | Extract-only | Expand-only | Extract-then-Expand |
|---|---|---|---|
| Main inputs | IKM, salt | PRK, info, L | IKM, salt, info, L |
| Output | PRK | OKM | OKM |
| Stages executed | Extract only | Expand only | Both |
| Requires IKM? | Yes | No | Yes |
| Requires existing PRK? | No | Yes | No |
| Requires info? | No | Yes (can be empty per RFC) | Yes (can be empty per RFC) |
| Use when | Normalizing intermediate secret | Already have PRK, need purpose-bound key | Creating final key from IKM in one flow |
| Java API | `extractOnly()` + `deriveKey/deriveData` | `expandOnly(...)` + `deriveKey/deriveData` | `thenExpand(...)` + `deriveKey/deriveData` |

Quick decision flow:

```mermaid
flowchart TD
    A[Which input do you have?] --> B{Already have valid PRK?}
    B -->|Yes| C{Need additional context-bound keys?}
    C -->|Yes| D[Expand-only]
    C -->|No| E[No further derivation needed]
    B -->|No| F{Need to keep PRK to derive multiple subkeys?}
    F -->|Yes| G[Extract-only, then multiple Expand calls]
    F -->|No| H[Extract-then-Expand]
```

Do not pick a mode just because it has fewer lines of code. Base your choice on **input state** and **protocol structure**: whether a PRK already exists, whether PRK needs to be reused across multiple labels, and whether both sides agree on all parameters.


## 8. Splitting Extract Once, Expanding Multiple Subkeys

A primary reason to use Extract-only is that **one PRK can serve as the root for multiple Expand calls**. Each Expand call should have its own `info` to isolate the key's purpose.

### 8.1. Creating a PRK Then Deriving Two Distinct Keys

The example below derives an AES key and an HMAC key from the same PRK:

```java
import java.nio.charset.StandardCharsets;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class MultipleDerivedKeys {

    public static void main(String[] args) throws Exception {
        byte[] ikm = loadSharedSecretFromKeyAgreement();
        byte[] salt = loadProtocolSalt();

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        HKDFParameterSpec.Extract extractParams =
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .extractOnly();

        SecretKey prk = hkdf.deriveKey("Generic", extractParams);

        byte[] encryptionInfo =
            "service/v1/encryption/aes-256-gcm"
                .getBytes(StandardCharsets.UTF_8);

        byte[] authenticationInfo =
            "service/v1/authentication/hmac-sha256"
                .getBytes(StandardCharsets.UTF_8);

        SecretKey aesKey = hkdf.deriveKey(
            "AES",
            HKDFParameterSpec.expandOnly(prk, encryptionInfo, 32)
        );

        SecretKey macKey = hkdf.deriveKey(
            "HmacSHA256",
            HKDFParameterSpec.expandOnly(prk, authenticationInfo, 32)
        );

        System.out.println(aesKey.getAlgorithm());
        System.out.println(macKey.getAlgorithm());
    }

    private static byte[] loadSharedSecretFromKeyAgreement() {
        throw new UnsupportedOperationException("Replace with application key agreement");
    }

    private static byte[] loadProtocolSalt() {
        throw new UnsupportedOperationException("Replace with protocol salt");
    }
}
```

The two `load...` methods are placeholders for real integration; this example focuses on the derivation logic. Do not copy the class verbatim expecting it to run standalone. In production, obtain the shared secret from a properly configured key agreement/KEM and obtain salt per the protocol.

### 8.2. Why Must Two Keys Have Different `info`?

With the same PRK, same `info`, same length, and same HKDF algorithm, the outputs will be identical. To separate keys by purpose, info must encode sufficient context, for example:

| Key | Suggested Info |
|---|---|
| AES encryption | `orders/v1/key/encryption/aes-256-gcm` |
| HMAC authentication | `orders/v1/key/authentication/hmac-sha256` |
| Client-to-server | `orders/v1/direction/client-to-server` |
| Server-to-client | `orders/v1/direction/server-to-client` |
| Key for new epoch | `orders/v1/epoch/42` |

In real protocols, encoding and field assembly must be standardized. If components have variable lengths, never concatenate strings arbitrarily like `"ab" + "c"` since it collides with `"a" + "bc"`. Use a standardized structure, length-prefixing, or an explicit field-delimited encoding.

### 8.3. Do Not Reuse an Output Key for Another Purpose

HKDF lets you generate multiple subkeys, which means there is no excuse to use an AES key as an HMAC key or vice versa. Pick the right `alg` in `deriveKey` and separate `info` per purpose. Do not feed a single output into multiple primitives just to save derivation calls.

## 9. Testing Results Against RFC 5869

Cryptographic tests should include **standard test vectors**. Running the same parameters twice and getting the same output only proves determinism of the call; it does not prove RFC compatibility.

### 9.1. RFC 5869 HKDF-SHA256 Test Vector

RFC 5869, Appendix A.1, provides a SHA-256 test vector with:

- IKM: byte `0b` repeated 22 times.
- Salt: `000102030405060708090a0b0c`.
- Info: `f0f1f2f3f4f5f6f7f8f9`.
- Output length: 42 bytes.

Expected OKM result:

```text
3cb25f25faacd57a90434f64d0362f2a
2d2d0a90cf1a5a4c5db02d56ecc4c5bf
34007208d5b887185865
```

JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import org.junit.jupiter.api.Test;

class HkdfRfc5869Test {

    @Test
    void matchesRfc5869Sha256TestCaseOne() throws Exception {
        byte[] ikm = HexFormat.of().parseHex("0b".repeat(22));
        byte[] salt = HexFormat.of().parseHex(
            "000102030405060708090a0b0c"
        );
        byte[] info = HexFormat.of().parseHex(
            "f0f1f2f3f4f5f6f7f8f9"
        );
        byte[] expected = HexFormat.of().parseHex(
            "3cb25f25faacd57a90434f64d0362f2a"
          + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
          + "34007208d5b887185865"
        );

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        HKDFParameterSpec.ExtractThenExpand params =
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 42);

        byte[] actual = hkdf.deriveData(params);

        assertArrayEquals(expected, actual);
    }
}
```

This test uses `deriveData` because RFC vectors are expressed as raw bytes. It suits tests/labs on providers that allow exporting output. If a provider uses non-extractable keys, verify the key object through the appropriate API or run test vectors on an approved software provider; never work around it by exporting HSM secrets in violation of policy.

### 9.2. Testing That Split Steps and Combined Mode Produce Identical Results

With identical IKM, salt, info, algorithm, and length, Extract-then-Expand must yield the same output as Extract-only followed by Expand-only:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import java.nio.charset.StandardCharsets;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;
import org.junit.jupiter.api.Test;

class HkdfModeEquivalenceTest {

    @Test
    void splitExtractAndExpandMatchesCombinedMode() throws Exception {
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        byte[] info = "demo/v1/encryption".getBytes(StandardCharsets.UTF_8);

        // Fixed test data; never use as a production secret.
        for (int i = 0; i < ikm.length; i++) {
            ikm[i] = (byte) (i + 1);
            salt[i] = (byte) (100 + i);
        }

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        SecretKey combined = hkdf.deriveKey(
            "AES",
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32)
        );

        SecretKey prk = hkdf.deriveKey(
            "Generic",
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .extractOnly()
        );

        SecretKey split = hkdf.deriveKey(
            "AES",
            HKDFParameterSpec.expandOnly(prk, info, 32)
        );

        // Read encoding only in tests on an extractable software provider.
        assertArrayEquals(combined.getEncoded(), split.getEncoded());
    }
}
```

In production, avoid calling `getEncoded()` just to compare or log keys. The test above assumes a lab provider returning exportable software keys; keys stored in a hardware provider may not return raw encodings.

### 9.3. Testing Boundary Conditions

Add test cases for:

- `length` equal to 0 or negative: invalid.
- `length` greater than `255 × HashLen`: provider must reject.
- `prk` shorter than the HMAC requirement: invalid Expand.
- Wrong algorithm or unsupported provider: verify `NoSuchAlgorithmException` or `InvalidAlgorithmParameterException`.
- Different `info`: outputs must be separated by context.
- Multi-part IKM/salt: `addIKM`/`addSalt` order must match on both sides.

Do not just check that "no exception is thrown." A test case must verify the right algorithm, right parameters, and right output or expected error.
## 10. Providers, Key Objects, and Compatibility

### 10.1. Algorithm Names Do Not Guarantee All Providers Are Identical

The Java Cryptography Architecture (JCA) allows providers to supply implementations. Java SE 25 defines standard names `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`. Oracle JDK 25 documentation lists these three algorithms in `SunJCE`; another provider might not support all of them.

Check on the real runtime:

```java
import javax.crypto.KDF;

KDF hkdf = KDF.getInstance("HKDF-SHA256");
System.out.println(hkdf.getAlgorithm());
```

If no provider supports the algorithm, `getInstance` throws `NoSuchAlgorithmException`. If a provider exists but does not support the specific parameters/key material, the operation may throw `InvalidAlgorithmParameterException`.

### 10.2. Do Not Pin Providers Arbitrarily

In general-purpose applications, typically call:

```java
KDF hkdf = KDF.getInstance("HKDF-SHA256");
```

instead of pinning:

```java
// Avoid hard-coding unless there is an explicit deployment requirement.
KDF hkdf = KDF.getInstance("HKDF-SHA256", "SunJCE");
```

Specifying a provider may be necessary when the organization requires an HSM, PKCS#11 token, or certified provider. Otherwise, hard-coding a provider reduces implementation portability and bypasses more optimal providers.

### 10.3. Delayed Provider Selection

When no provider is specified, `KDF.getInstance` can defer provider selection until `deriveKey`/`deriveData` is called. This helps select a provider capable of handling the actual key material, including non-extractable keys.

If `getProviderName()` or `getParameters()` is called too early, a provider may be selected before the API sees the key material. The provider selected at that time might not support keys passed later; therefore, inspect the provider only after an actual derivation when diagnosing.

### 10.4. `KDF` and `HKDFParameterSpec.Builder` Are Not Thread-Safe

Java 25 Javadoc states clearly that methods on `KDF` are not guaranteed thread-safe; `HKDFParameterSpec.Builder` is also not thread-safe. For concurrent processing:

- Create a separate `KDF` instance per task/thread, or synchronize if shared.
- Create a separate Builder for each parameter spec construction.
- Never share a partially built Builder across multiple threads.
- Output `SecretKey` instances can be passed per the consuming API's contract, without making other mutable objects in the application thread-safe.

### 10.5. Keep Keys as `SecretKey` When Possible

`deriveKey` returns a `SecretKey` for cryptographic APIs to use directly. `deriveData` exports raw bytes and may fail for non-extractable keys. Therefore:

- Use `deriveKey("AES", spec)` if the output is an AES key.
- Use `deriveKey("HmacSHA256", spec)` if the output is an HMAC key.
- Use `deriveKey("Generic", extractSpec)` to represent intermediate PRK in an Expand-only flow.
- Use `deriveData` only when a byte array is required and the provider allows extraction.

Never print keys to logs, never include keys in exception messages, telemetry, or metric labels. Never store raw keys in config files just to avoid calling the KDF again.

## 11. Security Boundary: HKDF Is Not Password Hashing

HKDF is a KDF for keying material with suitable entropy. It is designed to be fast and has no work-factor parameter to slow down bulk password guessing. Therefore, **never use HKDF-SHA256 directly on a user password** to create password-storage hashes or replace password hashing.

| Need | Appropriate Mechanism |
|---|---|
| Creating session keys from ECDH/X25519/KEM shared secret | HKDF with protocol parameters |
| Deriving purpose-bound subkeys from PRK | HKDF Expand with separated info |
| Storing login passwords | Password hashing such as Argon2id or scrypt; PBKDF2 when required by policy/standards |
| Generating random numbers or nonces | `SecureRandom` per primitive requirements |
| Encrypting data | `Cipher` with appropriate algorithm/mode/nonce |
| Authenticating messages | `Mac` or AEAD per protocol |

JDK 25 includes `PBKDF2WithHmacSHA256` in `SecretKeyFactory` of appropriate providers, which is a different API/algorithm. If the system requires Argon2id, an evaluated supporting library/provider is needed; do not assume JDK 25 `KDF` includes Argon2 out of the box.

### 11.1. Rules for Choosing IKM

IKM must come from a source with entropy and a defined lifecycle. For example:

- A shared secret generated from a properly parameterized key agreement.
- A shared secret from a successfully decapsulated KEM.
- A secret supplied by an HSM or key management system.
- Material combined per a specified protocol.

Never use a username, tenant ID, phone number, timestamp, or non-secret UUID as IKM to generate security keys. These values can serve as context/info, but never replace a secret source.

### 11.2. Rules for Choosing Salt and Info

- Use salt per protocol; if designing an application from scratch, prefer random salt or an appropriate salt source, without needing secrecy.
- Store or transmit salt if the other side needs to re-derive the same key.
- Use info to bind results to protocol/version/role/direction/purpose.
- Both sides must use identical encoding and byte sequences.
- Never use the same info for two purposes that require separation.
- Never stuff secrets needing protection into info; info is not a secret key.

### 11.3. Rules for Choosing Output Length and Target Algorithm

HKDF output length alone does not determine which algorithm a key is valid for. For example:

| Output | Illustrative Length | Target Algorithm |
|---|---:|---|
| AES-128 | 16 bytes | `AES` |
| AES-256 | 32 bytes | `AES` |
| HMAC-SHA-256 | Chosen per policy/protocol; e.g., 32 bytes | `HmacSHA256` |
| HKDF-SHA256 PRK | 32 bytes | `Generic` in intermediate flow |

Do not request 8,160 bytes of output just because that is the RFC limit. Generate the exact length required by the target primitive and defined by the protocol.


## 12. Diagnosing Errors When Using the KDF API

| Symptom | Common Cause | How to Resolve |
|---|---|---|
| `NoSuchAlgorithmException: HKDF-SHA256` | Runtime provider does not supply the algorithm | Check JDK/vendor/provider and standard algorithm name |
| `InvalidAlgorithmParameterException` | Invalid spec, unsupported PRK/length, or provider does not recognize parameters | Check `HKDFParameterSpec` type, HashLen, and output length |
| `IllegalArgumentException` when creating spec | `length` is 0 or negative | Ensure output length is greater than 0 |
| Expand rejected | PRK is shorter than required by selected hash | Use a valid PRK from Extract of the matching algorithm |
| `UnsupportedOperationException` from `deriveData` | Provider disallows exporting output keying material | Use `deriveKey` and keep result as a `SecretKey` |
| Two sides produce different keys | Mismatched salt, info, IKM, algorithm, length, or encoding | Compare parameter bytes per protocol |
| AES key unusable with `Cipher` | Wrong target algorithm, wrong length, or incompatible key provider | Use `deriveKey("AES", ...)` and verify provider/cipher |
| Identical outputs for two purposes | Reusing the same PRK, info, length, and algorithm | Design separate info labels per purpose |
| Cannot use `getProviderName()` to check hardware key | Provider was selected before key material was supplied | Perform the derivation first, then inspect the provider |
| Fails in HSM environment though works on dev laptop | Software and hardware providers differ in key/parameter support | Test against the real token, provider, permissions, and production config |

### 12.1. Step-by-Step Troubleshooting Process

1. Confirm runtime is JDK 25 or a Java implementation supporting `javax.crypto.KDF`.
2. Verify `KDF.getInstance("HKDF-SHA256")` succeeds.
3. Confirm the provider supports the keying material form in use: `byte[]` or non-extractable `SecretKey`.
4. Verify the correct spec mode: `extractOnly`, `expandOnly`, or `thenExpand`.
5. Verify salt, info, IKM, and PRK are provided per protocol in the exact order.
6. Verify output length and target algorithm.
7. Compare output against an RFC test vector or an already verified implementation.
8. If using HSM/PKCS#11, run tests on the actual deployment provider and device; do not treat SunJCE software tests as proof of HSM compatibility.

Never fix errors by downgrading algorithms to SHA-1 or disabling security policies. If a provider lacks the desired algorithm, select an approved provider/implementation and check compatibility across the whole system.

## 13. Comprehensive Practice Exercises

### 13.1. Exercise A — Comparing Extract-only and Expand-only

Write a program that:

1. Generates IKM and salt for a lab environment.
2. Uses `extractOnly` to obtain `SecretKey prk` via `deriveKey("Generic", ...)`.
3. Uses `expandOnly(prk, info, 32)` to create an AES-256 key.
4. Changes info to a different label and creates an HMAC key.
5. Logs the algorithm names and derivation count; never logs raw keys.

Question: why can two subkeys share the same PRK while requiring different info?

### 13.2. Exercise B — Comparing Combined vs. Split Flow

Using the same IKM, salt, info, and output length:

- Branch 1: `ofExtract().addIKM(...).addSalt(...).thenExpand(...)`.
- Branch 2: `extractOnly()` to get PRK, then `expandOnly(...)`.

Compare outputs in a test on a software provider capable of exporting keys. Both results must match when all parameters are identical.

### 13.3. Exercise C — Verifying RFC 5869

Run the HKDF-SHA256 test vector in Section 9.1. If the result differs:

- Verify IKM has exactly 22 bytes of `0b`.
- Verify salt and info in hex.
- Verify output length is 42 bytes.
- Verify `HKDF-SHA256` is being called.
- Verify `salt` and `IKM` have not been swapped.

Do not accept a test pass just because no exception was thrown; compare byte arrays against the expected vector.

### 13.4. Exercise D — Domain Separation

From one PRK, derive three keys:

| Key | Info | Output Length |
|---|---|---:|
| AES encryption | `app/v1/key/encryption/aes-256-gcm` | 32 bytes |
| HMAC authentication | `app/v1/key/authentication/hmac-sha256` | 32 bytes |
| Client-to-server traffic | `app/v1/key/direction/client-to-server` | Per protocol |

Explain why a single info string should not be shared across all three. Cross-check context encoding so both sides produce identical bytes.

### 13.5. Exercise E — Non-Exportable IKM

In an environment with an HSM or a provider supporting non-extractable `SecretKey`:

1. Receive IKM as a `SecretKey`.
2. Call `addIKM(secretKey)` instead of exporting bytes.
3. Try `deriveKey` to retain the output as a key object.
4. Try `deriveData` and observe whether the provider rejects export.
5. Compare behavior on software and hardware providers per organizational policy.

Do not simulate a "non-extractable key" with a custom `SecretKey` object in production. Use the key-handle mechanism of the actual provider.

### 13.6. Acceptance Criteria

| Criterion | Evidence |
|---|---|
| Java 25 API | Uses official `javax.crypto.KDF` and `HKDFParameterSpec`, no preview |
| Extract-only | Successfully creates PRK from IKM and salt |
| Expand-only | Uses valid PRK to create output per info/length |
| Combined | Derives output in a single `thenExpand` spec |
| Equivalence | Split flow and combined yield identical results with identical parameters |
| RFC vector | RFC 5869 test case 1 produces exact output |
| Domain separation | Distinct purposes use distinct info labels |
| Provider | Algorithm verified on target runtime/provider |
| Key handling | No logging or exporting raw keys outside test needs |
| Password safety | HKDF is not used directly as password hashing |
| Protocol | Salt/info/encoding/length match both sides' specification |

## 14. Production Adoption Checklist

Before introducing HKDF into an application:

- [ ] IKM source is a suitable shared secret/key material, not a low-entropy password.
- [ ] Protocol specification clearly defines HKDF hash, salt, info, and output length.
- [ ] Extract-only, Expand-only, or Extract-then-Expand is chosen to match input state.
- [ ] Info separates protocol, version, role, direction, and purpose as needed.
- [ ] One output key is never reused across multiple primitives.
- [ ] Output length is valid for both HKDF and the target algorithm.
- [ ] `deriveKey` is used when keys must remain in `SecretKey`/provider.
- [ ] Actual provider and hardware have been tested; not only tested on a laptop.
- [ ] RFC test vectors and split/combined equivalence tests exist.
- [ ] Keys, PRK, or IKM are never printed in logs, exceptions, metrics, or traces.
- [ ] Lifecycle, storage, and clearing of temporary byte arrays are reviewed per policy.
- [ ] No custom HMAC/HKDF implementation or custom protocol design when standard specs exist.

## 15. References and Version Scope

The sources below describe the finalized API and applicable HKDF standard:

- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): official KDF API in Java 25; covers JDK 24 preview history and JDK 25 final status.
- [Java SE 25 API — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, delayed provider selection, and thread safety notes.
- [Java SE 25 API — `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): Extract, Expand, and Extract-then-Expand specs.
- [Java SE 25 API — `HKDFParameterSpec.Builder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): `addIKM`, `addSalt`, `extractOnly`, and `thenExpand`.
- [Java Security Standard Algorithm Names — KDF](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): standard names `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`.
- [Oracle JDK Providers Documentation](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): KDF algorithms listed in `SunJCE` and provider selection guidance.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): definition of Extract, Expand, salt, info, output limits, and test vectors.

*Verification scope: 27/11/2026.* `KDF` and `HKDFParameterSpec` are official APIs of Java 25; examples do not require `--enable-preview`. Algorithm lists and providers must be verified on the actual JDK/vendor, especially when the application uses an HSM or PKCS#11. This lesson only covers HKDF for keying material; do not use it in place of password hashing or a complete key exchange protocol.
