# Managing `SecureRandom`, Private Keys, and Sensitive Data in Testing

In a Key Encapsulation Mechanism (KEM), the sender uses the recipient's public key to produce a shared secret along with encapsulation data; the recipient uses the corresponding private key to recover the same shared secret. The security of the workflow depends on the quality of the randomness source, how the private key is protected, and how the shared secret is handled throughout the application lifecycle.

KEM testing needs to verify encapsulation/decapsulation and error handling without putting production keys or real secrets into test fixtures, logs, or source repositories. Java 21 provides `SecureRandom`, the KeyStore API, and a standardized KEM API; the specific KEM algorithm still depends on the installed provider. This article focuses on managing key material and sensitive data in Java 21, while pointing out limitations that cannot be solved merely by zeroing a byte array.

## 1. Distinguishing Data Types in KEM

When working with KEM, not all key-related data carries the same level of confidentiality:

| Data | Role | Handling |
|---|---|---|
| Public key | Used to encapsulate a shared secret for the recipient | May be distributed publicly; still requires source authentication and binding to identity/algorithm |
| Private key | Used to decapsulate encapsulation data | Must be protected as a cryptographic secret; restrict access and export |
| Encapsulation | Data sent by the sender to the recipient to decapsulate | Usually not a secret; must protect integrity and bind to the right session/protocol |
| Shared secret | Common secret generated on both sides | Never log or write to files; use for KDF/downstream cryptographic protocols |
| `SecureRandom` seed and state | Material contributing to random number generation | Never fix in production; never log or share as test data |
| Keystore protection password | Allows opening the keystore or accessing private keys | Obtain from a secret manager, avoid hard-coding, and clear in-memory copies where possible |

KEM only establishes a shared secret and encapsulation data. It does not by itself define the full peer authentication protocol, public key distribution, application key derivation, or data encryption. Applications must use a designed and vetted protocol combining KEM with a KDF and appropriate encryption/authentication mechanisms.

## 2. Using `SecureRandom` for Key Generation and Encapsulation

`java.security.SecureRandom` is the random number generation API suited for cryptographic purposes. When generating key pairs or performing cryptographic operations requiring randomness, use `SecureRandom` instead of `java.util.Random`, `ThreadLocalRandom`, timestamps, or custom generators.

Example creating a randomness source:

```java
import java.security.SecureRandom;

SecureRandom secureRandom = new SecureRandom();
```

The default constructor asks the provider to supply a randomness source seeded via the environment's mechanism. Normally, the application does not need to manually seed from timestamps or request data.

When a specific algorithm/provider is needed, `getInstance` can be used:

```java
SecureRandom secureRandom = SecureRandom.getInstance("DRBG");
```

`DRBG` is a SecureRandom algorithm name supported in modern JDKs/providers, though actual selection must follow the deployment environment's provider, configuration, and security policy. Avoid hard-coding provider assumptions if the application must run across multiple JDKs or HSMs.

### Do Not Fix the Seed in Production

Do not do the following:

```java
SecureRandom random = new SecureRandom();
random.setSeed(123456789L); // Never use a fixed value as an entropy source
```

Never use fixed or low-entropy values to seed production keys. `setSeed` supplements seed material according to the implementation; it is not an API to reset a `SecureRandom` to a deterministic state. However, supplying low-entropy seeds can weaken the randomness source, particularly if the implementation has not yet self-seeded. Never derive seeds from `System.currentTimeMillis()`, request IDs, homemade UUIDs, or predictable data. If reproducible testing is needed, use known-answer test vectors rather than controlling the seed of a production randomness source.

`SecureRandom.getInstanceStrong()` selects an algorithm from the `securerandom.strongAlgorithms` configuration. That choice may have different performance or blocking characteristics than `new SecureRandom()`. Do not call `getInstanceStrong()` mechanically on every request; choose it only after evaluating security requirements and the provider's operational behavior.

### Passing `SecureRandom` to `KeyPairGenerator`

When a key generation API accepts `SecureRandom`, pass the randomness source explicitly:

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.AlgorithmParameterSpec;

static KeyPair generateKeyPair(
        String keyAlgorithm,
        AlgorithmParameterSpec parameters,
        SecureRandom random) throws GeneralSecurityException {

    KeyPairGenerator generator = KeyPairGenerator.getInstance(keyAlgorithm);
    generator.initialize(parameters, random);
    return generator.generateKeyPair();
}
```

`keyAlgorithm` and `parameters` must match the KEM algorithm and provider in use. There is no single key size or `AlgorithmParameterSpec` valid for all KEMs. Take the configuration from the algorithm standard and provider documentation rather than picking parameters simply because an example for another algorithm worked.

`SecureRandom` is designed to be thread-safe for concurrent use across multiple threads. You can manage a shared application-wide instance if suited to the provider and workload. There is no need to instantiate a new `SecureRandom` per request solely to avoid sharing; if optimization is needed, measure on the actual provider.

## 3. KEM Algorithms Depend on the Provider

Java 21 standardizes the `javax.crypto.KEM` API so applications can invoke encapsulation and decapsulation through a unified interface. The API does not imply every KEM algorithm is supplied by every JDK or provider.

The example below illustrates the API flow; `kemAlgorithm` must be an algorithm name supported by the deployed provider:

```java
import javax.crypto.KEM;
import javax.crypto.SecretKey;
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;

static void encapsulateAndDecapsulate(
        String kemAlgorithm,
        PublicKey recipientPublicKey,
        PrivateKey recipientPrivateKey,
        SecureRandom random) throws GeneralSecurityException {

    KEM kem = KEM.getInstance(kemAlgorithm);

    KEM.Encapsulated encapsulated =
            kem.newEncapsulator(recipientPublicKey, random).encapsulate();

    byte[] encapsulation = encapsulated.encapsulation();
    SecretKey senderSecret = encapsulated.key();

    SecretKey receiverSecret = kem.newDecapsulator(recipientPrivateKey)
            .decapsulate(encapsulation);

    // Use senderSecret and receiverSecret in verification or protocol steps.
}
```

This snippet only illustrates the API. Real applications must check algorithm/provider support, parameters, encapsulation format, KDF, and shared secret usage per protocol. If no provider supports the requested algorithm, `KEM.getInstance` can throw `NoSuchAlgorithmException`; never silently fall back to a weaker or incompatible algorithm.

Do not infer that a specific post-quantum algorithm is already available in JDK 21 simply because the KEM API was standardized. Algorithms and providers must be verified on the actual runtime; algorithms added in newer JDKs or providers do not automatically exist in Java 21.

## 4. Protecting Private Keys in Applications

The private key is the most sensitive data in the decapsulation workflow. If an attacker obtains the private key, they can decrypt/recover the shared secret for corresponding encapsulations within the limits of the algorithm and protocol.

Fundamental principles:

1. **Restrict access:** only the component that must decapsulate should be permitted to use the private key.
2. **Never hard-code:** never place private keys or passwords in source code, committed configuration files, or public test resources.
3. **Protect at rest:** use a protected KeyStore, HSM, or key management service suited to deployment requirements.
4. **Minimize export:** if the provider/HSM supports non-exportable private keys, keep operations inside the security boundary.
5. **Separate environments:** development, test, staging, and production must use separate keys; never share production private keys with CI.
6. **Maintain a lifecycle:** define generation, distribution, rotation, revocation, backup, and compromise handling.

`PrivateKey` is an API object, which does not mean a private key is always stored as a byte array readable by the application. A provider may hold key material in an opaque object or hardware device. Do not call `getEncoded()` solely to log, debug, or inspect; this method may return encoded key material if the provider permits export.

`PrivateKey` also inherits the `Destroyable` contract. You can ask the implementation to destroy the key via `destroy()` when its lifecycle ends, though a provider may not support destruction or may only do so on a best-effort basis. Do not treat this call as a guarantee that every copy in memory is wiped; keys must still be protected in storage and access-restricted.

### Storing Keys in a KeyStore

When storing an exportable private key is necessary, use a KeyStore with separately managed access permissions and passwords. PKCS#12 is a common keystore format supported by Java:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.PrivateKey;

static PrivateKey loadPrivateKey(
        Path keyStorePath,
        char[] storePassword,
        char[] keyPassword,
        String alias) throws Exception {

    KeyStore keyStore = KeyStore.getInstance("PKCS12");
    try (InputStream input = Files.newInputStream(keyStorePath)) {
        keyStore.load(input, storePassword);
    }

    return (PrivateKey) keyStore.getKey(alias, keyPassword);
}
```

This example assumes the file and passwords are supplied securely; in production, the keystore file needs restricted filesystem permissions, and passwords should come from a secret manager or equivalent protection mechanism. With an HSM or PKCS#11, private keys may be non-exportable and operations execute through the corresponding provider.

Passwords should be passed as `char[]` where supported by the API, avoiding creating additional immutable `String` objects containing secrets. Once finished, clear application-managed `char[]` copies using `Arrays.fill`. This is best-effort only, as providers, libraries, or the runtime may have created other copies.

## 5. Managing the Shared Secret After Decapsulation

The shared secret from KEM must be treated as sensitive key material. Never print it to the console, logs, assertion messages, exception messages, test reports, or tracing attributes.

In a complete protocol, the shared secret is typically passed through a standardized/vetted KDF to derive purpose-specific keys. Do not reuse a raw shared secret directly across unrelated purposes, and do not invent a KDF by concatenating strings or hashing arbitrarily. The choice of KDF, context binding, salt, and session metadata must follow the protocol specification.

Principles:

- Keep the shared secret scoped strictly to where it is needed.
- Never write raw secrets to temporary files, databases, or fixtures.
- Never use a shared secret as a password or loggable token.
- Never reuse secrets across unrelated test cases or sessions.
- Use appropriate APIs/providers to derive or consume key material.
- Zero accessible byte copies when no longer needed, without treating that as a guarantee that all copies in memory are erased.

Some `SecretKey` instances may be opaque and return `null` from `getEncoded()`. This can be intentional by the provider to prevent applications from exporting raw key bytes. Do not force opaque keys into byte arrays by swapping providers or exporting keys externally just for testing convenience.

## 6. Generating Temporary Key Pairs for Testing

Functional tests should use test-only key pairs, generated at runtime or taken from published test vectors. Never use production private keys as test fixtures.

A test can generate a temporary key pair during setup:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.AlgorithmParameterSpec;

final class KemTestSupport {
    private final SecureRandom random = new SecureRandom();

    KeyPair newTestKeyPair(
            String keyAlgorithm,
            AlgorithmParameterSpec parameters) throws Exception {

        KeyPairGenerator generator = KeyPairGenerator.getInstance(keyAlgorithm);
        generator.initialize(parameters, random);
        return generator.generateKeyPair();
    }
}
```

`keyAlgorithm` and `parameters` here represent the test configuration of the chosen provider. If the algorithm/provider requires different parameters, use that provider's exact configuration. Never copy a parameter set from another algorithm.

Generating temporary key pairs keeps each test independent and reduces the risk of test key fixtures being misused in real environments. If key generation cost is high, you can generate one key pair per test class or suite according to your isolation strategy, while avoiding sharing mutable state or secrets across concurrent tests unnecessarily.

## 7. Testing Encapsulation and Decapsulation Round-Trips

A basic functional test confirms that the sender and recipient produce the same shared secret from the same key pair and encapsulation data.

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.security.MessageDigest;
import java.security.KeyPair;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

static void assertKemRoundTrip(
        String kemAlgorithm,
        KeyPair recipientKeyPair,
        SecureRandom random) throws Exception {

    KEM kem = KEM.getInstance(kemAlgorithm);
    KEM.Encapsulated encapsulated = kem
            .newEncapsulator(recipientKeyPair.getPublic(), random)
            .encapsulate();

    SecretKey senderSecret = encapsulated.key();
    SecretKey receiverSecret = kem
            .newDecapsulator(recipientKeyPair.getPrivate())
            .decapsulate(encapsulated.encapsulation());

    byte[] senderBytes = senderSecret.getEncoded();
    byte[] receiverBytes = receiverSecret.getEncoded();

    try {
        assertNotNull(senderBytes, "Test provider must expose test key bytes");
        assertNotNull(receiverBytes, "Test provider must expose test key bytes");
        assertTrue(MessageDigest.isEqual(senderBytes, receiverBytes));
    } finally {
        if (senderBytes != null) {
            Arrays.fill(senderBytes, (byte) 0);
        }
        if (receiverBytes != null) {
            Arrays.fill(receiverBytes, (byte) 0);
        }
    }
}
```

This is a test helper intended for test providers with exportable `SecretKey` objects. `getEncoded()` can return `null` for opaque/non-exportable keys; in such cases, test by consuming the key in a suitable downstream cryptographic operation instead of forcing key export.

`Arrays.fill` clears the two byte copies extracted by the test, without guaranteeing erasure of provider internal copies, `SecretKey` objects, heap dumps, or copies made by the runtime/JIT. Never log these arrays even when assertions fail.

## 8. Test Vectors and Reproducibility

Do not fix the seed of `SecureRandom` in ordinary tests merely to make key pairs or encapsulations identical across runs. Functional tests should verify required properties such as successful round-trips, wrong-key handling, parameter errors, and provider behavior; they should not depend on specific random bytes unless required by specification.

When deterministic results are needed to verify algorithms, use known-answer test vectors published by standards bodies or algorithm suppliers. Test vectors must specify the algorithm, version, parameters, provider, or implementation under test. Never build a homemade PRNG or use `Random` as a test randomness source that might accidentally be reused in production.

If an application needs injection for testing, pass `SecureRandom` via a constructor or factory instead of instantiating it deep inside a class:

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.AlgorithmParameterSpec;
import java.util.Objects;

final class KeyMaterialFactory {
    private final SecureRandom random;

    KeyMaterialFactory(SecureRandom random) {
        this.random = Objects.requireNonNull(random);
    }

    KeyPair generate(
            String algorithm,
            AlgorithmParameterSpec parameters) throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance(algorithm);
        generator.initialize(parameters, random);
        return generator.generateKeyPair();
    }
}
```

In production, inject a properly configured provider `SecureRandom`. In tests, use test vectors or a clearly documented test provider if deterministic behavior is needed. Never allow a deterministic random configuration to slip into production artifacts or profiles.

## 9. Testing Error Conditions and Invalid Keys

Beyond successful round-trips, test failure conditions:

- Public key with the wrong algorithm or unsupported by the provider.
- Private key that does not correspond to the encapsulated public key.
- Truncated or modified encapsulation.
- Provider that does not support required parameters or key formats.
- KeyStore missing an alias, wrong password, or a key entry that is not a private key.
- Non-exportable `SecretKey` when a test attempts to call `getEncoded()`.

Do not assume every KEM must report errors identically on invalid encapsulations. Some designs may use implicit rejection and return an incorrect secret instead of throwing a distinguishable exception. Tests should follow the algorithm/provider specification and verify the outcome of the upper protocol layer, such as ensuring the authentication/encryption step detects that the two sides do not share the same secret.

When testing a wrong private key, do not solely assert that `decapsulate()` must throw an exception. Identify the specified behavior for the algorithm in use; if the algorithm does not guarantee an exception, verify that the invalid secret cannot complete the subsequent protocol authentication step.

## 10. Protecting Secrets in Test Code and CI

Test code often runs in environments with verbose logs, error reports, artifacts, and dumps when processes fail. Therefore, test data must also be managed carefully.

Do not:

- Commit production private keys, shared secrets, or passwords into repositories.
- Put key bytes into test names, assertion messages, console output, or snapshots.
- Share keys across production, staging, and CI.
- Attach heap dumps or test artifacts containing key material to public tickets.
- Pass private keys or shared secrets in system properties/command lines, as they can be exposed via process listings or system logs.
- Write raw `getEncoded()` to files for cross-run comparison.

Do:

1. Generate temporary keys for tests or use test-only fixtures.
2. Use a secret manager/CI secret store for credentials required by integration tests.
3. Restrict read permissions on test secrets and rotate them if exposure is suspected.
4. Log key aliases, key IDs, algorithms, providers, statuses, and request IDs instead of key contents.
5. Clear byte arrays/char arrays created by the test once finished.
6. Control access permissions and retention times of logs, crash dumps, and CI artifacts.

## 11. Erasing Sensitive Data from Memory: Practical Limits

Java has a garbage collector, and the runtime may create data copies during execution. Consequently, it is impossible to guarantee complete erasure of private keys or shared secrets from memory merely by calling `Arrays.fill` on an array.

If an application holds a byte array it manages directly, it can overwrite it when no longer needed:

```java
byte[] secretCopy = secretKey.getEncoded();
if (secretCopy != null) {
    try {
        useSecretCopy(secretCopy);
    } finally {
        Arrays.fill(secretCopy, (byte) 0);
    }
}
```

This measure reduces the lifetime of an accessible copy, not a guarantee of absolute zeroization. `getEncoded()` may return `null`, create another copy, or the provider may keep key material in its own memory region. JIT, the garbage collector, heap dumps, and native libraries also affect actual erasure.

For key material with strict protection requirements, prefer a provider/HSM supporting non-exportable keys and performing cryptographic operations inside the security boundary. Avoid exporting private keys or shared secrets onto the application heap unnecessarily.

## 12. Checking Providers and Runtime Configuration

KEM test results depend on the provider. A test passing on a developer machine with a third-party provider does not prove the production runtime has the same provider or algorithm installed.

In integration testing, record non-sensitive metadata:

- Requested KEM algorithm name.
- Actual selected provider name.
- JDK/runtime version.
- Key types and parameters per public APIs.
- Outcomes of initialization, encapsulation, decapsulation, and protocol authentication.

Do not log private keys, shared secrets, seeds, or encapsulation byte arrays if the protocol treats that metadata as sensitive. Public encapsulations are typically sent over the network, yet still require integrity protection and binding to the right session/peer to prevent swapping or protocol-level replay.

Do not automatically fall back to another provider or algorithm when the expected provider is missing. Changing algorithms can break protocol compatibility and security policies. Fail fast when a required algorithm/provider is unavailable, and fix the deployment configuration in a controlled manner.

## 13. Recommended Testing Workflow

A KEM test suite can be organized into these steps:

1. Select a provider and algorithm supported on the test runtime.
2. Create a `SecureRandom` per provider configuration, without a fixed seed.
3. Generate temporary key pairs dedicated to the test.
4. Encapsulate with the public key and keep the encapsulation and sender secret scoped to the test.
5. Decapsulate with the private key and obtain the receiver secret.
6. Confirm both sides hold the same secret via constant-time comparison if keys are exportable, or via a downstream cryptographic operation if keys are opaque.
7. Test wrong keys, invalid encapsulation data, unsupported providers, and KeyStore errors.
8. Never write secrets to logs; clear byte/char copies owned by the test.
9. Confirm CI uses test keys and secrets completely isolated from production.

## 14. Summary

`SecureRandom` provides randomness for key generation and cryptographic operations; use a properly configured provider, do not set fixed seeds, and do not substitute ordinary PRNGs. Private keys must be protected in a KeyStore, HSM, or suitable key management boundary; never hard-code, log, or export them unnecessarily. The shared secret after decapsulation is sensitive key material and must be passed to a vetted KDF/protocol.

In testing, prefer temporary key pairs, published test vectors, and clearly identified test providers. Verify round-trips, key/encapsulation errors, and provider support without letting secrets appear in reports. `Arrays.fill` helps wipe application-managed byte copies, but does not guarantee wiping every copy in memory; for stringent requirements, use non-exportable keys and an appropriate HSM/provider.

## References

- [Java SE 21 API — SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html) — cryptographic randomness source, providers, thread safety, and `getInstanceStrong()`.
- [Java SE 21 API — KeyPairGenerator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyPairGenerator.html) — generating key pairs and supplying `SecureRandom`.
- [Java SE 21 API — KEM](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html) — encapsulator/decapsulator API standardized in Java 21.
- [Java SE 21 API — PrivateKey](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/PrivateKey.html) and [Key](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/Key.html) — private key representation, format, and encoded key material.
- [Java SE 21 API — KeyStore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyStore.html) — controlled storage and retrieval of key entries.
- [JEP 452: Key Encapsulation Mechanism API](https://openjdk.org/jeps/452) — KEM API finalized in Java 21 and the provider model.
- [Java SE 21 Security Developer’s Guide](https://docs.oracle.com/en/java/javase/21/security/java-security-overview1.html) — provider architecture and Java security mechanisms.
