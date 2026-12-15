# `KEM.getInstance` with Provider-Supported Algorithms

In Java 21, `javax.crypto.KEM` provides the Key Encapsulation Mechanism (KEM) API under the Java Cryptography Architecture (JCA). The `KEM.getInstance()` method creates a `KEM` object for an algorithm name supported by a security provider. Then, the application creates an `Encapsulator` using the recipient's public key or a `Decapsulator` using the corresponding private key.

The key point to understand when using `getInstance()` is that the algorithm name and the provider are two separate factors. One algorithm may be implemented by multiple providers; conversely, a provider may support only certain algorithms or specific key types/curves. Being able to create a `KEM` object does not mean every key can be used with that algorithm.

## 1. Role of KEM in JCA

KEM is a mechanism for two parties to establish the same shared secret via public-key cryptography:

- The recipient generates a key pair and publishes the public key; the private key is kept secret.
- The sender uses the public key to encapsulate, producing a shared secret and a key encapsulation message.
- The sender transmits the encapsulation message to the recipient.
- The recipient uses the private key and the encapsulation message to decapsulate, recovering the same shared secret.

KEM is not a complete application data encryption algorithm. It creates a shared secret as input for the subsequent key derivation step and data protection protocol. In practical designs, KEM must be combined with a KDF and an authenticated encryption mechanism (AEAD) according to a standardized protocol.

In Java 21, the API resides in the `java.base` module, package `javax.crypto`; no external modules are needed just to access the `KEM` class.

## 2. Algorithm Name and Provider Name

These two pieces of information have different meanings:

| Component | Example | Meaning |
|---|---|---|
| KEM algorithm name | DHKEM | Selects the type of Key Encapsulation Mechanism |
| Provider | SunJCE | Selects the implementation supplying the algorithm |
| Key algorithm | X25519, XDH, or EC | Describes the type of key used to create the encapsulator/decapsulator |

Java Security Standard Algorithm Names for Java 21 specifies the standard KEM name `DHKEM`, which is DH-Based KEM per RFC 9180. Standard names are case-insensitive, though you should use the exact spelling `DHKEM` in code for easy reference against documentation.

Do not confuse `DHKEM` with `DiffieHellman` of `KeyAgreement`. `KEM` is a separate JCA engine with an encapsulate/decapsulate workflow; `KeyAgreement` has a different API and contract.

## 3. Three Forms of `getInstance()`

`KEM` provides three main overloads:

~~~java
KEM kem = KEM.getInstance("DHKEM");
~~~

Requests an implementation for the algorithm from the list of registered providers without locking in a specific provider upfront for the encapsulators/decapsulators. The actual provider can be selected when creating the encapsulator or decapsulator, based on the key and parameters. This is the suitable form for general applications because it does not tie source code to a specific provider.

~~~java
KEM kem = KEM.getInstance("DHKEM", "SunJCE");
~~~

Specifies the provider by name. The provider must be registered in the security provider list. This form throws `NoSuchProviderException` if no provider with that name is found.

~~~java
Provider provider = Security.getProvider("SunJCE");
KEM kem = KEM.getInstance("DHKEM", provider);
~~~

Specifies a `Provider` object directly. This form is useful when the application already holds a configured or supplied provider reference.

The overloads taking a provider still throw `NoSuchAlgorithmException` if the specified provider does not supply a `KEM` service for the requested algorithm. If `null` is passed for the provider, the API behaves identically to `getInstance(String)`; therefore, when a provider is a required configuration, check for `null` before calling to avoid accidentally falling back to the default selection.

## 4. What Does It Mean That a Provider Supports an Algorithm?

In the JCA architecture, providers register cryptographic services. For KEM, the service has the service type `KEM` and the corresponding algorithm name, such as `DHKEM`.

You can check which providers publish the `DHKEM` service:

~~~java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    Provider.Service service = provider.getService("KEM", "DHKEM");
    if (service != null) {
        System.out.println(
                provider.getName() + " supports " + service.getAlgorithm()
        );
    }
}
~~~

This snippet only checks whether the service is registered. It does not prove the provider supports every key, curve, or parameter. Practical usability also depends on the configurations implemented by the provider.

In Oracle JDK 21, the built-in `SunJCE` provider supplies the `KEM` service for the `DHKEM` algorithm. This implementation supports:

- EC keys on the curves `secp256r1`, `secp384r1`, and `secp521r1`.
- XDH keys on `X25519` (Curve25519) and `X448` (Curve448).

A provider from another Java distribution or a third-party provider may have a different support list. Check the documentation of the exact JDK/provider being deployed.

## 5. Using `getInstance()` with the Default Provider

The following example generates an X25519 key pair, then uses `DHKEM` to encapsulate and decapsulate:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class DhKemExample {
    public static void main(String[] args) throws Exception {
        // Recipient generates a key pair and keeps the private key.
        KeyPairGenerator keyPairGenerator =
                KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = keyPairGenerator.generateKeyPair();

        // The same KEM object can be used to create both sides.
        KEM kem = KEM.getInstance("DHKEM");

        // Sender uses the public key to generate a shared secret and encapsulation.
        KEM.Encapsulator encapsulator =
                kem.newEncapsulator(recipientKeys.getPublic());
        KEM.Encapsulated encapsulated = encapsulator.encapsulate();
        SecretKey senderSecret = encapsulated.key();

        // Recipient uses the private key and encapsulation to recover the secret.
        KEM.Decapsulator decapsulator =
                kem.newDecapsulator(recipientKeys.getPrivate());
        SecretKey receiverSecret =
                decapsulator.decapsulate(encapsulated.encapsulation());

        boolean sameSecret = Arrays.equals(
                senderSecret.getEncoded(),
                receiverSecret.getEncoded()
        );

        System.out.println("Algorithm: " + kem.getAlgorithm());
        System.out.println("Encapsulator provider: "
                + encapsulator.providerName());
        System.out.println("Decapsulator provider: "
                + decapsulator.providerName());
        System.out.println("Same secret: " + sameSecret);
    }
}
~~~

Main steps:

1. `KeyPairGenerator.getInstance("X25519")` generates the recipient's key pair. This is a key generation API, independent of `KEM.getInstance()`.
2. `KEM.getInstance("DHKEM")` obtains the implementation of the KEM algorithm from an appropriate provider.
3. `newEncapsulator(publicKey)` validates the public key and creates the sender-side object.
4. `encapsulate()` generates the shared secret together with the encapsulation message.
5. `newDecapsulator(privateKey)` creates the recipient-side object.
6. `decapsulate(encapsulation)` recovers the matching shared secret.

The example compares two `SecretKey` objects to demonstrate that both sides obtain the same secret. In real applications, never print or log secrets; never transmit secrets as plain data, and pass them through an appropriate key derivation process.

## 6. At What Point Is the Provider Selected?

When calling `KEM.getInstance("DHKEM")` without specifying a provider, the application requests an implementation for the algorithm. However, the provider used for `Encapsulator` or `Decapsulator` can be decided when calling `newEncapsulator()` or `newDecapsulator()`.

Provider selection at these steps is based on:

- The public key or private key passed in.
- The optional `AlgorithmParameterSpec`, if the algorithm requires or uses one.
- The provider's support for the corresponding configuration.

Therefore, the same `KEM` object can create an encapsulator and a decapsulator from two different providers if no provider is locked in. You can inspect the actual provider via:

~~~java
String senderProvider = encapsulator.providerName();
String receiverProvider = decapsulator.providerName();
~~~

`KEM` objects are immutable and allow multiple concurrent calls to `newEncapsulator()`/`newDecapsulator()`. `Encapsulator` and `Decapsulator` objects are also immutable, and the API allows multiple concurrent calls to `encapsulate()` or `decapsulate()` on the same instance per the class contract.

## 7. When You Need to Specify a Particular Provider

If the system has explicit provider requirements, such as an accredited provider or mandatory operational configuration, specify the provider consistently on both sides:

~~~java
import java.security.Provider;
import java.security.Security;
import javax.crypto.KEM;

Provider provider = Security.getProvider("SunJCE");
if (provider == null) {
    throw new IllegalStateException("Required provider is unavailable");
}

KEM kem = KEM.getInstance("DHKEM", provider);
~~~

When using `kem` to create encapsulators and decapsulators, operations will be bound to the specified provider. If the provider does not support `DHKEM`, `getInstance()` throws `NoSuchAlgorithmException`.

You can also specify the provider name:

~~~java
KEM kem = KEM.getInstance("DHKEM", "SunJCE");
~~~

The name form is suitable when the provider is already registered. If the name does not exist, the method throws `NoSuchProviderException`; if the provider exists but does not support `DHKEM`, the method throws `NoSuchAlgorithmException`.

General-purpose applications should usually let JCA select the provider rather than hard-coding `SunJCE`. Specifying a particular provider can tie the application to a specific JDK distribution or security configuration while preventing another provider from supplying a more optimal implementation.

## 8. Distinguishing Errors When Obtaining an Instance from Errors When Creating an Encapsulator

The two stages can fail for different reasons:

| Stage | Common Error | Meaning |
|---|---|---|
| `KEM.getInstance("DHKEM")` | `NoSuchAlgorithmException` | No provider offers the requested KEM algorithm |
| `KEM.getInstance(algorithm, providerName)` | `NoSuchProviderException` | Provider name is not registered |
| `KEM.getInstance(algorithm, provider)` | `NoSuchAlgorithmException` | The selected provider does not support the algorithm |
| `newEncapsulator(publicKey)` | `InvalidKeyException` | Public key is invalid or unsupported by the provider |
| `newDecapsulator(privateKey)` | `InvalidKeyException` | Private key is invalid or unsupported by the provider |
| Creating encapsulator/decapsulator with spec | `InvalidAlgorithmParameterException` | Parameters are invalid or configuration requires a spec that was not supplied |
| Calling overload without spec when provider requires spec | `UnsupportedOperationException` | Provider does not support that abbreviated overload |

Do not handle every error by silently switching to another algorithm. If the required algorithm or provider is missing, report a clear configuration error so operators can select an approved provider/algorithm.

## 9. Supported Algorithms and Configurations in Java 21

For Java 21, the standard KEM name in Java Security Standard Algorithm Names is `DHKEM`. Oracle JDK 21 provides the `DHKEM` implementation in `SunJCE`, with the key/curve groups noted above.

Do not assume that an algorithm appearing in documentation for a newer JDK will be available in Java 21. The standard algorithm list and implementations change across JDK versions and providers. When upgrading the runtime or changing providers, re-verify both the algorithm name and the key/parameter configuration.

## 10. Security Notes When Using KEM

- Authenticate the recipient's public key per the application protocol; `getInstance()` does not verify the identity of the key owner.
- Protect private keys and never send private keys over the network.
- Transmit the encapsulation message intact to the recipient; the protocol must define framing, algorithm identifiers, and parameters.
- Do not treat KEM as a payload encryption mechanism; use KDF and AEAD according to a designed and evaluated protocol.
- Never write shared secrets, private keys, or sensitive data into logs.
- Do not select a provider solely because the algorithm name matches; check the provider's origin, configuration, and trustworthiness.
- Handle `NoSuchAlgorithmException`, `InvalidKeyException`, and `InvalidAlgorithmParameterException` at configuration/initialization boundaries, rather than masking them with unapproved fallbacks.

## 11. Checklist for Choosing a KEM Instance

- [ ] Identify the KEM algorithm name per Java Security Standard Algorithm Names.
- [ ] Confirm the Java 21 runtime and actual provider support that algorithm.
- [ ] Choose `getInstance(String)` if there is no requirement to pin a provider.
- [ ] Use a provider overload when deployment policy requires a specific provider.
- [ ] Verify the provider supports the key types, curves, and parameters to be passed in.
- [ ] Inspect `providerName()` on the encapsulator/decapsulator when verifying the actual provider is needed.
- [ ] Distinguish algorithm/provider-not-found errors from invalid key or parameter errors.
- [ ] Use KEM as part of a protocol with an appropriate KDF and AEAD.

`KEM.getInstance()` is the starting point for requesting a KEM implementation from a JCA provider. The right choice is not just the name `DHKEM`, but also the provider, key types, and parameters supported by that provider. Understanding these stages lets applications initialize KEM explicitly, handle errors at the right boundaries, and preserve compatibility between development environments and deployment runtimes.

## References

- [Oracle Java SE 21 API — KEM](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html)
- [Java SE 21 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html)
- [Oracle JDK 21 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/21/security/oracle-providers.html)
- [Oracle Java SE 21 API — KEMSpi](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEMSpi.html)
