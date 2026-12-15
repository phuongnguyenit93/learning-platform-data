# What is JCA?

In the **Java Cryptography Architecture** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson introduces the Java Cryptography Architecture (JCA) and its role in building Java applications that use cryptography securely. JCA provides standard APIs and a provider architecture so applications can invoke services such as key generation, hashing, digital signing, signature verification, encryption, decryption, certificate management, and key storage. As a result, application code can work against a unified interface while algorithm implementations are supplied by appropriate providers.

## 1. What is JCA?

The **Java Cryptography Architecture (JCA)** is the cryptographic architecture of the Java platform. It defines the APIs, engine classes, and provider mechanism so applications can use cryptographic functions through a standard interface. JCA includes foundational services such as key management, random number generation, hashing, digital signatures, and certificate verification; encryption and extended cryptographic APIs are commonly referred to collectively as the Java Cryptography Extension (JCE).

When writing applications, developers typically call classes such as `MessageDigest`, `Signature`, `KeyPairGenerator`, `KeyStore`, or `Cipher`. These classes are high-level interfaces. A provider installed in the runtime supplies the algorithm implementation through a Service Provider Interface (SPI).

For example, an application calls:

```java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
```

JCA locates a provider with a `MessageDigest` service supporting the `SHA-256` algorithm, instantiates the appropriate implementation object, and returns it through the standard `MessageDigest` API type. The application does not need to implement the SHA-256 algorithm itself.

JCA is a platform for integrating cryptographic services, not an algorithm, network protocol, or centralized key management system. Nor does JCA decide on its own which data needs encryption, who is authorized to use a key, or when keys must be rotated. Those decisions belong to the application's security design and key management system.

## 2. Why Does Java Need JCA?

If every application implemented algorithms itself or called a specific cryptographic library directly, source code would easily become vendor-locked, hard to change implementations, and prone to errors when handling algorithms, parameters, or key material.

JCA addresses these core needs:

- **Unified API:** applications call standard classes instead of depending on library-specific APIs.
- **Separation of API from implementation:** providers supply algorithms and key storage mechanisms behind the JCA interface.
- **Provider substitutability:** a different provider can be chosen when different algorithms, hardware, or deployment requirements are needed.
- **Support for multiple service types:** hashing, signatures, encryption, key generation, key agreement, certificates, and KeyStore.
- **Hardware integration:** suitable providers can connect to tokens, smart cards, HSMs, or PKCS#11 devices.
- **Policy-based algorithm management:** the runtime provides mechanisms to configure providers and restrict disabled algorithms.

These benefits are only achieved when the application selects appropriate algorithms, providers, and parameters. Using JCA does not automatically make a cryptographic design secure if the application chooses an outdated algorithm, misuses a nonce, or exposes a private key.

## 3. JCA, JCE, and Key Packages

JCA and JCE are often mentioned together. Historically, JCE was distributed as an extension for encryption and additional cryptographic capabilities. In modern Java versions, these APIs are integrated into Java SE and are typically used as a unified ecosystem.

| API Area | Representative Packages | Functions |
|---|---|---|
| JCA core | `java.security` | Message digest, signature, key pair, key factory, provider, SecureRandom, KeyStore |
| Certificates and PKI | `java.security.cert` | CertificateFactory, CertPath, CertPathValidator, CertPathBuilder, CRL |
| JCE | `javax.crypto` | Cipher, Mac, KeyAgreement, KeyGenerator, SecretKeyFactory |
| Cryptographic parameters and specs | `javax.crypto.spec`, `java.security.spec` | GCMParameterSpec, IvParameterSpec, PBEKeySpec, X509EncodedKeySpec, and other specifications |
| Key interfaces | `java.security.interfaces`, `javax.crypto.interfaces` | Interfaces describing key types such as RSA, EC, or DSA |

JCA is the broad architecture name; JCE is the group of encryption APIs and capabilities integrated into the platform. When reading documentation or source code, you may encounter "JCA/JCE" referring generally to Java's cryptographic mechanism.

## 4. Provider and SPI Architecture

JCA separates the API called by the application from the algorithm implementation. A provider registers the services it supports; each service typically maps an engine type and an algorithm name to an SPI implementation class.

Main components:

- **Engine class:** high-level API class called by the application, such as `Cipher` or `Signature`.
- **Provider:** object describing the service provider, provider name, version, and set of supported services.
- **Service Provider Interface (SPI):** abstract class that a provider implements to supply concrete behavior, such as `CipherSpi` or `SignatureSpi`.
- **Security framework:** mechanism for looking up providers, applying preference order, and creating engine instances.

```mermaid
flowchart TD
    A[Java Application] --> B[JCA / JCE API]
    B --> C[Engine class]
    C --> D[Provider lookup]
    D --> E[Provider A]
    D --> F[Provider B]
    D --> G[HSM / PKCS11 Provider]
    E --> H[SPI implementation]
    F --> I[SPI implementation]
    G --> J[HSM or token]
    H --> K[Cryptographic algorithm / service]
    I --> K
    J --> K
```

For example, `Signature.getInstance("SHA256withRSA")` asks the Signature engine to find a provider with the corresponding signature service. The provider may perform the signing operation in software or delegate the operation to a key-protecting hardware device. The application still works through the standard `Signature` type.

A provider may offer multiple services, but it does not necessarily support every algorithm. An algorithm may also have multiple implementations from different providers. Support depends on the JDK version, provider, runtime configuration, and device.

## 5. Commonly Used Engine Classes

An engine class is the API entry point for a group of cryptographic functions. Common classes include:

| Engine Class | Function | Examples |
|---|---|---|
| `SecureRandom` | Cryptographic random number generation | Nonces, salts, random data for key generation |
| `MessageDigest` | Hash computation | SHA-256, SHA-384 |
| `Signature` | Digital signature creation and verification | SHA256withRSA, SHA256withECDSA |
| `Cipher` | Encryption and decryption | AES/GCM/NoPadding |
| `Mac` | Message authentication code generation and verification | HmacSHA256 |
| `KeyGenerator` | Symmetric key generation | AES |
| `KeyPairGenerator` | Asymmetric key pair generation | RSA, EC |
| `KeyFactory` | Conversion between key specifications and key objects | RSA public/private key |
| `SecretKeyFactory` | Secret key creation from specifications or derived inputs | PBKDF2WithHmacSHA256 |
| `KeyAgreement` | Key agreement | ECDH |
| `KeyStore` | Storage and retrieval of key entries / certificate entries | PKCS12, JKS, PKCS11 |
| `CertificateFactory` | Creation of certificate objects from encoded data | X.509 |
| `CertPathValidator` | Certificate path validation | PKIX |

Algorithm names passed to factory methods must follow the standard names supported by Java and the provider. Do not assume that a provider supports every variant just because it supports the base algorithm.

## 6. Flow for Invoking a JCA Service

Most engine classes follow the same usage pattern:

1. Choose the engine class appropriate for the goal.
2. Call `getInstance()` with the algorithm name or transformation.
3. Let JCA select the provider according to configuration, or specify a provider explicitly when required.
4. Initialize the engine with the appropriate key, parameters, and mode.
5. Supply the input data.
6. Finalize the operation and obtain the result.
7. Handle errors, store required metadata, and clear temporary state.

Example with `MessageDigest`:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

public final class DigestExample {
    public static String sha256(String value) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] result = digest.digest(
                value.getBytes(StandardCharsets.UTF_8));
        StringBuilder hex = new StringBuilder(result.length * 2);
        for (byte item : result) {
            hex.append(String.format("%02x", item & 0xff));
        }
        return hex.toString();
    }
}
```

Hashing is a one-way transformation, not encryption. SHA-256 cannot be used to decrypt the original data. Hashing is suitable for integrity checks or as a building block in protocols; storing user passwords requires a dedicated password hashing/KDF scheme with a salt and appropriate cost parameters, not a direct SHA-256 hash.

## 7. Example: Creating and Verifying a Digital Signature

JCA provides the `Signature` engine to sign data with a private key and verify signatures with the corresponding public key. Digital signatures help detect data modification and confirm that the signer holds the private key; the signer's identity must be verified separately through certificates or another trust mechanism.

```java
import java.nio.charset.StandardCharsets;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

public final class SignatureExample {
    public static byte[] sign(byte[] data, PrivateKey privateKey)
            throws Exception {
        Signature signer = Signature.getInstance("SHA256withRSA");
        signer.initSign(privateKey);
        signer.update(data);
        return signer.sign();
    }

    public static boolean verify(
            byte[] data, byte[] signed, PublicKey publicKey)
            throws Exception {
        Signature verifier = Signature.getInstance("SHA256withRSA");
        verifier.initVerify(publicKey);
        verifier.update(data);
        return verifier.verify(signed);
    }

    public static void main(String[] args) throws Exception {
        byte[] payload = "transaction-123"
                .getBytes(StandardCharsets.UTF_8);
        // privateKey and publicKey are loaded from a trusted source.
        // byte[] signed = sign(payload, privateKey);
        // boolean valid = verify(payload, signed, publicKey);
    }
}
```

This snippet focuses on the API flow; key loading, certificate chain validation, and signing authorization management must be implemented according to the application architecture. Never hard-code a private key into source code. With keys residing in an HSM, the provider can perform signing inside the device without exporting key material.

The name `SHA256withRSA` describes a signature algorithm combining SHA-256 hashing with RSA. The example uses a common algorithm name to illustrate the API; for new designs, choose a scheme according to policy, such as RSA-PSS when appropriate. If using EC, select the corresponding ECDSA algorithm and verify provider support. Do not construct hash-and-algorithm names by guesswork.

## 8. Example: Authenticated Encryption with AES-GCM

`Cipher` is the engine used for encryption and decryption. When designing a new application, choose a transformation that explicitly specifies the algorithm, mode, and padding. The example below uses AES-GCM, an authenticated encryption mode that provides both confidentiality and the ability to detect modified data.

```java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmExample {
    private static final int NONCE_LENGTH = 12;
    private static final int TAG_LENGTH_BITS = 128;

    public static byte[] encrypt(
            byte[] plaintext,
            byte[] aad,
            SecretKey key,
            SecureRandom random) throws Exception {

        byte[] nonce = new byte[NONCE_LENGTH];
        random.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_LENGTH_BITS, nonce), random);
        if (aad != null) {
            cipher.updateAAD(aad);
        }
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        // Store nonce alongside ciphertextAndTag; the nonce is not secret.
        byte[] result = new byte[nonce.length + ciphertextAndTag.length];
        System.arraycopy(nonce, 0, result, 0, nonce.length);
        System.arraycopy(ciphertextAndTag, 0, result,
                nonce.length, ciphertextAndTag.length);
        return result;
    }

    public static byte[] decrypt(
            byte[] stored,
            byte[] aad,
            SecretKey key) throws Exception {

        if (stored.length < NONCE_LENGTH + TAG_LENGTH_BITS / 8) {
            throw new IllegalArgumentException("Invalid encrypted payload");
        }
        byte[] nonce = new byte[NONCE_LENGTH];
        byte[] ciphertextAndTag =
                new byte[stored.length - NONCE_LENGTH];
        System.arraycopy(stored, 0, nonce, 0, nonce.length);
        System.arraycopy(stored, nonce.length, ciphertextAndTag,
                0, ciphertextAndTag.length);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_LENGTH_BITS, nonce));
        if (aad != null) {
            cipher.updateAAD(aad);
        }
        return cipher.doFinal(ciphertextAndTag);
    }
}
```

The example illustrates how to attach the nonce and authentication tag to the ciphertext; key generation and storage are managed separately. A 96-bit GCM nonce must be unique for every encryption under the same key. Generating random nonces makes the collision probability very small at an appropriate scale, but systems with large volumes of ciphertexts must design a mechanism that guarantees uniqueness and enforce usage limits according to standard and provider recommendations. Never reuse a nonce with the same key.

AAD (Additional Authenticated Data) is data that is not encrypted but is authenticated, such as tenant ID, record ID, or schema version. During decryption, the AAD must match the value used during encryption. If the tag is invalid, `doFinal()` throws an authentication error (typically `AEADBadTagException`); the application must reject the data and never use unverified plaintext.

Do not use ECB for general application data. Avoid ambiguous transformations such as `AES` because the default mode/padding may depend on the provider. GCM requires a fresh nonce for every encryption with the same key; if a system cannot guarantee this, a different evaluated design must be chosen.

## 9. Key Generation and Random Numbers

JCA provides `SecureRandom`, `KeyGenerator`, and `KeyPairGenerator` to generate random data and keys. Applications must not write custom key generation algorithms or use `java.util.Random` for cryptographic purposes.

Example creating an AES key:

```java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class KeyGenerationExample {
    public static SecretKey newAesKey() throws Exception {
        SecureRandom random = new SecureRandom();
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, random);
        return generator.generateKey();
    }
}
```

The selected key length must comply with policy, JDK, provider, and deployment environment. Do not assume every provider or device supports the same lengths. For private keys, a key pair can be generated via `KeyPairGenerator`; if non-exportable keys are required, generate them inside an HSM/token through the corresponding provider.

Do not log or print key contents. `SecretKey` and `PrivateKey` objects should be passed to authorized components, avoiding conversion to byte arrays when unnecessary. When using a KMS/HSM, applications often only need a key ID or handle and permission to invoke cryptographic operations.

## 10. Providers: Selection and Preference Order

A provider is a component that registers cryptographic services with JCA. A runtime can have multiple providers simultaneously; provider order affects which provider is selected when the application does not specify one explicitly.

Listing installed providers:

```java
import java.security.Provider;
import java.security.Security;

public final class ProviderInventory {
    public static void printProviders() {
        for (Provider provider : Security.getProviders()) {
            System.out.println(provider.getName()
                    + ": " + provider.getInfo());
        }
    }
}
```

An algorithm can be requested from a specific provider:

```java
Signature signature =
        Signature.getInstance("SHA256withRSA", "SunRsaSign");
```

The provider name in the example depends on the JDK and runtime configuration. Specify a provider only when the application has explicit compatibility or policy requirements; when deploying to another environment, verify that the provider is installed and supports the exact algorithm.

If no provider is specified, JCA searches providers by preference order and available services. While convenient, this can cause two environments to select different implementations. When consistency is needed, inspect the actual provider with `engine.getProvider()`, and record runtime and provider versions in deployment tests.

Do not add providers of unknown origin or arbitrarily alter provider order to "fix" errors without assessing the impact. A provider can handle private keys, sensitive data, and cryptographic operations; its provenance, version, package signature, and update process are part of the security supply chain.

## 11. Providers and the Service Provider Interface

Providers implement SPI classes corresponding to engine classes. Representative SPIs include:

| Engine API | SPI Implementation |
|---|---|
| `MessageDigest` | `MessageDigestSpi` |
| `Signature` | `SignatureSpi` |
| `Cipher` | `CipherSpi` |
| `KeyStore` | `KeyStoreSpi` |
| `SecureRandom` | `SecureRandomSpi` |
| `KeyPairGenerator` | `KeyPairGeneratorSpi` |
| `KeyGenerator` | `KeyGeneratorSpi` |

Providers advertise services via metadata so JCA can look them up. A provider may implement algorithms in pure Java software, native libraries, or forward operations to hardware. A provider listing an algorithm name is not enough to conclude that every variant, key size, mode, or parameter is supported.

Writing a custom provider is specialized work. A bug in an SPI can affect multiple applications sharing the same runtime. Most applications should use maintained and evaluated providers rather than implementing cryptographic algorithms themselves.

## 12. Integrating KeyStore, Trust Store, and Certificates

JCA provides `KeyStore` to access various types of key stores through providers. A KeyStore can contain:

- `PrivateKeyEntry`: a private key and its corresponding certificate chain.
- `TrustedCertificateEntry`: a certificate configured as trusted.
- `SecretKeyEntry`: a symmetric secret key if supported by the store type/provider.

Example loading PKCS12:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;

public final class KeyStoreLoader {
    public static KeyStore load(Path path, char[] password)
            throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(path)) {
            store.load(input, password);
        }
        return store;
    }
}
```

KeyStore is an API for storing and retrieving entries; it does not automatically verify every certificate chain against application policy. When verifying certificates, use an appropriate trust manager or CertPath API, check the hostname for TLS servers, and enforce revocation status according to policy.

In TLS, `KeyManagerFactory` typically uses an identity keystore to select the application's own private key/certificate chain. `TrustManagerFactory` uses a trust store to verify the peer's certificate. These two configurations serve different purposes and should not be confused.

## 13. Integrating HSM, PKCS#11, and KMS

JCA can connect to an HSM or token through a provider, commonly a PKCS#11 provider. In this model, private keys can be generated and retained inside the device; the application receives a key handle object and asks the provider to sign or decrypt. Key material does not need to be exported into the application heap.

Typical flow:

1. Install the provider and configure the connection to the HSM/token according to vendor instructions.
2. Authenticate the application or operator with the device according to policy.
3. Create or retrieve the key object using an alias/label/ID.
4. Use a JCA engine such as `Signature` or `Cipher` with the key handle.
5. The provider forwards the operation to the HSM and returns the result to the application.
6. The HSM logs audit records or enforces hardware policies if configured.

Not every HSM supports every API, algorithm, or alias selection method. Verify the provider, firmware version, login/session mechanism, object permissions, and list of algorithms supported by the device.

Cloud KMS offerings often provide their own APIs via SDK or REST. Some vendors provide a JCA provider for direct integration with engine classes; others require an adapter or SDK calls. JCA does not automatically connect to every KMS. Verify the official provider, authentication model, permission scopes, and key ID mapping.

HSM/KMS protects key material, but it does not automatically prevent a compromised application from abusing cryptographic operations. If a service account has permission to sign arbitrary data, an attacker can invoke signing operations even without extracting the private key. Restrict principals, operations, key usage, context, quotas, and audit logging.

## 14. Choosing Secure Algorithms and Transformations

JCA provides many algorithms, but applications must select algorithms and parameters according to current security requirements. Do not choose an algorithm merely because its name is supported by a provider.

| Need | Common Choice | Notes |
|---|---|---|
| Data hashing | SHA-256 or SHA-384 | Hashing does not encrypt and does not inherently authenticate the data source |
| Password storage | PBKDF2WithHmacSHA256 or an appropriate password hashing scheme | Use a random salt and appropriate cost; consider Argon2/scrypt via an evaluated library if policy requires |
| Data encryption | AES/GCM/NoPadding | Manage unique nonces, tags, and AAD; protect keys separately |
| RSA signatures | SHA256withRSA or appropriate RSA-PSS configuration | Choose padding/signature scheme per policy; avoid RSA PKCS#1 v1.5 for new designs if policy requires PSS |
| EC signatures | SHA256withECDSA or appropriate variant | Choose compatible curve and signature format |
| MAC | HmacSHA256 | Use a secret key; compare tags in a timing-resistant manner |
| Key agreement | ECDH with an approved curve | Requires KDF and peer authentication; shared secrets should not be used directly as application keys |

With `Cipher.getInstance()`, specify the full transformation, such as `AES/GCM/NoPadding`, rather than just `AES`. Avoid ECB for general data because it reveals repeating patterns in plaintext. For CBC, if still required for compatibility, use a random IV and a separate authentication mechanism; prefer authenticated encryption for new designs.

Do not reduce key sizes or re-enable disabled algorithms just for compatibility with a legacy system. If compatibility is required, establish a migration plan, limit the scope, and set an exception expiration date.

## 15. Disabled Algorithms Configuration and Policy

The Java runtime has security properties to control providers and algorithms. Certain properties can restrict weak algorithms in TLS or certificate path validation, for example:

- `jdk.tls.disabledAlgorithms`: TLS algorithms or parameters that are disallowed.
- `jdk.certpath.disabledAlgorithms`: algorithms or certificate conditions not accepted during certificate path construction.
- `crypto.policy`: runtime cryptographic restriction policy in versions that include this property.

Property names and values depend on the JDK version and distribution. Do not modify security properties to relax rules globally without assessing the impact. An exception configured for a legacy system can cause all applications sharing that runtime to accept weak algorithms.

In environments requiring FIPS, use a certified module/provider and operating mode for the exact version, configuration, and deployment scope. Simply installing a provider with "FIPS" in its name or calling JCA APIs does not prove the entire application is running in a valid FIPS mode.

## 16. Common Exceptions and Errors

JCA uses specific exceptions to report unsuitable algorithms, keys, parameters, or providers:

| Exception | Common Cause |
|---|---|
| `NoSuchAlgorithmException` | The current provider does not have the requested algorithm |
| `NoSuchProviderException` | The specified provider is not installed or not recognized |
| `NoSuchPaddingException` | The cipher provider does not support the requested padding |
| `InvalidKeyException` | Wrong key type, wrong key length, or rejected by the provider |
| `InvalidAlgorithmParameterException` | Parameters such as IV, nonce, or key spec are unsuitable |
| `InvalidKeySpecException` | Key specification is invalid or incompatible |
| `SignatureException` | Error during signing or verification |
| `BadPaddingException` / `AEADBadTagException` | Corrupted decryption input or authentication verification failure |
| `UnrecoverableKeyException` | Unable to retrieve key entry, often due to password or provider |
| `ProviderException` | Error from the provider or underlying implementation |

Common design mistakes:

- Specifying an algorithm name not supported by the provider.
- Using an incomplete transformation that leaves mode/padding dependent on the provider.
- Reusing a GCM nonce with the same key.
- Using SHA-256 directly to store user passwords.
- Using `java.util.Random` instead of `SecureRandom` to generate keys or nonces.
- Choosing a provider of unknown provenance or relying on unexpected provider ordering.
- Confusing a certificate/trust store with a private key identity store.
- Assuming that obtaining a `PrivateKey` object means key material has been exported.
- Ignoring authentication tag failures and continuing to process unauthenticated data.
- Logging keys, passwords, nonces paired with secrets, or sensitive plaintext.

Do not catch all exceptions and fall back automatically to a weaker algorithm. If an algorithm or provider is unavailable, the application should halt the sensitive operation, log an error containing no secrets, and require valid configuration.

## 17. Key Lifecycle in JCA Applications

JCA provides tools to generate and use keys, but the key lifecycle must be defined by the application and key management system. A practical design requires:

1. **Creation:** use `KeyGenerator` or `KeyPairGenerator` with a CSPRNG and approved parameters; prefer HSM/KMS when needed.
2. **Identification:** assign key ID, alias, purpose, version, owner, and metadata.
3. **Storage:** use KeyStore, HSM, or KMS; restrict export and operation permissions.
4. **Usage:** call the appropriate engine class, enforce policy, and audit operations.
5. **Backup/recovery:** back up only when justified; protect copies and rehearse restores.
6. **Rotation:** generate a new version, migrate applications, and retain the old version while data still depends on it.
7. **Revocation/disable:** block use of keys or certificates upon incident, based on the state of each asset type.
8. **Destruction:** destroy key material and recoverable copies when no longer needed, retaining non-secret evidence.

For example, a data encryption service can use JCA `Cipher` to encrypt with a DEK. The DEK is wrapped by a KEK in KMS; the application stores only the wrapped DEK and key ID. When rotating the KEK, the application can rewrap the DEK through a defined workflow without necessarily re-encrypting all ciphertexts. When destroying data, handle the wrapped DEK, backups, and all recovery paths—not just deleting a single entry from a KeyStore.

## 18. Principles for Using JCA Safely

- Use full, policy-approved algorithms and transformations.
- Use `SecureRandom` provided by JCA; do not build custom randomness sources.
- Do not reuse nonces/IVs when the algorithm requires uniqueness.
- Use authenticated encryption or an appropriate integrity authentication mechanism for encrypted data.
- Do not use fast hashes directly to store passwords.
- Keep private keys in HSM/KMS when protection requirements warrant it; do not export without reason.
- Verify the actual provider and only use providers from trusted sources.
- Separate identity keystores and trust stores by purpose.
- Do not log key material, passwords, or sensitive plaintext.
- Handle authentication, signature, and decryption errors in a fail-closed manner.
- Log audit trails for sensitive operations using key ID and operation, without logging secrets.
- Test on the exact JDK, provider, operating system, and device to be deployed.

## 19. JCA Application Review Checklist

- [ ] The application uses the engine class appropriate for the cryptographic operation.
- [ ] Algorithms and transformations are explicitly specified rather than relying on ambiguous defaults.
- [ ] Providers are verified for provenance, version, and supported capabilities.
- [ ] SecureRandom is used for nonces, salts, and key generation.
- [ ] Nonces/IVs are managed properly according to algorithm requirements.
- [ ] Encrypted data has an integrity authentication mechanism.
- [ ] Private keys and secret keys are stored in appropriate locations with least-privilege access.
- [ ] KeyStore entries and trust anchors are clearly distinguished.
- [ ] HSM/KMS providers are configured and tested if used.
- [ ] Weak algorithms are blocked by policy with no insecure fallback.
- [ ] Exceptions do not leak secrets and do not cause the application to proceed with unauthenticated data.
- [ ] Rotation, backup, recovery, revocation, and destruction have dedicated procedures.

JCA is the architecture that enables Java applications to access cryptographic services through a unified API and replaceable providers. Understanding engine classes, SPIs, provider selection, and key management helps developers choose the right tools for each operation. To make a system genuinely secure, combine JCA APIs with modern algorithms, proper parameters, private/secret key management, provider controls, and verified key lifecycle procedures.
