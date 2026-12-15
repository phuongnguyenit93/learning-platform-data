# Selecting and Initializing KDF Algorithms via the Provider System

## 1. Objectives and Context

A secure application may need multiple keys from the same input secret: a data encryption key, a message authentication key, or a key for a communication session. Manually slicing byte strings, concatenating arbitrary values, and hashing them to create keys makes an application prone to errors in entropy, purpose separation, and key management. A **Key Derivation Function (KDF)** solves the problem of deriving keying material according to a well-defined algorithm and parameter set.

Java provides the **JCA/JCE Provider Architecture** so applications request algorithms by standard name while providers supply implementations. The **KDF API** in the **javax.crypto** package was introduced in Java 24 as a preview and finalized in **Java 25 via JEP 510**. It is an official API in Java 25 and requires no **--enable-preview** flag.

The lesson **Selecting and Initializing KDF Algorithms via the Provider System**, belonging to the **Key Derivation API** chapter of the **JAVA_VERSION_JAVA25** track, covers:

1. Selecting KDF algorithms by standard name and understanding the provider's role.
2. Initializing a KDF with **getInstance(...)**, using the default provider or specifying a particular provider.
3. Distinguishing eager provider selection at initialization from **delayed provider selection**.
4. Discovering which KDF services the runtime actually supports.
5. Configuring **HKDFParameterSpec** for input keying material, salt, and context information.
6. Distinguishing **deriveKey(...)** from **deriveData(...)**, handling errors, and verifying the provider after derivation.

**Algorithm scope in examples:** HKDF per RFC 5869, with standard names **HKDF-SHA256**, **HKDF-SHA384**, and **HKDF-SHA512**. The JDK Reference Implementation supplies these algorithms via **SunJCE**. Other providers or JDK builds may offer a different set of algorithms; applications must check the target environment rather than assuming all providers are identical.

Primary documentation: [JEP 510](https://openjdk.org/jeps/510), [KDF Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html), [JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html).

## 2. What Does a KDF Do and What Does It Not Do?

A KDF takes **input keying material (IKM)** along with algorithm-specific parameters to produce one or more derived outputs. The input can be a shared secret from key agreement/KEM or other keying material with sufficient entropy. The result can be returned as a **SecretKey** or a byte array.

~~~mermaid
flowchart LR
    A["Input keying material (IKM)"] --> K["KDF algorithm"]
    B["Salt / optional inputs"] --> K
    C["Context / info / output length"] --> K
    P["JCA Provider implementation"] --> K
    K --> E["Derived encryption key"]
    K --> M["Derived MAC key"]
    K --> D["Other keying material"]
~~~

| Component | Meaning |
| --- | --- |
| **IKM** | Input keying material; with HKDF it should have suitable entropy, such as a shared secret from a cryptographic protocol. |
| **Salt** | Parameter for the Extract step; usually does not need to be kept secret. May be random or a protocol-defined value. |
| **Info** | Context/application-specific information, used to separate derivation purposes. |
| **KDF algorithm** | An algorithm like HKDF-SHA256 that defines how keying material is produced. |
| **Output algorithm** | Algorithm name of the created SecretKey, such as AES or HmacSHA256. |
| **Output length** | Number of bytes to derive, bounded by the algorithm. |

A KDF is **not**:

- **KeyGenerator**: KeyGenerator generates a new key for an algorithm; KDF derives keys from IKM and parameters.
- **KeyAgreement**: KeyAgreement establishes a shared secret between parties; KDF can subsequently derive keys from that shared secret.
- **KEM**: A Key Encapsulation Mechanism encapsulates/recovers a secret; KDF is a separate step in a cryptographic workflow.
- **Password hashing**: HKDF is not a password-based KDF intentionally slowed or memory-hardened against password guessing. Do not use HKDF instead of Argon2id, scrypt, or PBKDF2 when handling user passwords.

In Java 25, KDF resides in the **java.base** module, package **javax.crypto**. Typical Java applications do not need external dependencies beyond the JDK just to call the built-in KDF API.

## 3. Providers in JCA: Algorithm Names and Implementations

A **Provider** is a component that registers cryptographic services with JCA. One provider may offer Cipher, Mac, Signature, KeyStore, KDF, and many other engines. Applications call high-level APIs rather than depending directly on internal implementation classes.

For example:

~~~java
KDF kdf = KDF.getInstance("HKDF-SHA256");
~~~

This call requests a provider offering a service of type **KDF** and algorithm **HKDF-SHA256**. In the Java 25 JDK Reference Implementation, **SunJCE** supplies HKDF-SHA256, HKDF-SHA384, and HKDF-SHA512. Another JDK vendor may have a different provider list or configuration policy.

Some providers can connect to hardware or key repositories such as HSMs, smart cards, or PKCS#11. When key material cannot be extracted from a device, choosing the right provider that supports that key type is critical. This is one reason the KDF API includes delayed provider selection.

### Options When Calling getInstance

| Call | Behavior |
| --- | --- |
| **KDF.getInstance("HKDF-SHA256")** | Lets JCA select a provider according to priority policy and support. |
| **KDF.getInstance("HKDF-SHA256", "SunJCE")** | Specifies a provider by name; the provider must be registered in Security. |
| **KDF.getInstance("HKDF-SHA256", provider)** | Specifies a Provider object; the provider object does not have to be registered in the global list. |
| **KDF.getInstance(algorithm, kdfParameters)** | Initializes KDF with KDFParameters if supported by the implementation. |
| **KDF.getInstance(algorithm, kdfParameters, provider)** | Combines KDF initialization parameters with a specific provider. |

**Recommendation:** general-purpose applications should start with **getInstance(algorithm)** to leverage the provider configured for the runtime. Only pin a provider when there is an explicit requirement for compliance, certification, HSM, or tested compatibility. Pinning SunJCE in every application can reduce portability and bypass optimized/hardware-backed providers.

## 4. Listing Providers Supplying a KDF Algorithm

Do not guess provider or algorithm names based on a single development machine. Inspect actual services on the runtime:

~~~java
import java.security.Provider;
import java.security.Security;

public final class ListKdfProviders {

    public static void main(String[] args) {
        String algorithm = "HKDF-SHA256";

        for (Provider provider : Security.getProviders()) {
            Provider.Service service =
                    provider.getService("KDF", algorithm);

            if (service != null) {
                System.out.printf(
                        "provider=%s, algorithm=%s, class=%s%n",
                        provider.getName(),
                        service.getAlgorithm(),
                        service.getClassName());
            }
        }
    }
}
~~~

On the Java 25 JDK Reference Implementation, the output typically includes SunJCE's HKDF-SHA256 service. Exact output depends on the JDK distribution and security provider configuration.

**API meanings:**

- **Security.getProviders()** returns registered providers.
- **Provider.getService("KDF", algorithm)** looks up a service by engine type and algorithm name.
- **Provider.Service** describes the registered implementation, including type, algorithm, and implementation class.

The listing above is useful for diagnostics, but **do not pick the first provider from the loop and assume that is what JCA will choose**. The JDK Reference Implementation may use the **jdk.security.provider.preferred** property to set per-algorithm priority order; this order can differ from the Security.getProviders() list. Let KDF.getInstance(...) handle selection or specify a provider explicitly per tested policy.

## 5. Initializing KDF with the Default Provider

Minimal example:

~~~java
import javax.crypto.KDF;

public final class KdfLookup {
    public static void main(String[] args) throws Exception {
        KDF kdf = KDF.getInstance("HKDF-SHA256");
        System.out.println("algorithm=" + kdf.getAlgorithm());
    }
}
~~~

**getInstance(...)** returns a KDF object if at least one provider matches the algorithm and optional initialization parameters. Obtaining the object does not necessarily mean the final provider has been locked in.

The KDF API has two stages:

1. **Instantiation/initialization:** requests a KDF by algorithm, optionally with KDFParameters and provider.
2. **Derivation:** calls deriveKey(...) or deriveData(...) with an AlgorithmParameterSpec describing input material and desired output.

For HKDF, we typically initialize with **KDF.getInstance("HKDF-SHA256")**, then pass **HKDFParameterSpec** to deriveKey or deriveData. You do not need to create KDFParameters just to pass IKM, salt, and info; those belong to HKDFParameterSpec.

## 6. Specifying a Provider by Name or Provider Object

### 6.1. Specifying by Provider Name

~~~java
import javax.crypto.KDF;

public final class NamedProviderExample {
    public static void main(String[] args) throws Exception {
        KDF kdf = KDF.getInstance("HKDF-SHA256", "SunJCE");
        System.out.println(kdf.getAlgorithm());
    }
}
~~~

The **String provider** overload requires a provider with that name to be registered in the Security list. If the name does not exist, NoSuchProviderException may be thrown; if the provider exists but does not support the algorithm, NoSuchAlgorithmException is thrown.

### 6.2. Specifying by Provider Object

~~~java
import java.security.Provider;
import java.security.Security;
import javax.crypto.KDF;

public final class ProviderObjectExample {
    public static void main(String[] args) throws Exception {
        Provider provider = Security.getProvider("SunJCE");
        if (provider == null) {
            throw new IllegalStateException("SunJCE is not registered");
        }

        KDF kdf = KDF.getInstance("HKDF-SHA256", provider);
        System.out.println(kdf.getAlgorithm());
    }
}
~~~

The **Provider** object overload does not require the provider to be present in the global registration list. This is helpful when an application loads a provider from its own configuration or wants control over a specific implementation.

**Trade-off:** pinning a provider couples the application to that provider's name and services. When deploying to a different JDK, container, or HSM environment, retest with the actual provider, algorithm, parameters, and key material type.

## 7. Delayed Provider Selection: Choosing After Key Material Is Known

A key feature of **KDF.getInstance(algorithm)** is **delayed provider selection**. When the application does not specify a provider, JCA can defer choosing the implementation until **deriveKey(...)** or **deriveData(...)** is called.

Reason: the provider needs to inspect the **actual key material** to determine support. For example, IKM might be a non-extractable SecretKey residing in an HSM; a regular software provider may be unable to process it, whereas a properly configured PKCS#11 provider can.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant K as KDF.getInstance
    participant J as JCA Provider Selection
    participant P1 as Provider A
    participant P2 as Provider B
    A->>K: getInstance("HKDF-SHA256")
    K-->>A: KDF object (provider may not be finalized)
    A->>K: deriveKey("AES", derivationSpec)
    K->>J: Find provider by algorithm, params, and key material
    J->>P1: Check support
    P1-->>J: Does not support this key material
    J->>P2: Check next provider
    P2-->>J: Supported
    J-->>K: Select Provider B
    K-->>A: Derived SecretKey
~~~

**Diagnostic consequence:** do not call **getProviderName()** or **getParameters()** immediately after getInstance if the goal is to let the provider be chosen based on actual key material. Those methods can force early provider selection based solely on algorithm and KDFParameters; that provider might later fail to handle the key material passed to deriveKey.

Recommended sequence:

1. Call KDF.getInstance(algorithm) when flexible selection is desired.
2. Prepare the appropriate HKDFParameterSpec/AlgorithmParameterSpec and key material.
3. Call deriveKey or deriveData.
4. After derivation succeeds, read getProviderName() if you need to record which provider was actually selected.

Once a provider has been selected for a KDF object, that provider does not change. If another derivation requires a different provider or key material type, create a new KDF object instead of expecting the same instance to switch providers.

## 8. Distinguishing KDFParameters and HKDFParameterSpec

These two parameter types serve different layers:

| Type | Where Used | Purpose |
| --- | --- | --- |
| **KDFParameters** | Certain KDF.getInstance(...) overloads and KDF.getParameters() | Initialization parameters specific to the KDF implementation/provider. |
| **AlgorithmParameterSpec** | deriveKey(alg, derivationSpec) and deriveData(derivationSpec) | Describes the inputs and execution mode of a derivation call. |
| **HKDFParameterSpec** | Is an AlgorithmParameterSpec | Configures HKDF Extract, Expand, or Extract-then-Expand per RFC 5869. |

With HKDF, HKDFParameterSpec is passed to the derive step. It is **not** the KDFParameters argument of getInstance. Mixing up these two types often causes wrong-overload errors or misunderstanding when parameters take effect.

KDFParameters is a marker interface grouping typed KDF initialization parameters. One provider may require no initialization parameters and only accept null; another provider may require or supplement parameters. Read the specific provider's documentation if using an overload taking KDFParameters.

## 9. Configuring HKDF Extract-then-Expand

HKDF is defined in [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869). The process consists of:

1. **Extract:** uses HMAC to turn IKM into a pseudorandom key (PRK), optionally incorporating salt.
2. **Expand:** uses PRK with info and output length to generate keying material for the application purpose.

Java 25 provides **HKDFParameterSpec** in javax.crypto.spec:

| API | Meaning |
| --- | --- |
| **HKDFParameterSpec.ofExtract()** | Creates a builder for Extract or Extract-then-Expand. |
| **addIKM(byte[]) / addIKM(SecretKey)** | Adds input keying material. Can be called multiple times to append IKM parts. |
| **addSalt(byte[]) / addSalt(SecretKey)** | Adds salt; can also be called multiple times. |
| **extractOnly()** | Builds parameters that perform Extract only. |
| **thenExpand(info, length)** | Builds parameters that perform both Extract and Expand. |
| **expandOnly(prk, info, length)** | Uses an existing PRK to perform Expand only. |

Example parameter construction:

~~~java
import java.nio.charset.StandardCharsets;
import javax.crypto.spec.HKDFParameterSpec;

byte[] ikm = obtainInputKeyMaterial();
byte[] salt = obtainSalt();
byte[] info = "orders-service/v1/aes-encryption"
        .getBytes(StandardCharsets.UTF_8);

HKDFParameterSpec derivationSpec =
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);
~~~

**info** should describe the context and derivation purpose, such as protocol name, version, transmission direction, or key type. When creating multiple keys from the same IKM, use distinct info values to separate purposes rather than reusing one output for both encryption and authentication.

**salt** is usually not secret. It can be stored or transmitted alongside data needed for decryption if the protocol requires both sides to reproduce the same key. Do not invent salt or info formats if implementing a protocol that already has a specification; follow the protocol rules strictly.

## 10. Complete Example: Selecting a Provider and Deriving an AES Key

The following example uses JDK 25, HKDF-SHA256, and the default provider. IKM and salt are generated randomly for each run; neither the key nor secret material is printed to the console.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfProviderDemo {

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        // Learning example: in a real system, IKM must come from
        // a key agreement/KEM source or trusted keystore.
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        random.nextBytes(ikm);
        random.nextBytes(salt);

        byte[] info = "shop/v1/order-encryption"
                .getBytes(StandardCharsets.UTF_8);

        HKDFParameterSpec spec =
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 32);

        // Provider not pinned: JCA chooses a suitable provider.
        KDF kdf = KDF.getInstance("HKDF-SHA256");

        // Derive a 256-bit AES SecretKey.
        SecretKey aesKey = kdf.deriveKey("AES", spec);

        // Inspect metadata only; do not print key.getEncoded().
        System.out.println("KDF algorithm = " + kdf.getAlgorithm());
        System.out.println("KDF provider = " + kdf.getProviderName());
        System.out.println("Key algorithm = " + aesKey.getAlgorithm());
        System.out.println("Key format = " + aesKey.getFormat());
    }
}
~~~

**Key observations:**

- getInstance("HKDF-SHA256") requests the service by standard name.
- HKDFParameterSpec defines IKM, salt, info, and 32-byte output length.
- deriveKey("AES", spec) returns a SecretKey with algorithm AES.
- getProviderName() is called **after derive succeeds**, once provider selection has occurred.
- The program does not print IKM, salt, or the derived key. In real applications, managing and clearing byte array copies should follow the threat model and provider capabilities; never assume every SecretKey is extractable or physically erasable.

This example illustrates the API and does not replace encryption protocol design. When using AES-GCM, unique nonces/IVs must be managed per GCM requirements, additional data authenticated if present, and required metadata stored so the recipient can reproduce the exact key.

## 11. deriveKey or deriveData?

KDF provides two ways to retrieve output:

~~~java
SecretKey key = kdf.deriveKey("AES", derivationSpec);
byte[] raw = kdf.deriveData(derivationSpec);
~~~

| Method | Result | When to Use |
| --- | --- | --- |
| **deriveKey(String alg, AlgorithmParameterSpec spec)** | SecretKey with the specified output algorithm name. | The result will be used directly by Cipher, Mac, or an API accepting SecretKey. |
| **deriveData(AlgorithmParameterSpec spec)** | Raw byte array. | The application genuinely needs byte-form keying material, such as required by a specific format/protocol. |

deriveData may throw **UnsupportedOperationException** if the output keying material cannot be extracted. This is especially important when the provider operates on keys inside an HSM or security hardware. If the goal is creating a key for further cryptographic operations, prefer deriveKey and pass the SecretKey directly to the consuming API; avoid calling getEncoded() just to get a byte array and reconstruct another key.

If you must handle byte arrays, limit their lifetime, never log them, never write them to temp files, and clear the arrays when no longer needed within the application's capabilities. Java does not guarantee that overwriting a byte array erases all internal copies created by the JVM/provider.

## 12. Instantiating and Checking a Specific Provider

When a system mandates using an approved provider, explicitly select the provider and verify it exists:

~~~java
import java.security.Provider;
import java.security.Security;
import javax.crypto.KDF;

public final class ApprovedProviderKdf {

    static KDF createKdf() throws Exception {
        Provider approved = Security.getProvider("SunJCE");
        if (approved == null) {
            throw new IllegalStateException(
                    "Configured provider is not present in runtime");
        }

        return KDF.getInstance("HKDF-SHA256", approved);
    }
}
~~~

This example checks whether a provider name is registered in the runtime. In enterprise environments, replace SunJCE with the organization-approved provider and confirm that provider has the exact KDF algorithm, parameters, key material types, and protection mechanisms needed.

### Recording the Used Provider After Derive

~~~java
KDF kdf = KDF.getInstance("HKDF-SHA256");
SecretKey key = kdf.deriveKey("AES", spec);

String selectedProvider = kdf.getProviderName();
System.out.println("Selected provider: " + selectedProvider);
~~~

Do not call getProviderName() before derivation just to "peek" at the provider. API documentation warns that calling it early can trigger selection based on algorithm/initialization parameters before considering the real key material. If the application needs to audit the provider, record it **after a successful derive** along with the algorithm name and JDK/provider version, without logging key data.

## 13. KDF Provider SPI: Integrating Custom Implementations

A cryptographic library or hardware vendor can expose a KDF via the **JCA Provider SPI**. KDFSpi is the extension class for providers registering a KDF implementation. An implementation must address these key points:

- Accept KDFParameters in the SPI constructor if the algorithm has initialization parameters.
- Implement engineDeriveKey(...) to return a SecretKey.
- Implement engineDeriveData(...) if the implementation allows exporting keying material as bytes.
- Implement engineGetParameters() to describe actual initialization parameters.
- Register a KDF service type and algorithm name through Provider.

~~~mermaid
flowchart TD
    A["Application calls KDF.getInstance"] --> B["JCA Provider framework"]
    B --> C["Provider registers service type KDF"]
    C --> D["KDFSpi implementation"]
    D --> E["engineDeriveKey"]
    D --> F["engineDeriveData"]
    D --> G["engineGetParameters"]
    E --> H["SecretKey"]
    F --> I["byte[] if extraction is allowed"]
~~~

KDFSpi is not the place to invent custom cryptographic algorithms for production. If a custom provider is needed, integrate an independently evaluated implementation, verify standard vectors, error handling, side-channels, key management, and HSM compatibility. An algorithm can pass functional tests and still be insecure in cryptographic deployment.

API documentation: [KDFSpi Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDFSpi.html), [KDFParameters Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDFParameters.html), [JDK Providers](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html).

## 14. Common Errors When Selecting Providers and Initializing KDF

| Symptom/Exception | Common Cause | How to Resolve |
| --- | --- | --- |
| **NoSuchAlgorithmException** from getInstance | No provider supports the requested KDF name or the pinned provider lacks the algorithm. | Check standard name, Security.getProviders(), and KDF services. |
| **NoSuchProviderException** | Provider name overload used, but provider is unregistered or misspelled. | Verify Security.getProvider(name) and provider configuration. |
| **InvalidAlgorithmParameterException** | Provider does not support KDFParameters or derivation spec contains invalid values. | Verify parameter types and algorithm bounds. |
| **NoSuchAlgorithmException** at deriveKey | Output key algorithm name is unsupported or invalid. | Check AES, HmacSHA256 names and provider support. |
| **UnsupportedOperationException** from deriveData | Provider disallows extracting keying material. | Use deriveKey if the target API takes SecretKey; do not force extraction. |
| Early getProviderName() returns a provider unable to handle key | Provider was selected before actual key material was provided. | Do not call getProviderName()/getParameters() before derive in delayed selection flows. |
| Algorithm works on dev machine but missing in production | Different JDK/vendor/provider configuration. | Check provider and KDF services on target runtime in CI/deploy. |
| Derived results differ between two parties | Different algorithm, salt, IKM, info, length, or byte encoding. | Standardize encoding and parameters per protocol; verify with standard vectors. |
| Parallel tests flaky | Sharing a KDF object across multiple threads. | Use separate instances or synchronize. |

### KDF Objects Are Not Thread-Safe by Default

Per the Java SE 25 API, methods of a KDF object are **not thread-safe**, unless documented otherwise by the implementation. Multiple threads needing concurrent access to one instance must synchronize externally. A simple and controllable approach is creating a separate KDF object per thread/derivation task; do not use a global singleton KDF and call it concurrently.

This does not mean the provider must be recreated every time. The provider is the implementation registered in the runtime; the KDF engine object is an instance that may hold provider-selection/parameter state and must be managed per the thread-safety contract.

## 15. Cryptographic Notes: Choosing the Right KDF for the Input Type

### 15.1. HKDF Is Intended for Key Material with Entropy

HKDF is suited to extracting and expanding keying material such as shared secrets from key agreement or secrets generated by a protocol. It helps:

- Normalize IKM into PRK via Extract.
- Derive independent keys by info.
- Produce output lengths as needed within RFC bounds.
- Support multi-part IKM/salt, including SecretKey in providers capable of handling non-extractable keys.

HKDF **does not increase the entropy of a weak password**. If IKM is a user-chosen password, HKDF does not make password guessing expensive the way a password hashing KDF does.

### 15.2. Do Not Replace Password KDFs with HKDF

| Need | Suitable Tool |
| --- | --- |
| Deriving keys from a high-entropy shared secret | HKDF via the KDF API. |
| Deriving multiple keys for different purposes from a master secret | HKDF with distinct info per purpose. |
| Processing user passwords for authentication storage | Password hashing KDF such as Argon2id, scrypt, or PBKDF2 per policy and approved libraries. |
| Creating independent random keys | KeyGenerator or appropriate key generation source. |
| Exchanging/encapsulating a secret | KeyAgreement or KEM, then applying a KDF if specified by the protocol. |

Java 25 lists standard KDF names **HKDF-SHA256**, **HKDF-SHA384**, and **HKDF-SHA512** in [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html). PBKDF2WithHmacSHA256 belongs to the **SecretKeyFactory** group in JCA, not an algorithm name of this KDF engine.

### 15.3. Domain Separation and Length Limits

Do not reuse a derived key for multiple purposes. Use distinct info, for example:

~~~text
shop/v1/aes-gcm/encryption-key
shop/v1/hmac/request-authentication
shop/v1/aes-gcm/backup-key
~~~

HKDF-Expand length is capped at **255 times the HMAC hash output length** per RFC 5869. With HKDF-SHA256, the maximum limit is 255 × 32 = 8160 bytes; this limit is not a recommendation to create an AES key that long. Choose the exact length required by the consuming algorithm, such as 16 or 32 bytes for AES.

Do not include secret data or personally identifiable information in info unless necessary. Info can be context data known to both sides; its goal is semantic separation, not hiding data.

## 16. Testing with RFC 5869 Test Vectors

To verify an implementation/provider, use published test vectors rather than only asserting that the program throws no exceptions. For example, **RFC 5869, Test Case 1** for HKDF-SHA256:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import org.junit.jupiter.api.Test;

class HkdfRfc5869Test {

    @Test
    void matchesRfc5869TestCase1() throws Exception {
        HexFormat hex = HexFormat.of();

        byte[] ikm = hex.parseHex("0b".repeat(22));
        byte[] salt = hex.parseHex("000102030405060708090a0b0c");
        byte[] info = hex.parseHex("f0f1f2f3f4f5f6f7f8f9");

        byte[] expected = hex.parseHex(
                "3cb25f25faacd57a90434f64d0362f2a" +
                "2d2d0a90cf1a5a4c5db02d56ecc4c5bf" +
                "34007208d5b887185865");

        HKDFParameterSpec spec =
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 42);

        KDF kdf = KDF.getInstance("HKDF-SHA256");
        byte[] actual = kdf.deriveData(spec);

        assertArrayEquals(expected, actual);
        System.out.println("Provider used: " + kdf.getProviderName());
    }
}
~~~

The test requires JUnit 5 and JDK 25. It verifies algorithm, input, salt, info, and output length against the standard vector. Never replace vectors with random values and check only the length; having the right length does not prove the algorithm is correct.

### Testing Specific Providers

If the system requires SunJCE, you can run an additional test instantiating KDF with that provider and comparing results against the same vector. If using an HSM provider, tests must run in an integration environment with the real device/provider; mock providers do not prove hardware or non-extractable key policies work.

## 17. Provider Selection Workflow for Applications

1. **Identify inputs:** is IKM a shared secret, a secret key in an HSM, or password data? Do not select a KDF before knowing the material type.
2. **Choose standard algorithm:** e.g., HKDF-SHA256 if mandated by the protocol and security requirements; do not choose an algorithm solely because a provider offers it.
3. **Inspect runtime:** list KDF providers/services, verify algorithm and parameter support on the target JDK.
4. **Decide provider strategy:** let JCA select automatically when possible; pin a provider when compliance/hardware/interop requires it.
5. **Instantiate KDF:** call getInstance(...); avoid early getProviderName() when delayed selection is desired.
6. **Build derivation spec:** configure IKM, salt, info, and output length using HKDFParameterSpec.
7. **Derive:** prefer deriveKey(...) when a SecretKey is needed; use deriveData(...) only when raw bytes are genuinely required.
8. **Record provider:** after a successful derive, log algorithm/provider names and environment version without logging key material.
9. **Test:** run RFC vectors, parameter error tests, missing provider tests, and tests in the deployment environment.
10. **Security review:** confirm key separation, salt/info protocol, key lifecycle, provider access controls, and non-extractable key behavior.

## 18. Practice Exercises and Self-Check Questions

### Exercises

**Exercise A — List providers:** write a program to find providers supplying KDF.HKDF-SHA256, KDF.HKDF-SHA384, and KDF.HKDF-SHA512. Document differences across JDK vendors if any.

**Exercise B — Compare provider selection methods:** create KDF via getInstance(algorithm), by provider name, and by Provider object. Handle NoSuchAlgorithmException and NoSuchProviderException; log the selected provider only after derivation succeeds.

**Exercise C — Derive key:** use HKDF-SHA256 to create a 256-bit AES SecretKey from IKM, salt, and info. Do not print the key; log the algorithm and provider.

**Exercise D — Purpose separation:** from the same IKM, derive two keys with different info (encryption and authentication). Verify outputs differ; explain why the same key should not be reused for both purposes.

**Exercise E — Standard testing:** run RFC 5869 Test Case 1 using deriveData. If a provider does not support it, record the provider/algorithm/exception and test another approved provider.

**Exercise F — Simulating non-extractable keys:** research providers/HSMs supporting SecretKey whose getEncoded() cannot be retrieved. Compare deriveKey and deriveData, and identify which API suits keys that must remain in the device.

### Self-Check Questions

1. What role does a Provider in JCA/JCE play for KDF?
2. How does getInstance(algorithm) differ from getInstance(algorithm, provider)?
3. Why does the KDF API have delayed provider selection?
4. Why should getProviderName() not be called before the first derive when using key material from an HSM?
5. How does KDFParameters differ from HKDFParameterSpec?
6. How do deriveKey and deriveData differ in return type and extractability?
7. Why is HKDF not an appropriate choice for hashing user passwords?
8. How does info help separate keys by purpose?
9. Why should a single KDF instance not be shared across multiple concurrent threads?
10. When a provider is available on a dev machine but missing in production, what should be checked?

## 19. Official References

- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510) — API status in Java 25.
- [KDF — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html) — factory, derive methods, and delayed provider selection.
- [KDFParameters — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDFParameters.html) — KDF initialization parameters.
- [KDFSpi — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDFSpi.html) — SPI for providers implementing KDF.
- [HKDFParameterSpec — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) — Extract/Expand parameters.
- [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html) — standard KDF algorithm names.
- [Oracle JDK Providers](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html) — cryptographic services of built-in providers, including SunJCE.
- [JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html) — provider selection architecture and cryptographic APIs.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869) — HKDF specification and test vectors.

**Currency note:** The KDF API was previewed in JDK 24 (JEP 478) and finalized in Java 25 (JEP 510). The examples in this lesson use the official Java 25 API and do not require preview flags. Always verify algorithms/providers present on the exact deployment JDK and hardware; standard names defined by Java do not imply every provider supplies the same implementations.

**Deliverables:** a program listing KDF providers, examples of getInstance with default and explicit providers, an HKDF program creating a SecretKey, an RFC 5869 test vector check, and a log recording the actual provider and handled errors. Through this, you know how to initialize a KDF via Java 25's provider system and verify an implementation before introducing it into a real key-protection workflow.
