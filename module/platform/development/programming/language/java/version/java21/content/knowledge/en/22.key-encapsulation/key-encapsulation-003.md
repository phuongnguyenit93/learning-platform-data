# `javax.crypto.KEM` and the Security Provider Selection Model

## Objectives

Java 21 adds the `javax.crypto.KEM` API to perform **Key Encapsulation Mechanism (KEM)** operations through the Java Cryptography Architecture (JCA). KEM allows a sender to use the recipient's public key to generate a shared secret and an encapsulation message. The recipient uses the corresponding private key along with that message to recover the same shared secret.

The `KEM` API is the standard interface layer; the specific algorithm implementation is supplied by a security provider. Therefore, calling `KEM.getInstance("DHKEM")` only selects the algorithm name. Whether an encapsulator or decapsulator can be created also depends on the provider, key type, parameters, and runtime configuration.

This lesson presents the encapsulation/decapsulation flow, API data types, how providers are selected and inspected, algorithm support limits on Java 21, and security requirements when bringing KEM into a real-world protocol.

## 1. What Problem Does KEM Solve?

KEM is a mechanism for establishing a shared secret key based on public-key cryptography. The sender does not need to know the secret key in advance; they only need the recipient's authenticated public key.

The basic workflow involves two parties:

1. The recipient generates a key pair and publishes the public key over a trusted channel. The private key is kept secret.
2. The sender uses the public key to encapsulate, producing a shared secret and an encapsulation message.
3. The sender transmits the encapsulation message to the recipient. This message is not the shared secret.
4. The recipient uses their private key and the encapsulation message to decapsulate, recovering the same shared secret.
5. Both parties feed the shared secret into a key derivation function (KDF) to generate symmetric keys for data encryption.

```mermaid
sequenceDiagram
    participant R as Recipient
    participant S as Sender
    R->>R: Generate key pair
    R-->>S: Provide authenticated public key
    S->>S: KEM.newEncapsulator(publicKey)
    S->>S: encapsulate()
    Note over S: Obtain shared secret and encapsulation message
    S-->>R: Send encapsulation message
    R->>R: KEM.newDecapsulator(privateKey)
    R->>R: decapsulate(message)
    Note over R: Recover the same shared secret
    Note over S,R: Both parties use KDF to derive symmetric keys
```

KEM is not an API for directly encrypting an arbitrary payload. The encapsulation message carries the data needed for the recipient to recover the shared secret; application data is encrypted in a subsequent step using a symmetric algorithm such as AES-GCM or ChaCha20-Poly1305.

## 2. Distinguishing KEM from Key Agreement and Encryption

These mechanisms are related, but have different contracts:

| Mechanism | Role | Primary Output |
|---|---|---|
| KEM | Sender encapsulates for the recipient's public key; recipient decapsulates using private key | Shared secret and encapsulation message |
| Key agreement, e.g., ECDH | Both parties execute key agreement steps based on each party's private/public key material | Shared secret from the key agreement computation |
| Public-key encryption | Encrypts plaintext with a public key and decrypts ciphertext with a private key | Recovered plaintext |
| Symmetric encryption | Uses the same secret key to encrypt and decrypt data | Ciphertext and plaintext |

KEM is typically used to establish a symmetric key, which is then used to protect data of arbitrary size. The KEM API does not itself provide the entire key-exchange protocol, identity authentication, key derivation, and data encryption.

## 3. Core Components of `javax.crypto.KEM`

Java 21 provides the following primary types in the `javax.crypto` package:

| Type | Role |
|---|---|
| `KEM` | Factory and entry point for creating encapsulators/decapsulators for a KEM algorithm |
| `KEM.Encapsulator` | Performs encapsulation on the sender side |
| `KEM.Decapsulator` | Performs decapsulation on the recipient side |
| `KEM.Encapsulated` | Holds the shared secret, encapsulation message, and optional parameters |
| `KEMSpi` | Service Provider Interface for providers to implement KEM algorithms |

Important methods:

| API | Purpose |
|---|---|
| `KEM.getInstance(algorithm)` | Finds a provider supporting the requested algorithm |
| `KEM.getInstance(algorithm, provider)` | Creates a KEM from a specific provider |
| `newEncapsulator(publicKey)` | Creates an encapsulator for the recipient's public key |
| `newDecapsulator(privateKey)` | Creates a decapsulator for the recipient's private key |
| `encapsulate()` | Generates a shared secret and encapsulation message |
| `decapsulate(encapsulation)` | Recovers the shared secret from the message |
| `providerName()` | Reports the actual provider of the encapsulator or decapsulator |

`KEM`, `KEM.Encapsulator`, and `KEM.Decapsulator` are immutable objects by API contract. Multiple concurrent calls to create encapsulators/decapsulators or to encapsulate/decapsulate can be made on the same instance as specified by the API.

## 4. Complete Example with DHKEM and X25519

Java 21 can use the `DHKEM` algorithm. The example below generates an X25519 key pair for the recipient, then simulates the sender encapsulating and the recipient decapsulating:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;

import javax.crypto.KEM;
import javax.crypto.SecretKey;

class DhkemRoundTripExample {
    public static void main(String[] args) throws Exception {
        // Recipient generates a key pair and keeps the private key secret.
        KeyPairGenerator keyPairGenerator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = keyPairGenerator.generateKeyPair();

        // Sender only needs the recipient's authenticated public key.
        KEM kem = KEM.getInstance("DHKEM");
        KEM.Encapsulator encapsulator = kem.newEncapsulator(recipientKeys.getPublic());
        KEM.Encapsulated result = encapsulator.encapsulate();

        SecretKey senderSecret = result.key();
        byte[] encapsulationMessage = result.encapsulation();

        // Transmit only the encapsulation message to the recipient, not the shared secret.
        KEM.Decapsulator decapsulator = kem.newDecapsulator(recipientKeys.getPrivate());
        SecretKey receiverSecret = decapsulator.decapsulate(encapsulationMessage);

        System.out.println("Encapsulator provider: " + encapsulator.providerName());
        System.out.println("Decapsulator provider: " + decapsulator.providerName());

        // Byte comparison is solely for demonstration with a software provider that has exportable keys.
        // Production code should not require exporting the shared secret unnecessarily.
        byte[] senderBytes = senderSecret.getEncoded();
        byte[] receiverBytes = receiverSecret.getEncoded();
        if (senderBytes == null || receiverBytes == null) {
            throw new IllegalStateException("Provider does not allow exporting the shared secret");
        }

        try {
            System.out.println("Shared secrets match: "
                    + MessageDigest.isEqual(senderBytes, receiverBytes));
        } finally {
            Arrays.fill(senderBytes, (byte) 0);
            Arrays.fill(receiverBytes, (byte) 0);
        }
    }
}
```

In the example:

- `KeyPairGenerator.getInstance("X25519")` generates the recipient's key pair. The private key is not sent to the sender.
- `KEM.getInstance("DHKEM")` requests a provider implementing the DHKEM algorithm.
- `newEncapsulator(recipientKeys.getPublic())` creates the sender-side object.
- `encapsulate()` returns `KEM.Encapsulated`, containing the shared secret and encapsulation message.
- `newDecapsulator(recipientKeys.getPrivate())` creates the recipient-side object.
- `decapsulate(encapsulationMessage)` recovers the corresponding shared secret.

This is a single-process example illustrating both sides. Real-world applications must transmit the public key over an authenticated channel and send the encapsulation message using a clearly specified protocol format. Never send the shared secret over the network.

`SecretKey.getEncoded()` can return `null` if the provider does not allow exporting key material, such as when the key is managed by hardware or an HSM. The byte comparison above is only for demos with software providers; production code should pass the `SecretKey` to a KDF or cryptographic service that can use the key object without exporting bytes.

## 5. Contents of `KEM.Encapsulated`

`encapsulate()` returns a `KEM.Encapsulated` with three components:

| Component | Method | Meaning |
|---|---|---|
| Shared secret | `key()` | `SecretKey` containing the secret recovered by both parties |
| Encapsulation message | `encapsulation()` | Byte array sent to the recipient to decapsulate; sometimes called ciphertext |
| Optional parameters | `params()` | Byte array containing additional parameters if required by the algorithm/provider |

The encapsulation message is not a secret key. It is designed to be transmitted to the recipient. Conversely, the value returned by `key()` is sensitive key material and must be protected like a secret key.

For algorithms that do not require additional parameters, `params()` may be `null`. If a provider/algorithm uses `AlgorithmParameterSpec` and parameters must be sent to the receiver, the application must transmit `params()` in the protocol message and restore the matching `AlgorithmParameterSpec` before calling `newDecapsulator(privateKey, spec)`.

The byte arrays returned by `encapsulation()` and `params()` are fresh copies per the API contract. When packaging messages for network transmission, use explicit framing or length prefixes, a protocol version, an algorithm identifier, and an appropriate key identifier. Do not concatenate byte arrays without defining how the receiver splits them.

## 6. KEM Algorithms and Scope of Support in Java 21

Algorithm names are part of Java Security Standard Algorithm Names. However, a standard name does not mean every provider or every JDK implements it.

In the Java 21 standard algorithm names specification, `DHKEM` is the listed KEM name. Oracle JDK 21 notes that `SunJCE` provides `DHKEM`; this implementation accepts:

- EC keys on the curves `secp256r1`, `secp384r1`, and `secp521r1`.
- XDH keys on `Curve25519` and `Curve448`, commonly used under the key algorithm names `X25519` and `X448`.

Specific support depends on the JDK distribution, update release, and installed providers. Another JDK or third-party provider may support additional algorithms, key types, or parameters.

ML-KEM per FIPS 203 is a modern post-quantum algorithm, but is not listed as a default KEM algorithm in Java 21's standard algorithm names documentation or Oracle JDK 21's SunJCE list. Newer runtimes/providers may add ML-KEM. When an application must run on Java 21, verify the actual provider instead of assuming `KEM.getInstance("ML-KEM")` always works.

| Case | How to Evaluate |
|---|---|
| Java 21 with Oracle JDK and SunJCE | Supports DHKEM per provider documentation; verify supported key types |
| Java 21 with another JDK distribution | Check the provider and algorithm list of that distribution |
| Java 21 with a third-party provider | Verify algorithm, key type, parameter spec, and interoperability |
| Newer runtime with ML-KEM | Verify JDK/provider version and supported parameter sets |

Do not select an algorithm by name alone. Cross-check standards, security requirements, key types, interoperability between both sides, and system deployment policies.

## 7. The Provider Selection Model in JCA

JCA separates cryptographic APIs from implementations. The application calls the `KEM` API; providers register implementations of one or more KEM algorithms. A provider is selected according to the registered provider list and its ability to support the specific request.

With the call:

```java
KEM kem = KEM.getInstance("DHKEM");
```

the application requests an implementation of the `DHKEM` algorithm without specifying a provider. This is usually the right choice for general-purpose applications because the runtime can select a suitable provider in the current environment.

A notable aspect of `KEM`: if no provider is specified when calling `getInstance()`, the provider chosen for `newEncapsulator()` and `newDecapsulator()` may differ. Implementation selection continues based on the public/private key and `AlgorithmParameterSpec` passed to those methods.

Therefore, the `KEM` instance does not always uniquely indicate the final provider. Inspect:

- `KEM.Encapsulator.providerName()` after creating the encapsulator.
- `KEM.Decapsulator.providerName()` after creating the decapsulator.

This is especially important when the application runs in environments with multiple providers, HSMs, PKCS#11, or custom providers.

## 8. Checking Which Provider Supplies the Algorithm

You can iterate through registered providers and check for a `KEM` service for the desired algorithm:

```java
import java.security.Provider;
import java.security.Security;

class KemProviderDiscovery {
    public static void main(String[] args) {
        String algorithm = "DHKEM";

        for (Provider provider : Security.getProviders()) {
            Provider.Service service = provider.getService("KEM", algorithm);
            if (service != null) {
                System.out.println("Provider: " + provider.getName());
                System.out.println("Service: " + service.getType()
                        + "." + service.getAlgorithm());
                System.out.println("Implementation: " + service.getClassName());
            }
        }
    }
}
```

This snippet helps observe which providers have registered the corresponding service. However, finding a service does not guarantee the provider accepts every public/private key or every `AlgorithmParameterSpec`. The real check is creating an encapsulator/decapsulator with the application's actual keys and parameters.

Do not only check `KEM.getInstance()` and conclude the entire flow will succeed. `newEncapsulator()` can fail if a key is invalid or the provider does not support that key type; `newDecapsulator()` also requires a compatible key.

## 9. When to Specify a Provider Explicitly

You can request a specific provider using the overloads accepting a `Provider` or provider name:

```java
import java.security.Provider;
import java.security.Security;

import javax.crypto.KEM;

class ExplicitKemProvider {
    static KEM createDHKEM() throws Exception {
        Provider provider = Security.getProvider("SunJCE");
        if (provider == null) {
            throw new IllegalStateException("SunJCE is not present in this runtime");
        }

        return KEM.getInstance("DHKEM", provider);
    }
}
```

Specifying a provider explicitly is appropriate when there is a clear requirement such as:

- Compliance policies requiring an approved implementation.
- Keys residing in an HSM or specific PKCS#11 device.
- Systems needing strict control over provider implementation and behavior in a fixed deployment environment.
- Interoperability testing needing to lock down exact implementations to reproduce results.

For general-purpose applications, do not hard-code a provider name unless required. Locking to `SunJCE` or a specific provider reduces portability and can prevent the runtime from choosing another implementation, such as a hardware-backed provider or OS-optimized provider.

If using the overload accepting a `String` provider name, the provider name must be registered in the security provider list; otherwise, the method can throw `NoSuchProviderException`. If the provider exists but does not support the algorithm, the call can throw `NoSuchAlgorithmException`.

## 10. Providers Can Differ Between KEM, Key Generation, and KDF

A KEM workflow can involve multiple cryptographic engines:

- `KeyPairGenerator` generates public/private keys.
- `KEM` performs encapsulation/decapsulation.
- KDF derives keys from the shared secret.
- `Cipher` performs data encryption/decryption.

Each engine can be supplied by a different provider. For instance, in Oracle JDK 21, `X25519` key pair generation is provided by `SunEC`, while `DHKEM` is provided by `SunJCE`. This is normal in the JCA model.

Do not assume that specifying a provider for `KEM` automatically specifies the provider for `KeyPairGenerator`, `Mac`, `Cipher`, or other engines. If deployment policy requires a specific cryptographic provider throughout, configure and verify each relevant engine under that policy.

## 11. `KEMSpi` and Provider Responsibilities

`KEMSpi` is the SPI interface that security providers implement to supply a KEM algorithm. A provider registers a `KEM` service type with an algorithm name so JCA can locate the implementation via `KEM.getInstance()`.

The SPI provides internal factory hooks for creating encapsulators/decapsulators based on:

- A public key or private key.
- An optional `AlgorithmParameterSpec`.
- A `SecureRandom` used during encapsulation.

The provider must validate keys and parameters, implement the algorithm per specification, and return SPI objects with consistent secret/encapsulation sizes for the corresponding configuration. If additional parameters need to be transmitted to the receiver, the provider can supply an `AlgorithmParameters` with the same algorithm name to serialize/restore parameters.

Typical applications do not need to implement `KEMSpi`. Only provider authors or teams integrating HSMs/cryptographic modules need to work directly with this SPI. For business applications, use the `KEM` API rather than depending on provider-specific implementation classes.

## 12. Keys, Randomness, and Parameters Must Be Compatible

KEM requires the right public key on the encapsulation side and the corresponding private key on the decapsulation side. If the two sides use keys from different key pairs or different algorithm configurations, decapsulation will fail or will not produce the expected secret per specification.

`newEncapsulator()` has an overload accepting `SecureRandom`. If `null` is passed, the implementation uses its default source of randomness. For normal applications, using the provider/JDK-managed default source is sufficient; if explicit control over randomness is required, pass an appropriate, vetted `SecureRandom`.

Some algorithms may require an `AlgorithmParameterSpec`. In that case:

- The sender passes the spec to `newEncapsulator(publicKey, spec, secureRandom)`.
- If needed, parameters are serialized into `KEM.Encapsulated.params()`.
- The recipient restores the corresponding spec and passes it to `newDecapsulator(privateKey, spec)`.

Do not construct different parameters on the two sides or ignore `params()` if the algorithm requires them. Use the same algorithm, parameter set, key format, and protocol identifier per the exchange specification.

## 13. Error Handling and Compatibility Checks

Common errors arise at several stages:

| Stage | Exception or Issue | Common Cause |
|---|---|---|
| `KEM.getInstance()` | `NoSuchAlgorithmException` | No provider supports the algorithm name |
| `KEM.getInstance(algorithm, providerName)` | `NoSuchProviderException` | Provider name is not registered |
| `newEncapsulator()` | `InvalidKeyException` | Public key is null, wrong type, or invalid |
| `newEncapsulator()` | `InvalidAlgorithmParameterException` | Parameter spec is wrong or unsupported |
| `newDecapsulator()` | `InvalidKeyException` | Private key is unsuitable |
| `encapsulate()` | Specific runtime/provider error | Provider cannot execute the chosen configuration |
| `decapsulate()` | `DecapsulateException` | Encapsulation message has wrong size or is invalid |
| Both sides produce different secrets | Protocol/configuration error | Mismatched keys, algorithms, parameters, or incompatible provider implementations |

During implementation, verify step by step: algorithm name, provider service, key algorithm, key pair, parameter spec, encapsulation size, and the actual provider of the encapsulator/decapsulator. Logging provider names and algorithms can be helpful; never log private keys, shared secrets, or sensitive data.

## 14. From Shared Secret to Data Encryption

The result of `KEM.Encapsulated.key()` and `KEM.Decapsulator.decapsulate()` is typically a `SecretKey` with the algorithm name `Generic`. By API contract, this key is normally used as input keying material for a KDF.

A complete protocol typically performs:

1. Encapsulate/decapsulate to establish the same shared secret.
2. Use a standardized, properly configured KDF to derive one or more keys bound to the protocol context.
3. Use AEAD such as AES-GCM or ChaCha20-Poly1305 to encrypt the payload.
4. Manage nonce/IV, associated data, protocol version, and key identifier per specification.

Do not use the raw shared secret directly as a data encryption key if the protocol requires a KDF. Also do not slice bytes or concatenate key components in an unspecified manner. The `encapsulate(from, to, algorithm)` and `decapsulate(encapsulation, from, to, algorithm)` overloads can create a `SecretKey` from a slice of the shared secret, but providers are not required to support every combination; this is not a reason to bypass the protocol's KDF requirements.

KEM also does not automatically authenticate the sender's identity. The recipient's public key must be authenticated; if sender authentication is needed, digital signatures or a protocol designed to provide authentication are required. Do not compose KEM, KDF, and AEAD into a custom protocol without expert cryptographic review. If a complete hybrid public-key encryption protocol is needed, evaluate a standard such as HPKE and a compliant implementation instead of treating `javax.crypto.KEM` as HPKE.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking KEM encrypts payloads directly | Misuses the role of the encapsulation message | Use KEM to establish a secret, then KDF and AEAD to protect the payload |
| Sending the shared secret over the network | Defeats the security goal of KEM | Send only the encapsulation message and required protocol parameters |
| Not authenticating the recipient's public key | Risk of establishing a secret with an attacker's key | Authenticate the public key via certificate, pinning, or trusted channel |
| Thinking KEM authenticates the sender automatically | No guarantee of sender identity | Use a protocol with authentication or appropriate signatures |
| Unnecessary hard-coding of provider | Reduces portability and ability to use hardware providers | Let JCA choose the default provider unless explicitly required |
| Checking only `KEM.getInstance()` | Misses unsupported key types/parameters | Test creating encapsulator/decapsulator with actual keys |
| Assuming the KEM object's provider is always a single provider | Ignores implementation selection by key/parameters | Check `providerName()` on both sides |
| Assuming every JDK 21 supports ML-KEM | Encounters `NoSuchAlgorithmException` on runtimes without a suitable provider | Check provider and deployment version before selecting an algorithm |
| Logging `SecretKey.getEncoded()` or encapsulation with secret data | Risk of leaking key material | Never log secrets; protect private keys and manage key lifecycle |

## 16. `javax.crypto.KEM` Deployment Checklist

Before deploying KEM to production, verify:

1. Is the KEM algorithm chosen according to standards and the system's security policy?
2. Do the Java 21 runtime and deployment provider support the required algorithm, key type, and parameter set?
3. Is the recipient's public key authenticated and is the private key properly protected?
4. Do both sides share the same algorithm identifier, key format, parameters, and protocol version?
5. Do the encapsulation message and optional parameters have a clear transmission format?
6. Have you recorded the actual provider via `providerName()` and verified the deployment policy?
7. Is the shared secret passed through an appropriate KDF before being used for AEAD?
8. Are nonces, associated data, authentication, and key lifecycle handled according to the protocol?
9. Do you avoid exporting or logging the shared secret/private key?
10. Have you tested interoperability between the exact providers/JDKs that both ends will use?

## References

- [Java SE 21 API: `javax.crypto.KEM`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html)
- [Java SE 21 API: `KEM.Encapsulated`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulated.html)
- [Java SE 21 API: `KEM.Encapsulator`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulator.html)
- [Java SE 21 API: `KEM.Decapsulator`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Decapsulator.html)
- [Java Security Standard Algorithm Names — Java 21](https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html)
- [JDK Providers Documentation — Java 21](https://docs.oracle.com/en/java/javase/21/security/oracle-providers.html)

## Conclusion

`javax.crypto.KEM` in Java 21 provides a standard API for encapsulating and decapsulating shared secrets, while algorithm implementations are provided by JCA security providers. `KEM.getInstance()` selects the algorithm; the actual provider for the encapsulator and decapsulator can be determined by the keys and parameters, so `providerName()` should be inspected on both sides. On Oracle JDK 21, `SunJCE` supports DHKEM with key types published in the provider documentation; other algorithms such as ML-KEM must be verified against the specific runtime/provider. In real-world protocols, authenticate public keys, transmit encapsulation messages safely, use KDF and AEAD to protect payloads, and do not treat KEM as a complete authentication or data-encryption protocol.
