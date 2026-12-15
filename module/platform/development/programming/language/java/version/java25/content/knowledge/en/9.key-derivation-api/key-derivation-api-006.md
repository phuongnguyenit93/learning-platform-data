# Deriving SecretKey or Byte Data by Purpose

## 1. From One Root Secret to Multiple Purpose-Specific Keys

A secure connection may need multiple types of keys: a data encryption key, a message authentication key, a metadata protection key, or keys dedicated to each transmission direction. Using the same byte sequence for all purposes makes responsibility separation and key rotation hard to control.

A **Key Derivation Function (KDF)** is a cryptographic function that takes a source of input keying material (*input keying material*, IKM) and suitable parameters to produce new keys or keying data. With Java 25, applications have the standard `javax.crypto.KDF` API to perform this workflow through the JCA provider architecture.

Example of a key schedule:

```mermaid
flowchart TD
    A["Shared secret from ECDH / KEM<br/>or high-entropy IKM"] --> B["HKDF-Extract<br/>IKM + salt"]
    B --> C["PRK<br/>pseudorandom key"]
    C --> D["HKDF-Expand<br/>info + output length"]
    D --> E["SecretKey AES<br/>encryption"]
    D --> F["SecretKey HmacSHA256<br/>authentication"]
    D --> G["Byte material<br/>exporter / protocol"]
```

Each output should be bound to **one specific purpose** via the `info` parameter. When using the same IKM and salt, two different `info` labels produce separate outputs by HKDF design. Protocol participants must agree precisely on IKM, salt, info, algorithm, and length.

The lesson **"Deriving SecretKey or Byte Data by Purpose"** belongs to the **Key Derivation API** chapter of module `JAVA_VERSION_JAVA25`. The content focuses on the finalized Java 25 API, the HKDF algorithm, choosing between `deriveKey` or `deriveData`, purpose-based key separation, and safety conditions for application integration.

### Learning Objectives

After this lesson, you can:

1. Distinguish a KDF from hash functions, random key generation, key agreement, and encryption.
2. Explain HKDF-Extract, HKDF-Expand, IKM, salt, PRK, and info.
3. Use `KDF.getInstance("HKDF-SHA256")` with `HKDFParameterSpec` in Java 25.
4. Choose `deriveKey` to obtain a `SecretKey` or `deriveData` to obtain a `byte[]`.
5. Derive distinct keys for AES, HMAC, or protocol data using dedicated purpose labels.
6. Verify providers, output lengths, compatibility, and parameter errors.
7. Avoid using HKDF directly with weak passwords, mistakenly reusing keys, or leaking key material.

## 2. Official KDF API in Java 25

**JEP 510 — Key Derivation Function API** introduces the KDF API into Java SE 25. The `KDF` and `KDFSpi` classes in the `javax.crypto` package are available since Java 25; `HKDFParameterSpec` in `javax.crypto.spec` is also available since Java 25. This is a standard API, not a preview feature requiring `--enable-preview`.

Core components:

| Component | Role |
| --- | --- |
| `javax.crypto.KDF` | Engine API to request a provider to perform key derivation |
| `javax.crypto.KDFParameters` | Interface grouping initialization parameters for supporting KDF implementations |
| `javax.crypto.KDFSpi` | SPI for providers to implement a KDF algorithm |
| `javax.crypto.spec.HKDFParameterSpec` | Describes Extract, Expand, or Extract-then-Expand parameters for HKDF |
| `javax.crypto.SecretKey` | Represents the derived secret key |
| `java.security.Provider` | Supplies algorithm implementations via JCA |

Java 25 standardizes the following KDF algorithm names in Java Security Standard Algorithm Names:

| Standard Name | Algorithm |
| --- | --- |
| `HKDF-SHA256` | HKDF using HMAC-SHA-256 |
| `HKDF-SHA384` | HKDF using HMAC-SHA-384 |
| `HKDF-SHA512` | HKDF using HMAC-SHA-512 |

The JDK Reference Implementation supplies HKDF implementations in the `SunJCE` provider. Applications should still verify whether the target runtime/provider supports the algorithm name and keying material type in use; third-party providers or other runtimes may offer a different set of services.

**There is no need to write custom HMAC loops or manually slice bytes to build keys** when a compatible KDF implementation is available. Using the JCA API decouples algorithm selection from provider implementation, while allowing provider replacement when an environment requires an HSM or specific cryptographic policy.

### 2.1. Creating a KDF Instance

Basic way to obtain an instance:

```java
import javax.crypto.KDF;

KDF hkdf = KDF.getInstance("HKDF-SHA256");
```

`getInstance` may throw `NoSuchAlgorithmException` if no suitable provider exists. Overloads allow specifying a provider or `KDFParameters` initialization parameters when required by an implementation. For HKDF, Extract/Expand parameters are typically passed into the derivation operation via `HKDFParameterSpec`.

Do not confuse the two parameter types:

- `KDFParameters` is the abstraction for initialization parameters of a KDF implementation.
- `HKDFParameterSpec` is an `AlgorithmParameterSpec` describing IKM, salt, info, and length for a specific HKDF operation.

### 2.2. Java 25, Not Legacy Preview Examples

When practicing on JDK 25, check:

```bash
java --version
javac --version
```

Compile the example at Java 25 source level:

```bash
javac --release 25 HkdfExample.java
java HkdfExample
```

Do not add `--enable-preview` just to use `KDF` or `HKDFParameterSpec`. If a project still compiles with `--release 17` or `--release 21`, these new APIs are not available in that target; evaluate and upgrade the baseline before using them.

## 3. What Does a KDF Do and What Does It Not Do?

### 3.1. A KDF Is a Derivation Step from Existing Key Material

A KDF accepts IKM, optionally salt and context information, and produces output keying material. It is useful when a protocol has a shared secret yet needs multiple independent keys per purpose.

For example: after two parties complete ECDH or KEM, they hold a shared secret. Use HKDF to derive separate AES and HMAC keys:

- `IKM`: shared secret with adequate entropy from the key agreement/encapsulation step.
- `salt`: random data or transcript context specified by the protocol; usually need not be secret.
- `info`: standardized protocol label, version, purpose, transmission direction, or context.
- `length`: number of bytes to generate.
- Output: `SecretKey` or byte array depending on the chosen API.

A KDF **does not create additional entropy** from a weak input. If IKM is a fixed public string or an easily guessed password, HKDF cannot turn it into a strong secret.

### 3.2. Distinguishing from Other Cryptographic APIs

| API / Concept | Primary Job | When to Use |
| --- | --- | --- |
| `SecureRandom` | Generate cryptographic random data | Generating salts, nonces, or random keying material |
| `KeyGenerator` | Generate a new key for a symmetric algorithm | Creating an independent random AES key |
| `KeyAgreement` | Two parties establish a shared secret from private/public keys | ECDH or key agreement mechanisms |
| `KEM` | Encapsulate/decapsulate to establish a shared secret | Protocols using key encapsulation |
| `KDF` | Derive keys/data from IKM and parameters | Splitting a shared secret into purpose-specific keys |
| `Cipher` | Encrypt/decrypt data | AES-GCM, ChaCha20-Poly1305 |
| `Mac` | Generate/verify message authentication codes | HMAC-SHA-256 |
| `MessageDigest` | Compute an unkeyed digest | Hashing content; does not replace KDF for key separation |

Common workflow diagram:

```mermaid
flowchart LR
    A["KeyPair / KEM"] --> B["KeyAgreement / Decapsulation"]
    B --> C["Shared secret"]
    C --> D["KDF / HKDF"]
    D --> E["AES SecretKey"]
    D --> F["HMAC SecretKey"]
    E --> G["Cipher"]
    F --> H["Mac"]
```

`KeyAgreement` or `KEM` creates/establishes a shared secret; `KDF` derives keys serving subsequent operations. Both APIs work together, rather than replacing each other.

### 3.3. A KDF Is Not an Encryption Function

`KDF.deriveKey("AES", spec)` only creates a `SecretKey` object carrying the AES algorithm. It does not encrypt plaintext, does not generate an AES-GCM nonce, and does not authenticate ciphertext by itself. The application must still invoke `Cipher` with the appropriate mode, nonce/IV, AAD, and storage rules.

Likewise, `deriveData` only returns output bytes. It does not automatically turn a byte array into a secure protocol or ensure the application uses the proper length/algorithm.

## 4. Understanding HKDF: Extract, Expand, Salt, and Info

Java 25 supports HKDF per **RFC 5869**. HKDF has two stages that can be used separately or combined.

### 4.1. HKDF-Extract

Extract takes IKM and salt to produce a **pseudorandom key (PRK)**. Conceptually:

```text
PRK = HMAC(salt, IKM)
```

Salt is a public input in many protocols; it is neither a password nor an encryption key. When a protocol supplies no salt, RFC 5869 defines the default value as a zero string matching the hash length. In real applications, follow the protocol specification; when designing a custom key schedule, use salt generated/exchanged and stored under clear rules.

### 4.2. HKDF-Expand

Expand uses PRK and `info` to produce output keying material (OKM) of the desired length:

```text
OKM = HKDF-Expand(PRK, info, length)
```

`info` is application context data, typically public. For instance, a label might identify `order-service/v1/aes-gcm/client-to-server` or `order-service/v1/hmac/server-to-client`. With the same IKM and salt, different info separates outputs by purpose.

HKDF caps maximum output length at **255 times the HMAC output length**. With HKDF-SHA256, the hash length is 32 bytes, giving a theoretical limit of `255 × 32 = 8160` bytes. Do not request an arbitrarily large output just because the limit allows it; derive only the exact length needed by the algorithm or protocol.

### 4.3. Extract-then-Expand in One Operation

In common cases, the application does not need to keep the PRK separately. Use the builder:

```java
var spec = HKDFParameterSpec.ofExtract()
        .addIKM(inputKeyMaterial)
        .addSalt(salt)
        .thenExpand(info, 32);
```

`thenExpand(info, length)` creates the parameter spec for both Extract and Expand. This is usually the easiest option when starting with initial IKM and wanting to derive the target key directly.

### 4.4. Extract-only and Expand-only

The API also supports cases where the two stages must be split:

| Parameter Creation | Purpose |
| --- | --- |
| `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).extractOnly()` | Performs Extract only to obtain PRK |
| `HKDFParameterSpec.expandOnly(prk, info, length)` | Expands from an existing PRK |
| `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).thenExpand(info, length)` | Performs both stages |

Only split the two stages when the protocol needs to share PRK across a key schedule or has multiple explicitly defined Expand steps. Typically there is no need to persist PRK into a database or log. PRK remains sensitive keying material; manage it as a secret.

### 4.5. Adding Multiple Parts of IKM or Salt

`HKDFParameterSpec.Builder` allows calling `addIKM` and `addSalt` multiple times. This is useful when IKM has multiple components or one component resides in a non-extractable `SecretKey`, such as cryptographic hardware. The provider must support that type of keying material.

The builder is not thread-safe. After calling `thenExpand` or `extractOnly`, the created spec object is immutable per the API. Never share a mutable builder across multiple threads.


## 5. Choosing `deriveKey` or `deriveData`?

`KDF` has two ways to return results:

| Method | Return Type | Suitable When |
| --- | --- | --- |
| `deriveKey(String alg, AlgorithmParameterSpec spec)` | `SecretKey` | The result is a key used with `Cipher`, `Mac`, or another cryptographic API |
| `deriveData(AlgorithmParameterSpec spec)` | `byte[]` | The protocol requires raw keying material or a derived byte sequence |

### 5.1. Prefer SecretKey for Cryptographic Operations

Example deriving a 256-bit AES key:

```java
var spec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

SecretKey aesKey = KDF.getInstance("HKDF-SHA256")
        .deriveKey("AES", spec);
```

The two algorithm parameters have different meanings:

- `"HKDF-SHA256"` is the KDF algorithm executing the derivation process.
- `"AES"` is the algorithm of the output `SecretKey` object.

The length `32` in `thenExpand` is in **bytes**, corresponding to 256 bits. For HMAC-SHA-256, a 32-byte output is also an appropriate size to construct an HMAC key. Always choose length according to the target algorithm and protocol specification.

`SecretKey` lets the provider keep the key in opaque form or bound to a device/hardware if supported by the provider. Do not call `getEncoded()` just to log or inspect the key; for non-extractable keys, this method may return `null`.

### 5.2. Use byte[] When the Protocol Truly Requires Raw Material

Example generating 32 bytes of derived data:

```java
var spec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

byte[] keyingMaterial = KDF.getInstance("HKDF-SHA256")
        .deriveData(spec);

try {
    // Use keyingMaterial strictly per protocol specification.
} finally {
    java.util.Arrays.fill(keyingMaterial, (byte) 0);
}
```

`deriveData` returns raw data. The API may throw `UnsupportedOperationException` if output keying material is non-extractable. The byte array is sensitive data; keep it only as long as necessary, never write it to logs, never include it in exception messages, and clear it on a best-effort basis after use.

`Arrays.fill` does not guarantee clearing every copy the JVM, JIT, or provider may have created during processing. If keying material needs hardware protection or you want to avoid exposing bytes on the application heap, prefer `deriveKey` and a provider supporting opaque/non-extractable keys.

### 5.3. Do Not Convert SecretKey to byte[] Unnecessarily

Avoid doing this by default:

```java
SecretKey key = hkdf.deriveKey("AES", spec);
byte[] raw = key.getEncoded();
SecretKey duplicate = new SecretKeySpec(raw, "AES");
```

This can export key material out of the provider, create extra copies of the secret, and defeat the benefits of an opaque key object. Pass `SecretKey` directly to `Cipher` or `Mac`. Only extract a byte array when the protocol contract or target API truly demands it.

## 6. Java 25 Example: Separating AES and HMAC Keys from the Same IKM

Suppose an application needs two keys from the same shared secret: an AES key for encryption and an HMAC key for authentication. We share IKM and salt, but **use two different info labels** to separate purposes.

```java
// HkdfKeySeparation.java — Java 25, no preview required
import java.nio.charset.StandardCharsets;
import java.security.InvalidAlgorithmParameterException;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HkdfKeySeparation {

    private static SecretKey derive(
            byte[] ikm,
            byte[] salt,
            String purpose,
            String keyAlgorithm,
            int outputLength)
            throws NoSuchAlgorithmException,
                   InvalidAlgorithmParameterException {

        byte[] info = purpose.getBytes(StandardCharsets.UTF_8);

        var spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, outputLength);

        // Create a local KDF for this derivation.
        KDF hkdf = KDF.getInstance("HKDF-SHA256");
        return hkdf.deriveKey(keyAlgorithm, spec);
    }

    public static void main(String[] args) throws Exception {
        // Random data solely for API demonstration.
        // Real applications typically obtain IKM from KeyAgreement/KEM or
        // a securely managed high-entropy key material source.
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        SecureRandom random = new SecureRandom();
        random.nextBytes(ikm);
        random.nextBytes(salt);

        try {
            SecretKey encryptionKey = derive(
                    ikm,
                    salt,
                    "order-platform/v1/aes-gcm/encryption",
                    "AES",
                    32);

            SecretKey authenticationKey = derive(
                    ikm,
                    salt,
                    "order-platform/v1/hmac/authentication",
                    "HmacSHA256",
                    32);

            System.out.println("Encryption key algorithm: "
                    + encryptionKey.getAlgorithm());
            System.out.println("Authentication key algorithm: "
                    + authenticationKey.getAlgorithm());

        } finally {
            // Best-effort clear of the IKM copy held by the application.
            Arrays.fill(ikm, (byte) 0);
            // Salt is not a secret; the application may need to store/exchange it.
        }
    }
}
```

Compile and run:

```bash
javac --release 25 HkdfKeySeparation.java
java HkdfKeySeparation
```

Expected output:

```text
Encryption key algorithm: AES
Authentication key algorithm: HmacSHA256
```

Points to note:

1. `ikm` in the example is randomly generated for demo purposes only; in a real protocol, both sides need the same IKM via an authenticated secret agreement/establishment mechanism.
2. `salt` does not need secrecy, yet the recipient must have the exact salt value to reproduce the key. When storing ciphertext or session state, store salt/version metadata per protocol design.
3. The `info` string is a domain separation label, not a secret. Use stable constants/encodings, including protocol version and purpose.
4. Both output keys have distinct purposes. Do not use the AES key for HMAC or vice versa.
5. The example only derives keys; when encrypting with AES-GCM, the application must still generate compliant nonces and ensure nonces never repeat under the same key.

### 6.1. Rules for Constructing Unambiguous Info

A label like `order-platform/v1/aes-gcm/encryption` works well when components are constants. If `info` is built from multiple variable fields, avoid arbitrary string concatenation where two different field sets produce the same string. Use a disciplined encoding, such as length-prefixing or a specified serialization structure.

Dimensions that may be included in info when required by the protocol:

- Protocol name and version.
- Target output algorithm or key type.
- Transmission direction `client-to-server` / `server-to-client`.
- Participant role.
- Purpose such as `encryption`, `authentication`, or `exporter`.

Both sides must produce the exact same byte sequence. Do not introduce locale-dependent formatting, varying delimiters, or casing differences across implementations.

### 6.2. Using SecretKey with Target APIs

After derivation, pass the key object directly to JCA. Example using the HMAC key:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(authenticationKey);
byte[] tag = mac.doFinal(payload);
```

With the AES key, the encryption API can accept `encryptionKey`:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(Cipher.ENCRYPT_MODE, encryptionKey,
        new GCMParameterSpec(128, nonce));
cipher.updateAAD(aad);
byte[] ciphertext = cipher.doFinal(plaintext);
```

This is an illustrative integration snippet; `nonce` must be generated/managed so it **never repeats with the same AES-GCM key**, and `aad` must match byte-for-byte on both sides. Store the nonce and required metadata alongside ciphertext; KDF does not generate nonces or manage their lifecycle.

## 7. Deriving Raw Data for Protocols or Exporters

There are cases where a target API requires byte material rather than a `SecretKey`, such as a protocol exporter or custom derived format. In that case use `deriveData`, keeping the output in memory as briefly as possible.

Helper example:

```java
import java.nio.charset.StandardCharsets;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

static byte[] deriveExporter(
        byte[] ikm,
        byte[] salt,
        String label,
        int length) throws Exception {

    var spec = HKDFParameterSpec.ofExtract()
            .addIKM(ikm)
            .addSalt(salt)
            .thenExpand(label.getBytes(StandardCharsets.UTF_8), length);

    return KDF.getInstance("HKDF-SHA256").deriveData(spec);
}
```

The caller is responsible for clearing the byte array after use:

```java
byte[] exporter = deriveExporter(
        ikm, salt, "example-protocol/v1/exporter", 32);

try {
    // Pass exporter into the specified target API.
} finally {
    Arrays.fill(exporter, (byte) 0);
}
```

Do not use `deriveData` merely because `byte[]` feels easier to manipulate than `SecretKey`. Prefer `deriveKey` if the output is a key consumed by JCA; use raw data when the target API strictly requires bytes or when the protocol explicitly defines how to interpret them.

## 8. Providers, Compatibility, and Object Lifecycle

### 8.1. Checking Provider Algorithm Support

`KDF` is a JCA engine class. `getInstance` locates a provider implementing the requested algorithm name. With the Java 25 JDK Reference Implementation, `SunJCE` supplies HKDF; other environments may install different providers or algorithm-restriction policies.

Example error handling when an algorithm does not exist:

```java
try {
    KDF hkdf = KDF.getInstance("HKDF-SHA256");
    // Perform deriveKey/deriveData with a valid parameter spec.
} catch (java.security.NoSuchAlgorithmException ex) {
    throw new IllegalStateException(
            "Runtime lacks a provider supporting HKDF-SHA256", ex);
}
```

`NoSuchAlgorithmException` indicates no matching implementation was found. `InvalidAlgorithmParameterException` indicates the provider rejected the parameter spec or requested algorithm/length combination. Never catch these exceptions and silently fall back to a plain hash or weaker algorithm.

### 8.2. Do Not Hard-Code Providers Unless Required

Normally, use:

```java
KDF hkdf = KDF.getInstance("HKDF-SHA256");
```

JCA selects a suitable provider from the registered list. Only specify a provider explicitly when required by security policy, certification, HSM, or system deployment. Hard-coding `"SunJCE"` can prevent the application from running on another runtime even if that runtime has a compatible provider.

When no provider is specified, `KDF` performs **delayed provider selection**: provider selection can be deferred until `deriveKey`/`deriveData` so the actual key material—such as a non-extractable `SecretKey` from a hardware device—is considered. Therefore, do not call `getProviderName()` or `getParameters()` before the derivation operation if you need a provider capable of handling specific key material; once derivation selects the provider, you may query the provider name for operational logging.

### 8.3. KDF and Builders Are Not Thread-Safe

Per the Java SE 25 API:

- `KDF` is not thread-safe unless a specific implementation explicitly documents an exception.
- `HKDFParameterSpec.Builder` is not thread-safe.
- A built parameter spec is immutable per the API.

A manageable pattern is creating `KDF` and the builder scoped to the derivation operation as in the previous examples, or synchronizing explicitly if the application genuinely shares an instance. Never put a mutable `KDF` in a static singleton and call it concurrently from multiple requests without control.

### 8.4. When Is a Custom Provider Needed?

A provider can implement a KDF service via `javax.crypto.KDFSpi`. This suits cryptographic library vendors, HSM integrations, or an additional standardized and evaluated KDF algorithm. Most applications should use built-in implementations from trusted providers rather than writing `KDFSpi` or implementing algorithms themselves.

## 9. Do Not Use HKDF in Place of Password Hashing

HKDF is designed for **input keying material with adequate entropy**, such as a shared secret from ECDH/KEM or a securely generated and protected master secret. It is very fast; hence it is unsuitable for resisting user password guessing.

| Input Source | Approach |
| --- | --- |
| Shared secret from key agreement/KEM | HKDF is an appropriate choice to separate keys by purpose |
| Random master secret, securely managed | HKDF can derive subkeys by protocol/context |
| Human-chosen password | Use password hashing/KDF intentionally slowing brute-force, e.g., Argon2id or scrypt; PBKDF2 when required by policy/compatibility |
| Fixed string or public ID | Lacks adequate secret entropy; HKDF does not turn it into a secret |
| Public nonce/IV or public salt | Do not use them alone as secret IKM |

In Java 25, the standard KDF algorithm list specified for `KDF` is `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`. `PBKDF2WithHmacSHA256` belongs to the `SecretKeyFactory` service group, not an HKDF name in `KDF`. If the application needs password-based derivation, select an appropriate password KDF implementation, configure salt and cost per current policy, and store parameters for later verification/upgrading.

**Do not do this:**

```java
// Wrong purpose: HKDF is not password hashing.
byte[] passwordBytes = password.getBytes(StandardCharsets.UTF_8);
var spec = HKDFParameterSpec.ofExtract()
        .addIKM(passwordBytes)
        .thenExpand(info, 32);
byte[] key = KDF.getInstance("HKDF-SHA256").deriveData(spec);
```

A low-entropy password can be tested offline in huge batches. HKDF has no cost factor to make each guess resource-intensive like dedicated password KDFs do. Never replace password hashing with `SHA-256(password)` or HKDF.

## 10. Security Rules When Designing a Key Schedule

### 10.1. Choose IKM from the Right Source

- Use a shared secret with suitable entropy from a designed and authenticated key establishment mechanism.
- Never use public keys, nonces, correlation IDs, tenant IDs, or public data as IKM.
- Never hard-code master keys in source code, Docker images, YAML configs, or repositories.
- If IKM comes from an HSM/PKCS#11 or hardware provider, verify the provider supports accepting `SecretKey` directly via `addIKM(SecretKey)`.

A KDF does not authenticate protocol participants. If a shared secret comes from an unauthenticated key exchange, deriving keys does not fix a man-in-the-middle risk.

### 10.2. Salt and Info Are Not the Same

| Parameter | Purpose | Needs Secrecy? | Rule |
| --- | --- | --- | --- |
| IKM | Source of keying material | **Yes** in secret-based scenarios | Protect source, never log or leak |
| Salt | Extract input assisting derivation independence | Usually **no** | Per protocol; store/transmit with metadata if reproduction is needed |
| Info | Binds output to application, version, and purpose | **No** | Use clear labels, stable encoding |
| Output length | Number of bytes to derive | No | Exact length required by target algorithm |

Salt is not a password, an AES IV, or a secret key. Changing salt changes the output, so parties must use the same salt to reproduce the same key. `info` should differ per purpose, such as encryption key vs. HMAC key, as well as both transmission directions if the protocol distinguishes them.

### 10.3. Key Separation and Domain Separation

If the same IKM serves multiple tasks, do not call HKDF repeatedly with the same salt, info, and length expecting different keys. Identical inputs deterministically produce identical outputs. Assign distinct labels:

```text
protocol/v1/aes-gcm/client-to-server
protocol/v1/aes-gcm/server-to-client
protocol/v1/hmac/client-to-server
protocol/v1/exporter/session-metadata
```

The labels above are examples. Lock down a shared vocabulary and encoding across all implementations. When bumping protocol version, key schedule changes must be documented in the specification; never append arbitrary strings on one side causing the two parties to derive different keys.

### 10.4. Key Management, Logging, and Memory

- Never log IKM, PRK, output keys, `SecretKey.getEncoded()`, passwords, or derived byte arrays.
- Never put key material in exception messages, metric labels, tracing attributes, or telemetry payloads.
- Prefer `SecretKey` and providers keeping keys opaque whenever possible.
- If `byte[]` is unavoidable, limit lifetime and best-effort clear with `Arrays.fill` after use; recognize the JVM/provider may still hold copies.
- Use a secret manager, keystore, or HSM per system requirements; KDF is not a key storage vault.
- Log key version, algorithm, provider, and necessary public metadata; never log secrets.
- Have a rotation plan: rotate IKM/key version or salt/info per protocol, storing sufficient metadata to read older data during transition windows.

### 10.5. KDF Does Not Replace Target Algorithm Rules

If using a derived AES-GCM key, you still need a unique nonce per encryption under the same key, authentication tag verification upon decryption, and proper AAD management per protocol. If using HMAC, you must still verify MACs via appropriate APIs and comparison methods. KDF only supplies keying material; it does not create a secure protocol by itself.

## 11. Testing with Standard Vectors and Testing Key Separation

### 11.1. Testing RFC 5869 HKDF-SHA256

A solid test should verify the implementation matches a published RFC 5869 vector. Test case 1 uses a 22-byte IKM of value `0b`, a 13-byte salt, a 10-byte info, and a 42-byte output.

```java
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;

class HkdfRfc5869Test {

    @Test
    void matchesRfc5869Sha256TestCase1() throws Exception {
        byte[] ikm = HexFormat.of().parseHex("0b".repeat(22));
        byte[] salt = HexFormat.of().parseHex(
                "000102030405060708090a0b0c");
        byte[] info = HexFormat.of().parseHex(
                "f0f1f2f3f4f5f6f7f8f9");
        byte[] expected = HexFormat.of().parseHex(
                "3cb25f25faacd57a90434f64d0362f2a"
              + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
              + "34007208d5b887185865");

        var spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 42);

        byte[] actual = KDF.getInstance("HKDF-SHA256")
                .deriveData(spec);

        assertArrayEquals(expected, actual);
    }
}
```

The test requires JDK 25 and JUnit 5. This vector checks both Extract and Expand stages; it does not prove the entire application protocol or key management is secure.

### 11.2. Testing That Two Purposes Produce Two Distinct Outputs

In tests, use the same IKM/salt but different info labels:

```java
import java.security.MessageDigest;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;

class HkdfSeparationTest {

    private static byte[] derive(
            byte[] ikm, byte[] salt, String label) throws Exception {

        var spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(label.getBytes(java.nio.charset.StandardCharsets.UTF_8),
                        32);

        return KDF.getInstance("HKDF-SHA256").deriveData(spec);
    }

    @Test
    void purposeLabelsSeparateOutputs() throws Exception {
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];

        java.util.Arrays.fill(ikm, (byte) 0x2a);
        java.util.Arrays.fill(salt, (byte) 0x5c);

        byte[] encryption = derive(
                ikm, salt, "service/v1/encryption");
        byte[] authentication = derive(
                ikm, salt, "service/v1/authentication");

        assertFalse(MessageDigest.isEqual(encryption, authentication));

        java.util.Arrays.fill(encryption, (byte) 0);
        java.util.Arrays.fill(authentication, (byte) 0);
        java.util.Arrays.fill(ikm, (byte) 0);
    }
}
```

This test verifies key separation in a test environment; **never use a fixed IKM in production**. In production, the IKM source must have adequate entropy and be protected. Also add tests verifying that identical IKM/salt/info/length produce identical outputs across compatible implementations if the protocol requires both sides to reproduce the same key.

### 11.3. What to Test Beyond Vectors

- Whether the production provider/runtime has `HKDF-SHA256` (or the configured algorithm).
- Whether `deriveKey("AES", spec)` returns the requested key algorithm and length.
- Whether lengths exceeding the HKDF limit are rejected.
- Whether `info` carries exact version/purpose/direction across parties.
- Whether IKM/salt metadata are exchanged/stored sufficiently to reproduce keys when required by the protocol.
- Whether rotation can still read older-version data during the transition window.
- Whether secrets are absent from logs, exceptions, metrics, and traces.

## 12. Error Diagnostics and Operational Scenarios

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `NoSuchAlgorithmException: HKDF-SHA256` | Provider/runtime lacks registered implementation or running older JDK | Verify JDK 25, provider, and standard name; test directly on production runtime |
| `InvalidAlgorithmParameterException` | Wrong parameter spec, invalid length, or unsupported combination by provider | Check `HKDFParameterSpec`, IKM/salt, key algorithm, and length |
| `IllegalArgumentException` when building `thenExpand` | Output length is not greater than 0 | Use a positive byte length matching the target algorithm |
| `UnsupportedOperationException` from `deriveData` | Output keying material is non-extractable | Use `deriveKey` if the provider can keep the key opaque; verify provider capability |
| Two sides produce different keys | IKM, salt, info, output length, algorithm, or encoding mismatch | Compare public metadata and byte sequences; never log secrets |
| Two purposes produce the same key | Reusing the same info/length with the same IKM and salt | Create distinct domain separation labels per purpose/direction |
| `SecretKey.getEncoded()` returns `null` | Provider holds a non-extractable key | This may be the intended security behavior; pass key directly to cryptographic APIs |
| Works locally but fails in container | JDK/provider in image differs from dev environment | Check image digest, JDK vendor/version, and provider list |
| Errors/instability when using KDF from multiple threads | Sharing a non-thread-safe engine | Create a separate instance per operation or synchronize |
| AES-GCM data fails to decrypt after rotation | Missing key version/salt/info or wrong nonce/AAD | Version metadata and retain older key reading capability during transition |
| Output unchanged across two calls | HKDF is deterministic for identical inputs/parameters | If a different key is needed, change IKM or context/salt per protocol; do not expect KDF to randomize |
| Brute-force remains fast with passwords | HKDF is not password hashing | Use Argon2id/scrypt or an appropriate password KDF |

### 12.1. Layered Diagnostics

When derivation fails, separate four areas:

1. **IKM source:** is it truly a secret with sufficient entropy? Was it empty, truncated, re-encoded, or reordered?
2. **HKDF parameters:** do salt, info, and output length match the specification? Do both sides have identical bytes, not just visually similar strings?
3. **Provider/runtime:** is JDK 25 used at compile and runtime? Does the provider support the required HKDF name and key type?
4. **Output usage:** does the target API accept the algorithm/length? Are nonce, AAD, MAC framing, and version metadata managed separately?

Never resolve compatibility errors by silently falling back to raw SHA-256, MD5, DES, or a homegrown algorithm. If a provider does not support a requirement, select an evaluated compatible provider or adjust deployment per security policy.

## 13. Practice Exercises

### Exercise 1 — Deriving Separate AES and HMAC Keys

Use a high-entropy IKM, a shared salt, and two info labels:

- `demo/v1/aes-gcm/encryption` for a 32-byte AES `SecretKey`.
- `demo/v1/hmac/authentication` for a 32-byte HmacSHA256 `SecretKey`.

Print the algorithm names of both keys; never print `getEncoded()` or key contents.

**Criteria:** use `KDF.getInstance("HKDF-SHA256")` and `deriveKey`; two distinct labels; no preview flag required.

### Exercise 2 — Deriving Raw Exporter Bytes

Use `deriveData` to generate 32 bytes of exporter material under the label `demo-protocol/v1/exporter`. Keep the byte array scoped briefly and best-effort clear it once the target API finishes using it.

**Criteria:** explain why raw bytes require tighter protection on the application heap and why `deriveKey` is usually better when the output is a JCA key.

### Exercise 3 — Separating Keys by Transmission Direction

Derive two keys for `client-to-server` and `server-to-client` from the same IKM/salt. Write tests verifying the outputs differ, then verify both sides follow the exact same label convention.

**Criteria:** domain separation includes version, purpose, and direction; never share one key across both directions when the protocol requires independence.

### Exercise 4 — Verifying RFC 5869

Run test vector 1 from Section 11.1 on JDK 25. If results differ, verify input bytes in hex, addIKM/addSalt order, info, and output length before suspecting the provider.

**Criteria:** output matches the exact 42 bytes of RFC 5869.

### Exercise 5 — Choosing the Right Tool for Passwords

Write a short design note explaining why `HKDF-SHA256` must not be called directly on login passwords, and propose a password hashing/KDF with an appropriate cost for product requirements.

**Criteria:** distinguish password hashing from HKDF for shared secrets; note explicitly that `PBKDF2WithHmacSHA256` belongs to `SecretKeyFactory` rather than an HKDF name in `KDF`.

### Self-Assessment Questions

1. Which package does `KDF` belong to in Java 25 and which JEP standardized the API?
2. What are the three standard HKDF names included in Java SE 25?
3. What are the roles of IKM, salt, PRK, info, and OKM?
4. Why do identical IKM/salt/info/length always yield identical results?
5. How does `deriveKey` differ from `deriveData` in return type and key material management?
6. Why does `HKDFParameterSpec.thenExpand` take length in bytes?
7. What is the theoretical maximum output length in bytes for HKDF-SHA256?
8. Why do AES keys and HMAC keys need separate info labels?
9. Why can `SecretKey.getEncoded()` return `null` without being an error?
10. Why should HKDF not be used for password hashing?
11. Until when can provider selection be delayed and why should provider name not be queried too early with non-extractable keys?
12. Why should `KDF` and `HKDFParameterSpec.Builder` not be shared across threads without control?
13. Is salt secret? What must be stored for two parties to reproduce the same key?
14. Does KDF itself guarantee unique AES-GCM nonces or authenticate peers in key exchange?

## 14. Implementation Checklist and Official Documentation

### 14.1. Code Review Checklist

- [ ] Use the official Java 25 `javax.crypto.KDF` and `HKDFParameterSpec` API; do not enable `--enable-preview` for the KDF API.
- [ ] Use standard algorithm names `HKDF-SHA256`, `HKDF-SHA384`, or `HKDF-SHA512`.
- [ ] IKM has high entropy and comes from an authenticated/securely managed source.
- [ ] Salt and info serve distinct roles and are exchanged/stored per protocol.
- [ ] Info labels carry version, purpose, and direction as needed; encoding matches across parties.
- [ ] Output length matches the target algorithm and stays within HKDF limits.
- [ ] Use `deriveKey` when output is a JCA key; only use `deriveData` when the protocol genuinely requires raw bytes.
- [ ] Never log, serialize, or attach key material to telemetry.
- [ ] Production provider/runtime is tested; no fallback to weak algorithms when an implementation is missing.
- [ ] KDF/builder instances are not shared concurrently without synchronization.
- [ ] Passwords are processed by an appropriate password hashing/KDF rather than HKDF directly.
- [ ] Tests cover RFC 5869 vectors, key separation, provider capabilities, and rotation.

### 14.2. Official References

- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): finalization of the KDF API in Java 25.
- [Java SE 25 API — javax.crypto.KDF](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, provider selection, and concurrency.
- [Java SE 25 API — javax.crypto.KDFParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDFParameters.html): abstraction for KDF initialization parameters.
- [Java SE 25 API — javax.crypto.KDFSpi](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDFSpi.html): SPI for providers implementing KDF.
- [Java SE 25 API — HKDFParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): Extract, Expand, and Extract-then-Expand.
- [Java SE 25 JCA Reference Guide — The KDF Class](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): HKDF, SunJCE provider, and AES SecretKey derivation example.
- [Java Security Standard Algorithm Names — KDF Algorithms](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): HKDF-SHA256/SHA384/SHA512 names.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF)](https://www.rfc-editor.org/rfc/rfc5869): algorithm and test vectors.

**Conclusion:** Java 25 provides a standard API to derive keys or byte material using a KDF, with HKDF as the built-in choice supported in the JDK. Choose `deriveKey` when a `SecretKey` is needed for cryptographic APIs; choose `deriveData` when the protocol requires raw bytes. The security of the output depends on the quality of IKM, salt, info, provider, and post-derivation key management. Separating purposes with stable labels, testing with standard vectors, and never replacing password hashing with HKDF ensure Java applications use key material properly and remain compatible across environments.
