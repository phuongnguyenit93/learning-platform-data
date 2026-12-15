# KDF Model, Algorithms, Derivation Parameters, and Cryptographic Providers

## 1. Why Do We Need a Key Derivation Function?

An application often needs to create multiple keys for different purposes: encrypting data, authenticating messages, protecting an exchange channel, or separating keys by session and by protocol. If one root secret is used across multiple functions, managing its lifecycle and scope of use becomes hard to control. If an application manually concatenates strings, hashes, or truncates bytes to construct keys, it can inadvertently produce weak, duplicate, or improperly separated keys.

A **Key Derivation Function (KDF)** is an algorithm that derives new keying material from *input keying material* (IKM) along with additional parameters. A KDF is designed to transform cryptographic inputs into one or more structured output values that are reproducible when parties use the same algorithm, inputs, and parameters.

Java 25 adds the standard **Key Derivation Function API** under **JEP 510**. The API resides in the `javax.crypto` package, providing the `KDF` class, the `HKDFParameterSpec` parameter interface, and a provider mechanism following the Java Cryptography Architecture (JCA). JEP 510 is the finalized version of the API previewed in Java 24; in Java 25, the API is final and does not require `--enable-preview`. [JEP 510](https://openjdk.org/jeps/510)

This lesson belongs to the **Key Derivation API** chapter of module `JAVA_VERSION_JAVA25`. The focus is on **the KDF model, algorithms, derivation parameters, and cryptographic providers**; it covers only APIs and practices applicable in modern Java.

### Learning Outcomes

After this lesson, you can:

1. Distinguish KDF from regular hashing, encryption, key agreement, and password hashing.
2. Explain IKM, salt, PRK, info, and the two HKDF-Extract/HKDF-Expand steps.
3. Use `KDF.getInstance`, `deriveKey`, `deriveData`, and `HKDFParameterSpec` on Java 25.
4. Choose key lengths and output algorithms per protocol rather than arbitrarily slicing or concatenating bytes.
5. Understand how providers supply algorithms, verify support, and handle provider selection.
6. Design domain separation, key lifecycles, test-vector verification, and secure operations.
7. Recognize when HKDF should not be used, especially deriving directly from user passwords.

## 2. Final Status of the KDF API in Java 25

| Milestone | JEP | Status |
| --- | --- | --- |
| Java 24 | JEP 478 | Preview |
| **Java 25** | **JEP 510** | **Final / permanent** |

Core types of the Java 25 API:

| Type | Package | Role |
| --- | --- | --- |
| `KDF` | `javax.crypto` | Create a KDF instance and perform derivation |
| `KDFParameters` | `javax.crypto` | Algorithm/provider-specific initialization parameters if needed |
| `KDFSpi` | `javax.crypto` | SPI for providers implementing a KDF |
| `HKDFParameterSpec` | `javax.crypto.spec` | Parameters for HKDF Extract, Expand, or Extract-then-Expand |
| `SecretKey` | `javax.crypto` | Represents an output or input secret key |
| `AlgorithmParameterSpec` | `java.security.spec` | Algorithm parameter type passed to the derivation operation |

In JDK 25, the standard HKDF algorithm names include:

- `HKDF-SHA256`
- `HKDF-SHA384`
- `HKDF-SHA512`

These are HKDF variants using HMAC with the respective hash functions, defined in RFC 5869. The reference JDK's `SunJCE` provider supplies these variants. Other providers may support a different set of algorithms; applications must verify the actual provider in their deployment environment. [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html) · [JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html)

**Scope note:** the KDF API does not automatically implement every existing KDF. Having the `KDF` class in Java 25 does not mean the default JDK includes Argon2id, scrypt, or all password-based algorithms. Supported algorithms must be checked against the specification and provider.

## 3. What Problem Does a KDF Solve?

A KDF is useful when an application already has **input keying material with adequate entropy** and needs to derive a key for a specific purpose.

Examples of IKM sources:

- A shared secret from a key agreement such as ECDH or X25519.
- A shared secret obtained from a KEM mechanism.
- A root key managed by a KMS/HSM, if the provider and KDF support handling that key type.
- Keying material supplied by a defined protocol or cryptographic system.

~~~mermaid
flowchart TD
    A["IKM source with entropy"] --> B["KDF / HKDF"]
    S["Salt (if protocol uses it)"] --> B
    I["Info: context and purpose"] --> B
    B --> K1["AES key for encryption"]
    B --> K2["HMAC key for authentication"]
    B --> K3["Session / other protocol key"]
~~~

Each output key must have a **clear purpose, algorithm, length, and lifecycle**. Never use the same key across multiple primitives just because it has enough bytes.

### KDF Does Not Replace Other Primitives

| Mechanism | Responsibility |
| --- | --- |
| KDF | Derives key material from IKM and parameters |
| Hash | Produces a digest from data; does not inherently produce a secret key |
| KeyGenerator | Generates a new key using an appropriate random source |
| KeyAgreement | Two parties establish a shared secret via a key exchange protocol |
| KEM | Encapsulation/decapsulation producing a shared secret and encapsulation ciphertext |
| Cipher | Encrypts/decrypts using an appropriate key and parameters |
| MAC | Generates/verifies message authentication codes |
| Password KDF | Slows down/reduces effectiveness of password guessing and derives material from low-entropy passwords |

Never use `SHA-256(password)` and treat the result as a secure key. A regular hash provides no inherent defense against offline password guessing, and you should not invent a custom KDF by iterating hashes or concatenating strings.

## 4. The HKDF Model: Extract and Expand

Java 25 implements HKDF per **RFC 5869**. HKDF consists of two logical stages:

~~~text
Input Keying Material (IKM)
          |
          v
   HKDF-Extract(salt, IKM)
          |
          v
   Pseudorandom Key (PRK)
          |
          v
   HKDF-Expand(PRK, info, L)
          |
          v
   Output Keying Material (OKM)
~~~

### 4.1. Extract

`HKDF-Extract` takes IKM and salt and produces a pseudorandom key (PRK). You can think of this as normalizing input material into a pseudorandom key suitable for the expansion step.

In RFC 5869, salt is an input that does not necessarily need to be secret. When no salt is provided, HKDF uses the default value specified by the RFC. If the protocol defines its own salt, you must follow that protocol's rules for generating, transmitting, and validating the salt.

### 4.2. Expand

`HKDF-Expand` takes PRK, context information `info`, and output length `L`, and produces output keying material (OKM). `info` binds the derived key to an application or context, such as:

- Protocol name and version.
- Intended use: encryption or authentication.
- Client/server role or send/receive direction.
- Algorithm and suite identifier.
- Session identifier or context standardized by the protocol.

By varying `info`, the same IKM can derive different keys for different purposes. This is **domain separation**: preventing an output key from accidentally being used in the wrong protocol or wrong role.

### 4.3. Extract-then-Expand

This is the common path when starting with initial IKM and wanting to produce an output key:

\[
PRK = HKDF\text{-}Extract(salt, IKM)
\]

\[
OKM = HKDF\text{-}Expand(PRK, info, L)
\]

Where `L` is the number of output bytes. RFC 5869 caps the maximum Expand length at `255 × HashLen`, where `HashLen` is the output size of the corresponding HMAC hash. Providers must reject parameters that exceed the limit.

**Do not concatenate multiple outputs to bypass the limit** or alter the RFC structure. If a protocol requires multiple keys, define separate labels/contexts and derive them per the specification.

## 5. Understanding IKM, Salt, Info, and Output Length

| Parameter | Meaning | Design Requirement |
| --- | --- | --- |
| IKM | Input keying material, secret input or keying material with entropy | Must come from a trusted source with adequate entropy; do not use arbitrary strings |
| Salt | Extract parameter, not necessarily secret | Per protocol; may be random or a defined public value |
| PRK | Result of Extract | Intermediate keying material; must be protected as a secret |
| Info | Context/application-specific information for Expand | Use clear labels, unambiguous encoding, separated by purpose |
| L | OKM length in bytes | Must match target algorithm requirements and HKDF limits |

### IKM Is Not Always a Password

IKM is typically a shared secret or keying material with sufficiently high entropy. A user-chosen password may have low entropy and be guessable; HKDF is not designed to amplify the entropy of a weak password.

### Salt Is Not a Secret Key

Salt can often be transmitted alongside protocol data. Its role is to serve as an input to Extract per HKDF rules, not to replace a secret or make a weak password harder to guess.

### Info Is Not a Place to Store Secrets

`info` is used to bind context. Do not put access tokens, passwords, private keys, or secret payloads into info. If context includes identifiers, standardize the encoding and ensure both parties use identical bytes.

### Output Length Must Match the Target Algorithm

For example:

| Output | Common Length |
| --- | ---: |
| AES-128 key | 16 bytes |
| AES-192 key | 24 bytes |
| AES-256 key | 32 bytes |
| HMAC key | Per protocol and cryptographic policy |

These numbers are key representation lengths, not arbitrary rules of thumb. Use the exact length required by the protocol or security design. Do not slice a random output to fit a target API without revisiting the design.

## 6. Java 25 API: KDF and HKDFParameterSpec

### 6.1. Creating a KDF Instance

~~~java
KDF kdf = KDF.getInstance("HKDF-SHA256");
~~~

`getInstance` requests a provider implementing the algorithm. If none is found, the method may throw `NoSuchAlgorithmException`. Overloads allow specifying a `Provider` name or object; only pin a provider when the system has explicit implementation requirements.

### 6.2. Creating Extract-then-Expand Parameters

~~~java
AlgorithmParameterSpec params =
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);
~~~

Components:

- `HKDFParameterSpec.ofExtract()` creates a builder for HKDF Extract.
- `addIKM(...)` supplies input keying material.
- `addSalt(...)` supplies salt.
- `thenExpand(info, 32)` finalizes the Extract-then-Expand parameters with info and a 32-byte output length.

`HKDFParameterSpec` has parameter forms for Extract, Expand, and Extract-then-Expand. The builder can accept IKM/salt as `byte[]` or `SecretKey`; multiple components can be added sequentially in order. This is useful when part of the key material resides in a cryptographic device and cannot be exported as a byte array. [HKDFParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) · [Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html)

### 6.3. Deriving into a SecretKey

~~~java
SecretKey key = kdf.deriveKey("AES", params);
~~~

`deriveKey` returns a `SecretKey` with the requested algorithm, such as `AES`. Prefer the key object form when passing directly to other cryptographic APIs; avoid converting keys to strings or logging key bytes.

### 6.4. Deriving Raw Data

~~~java
byte[] material = kdf.deriveData(params);
~~~

`deriveData` returns a raw byte array. It is useful when a protocol genuinely requires raw keying material or when the result cannot be represented as a `SecretKey` in a way the provider supports.

If the keying material is non-extractable, `deriveData` may throw `UnsupportedOperationException`. Do not call `getEncoded()` on a `SecretKey` and assume the result is always non-null; hardware-backed/non-extractable keys may disallow export.

## 7. Complete Example: Deriving an AES-256 Key from IKM

The following example uses simulated data to illustrate the API. In a real application, `ikm` must come from a designed and verified cryptographic source, not a hard-coded constant.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfKeyDerivation {

    private HkdfKeyDerivation() {
    }

    public static SecretKey deriveAes256Key(
            byte[] ikm,
            byte[] salt,
            String purpose) throws GeneralSecurityException {

        byte[] info = (
                "com.example.orders/v1/aes-256/" + purpose
        ).getBytes(StandardCharsets.UTF_8);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        var parameters = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);

        return hkdf.deriveKey("AES", parameters);
    }
}
~~~

Breakdown:

1. `KDF.getInstance("HKDF-SHA256")` selects HKDF using HMAC-SHA-256.
2. `ikm` supplies key material; `salt` is the salt per protocol design.
3. `info` binds the key to the application, version, and purpose.
4. `thenExpand(info, 32)` requests 32 output bytes, matching AES-256 key length.
5. `deriveKey("AES", parameters)` returns an AES `SecretKey`.

### What the Example Does Not Do

- It does not create or exchange IKM; the example assumes the input already comes from a trusted source.
- It does not manage salt persistence or protocol transcripts.
- It does not store keys in a KMS/HSM.
- It does not encrypt data or manage nonces.
- It does not handle rotation, key identifiers, revocation, or auditing.
- It does not verify compliance/provider policies of the deployment environment.

This is an **API example**, not a complete protocol to copy verbatim into production.

## 8. Extract-only and Expand-only

In some protocols, the Extract and Expand steps are performed in different places or at different times.

### Extract-only

`extractOnly()` builds parameters for the Extract stage:

~~~java
var extractParameters = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .extractOnly();
~~~

You can then call `deriveData(extractParameters)` to obtain raw PRK when the workflow allows export:

~~~java
byte[] prk = KDF.getInstance("HKDF-SHA256")
        .deriveData(extractParameters);
~~~

PRK is an intermediate secret; do not log it, send it over unprotected channels, or retain it longer than necessary. If using byte arrays, limit their lifetime and consider clearing them after use; overwriting an array in Java does not guarantee absolute physical erasure due to the runtime, copies, and optimizations.

### Expand-only

If you already have a PRK as a `SecretKey`, you can construct Expand parameters:

~~~java
var expandParameters =
        HKDFParameterSpec.expandOnly(prk, info, 32);

SecretKey encryptionKey =
        KDF.getInstance("HKDF-SHA256")
                .deriveKey("AES", expandParameters);
~~~

Here, `prk` must genuinely be a valid PRK per HKDF, and `info` must match the exact context specified by the protocol. Do not use an AES key currently encrypting data as a PRK simply because it is a `SecretKey`.

### When Should the Two Stages Be Separated?

- The protocol requires one party to perform Extract and another to perform Expand.
- Key material is held inside a provider/HSM and export must be avoided.
- A session needs to derive multiple keys with distinct labels from the same PRK.
- The protocol specification explicitly defines the lifecycle of the PRK.

If an application only needs a single key from one IKM, `ofExtract().addIKM(...).addSalt(...).thenExpand(...)` is usually clearer and less error-prone.

## 9. Multi-part IKM and Providers with Non-Exportable Keys

The `HKDFParameterSpec` builder allows adding IKM/salt multiple times:

~~~java
var params = HKDFParameterSpec.ofExtract()
        .addIKM(label)
        .addIKM(sharedSecretKey)
        .addSalt(protocolSalt)
        .thenExpand(info, 32);
~~~

HKDF defines how input components are combined in order. The API allows part of the IKM to be a `SecretKey` rather than forcing all components to be byte arrays. This is useful when key material resides in an HSM or device from which the application is not permitted to read raw bytes.

**Component order is part of the protocol.** Both sides must add IKM/salt parts in the same order and with the same encoding. Changing the order, altering a label, or using different bytes will change the output.

Do not attempt to call `sharedSecretKey.getEncoded()` to concatenate bytes when a key is non-exportable. Pass the `SecretKey` directly into the builder if the provider and KDF implementation support that key type.

## 10. KDF Providers in the Java Cryptography Architecture

`KDF` uses a provider model similar to other JCA engine classes. An application requests an algorithm by name; the selected provider executes the operation.

### Role of the Provider

- Supplies the implementation for an algorithm name, such as `HKDF-SHA256`.
- Determines supported key material types and parameters.
- May integrate with a keystore, hardware device, or key protection mechanism.
- May supply additional algorithms beyond the JDK's default implementations.
- Is responsible for adhering to the JCA SPI contract.

In the Java 25 reference JDK, `SunJCE` provides `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`. This does not mean every JDK vendor or third-party provider must support the exact same set of algorithms. [SunJCE provider algorithm list](https://docs.oracle.com/en/java/javase/25/security/security-developer-guide.pdf)

### Checking Support

You can query registered providers:

~~~java
import java.security.Provider;
import java.security.Security;
import javax.crypto.KDF;

public class KdfProviderCheck {
    public static void main(String[] args) throws Exception {
        KDF kdf = KDF.getInstance("HKDF-SHA256");

        System.out.println("Algorithm: " + kdf.getAlgorithm());

        for (Provider provider : Security.getProviders()) {
            Provider.Service service =
                    provider.getService("KDF", "HKDF-SHA256");

            if (service != null) {
                System.out.println(
                        provider.getName() + " -> " + service.getAlgorithm());
            }
        }
    }
}
~~~

Checking services is useful for inventorying registered providers. However, a provider declaring an algorithm **does not prove** it supports every parameter form or specific key type. Run a test derivation with actual key material and parameter specs in a test environment.

### Specifying a Provider Explicitly

If application policy mandates a specific provider, you can request it by name or object:

~~~java
KDF hkdf = KDF.getInstance("HKDF-SHA256", "SunJCE");
~~~

The provider name must exist and support the algorithm. Hard-coding a provider couples the application to that implementation, causing deployments on other vendors or HSMs to fail. Only pin a provider when compliance, operations, or key custody requires it; otherwise, rely on JCA provider selection and inspect the outcome.

## 11. Delayed Provider Selection and Hardware Key Support

An important characteristic of `KDF` is **delayed provider selection** when calling `getInstance` without specifying a provider. Provider selection can be deferred until `deriveKey` or `deriveData` receives the actual key material.

Reason: the provider needs to know the IKM/`SecretKey` type to select an implementation that can handle it. For instance, a `SecretKey` stored in hardware may be non-extractable; not every provider can use such a key.

Conceptual flow:

~~~mermaid
flowchart TD
    A["KDF.getInstance(algorithm)"] --> B["KDF instance"]
    B --> C["deriveKey / deriveData with parameters"]
    C --> D["Inspect algorithm, params, and key material"]
    D --> E["Select supporting provider"]
    E --> F["Execute derivation"]
~~~

An API caveat: if you call methods like `getProviderName` or `getParameters` before performing a derivation, the first provider supporting the algorithm/initial parameters may be selected early. That provider might not be able to handle the actual key material passed later. When working with non-extractable keys, avoid forcing early provider selection without understanding the consequences.

**Operational takeaway:** provider selection is part of key custody design. If the application requires HSM/PKCS#11, test with the real provider and device rather than only checking the algorithm on a developer machine.

## 12. Thread Safety and KDF Object Lifecycle

The Java SE API specifies that the methods of `KDF` are **not thread-safe**, unless an implementation explicitly documents otherwise. Do not share a `KDF` instance across concurrent threads without synchronization.

A straightforward approach is creating a separate instance per operation:

~~~java
SecretKey deriveKey(byte[] ikm, byte[] salt, byte[] info)
        throws Exception {

    KDF kdf = KDF.getInstance("HKDF-SHA256");

    var params = HKDFParameterSpec.ofExtract()
            .addIKM(ikm)
            .addSalt(salt)
            .thenExpand(info, 32);

    return kdf.deriveKey("AES", params);
}
~~~

If you want to reuse objects to reduce instantiation overhead, evaluate the provider implementation and ensure synchronization per the contract. Do not assume that because some API types are immutable, the entire engine object is safe for concurrent use.

Also treat `HKDFParameterSpec.Builder` as a non-thread-safe builder. Create a separate builder for each parameter construction rather than sharing one across requests.

## 13. Using Derived Keys with AES-GCM

A follow-up example shows how a derived `SecretKey` can be passed to `Cipher`. GCM requires a unique nonce for every encryption under the same key; the example uses a 12-byte random nonce and a 128-bit tag:

~~~java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmExample {

    private static final SecureRandom RANDOM = new SecureRandom();

    public static byte[] encrypt(
            SecretKey key, byte[] plaintext) throws Exception {

        byte[] nonce = new byte[12];
        RANDOM.nextBytes(nonce);

        GCMParameterSpec parameters =
                new GCMParameterSpec(128, nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key, parameters);

        byte[] ciphertext = cipher.doFinal(plaintext);

        // Protocol must store/transmit the nonce alongside ciphertext.
        return concatenate(nonce, ciphertext);
    }

    private static byte[] concatenate(byte[] first, byte[] second) {
        byte[] result = new byte[first.length + second.length];
        System.arraycopy(first, 0, result, 0, first.length);
        System.arraycopy(second, 0, result, first.length, second.length);
        return result;
    }
}
~~~

This example illustrates key usage, not a production storage format. A random 96-bit nonce only offers low collision probability rather than an absolute uniqueness guarantee; systems encrypting many records under the same key must limit usage counts and choose a protocol-appropriate nonce allocation mechanism (such as a persistently managed unique counter). When deploying:

- Never reuse the same nonce with the same AES-GCM key.
- Use a suitable random source and design nonces per the protocol to avoid collisions.
- Ensure the nonce is transmitted alongside ciphertext and authenticated as required by the protocol.
- When decrypting, use the exact nonce and tag; handle authentication failures.
- Include a key version/key identifier to select the right key when decrypting historical data.
- Never use the same output key for encryption and HMAC; derive separate keys with different `info`.

In production code, also consider standardized data packaging/storage APIs instead of raw byte concatenation without version/length framing.

## 14. HKDF Is Not Password Hashing

This is a critical security distinction.

**HKDF** is suitable when IKM already has sufficiently high entropy, such as a shared secret from key agreement. It is optimized to extract and expand key material, not to make password guessing expensive.

User passwords typically have low entropy and are guessable. If HKDF-SHA256 is used directly on a password, an attacker can run fast dictionary attacks; salt alone does not turn a weak password into a strong secret.

| Need | Appropriate Direction |
| --- | --- |
| Deriving multiple keys from an ECDH/shared secret | HKDF per protocol |
| Separating encryption/authentication keys from PRK | HKDF with distinct info/domain separation |
| Storing user passwords | Dedicated password hashing/KDF such as Argon2id or scrypt; PBKDF2 when required by standards/policy |
| Generating new independent random keys | `KeyGenerator` or a KMS/HSM system |
| Exchanging/establishing a shared secret | KeyAgreement or KEM, then applying a KDF if specified by the protocol |

The JDK 25 KDF API and default provider support HKDF; **do not infer** that the API automatically supplies Argon2id/scrypt. If the application needs password hashing, choose a maintained, audited implementation, tune work factors to the threat model and current hardware, and store salt/parameters in a standardized format.

Avoid legacy patterns such as single-pass MD5/SHA-1 hashes or homegrown digest loops in place of modern password hashing.

## 15. Testing: Test Vectors, Determinism, and Interoperability

KDFs are deterministic: the same algorithm, IKM, salt, info, and output length must produce the same output per the specification. Therefore, **standard test vectors** are foundational for verifying implementations and cross-provider compatibility.

### Essential Test Categories

1. **RFC test vectors:** use HKDF test vectors from RFC 5869 matching SHA-256/SHA-384/SHA-512 implementations.
2. **Parameter validation:** empty inputs, missing salt, missing info, output length 0, length exceeding limits.
3. **Algorithm support:** confirm providers support the required HKDF names.
4. **Cross-provider compatibility:** run the same test vectors across permitted providers.
5. **Context separation:** changing `info` by purpose must produce distinct outputs.
6. **Key use:** derived keys have the right algorithm/length and work with the corresponding Cipher/MAC.
7. **Non-extractable keys:** if using an HSM, test with a real key and confirm no export is required.
8. **Failure behavior:** unsupported algorithms/providers or invalid parameters must be handled cleanly.

### Example Output Structure Test

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import javax.crypto.SecretKey;
import org.junit.jupiter.api.Test;

class HkdfKeyDerivationTest {

    @Test
    void derivesAes256Key() throws Exception {
        byte[] ikm = new byte[32];
        byte[] salt = new byte[16];

        SecretKey key = HkdfKeyDerivation.deriveAes256Key(
                ikm, salt, "encryption");

        assertNotNull(key);
        assertEquals("AES", key.getAlgorithm());
        assertEquals(32, key.getEncoded().length);
    }
}
~~~

This is a smoke test with dummy data and a provider returning extractable keys. It **does not replace RFC 5869 test vectors** and must not be used to prove cryptographic correctness. With HSMs or non-extractable keys, do not test using `getEncoded().length`; verify by using the key in an allowed cryptographic operation.

### Do Not Generate Expected Outputs from the Implementation Itself

If a test takes the first-run output and hard-codes it as expected, it only checks repeatability of the current code rather than verifying RFC compliance. Use independent vectors from a trusted source and test both sides if the protocol is cross-language.

## 16. Key Management and Production Deployment

A standard API reduces boilerplate code, but does not replace key management architecture.

### IKM Sources and Storage

- Prefer shared secrets/key material from a KMS, HSM, or reviewed key exchange protocol.
- Never hard-code IKM in source code, Docker images, or public configuration files.
- Limit exporting key bytes; pass `SecretKey` through the provider when supported by the implementation.
- Separate key usage permissions from administration/rotation permissions.
- Define key identifiers, versions, owners, and expiration/rotation dates.
- Never write IKM, PRK, OKM, or `SecretKey.getEncoded()` to logs.

### Salt and Info

- Standardize `info` encoding, such as UTF-8 with well-defined labels and versions.
- Include protocol, purpose, direction, and version in domain separation where appropriate.
- Salt must be stored/transmitted with the context if the protocol requires key reproduction; salt does not need secrecy but must be preserved accurately.
- Do not take an arbitrary string from a request as `info` unless both sides share identical canonicalization rules.
- Do not add/remove prefixes arbitrarily when the protocol defines exact byte layouts.

### Rotation and Decrypting Historical Data

When deriving keys from a root key, changing the root key produces new outputs. Encrypted data needs metadata to identify which key version to use when decrypting:

~~~text
EncryptedRecord
├── formatVersion
├── keyId / keyVersion
├── salt (if used by protocol)
├── nonce
├── ciphertext
└── authenticationTag (if stored separately)
~~~

This is an illustrative logical structure, not a standard format. During rotation, keep decryption working for older data for the permitted retention window, switch new encryptions to the new key version, and retire old keys per policy. Do not delete a root key until you are sure retained data no longer depends on it.

### Protecting In-Memory Data

Java cannot guarantee absolute erasure of all secret copies because the runtime, providers, garbage collector, and optimizations may create copies. Therefore:

- Minimize the lifetime of byte arrays holding secrets.
- Do not keep secrets in singletons or unbounded caches without a policy.
- If the API/provider supports non-extractable keys, prefer keeping keys inside the provider.
- You may overwrite byte arrays after use within application-controlled scopes, without claiming this constitutes absolute secure zeroization.
- Restrict heap dumps, core dumps, and process access in environments handling keys.

## 17. Common Pitfalls and How to Fix Them

| Error/Misconception | Consequence | Fix |
| --- | --- | --- |
| Using HKDF directly with passwords | Vulnerable to fast brute-force | Use dedicated password hashing/KDF |
| Using SHA-256 and slicing 32 bytes | Lacks HKDF extract/expand/domain separation | Use KDF API and protocol parameters |
| Omitting `info` | Key purposes may not be clearly separated | Set protocol-defined labels/context |
| Using the same output for AES and HMAC | Violates key separation | Derive separate keys with distinct info |
| Arbitrarily picking output length | Key mismatches algorithm/protocol | Use exact standardized length |
| Mistaking salt for a secret | Unnecessary storage/exchange complexity | Understand salt is non-secret; still preserve its exact value |
| Calling `getEncoded()` and logging keys | Secret exposure | Do not log keys; use `SecretKey` directly |
| Assuming all providers have HKDF | `NoSuchAlgorithmException` or deployment failure | Check provider on target runtime |
| Only checking provider name | May not support specific keys/parameters | Test derivation with real keys |
| Sharing a KDF instance across threads | Race/concurrency behavior is unspecified | Use separate instances or synchronize |
| Using `deriveData` with non-extractable keys | May throw `UnsupportedOperationException` | Use `deriveKey`/appropriate provider |
| Concatenating outputs past HKDF limits | Non-compliant with RFC | Design key counts/labels/lengths per protocol |
| Hard-coding IKM in applications | Hard rotation, secret exposure | Use KMS/HSM/secret management |

### APIs/Algorithms Not to Use as Modern Examples

Do not use weak hashes or legacy PBE examples to "illustrate KDF" in new code. Do not manually implement HKDF with HMAC when Java 25 provides a standard API and supported providers; only write custom implementations when backed by explicit provider/protocol requirements, security audits, and full test vectors. Do not use an algorithm name absent from Standard Algorithm Names and assume all JDKs support it.

## 18. Practice Lab: Separating Encryption and Authentication Keys

### Scenario

A data exchange service already has a shared secret `IKM` from a protocol-approved key agreement mechanism. It needs to create:

- An AES-256 key for data encryption.
- An HMAC-SHA-256 key for authenticating a separate channel/format, if the protocol requires two independent primitives.

The same key object must not be used for both purposes.

### Tasks

1. Create simulated `byte[] ikm` and `byte[] salt` for a test environment.
2. Construct a dedicated `info` for encryption, e.g., a label containing protocol name, version, and direction.
3. Use `KDF.getInstance("HKDF-SHA256")` with `HKDFParameterSpec` to derive a 32-byte AES key.
4. Create a different `info` for authentication and derive a separate key of the protocol-required length.
5. Verify that the same IKM/salt with different info produces different outputs.
6. Use AES-GCM to encrypt dummy data; ensure nonces never repeat under the same key.
7. Write tests verifying algorithm, key length, test vectors, and provider.
8. Try switching providers or running on another runtime; record which algorithms are supported.
9. If an HSM environment is available, test using a non-extractable `SecretKey` as IKM and verify provider selection.
10. Write a short design note describing key version, salt, info, rotation, retention, and handling when a compatible provider is unavailable.

### Self-Assessment Questions

- How do IKM, PRK, and OKM differ?
- Why does salt not need to be secret yet still must be preserved accurately?
- How does `info` help with domain separation?
- When should `deriveKey` be used instead of `deriveData`?
- Why is HKDF unsuitable for password hashing?
- Why can provider selection be delayed until key material is provided?
- What happens if `getProviderName` is called before passing in a non-extractable key?
- Why should a `KDF` instance not be shared across multiple threads?
- How is the HKDF output limit calculated?
- If the root IKM changes, how is historical data decrypted?
- How do you prove an implementation complies with RFC 5869 rather than merely producing repeatable output?

## 19. Pre-Production KDF Review Checklist

- [ ] Identify the IKM source and verify adequate entropy/trustworthiness.
- [ ] KDF algorithm and hash/HMAC have been approved by the protocol or security review.
- [ ] Algorithm name is supported by the target provider on the actual runtime.
- [ ] Salt is generated, transmitted, and stored per protocol; salt is not confused with a secret.
- [ ] Info uses canonical encoding and labels separating purpose/version/direction.
- [ ] Output length matches the key algorithm and stays within HKDF limits.
- [ ] Output keys are separated for encryption/authentication/other uses.
- [ ] HKDF is not used to derive directly from weak passwords.
- [ ] Prefer `deriveKey` and `SecretKey`; do not export keys unnecessarily.
- [ ] Provider selection and non-extractable keys have been tested if using an HSM.
- [ ] KDF/Builder instances are not shared across threads without guarantees.
- [ ] RFC test vectors and cross-provider tests pass.
- [ ] Key ID/version, rotation, and historical data handling exist.
- [ ] IKM, PRK, OKM, passwords, or encoded secret keys are never logged.
- [ ] Retention, access controls, heap/core dumps, and in-memory secret handling are defined.
- [ ] Fallback/incident procedures exist if a provider or algorithm is unavailable.

**Completion criteria:** the learner understands that a KDF is a key material derivation step governed by a defined algorithm and parameter set; can use the **Java 25 KDF API** to perform HKDF Extract/Expand, explain IKM/salt/info/output length, choose an appropriate provider, and verify with test vectors. Most importantly, key derivation must adhere to protocol rules, domain separation, key lifecycle, and security review; a standard API does not replace secure cryptographic design.

## 20. Official Documentation and Standards References

- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): final status in Java 25 and API goals.
- [Java SE 25 — KDF API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, delayed provider selection, and thread-safety.
- [Java SE 25 — HKDFParameterSpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): Extract, Expand, Extract-then-Expand.
- [Java SE 25 — HKDFParameterSpec.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): adding IKM/salt, building parameters, and Expand limits.
- [Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): KDF model, HKDF, and providers.
- [Java Security Standard Algorithm Names — Java 25](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): standard names `HKDF-SHA256`, `HKDF-SHA384`, and `HKDF-SHA512`.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF)](https://www.rfc-editor.org/rfc/rfc5869): Extract/Expand algorithms, salt, info, output length, and test vectors.

When upgrading the JDK or changing vendors/providers, review the documentation and algorithm list of the **target runtime**. Never assume all providers have the same implementation, identical hardware key support, or identical cryptographic policies. The KDF API is a standard feature of Java 25, but system correctness still depends on the IKM source, parameters, protocol, and key management.
