# Purpose and Final Status of the Key Derivation Function API in Java 25

A secure application often needs multiple keys for different purposes: encrypting data, authenticating messages, protecting a communication session, or separating keys by protocol. If there is only a single source of secret keying material (*input keying material — IKM*), how can structured subkeys be derived that are reproducible when two parties share the same inputs and avoid reusing one key for multiple purposes? A **Key Derivation Function (KDF)** solves this problem.

In **Java 25**, the JDK provides the standard **javax.crypto.KDF** API so applications can request a key derivation algorithm from the Java Cryptography Architecture (JCA). This API is no longer experimental: **JEP 510 — Key Derivation Function API is finalized in JDK 25**, unchanged from the JDK 24 preview. The reference JDK supports HKDF via the SunJCE provider, with standard algorithm names such as **HKDF-SHA256**, **HKDF-SHA384**, and **HKDF-SHA512**.

This lesson belongs to the **Key Derivation API** chapter of the **JAVA_VERSION_JAVA25** module. The content focuses on the purpose, final status, place of KDF in JCA, how HKDF works, and how Java 25 applications use the API safely. In accordance with including only knowledge that remains relevant today, this lesson distinguishes KDF from password hashing, encryption, random key generation, and key management; it does not cover deprecated algorithms or how to build custom crypto primitives.

> **Scope and security principles:** examples use HKDF-SHA256 per RFC 5869 and the official Java SE 25 API. Sample code illustrates how to call the API and does not replace cryptographic design, security reviews, key management, KMS/HSM, or organizational cryptographic policies. Never put secret keys, passwords, tokens, or production data into logs, source code, or practice exercises.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what a KDF is, what IKM/salt/context info inputs mean, and when subkey derivation is needed.
2. State the exact status of **JEP 510** in Java 25: a final API, with no need to enable preview.
3. Distinguish KDF from regular hashing, password-based KDF, key generation, key agreement, and encryption.
4. Identify the core components: **KDF**, **KDFParameters**, **KDFSpi**, **HKDFParameterSpec**, and **SecretKey**.
5. Use **KDF.getInstance("HKDF-SHA256")**, create an **HKDFParameterSpec**, and call **deriveKey(…)**.
6. Distinguish **deriveKey(…)** returning a **SecretKey** from **deriveData(…)** returning a raw byte array.
7. Choose **info** with domain separation, understand the role of salt, and know HKDF output length limits.
8. Recognize provider/algorithm/parameter errors and verify support on the target JDK.
9. Avoid using HKDF for user passwords or mistakenly assuming a KDF generates entropy, encrypts data, or stores keys.
10. Evaluate adopting the KDF API in modern Java systems and build an appropriate security checklist.

## 2. Final Status of the KDF API in Java 25

**Status: Final in JDK 25.**

**JEP 510 — Key Derivation Function API** was introduced into Java 25 as an official API. Previously, the API was previewed in Java 24 via JEP 478; JDK 25 finalizes the API without design changes. Therefore:

- Java 25 can use **javax.crypto.KDF** in normal source code.
- **--enable-preview** is not required to compile or run the KDF API.
- Preview syntax or third-party libraries are not needed just to call HKDF when the JDK provider supports it.
- JDKs older than Java 25 do not have the **KDF** API in Java SE; you cannot use **--enable-preview** on an older JDK to get an API finalized in JDK 25.

Example toolchain check:

```bash
java -version
javac -version
```

Compile targeting Java 25:

```bash
javac --release 25 KeyDerivationDemo.java
java KeyDerivationDemo
```

Do not add **--enable-preview** for this example. If the project uses Maven/Gradle, the compiler toolchain and **--release** must be compatible with JDK 25.

### 2.1. Where Does KDF Fit in the Java Cryptography Architecture?

The KDF API belongs to the foundational **java.base** module, package **javax.crypto**. Key types:

| Type | Role |
|---|---|
| **javax.crypto.KDF** | High-level API to instantiate a KDF algorithm and derive keys/data |
| **javax.crypto.KDFParameters** | Interface grouping initialization parameters specific to a KDF |
| **javax.crypto.KDFSpi** | Service Provider Interface for providers to supply KDF algorithms |
| **javax.crypto.spec.HKDFParameterSpec** | Describes parameters for the Extract, Expand, or Extract-then-Expand phases of HKDF |
| **javax.crypto.SecretKey** | Represents the derived secret key |
| **java.security.Provider** | Component registering JCA implementations |

The reference JDK implementation provides HKDF in the **SunJCE** provider. When using another JDK or a custom provider, algorithm name and parameter support may differ; you must verify the actual provider in the deployment environment.

### 2.2. Standard KDF Algorithm Names in Java SE 25

Java Security Standard Algorithm Names for Java 25 specifies the following names:

| Name | Description |
|---|---|
| **HKDF-SHA256** | HMAC-based Extract-and-Expand KDF using SHA-256 |
| **HKDF-SHA384** | HMAC-based Extract-and-Expand KDF using SHA-384 |
| **HKDF-SHA512** | HMAC-based Extract-and-Expand KDF using SHA-512 |

The names above are **KDF algorithm names**, not the algorithm name of the output key. For example:

```java
KDF hkdf = KDF.getInstance("HKDF-SHA256");
SecretKey aesKey = hkdf.deriveKey("AES", derivationSpec);
```

**HKDF-SHA256** identifies the derivation function. The string **AES** specifies the algorithm label of the returned **SecretKey**. Do not confuse these two values.

## 3. What Problem Does a KDF Solve?

Suppose a communication session has a shared secret created by a secure key agreement mechanism. The application needs:

- One key to encrypt session data.
- Another key to authenticate or protect a separate purpose.
- Yet another key for a specific sub-protocol or role.

Using the same secret key for all purposes can make security domains interdependent. A KDF enables creating derived keys that are tied to the source IKM yet **separated by salt, algorithm, and context info**.

```mermaid
flowchart TD
    I["Input Keying Material (IKM)<br/>secret, with suitable entropy"] --> K["KDF / HKDF"]
    S["Salt<br/>additional parameter"] --> K
    C["Context info<br/>protocol / purpose label"] --> K
    K --> A["Key A<br/>AES encryption"]
    K --> B["Key B<br/>MAC / authentication"]
    K --> D["Key C<br/>independent purpose"]
    A --> E["Each key serves exactly one purpose"]
    B --> E
    D --> E
```

**A KDF does not create entropy from weak data.** If the IKM has low entropy or has been compromised, producing a longer string does not turn it into a secure key. A KDF transforms and expands keying material according to a cryptographically analyzed algorithm, provided the inputs and parameters are appropriate.

### 3.1. A KDF Is Not Everything Key-Related

| Concept | Responsibility | Example API/Algorithm |
|---|---|---|
| Random key generation | Generate a new random key | **KeyGenerator**, **SecureRandom** |
| Key agreement | Two parties establish a shared secret | **KeyAgreement** with ECDH/X25519 |
| Key derivation | Create subkeys from IKM and context | **KDF** with HKDF |
| Hash | Create a digest from data | **MessageDigest** |
| Password hashing | Store/verify passwords with brute-force resistance cost | Argon2id, scrypt, PBKDF2 |
| Encryption | Encrypt/decrypt data | **Cipher**, AES-GCM |
| Key management | Store, authorize, rotate, revoke keys | KMS/HSM, vault, keystore |

A complete system may chain multiple components together. For example: ECDH establishes a shared secret; HKDF derives session keys; AES-GCM encrypts data; a KMS or key management mechanism controls the root key lifecycle.

## 4. How Does HKDF Work?

Java 25 provides HKDF per RFC 5869. HKDF has two main phases:

1. **Extract:** transforms IKM into a pseudorandom key (PRK), typically using salt as a parameter.
2. **Expand:** uses the PRK and **info** to produce output keying material (OKM) of the desired length.

```mermaid
flowchart LR
    I["IKM"] --> X["HKDF-Extract"]
    S["Salt"] --> X
    X --> P["PRK"]
    P --> E["HKDF-Expand"]
    C["Info / context"] --> E
    L["Output length L"] --> E
    E --> O["OKM / derived key"]
```

### 4.1. Extract

The Extract phase uses HMAC with salt as the key and IKM as the input to produce the PRK. Conceptually:

\[
PRK = HMAC(salt, IKM)
\]

Salt does not need to be secret. It helps separate derivations or contexts that share the same IKM. Per RFC 5869, if the application does not supply a salt, HKDF uses a zero-filled value matching the hash function's length. In new designs, decide on salt according to the protocol rather than omitting it arbitrarily.

### 4.2. Expand

The Expand phase uses PRK and **info** to produce output keying material:

\[
OKM = HKDF\text{-}Expand(PRK, info, L)
\]

Where:

- **PRK** is the result of Extract or a valid pseudorandom key.
- **info** is context/application-specific data.
- **L** is the number of output bytes to derive.

**info** helps separate keys by **purpose**. For example, two parties can use distinct labels such as **orders/v1/encryption** and **orders/v1/authentication** so the same output key is never shared across two goals.

### 4.3. Output Limits

RFC 5869 limits the maximum output length of HKDF to:

\[
L \leq 255 \times HashLen
\]

With HKDF-SHA256, **HashLen = 32 bytes**, so the RFC maximum limit is 8,160 bytes. Do not request a long output just because the API allows it; derive the exact size required by the target algorithm.

| Purpose | Common Output Size |
|---|---:|
| AES-128 | 16 bytes |
| AES-256 | 32 bytes |
| An HMAC-SHA-256 key | Per protocol/policy requirements, commonly at least 32 bytes |
| Multiple subkeys | Can be derived separately using distinct context info |

The appropriate length also depends on the target algorithm, protocol standard, and cryptographic policy. Do not pick a size solely based on an example.

## 5. Distinguishing IKM, Salt, and Info

These three inputs are often confused, yet each has a distinct meaning.

| Component | Role | Must Be Secret? | Example |
|---|---|---|---|
| IKM | Root keying material fed into the KDF | Usually **yes** | Shared secret from ECDH, secret from KMS |
| Salt | Parameter for Extract, assists input separation | Usually **no** | Random bytes stored alongside metadata |
| Info | Context and purpose of the output key | Usually **no** | **my-service/v1/aes-gcm/encryption** |

**IKM must come from a trustworthy source:** key agreement, a key management service, an HSM, or a suitable cryptographic random source. Never take an arbitrary user-entered string as IKM and treat the result as a secure key.

**Salt is not a password salt in the sense of automatically slowing down password guessing.** HKDF is a fast HMAC-based KDF; an HKDF salt does not turn it into a password hashing function.

**Info is not a secret.** It is a label that binds the derived key to a context. When two parties need to produce the same key, both must agree on the exact encoding, protocol version, purpose, role, and context values included in **info**.

### 5.1. Domain Separation

Do not derive a single output and use it for both encryption and authentication simply because both operations need 32 bytes. Create separate contexts:

```java
byte[] encryptionInfo =
        "shop/v1/aes-gcm/encryption-key"
                .getBytes(StandardCharsets.UTF_8);

byte[] authenticationInfo =
        "shop/v1/hmac/authentication-key"
                .getBytes(StandardCharsets.UTF_8);
```

With the same IKM and salt, different **info** values produce different outputs under HKDF. This is domain separation: isolating keys by purpose to reduce unintended key reuse.

In real protocols, do not invent context strings if a protocol standard already specifies how labels are encoded. Use the exact serialization and domain separation defined by the specification.

## 6. Java 25 KDF API: Core Methods

**javax.crypto.KDF** provides the main methods:

| API | Purpose |
|---|---|
| **KDF.getInstance(String algorithm)** | Obtain a KDF implementation by algorithm name |
| **KDF.getInstance(String algorithm, Provider provider)** | Select a specific provider |
| **KDF.getInstance(String algorithm, KDFParameters params)** | Create a KDF initialized with KDF parameters |
| **deriveKey(String alg, AlgorithmParameterSpec spec)** | Derive and return a **SecretKey** |
| **deriveData(AlgorithmParameterSpec spec)** | Derive and return a **byte[]** |
| **getAlgorithm()** | KDF algorithm name |
| **getProviderName()** | Selected provider name |
| **getParameters()** | KDF initialization parameters, if any |

Distinguish the two parameter groups:

- **KDFParameters** is used when instantiating a KDF instance via a parameterized **getInstance(…)** overload.
- **AlgorithmParameterSpec** describes the inputs of a derivation call in **deriveKey(…)** or **deriveData(…)**.

For HKDF, **HKDFParameterSpec** is an **AlgorithmParameterSpec**, not a **KDFParameters**—do not pass it to the wrong overload by mistake.

### 6.1. deriveKey() and deriveData()

**Prefer deriveKey() when the result is a cryptographic key:**

```java
SecretKey key = kdf.deriveKey("AES", derivationSpec);
```

The result is a **SecretKey** carrying the **AES** algorithm label, suitable for passing directly to APIs such as **Cipher.init(…)**.

**deriveData() returns raw bytes:**

```java
byte[] material = kdf.deriveData(derivationSpec);
```

Use it only when the application genuinely needs a byte array as keying material for another protocol or API. If the keying material cannot be exported/extracted from the provider, **deriveData()** may throw **UnsupportedOperationException**. Avoid converting raw key bytes into strings for logging, serialization, or sending over unprotected channels.

## 7. Complete HKDF-SHA256 Example on Java 25

The following example generates a random IKM and salt for demonstration purposes, then derives an AES-256 **SecretKey**. In production, IKM usually comes from a shared secret or key management system; you should not generate a new key on every run if the protocol requires two parties to reproduce the same key.

```java
// File: HkdfAesKeyDemo.java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.security.spec.AlgorithmParameterSpec;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HkdfAesKeyDemo {

    public static void main(String[] args)
            throws GeneralSecurityException {

        SecureRandom random = new SecureRandom();

        // Random IKM generated solely for API demonstration.
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        random.nextBytes(ikm);
        random.nextBytes(salt);

        byte[] info = "demo/v1/aes-gcm/content-key"
                .getBytes(StandardCharsets.UTF_8);

        try {
            KDF hkdf = KDF.getInstance("HKDF-SHA256");

            AlgorithmParameterSpec parameters =
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(info, 32);

            SecretKey key = hkdf.deriveKey("AES", parameters);

            System.out.println("KDF: " + hkdf.getAlgorithm());
            System.out.println("Key algorithm: " + key.getAlgorithm());
            System.out.println("Provider: " + hkdf.getProviderName());
        } finally {
            // Best-effort clearing; does not guarantee erasing all copies in the JVM.
            Arrays.fill(ikm, (byte) 0);
        }
    }
}
```

Compile and run on JDK 25:

```bash
javac --release 25 HkdfAesKeyDemo.java
java HkdfAesKeyDemo
```

**Explanation:**

1. **KDF.getInstance("HKDF-SHA256")** requests a provider offering HKDF with SHA-256.
2. **HKDFParameterSpec.ofExtract()** begins configuring the Extract phase.
3. **addIKM(ikm)** supplies the input keying material.
4. **addSalt(salt)** supplies the salt.
5. **thenExpand(info, 32)** requests running Extract then Expand, producing 32 bytes.
6. **deriveKey("AES", parameters)** returns a **SecretKey** with algorithm AES.

In the example, both salt and IKM are generated randomly so it runs standalone easily. In a two-party protocol needing the same key, both sides must share the same IKM, salt, info, algorithm, and encoding; salt can be transmitted/stored publicly alongside necessary metadata. **Do not log IKM or keys**. Calling **Arrays.fill** is only best-effort because the JVM/provider may have created internal copies.

### 7.1. Delayed Provider Selection

When no provider is specified, **KDF** may defer provider selection until **deriveKey()** or **deriveData()** is called. This lets the implementation choose a provider capable of handling the actual key material type, such as a non-extractable key residing in hardware.

Retrieve the provider from **the exact instance that performed the derivation**:

```java
KDF hkdf = KDF.getInstance("HKDF-SHA256");
SecretKey key = hkdf.deriveKey("AES", parameters);

String selectedProvider = hkdf.getProviderName();
```

Do not call **getProviderName()** or **getParameters()** too early if delayed selection is needed; provider selection may already have occurred and cannot be changed afterward.

## 8. Using HKDF Parameters for Each Phase

**HKDFParameterSpec** models three cases: Extract, Expand, and Extract-then-Expand.

### 8.1. Extract then Expand — The Common Case

```java
AlgorithmParameterSpec spec =
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);
```

This is the standard pattern when starting from IKM and wanting to derive a complete key. **thenExpand(info, length)** builds the specification for both phases.

### 8.2. Extract Only

If the protocol requires the PRK as the output of the Extract phase:

```java
HKDFParameterSpec extractSpec =
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .extractOnly();
```

**extractOnly()** creates the specification for the Extract phase. If you need to retain the PRK or pass it to another step, choose a representation and key algorithm label appropriate for the provider/protocol; do not arbitrarily export the PRK or treat it as a final encryption key.

### 8.3. Expand Only from an Existing PRK

If a protocol already provides a valid PRK and requires running only Expand:

```java
HKDFParameterSpec expandSpec =
        HKDFParameterSpec.expandOnly(prk, info, 32);

SecretKey encryptionKey =
        kdf.deriveKey("AES", expandSpec);
```

Here, **prk** must be a pseudorandom key suitable for HKDF Expand, not a password or arbitrary string. If you have initial IKM and have not properly performed Extract, use Extract-then-Expand instead of skipping the first phase.

## 9. info and Deriving Multiple Subkeys

A key benefit of HKDF is creating independent subkeys per purpose. For example, a session secret used for both communication directions and both encryption/authentication purposes. Use distinct context labels per the protocol specification.

```java
byte[] clientToServerInfo =
        "chat/v2/client-to-server/aes-key"
                .getBytes(StandardCharsets.UTF_8);

byte[] serverToClientInfo =
        "chat/v2/server-to-client/aes-key"
                .getBytes(StandardCharsets.UTF_8);
```

With the same IKM and salt, different **info** produces different outputs. Do not rely merely on variable names in code; labels must be standardized, versioned, and both sides of the protocol must agree on the byte encoding.

### 9.1. Do Not Use the Same Output for All Purposes

If the system needs separate encryption and authentication keys, derive two outputs with different contexts, or follow what the protocol standard defines. Do not reuse an AES key as an HMAC key simply because both APIs accept **SecretKey**.

### 9.2. Do Not Omit Version/Protocol Context

When the protocol changes, labels should include a version or namespace to prevent accidentally reusing output keys across two versions with different semantics. However, do not add arbitrary information that conflicts with the protocol standard: encoding and field order must match across parties.

## 10. How Does a KDF Differ from Password Hashing?

This is the most important security point to remember when applying a KDF.

**HKDF is designed to derive keys from IKM with adequate entropy**, not to store user passwords. HKDF is HMAC-based and runs fast; an attacker can try huge numbers of candidate passwords if you feed a weak password directly into HKDF.

| Problem | Appropriate Approach | Notes |
|---|---|---|
| Deriving keys from an ECDH shared secret | HKDF | Use salt/info per protocol |
| Creating subkeys from a master secret | HKDF or a suitable KDF | Separate keys by purpose |
| Storing login passwords | Password hashing KDF | Use Argon2id, scrypt, or PBKDF2 per policy |
| Encrypting data | AEAD such as AES-GCM or ChaCha20-Poly1305 | Requires nonce, authentication tag, and key management |
| Generating new random keys | **KeyGenerator**/**SecureRandom** or KMS | KDF does not replace an entropy source |

PBKDF2 remains a standardized password-based derivation algorithm and can be used through appropriate APIs such as **SecretKeyFactory**; Argon2id and scrypt are commonly chosen when memory-hard password hashing is needed, via an evaluated implementation/provider. **These options are not HKDF** and should not be conflated into an HKDF-SHA256 example.

Do not do the following:

- Do not call HKDF-SHA256 directly on a user password and store the output as a password hash.
- Do not use SHA-256(password) or HKDF(password) in place of password hashing with a work factor.
- Do not use an HKDF salt to claim password guessing has been slowed down.
- Do not pick iteration/memory parameters for password hashing arbitrarily while ignoring the threat model and organizational standards.

## 11. KDF Does Not Encrypt Data or Manage Key Lifecycles

After deriving a **SecretKey**, the application still needs the appropriate encryption API. For instance, if the key is used with AES-GCM, a unique nonce/IV must be chosen for each encryption with the same key:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");

byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

GCMParameterSpec gcm = new GCMParameterSpec(128, nonce);
cipher.init(Cipher.ENCRYPT_MODE, derivedKey, gcm);

byte[] ciphertext = cipher.doFinal(plaintext);
```

This illustrates how to use the key after derivation; **it is not a complete production encryption workflow**. The application must also properly store/transmit the nonce, authenticate additional data if applicable, manage key rotation, enforce access control, and avoid nonce reuse with the same key.

A KDF does not provide the following capabilities:

- Generating an entropy source when IKM is not strong enough.
- Storing keys in a KMS/HSM or controlling usage permissions.
- Automatically rotating/revoking keys.
- Encrypting plaintext.
- Authenticating messages or guaranteeing integrity without combining appropriate primitives.
- Synchronizing secrets between two parties if they do not share the same inputs and parameters.

## 12. Providers, Algorithm Availability, and Delayed Selection

JCA allows security providers to register implementations. **KDF.getInstance("HKDF-SHA256")** requests an implementation by standard name; the actual provider may depend on the JDK distribution and security configuration.

On the Java 25 reference JDK, SunJCE provides HKDF. If the application runs on another runtime, check:

```java
KDF kdf = KDF.getInstance("HKDF-SHA256");

// After performing deriveKey/deriveData:
SecretKey key = kdf.deriveKey("AES", parameters);
System.out.println(kdf.getProviderName());
```

If no provider supports the algorithm, **getInstance(…)** throws **NoSuchAlgorithmException**. If a provider has the algorithm but does not support the parameters, you may encounter **InvalidAlgorithmParameterException**.

### 12.1. When to Specify a Provider?

Specify a provider when there is an explicit deployment requirement, for example:

- Policy mandates an evaluated or certified provider.
- Key material resides in a hardware device and only the corresponding provider can access it.
- Consistent behavior is needed across controlled environments.

Do not hard-code a provider name just because you saw it in an online example. Pinning a provider can prevent the application from running in environments where that provider is not installed. Coordinate with the system's security policy, JDK deployment, and HSM/KMS setup.

### 12.2. Is a KDF Instance Thread-Safe?

Java SE 25 documentation explicitly states: unless an implementation specifies otherwise, the methods of a **KDF object are not thread-safe**. If multiple threads need to use the same instance concurrently, the application must synchronize access. A simpler approach is often creating a separate KDF instance per operation/thread when cost and provider allow.

Do not store a **KDF object** in a singleton by default and invoke it concurrently from every request without verification or synchronization.

## 13. Error Handling and Parameter Validation

Common exceptions:

| Exception | Common Cause | How to Handle |
|---|---|---|
| **NoSuchAlgorithmException** | Provider does not support the KDF name or output key algorithm | Verify standard name, JDK/provider, and target algorithm |
| **InvalidAlgorithmParameterException** | Invalid HKDF spec, invalid length, or unsupported by provider | Verify IKM, salt, info, output length, and provider |
| **NoSuchProviderException** | Specified provider is not registered | Check provider configuration |
| **NullPointerException** | Required parameter is null | Validate inputs at the boundary |
| **UnsupportedOperationException** | deriveData requests non-extractable output | Use deriveKey if the key must stay in the provider |

Example wrapper with boundary error handling:

```java
public SecretKey deriveKey(
        byte[] ikm,
        byte[] salt,
        byte[] info) {

    Objects.requireNonNull(ikm, "ikm");
    Objects.requireNonNull(salt, "salt");
    Objects.requireNonNull(info, "info");

    try {
        KDF kdf = KDF.getInstance("HKDF-SHA256");

        AlgorithmParameterSpec spec =
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 32);

        return kdf.deriveKey("AES", spec);
    } catch (NoSuchAlgorithmException
             | InvalidAlgorithmParameterException ex) {
        throw new IllegalStateException(
                "Unable to derive AES key using HKDF-SHA256", ex);
    }
}
```

This is an error-handling example for an internal service. Real applications must decide which errors represent deployment configuration issues versus input data errors, and never return provider/secret details in user-facing responses.

### 13.1. Validating Length and Data

Before calling the KDF, confirm:

- IKM has a trustworthy origin and adequate entropy.
- Salt and info use the exact encoding and lengths per the protocol.
- Output length does not exceed the algorithm limit.
- The algorithm name is a standard name supported by the provider.
- The output key algorithm is compatible with the primitive that will consume it.
- Both sides have identical inputs/context when the same key needs to be reproduced.

Do not treat a check like **ikm.length >= 32** as general proof that IKM has 256 bits of entropy. Byte length and actual entropy are two distinct concepts.

## 14. Testing a KDF Properly

A test should verify **consistency and contract**, without printing keys to the console.

### 14.1. Same Inputs Must Produce the Same Output

With HKDF, if the algorithm, IKM, salt, and info are identical, the output must be identical by definition of the algorithm. Tests can compare encoded keys in a test environment when the provider returns an extractable key; avoid logging this value:

```java
@Test
void sameInputsDeriveSameKey() throws Exception {
    byte[] ikm = new byte[32];
    byte[] salt = new byte[32];
    byte[] info = "test/v1/aes-key"
            .getBytes(StandardCharsets.UTF_8);

    Arrays.fill(ikm, (byte) 0x11);
    Arrays.fill(salt, (byte) 0x22);

    SecretKey first = deriveAes256Key(ikm, salt, info);
    SecretKey second = deriveAes256Key(ikm, salt, info);

    assertEquals("AES", first.getAlgorithm());
    assertArrayEquals(first.getEncoded(), second.getEncoded());
}
```

This is a unit test with dummy data, not a test using production keys. If the provider returns a non-extractable key, **getEncoded()** may return null; in that case, verify via a test cryptographic operation or an appropriate provider-specific mechanism instead of forcing key extraction.

### 14.2. Changing info Must Produce a Different Output

```java
@Test
void differentPurposeLabelsDeriveDifferentKeys() throws Exception {
    byte[] ikm = testIkm();
    byte[] salt = testSalt();

    SecretKey encryptionKey = deriveAes256Key(
            ikm, salt, utf8("service/v1/encryption"));

    SecretKey authenticationKey = deriveAes256Key(
            ikm, salt, utf8("service/v1/authentication"));

    assertFalse(Arrays.equals(
            encryptionKey.getEncoded(),
            authenticationKey.getEncoded()));
}
```

This test demonstrates domain separation for a provider that returns key bytes. In production, do not rely on a single test to prove algorithmic security; verify RFC test vectors, run interoperability tests with the peer, and review protocol encoding.

### 14.3. Using RFC 5869 Test Vectors

To verify HKDF correctness, use official test vectors from RFC 5869 for Extract-and-Expand, Extract-only, and Expand-only cases. The vectors verify byte outputs against published IKM/salt/info/output lengths. Never generate expected output using the implementation under test itself.

## 15. Protecting Key Material in Applications

A KDF is one part of the key protection chain. The following principles must be applied:

1. **Never hard-code IKM or derived keys** in source code, YAML, Dockerfiles, or Git repositories.
2. Obtain IKM from key agreement, KMS/HSM, or an organization-controlled source.
3. Never log **SecretKey.getEncoded()**, IKM, PRK, derived bytes, or credentials.
4. Minimize the places that can read keys and bind keys only to the required operations.
5. Use context info to separate purpose, protocol version, direction, and role per the standard.
6. Store salt/metadata publicly if key reproduction is needed; ensure metadata is neither altered nor lost.
7. Design key rotation and versioning; when the master secret changes, have a migration procedure for encrypted data.
8. Verify provider, algorithm availability, and compliance requirements in each environment.
9. Clear temporary byte arrays on a best-effort basis when possible; understand that the JVM/provider may make internal copies.
10. Do not manually implement HKDF by chaining HMAC when the standard API and a supported provider are available.

### 15.1. Should SecretKey Be Cached?

Keeping a derived key in memory can reduce derivation overhead, but increases secret lifetime and exposure surface. Decide based on the threat model, session lifecycle, key rotation, and key management policy. Never cache a key indefinitely across multiple tenants/sessions if the protocol requires key separation.

### 15.2. Does Salt Need to Be Stored?

If two parties need to reproduce the same key, the receiver must have the exact salt used (unless salt is fixed by the protocol). Salt generally does not need to be secret and can be stored alongside ciphertext or metadata. However, metadata integrity still matters: the protocol must protect required parameters against unauthorized modification.

## 16. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| KDF API is still preview in Java 25 | JEP 510 is **final** in Java 25 |
| --enable-preview is needed to use KDF | Not needed on JDK 25 |
| KDF.getInstance("AES") creates an AES key | AES is the output key algorithm in deriveKey; a KDF algorithm example is HKDF-SHA256 |
| HKDF creates new entropy | A KDF does not make a weak IKM strong |
| Salt must be secret | HKDF salt generally does not need to be secret |
| info is a key | info is context/application-specific input |
| HKDF is password hashing | HKDF does not replace Argon2id/scrypt/PBKDF2 |
| KDF encrypts data itself | KDF only derives keying material |
| deriveData() always works | It can be rejected if output is non-extractable |
| KDF instances are thread-safe | The API does not guarantee thread safety; synchronize or use separate instances |
| One key can be used for all purposes | Keys should be separated by domain/purpose with appropriate context |
| If salt is lost, you can just generate a new salt | To reproduce an old key, you must have the exact parameters originally used |
| Having a standard API means every provider supports every KDF | You must check provider and algorithm availability |

## 17. Roadmap for Adopting the KDF API in Modern Java Projects

A controlled rollout process:

1. **Identify the problem:** do you need to derive keys from a shared secret, a master key, or a password? If it is a password, choose an appropriate password hashing KDF instead of HKDF.
2. **Choose the algorithm:** check against the protocol standard, security policy, and provider. For HKDF, pick a suitable hash variant such as SHA-256/384/512.
3. **Define inputs:** determine the IKM source, salt, info, output length, protocol version, and purpose.
4. **Verify the provider:** check JDK distribution, provider, algorithm names, and hardware/compliance requirements.
5. **Integrate the API:** use KDF.getInstance, HKDFParameterSpec, and deriveKey.
6. **Separate keys by purpose:** use standardized info/context labels and avoid reusing the same key across roles.
7. **Test:** run RFC test vectors, interoperability tests, invalid-parameter tests, and key lifecycle tests.
8. **Protect runtime:** do not log secrets, minimize key exposure, and review memory/caching/rotation.
9. **Deploy per environment:** verify provider and JDK version across local, CI, staging, and production.
10. **Track upgrades:** when changing JDK/provider, verify algorithm support, provider selection, and interoperability results.

## 18. Practice Exercises

**Exercise 1 — API Status:** Explain why KDF does not require --enable-preview on Java 25. Name the official JEP and the preceding preview version.

**Exercise 2 — Algorithm Separation:** Write a method that obtains a KDF with HKDF-SHA256, then derives an AES algorithm SecretKey. Indicate which parameter is the KDF name and which is the output key name.

**Exercise 3 — Input Roles:** Use the same IKM and salt but two different info values for encryption and authentication. Explain why domain separation is useful.

**Exercise 4 — Extract and Expand:** Draw an HKDF Extract-then-Expand diagram and map addIKM, addSalt, and thenExpand to their corresponding components.

**Exercise 5 — Key Bytes vs. SecretKey:** Compare deriveKey() with deriveData(). State why SecretKey is preferred when working with JCA Cipher and when raw bytes might be rejected.

**Exercise 6 — Passwords:** A system wants to store login passwords by calling HKDF-SHA256 on the password string. Review the design and recommend an appropriate password hashing KDF.

**Exercise 7 — Providers:** Write a snippet calling getProviderName() after deriving a key. Explain delayed provider selection and why provider details should not be queried too early if keying material is bound to a hardware provider.

**Exercise 8 — Length:** For HKDF-SHA256, calculate the maximum output limit per RFC 5869. Choose a 32-byte output for AES-256 and explain why there is no need to request a larger output.

**Exercise 9 — Testing:** Write unit tests proving the same IKM/salt/info gives repeatable results and different info produces different keys. Do not print key bytes to the console.

**Exercise 10 — Production Design:** Create a checklist covering IKM source, salt persistence, info encoding, key rotation, provider compliance, log redaction, and interoperability.

## 19. Completion Checklist

- [ ] State accurately that JEP 510 is a final API in Java 25.
- [ ] Know that JEP 478 was the preview in JDK 24; do not use preview flags for Java 25 final.
- [ ] Understand that a KDF derives keys from IKM and additional data, without generating entropy itself.
- [ ] Distinguish IKM, salt, info, and output length.
- [ ] Describe HKDF Extract and Expand per RFC 5869.
- [ ] Know the standard names HKDF-SHA256, HKDF-SHA384, and HKDF-SHA512.
- [ ] Distinguish the KDF algorithm from the output key algorithm in deriveKey.
- [ ] Use HKDFParameterSpec.ofExtract() and thenExpand(…) properly.
- [ ] Know when to use deriveKey() and the limitations of deriveData().
- [ ] Verify provider/algorithm availability on the deployment JDK.
- [ ] Understand delayed provider selection and KDF instance thread-safety limitations.
- [ ] Never use HKDF to hash passwords or replace password-based KDFs.
- [ ] Never confuse KDF with key generation, key agreement, encryption, or key management.
- [ ] Separate keys by purpose using protocol-compliant context info.
- [ ] Never log, hard-code, or commit IKM/PRK/derived keys.
- [ ] Have test vectors/interoperability tests and a key rotation plan.

## Official References

- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): goals, final status in Java 25, and API examples.
- [Java SE 25 — javax.crypto.KDF](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): getInstance, delayed provider selection, deriveKey, deriveData, and thread safety.
- [Java SE 25 — HKDFParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): Extract, Expand, and Extract-then-Expand.
- [Java SE 25 — KDFParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDFParameters.html): KDF initialization parameters.
- [Java SE 25 — KDFSpi](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDFSpi.html): SPI for providers.
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): HKDF-SHA256/384/512 names.
- [Java Cryptography Architecture Reference Guide — The KDF Class](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): using KDF and the SunJCE provider.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF)](https://www.rfc-editor.org/rfc/rfc5869): algorithm definition and test vectors.
- [NIST SP 800-56C Rev. 2](https://csrc.nist.gov/pubs/sp/800/56/c/r2/final): recommendations for key derivation from shared secrets in key establishment schemes.

## Conclusion

**The Key Derivation Function API is an official part of Java 25, no longer in preview.** JEP 510 brings KDF into JCA with a unified API to instantiate implementations by provider and derive keys as SecretKey or byte data. In JDK 25, HKDF-SHA256/384/512 are standard named algorithms; HKDF turns IKM of suitable quality into subkeys separated by salt and context info.

What matters is using the right tool for the right job: **HKDF to derive keys from keying material with adequate entropy; password hashing KDFs to protect passwords; Cipher to encrypt; KMS/HSM to manage key lifecycles.** When info, salt, output length, provider, and key rotation are designed according to a clear protocol, Java 25 enables applications to use a standard API that integrates well with JCA and is easier to verify in modern development.
