# Configuring Preview and Choosing Adoption Based on Provider and Stability Requirements

## 1. Scope and Current Status

PEM (Privacy-Enhanced Mail) is a text format used to exchange cryptographic data such as public keys, private keys, certificates, and certificate revocation lists (CRLs). A PEM block contains BEGIN/END labels along with DER content represented in Base64. Text formatting rules are described in RFC 7468; binary structures may be based on X.509, PKCS #8, and RFC 5958.

Java added a standard API to encode/decode cryptographic objects to/from PEM via **JEP 470** in Java 25. The API comprises `PEMEncoder`, `PEMDecoder`, and supporting data types. The goal is to reduce manual header stripping, Base64 decoding, and converting DER bytes into `KeySpec` or X.509 objects by hand.

At the time of writing (**2026-11-27**), the PEM API remains **preview** in JDK 27 under **JEP 538 — Third Preview**. It is not yet a stable Java API. Java 25 used JEP 470 (first preview), Java 26 used JEP 524 (second preview), and Java 27 uses JEP 538 (third preview). Each release introduced API changes; programs using preview must be compiled and run with the matching JDK release. [JEP 470](https://openjdk.org/jeps/470) · [JEP 524](https://openjdk.org/jeps/524) · [JEP 538](https://openjdk.org/jeps/538)

This lesson belongs to the **PEM Encodings** chapter of the **JAVA_VERSION_JAVA25** module, titled **"Configuring Preview and Choosing Adoption Based on Provider and Stability Requirements"**. The focus is enabling preview properly, understanding the provider's responsibilities, choosing between JDK APIs and stable libraries, and avoiding placing private keys or trust data into inappropriate workflows.

### After This Lesson, You Will Be Able To

1. Identify the preview status of the PEM API for each JDK release.
2. Compile and run the matching preview version correctly.
3. Distinguish the responsibilities of the PEM encoder/decoder from those of a JCA Provider.
4. Select providers for `KeyFactory`, `CertificateFactory`, `SecretKeyFactory`, and `Cipher`.
5. Control algorithms, parameters, and providers when encrypting private keys.
6. Recognize limitations when a provider/HSM holds non-exportable private keys.
7. Choose a preview API or a library with stability suited to deployment requirements.

## 2. Which Part of the Workflow Does the PEM API Solve?

Before the PEM API, applications typically had to manually split PEM labels, strip BEGIN/END lines, Base64-decode, and then convert DER bytes into `X509EncodedKeySpec`, `PKCS8EncodedKeySpec`, `X509Certificate`, or other objects using JCA.

The PEM API standardizes these steps:

| Component | Responsibility |
| --- | --- |
| `PEMDecoder` | Reads PEM text/streams and converts to cryptographic objects or raw PEM representation |
| `PEMEncoder` | Converts cryptographic objects to PEM bytes or String |
| `DEREncodable` (JDK 25/26) | Preview contract for objects having a DER representation |
| `BinaryEncodable` (JDK 27) | New preview contract, expressing more broadly the binary data that can be encoded |
| `PEMRecord` (JDK 25) / `PEM` (JDK 26/27) | Holds PEM label and Base64 content when not decoded into a specialized cryptographic type |
| `EncryptedPrivateKeyInfo` | Represents a private key encrypted per PKCS #8 structure |

PEM is a **transport format**. It does not replace `KeyStore`, HSMs, PKI, certificate path validation, key lifecycle management, or access-control policies.

Reading a certificate from PEM does not mean the certificate is trustworthy. Applications must still check the chain, validity period, key usage, extended key usage, hostname/subject identity, and trust anchors in context.

## 3. API Status by JDK Release

| JDK | JEP | Key API Names/Characteristics | Status |
| --- | --- | --- | --- |
| Java 25 | JEP 470 | `DEREncodable`, `PEMRecord`, `withFactory`, `encryptKey` | 1st Preview |
| Java 26 | JEP 524 | `PEMRecord` renamed to `PEM`; expanded encodable objects | 2nd Preview |
| **Java 27** | **JEP 538** | **`DEREncodable` renamed to `BinaryEncodable`; `withFactory` renamed to `withFactoriesOf`; `encryptKey` renamed to `encrypt`** | **3rd Preview** |

The key point when upgrading is **do not use JDK 25 API names as current examples for JDK 27**. Recompile with the exact release, read the corresponding preview API docs, and run compatibility tests against the deployed provider.

JDK 27 was released on 2026-09-15 and still marks PEM Encodings of Cryptographic Objects as preview. Do not conclude a feature is finalized merely because the API has gone through three preview rounds. [JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) · [JEP 538](https://openjdk.org/jeps/538)

## 4. Enabling Preview at Compile and Run Time

Preview features must be enabled on both the compiler and the runtime. A preview version is tied to a specific JDK release.

### If Targeting Java 25

Use JDK 25 to compile and run:

~~~bash
javac --enable-preview --release 25 -Xlint:preview PemExample.java
java --enable-preview PemExample
~~~

### If Targeting Java 27

Use JDK 27 to compile and run:

~~~bash
javac --enable-preview --release 27 -Xlint:preview PemExample.java
java --enable-preview PemExample
~~~

Do not compile with Java 25 preview and run that bytecode on Java 27 preview. Preview APIs carry no binary compatibility guarantee across releases. You cannot ask the JDK 27 compiler for JDK 25 preview merely by changing `--release`; `--enable-preview` applies to the current compiler release's preview.

### Checking the Build Environment

~~~bash
java -version
javac -version
~~~

In CI, ensure both commands use the exact same JDK vendor/build. If Maven or Gradle forks separate compiler/runtime processes, configure preview for both the compile task and test/runtime tasks; adding only a compiler flag is insufficient.

## 5. API Changes: Names Not to Mix Across Releases

| Component | Java 25 | Java 26 | Java 27 |
| --- | --- | --- | --- |
| Common data type | `DEREncodable` | `DEREncodable` | `BinaryEncodable` |
| Raw PEM | `PEMRecord` | `PEM` | `PEM` |
| Selecting factory provider in decoder | `withFactory(Provider)` | `withFactory(Provider)` | `withFactoriesOf(Provider)` |
| Encrypting private key with provider | `EncryptedPrivateKeyInfo.encryptKey(...)` | `encryptKey(...)` | `EncryptedPrivateKeyInfo.encrypt(...)` |

Java 27 renamed `DEREncodable` to `BinaryEncodable` to express that the API operates on binary representations in general. `PEMRecord` was renamed to `PEM` in Java 26. Java 27 further renamed `withFactory` to `withFactoriesOf` and standardized the encryption method to `EncryptedPrivateKeyInfo.encrypt`.

If code must run on both Java 25 and Java 27, maintain separate source sets or adapters per release. Do not try to write a single source snippet using reflection to paper over all preview differences; that makes testing hard and risks missing semantic changes.

## 6. Basic Examples with the Current Java 27 API

Example encoding a public key:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PEMEncoder;

public class PemPublicKeyExample {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();

        String publicPem = PEMEncoder.of().encodeToString(pair.getPublic());
        System.out.println(publicPem);
    }
}
~~~

Example decoding a public key:

~~~java
import java.security.PEMDecoder;
import java.security.PublicKey;

public class PemDecodeExample {
    public static PublicKey decodePublicKey(String pem) {
        return PEMDecoder.of().decode(pem, PublicKey.class);
    }
}
~~~

These are JDK 27 preview API examples, requiring compile/run with `--enable-preview --release 27`. In Java 25, `PEMEncoder` and `PEMDecoder` also exist, but the generic supertype is `DEREncodable` and parts of the API surface differ.

Never print PEM private keys to logs or the console in real applications. The example prints only a public key; public keys must still have their integrity protected and be bound to the right identity/usage policy.

## 7. What Does the Provider Do in the PEM API?

PEM text only serves to wrap binary data with headers/footers and Base64. A provider participates when the application needs to convert DER data into cryptographic objects or perform encryption/decryption operations.

Commonly involved JCA services:

| JCA Service | Used When | Example |
| --- | --- | --- |
| `KeyFactory` | Creating `PublicKey`/`PrivateKey` from key spec | RSA, EC, Ed25519 |
| `CertificateFactory` | Creating certificates or CRLs | X.509 |
| `SecretKeyFactory` | Deriving PBE key from password | PBE algorithm |
| `Cipher` | Encrypting/decrypting private key content | PBE cipher |
| `SecureRandom` | Generating random parameters during encryption | Salt/nonce depending on algorithm |

Not every provider supplies every service. A provider with `KeyFactory.RSA` may not have `CertificateFactory.X.509`, a `SecretKeyFactory` for the PBE algorithm, or the corresponding `Cipher`.

Therefore, when an application must support multiple PEM types, verify the provider by **actual data type and algorithm**, rather than merely checking that the provider name is registered in the JVM.

## 8. What Does `withFactoriesOf(Provider)` in Java 27 Select?

In Java 27, `PEMDecoder.withFactoriesOf(provider)` creates a new decoder that uses the specified provider when obtaining `KeyFactory` and `CertificateFactory` implementations.

~~~java
import java.security.PEMDecoder;
import java.security.Provider;
import java.security.PublicKey;

public class ProviderBoundDecoder {
    static PublicKey decode(String pem, Provider factoryProvider) {
        return PEMDecoder.of()
                .withFactoriesOf(factoryProvider)
                .decode(pem, PublicKey.class);
    }
}
~~~

The selected provider applies only to constructing cryptographic objects via `KeyFactory` and `CertificateFactory`. It is **not a switch selecting a provider for every cryptographic operation across the entire PEM pipeline**.

For example, passing a provider into `withFactoriesOf` does not mean the PBE `Cipher` used to decrypt an encrypted private key is also pinned to that same provider. `withDecryption(password)` only configures the password; this method does not accept a `Provider` parameter.

### Consequences of Choosing a Provider

- If the provider lacks a `KeyFactory` for the key's algorithm, key decoding fails.
- If the provider lacks a `CertificateFactory` for the certificate type being read, certificate decoding fails.
- If an application reads both keys and certificates, the chosen provider must have the corresponding factories for the entire flow.
- If a provider covers only one object type, consider using default provider selection for the decoder or separating decoding flows per data type with appropriate components.

API reference: [PEMDecoder Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html).

## 9. Checking That a Provider Has Required Services

You can check directly via JCA before executing the PEM flow:

~~~java
import java.security.KeyFactory;
import java.security.Provider;
import java.security.cert.CertificateFactory;
import javax.crypto.Cipher;
import javax.crypto.SecretKeyFactory;

public class ProviderCapabilities {
    static void verify(Provider provider, String keyAlgorithm, String pbeAlgorithm)
            throws Exception {
        KeyFactory.getInstance(keyAlgorithm, provider);
        CertificateFactory.getInstance("X.509", provider);
        SecretKeyFactory.getInstance(pbeAlgorithm, provider);
        Cipher.getInstance(pbeAlgorithm, provider);
    }
}
~~~

This example proactively requires all four services. In real applications, check only the services the flow needs; not every provider needs to support all four.

You can inspect registered providers:

~~~java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    System.out.println(provider.getName() + " - " + provider.getVersionStr());
}
~~~

Checking specific services and algorithms is more important than seeing the provider in the list. A provider may be installed yet lack the algorithm, key size, curve, or cipher mode required by the application.

## 10. Provider Limitations When Decrypting Password-Protected Private Keys

In Java 27:

~~~java
PEMDecoder decoder = PEMDecoder.of().withDecryption(password);
PrivateKey privateKey = decoder.decode(encryptedPem, PrivateKey.class);
~~~

The decoder is configured to decrypt encrypted private keys. It can still decode unencrypted PEMs. However, `withDecryption` does not accept a `Provider`, so you cannot use this method to directly pin a PBE provider for the decrypt operation.

Distinguish two options:

1. `withFactoriesOf(provider)` controls the `KeyFactory` and `CertificateFactory` used to construct objects.
2. `withDecryption(password)` enables password-based decryption using the runtime's provider selection.

If cryptographic policy requires explicitly specifying a provider for both PBE `SecretKeyFactory` and `Cipher`, use the `EncryptedPrivateKeyInfo` API with an explicit provider or a library/provider integration supporting explicit providers for both encryption and decryption.

### Password Lifecycle

`withDecryption(char[])` clones the password and stores a copy in the new decoder. The decoder is immutable and thread-safe, yet that does not mean the password copy is cleared immediately after a single decode.

- Do not construct a password-configured decoder and keep it in a long-lived singleton/global cache.
- Keep passwords only within the necessary scope.
- Clear the caller's password array with `Arrays.fill(password, '\0')` upon completion.
- Remember that doing so only clears the caller's original array; the API has cloned another copy.
- Avoid placing passwords on command lines, in logs, exception messages, or system properties.

## 11. Encrypting Private Keys: Default vs. Explicit Provider?

### Concise Approach: Using Defaults

In Java 27:

~~~java
char[] password = obtainPassword();

try {
    String encryptedPem = PEMEncoder.of()
            .withEncryption(password)
            .encodeToString(privateKey);
    storeSecurely(encryptedPem);
} finally {
    java.util.Arrays.fill(password, '\0');
}
~~~

`withEncryption(password)` uses the default algorithm specified by the `jdk.epkcs8.defaultAlgorithm` security property and the default parameters of the selected provider. This is the concise option when the default algorithm satisfies policy and default provider selection is acceptable.

In Java 25, `PEMEncoder.withEncryption` permitted encoding only `PrivateKey` with a password. Java 27 additionally supports `KeyPair` and `PKCS8EncodedKeySpec` in an encryption-configured encoder.

### When Specifying Algorithm, Parameters, and Provider Is Required

Java 27 allows creating `EncryptedPrivateKeyInfo` first, then encoding that object to PEM:

~~~java
import java.security.PEMEncoder;
import java.security.Provider;
import javax.crypto.EncryptedPrivateKeyInfo;
import java.security.PrivateKey;
import java.security.spec.AlgorithmParameterSpec;

static String encryptPrivateKey(
        PrivateKey privateKey,
        char[] password,
        String pbeAlgorithm,
        AlgorithmParameterSpec parameters,
        Provider encryptionProvider) {

    EncryptedPrivateKeyInfo encrypted =
            EncryptedPrivateKeyInfo.encrypt(
                    privateKey,
                    password,
                    pbeAlgorithm,
                    parameters,
                    encryptionProvider);

    return PEMEncoder.of().encodeToString(encrypted);
}
~~~

The provider in this overload is used for PBE `SecretKeyFactory` and `Cipher`. When `parameters` is `null`, the provider applies its default parameters. When `encryptionProvider` is `null`, the default provider list is used.

Choose the algorithm and parameters based on security policy, receiving system compatibility, and the algorithms supported by the provider. Never copy a PBE algorithm from an example without confirming the provider implements it.

### Java 25 Equivalent

In Java 25, the provider-specifying overload is named `encryptKey`:

~~~java
EncryptedPrivateKeyInfo encrypted =
        EncryptedPrivateKeyInfo.encryptKey(
                privateKey,
                password,
                pbeAlgorithm,
                parameters,
                encryptionProvider);

String encryptedPem = PEMEncoder.of().encodeToString(encrypted);
~~~

When upgrading to Java 27, switch to `EncryptedPrivateKeyInfo.encrypt(...)` and the corresponding `BinaryEncodable` input API. Do not use method names from both releases together in the same source set.

## 12. Providers for HSMs and Non-Exportable Keys

Some providers, especially PKCS#11 providers connected to HSMs, return a `PrivateKey` representing a key inside the hardware device. The key may be marked non-exportable; `PrivateKey.getEncoded()` may return `null`.

`PEMEncoder` requires a binary representation of the object. If a private key is non-exportable, encoding it into PEM is unsupported, and you should never attempt to bypass non-exportable policies.

In an HSM architecture:

- Keep private keys inside the HSM and use the provider to sign/decrypt directly.
- Export only public keys or certificates if policy permits.
- Store key references/aliases/identifiers and metadata so the application locates the right key in the HSM.
- Do not export private keys just for the convenience of PEM configuration.
- Verify the provider's serialization capabilities before designing backup/restore workflows.

PEM is suitable for exchanging exportable key material. It does not replace HSM/KMS key handle management, key usage permissions, and auditing.

## 13. PEM, Unsupported Data, and Parser Limitations

In Java 27, `PEMDecoder` returns `PEM` when the content has no corresponding specialized cryptographic class or when the application explicitly requests `PEM.class`.

~~~java
import java.security.PEM;
import java.security.PEMDecoder;

PEM raw = PEMDecoder.of().decode(input, PEM.class);

System.out.println(raw.type());
System.out.println(raw.content().length);
~~~

`PEM` preserves the type label, Base64 content, and optional leading data. It is useful when you need to store or route a PEM block for which the application does not yet have a specialized Java representation.

Do not treat `PEM` as proof of valid data. Having a `CERTIFICATE REQUEST`, `CMS`, or `PRIVATE KEY` label does not prove the inner content conforms to the ASN.1 schema or is trustworthy. The raw `PEM` API also does not replace specialized parsers/validators for unsupported structures.

Implementations may support extra PEM types beyond the standard list described by the API. When integrating multiple vendors/providers, test the actual labels and object types occurring in system data.

## 14. Choosing Between JDK Preview and a Stable Library

The decision does not rest solely on lines of code. Consider API lifecycle, provider support, algorithms, PEM types, compliance requirements, and JDK upgrade capability.

| Criterion | JDK Preview PEM API | Released Stable PEM Library |
| --- | --- | --- |
| Dependency | Built into the JDK; no extra PEM library needed | Adds a dependency and requires tracking updates |
| API Stability | Preview; subject to change or removal | Depends on the library/version compatibility guarantees |
| Provider | Provider selection at specific steps; scope defined by API | Usually provides APIs to choose providers for key conversion and encryption/decryption |
| PEM Types | Per list supported by the JDK release; others may return raw `PEM` | Varies by library and version; often supports more PEM structures |
| Runtime Compatibility | Tied to a JDK preview version | Can support multiple JDK releases |
| Suited For | Prototypes, experiments, internal modules with controlled JDK | Systems needing stable APIs, supporting multiple runtimes/providers |

### When to Try the JDK PEM API

- The application controls the JDK release and can upgrade in lockstep.
- PEM types fall within the API's supported set.
- Providers supply the required factories and encryption algorithms.
- Interoperability tests exist against OpenSSL, PKI, or partner services.
- The team accepts updating source code when preview changes.

### When to Choose a Stable Library

- Public APIs or products requiring long-term compatibility commitments.
- Applications required to run across multiple JDK releases.
- Systems needing provider-specific encryption/decryption or additional PEM types.
- Compliance policies requiring pinning providers, algorithms, and parameters at every step.
- Inability to accept source changes when switching JDKs.

A common option is Bouncy Castle `bcpkix`, with `PEMParser`, `JcaPEMKeyConverter`, and `JcaPEMWriter`. With the current API, use `JcaPEMWriter`; the old `PEMWriter` class is deprecated. `JcaPEMKeyConverter` lets you specify a `Provider` when converting key objects into JCA keys. Always verify the library version, license, algorithms, and distribution suitable for your organization's requirements. [Bouncy Castle Java Documentation](https://www.bouncycastle.org/documentation/documentation-java/) · [JcaPEMKeyConverter 1.85](https://downloads.bouncycastle.org/java/docs/bcpkix-jdk14-javadoc/org/bouncycastle/openssl/jcajce/JcaPEMKeyConverter.html) · [JcaPEMWriter 1.79](https://downloads.bouncycastle.org/java/docs/bcpkix-jdk13-javadoc/org/bouncycastle/openssl/jcajce/JcaPEMWriter.html)

## 15. Placing the Preview API Behind an Adapter

If you choose to experiment with the JDK PEM API in an application, do not let preview types leak across the business layer. Create a small adapter to isolate the dependency:

~~~java
public interface PemKeyCodec {
    String encodePublicKey(java.security.PublicKey key);
    java.security.PublicKey decodePublicKey(String pem);
}
~~~

An implementation using JDK 27 preview can rely on `PEMEncoder`/`PEMDecoder`; another implementation can use a stable library. Business code depends solely on the application's interface.

Benefits:

- When the JDK renames `BinaryEncodable` or method names, only the adapter needs updating.
- You can swap implementations if preview changes or is withdrawn.
- Contract tests do not depend directly on preview APIs.
- Different providers can be used per deployment environment.

An adapter does not turn a preview API into a stable API. It merely bounds the blast radius of changes and keeps migrations manageable.

## 16. Testing Compatibility and Interoperability

A successful PEM round-trip within the same JVM does not prove the data is compatible with other systems.

A test suite should include:

1. Encode a public key, decode it back with the JDK API.
2. Encode a certificate, decode it back, and verify the fingerprint.
3. Decode PEM generated by OpenSSL or a partner system.
4. Encode PEM with the application and verify with OpenSSL/receiving tool.
5. Test encrypted private keys with both correct and wrong passwords.
6. Test a provider lacking an algorithm or not supporting a key algorithm.
7. Test unsupported PEM blocks and the raw `PEM` fallback.
8. Test files containing multiple PEM blocks based on how the application reads individual blocks.
9. Test certificate chain and trust validation separately.
10. Re-run tests on the target JDK preview release and each production provider.

### Verifying Keys with a Cryptographic Operation

After decoding private/public keys, verify the key pair via a sign and signature-verify operation on test data. This confirms the two objects are cryptographically compatible, rather than just comparing PEM strings or algorithm names.

For certificates, compare fingerprints and perform path validation against the application's trust store. Never treat successful parsing as a valid or trusted certificate.

## 17. Protecting Private Keys and PEM Files

PEM is plain text, so private key files can be read by any process/user with file read access.

- Restrict read permissions on private key files and directories containing keys.
- Never commit private keys to Git or bake them into container images.
- Never log PEM contents, passwords, or encoded key bytes.
- Prefer a secret manager, KMS, or HSM for high-value key material.
- If storing private keys as files is unavoidable, use encrypted PKCS #8 with policy-approved algorithms and parameters.
- Use strong passwords and manage passwords separately from key files.
- Clear caller password char arrays upon completion.
- Maintain procedures for rotation, revocation, backup, and incident response.
- Protect certificate/private key metadata to avoid mixing up dev, staging, and production environments.

Encrypting a private key in PEM protects stored data to a certain extent. It does not replace filesystem permissions, secret management, HSMs, or key-usage controls.

## 18. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Compiler reports preview disabled | Missing `--enable-preview` or wrong JDK | Enable preview at both compile and run time on the same release |
| `NoSuchMethodError` after upgrading JDK | Code uses old preview APIs like `withFactory` or `encryptKey` | Recompile and update per the new release's JEP |
| Provider cannot find `KeyFactory` | Provider lacks service/algorithm for the key type | Check `KeyFactory.getInstance(algorithm, provider)` |
| Certificate decoding fails with selected provider | Provider lacks `CertificateFactory.X.509` | Choose an appropriate provider or default provider selection |
| Encrypted private key decodes to `EncryptedPrivateKeyInfo` | Decoder not configured with `withDecryption` | Configure decoder with password or handle EPKI separately |
| Decryption fails | Wrong password, incompatible PBE algorithm/parameters, provider missing service | Check algorithm, parameters, and provider; never log password |
| `PEMEncoder` cannot encode private key | Key is non-exportable or `getEncoded()` has no data | Use the key directly in HSM/KMS instead of exporting |
| Unknown PEM label returns `PEM` | JDK implementation lacks a corresponding class | Use a parser supporting that type or handle raw `PEM` with checks |
| PEM parses cleanly but TLS validation fails | Parsing is not equivalent to trust/path validation | Check certificate chain, trust anchor, hostname, and validity |
| Password retained long-term in decoder | Password-configured decoder cached long-term | Bound decoder lifetime; do not store globally |

## 19. Hands-on Lab: Choosing Preview vs. a Stable Library

### Context

A Java service receives certificates and private keys from an internal PKI system. Production uses a specialized provider; the team must decide whether to migrate from its current PEM parser to the JDK PEM API.

### Tasks

1. Confirm the active JDK release and preview status of the PEM API.
2. Create an experimental branch with JDK 27 and `--enable-preview`.
3. Decode a public key and an X.509 certificate using `PEMDecoder`.
4. Verify the chosen provider has the required `KeyFactory` and `CertificateFactory`.
5. Test `withFactoriesOf(provider)` and record cases where the provider lacks a service.
6. Encode a private key using default `withEncryption(password)`.
7. Create a variant using `EncryptedPrivateKeyInfo.encrypt(...)` to specify PBE algorithm, parameters, and provider.
8. Compare with a stable library such as Bouncy Castle `PEMParser` and `JcaPEMKeyConverter`.
9. Test round-trip with OpenSSL and the integrated PKI system.
10. Verify certificate trust and signatures using JCA.
11. Evaluate key exportability if the provider connects to an HSM.
12. Make a decision: use preview behind an adapter, use a stable library, or keep the current workflow.

### Self-Assessment Questions

1. Why does the PEM API still require `--enable-preview` in JDK 27?
2. Which releases correspond to JEP 470, JEP 524, and JEP 538?
3. Why should you not use `DEREncodable` as the common type when compiling with JDK 27?
4. What was `PEMRecord` renamed to?
5. Which JCA services does `withFactoriesOf(provider)` select?
6. Does the provider passed to `withFactoriesOf` automatically pin the PBE `Cipher`?
7. Where does `PEMEncoder.withEncryption(password)` obtain its default algorithm?
8. When is `EncryptedPrivateKeyInfo.encrypt(...)` needed?
9. Why must a provider support both `SecretKeyFactory` and `Cipher` for PBE?
10. Why might a private key in an HSM fail to encode to PEM?
11. Does successful certificate parsing prove the certificate is trusted?
12. When should you choose a stable library instead of the PEM preview API?

## 20. Adoption Decision Checklist

- [ ] Identified the JDK release and corresponding preview JEP.
- [ ] Both compiler and runtime enable preview for the same release.
- [ ] Not mixing API names across Java 25, 26, and 27.
- [ ] Identified actual PEM types needing support.
- [ ] Provider has the right `KeyFactory` and `CertificateFactory`.
- [ ] Provider has `SecretKeyFactory` and `Cipher` for the PBE algorithm if encrypting private keys.
- [ ] Understood that `withFactoriesOf` does not pin providers for every encryption/decryption step.
- [ ] Algorithms and parameters are compatible with the PEM-receiving system.
- [ ] Confirmed whether HSM/KMS keys are permitted to be exported.
- [ ] Private keys, passwords, and PEM contents never appear in logs.
- [ ] Tested against OpenSSL or real integrated systems.
- [ ] Certificate path validation and trust policy verified separately.
- [ ] Preview API isolated behind an adapter if trialed.
- [ ] Plan exists to update source when the JEP changes in subsequent releases.
- [ ] If a stable API is required, evaluated a PEM library with suitable versioning/support.
- [ ] Procedures exist for key rotation, backup, revocation, and incident handling.

**Completion Criterion:** the learner can enable the proper preview PEM API for the JDK release, identify which provider handles each step, choose explicit-provider encryption configurations when needed, and decide between preview or a stable library based on compatibility, compliance, and operational lifecycle requirements.

## 21. Official Documentation

- [JEP 470 — PEM Encodings of Cryptographic Objects (Preview)](https://openjdk.org/jeps/470): first preview in Java 25.
- [JEP 524 — PEM Encodings of Cryptographic Objects (Second Preview)](https://openjdk.org/jeps/524): changes in Java 26, including the `PEM` type.
- [JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538): third preview in Java 27.
- [PEMDecoder — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMDecoder.html): `decode`, `withFactoriesOf`, `withDecryption`, and provider scope.
- [PEMEncoder — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html): `encode` and `withEncryption`.
- [EncryptedPrivateKeyInfo — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/EncryptedPrivateKeyInfo.html): `encrypt`, provider, parameters, and PKCS #8 decryption.
- [BinaryEncodable — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html): new common data type in the third preview.
- [JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): confirms the PEM API remains preview in JDK 27.
- [Java Cryptography Architecture Reference Guide — Java SE 25](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): using the PEM API and `EncryptedPrivateKeyInfo` in JDK 25.
- [Bouncy Castle Java Documentation](https://www.bouncycastle.org/documentation/documentation-java/): cryptographic library documentation and PKIX/PEM modules.
- [RFC 7468 — Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468): textual PEM format.

When learning within Java 25 scope, use JEP 470 and Java SE 25 API docs. When evaluating current adoption, consult JEP 538 and Java SE 27 API docs. Until the PEM API becomes a permanent feature, treat every preview API as a changeable dependency and maintain an explicit replacement or upgrade plan.
