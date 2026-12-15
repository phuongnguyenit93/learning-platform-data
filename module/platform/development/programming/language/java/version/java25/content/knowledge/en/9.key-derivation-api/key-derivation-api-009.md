# Managing Key Material Lifecycle, Sensitive Data, and Provider Errors

## 1. Goal: Deriving Keys Properly and Managing Secrets

A Java application may need multiple keys from a single root secret: a data encryption key, an authentication key, per-session keys, or a key dedicated to one protocol. Creating one key and reusing it for every purpose blurs security boundaries. Manually concatenating bytes, hashing, or chaining HMAC ad hoc easily produces an algorithm lacking complete design and verification.

A **Key Derivation Function (KDF)** solves the problem of deriving keying material from a cryptographic input (*input keying material*, IKM) and additional parameters. In Java 25, the standard API is **`javax.crypto.KDF`**, finalized under **JEP 510**. The JDK Reference Implementation implements **HKDF** in the SunJCE provider, with standard names **`HKDF-SHA256`**, **`HKDF-SHA384`**, and **`HKDF-SHA512`**. This API is an official feature and does not require `--enable-preview`. [JEP 510](https://inside.java/2025/09/24/jdk25-security-enhancements/) [Java SE 25 KDF API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html) [Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html)

The lesson **Managing Key Material Lifecycle, Sensitive Data, and Provider Errors** belongs to the **Key Derivation API** chapter in module **JAVA_VERSION_JAVA25**. Its focus is handling secret data before, during, and after derivation; selecting the right provider; and reacting when algorithms, parameters, or key types are unsupported.

### After This Lesson, Learners Can

1. Distinguish IKM, salt, PRK, `info`, and output keying material (OKM).
2. Use `KDF`, `HKDFParameterSpec`, and `SecretKey` to derive keys in Java 25.
3. Choose `deriveKey()` or `deriveData()` based on the key-consuming API's requirements.
4. Design `info` to separate keys by application, protocol, and purpose.
5. Manage byte arrays, `SecretKey`, data copies, and when to destroy keying material.
6. Work with non-exportable keys from an HSM/provider and understand delayed provider selection.
7. Classify `NoSuchAlgorithmException`, `NoSuchProviderException`, `InvalidAlgorithmParameterException`, and `UnsupportedOperationException` errors.
8. Test against standard vectors, verify provider capabilities, and establish safe error-handling workflows.

> **Version scope:** The KDF API is an official API in Java 25 per JEP 510. The API was previewed in Java 24 under JEP 478, but examples in this lesson use the finalized Java 25 API without enabling preview flags.

## 2. What Does a KDF Do?

A KDF creates new keying material from available cryptographic inputs. For instance, after a Diffie–Hellman key agreement or another key exchange workflow, two parties hold a shared secret. A KDF turns that secret into one or more keys with specific format, length, and purpose.

~~~mermaid
flowchart TD
    A[Input Keying Material - IKM] --> E[HKDF-Extract]
    B[Optional Salt] --> E
    E --> C[PRK - pseudorandom key]
    C --> F[HKDF-Expand]
    D[Info: context / purpose] --> F
    F --> G[Output keying material]
    G --> H[SecretKey for AES]
    G --> I[SecretKey for HMAC]
~~~

A KDF **does not create secrets out of thin air**. Output quality depends on the IKM source and parameter selection. If the input has low entropy, a KDF cannot turn it into a high-entropy secret on its own.

### 2.1. Distinguishing the Components

| Component | Full Name | Role | Must Be Kept Secret? |
| --- | --- | --- | --- |
| IKM | Input Keying Material | Input secret, e.g., shared secret from key agreement or root key | Yes |
| Salt | Input salt | Parameter assisting Extract, typically a non-secret random value | Usually no |
| PRK | Pseudorandom Key | Result of Extract, serving as input to Expand | Yes |
| `info` | Context/application-specific information | Binds output to protocol, version, algorithm, purpose, or direction | Usually no |
| OKM | Output Keying Material | Output material of the requested length | Yes if used as a key |

Never put IKM, PRK, OKM, or key bytes into logs, exception messages, metric labels, or support reports. Salt and `info` are usually not secret, though they may still contain identifiers or metadata requiring protection under data policy.

### 2.2. How KDF Differs from Other Cryptographic APIs

| API / Concept | Job | When to Use |
| --- | --- | --- |
| `KeyPairGenerator` | Generate public/private key pairs | Initializing asymmetric keys |
| `KeyAgreement` | Two parties establish a shared secret | During key exchange |
| `KeyGenerator` | Generate a random key for an algorithm | Need a fresh independent key |
| `KDF` | Derive keys from IKM and context | Creating purpose-specific keys from an existing secret |
| `Cipher` | Encrypt/decrypt data | Performing encryption operations |
| `Mac` | Generate/verify message authentication codes | Checking integrity/authenticity |
| Password hashing / password-based KDF | Store or verify user passwords | User authentication |

A KDF does not replace `Cipher`, `Mac`, `KeyAgreement`, or key management systems. It is one link in the cryptographic chain.

## 3. Java 25 KDF API: Key Classes to Know

The standard API sits in module `java.base`, packages `javax.crypto` and `javax.crypto.spec`.

| Type | Role |
| --- | --- |
| `javax.crypto.KDF` | Instantiate a KDF and invoke derivation operations |
| `javax.crypto.KDFParameters` | Group initialization parameters for a KDF/provider |
| `javax.crypto.KDFSpi` | SPI for providers to implement a KDF algorithm |
| `javax.crypto.spec.HKDFParameterSpec` | Describe Extract, Expand, or Extract-then-Expand |
| `javax.crypto.SecretKey` | Represent an output secret key or key-form IKM |
| `javax.security.auth.Destroyable` | API to destroy sensitive material if supported by the implementation |

### 3.1. Two API Stages

**Initializing KDF:**

~~~java
KDF hkdf = KDF.getInstance("HKDF-SHA256");
~~~

**Describing inputs and deriving:**

~~~java
AlgorithmParameterSpec params =
    HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

SecretKey key = hkdf.deriveKey("AES", params);
~~~

`KDF.getInstance(...)` chooses the algorithm and may accept a provider/`KDFParameters`. `HKDFParameterSpec` describes the input material and specific operation for the derive call. These two parameter types serve **two different levels**: KDF/provider initialization parameters versus data parameters for a derivation operation.

### 3.2. deriveKey() and deriveData()

| Method | Return Type | When to Choose |
| --- | --- | --- |
| `deriveKey(String alg, AlgorithmParameterSpec spec)` | `SecretKey` | Key-consuming API accepts `SecretKey`, e.g., `Cipher.init(...)` or `Mac.init(...)` |
| `deriveData(AlgorithmParameterSpec spec)` | `byte[]` | Application genuinely needs byte-form raw keying material |

Prefer `deriveKey()` whenever possible. `SecretKey` keeps key representation within JCA's abstraction and lets the provider manage keying material its own way. With HSMs or providers holding non-exportable keys, `deriveData()` may throw `UnsupportedOperationException`; never force keys out into bytes just for convenient debugging.

## 4. HKDF: Extract and Expand

Java 25 supplies HKDF per **RFC 5869**, based on HMAC.

### 4.1. Extract

`HKDF-Extract(salt, IKM)` takes IKM and an optional salt and produces a PRK.

- IKM is usually a shared secret with good entropy.
- Salt is usually a non-secret random value.
- When salt is absent, RFC 5869 specifies using a zero string matching the hash output length.
- Salt can be stored alongside metadata needed to reproduce keys; it does not need secrecy like IKM.

### 4.2. Expand

`HKDF-Expand(PRK, info, L)` uses PRK and `info` to produce OKM of length `L` bytes.

- `info` binds the output to a specific context or application.
- Identical IKM/salt with different `info` produces keying material separated by purpose.
- `L` is the number of output bytes; choose the exact length matching the target algorithm.
- With HKDF, the output limit is `255 × HashLen` bytes. Providers enforce this limit.

With HKDF-SHA256, `HashLen` is 32 bytes, so the theoretical limit is 8,160 bytes. Do not derive an unnecessarily huge block just because of this limit; applications should request the exact key or data length specified by the protocol. [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869.html) [HKDFParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html)

### 4.3. Salt and Info Have Different Roles

| Parameter | Used For | Example |
| --- | --- | --- |
| Salt | Assisting Extract, creating independence across derivations | Public nonce or per-session random bytes |
| `info` | Domain separation, identifying output purpose | `orders/v1/aes-gcm/encryption-key` |
| IKM | Secret source | Shared secret from key agreement |

Do not swap salt and `info`. `info` is not a secret input and cannot replace IKM. Also do not reuse one arbitrary string across all protocols; establish stable encoding and domain label conventions.

## 5. Example: Deriving an AES Key in Java 25

The following example uses a random IKM solely to illustrate the API. In real systems, IKM typically comes from a key agreement workflow, KMS/HSM, or a high-entropy, authenticated keying material source.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfAesExample {

    private static SecretKey deriveAesKey(
            byte[] ikm,
            byte[] salt,
            byte[] info) throws GeneralSecurityException {

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        var params = HKDFParameterSpec.ofExtract()
            .addIKM(ikm)
            .addSalt(salt)
            .thenExpand(info, 32);

        return hkdf.deriveKey("AES", params);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        SecureRandom random = new SecureRandom();
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];

        random.nextBytes(ikm);
        random.nextBytes(salt);

        byte[] info =
            "inventory/v1/aes-gcm/encryption-key"
                .getBytes(StandardCharsets.UTF_8);

        SecretKey key = null;

        try {
            key = deriveAesKey(ikm, salt, info);
            System.out.println("Key algorithm: " + key.getAlgorithm());
        } finally {
            Arrays.fill(ikm, (byte) 0);
            Arrays.fill(salt, (byte) 0);

            if (key != null) {
                try {
                    key.destroy();
                } catch (javax.security.auth.DestroyFailedException ex) {
                    // Production: emit a redacted operational event; never log key bytes.
                }
            }
        }
    }
}
~~~

In the example, `32` output bytes fit an AES-256 key. `deriveKey("AES", ...)` returns a `SecretKey`, with no need to convert the key into a string or print it to the console.

### 5.1. What the Example Does Not Prove

- Generating IKM with `SecureRandom` does not replace a key exchange protocol between two parties.
- Salt need not be secret, yet must be stored/exchanged so keys can be reproduced when required by the protocol.
- `key.destroy()` is an effort to release key material; it does not guarantee every internal copy in the provider/JVM is overwritten.
- The example does not encrypt data. After deriving a key, the application must still use `Cipher` with the proper mode, nonce/IV, and authentication rules.
- If using AES-GCM, each encryption with the same key must use a unique nonce/IV per GCM requirements. KDF does not generate or manage nonces itself.

## 6. Designing Info to Prevent Misusing Keys Across Purposes

One IKM can serve as the derivation source for multiple keys. Create domain separation with distinct `info`.

For example:

~~~java
byte[] encryptionInfo =
    "payments/v1/aes-gcm/encryption-key"
        .getBytes(StandardCharsets.UTF_8);

byte[] authenticationInfo =
    "payments/v1/hmac-sha256/authentication-key"
        .getBytes(StandardCharsets.UTF_8);
~~~

From the same IKM and salt, derive two separate keys:

~~~java
KDF hkdf = KDF.getInstance("HKDF-SHA256");

SecretKey encryptionKey = hkdf.deriveKey(
    "AES",
    HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(encryptionInfo, 32));

SecretKey authenticationKey = hkdf.deriveKey(
    "HmacSHA256",
    HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(authenticationInfo, 32));
~~~

The example illustrates two sequential derivations. Do not share the same `KDF` instance concurrently across multiple threads; the API does not promise thread safety. If running concurrently, create a separate instance per task.

### Rules for Designing Info

1. Include application or protocol name.
2. Include version of the derivation convention.
3. Include specific purpose: encryption, authentication, wrapping, or direction.
4. Use stable encoding, such as UTF-8 of a standardized string or a length-prefixed binary structure.
5. Avoid unstable values like random timestamps unless mandated by the protocol.
6. Never include secrets or personal data just to "add more entropy."
7. Both protocol participants must agree on the exact bytes of `info`.

An unclear `info` string can cause context collisions, wrong key derivation, or prevent two systems from reproducing identical results.

## 7. Do Not Use HKDF to Store User Passwords

This is a critical boundary.

HKDF is suited when IKM already has adequate cryptographic entropy, such as a shared secret from key agreement. It is not built to slow down password guessing. A user-chosen password usually has low entropy; an attacker can try password lists rapidly if the application merely applies HKDF once.

| Need | Approach |
| --- | --- |
| Deriving session/encryption keys from shared secret | HKDF |
| Creating multiple keys from one key agreement result | HKDF with distinct `info` |
| Storing password verifiers | Password hashing/KDF with salt and suitable cost, e.g., Argon2id or an organization-standard solution |
| Generating independent random keys | `KeyGenerator` + `SecureRandom` |
| Encrypting data | `Cipher` with approved algorithm/mode |

RFC 5869 explains that HKDF has no mechanism to slow dictionary attacks the way password-based KDFs do. Therefore, never pass a password directly into `addIKM()` and treat the output as safe password storage. Java 25 KDF standard names focus on HKDF-SHA256/384/512; Argon2id is not a built-in JDK KDF implementation. If password authentication is needed, use a dedicated password-hashing library or security-platform-approved mechanism. [RFC 5869, Section 3.2](https://www.rfc-editor.org/rfc/rfc5869.html) [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html)

## 8. Managing IKM, Salt, and Input Data

### 8.1. IKM Is Sensitive Data

IKM can come from:

- Shared secret after `KeyAgreement`.
- Secret issued by KMS/HSM.
- A root key managed securely by the system.
- Another keying material source defined by the protocol.

Never use regular `Random` to generate IKM. When random bytes are needed for cryptography, use `SecureRandom` or the provider's key generation mechanism.

### 8.2. Salt Is Usually Not Secret

HKDF salt can be public and is often stored alongside session or ciphertext metadata. Salt helps create independence across derivations; never treat salt as a way to hide IKM.

If the application needs to reproduce keys after a restart, store salt and necessary metadata per the protocol, without storing IKM/PRK/root keys alongside them in plaintext.

### 8.3. info Is Context Metadata

`info` should be built from standardized, stable values. Never use arbitrary request content, log messages, usernames, or client-controlled strings as `info` without explicit encoding rules and bounds.

### 8.4. Do Not Reuse Sensitive Byte Arrays Thoughtlessly

A byte array can be held by multiple references or copied into other objects. Clarify:

- Who creates the array?
- Who owns the array?
- Does the API clone the array?
- When can the original be cleared?
- Are copies left in `SecretKeySpec`, the provider, or heap dumps?

For example, `HKDFParameterSpec.Builder.addIKM(byte[])` passes data into `SecretKeySpec`, whose constructor clones the input array. Calling `Arrays.fill()` on the original array does not erase that internal copy. [HKDFParameterSpec.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html) [SecretKeySpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/SecretKeySpec.html)

## 9. Working with Non-Exportable SecretKeys

A provider can hold a key inside hardware or a protected boundary, disallowing the application from reading raw bytes. In this scenario:

- `SecretKey.getEncoded()` may return `null`.
- Never assume every key has format `RAW`.
- Never force a key through `new SecretKeySpec(key.getEncoded(), ...)`.
- Keep the key as a `SecretKey` and pass it directly to compatible cryptographic APIs/providers.
- Use `HKDFParameterSpec.Builder.addIKM(SecretKey)` if the provider supports using a non-extractable key as IKM.

For example:

~~~java
import java.nio.charset.StandardCharsets;

SecretKey hardwareKey = loadSecretKeyFromHsm();

var params = HKDFParameterSpec.ofExtract()
    .addIKM(hardwareKey)
    .addSalt(sessionSalt)
    .thenExpand(
        "service/v1/aes-gcm/key".getBytes(StandardCharsets.UTF_8),
        32);

KDF hkdf = KDF.getInstance("HKDF-SHA256");
SecretKey derivedKey = hkdf.deriveKey("AES", params);
~~~

`loadSecretKeyFromHsm()` is an application/provider integration function, not a JDK API. The example succeeds only when the chosen KDF provider supports that type of keying material. A provider might support `HKDF-SHA256` with byte arrays yet not support key handles from an HSM.

### 9.1. Multiple Parts of IKM or Salt

`HKDFParameterSpec.Builder` allows calling `addIKM(...)` and `addSalt(...)` multiple times. This helps when IKM is assembled from multiple parts, one of which is a non-extractable `SecretKey`.

~~~java
var params = HKDFParameterSpec.ofExtract()
    .addIKM(protocolLabel)
    .addIKM(hardwareKey)
    .addIKM(sharedSecretPart)
    .addSalt(publicSalt)
    .thenExpand(info, 32);
~~~

Part ordering must be specified consistently across both sides. Never concatenate byte strings in an order not defined by the protocol.

### 9.2. deriveData() May Not Suit Non-Extractable Keys

If the provider forbids exporting output keying material, `deriveData()` may throw `UnsupportedOperationException`. When the goal is using the key with `Cipher` or `Mac`, prefer `deriveKey()` and keep the result inside the `SecretKey` abstraction. [KDF API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html) [HKDFParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html)

## 10. SecretKey Lifecycle and Best-Effort Clearing of Sensitive Material

`SecretKey` in Java SE 25 extends `Destroyable`, providing `destroy()` and `isDestroyed()`. Provider implementations are recommended to override these methods to clear, release, or drop references to sensitive information. However, **there is no general guarantee that every byte copy in the JVM, native memory, or hardware is overwritten**. [SecretKey API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/SecretKey.html)

### 10.1. Lifecycle Practices

1. Create IKM only when needed.
2. Keep keys in `SecretKey` if consuming APIs support it.
3. Never print keys, log `getEncoded()`, or attach bytes to exceptions.
4. Never serialize `SecretKey` arbitrarily or store it in plaintext configs.
5. Clear application-owned byte arrays once no longer needed.
6. Call `destroy()` at the end of a key's lifecycle if supported by the implementation.
7. Treat `DestroyFailedException` as an operational signal requiring evaluation.
8. Never assume GC or leaving scope means keys have been erased from memory.

`SecretKey` inherits default methods from `Destroyable`; Java documentation recommends provider implementations override `destroy()` and `isDestroyed()` to release key material. Therefore, never assume every `SecretKey` shares identical zeroization capability. One implementation may not support physical destruction or may only drop references to data. Consult provider documentation, handle destroy errors, and treat this as **best effort**.

### 10.2. Clearing Byte Arrays in finally

~~~java
byte[] ikm = obtainIkm();
byte[] salt = obtainSalt();

try {
    SecretKey key = deriveKey(ikm, salt);
    useKey(key);
} finally {
    Arrays.fill(ikm, (byte) 0);
    Arrays.fill(salt, (byte) 0);
}
~~~

The snippet assumes `obtainIkm()` and `obtainSalt()` return arrays owned by the current code. If an array is used elsewhere, do not clear it while another consumer still needs it. In real scenarios, salt is usually non-secret, though clearing it when no longer needed can reduce data lingering in memory.

### 10.3. Destroying SecretKey After Use

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.security.auth.DestroyFailedException;

static byte[] encryptAndDestroy(
        SecretKey key,
        byte[] plaintext,
        GCMParameterSpec gcmParameterSpec)
        throws GeneralSecurityException {

    Exception primaryFailure = null;
    try {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key, gcmParameterSpec);
        return cipher.doFinal(plaintext);
    } catch (GeneralSecurityException | RuntimeException ex) {
        primaryFailure = ex;
        throw ex;
    } finally {
        try {
            key.destroy();
        } catch (DestroyFailedException destroyFailure) {
            if (primaryFailure != null) {
                primaryFailure.addSuppressed(destroyFailure);
            } else {
                throw new GeneralSecurityException(
                    "Provider could not destroy key material", destroyFailure);
            }
        }
    }
}
~~~

This code illustrates destroying the key once the encryption operation ends and preserving the primary exception if both the operation and destroy fail. The caller must supply `GCMParameterSpec` with a unique nonce/IV per protocol; the function does not generate a nonce itself. In systems with an HSM/KMS, destroying key handles and actual lifecycle depend on the provider.

### 10.4. Caution with getEncoded()

`getEncoded()` may create a new byte array containing key material. If exporting is truly needed by an API requirement, limit scope and clear the copy:

~~~java
byte[] encoded = key.getEncoded();

if (encoded == null) {
    throw new IllegalStateException("Key is not extractable");
}

try {
    passToApprovedBoundary(encoded);
} finally {
    Arrays.fill(encoded, (byte) 0);
}
~~~

The name `passToApprovedBoundary` merely represents an approved integration boundary. Never write a helper like this just to bypass modern APIs that take `SecretKey`. When a provider keeps a key non-extractable, `getEncoded()` is not a workaround.

## 11. KDF and Providers: Choosing the Right Implementation

JCA uses providers to supply algorithm implementations. The same algorithm name may be implemented by the default provider, an HSM provider, or a third-party provider.

In the JDK Reference Implementation, SunJCE supplies HKDF. However, do not assume every JDK distribution, provider version, or environment security mode shares identical capabilities. Check in the deployment environment.

### 11.1. Listing Providers Advertising KDF Services

~~~java
import java.security.Provider;
import java.security.Security;

public class KdfProviderInventory {

    public static void main(String[] args) {
        for (Provider provider : Security.getProviders()) {
            Provider.Service service =
                provider.getService("KDF", "HKDF-SHA256");

            if (service != null) {
                System.out.println(
                    provider.getName() + " supports HKDF-SHA256");
            }
        }
    }
}
~~~

This is an **inventory** step, not final proof that a provider handles every IKM type, salt, parameter, and output algorithm. Execute a test derivation with appropriate real key material/parameters.

### 11.2. Default Provider Selection

~~~java
KDF hkdf = KDF.getInstance("HKDF-SHA256");
~~~

When no provider is specified, JCA applies provider priority order. The KDF API features **delayed provider selection**: the implementation can defer selecting a provider until `deriveKey()` or `deriveData()` is called, so it chooses a provider capable of handling the exact passed key material — such as an HSM key handle.

### 11.3. Specifying a Provider Explicitly

When policy mandates an approved provider:

~~~java
KDF hkdf = KDF.getInstance("HKDF-SHA256", "SunJCE");
~~~

Or using a `Provider` object:

~~~java
Provider provider = Security.getProvider("SunJCE");

if (provider == null) {
    throw new IllegalStateException("Required provider is not installed");
}

KDF hkdf = KDF.getInstance("HKDF-SHA256", provider);
~~~

The name `SunJCE` illustrates the JDK Reference Implementation; for HSMs, FIPS providers, or other vendors, use the exact deployed provider name/configuration. Do not hard-code a default provider inside shared libraries if consumers need to choose their own provider.

### 11.4. Do Not Query the Provider Too Early

With delayed provider selection, calling `getProviderName()` or `getParameters()` before the first derive can force provider selection based solely on algorithm and `KDFParameters`, before knowing which key material will be used. An early-selected provider might not support that key.

Appropriate sequence:

1. Create `KDF`.
2. Build HKDF parameters.
3. Call `deriveKey()`/`deriveData()` with actual key material.
4. After derive succeeds, read provider name if needed for configuration auditing.
5. Log provider name/algorithm/version; never log input/output secrets.

Once selected, the provider does not automatically switch between calls on the same `KDF` instance. [KDF API — Delayed Provider Selection](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html)

## 12. KDF Objects and Builders Are Not Thread-Safe

The Java 25 KDF API does not promise that `KDF` methods are thread-safe. `HKDFParameterSpec.Builder` is also not thread-safe. If multiple threads operate on one instance, synchronize externally or use separate objects.

**Server recommendations:**

- Create one `KDF` instance per processing call or per task.
- Create a separate `HKDFParameterSpec.Builder` per derivation.
- Never keep a Builder as a static mutable field.
- Never share a Builder across requests.
- Built parameter objects (`Extract`, `ExtractThenExpand`) are immutable per API; still manage the lifecycle of any referenced SecretKey/IKM.
- If there is a reason to reuse a `KDF` object across threads, do so only when documented as guaranteed by the provider or fully locked by the application.

Example service without sharing KDF instances:

~~~java
public SecretKey deriveForRequest(
        byte[] ikm, byte[] salt, byte[] info)
        throws GeneralSecurityException {

    KDF hkdf = KDF.getInstance("HKDF-SHA256");

    var spec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

    return hkdf.deriveKey("AES", spec);
}
~~~

Creating a new instance does not mean creating a new provider or reloading providers on every request; `getInstance` fetches an implementation via JCA. Measure performance on real workloads before optimizing object lifecycles, and never compromise thread safety to save a small object.

## 13. Distinguishing KDFParameters and HKDFParameterSpec

Two similar-looking names serve different purposes.

| Type | Where Used? | Example Information |
| --- | --- | --- |
| `KDFParameters` | `KDF.getInstance(...)` overloads | Provider- or algorithm-specific initialization parameters |
| `HKDFParameterSpec` | `deriveKey(...)` / `deriveData(...)` | IKM, salt, info, output length, and Extract/Expand mode |

Example API capable of accepting KDFParameters:

~~~java
KDF kdf = KDF.getInstance(
    "HKDF-SHA256",
    kdfParameters,
    provider);
~~~

`kdfParameters` here must match the parameter type expected by the implementation/provider. Never pass `HKDFParameterSpec` in place of `KDFParameters`; HKDFParameterSpec is an `AlgorithmParameterSpec` for the derive call.

In common standard HKDF scenarios, use:

~~~java
KDF kdf = KDF.getInstance("HKDF-SHA256");
var derivationSpec = HKDFParameterSpec.ofExtract()
    .addIKM(ikm)
    .addSalt(salt)
    .thenExpand(info, 32);

SecretKey key = kdf.deriveKey("AES", derivationSpec);
~~~

`getParameters()` returns the instance's `KDFParameters`; it is not where you read `info` or IKM used for each derive call. It may return `null` if the implementation provides no corresponding initialization parameters.

## 14. Provider Errors and How to Handle Them

A cryptographic application should not treat every provider error as retryable with a weaker algorithm. First determine whether the error stems from a missing algorithm, missing provider, invalid parameters, or non-exportable key material.

| Exception | Common Cause | How to Handle |
| --- | --- | --- |
| `NoSuchAlgorithmException` | No provider supports the KDF name; or invalid output key algorithm name | Verify standard name, JDK/provider version, and capability |
| `NoSuchProviderException` | Requested provider name is absent from security provider list | Check installation, provider config, and environment |
| `InvalidAlgorithmParameterException` | Provider does not support parameter set or parameters are invalid | Check HKDF spec, output length, provider capability |
| `UnsupportedOperationException` | `deriveData()` asks to export raw bytes but key material is non-extractable | Use `deriveKey()` if consumer accepts `SecretKey` |
| `IllegalArgumentException` | E.g., non-positive output length when creating HKDF parameter spec | Validate inputs before calling API |
| `NullPointerException` | Passing null for required algorithm/spec | Validate inputs at boundary |
| `DestroyFailedException` | Provider could not fulfill destroy request | Record lifecycle incident; check provider/key policy |

### 14.1. Do Not Silently Fall Back to Another Algorithm

**Do not do this:**

~~~java
try {
    return deriveWithHkdf(secret);
} catch (GeneralSecurityException ex) {
    return secret; // Wrong: returns IKM as if derivation succeeded
}
~~~

Or try a weaker algorithm sequentially without protocol design and security approval.

**Do this:**

- Categorize errors and preserve the root cause in the exception chain.
- Fail closed if key derivation is a mandatory security condition.
- Never continue encrypting with a default key or hard-coded key.
- Emit appropriate readiness/health signals if a required provider is unavailable.
- Log algorithm, provider, operation, error category, and request correlation ID if safe.
- Never log IKM, PRK, output keys, salt if policy deems salt sensitive, or `info` containing private data.

### 14.2. Example Error Classification at Boundary

~~~java
try {
    KDF kdf = KDF.getInstance("HKDF-SHA256");
    SecretKey key = kdf.deriveKey("AES", spec);
    return key;
} catch (NoSuchAlgorithmException ex) {
    throw new IllegalStateException(
        "Required KDF/key algorithm is unavailable", ex);
} catch (InvalidAlgorithmParameterException ex) {
    throw new IllegalArgumentException(
        "KDF parameters are invalid for the configured provider", ex);
}
~~~

This snippet demonstrates translating errors at the application boundary. In real services, pick exception types fitting the contract; never catch an exception and return an empty key or a default value.

## 15. Verifying Algorithms and Parameters Before Going to Production

JDK 25 standardizes HKDF names:

| KDF Name | Hash Function | HashLen |
| --- | --- | ---: |
| `HKDF-SHA256` | HMAC-SHA-256 | 32 bytes |
| `HKDF-SHA384` | HMAC-SHA-384 | 48 bytes |
| `HKDF-SHA512` | HMAC-SHA-512 | 64 bytes |

Standard algorithm names do not guarantee every installed provider supports them. Consult provider documentation and verify at runtime.

### 15.1. Capability Smoke Test

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

static void verifyHkdfCapability() throws GeneralSecurityException {
    byte[] ikm = new byte[32];
    byte[] salt = new byte[32];
    byte[] info = "startup/self-test/v1".getBytes(StandardCharsets.UTF_8);

    try {
        KDF kdf = KDF.getInstance("HKDF-SHA256");

        var spec = HKDFParameterSpec.ofExtract()
            .addIKM(ikm)
            .addSalt(salt)
            .thenExpand(info, 32);

        byte[] output = kdf.deriveData(spec);

        try {
            if (output.length != 32) {
                throw new GeneralSecurityException(
                    "Unexpected HKDF output length");
            }
        } finally {
            Arrays.fill(output, (byte) 0);
        }
    } finally {
        Arrays.fill(ikm, (byte) 0);
        Arrays.fill(salt, (byte) 0);
    }
}
~~~

This is a configuration smoke test, not complete proof of provider, HSM, interoperability, or protocol security. In production, test with **real key types** (e.g., non-extractable keys) and the real provider in staging or protected integration tests.

### 15.2. Verifying the Provider After Derive

~~~java
KDF kdf = KDF.getInstance("HKDF-SHA256");
SecretKey key = kdf.deriveKey("AES", spec);

// Read provider after the first derive call.
String providerName = kdf.getProviderName();
System.out.println("KDF provider: " + providerName);
~~~

If policy mandates a specific provider, specify the provider in `getInstance` rather than merely logging whichever provider the current config selected.

## 16. Testing Against RFC 5869

A good test verifies results against a standard vector instead of just checking that the API returns a non-null object. RFC 5869 provides test vectors for HKDF-SHA256.

The example below uses **Test Case 1** of RFC 5869, with a 22-byte IKM of `0x0b`, salt, `info`, and a 42-byte output length. The test uses `deriveData()` because the goal is comparing raw output with a published vector.

~~~java
import java.util.Arrays;
import java.util.HexFormat;

import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;

class HkdfRfc5869Test {

    @Test
    void matchesRfc5869Sha256TestCase1() throws Exception {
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

        byte[] actual = null;

        try {
            KDF hkdf = KDF.getInstance("HKDF-SHA256");

            var spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 42);

            actual = hkdf.deriveData(spec);

            assertArrayEquals(expected, actual);
        } finally {
            Arrays.fill(ikm, (byte) 0);
            if (actual != null) {
                Arrays.fill(actual, (byte) 0);
            }
        }
    }
}
~~~

This vector is public test data, not a production key. Never use a fixed vector to encrypt real data. In tests, `expected`, salt, and `info` are non-secret and can be kept as-is for comparison.

### 16.1. Checking Domain Separation

With the same IKM and salt, two different `info` values must produce different outputs per HKDF. You can write additional tests deriving two keys or raw outputs and comparing via `MessageDigest.isEqual(...)`. Never print outputs to view differences; only assert in tests.

### 16.2. Testing Provider Failures

~~~java
import java.security.NoSuchAlgorithmException;
import java.security.NoSuchProviderException;

import javax.crypto.KDF;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class KdfProviderFailureTest {

    @Test
    void unsupportedKdfAlgorithmFailsClearly() {
        assertThrows(
            NoSuchAlgorithmException.class,
            () -> KDF.getInstance("NO-SUCH-KDF-FOR-TEST"));
    }

    @Test
    void missingProviderFailsClearly() {
        assertThrows(
            NoSuchProviderException.class,
            () -> KDF.getInstance(
                "HKDF-SHA256",
                "NoSuchProviderForTest"));
    }
}
~~~

This is a negative-path test on a normal JDK test environment. If the system installs a custom provider using that exact test name, pick a synthetic provider name guaranteed not to be installed in the test environment.

## 17. Handling Parameter and Input Data Errors

Some errors can be caught before calling the provider:

- Null IKM or null salt when code requires mandatory data.
- Output length equal to 0 or negative.
- Output length exceeding HKDF limits.
- Unnormalized `info` or mismatching protocol.
- Input `SecretKey` incompatible with provider.
- Invalid output algorithm or unsupported by provider.

Example length validation:

~~~java
static void validateLength(int length) {
    if (length <= 0) {
        throw new IllegalArgumentException(
            "Derived output length must be positive");
    }
}
~~~

Do not hard-code every provider rule into a generic validator. Some checks depend on hash length, key type, or the specific provider; let the standard implementation perform final validation and preserve the original exception.

### 17.1. Do Not Turn Configuration Errors into User Data Errors

`NoSuchAlgorithmException` usually indicates configuration/deployment lacks support for the algorithm. Do not return HTTP 400 to end users as if they sent a bad request. Clearly separate:

- Application input errors: invalid business parameters.
- Algorithm/provider errors: environment configuration or capability issues.
- Lifecycle errors: key cannot be used/destroyed per policy.
- Protocol errors: two sides disagree on salt, info, output length, or algorithm.

Proper classification helps operations investigate root causes and avoids leaking provider details to clients.

## 18. Sensitive Data and Logging Policy

| Data | Log? | Guidance |
| --- | --- | --- |
| KDF algorithm name | Allowed | `HKDF-SHA256` |
| Provider name | Allowed per policy | Useful for configuration auditing |
| Output length | Allowed | Log byte count only, never bytes |
| IKM / PRK | No | Cryptographic secret |
| Raw key / `SecretKey.getEncoded()` | No | Could expose the key directly |
| Salt | Usually non-secret, follow policy | Do not log if tied to sensitive identifiers |
| `info` | Depends on content | Avoid placing PII/secrets into context |
| Exception type | Allowed | Classify provider errors |
| Exception message | Selectively | Verify it contains no secret data |
| Request ID | Allowed per policy | Use for correlation, never secrets |

Never create metric labels from unbounded-cardinality key IDs or sensitive data. For auditing, log the **key alias/version** managed by KMS/HSM, algorithm, provider, operation, and outcome under a safe schema. Never log key bytes or shared secrets.

## 19. Deploying with HSM/KMS and Third-Party Providers

When a system uses an HSM/KMS:

1. Keys may exist as handles rather than raw bytes.
2. `SecretKey.getEncoded()` may return `null`.
3. The provider must support KDF operations with that specific key handle type and parameters.
4. Delayed provider selection helps choose an implementation capable of handling the input key material.
5. Provider name/version and firmware/HSM policy can affect capabilities.
6. Key export policy may forbid `deriveData()` while allowing `deriveKey()`.
7. Testing must run against the exact deployed HSM partition/tenant/policy.

Never assume a provider supports HKDF just because it supports AES or HMAC. KDF is a separate service type; verify the `KDF` service specifically and execute an actual derive operation.

### Provider Integration Checklist

- [ ] Provider is installed and registered in the runtime environment.
- [ ] Provider supports the specific KDF name.
- [ ] Provider accepts the required `HKDFParameterSpec`/parameter set.
- [ ] Provider handles the IKM type (byte array or `SecretKey` handle).
- [ ] Provider supports the required output key algorithm/length.
- [ ] Export policy aligns with using `deriveKey` versus `deriveData`.
- [ ] Provider selection follows policy rather than uncontrolled default order.
- [ ] Tests succeed in a staging environment equivalent to production.
- [ ] No fallback to weaker providers/algorithms on error.
- [ ] Procedures exist for key rotation, provider updates, and recovery when HSM/KMS is unavailable.

## 20. Key Lifecycle Operational Workflow

A workflow can be divided into stages:

~~~mermaid
flowchart TD
    A[Receive IKM from trusted source] --> B[Validate source and protocol context]
    B --> C[Select KDF algorithm/provider]
    C --> D[Build HKDF parameters]
    D --> E[Derive SecretKey]
    E --> F[Pass key to Cipher/Mac]
    F --> G[Complete operation]
    G --> H[Destroy/release key per provider]
    H --> I[Clear application-owned arrays]
    I --> J[Audit metadata, never log secrets]
~~~

### 20.1. When to Store Metadata?

To reproduce or decrypt stored data, an application may need to persist metadata such as:

- Algorithm/KDF name and version of the `info` convention.
- Salt.
- Key alias or key version from KMS/HSM.
- Nonce/IV and related encryption parameters.
- Protocol identifier or purpose label.

There is no need to store IKM or PRK in plaintext just to "guarantee reproducibility." Root key sources must be managed by a keystore/KMS/HSM or an appropriate protection mechanism.

### 20.2. Rotation and Versioning

When changing KDF algorithm, provider, or `info` encoding, do not silently alter handling for historical data. Store version metadata to know how to derive/decrypt accordingly. Rotation workflows should:

1. Derive new keys with the new context/version.
2. Write new data with the new key.
3. Retain ability to read older data during the migration window if business requirements demand it.
4. Re-encrypt or migrate older data on schedule.
5. Revoke old keys after retention expires and zero remaining consumers are verified.
6. Monitor provider and key version errors during the transition period.

## 21. Common Design Mistakes

### 21.1. Using HKDF for Passwords

HKDF has no mechanism to slow brute-force password guessing. Use dedicated password hashing/KDFs instead.

### 21.2. Using Low-Entropy IKM

A KDF does not create additional entropy. Use cryptographic-quality keying material sources with proper authentication.

### 21.3. Using the Same Info for Multiple Purposes

Can lead to reusing the same keying material for encryption and authentication. Separate `info` by purpose, protocol, and version.

### 21.4. Logging getEncoded() for Debugging

This leaks key material. Only log non-sensitive metadata.

### 21.5. Assuming Arrays.fill() Erases All Copies

Builders may clone arrays; providers may hold copies in heap/native memory/hardware. Clear application-owned copies and use provider lifecycle, without claiming absolute zeroization.

### 21.6. Calling getProviderName() Before Derive

Can trigger delayed provider selection before the provider sees the actual key material. Derive first, check provider afterward.

### 21.7. Sharing KDF/Builder Across Threads

The API does not promise thread safety. Create separate instances per task or intentionally synchronize.

### 21.8. Silent Fallback on Provider Error

Can cause the system to use unapproved algorithms/providers. Fail closed and treat as configuration/availability error.

### 21.9. Assuming SecretKey Is Always Exportable

HSM/KMS may return non-extractable keys. Keep the `SecretKey` handle and select a provider capable of handling it.

### 21.10. Using deriveData() Even When Consumer Accepts SecretKey

No need to create a raw byte copy if the next API takes `SecretKey`. Prefer `deriveKey()`.

## 22. Practice Exercises and Acceptance Criteria

### Exercise A — Deriving an AES Key

Generate simulated IKM and salt with `SecureRandom`, use HKDF-SHA256 to derive a 32-byte AES `SecretKey`. Never print key bytes.

**Passes when:** key algorithm is AES, length is verified per supporting provider test, no secrets appear in logs.

### Exercise B — Domain Separation

Use the same IKM/salt with two different `info` values for encryption and authentication. Derive both keys and verify they differ in tests.

**Passes when:** neither purpose shares output keying material; `info` has stable encoding and versioning.

### Exercise C — Comparing deriveKey and deriveData

Use `deriveKey()` to obtain a `SecretKey`, then try `deriveData()` in a supporting provider test. Explain when raw bytes cannot be exported from an HSM.

**Passes when:** production code does not need `getEncoded()` just to pass keys to `Cipher`/`Mac`.

### Exercise D — Testing Provider Failure

Create tests for a nonexistent KDF name, nonexistent provider name, and invalid HKDF parameter length. Verify exception types.

**Passes when:** algorithm errors, provider errors, and parameter errors are distinguished; no fallback to default keys.

### Exercise E — Lifecycle Testing

Create a key, use it in a test operation, call `destroy()`, and handle `DestroyFailedException`. Clear application-owned byte arrays in `finally`.

**Passes when:** keys are not logged/serialized, zeroization limits and internal copies are explained.

### Exercise F — HSM/Provider Capability

List providers offering service `KDF.HKDF-SHA256`, execute a derive test with the appropriate key material type, and check the selected provider after derive.

**Passes when:** actual capability is verified, rather than relying solely on provider name or a service entry.

### Completion Checklist

- [ ] Understand the roles of IKM, salt, PRK, `info`, and OKM.
- [ ] Use Java 25's official KDF API without enabling preview.
- [ ] Use HKDF-SHA256/384/512 per standard algorithm names and supporting providers.
- [ ] Distinguish `KDFParameters` from `HKDFParameterSpec`.
- [ ] Choose `deriveKey()` when the consumer accepts `SecretKey`.
- [ ] Construct distinct `info` per application/protocol/purpose.
- [ ] Never use HKDF to store user passwords.
- [ ] Never export/log/serialize IKM, PRK, or output keys.
- [ ] Maintain lifecycles for byte arrays and `SecretKey.destroy()` per provider.
- [ ] Never assume all keys are extractable or all providers support identical parameters.
- [ ] Understand delayed provider selection and thread-safety limits.
- [ ] Have RFC 5869 vector tests, negative provider tests, and staging capability tests.
- [ ] Have fail-closed policies, rotation, and safe audit metadata.

## 23. Official References

1. [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): KDF API finalized in Java 25; the Java 24 preview predecessor is no longer the applicable status for JDK 25.
2. [Java SE 25 API — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, delayed provider selection, and concurrency.
3. [Java SE 25 API — `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): Extract/Expand, Builder, IKM, salt, info, and output length.
4. [Java SE 25 API — `HKDFParameterSpec.Builder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): `addIKM`, `addSalt`, `extractOnly`, `thenExpand`, and thread safety.
5. [Java SE 25 API — `SecretKey`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/SecretKey.html): `Destroyable`, `getEncoded`, and key lifecycle.
6. [Oracle Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): HKDF, KDF providers, deriving keys via JCA.
7. [Java Security Standard Algorithm Names — KDF](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512` names.
8. [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869.html): HKDF specification, salt/info roles, and test vectors.

**Expected outcome:** learners can not only call `KDF.deriveKey()`, but also control IKM sources, `info` context, output keys, providers, errors, and when to release sensitive data. A solid implementation uses standard KDFs with verified providers, keeps keys in `SecretKey` whenever possible, minimizes raw byte copies, and never lets a provider error fall back to a weaker mechanism.
