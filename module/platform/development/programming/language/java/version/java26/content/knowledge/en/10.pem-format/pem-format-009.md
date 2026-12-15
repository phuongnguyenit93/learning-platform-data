# Provider Limitations and Supported Algorithms

PEM is a text format that packages binary data such as certificates, public keys, and private keys. A syntactically valid PEM is not necessarily convertible by Java into a key object or usable in cryptographic operations. That also depends on the underlying DER data type, the algorithm and key format, the services provided by providers, key parameters, security policies, and runtime configuration.

Java Cryptography Architecture (JCA) separates the cryptographic API from the implementation. Applications request a service such as `KeyFactory`, `Signature`, `Cipher`, or `CertificateFactory`; a provider supplies the specific implementation. Therefore, when handling PEM, verify in sequence: which providers are installed, which provider offers the needed service, whether the algorithm is implemented for that service, and whether the actual operation with the key/parameters succeeds in the deployment environment.

This lesson uses Java 26 as its practical baseline. JCA and engine classes are stable Java SE APIs; specifically, `PEMDecoder` and `PEMEncoder` in JDK 26 remain preview. JDK 27 continues the preview with changed APIs, while JEP 542 finalizes the PEM design for the JDK 28 branch. Do not treat JDK 26 preview APIs as a long-term compatibility contract.

## 1. Distinguishing Provider, Service, and Algorithm

Three concepts are often confused:

- **Provider** is a component supplying one or more security implementations. A provider has a name, version, and list of services.
- **Service** is the type of cryptographic work a provider performs, such as `MessageDigest`, `Signature`, `Cipher`, `KeyFactory`, `KeyPairGenerator`, `KeyStore`, `CertificateFactory`, or `SSLContext`.
- **Algorithm** is a specific algorithm registered for a service, such as `SHA-256` for `MessageDigest`, `RSA` for `KeyFactory`, `AES/GCM/NoPadding` for `Cipher`, or `TLSv1.3` for `SSLContext`.

An algorithm only has meaning when paired with a service. For example:

| Service | Example algorithm | Purpose |
|---|---|---|
| MessageDigest | SHA-256 | Compute hash values |
| Signature | SHA256withRSA, Ed25519, RSASSA-PSS | Sign and verify signatures |
| Cipher | AES/GCM/NoPadding | Encrypt and decrypt data |
| KeyFactory | RSA, EC, Ed25519 | Convert keys between KeySpec and Key objects |
| KeyPairGenerator | RSA, EC, Ed25519 | Generate key pairs |
| CertificateFactory | X.509 | Read certificates and CRLs |
| CertPathValidator | PKIX | Validate certificate chains |
| KeyStore | PKCS12 | Read and store keys and certificates |
| SSLContext | TLS, TLSv1.3 | Create TLS connection configurations |

You cannot infer that a provider supports every service just because its name appears in the provider list. Nor can you infer that an algorithm works merely because another service supports the same algorithm name. For instance, `KeyFactory` supporting `RSA` does not automatically prove that `Cipher` or `Signature` from that provider also supports every RSA variant.

## 2. Default Providers Vary by Runtime

Oracle JDK 26 distributes cryptographic implementations across multiple providers. Common names include `SUN`, `SunRsaSign`, `SunJCE`, and `SunJSSE`. Separate modules may provide `SunEC`, `SunPKCS11`, and `SunMSCAPI`; some platforms include OS-specific providers.

| Common provider | Functional group |
|---|---|
| SUN | `MessageDigest`, `CertificateFactory`, `CertPath`, `KeyStore`, and foundational services |
| SunRsaSign | RSA, RSASSA-PSS, RSA signatures and key management |
| SunJCE | `Cipher`, `Mac`, `KeyAgreement`, `SecretKeyFactory`, and JCE services |
| SunJSSE | `SSLContext`, `KeyManagerFactory`, `TrustManagerFactory`, and TLS |
| SunEC | Elliptic curve algorithms and related key/signature services |
| SunPKCS11 | JCA/JCE bridge to PKCS#11 libraries, smart cards, or HSMs |
| SunMSCAPI | Integration with the Windows cryptographic store when the module is present |

This is a guide for reading documentation, not a hardcoded list that applications are allowed to assume. A provider may be absent in a trimmed runtime image, optional modules may be excluded from the image, the operating system may supply different implementations, and other JDK vendors may use different provider names.

`SunPKCS11` also needs to be understood accurately: the provider itself does not contain all algorithms. It forwards requests to a configured native PKCS#11 library and token. Therefore, seeing `SunPKCS11` in the list does not prove an HSM is connected, logged in, or has the appropriate mechanism for the needed key.

## 3. Listing Providers and Services Directly in the JVM

Do not rely on an algorithm table copied from a development machine. Query the actual runtime running the application.

Create `ProviderInventory.java`:

~~~java
import java.security.Provider;
import java.security.Security;
import java.util.Comparator;

public class ProviderInventory {
    public static void main(String[] args) {
        for (Provider provider : Security.getProviders()) {
            System.out.printf(
                "%s | version=%s | %s%n",
                provider.getName(),
                provider.getVersionStr(),
                provider.getInfo()
            );

            provider.getServices().stream()
                .sorted(
                    Comparator.comparing(Provider.Service::getType)
                        .thenComparing(Provider.Service::getAlgorithm)
                )
                .forEach(service -> System.out.printf(
                    "  %-24s %s%n",
                    service.getType(),
                    service.getAlgorithm()
                ));
        }
    }
}
~~~

Compile and run with the target JDK:

~~~sh
javac ProviderInventory.java
java ProviderInventory
~~~

`Security.getProviders()` returns registered providers in priority order. `Provider.getServices()` returns the set of services published by the provider. Each `Provider.Service` reports the service type, algorithm, and implementation class.

To view registered algorithm names for a service, you can use:

~~~java
import java.security.Security;

System.out.println(Security.getAlgorithms("Signature"));
System.out.println(Security.getAlgorithms("MessageDigest"));
System.out.println(Security.getAlgorithms("Cipher"));
~~~

`Security.getAlgorithms(serviceName)` returns the set of algorithm/type names offered for that service by installed providers. This set is useful for discovery, though it does not yet prove a specific operation will initialize successfully with the key, parameters, and security policy in use.

## 4. Checking Which Provider Supplies a Specific Service

`Provider.getService(type, algorithm)` lets you query a specific implementation:

~~~java
import java.security.Provider;
import java.security.Security;

public class FindService {
    public static void main(String[] args) {
        String type = "Cipher";
        String algorithm = "AES/GCM/NoPadding";

        for (Provider provider : Security.getProviders()) {
            Provider.Service service =
                provider.getService(type, algorithm);

            if (service != null) {
                System.out.printf(
                    "%s provides %s: %s%n",
                    provider.getName(),
                    type,
                    service.getAlgorithm()
                );
            }
        }
    }
}
~~~

Algorithm names are case-insensitive in the JCA API. However, use standard names from the Java Security Standard Algorithm Names rather than relying on a provider-specific alias. Not every provider registers the same aliases.

You can check using the filter of `Security.getProviders`:

~~~java
Provider[] providers =
    Security.getProviders("Signature.SHA256withRSA");
~~~

This filter returns providers that have a matching service and algorithm, in priority order. If the result is `null`, no registered provider satisfies that criterion in the current runtime.

## 5. Confirming with getInstance and the Actual Selected Provider

The most meaningful check is requesting the exact engine class the application will use. Without passing a provider, JCA searches for implementations in registered priority order.

~~~java
import java.security.MessageDigest;
import java.security.Signature;
import javax.crypto.Cipher;

public class EngineCheck {
    public static void main(String[] args) throws Exception {
        MessageDigest digest =
            MessageDigest.getInstance("SHA-256");

        Signature signature =
            Signature.getInstance("SHA256withRSA");

        Cipher cipher =
            Cipher.getInstance("AES/GCM/NoPadding");

        System.out.println(
            "MessageDigest provider: " +
            digest.getProvider().getName()
        );
        System.out.println(
            "Signature provider: " +
            signature.getProvider().getName()
        );
        System.out.println(
            "Cipher provider: " +
            cipher.getProvider().getName()
        );
    }
}
~~~

A successful `getInstance` confirms the runtime found an implementation for the requested service/algorithm. The selected provider may differ between engines. For example, `KeyFactory` may come from one provider, `Signature` from another, and `Cipher` from a third.

For `Cipher`, write the full transformation in the form `algorithm/mode/padding`, such as `AES/GCM/NoPadding`. Do not rely on provider-default modes or paddings because defaults can vary. Avoid ECB when encrypting multiple blocks of data; with GCM, ensure nonces are never reused under the same key and verify the authentication tag on decryption.

When `getInstance` fails with `NoSuchAlgorithmException`, the runtime could not find a matching implementation for that service/algorithm. When calling `getInstance` with a provider name that is not registered, `NoSuchProviderException` may occur. When the provider exists but lacks the needed service, the operation also fails.

Creating the engine object is not always sufficient for successful use. Some engines must be initialized with keys, IVs, `AlgorithmParameterSpec`, certificate chains, token logins, or hardware devices. Verify with a controlled real operation in a test environment.

## 6. Algorithm Support Does Not Equal Permission to Use

There are three independent layers of verification:

1. Does a provider register the service/algorithm?
2. Can the implementation handle the key, key size, parameters, and format in use?
3. Does the runtime's security policy allow using that algorithm in the specific context?

An algorithm may appear in `Security.getAlgorithms` yet still be blocked during certificate verification or TLS negotiation. Conversely, `Cipher` may instantiate an engine object yet fail `init` because a key length or parameter is unsupported by the provider.

Oracle JDK uses security properties in the `java.security` file to restrict algorithms in different contexts:

| Security property | Primary scope |
|---|---|
| `jdk.crypto.disabledAlgorithms` | Blocks services/algorithms at the JCA/JCE layer by service and algorithm name |
| `jdk.tls.disabledAlgorithms` | Restricts protocols, cipher suites, key sizes, signature schemes, and components in TLS/DTLS |
| `jdk.certpath.disabledAlgorithms` | Restricts algorithms and key sizes during certification path building/validation |
| `jdk.jar.disabledAlgorithms` | Restricts algorithms used in JAR signature verification |
| `jdk.security.legacyAlgorithms` | Marks legacy algorithms per rules of related security tools/features |

You can read the current values of several properties:

~~~java
import java.security.Security;

System.out.println(
    Security.getProperty("jdk.crypto.disabledAlgorithms")
);
System.out.println(
    Security.getProperty("jdk.tls.disabledAlgorithms")
);
System.out.println(
    Security.getProperty("jdk.certpath.disabledAlgorithms")
);
System.out.println(
    Security.getProperty("jdk.jar.disabledAlgorithms")
);
~~~

These properties are implementation configuration. Names, default values, and enforcement behavior may differ across JDK vendors; do not assume every runtime handles them identically to Oracle JDK. For applications requiring organizational policy compliance, inspect the documentation of the exact JDK and provider deployed.

Do not remove an algorithm from `disabledAlgorithms` merely to make an old PEM or legacy TLS connection work. If a certificate or key uses an algorithm that is no longer acceptable, replace the certificate/key or update the peer to current security standards.

## 7. Checking Key Size and Parameter Limits

`Cipher.getMaxAllowedKeyLength(algorithm)` reports the allowed key length limit under the current jurisdiction policy:

~~~java
import javax.crypto.Cipher;

int maxAesBits =
    Cipher.getMaxAllowedKeyLength("AES");

System.out.println("Maximum AES key length: " + maxAesBits);
~~~

In modern Oracle JDK, the default configuration allows unlimited strength algorithms without the old restricted policy limits. However, an organization or deployment environment may configure a different jurisdiction policy due to legal requirements. The result of `getMaxAllowedKeyLength` only speaks to the `Cipher` policy limit; it does not confirm that a provider, token, or specific algorithm supports every key size.

Beyond key size, check:

- Key type: RSA, EC, Ed25519, X25519, or another type.
- Key format: PKCS#8 for private keys, X.509 SubjectPublicKeyInfo for public keys, X.509 for certificates.
- Algorithm and parameters: e.g., RSASSA-PSS requires a suitable `PSSParameterSpec`; AES-GCM requires a `GCMParameterSpec` with appropriate nonce and tag length.
- Elliptic curves or named groups supported by the provider.
- Whether the provider can operate with hardware-backed keys.
- Whether the key is exportable; keys in an HSM are often non-exportable.

Do not confuse a provider supporting RSA with it accepting every RSA key size or every key encoding. Similarly, supporting EC does not mean every named curve is permitted in TLS or implemented by the provider.

## 8. Provider Limitations When Decoding PEM in JDK 26

In JDK 26, `PEMDecoder` is a preview API under JEP 524 (Second Preview). `PEMDecoder.of()` can decode supported PEM types into objects such as `X509Certificate`, `X509CRL`, `PublicKey`, `PrivateKey`, or `EncryptedPrivateKeyInfo`. For keys, the constructed object class also depends on the algorithm and available `KeyFactory`.

The PEM header identifies the type of encapsulated structure; it does not by itself determine the provider or guarantee the algorithm is usable. For instance, `PRIVATE KEY` usually carries a PKCS#8 private key; `PUBLIC KEY` carries an X.509 SubjectPublicKeyInfo public key; `CERTIFICATE` contains an X.509 certificate; `ENCRYPTED PRIVATE KEY` contains an `EncryptedPrivateKeyInfo` structure. The decoder can recognize the structure, but constructing `PrivateKey`/`PublicKey` still requires a `KeyFactory` matching the inner algorithm. Reading a certificate also does not mean the signatures on the certificate chain are accepted by policy.

Example decoding a PKCS#8 private key:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PrivateKey;

public class DecodePrivateKey {
    public static void main(String[] args) throws Exception {
        String pem = Files.readString(
            Path.of("private-key.pem")
        );

        PrivateKey key =
            PEMDecoder.of().decode(pem, PrivateKey.class);

        System.out.println("Algorithm: " + key.getAlgorithm());
        System.out.println("Format: " + key.getFormat());
    }
}
~~~

Compile and run with JDK 26:

~~~sh
javac --enable-preview --release 26 DecodePrivateKey.java
java --enable-preview DecodePrivateKey
~~~

`PEMDecoder` is preview, so preview must be enabled in both the compiler and the JVM. It is a Java SE preview API in `java.base`, requiring no separate provider module.

### 8.1. Selecting a Provider for KeyFactory and CertificateFactory

JDK 26 provides `withFactory(Provider)` to configure `PEMDecoder` to use the specified provider when obtaining `KeyFactory` and `CertificateFactory`:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PrivateKey;
import java.security.Provider;
import java.security.Security;

public class DecodeWithProvider {
    public static void main(String[] args) throws Exception {
        Provider provider =
            Security.getProvider("MyCryptoProvider");

        if (provider == null) {
            throw new IllegalStateException(
                "Required provider is not installed"
            );
        }

        String pem = Files.readString(
            Path.of("private-key.pem")
        );

        PEMDecoder decoder =
            PEMDecoder.of().withFactory(provider);

        PrivateKey key =
            decoder.decode(pem, PrivateKey.class);

        System.out.println(key.getAlgorithm());
    }
}
~~~

Replace `MyCryptoProvider` with the actual provider name configured in the environment. This example is only meaningful when that provider has a `KeyFactory` for the private key's algorithm. If certificates also need to be decoded with the same decoder, the provider must also supply a matching X.509 `CertificateFactory`.

Key point to remember: `withFactory` in JDK 26 only configures the `KeyFactory` and `CertificateFactory` that `PEMDecoder` uses to instantiate key/certificate objects. Do not infer that all subsequent `Signature`, `Cipher`, `Mac`, `KeyAgreement`, or `SSLContext` operations automatically use that same provider. Obtain the engine object for each operation and verify the chosen provider separately.

### 8.2. Encrypted PEM Keys

For PEMs of type `ENCRYPTED PRIVATE KEY`, an unconfigured decoder returns `EncryptedPrivateKeyInfo`. When configured with a password via `withDecryption(char[])`, the decoder can decrypt the key contents using supported mechanisms:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PEMDecoder;
import java.security.PrivateKey;

char[] password = readPasswordFromSecretStore();

String pem = Files.readString(
    Path.of("encrypted-private-key.pem")
);

PEMDecoder decoder =
    PEMDecoder.of().withDecryption(password);

PrivateKey key =
    decoder.decode(pem, PrivateKey.class);
~~~

This is an example of the JDK 26 preview API. Do not write passwords into source code, command lines, logs, or committed configuration files. Clear the password array's contents after use when possible; this reduces how long the secret remains in the heap, though it does not guarantee the JVM has cleared all internal copies.

Distinguish two kinds of errors: PEM/DER decoding errors and errors caused by a provider not supporting the key's algorithm or parameters. If the password is wrong, the key encryption algorithm is unsupported, or the provider lacks a service, decoding may fail. Do not automatically try multiple providers or weaker algorithms in sequence to work around errors; determine the exact format and encryption policy of the PEM source.

## 9. The PEM API Changes Across JDKs: Do Not Use Old Previews by Mistake

The PEM API is a new part of the JDK, and both its status and API names have changed across releases:

| JDK | JEP | Status | Points to note |
|---|---|---|---|
| JDK 25 | JEP 470 | First preview | Initial PEM API design |
| JDK 26 | JEP 524 | Second preview | Uses `DEREncodable`, `withFactory(Provider)` |
| JDK 27 | JEP 538 | Third preview | Renames `DEREncodable` to `BinaryEncodable`; `withFactory` renamed to `withFactoriesOf` |
| JDK 28 development | JEP 542 | Final API completed in development branch | JDK 28 is not yet GA as of 27-11-2026 |

These changes have direct consequences when upgrading. Source code using JDK 26's `withFactory` cannot be assumed to compile unchanged with the JDK 27 API. Class files compiled with JDK 26 preview are also not binary-compatible for carrying over to JDK 27.

With JDK 27, the PEM API still requires preview flags and uses the new API names per JEP 538. With a released JDK 28, use the final API per JEP 542 and do not enable preview for PEM. Before upgrading, recompile with the exact target JDK and check that version's Javadoc.

## 10. Providers for HSMs, PKCS#11, and Compliant Environments

When a private key resides in an HSM or smart card, applications normally should not export the private key to a PEM file. `SunPKCS11` connects JCA to a native PKCS#11 library; the token may only permit signing or decrypting using a key handle, disallowing raw private key bytes extraction.

The deployment process must verify:

1. The `jdk.crypto.cryptoki` module is present in the runtime image.
2. The native PKCS#11 library and configuration file match the device.
3. The provider is configured and registered successfully.
4. The token has been recognized and logged in via an approved mechanism.
5. The provider offers the required service and algorithm.
6. The key object on the token has usage permissions for the corresponding operation.
7. The application calls `getInstance` and `init` with the real key in the integration environment.

Do not confuse a PEM import with an HSM key reference. PEM typically holds exportable key material in PKCS#8 or X.509 public key form; an HSM may only expose a non-exportable key object. In that case, the application holds the `PrivateKey` reference returned by the provider and uses `Signature` or `Cipher` through the provider, rather than attempting to encode the private key into PEM.

For FIPS or similar certification requirements, you must use the exact certified provider, version, configuration, and environment. Passing a provider name to `getInstance` alone does not make the runtime a compliant environment. You must inspect certification documentation, operating mode, provider ordering, and permitted services.

## 11. Why You Should Not Hardcode Providers in General Applications

The following pattern is usually unsuitable for cross-platform Java applications:

~~~java
Cipher cipher =
    Cipher.getInstance("AES/GCM/NoPadding", "SunJCE");
~~~

It ties the code to a specific provider name. That provider might not exist on another JDK, or the runtime might have a higher-priority hardware/OS provider. Oracle recommends that general applications call `getInstance(algorithm)` so JCA selects a provider according to priority order.

General pattern:

~~~java
Cipher cipher =
    Cipher.getInstance("AES/GCM/NoPadding");

System.out.println(
    cipher.getProvider().getName()
);
~~~

Only require a specific provider when there is a clear deployment reason, such as mandatory HSM usage, a certified provider, or needing an implementation with capabilities the default provider lacks. When doing so, treat the provider as an environment dependency, check its presence at startup, and run integration tests on the exact deployment system.

Do not arbitrarily change JVM-wide provider order using `Security.insertProviderAt` or `Security.removeProvider`. Doing so can affect many other engines, TLS, certificate verification, and dependent libraries within the same process.

## 12. Distinguishing Cryptographic Support from TLS Negotiation Capability

A provider may support `Cipher` `AES/GCM/NoPadding`, yet that does not prove a TLS connection will negotiate a cipher suite using AES-GCM. TLS also depends on protocol versions, cipher suites, key exchange groups, signature schemes, certificates, peers, and security properties.

Example checking the TLS implementation:

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

SSLContext context = SSLContext.getInstance("TLS");

System.out.println(
    "SSLContext provider: " +
    context.getProvider().getName()
);

SSLParameters supported =
    context.getSupportedSSLParameters();

for (String protocol : supported.getProtocols()) {
    System.out.println("Supported protocol: " + protocol);
}

for (String suite : supported.getCipherSuites()) {
    System.out.println("Supported cipher suite: " + suite);
}
~~~

The supported list represents only the options the implementation can support. Default `SSLParameters` and `disabledAlgorithms` policies determine the set that is enabled or permitted for negotiation. The server and client must also have an intersection of protocols, cipher suites, key exchange, and signature schemes.

When diagnosing TLS failures, inspect separately:
- `SSLContext` provider and protocol.
- Supported and enabled cipher suites.
- `jdk.tls.disabledAlgorithms`.
- Certificate chain and `jdk.certpath.disabledAlgorithms`.
- Key type, key size, signature algorithm, and named groups.
- Compatibility of peers and intermediary appliances.

Do not fix TLS failures by re-enabling SSLv3, TLS 1.0, RC4, or weak cipher suites. Upgrade certificates, keys, or peer configurations to use acceptable protocols and algorithms.

## 13. Common Errors When Checking Providers and Algorithms

| Symptom | Common cause | How to check |
|---|---|---|
| `NoSuchAlgorithmException` | No provider registers that service/algorithm | List `Security.getProviders` and `Provider.getServices` |
| `NoSuchProviderException` | Specified provider name is not registered or absent | Check `Security.getProvider` and provider configuration |
| `getInstance` succeeds but `init` fails | Key size, format, parameter, or token mismatch | Check key type, spec, key size, and provider info |
| PEM reads but cannot create `PrivateKey` | `KeyFactory` does not support algorithm or key encoding is incompatible | Check PEM type, `KeyFactory` algorithm, and PKCS#8 |
| Certificate reads but TLS handshake fails | CertPath/TLS policy, key usage, signature scheme, or cipher suite rejected | Check `disabledAlgorithms` and TLS logs |
| Provider has `Cipher` but no `KeyFactory` | Provider implements only a subset of services | Verify each service needed by the flow individually |
| HSM visible but signing fails | Token not logged in, key lacks sign permission, or mechanism unsupported | Inspect PKCS#11 token and `ProviderException` |
| AES key length rejected | Policy limit or provider does not support that key size | Check `getMaxAllowedKeyLength` and provider documentation |
| JDK 26 PEM code fails to compile on JDK 27 | Preview API renamed types or methods | Read exact JDK Javadoc, update `withFactory`/`withFactoriesOf` |
| Assuming listed algorithm is safe | Provider may still register legacy algorithms | Check policy and current security standards, not just the service list |

## 14. Pre-Deployment Verification Checklist

- [ ] Record the exact vendor, version, and build of the JDK running the application.
- [ ] List installed providers and priority order on the deployment environment.
- [ ] Confirm optional modules like `SunEC`, `SunPKCS11`, or `SunMSCAPI` are present in the runtime when needed.
- [ ] Use standard names for services and algorithms.
- [ ] Check `Provider.Service` for each required service; do not cross-infer between engines.
- [ ] Call `getInstance` and record the actual selected provider.
- [ ] Test `init` with actual keys, key sizes, and parameters in the test environment.
- [ ] Check `disabledAlgorithms` and key size policies of the exact runtime.
- [ ] For PEM, verify the exact PEM label and binary key format.
- [ ] For HSM, verify the token, mechanisms, key permissions, and exportability.
- [ ] For TLS, inspect protocol, cipher suite, signature scheme, named group, and CertPath policy separately.
- [ ] Pin a provider only when driven by an HSM, certification, or explicit deployment contract requirement.
- [ ] Verify the preview status of the PEM API per JDK; do not reuse preview class files from another release.
- [ ] Do not relax policies just to keep using weak or restricted algorithms.

## References

- [Java SE 26 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/26/security/): overview of JCA, providers, algorithms, and platform security.
- [Java SE 26 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html): built-in providers, services, algorithms, key sizes, and platform configuration.
- [Java SE 26 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html): how JCA locates and selects providers, provider registration, and using engine classes.
- [Java SE 26 — Security API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Security.html): `getProviders`, `getAlgorithms`, `getProperty`, and provider management.
- [Java SE 26 — Provider API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Provider.html): `Provider.Service`, `getServices`, and `getService`.
- [Java SE 26 — PEMDecoder API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMDecoder.html): PEM decoding, `withFactory`, and `withDecryption` in the second preview.
- [JEP 524 — PEM Encodings of Cryptographic Objects (Second Preview)](https://openjdk.org/jeps/524): status of the PEM API in JDK 26.
- [JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538): API changes in JDK 27.
- [JEP 542 — PEM Encodings of Cryptographic Objects](https://openjdk.org/jeps/542): PEM API finalized for the JDK 28 branch.
- [Java SE 26 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): TLS providers, protocols, cipher suites, and algorithm constraints.
- [Disabling and Restricting Cryptographic Algorithms in the JDK](https://ops.java/security/articles/disabling-crypto-algorithms/): meaning of security properties used to restrict algorithms.
