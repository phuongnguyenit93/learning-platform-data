# Distinguishing the KEM API from the Quantum Resistance of the Chosen Algorithm

Java 21 standardizes the Key Encapsulation Mechanism (KEM) API via JEP 452. This API provides a unified interface for one party to generate a shared secret together with encapsulation data, while the other party uses the corresponding private key to recover the shared secret. However, using `javax.crypto.KEM` does not automatically make a connection quantum-resistant.

Quantum resistance depends on the specific KEM algorithm, parameter set, security provider implementation, and the protocol consuming the KEM output. For instance, DHKEM based on classical Diffie–Hellman such as X25519 is not resistant to a sufficiently powerful quantum computer; ML-KEM standardized in FIPS 203 is designed for quantum resistance. The Java API is only an abstraction layer for calling algorithms supplied by providers.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), three layers must be understood separately: Java's KEM API, the chosen KEM algorithm, and the data-protection protocol using the shared secret. Never infer post-quantum security merely from a program compiling or running successfully with `KEM`.

## What Role Does KEM Perform?

A Key Encapsulation Mechanism is a mechanism for establishing a shared secret through public keys. The sender uses the recipient's public key to produce:

- A shared secret that only the holder of the corresponding private key can recover under the KEM algorithm.
- A sequence of encapsulation data sent to the recipient.

The recipient uses its private key and the encapsulation data to decapsulate, obtaining the corresponding shared secret. Both parties can then use this secret as input to a KDF to derive symmetric encryption keys.

```text
Sender                                         Recipient
   |                                               |
   | <--------- Authenticated public key --------- |
   |                                               |
   | Encapsulate(public key)                       |
   |       |                                       |
   |       +--> Shared secret                      |
   |       +--> Encapsulation -------------------->|
   |                                               | Decapsulate(private key,
   |                                               |             encapsulation)
   |                                               +--> Shared secret
   |                                               |
   +------ Both parties derive keys from secret ---+
                          |
                          v
                   KDF + AEAD
```

KEM is not an application data encryption algorithm. It does not encrypt a file or HTTP body on its own, nor does it authenticate the sender's identity. In a complete system, KEM is normally one step in key establishment; KDF and AEAD handle key derivation and data protection.

## What Does the KEM API in Java 21 Provide?

The `javax.crypto.KEM` API was introduced in Java 21 so applications can work with multiple encapsulation mechanisms through a common model. Key components include:

| Component | Role |
| --- | --- |
| `KEM.getInstance(algorithm)` | Obtains a KEM implementation by algorithm name from a security provider |
| `KEM.newEncapsulator(publicKey)` | Creates an object that uses a public key to encapsulate |
| `KEM.Encapsulator.encapsulate()` | Generates encapsulation data and shared secret on the sender side |
| `KEM.Encapsulated` | Carries `SecretKey`, encapsulation data, and associated parameters |
| `KEM.newDecapsulator(privateKey)` | Creates an object that uses a private key to decapsulate |
| `KEM.Decapsulator.decapsulate(encapsulation)` | Recovers the shared secret on the recipient side |

`KEM` is a provider-based API. Java defines the calling contract, while providers supply algorithm implementations. `KEM.getInstance("...")` succeeds only if a provider has registered a service with the matching name. Thus, an algorithm name may compile in source code without necessarily being available on every runtime or every provider.

You can inspect the actual implementation after obtaining an instance:

```java
KEM kem = KEM.getInstance("DHKEM");

System.out.println("Algorithm: " + kem.getAlgorithm());
System.out.println("Provider: " + kem.getProvider().getName());
```

Recording the provider name and provider version in deployments helps control changes when upgrading the JDK or installing new providers. If security policy requires a specific provider, select the provider via an approved configuration rather than relying implicitly on global provider ordering.

## Classical KEM Example with DHKEM and X25519

The following example demonstrates the encapsulate/decapsulate flow on a provider supporting the `DHKEM` algorithm with X25519 keys:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class DhKemExample {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator keyPairGenerator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = keyPairGenerator.generateKeyPair();

        KEM kem = KEM.getInstance("DHKEM");

        // Sender side: use the recipient's public key.
        KEM.Encapsulated encapsulated = kem
                .newEncapsulator(recipientKeys.getPublic())
                .encapsulate();

        SecretKey senderSecret = encapsulated.key();
        byte[] encapsulation = encapsulated.encapsulation();

        // Send encapsulation to the recipient over an authenticated protocol.

        // Receiver side: use the corresponding private key to recover the secret.
        SecretKey recipientSecret = kem
                .newDecapsulator(recipientKeys.getPrivate())
                .decapsulate(encapsulation);

        // The two SecretKey objects represent the corresponding shared secret.
        // Never log secrets or private keys.
        System.out.println("Encapsulation bytes: " + encapsulation.length);
        System.out.println("KEM provider: " + kem.getProvider().getName());
    }
}
```

The example requires the runtime/provider to support both `DHKEM` and the corresponding X25519 key type; otherwise, getting the instance or creating the encapsulator will fail. The service name and supported key set must be confirmed on the actual provider.

`DHKEM` relies on Diffie–Hellman. When used with X25519, security rests on the elliptic-curve discrete logarithm problem, which is classical public-key cryptography. A sufficiently large quantum computer running Shor's algorithm can break this assumption. Therefore, the example above illustrates Java's KEM API, not a quantum-resistant KEM.

`senderSecret` and `recipientSecret` are `SecretKey` objects; key contents should not be printed to the console or logs. In real systems, use a protocol-prescribed KDF to derive AEAD keys, and manage nonces and associated data properly. Do not design custom ways to assemble secrets into encryption keys when a protocol defines the derivation procedure.

## The KEM API Does Not Decide Whether an Algorithm Is Quantum-Resistant

The KEM API describes the invocation pattern, not a single algorithm. The exact same sequence of `newEncapsulator()`, `encapsulate()`, and `decapsulate()` calls can be backed by provider algorithm families with vastly different security assumptions.

| Algorithm / Family | Cryptographic Basis | Quantum-Resistant? | Notes |
| --- | --- | --- | --- |
| DHKEM with X25519 or classical elliptic curves | Diffie–Hellman on elliptic-curve groups | No | Suitable for classical security models, not a post-quantum KEM |
| DHKEM with other classical Diffie–Hellman groups | Discrete logarithm problem or classical variants | No | Changing groups or increasing classical key sizes does not make it PQC |
| ML-KEM-512 | Module-lattice, FIPS 203 standard | Yes, designed for post-quantum goals | Lowest parameter level among the three standardized ML-KEM sets |
| ML-KEM-768 | Module-lattice, FIPS 203 standard | Yes, designed for post-quantum goals | Commonly considered for balanced protection; must follow policy and deployment review |
| ML-KEM-1024 | Module-lattice, FIPS 203 standard | Yes, designed for post-quantum goals | Larger parameter set; different data sizes and computational cost |

ML-KEM is the standardized name of the algorithm previously widely known through the CRYSTALS-Kyber family. FIPS 203 defines three parameter sets: ML-KEM-512, ML-KEM-768, and ML-KEM-1024. Quantum resistance comes from the mathematical structure and security analysis of the algorithm and parameter set, not from the Java interface.

Never label an algorithm as "absolutely quantum-safe." Post-quantum algorithms are designed to withstand known attacks, including adversaries with capable quantum computers; evaluation remains subject to cryptographic research, implementations, parameters, and standard updates.

## Is ML-KEM Available in Java 21?

Java 21 provides the KEM API via JEP 452, but having the API does not mean every KEM algorithm is implemented in every JDK 21 provider. ML-KEM was standardized in FIPS 203 after Java 21's release. Therefore, you cannot assume an arbitrary Java 21 installation already contains an ML-KEM service in its default provider.

If an application needs ML-KEM on Java 21, verify whether installed and configured providers register a matching implementation. A provider may use service names or parameter set configurations per its own documentation. The lookup example below only succeeds when an installed provider has registered the requested name:

```java
import javax.crypto.KEM;

// Only works if an installed provider registers a service named ML-KEM.
KEM kem = KEM.getInstance("ML-KEM");
System.out.println(kem.getProvider().getName());
```

This snippet illustrates service lookup; it does not prove ML-KEM is present in every JDK 21. Some providers may require specifying ML-KEM-768 or selecting variants via specific names/parameter specs. Follow the exact provider documentation, check Java 21 compatibility, and test interoperability before deployment.

Never simply swap `"DHKEM"` for `"ML-KEM"` and assume the system has transitioned to post-quantum security. You must verify the algorithm executed by the provider, parameter sets, public key, private key, encapsulation formats, and communication compatibility between both ends.

## How Important Are Parameter Sets?

Even when two implementations are both called ML-KEM, the application must agree on the parameter set. FIPS 203 defines three choices:

| Parameter Set | Corresponding NIST Security Category | Considerations |
| --- | --- | --- |
| ML-KEM-512 | Category 1 | Smaller size and lower cost; select only when permitted by policy and risk analysis |
| ML-KEM-768 | Category 3 | Balanced level often evaluated for many general-purpose systems |
| ML-KEM-1024 | Category 5 | Higher category, accompanied by larger data and computational cost |

Category is a NIST security strength classification, not a symmetric key bit count. You cannot directly compare the number 768 with an AES-768 key or deduce ciphertext sizes from the parameter set name. Consult the size tables and requirements in FIPS 203 and provider documentation.

Both communicating endpoints must agree on the algorithm, parameter set, encoding, and key derivation method. If one side uses ML-KEM-768 and the other uses ML-KEM-1024, they cannot automatically decapsulate each other's data merely because both call the `KEM` API.

## KEM Does Not Replace Authentication and Security Protocols

KEM solves establishing a shared secret, but by itself does not verify that a public key belongs to the right recipient. If an attacker replaces a public key in transit with their own, the sender can encapsulate to the forged key and establish a secret with the attacker.

Therefore, a public key used for KEM must be authenticated by an appropriate mechanism, such as digital certificates, digital signatures, pinning, or a protocol that establishes peer identity. Signature algorithms must also be considered: if the system needs end-to-end quantum resistance, replacing only the KEM while keeping classical signatures can leave a post-quantum weakness.

Once a shared secret is obtained, the protocol typically needs to:

1. Derive keys using a properly designed KDF, binding required context and transcript.
2. Use AEAD such as AES-GCM or ChaCha20-Poly1305 to protect data, with unique nonces per algorithm requirements.
3. Authenticate identities and bind public keys, parameters, and protocol versions into the handshake.
4. Handle decapsulation errors, replay, downgrades, and parameter changes consistently.
5. Manage private key lifecycles, backups, rotation, access controls, and secure key deletion.

Do not assemble KEM, KDF, and AEAD into a new protocol without cryptographic expertise and independent review. Prefer standardized protocols, audited libraries, and organization-approved configurations.

## Hybrid KEM During Transition Periods

Some systems may need to combine classical and post-quantum mechanisms during a transition period to guard against implementation risks or maintain compatibility with older peers. This is commonly referred to as hybrid key establishment.

Combining them should not be done by concatenating two shared secrets using an ad-hoc rule. The protocol must explicitly define secret combination, domain separation, transcript binding, message formatting, and algorithm negotiation. If a standardized protocol supports hybrid KEM or hybrid key exchange, adhere strictly to its specification and deployment profile.

Java's `KEM` API provides primitives for invoking a KEM; it does not define hybrid policies, algorithm negotiation, peer authentication, or wire protocols. Those responsibilities belong to higher-level protocols and libraries.

## How to Verify Which Algorithm Is Actually Being Used

In deployment, inspect not only the source code, but also the runtime configuration:

- Record `kem.getAlgorithm()` and `kem.getProvider()` after instantiating.
- Check provider version, distribution source, and security update policy.
- Confirm the actual selected parameter set rather than relying on class names or default assumptions.
- Verify algorithm support on both the encapsulation and decapsulation sides.
- Test interoperability against an independent implementation or real peer.
- Check key/encapsulation sizes, performance, invalid input handling, and side-channel considerations per provider documentation.
- Ensure private keys and shared secrets never appear in logs, exception messages, or telemetry.

Calling `KEM.getInstance()` successfully only confirms that a provider has a service by that name. It does not prove the algorithm provides post-quantum protection, is properly configured, or complies with the system's cryptographic policy.

## Process for Choosing a KEM for Java 21 Applications

1. **Define the security goal.** Does the system only need protection under classical assumptions, or must it resist quantum-capable adversaries over the data's lifetime?
2. **Choose the algorithm and parameter set.** Distinguish classical DHKEM from ML-KEM per FIPS 203; select parameter sets according to security policy and performance.
3. **Verify the provider.** Confirm the provider implements the algorithm, service name, parameters, key format, and Java 21 compatibility.
4. **Use the KEM API in its proper role.** Public key to encapsulate; corresponding private key to decapsulate; transmit encapsulation over an authenticated protocol.
5. **Authenticate public keys and peers.** Never let KEM become an unauthenticated key exchange point.
6. **Use a complete protocol.** Derive keys with a KDF and protect payloads with AEAD; prefer vetted standards/protocols.
7. **Test interoperability and operations.** Measure data sizes, latency, decapsulation errors, rotation capability, and cross-provider compatibility.
8. **Record cryptographic configuration.** Log algorithm, parameter set, provider, and version for auditability and controlled upgrades.

Java 21's KEM API allows applications to call encapsulation mechanisms through a uniform interface. Quantum resistance is determined by the algorithm and parameter set executed by the provider. DHKEM with X25519 remains a classical mechanism; ML-KEM per FIPS 203 is designed for post-quantum environments, but must actually be supplied and configured. Evaluate authentication, KDF, AEAD, and the surrounding protocol before concluding a system is ready for post-quantum cryptography.
