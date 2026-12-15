# Provider Capability

Provider capability is the set of cryptographic services and execution capabilities that a Java Security Provider supplies to an application. In the Java Cryptography Architecture (JCA) and Java Cryptography Extension (JCE), a provider can implement services such as MessageDigest, Signature, Cipher, Mac, KeyAgreement, KeyPairGenerator, KeyFactory, SecretKeyFactory, and SecureRandom.

Within the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, understanding provider capability clarifies which algorithms, providers, and security boundaries an application can rely on to generate, use, and protect keys. An algorithm appearing in a provider's list does not prove that every key size, parameter, mode of operation, or action is supported. Actual capabilities must be tested on the exact JDK, provider, device, and deployment configuration.

## 1. What Is a Java Security Provider?

A provider is a component implementing one or more security services according to standard Java APIs. An application calls JCA/JCE APIs by service name and algorithm; Java locates a provider with a matching implementation and dispatches the operation to that implementation.

Examples:

- MessageDigest.getInstance("SHA-256") requests a SHA-256 hash implementation.
- Cipher.getInstance("AES/GCM/NoPadding") requests an AES encryption implementation in GCM mode.
- Signature.getInstance("SHA256withRSA") requests an RSA digital signature implementation combined with SHA-256.
- KeyAgreement.getInstance("ECDH") requests an ECDH key exchange implementation.

A provider may be software bundled with the JDK, a third-party library, or an adapter connecting to hardware/devices such as an HSM, smart card, or PKCS#11 token. One provider can support multiple services; different providers can also implement the same algorithm.

~~~mermaid
flowchart TD
    A[Java Application] --> B[JCA/JCE API]
    B --> C[Provider selection]
    C --> D[Software provider]
    C --> E[PKCS#11 provider]
    D --> F[Algorithm runs inside JVM]
    E --> G[Token or HSM]
    F --> H[Cryptographic result]
    G --> H
~~~

Standard APIs decouple applications from specific implementations, but do not imply every provider shares identical algorithms, parameters, performance, or key protection policies.

## 2. Service, Algorithm, and Provider Capability

JCA categorizes implementations by service type. Each service type can cover multiple algorithms or variants. A provider's real capability is expressed through the services it registers.

| Service type | Example algorithms | Purpose |
|---|---|---|
| MessageDigest | SHA-256, SHA-384, SHA3-256 | Generate digests for integrity checks |
| Signature | SHA256withRSA, SHA256withECDSA, Ed25519 | Sign and verify digital signatures |
| Cipher | AES/GCM/NoPadding, AES/CBC/PKCS5Padding, RSA/ECB/OAEPWithSHA-256AndMGF1Padding | Encrypt and decrypt |
| Mac | HmacSHA256, HmacSHA384 | Generate and verify message authentication codes |
| KeyAgreement | DiffieHellman, ECDH, XDH | Establish a shared secret |
| KeyPairGenerator | RSA, EC, Ed25519, X25519 | Generate public/private key pairs |
| KeyGenerator | AES, HmacSHA256 | Generate secret keys |
| KeyFactory | RSA, EC, XDH | Convert between key specifications and key objects |
| SecretKeyFactory | PBKDF2WithHmacSHA256 | Create secret keys from key specifications |
| SecureRandom | Implementation name registered by provider | Cryptographic random number generation |

A provider may register an algorithm while supporting only a subset of its variants. For example, a provider exposing Cipher.AES does not necessarily support every mode/padding; supporting AES/GCM/NoPadding does not guarantee every tag length, IV length, or key size is accepted.

Capability also depends on key type. A provider may support Signature with software RSA keys while rejecting the same algorithm with an RSA key residing on a token. Therefore, test the exact key type, parameters, and execution path used by the application.

## 3. How Is a Provider Selected?

When calling getInstance without specifying a provider, JCA searches providers in the priority order registered in security configuration. The first provider matching the service and algorithm is normally selected. Priority order can be modified via JDK or application configuration.

Three common ways to instantiate an engine:

~~~java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
~~~

~~~java
Signature signature = Signature.getInstance(
        "SHA256withRSA",
        "ProviderName");
~~~

~~~java
Provider provider = Security.getProvider("ProviderName");
Cipher cipher = Cipher.getInstance(
        "AES/GCM/NoPadding",
        provider);
~~~

The latter two specify a concrete provider. This helps when an application requires an HSM provider, an approved provider, or a vetted implementation. However, the provider name must exist in the runtime and support the exact service/algorithm. Otherwise, getInstance throws NoSuchAlgorithmException or NoSuchProviderException.

Do not hardcode a provider name merely because it exists in your development environment. Confirm the provider is installed and configured identically in production, and verify fallback behavior if the system permits fallback.

## 4. Discovering Providers and Services via Java APIs

The java.security.Security class provides methods to list registered providers and algorithms per service type. The Provider class exposes the services advertised by a given provider.

~~~java
import java.security.Provider;
import java.security.Security;

public class ListProviders {
    public static void main(String[] args) {
        for (Provider provider : Security.getProviders()) {
            System.out.println("Provider: " + provider.getName()
                    + " | version: " + provider.getVersionStr());

            for (Provider.Service service : provider.getServices()) {
                System.out.println("  " + service.getType()
                        + " : " + service.getAlgorithm());
            }
        }
    }
}
~~~

Security.getProviders() returns currently registered providers. Provider.getServices() returns the set of services the provider advertises. You can filter by service type or algorithm to avoid printing the entire list in large applications.

The example uses getVersionStr(), available since Java 9. For Java 8 runtimes, use getVersion() to read the provider version under the older API.

Example listing MessageDigest algorithms recognized by the runtime:

~~~java
import java.security.Security;

Security.getAlgorithms("MessageDigest")
        .stream()
        .sorted()
        .forEach(System.out::println);
~~~

This list aids environment diagnostics, but is not a complete test. Algorithm names may be aliases; a name appearing in the list does not prove every parameter, key type, and needed operation works.

## 5. Checking a Specific Service

You can look up a service in a provider using Provider.getService(type, algorithm):

~~~java
import java.security.Provider;
import java.security.Security;

public class CheckProviderService {
    public static void main(String[] args) {
        Provider provider = Security.getProvider("ProviderName");
        if (provider == null) {
            throw new IllegalStateException("Provider is not installed");
        }

        Provider.Service service = provider.getService(
                "Cipher",
                "AES");

        if (service == null) {
            System.out.println("Cipher.AES service is not advertised");
            return;
        }

        System.out.println("Type: " + service.getType());
        System.out.println("Algorithm: " + service.getAlgorithm());
        System.out.println("Implementation: " + service.getClassName());
    }
}
~~~

Providers typically register Cipher services under the base algorithm such as AES. The AES/GCM/NoPadding transformation is processed during Cipher engine creation; hence, call Cipher.getInstance with the full transformation to verify mode and padding actually work.

Provider.Service also exposes attribute metadata and the supportsParameter method. That method can check whether a parameter/key object is accepted by the service, though it does not replace testing actual initialization and operations per provider documentation.

Some providers publish attributes like SupportedKeyClasses, SupportedKeyFormats, KeySize, ImplementedIn, or custom attributes. These are provider-supplied metadata; naming, meaning, and granularity vary. Never infer a security guarantee solely from an attribute name.

## 6. Advertised Capability vs. Executable Capability

To verify a provider meets requirements, test across multiple layers:

1. **Is the service registered?** Does the provider advertise the exact service type and algorithm?
2. **Can the engine be instantiated?** Does getInstance return an object with the selected provider?
3. **Are the parameters valid?** Are mode, padding, curve, digest, IV, tag length, key size, or parameter specs accepted?
4. **Is the key type supported?** Do software keys, token keys, non-exportable keys, or specific key formats work?
5. **Does the operation succeed?** Do init, update, doFinal, sign, verify, generateSecret, or generateKey work as required?
6. **Does policy allow it?** Do the algorithm, key size, and provider meet operational, regulatory, or certification requirements?
7. **Does it behave properly in the target environment?** Test on the exact JDK, OS, provider version, HSM firmware, token policy, and production configuration.

For instance, a provider may instantiate a Cipher for AES-GCM while an HSM device supports only specific key sizes or tag lengths. An engine succeeding with a software key does not prove a token can execute the identical operation. Test with key objects generated on or loaded from the exact token.

## 7. Probing Real Cipher Capabilities

The following example verifies a provider can instantiate an AES-GCM engine, initialize encryption with a 256-bit AES key and 12-byte IV, and run an encryption pass. This is a basic capability probe for test environments; in production, use keys and providers matching the deployment architecture.

~~~java
import java.security.Provider;
import java.security.Security;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class ProbeAesGcm {
    public static void main(String[] args) throws Exception {
        Provider provider = Security.getProvider("ProviderName");
        if (provider == null) {
            throw new IllegalStateException("Provider is not installed");
        }

        KeyGenerator keyGenerator = KeyGenerator.getInstance("AES", provider);
        keyGenerator.init(256);
        SecretKey key = keyGenerator.generateKey();

        byte[] iv = new byte[12];
        java.security.SecureRandom.getInstanceStrong().nextBytes(iv);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding", provider);
        cipher.init(Cipher.ENCRYPT_MODE, key, new GCMParameterSpec(128, iv));
        byte[] ciphertext = cipher.doFinal(
                "provider capability probe".getBytes(
                        java.nio.charset.StandardCharsets.UTF_8));

        System.out.println("Provider: " + cipher.getProvider().getName());
        System.out.println("Ciphertext bytes: " + ciphertext.length);
    }
}
~~~

Replace ProviderName with the actual provider name. Generating a key via KeyGenerator does not guarantee the key resides in an HSM; if probing an HSM, generate or load the key using the HSM provider's mechanisms and verify the key object belongs to that token. Never print keys or secrets to logs.

In real encryption applications, GCM IVs must be unique for each encryption under the same key per protocol rules. This probe generates a random IV for a single test; never copy test probe code into production encryption logic while skipping nonce management.

## 8. Key Size, Parameters, and Policy Limits

Provider capability goes beyond algorithm names. Crucial properties include:

- **Key size:** does the provider support 128-, 192-, 256-bit, or other key sizes?
- **Parameter spec:** does it support GCMParameterSpec, OAEPParameterSpec, ECGenParameterSpec, or specific group parameters?
- **Mode and padding:** does it support the exact transformation, e.g., AES/GCM/NoPadding?
- **Digest/MGF:** for RSA-OAEP or signatures, does the provider support the required digest and mask generation function?
- **Key format and key class:** does the provider accept RAW, PKCS#8, X.509, token keys, or non-exportable key objects?
- **Operations:** does the provider support encrypt/decrypt, sign/verify, wrap/unwrap, derive, or only a subset?

Cipher.getMaxAllowedKeyLength(transformation) reports the maximum key size permitted by runtime cryptographic policy for the queried transformation. This value does not prove a specific provider or HSM supports that key size; still check the provider and test real operations.

For keys managed by KMS/HSM, usage can be restricted by key object policies, principal permissions, login mechanisms, backup controls, and non-exportability attributes. A provider supporting an algorithm does not mean every key inside a token is permitted for that algorithm.

## 9. Provider Registration and Priority

Java allows providers to be registered via security configuration or APIs. Two common methods:

~~~java
Security.addProvider(provider);
~~~

~~~java
Security.insertProviderAt(provider, 1);
~~~

addProvider appends the provider to the end of the priority list; insertProviderAt inserts the provider at a given position and can alter which provider is picked by getInstance calls omitting a provider. If a provider with the same name already exists, registration may not add a duplicate.

Changing provider order affects the entire application and all libraries sharing the JVM. Another library could unexpectedly start using the new provider. Therefore:

- Register providers through controlled startup configuration.
- Avoid changing provider order arbitrarily between requests.
- Specify providers explicitly where strict security boundaries are required.
- Test all cryptographic flows when swapping providers or upgrading versions.
- Track provider name, version, and active configuration in runtime monitoring.

Never load providers from unverified sources. A provider is executable code running inside the application process with access to key material.

## 10. Hardware Providers, PKCS#11, and HSMs

Hardware providers typically bridge Java APIs to cryptographic hardware. With PKCS#11, the Java provider delegates operations like key generation, signing, decryption, or key agreement to a token/HSM within device limits.

Important characteristics:

- **Non-extractable keys:** private or secret keys can be generated inside the token and flagged so they cannot be exported.
- **Hardware operations:** signing, decryption, or derivation can execute inside the HSM.
- **Token login:** the application may need to authenticate to the token before accessing key objects.
- **Object attributes:** usage permissions, purpose, wrap/unwrap capability, and exportability are governed by key object attributes.
- **Audit and policy:** the HSM may supply dedicated logging, role separation, and approval controls.

Not every HSM supports every algorithm or mode. For instance, a device might support RSA signing while lacking RSA-OAEP for certain digests; it might support AES-CBC but lack AES-GCM; or support ECDH only on a fixed set of curves.

When evaluating an HSM provider, verify the capability matrix for the exact model, firmware, PKCS#11 library, Java provider, and token configuration. Also verify keys are actually generated on the device, belong to the intended token, and are not unexpectedly exported into the JVM.

## 11. Providers, FIPS, and Cryptographic Policy

Some environments require providers evaluated or certified under a specific program, such as FIPS 140. Simply installing a provider with FIPS in its name or feature list does not prove the entire application operates in a certified mode.

You must verify:

- Exact certified version of the provider and cryptographic module.
- Operational configuration enables the approved mode per vendor guidance.
- Algorithms, key sizes, modes, and parameters fall within the permitted scope.
- Keys are generated and used within the evaluated cryptographic boundary.
- Out-of-module operations or fallbacks to other providers do not violate compliance requirements.

Security policy may forbid an algorithm even when a provider still advertises it. For example, a provider retaining SHA-1 for compatibility does not authorize new applications to use SHA-1 for signatures. Capability answers "what can it do"; policy answers "what is permitted in this environment."

## 12. Error Handling and Provider Diagnostics

| Symptom | Possible cause | Diagnostic step |
|---|---|---|
| NoSuchAlgorithmException | No provider supports the requested service/algorithm | List providers, services, and algorithm names; check aliases and versions |
| NoSuchProviderException | Provider name is unregistered or misspelled | Check Security.getProvider(name) and startup config |
| InvalidKeyException | Incompatible key class, key size, key usage, or token policy | Inspect key origin, key object attributes, and provider support |
| InvalidAlgorithmParameterException | Unsupported parameter spec or parameter values | Verify mode, curve, IV, tag length, OAEP/MGF, and provider docs |
| ProviderException | Internal provider, token, or device failure | Check provider/HSM logs, token login, connectivity, and firmware |
| Works in dev but fails in production | Differing JDK, provider order, policy, token, or versions | Compare runtime configs and test on target environment |
| Engine instantiates but operation fails | Partial capability support or incompatible key | Probe with the exact key, parameters, and operation |

Never catch an exception and automatically switch to a weaker software provider if policy requires operations inside an HSM or approved provider. Fallback must be an evaluated and explicitly configured architectural decision.

## 13. Provider Capability Evaluation Checklist

- [ ] Record JDK version, provider name/version, and provider order in the runtime.
- [ ] Identify exact service types and algorithms needed by the application.
- [ ] Verify services are registered and engines instantiate cleanly.
- [ ] Test exact key sizes, parameter specs, modes, paddings, and key formats.
- [ ] Test actual operations: generate, init, sign, verify, encrypt, decrypt, or derive.
- [ ] Use key objects from the real source, especially non-exportable HSM/token keys.
- [ ] Verify the provider executes operations within the intended hardware boundary.
- [ ] Verify policy limits, approved mode, and certification requirements.
- [ ] Ensure fallback cannot alter key protection boundaries unexpectedly.
- [ ] Re-run capability tests after upgrading JDK, provider, firmware, or security configuration.

Provider capability indicates which cryptographic services a Java runtime can provide, though actual usability depends on algorithm, parameters, key types, provider version, hardware, and policy. Proper evaluation combines metadata discovery with execution tests on production-equivalent deployment configurations, especially when private keys are protected in KMS/HSM.
