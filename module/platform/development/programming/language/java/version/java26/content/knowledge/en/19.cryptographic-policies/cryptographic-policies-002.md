# Scope of JCA, JCE Services and Provider Impact

Java Cryptography Architecture (JCA) is Java's cryptographic security architecture. It provides standard APIs for applications to request services such as hashing, digital signing, encryption, key generation, key agreement, certificate management, and secure random number generation. These APIs do not contain all algorithms themselves; they call implementations provided by one or more Security Providers.

Java Cryptography Extension (JCE) is now part of JCA and uses the same provider architecture. JCE focuses on encryption and key management services, such as Cipher, Mac, KeyAgreement, and KeyGenerator. JCE has long been integrated into the JDK; modern Java applications do not need to download a separate JCE package to use cryptography.

The provider determines the concrete implementation an application receives: which algorithms are available, how transformations are handled, supported key types, performance, ability to use an HSM or native crypto, and compatibility with the deployment environment. Therefore, it is essential to understand the scope of JCA/JCE, provider selection rules, and active cryptographic policies before configuring the runtime.

This lesson focuses on APIs and configurations still in use in JDK 26. JCA/JCE and the provider architecture are official APIs, not preview features. No `--enable-preview` flag is needed.

## 1. What is JCA and What Problem Does It Solve?

JCA is a framework and standard API suite enabling applications to use security services without implementing cryptographic algorithms themselves. The application selects a service type and algorithm name, and the framework locates a suitable provider to create an implementation.

Key goals:

- **Implementation independence:** application code does not need to depend directly on a vendor's internal implementation classes.
- **Implementation substitutability:** you can switch to another provider when an environment requires an HSM, hardware acceleration, a certified implementation, or a different set of algorithms.
- **Algorithm extensibility:** providers can add implementations for existing services or for an extended service following the JCA architecture.
- **Standardized interfaces:** applications call a unified engine API; providers implement the corresponding SPI.

For example, an application needing SHA-256 can write:

~~~java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
~~~

The application only requests the MessageDigest service with the SHA-256 algorithm. JCA locates a matching provider in the current environment and returns a MessageDigest wired to that provider's implementation.

This calling pattern keeps applications less tied to a specific runtime. The same API can select a software implementation, an implementation using native OS features, or a provider connected to a cryptographic device, depending on configuration and actual capabilities.

## 2. JCA, JCE, and JSSE Have Different Scopes

The names JCA, JCE, and JSSE are related, but they are not three names for the same component.

| Component | Scope | Example APIs |
|---|---|---|
| JCA | Overall architecture for provider-based cryptographic and security services | MessageDigest, Signature, KeyPairGenerator, KeyStore, CertificateFactory |
| JCE | Cryptographic extension within JCA focusing on encryption, MAC, key agreement, and secret key operations | Cipher, Mac, KeyAgreement, KeyGenerator, SecretKeyFactory |
| JSSE | Framework and implementation for TLS/DTLS, peer authentication, encryption, and connection protection | SSLContext, SSLEngine, TrustManagerFactory, KeyManagerFactory |

JCE uses the same provider architecture as JCA and is already part of the Java platform. Modern Java applications do not need to install a separate JCE package to call APIs in `javax.crypto`.

JSSE has its own APIs and responsibilities for establishing TLS connections. However, JSSE uses cryptographic services from JCA/JCE, such as signatures, ciphers, key agreement, and certificate path validation. When investigating a TLS connection, you may need to examine JSSE configuration, providers, and disabled/restricted algorithms simultaneously.

One distinction to keep in mind: the fact that a provider supports Cipher or Signature does not mean that provider manages full TLS policies, certificates, hostname verification, or application protocols by itself. Higher-layer classes and policies must still be configured properly.

## 3. Common JCA/JCE Service Types

JCA defines engine classes. Each engine class provides a high-level API for a service type; providers implement the corresponding SPI.

| Service | Engine Class | Responsibility |
|---|---|---|
| Hash/message digest | MessageDigest | Produce a fixed-size digest from input data |
| Digital signature | Signature | Sign with a private key and verify with a public key |
| Encryption/decryption | Cipher | Execute a cipher transformation |
| Message authentication code | Mac | Generate and verify message authentication codes |
| Secret key generation | KeyGenerator | Generate keys for symmetric algorithms |
| Key pair generation | KeyPairGenerator | Generate a public/private key pair |
| Key agreement | KeyAgreement | Establish shared key material between parties |
| Key conversion | KeyFactory, SecretKeyFactory | Create or convert key representations |
| Algorithm parameters | AlgorithmParameters, AlgorithmParameterGenerator | Generate, store, and read algorithm parameters |
| Secure random numbers | SecureRandom | Provide random data suitable for security use |
| Key storage | KeyStore | Manage keys and certificates |
| Certificates | CertificateFactory | Create certificates and CRLs from encoded data |
| Key derivation | KDF | Derive keys from secrets and parameters |
| Key encapsulation | KEM | Perform key encapsulation mechanisms |

This list does not mean every provider implements all services. Each provider publishes only the services and algorithms its implementation supports. A JDK may supply the same algorithm via multiple providers, or only one provider may have an implementation suitable for a specific service.

When you need to check standard algorithm names, use Java Security Standard Algorithm Names. Do not rely on a single provider's proprietary aliases if the application must run across multiple JDKs or vendors.

## 4. What is a Provider?

A Security Provider is a package or set of packages supplying concrete implementations for a subset of Java Security APIs. In Java, the `java.security.Provider` class represents a provider and describes the services it supports.

A provider typically advertises:

- Provider name and version.
- Service types, such as Cipher, Signature, MessageDigest, KeyStore, or SecureRandom.
- Supported algorithm names and aliases.
- The SPI class implementing each service.
- Properties describing implementation capabilities or constraints.

A provider may be implemented in pure Java, call native libraries, use hardware, or connect to a key management device. A single provider does not necessarily supply all cryptographic functionality of the JDK.

Examples in Oracle JDK:

| Provider | Common Role |
|---|---|
| SUN | Foundational services such as digests, SecureRandom, and certificates |
| SunRsaSign | RSA signature implementations |
| SunEC | Elliptic curve cryptographic services |
| SunJCE | Many Cipher, Mac, key generation, and JCE services |
| SunJSSE | Provider for the JSSE/TLS implementation |
| SunPKCS11 | Bridge to cryptographic devices or libraries supporting PKCS#11 |
| SunMSCAPI | Integration with Windows native cryptographic APIs |

The exact list and capabilities depend on the JDK distribution, installed modules, operating system, and configuration. Do not write code assuming every runtime has a provider named SunJCE, SunEC, or SunMSCAPI.

## 5. How Engine Classes and SPIs Connect

Applications work with engine classes. Providers implement the SPI (Service Provider Interface) to supply the actual processing.

Example:

~~~text
Application code
      |
      v
Cipher.getInstance("AES/GCM/NoPadding")
      |
      v
JCA provider selection
      |
      v
Provider.Service
      |
      v
CipherSpi implementation
      |
      v
Software / native library / HSM
~~~

Some engine/SPI pairs:

| Engine Class | SPI Class |
|---|---|
| Cipher | CipherSpi |
| MessageDigest | MessageDigestSpi |
| Signature | SignatureSpi |
| KeyAgreement | KeyAgreementSpi |
| KeyPairGenerator | KeyPairGeneratorSpi |
| SecureRandom | SecureRandomSpi |

Applications do not call `CipherSpi` or `MessageDigestSpi` directly in normal usage flows. JCA creates the engine object and delegates API calls to the SPI object supplied by the provider.

When calling `getInstance()`, the framework selects an implementation and creates an engine object bound to the chosen provider. Subsequent calls to `init()`, `update()`, or `doFinal()` on that engine are routed to that same implementation. If the chosen provider does not accept the key or parameters, the application receives an error from that implementation; JCA does not retry the operation with the next provider by default.

Therefore, finding a provider that offers an algorithm does not guarantee every key, mode, padding, parameter spec, or device type is compatible.

## 6. How JCA Selects a Provider

When no provider is specified, `getInstance()` methods search for a matching provider according to the configured priority order. The framework evaluates the requested service type and algorithm, then picks the first matching implementation.

~~~java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
System.out.println(digest.getProvider().getName());
~~~

The resulting provider may differ across JDKs or machine configurations. This is part of the provider architecture design.

Three common ways to call it:

~~~java
// 1. Let JCA select a provider based on runtime configuration.
MessageDigest automatic =
        MessageDigest.getInstance("SHA-256");

// 2. Specify a registered provider name.
MessageDigest byName =
        MessageDigest.getInstance("SHA-256", providerName);

// 3. Specify a Provider object directly.
MessageDigest byObject =
        MessageDigest.getInstance("SHA-256", provider);
~~~

Differences:

| Call Form | Selection Mechanism | Consequence |
|---|---|---|
| `getInstance(algorithm)` | JCA automatically finds a matching provider | Flexible and generally suitable for standard applications |
| `getInstance(algorithm, providerName)` | Uses only the provider with the specified name | The provider must be registered; otherwise an error occurs |
| `getInstance(algorithm, providerObject)` | Uses the passed-in provider object | The provider object does not have to be in the registered list |

If you specify a provider that does not support the service or algorithm, the API can throw `NoSuchAlgorithmException`. If you specify a provider name that does not exist in the registered list, the API can throw `NoSuchProviderException`.

### Provider Selection Recommendations

General applications should request standard algorithms without hard-coding a provider name. This allows the runtime to select a suitable implementation, including providers with hardware acceleration or native integration.

Specify a provider only when there is a clearly identified requirement, such as:

- Keys must reside in an HSM or smart card.
- The organization mandates a specifically evaluated/certified provider and configuration.
- The application must use an implementation with specific compatibility behavior.
- Testing needs to pin an implementation to compare or reproduce a bug.

Do not pick a provider simply because you saw its name in an example on the Internet. Provider name, version, modules, native libraries, and operational configuration can all affect the outcome.

## 7. Provider Order and Runtime Configuration

Providers can be registered statically or dynamically.

**Static registration** is usually configured in the file:

~~~text
<java-home>/conf/security/java.security
~~~

Lines have the form:

~~~properties
security.provider.1=ProviderA
security.provider.2=ProviderB
security.provider.3=ProviderC
~~~

The sequence number indicates priority. Actual values must follow the provider's documentation; third-party providers may require specific class names, modules, or dedicated configuration.

**Dynamic registration** can be done via the Security API:

~~~java
Provider provider = loadApprovedProvider();
int position = Security.addProvider(provider);

if (position == -1) {
    System.out.println("Provider is already registered");
} else {
    System.out.println("Provider added at position " + position);
}
~~~

`Security.insertProviderAt()` can insert a provider at a specific priority position. `Security.removeProvider()` removes a provider from the list. These operations affect the JVM-wide provider list, so they should not be modified arbitrarily while the application is processing requests.

The provider list is established at JVM startup, though the Security API allows modifying the list at runtime. Complete provider configuration early before initializing important engine objects. Do not treat modifying the provider list as a mechanism that automatically switches already-created objects to a new implementation.

### Preferred Provider per Algorithm

In Oracle JDK, the `jdk.security.provider.preferred` security property can specify a preferred provider for a particular algorithm. Therefore, the order returned by `Security.getProviders()` does not necessarily describe the final selection for every algorithm.

This property is not set by default in standard configurations and is used for performance tuning. When diagnosing provider selection, inspect the actual configuration and the provider of the created engine object rather than just looking at position numbers in the list.

Do not copy a preferred provider configuration from one machine to another without checking modules, providers, hardware, and deployment targets.

## 8. Inspecting Available Providers and Services

`Security.getProviders()` returns the list of registered providers. `Provider.getServices()` lists the services advertised by a provider; `getService(type, algorithm)` looks up a specific service.

~~~java
import java.security.Provider;
import java.security.Security;

public class ProviderInventory {

    public static void main(String[] args) {
        for (Provider provider : Security.getProviders()) {
            System.out.printf(
                    "%s version=%s%n",
                    provider.getName(),
                    provider.getVersionStr());

            Provider.Service service =
                    provider.getService("Cipher", "AES");

            if (service != null) {
                System.out.printf(
                        "  %s.%s -> %s%n",
                        service.getType(),
                        service.getAlgorithm(),
                        service.getClassName());
            }
        }
    }
}
~~~

Example inspecting an actual engine object:

~~~java
import javax.crypto.Cipher;

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");

System.out.println("Algorithm: " + cipher.getAlgorithm());
System.out.println("Provider: " + cipher.getProvider().getName());
~~~

This verifies which provider was actually chosen for the transformation. It is more informative than merely checking whether a provider appears in the list.

You can use `Security.getProviders(filter)` to find providers matching service criteria. Service availability checks do not replace testing engine initialization with the actual transformation, key, and parameters the application uses.

## 9. How Providers Affect Algorithms and Transformations

For Cipher, a transformation typically has the form:

~~~text
algorithm/mode/padding
~~~

Example:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
~~~

Specify the full algorithm, mode, and padding. If you pass only the algorithm name, the provider may select its own default mode or padding. Defaults can differ across providers and may not match the application's security requirements.

A provider may support AES without supporting every mode, padding, or parameter combination. Thus, the following situations can differ:

- `Cipher.getInstance()` finds an AES service but does not support the full transformation.
- The provider supports the transformation but does not support the type of key passed in.
- The provider supports the key but not specific parameters or key lengths.
- The provider uses native/HSM keys and does not allow exporting key material onto the Java heap.

When using AES-GCM, in addition to choosing the transformation, you must manage the nonce/IV properly and ensure a nonce is never reused with the same key. Selecting a provider does not solve this requirement automatically.

Do not rely on a provider accepting a transformation to conclude that the application's cryptographic design is secure. Evaluate algorithms, modes, key lifecycle, nonces, authentication tags, and protocols at the application level.

## 10. How Providers Affect Keys and Compatibility

`Key` objects in JCA can be opaque: the application only sees the interface and necessary metadata, while how key material is stored depends on the provider.

For example:

- Software keys may be stored in memory and may support export via `getEncoded()`.
- Keys in an HSM may disallow exporting private key material.
- A key generated by a hardware provider may be usable only through that provider or corresponding device.
- `KeyFactory` instances from two providers may produce different internal objects even when given the same `KeySpec`.

This is especially important when migrating between providers, HSMs, or deployment environments.

Do not assume every `Key` has a non-null `getEncoded()`. Do not log private keys or secret keys. Do not move key material out of an HSM solely to let another provider use it if the security requirement is to keep keys in hardware.

If you need to exchange keys between providers, identify the standard format, key type, algorithm, encoding, and support on both sides. Algorithm compatibility does not mean every key object can be passed directly between providers.

## 11. How Providers Affect SecureRandom

`SecureRandom` is an engine class in JCA. When created with the default constructor, Java locates an implementation from registered providers by priority order. Therefore, entropy source, PRNG/DRBG algorithm, performance, and operational characteristics can vary across platforms.

Example:

~~~java
import java.security.SecureRandom;

SecureRandom random = new SecureRandom();

byte[] nonce = new byte[12];
random.nextBytes(nonce);

System.out.println(random.getProvider().getName());
~~~

If you need a strong implementation defined in the runtime configuration, the API provides `SecureRandom.getInstanceStrong()`. This API's selection depends on the `securerandom.strongAlgorithms` security property.

Do not self-seed `SecureRandom` with timestamps, process IDs, or predictable values. Calling `setSeed()` with weak data does not make the randomness source stronger. Let the implementation collect entropy using its own mechanism unless there is an explicitly designed and evaluated seeding procedure.

In environments with an HSM or compliance requirements, confirm that `SecureRandom` is actually created from the approved provider and randomness source. Do not infer this from the provider name while ignoring device configuration.

## 12. Hardware Providers, PKCS#11, and HSMs

Providers are not limited to software implementations. Some providers act as bridges to native libraries, the operating system, smart cards, or HSMs.

SunPKCS11 is a JDK provider that uses the PKCS#11 interface to connect to a native cryptographic token library. The device can perform signing, decryption, key generation, or store private keys inside protected hardware boundaries.

Conceptual model:

~~~text
Java application
       |
       v
JCA engine API
       |
       v
SunPKCS11 / vendor provider
       |
       v
PKCS#11 native library
       |
       v
HSM / smart card / cryptographic token
~~~

Potential benefits include:

- Private keys do not need to be exported into the Java process.
- The device performs cryptographic operations in hardware.
- Organizations can manage permissions, auditing, and key lifecycle centrally.
- Specific deployment or compliance requirements can be met.

Limitations to evaluate:

- Appropriate native libraries must be installed and configured.
- Slot name, token, login, permissions, and sessions affect operation.
- Some algorithms or parameter specs may not be supported by the device.
- Key objects may be incompatible with software providers.
- Device connection errors may surface as `ProviderException` or provider-specific failures.
- Performance depends on the device, network, sessions, and operation size.

Do not conclude a system is FIPS-compliant merely because it uses SunPKCS11 or a provider with "FIPS" in its name. You must verify the cryptographic module, version, operational configuration, active certification, and exact certified mode per organizational requirements.

## 13. When Should You Specify a Concrete Provider?

Standard applications should let JCA select the provider. Specify a concrete provider when that requirement is part of the architecture or deployment policy.

For example, obtaining the provider name from an approved environment configuration:

~~~java
import java.security.Provider;
import java.security.Security;
import javax.crypto.Cipher;

static Cipher createCipher(String providerName)
        throws Exception {

    Provider provider = Security.getProvider(providerName);

    if (provider == null) {
        throw new IllegalStateException(
                "Provider is not registered: " + providerName);
    }

    return Cipher.getInstance(
            "AES/GCM/NoPadding",
            provider);
}
~~~

Do not hard-code provider names inside shared libraries if the library must run across multiple JDKs. Place the provider name in deployment configuration, verify the provider is installed, and fail clearly when the environment does not meet requirements.

If you need to pin a provider for certification or HSM usage, document:

- Provider name and version.
- JDK distribution and version.
- Associated native library or HSM firmware.
- Tested algorithm/transformation list.
- Supported key types and parameter specs.
- Relevant operating mode and certifications.
- Error handling when the provider or device is unavailable.

Do not automatically fall back to a software provider when the requirement is that keys reside in an HSM or operations occur inside a certified module. Such fallback can violate the security guarantee the application must uphold.

## 14. Providers and Cryptographic Policies Are Two Separate Layers

The provider determines which implementation supplies the service. Cryptographic policy determines which algorithms or strengths are permitted in the environment.

An algorithm may be supported by a provider yet still rejected by runtime policy. Conversely, an algorithm that is not prohibited may still be unusable if no provider supports that service or transformation.

Key configurations in JDK 26:

| Configuration | Scope |
|---|---|
| `crypto.policy` | Cryptographic strength and key size limits via jurisdiction policy files |
| `jdk.crypto.disabledAlgorithms` | Disables algorithms/services at the JCA/JCE layer in Oracle JDK 26 |
| `jdk.tls.disabledAlgorithms` | Restricts algorithms and protocols in TLS/DTLS |
| `jdk.certpath.disabledAlgorithms` | Restricts algorithms during certificate path validation |
| `security.provider.n` | Provider registration and general priority order |
| `jdk.security.provider.preferred` | Per-algorithm provider preference in the Oracle JDK implementation |

Do not use these properties interchangeably. For instance, `crypto.policy` is not a list of allowed TLS algorithms; `jdk.tls.disabledAlgorithms` is not a service provider list; `security.provider.n` does not make a prohibited algorithm valid.

## 15. JCE Strength Policy and Unlimited Strength

In modern JDKs, the default `crypto.policy` setting is `unlimited`. The JDK already bundles policy files in:

~~~text
<java-home>/conf/security/policy
~~~

The two built-in configurations are `limited` and `unlimited`. The configuration is selected via the `crypto.policy` security property in:

~~~text
<java-home>/conf/security/java.security
~~~

Example default value:

~~~properties
crypto.policy=unlimited
~~~

In `unlimited` mode, key size limits imposed by jurisdiction policy files do not restrict strength under that setting. This does not mean every algorithm is safe or every service is permitted: algorithm restrictions, provider support, TLS constraints, and legal regulations must still be considered.

You can check the key size limit permitted by JCE policy:

~~~java
import javax.crypto.Cipher;

int maximumBits =
        Cipher.getMaxAllowedKeyLength("AES/GCM/NoPadding");

if (maximumBits == Integer.MAX_VALUE) {
    System.out.println("JCE jurisdiction policy: unlimited");
} else {
    System.out.println("Maximum key size: " + maximumBits);
}
~~~

This API reports limits according to jurisdiction policy files. It does not replace checking whether the provider supports the transformation, actual keys, whether the algorithm is disabled, and system security requirements.

Do not follow outdated instructions asking to download a separate JCE Unlimited Strength Jurisdiction Policy Files package for modern JDKs. Those separate downloads only applied to older JDK releases; JDK 9 and later already bundle policy files and default to `unlimited`.

If an environment must restrict strength due to local regulations or organizational policy, administrators must select the appropriate configuration and test its impact on all applications running on that JVM. Changes to the security properties file typically take effect only upon JVM restart.

## 16. The jdk.crypto.disabledAlgorithms Property in JDK 26

JDK 26 adds the `jdk.crypto.disabledAlgorithms` security property to restrict algorithms at the JCA/JCE layer. This property lets you configure services and algorithms to be blocked, using service name and algorithm name format.

Certain engine APIs in Oracle JDK 26 check this property when creating instances. Thus, specifying a provider directly is not a way to bypass an algorithm blocked by policy.

Distinguish between:

- `crypto.policy`: restricts cryptographic strength/key size via jurisdiction policy.
- `jdk.crypto.disabledAlgorithms`: blocks services/algorithms at the JCA/JCE layer.
- `jdk.tls.disabledAlgorithms`: restricts TLS/DTLS negotiation and related components.
- `jdk.certpath.disabledAlgorithms`: restricts algorithms when validating certificate paths.

In Oracle JDK 26, a system property with the same name `jdk.crypto.disabledAlgorithms` can override the security property value to address specific deployment cases. This is a sensitive setting: do not re-enable a prohibited algorithm just to make a legacy application run. Assess the risk, replace the dependency, or change the algorithm before considering an exception.

Other JDK implementations may not support or interpret security properties identically to Oracle JDK. When an application runs across multiple JDK vendors, check the documentation of each runtime.

## 17. How Security Properties Are Loaded and Diagnosed

The JDK's primary security configuration file is:

~~~text
<java-home>/conf/security/java.security
~~~

You can supplement another security properties file using a system property:

~~~powershell
java -Djava.security.properties=file:/path/to/extra.security MyApp
~~~

Using a single equals sign appends properties from the new file to the master file. Using two equals signs replaces the master file completely; use this only when you supply all required configuration and understand the consequences.

Security properties may be read at JVM startup or when a service is initialized. After editing configuration, restart the application so results do not depend on cached state in the process.

You can inspect active security configuration:

~~~powershell
java -XshowSettings:security -version
~~~

To view JCA engine and provider selection logs in a test environment:

~~~powershell
java -Djava.security.debug=jca,provider MyApp
~~~

If you only need to inspect provider selection for specific engines, the `provider` option can be combined with an engine filter per JDK documentation. Debug logs can be very verbose; do not enable them broadly in production without evaluating impact and sensitive details in logs.

## 18. Combined Check for Providers, Policies, and Engines

The following example lists the provider list, checks the AES service, and instantiates a full Cipher transformation. It does not encrypt data; the goal is to observe runtime configuration.

~~~java
import java.security.Provider;
import java.security.Security;
import javax.crypto.Cipher;

public class JcaRuntimeCheck {

    public static void main(String[] args) throws Exception {
        System.out.println("Registered providers:");

        for (Provider provider : Security.getProviders()) {
            Provider.Service aes =
                    provider.getService("Cipher", "AES");

            System.out.printf(
                    "%s %s AES=%s%n",
                    provider.getName(),
                    provider.getVersionStr(),
                    aes != null);
        }

        Cipher cipher =
                Cipher.getInstance("AES/GCM/NoPadding");

        System.out.println(
                "Selected transformation: " + cipher.getAlgorithm());

        System.out.println(
                "Selected provider: " +
                cipher.getProvider().getName());

        int maxKeyBits =
                Cipher.getMaxAllowedKeyLength("AES/GCM/NoPadding");

        System.out.println(
                "JCE max key bits: " +
                (maxKeyBits == Integer.MAX_VALUE
                        ? "unlimited"
                        : maxKeyBits));
    }
}
~~~

Results depend on the JDK, installed providers, and security properties. Do not compare the provider name against a fixed output and treat every difference as an error. Determine whether the selected provider satisfies environmental requirements.

If the application requires a fixed provider, add an explicit check after creating the engine object:

~~~java
String expectedProvider = configuration.getRequiredProviderName();

if (!cipher.getProvider().getName().equals(expectedProvider)) {
    throw new IllegalStateException(
            "Provider does not match deployment configuration");
}
~~~

This check helps catch misconfiguration early. It does not replace verifying provider, version, HSM, key types, and compliance mode.

## 19. Common Errors When Working with Providers

| Symptom | Cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException` | No provider supports the service/algorithm, or policy disallows it | Check standard names, provider inventory, and security properties |
| `NoSuchProviderException` | The specified provider name is not registered | Check installation and provider registration configuration |
| `NoSuchPaddingException` | The provider has the cipher but does not support the transformation's padding | Choose a provider-supported transformation and check documentation |
| `InvalidKeyException` | Incompatible key type, key size, parameters, or provider | Check key origin, format, and provider capabilities |
| `ProviderException` | The provider hit an internal error or cannot communicate with token/HSM | Check provider logs, native libraries, token, and hardware |
| Engine selects a different provider than expected | Provider order or preferred-provider config differs across environments | Check `getProvider()`, security properties, and JCA debug |
| App runs on dev machine but fails in production | Providers, modules, native libraries, or HSM are not installed identically | Standardize environments and test on the exact deployment image |
| Key from HSM cannot be used with software provider | Key is opaque or non-exportable | Perform operations through the provider/device owning the key |
| Transformation created but `init` fails | Provider does not support the actual key or parameters | Test `init()` thoroughly, not just `getInstance()` |
| Changing provider order alters app behavior | Provider list is JVM-wide shared configuration | Fix deployment configuration, run regression tests, and observe selected provider |
| Long AES key rejected | Jurisdiction policy or provider restricts key size | Check `Cipher.getMaxAllowedKeyLength()` and provider limits |
| Algorithm exists in provider but is unusable | Algorithm is blocked by a security property | Inspect `jdk.crypto.disabledAlgorithms`, TLS, or CertPath constraints by layer |

## 20. Process for Selecting and Deploying a Provider

When integrating a new provider, proceed in order:

1. Identify the services and algorithms the application needs.
2. Identify requirements for performance, native OS, HSM, smart card, or compliance.
3. Choose a provider with documentation and a version compatible with the target JDK.
4. Verify distribution source, artifact signatures, modules, and native dependencies.
5. Configure the provider per vendor instructions.
6. Register statically or dynamically per operational policy.
7. Check provider inventory and service list.
8. Create engine objects using standard algorithm names.
9. Verify the actual selected provider via `getProvider()`.
10. Test `init`, cryptographic operations, key compatibility, error handling, and recovery when the device disconnects.
11. Inspect security properties and algorithm constraints.
12. Run regression tests on the exact target JDK distribution, OS, container image, and deployment environment.

For HSM/FIPS providers, additionally verify module version, certification status, device configuration, and that private keys cannot be exported externally. Do not treat a single passing test as sufficient evidence for compliance.

## 21. Comprehensive Lab Exercise

Perform using JDK 26:

1. List providers with `Security.getProviders()` and record names and version strings.
2. For each provider, check the `Cipher/AES` service via `Provider.getService()`.
3. Create a `MessageDigest` for `SHA-256` without specifying a provider and record the selected provider.
4. Create a `Cipher` for `AES/GCM/NoPadding` and verify both transformation and provider.
5. Compare `getInstance(algorithm)` with `getInstance(algorithm, providerObject)` on a registered provider.
6. Try passing a nonexistent provider name and record the error.
7. Use `Cipher.getMaxAllowedKeyLength()` to check limits under the JCE jurisdiction policy.
8. Use `-XshowSettings:security` to inspect JDK security properties.
9. Run with `java.security.debug=jca,provider` in a test environment to observe engine/provider selection.
10. Individually inspect `crypto.policy`, `jdk.crypto.disabledAlgorithms`, `jdk.tls.disabledAlgorithms`, and `jdk.certpath.disabledAlgorithms`.
11. If an HSM environment is available, test the PKCS#11 provider and confirm keys cannot be exported per device policy.
12. Run the same test suite across all JDK distributions your application supports and note provider differences.

**Completion criteria:** explain JCA and JCE; distinguish JCE from JSSE; describe engine class/SPI/provider; understand how `getInstance()` chooses implementations; know when to or not to pin providers; inspect providers and services; understand provider impacts on transformations, keys, `SecureRandom`, and HSMs; distinguish provider selection from cryptographic policy; inspect `crypto.policy` and `disabledAlgorithms` properties; diagnose issues with JCA/provider debugging.

## 22. Official References

- [Java Cryptography Architecture (JCA) Reference Guide – JDK 26](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html) — JCA/JCE scope, engine classes, SPI, provider selection, and cryptographic strength.
- [JDK Providers Documentation – JDK 26](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html) — built-in JDK providers, supported services, and provider impact on Cipher transformations.
- [java.security.Provider API – Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Provider.html) — provider model, services, registration, and ServiceLoader.
- [java.security.Security API – Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Security.html) — querying, adding, inserting, and removing providers; managing security properties.
- [javax.crypto.Cipher API – Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html) — transformations, `getProvider`, and key size limits under JCE policy.
- [The Security Properties File – JDK 26](https://docs.oracle.com/en/java/javase/26/security/security-properties-file.html) — provider configuration, algorithm restrictions, and JSSE properties.
- [Security Updates – JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/security-updates.html) — new `jdk.crypto.disabledAlgorithms` property at the JCE layer.
- [Troubleshooting Security – JDK 26](https://docs.oracle.com/en/java/javase/26/security/troubleshooting-security.html) — `-XshowSettings:security` and `java.security.debug`.
- [Java Security Standard Algorithm Names – JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html) — standard names for services, algorithms, transformations, and keystore types.

JCA/JCE separates the API that consumes cryptography from concrete provider implementations. Request standard algorithm names, let the runtime select providers when pinning is not required, verify the actual provider at deployment, and separately check strength policies alongside algorithm constraints. The fact that a provider supports an algorithm does not by itself prove the algorithm is allowed, safe for the use case, or compliant with system requirements.
