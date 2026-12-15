# KEM

When two systems need to exchange confidential data over an untrusted network, they must establish a symmetric key that an eavesdropper cannot compute. A **KEM (Key Encapsulation Mechanism)** is a mechanism that uses the recipient's public key to generate a shared secret and an *encapsulation* data payload. The recipient uses the corresponding private key together with the encapsulation to recover that same secret.

A KEM is typically the first component of hybrid encryption: the KEM establishes a secret, and the system then uses a key derived from that secret to encrypt data with an authenticated symmetric algorithm such as AES-GCM or ChaCha20-Poly1305. A KEM does not directly encrypt arbitrary messages, nor does it inherently authenticate the sender's identity. A secure design must combine KEM with a KDF, AEAD, public key verification, and key management procedures.

In the Java Cryptography Architecture (JCA/JCE), the `javax.crypto.KEM` API was standardized starting in Java 21. This API enables applications to request a provider to execute encapsulation and decapsulation without implementing the algorithm's cryptographic mathematics manually.

## 1. What Problem Does a KEM Solve?

Suppose a service needs to send data to a receiving server. The server holds a KEM key pair consisting of a public key and a private key. The public key can be distributed to senders; the private key is kept secret on the server.

If the sender simply encrypts data using a public key, it needs a public-key encryption algorithm capable of encrypting data directly. A KEM solves a narrower task: the sender uses the public key to generate a random secret and an encapsulation; the recipient uses the private key to recover the matching secret. Both parties then derive symmetric keys from this secret.

KEM fits the hybrid encryption model because:

- Public-key cryptography establishes a secret without requiring a pre-shared secret key.
- Symmetric cryptography processes large volumes of data efficiently.
- Symmetric keys are generated separately per session or message, limiting blast radius if a key is compromised.
- The mechanism can be standardized and swapped according to the KEM algorithms supported by providers.

## 2. Encapsulation and Decapsulation

A KEM has two primary operations:

1. **Encapsulation:** the sender takes the recipient's public key, generates a shared secret, and produces encapsulation data. The result includes the derived secret/key and the encapsulation payload to send to the recipient.
2. **Decapsulation:** the recipient uses their private key along with the encapsulation payload to reproduce the same secret/key as the sender.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Recipient
    Note over S,R: Sender already has the recipient's KEM public key
    S->>S: Encapsulate(public key)
    S->>S: Obtain shared secret and encapsulation
    S->>S: Derive AEAD key
    S->>R: Send encapsulation, nonce, and ciphertext
    R->>R: Decapsulate(private key, encapsulation)
    R->>R: Derive same AEAD key
    R->>R: AEAD decrypt and verify tag
```

Both parties must use the exact same algorithm, parameters, key derivation method, and protocol context. Changing any of these components without synchronized updates can prevent the two sides from deriving the same key or decrypting the data.

The encapsulation payload is not a secret key. It is the data needed by the recipient to reconstruct the secret. In Diffie-Hellman-based KEMs, this payload typically contains ephemeral public key information or algorithm-equivalent data. An eavesdropper can observe the encapsulation, but must not be able to deduce the secret when the algorithm and keys are used properly.

## 3. How Does a KEM Differ from Key Agreement and Public-Key Encryption?

These mechanisms are related but have different usage models:

| Mechanism | Primary Inputs | Output | Common Usage |
|---|---|---|---|
| Key agreement, e.g., ECDH | Each party's private key and the other party's public key | Shared secret | Both parties contribute private keys to establishing the secret |
| KEM | Recipient's public key on the encapsulator side; recipient's private key on the decapsulator side | Shared secret and encapsulation data | Sender establishes a secret for the recipient without needing a long-term private key of its own |
| Public-key encryption, e.g., RSA-OAEP | Public key to encrypt; private key to decrypt | Encrypted and recovered plaintext | Direct encryption of small data or a random symmetric key |

Some KEMs are constructed from Diffie-Hellman operations and are mathematically related to key agreement, yet a KEM standardizes the interface around the encapsulate/decapsulate pair. Applications should not substitute a KEM by calling ECDH and manually assembling payloads when a protocol mandates a specific standard KEM.

A KEM also differs from encrypting large data directly with RSA. In hybrid architectures, the KEM establishes the key; AEAD encrypts the data. This separation aligns with modern protocols and avoids plaintext size limitations of public-key algorithms.

## 4. KEM in the Java Cryptography Architecture

The `javax.crypto.KEM` API was introduced in Java 21. It is a JCE API that obtains implementations from providers via `getInstance()`, similar to `Cipher`, `Mac`, or `KeyAgreement`.

Key types include:

| Component | Role |
|---|---|
| `KEM` | Object representing a provider-supplied KEM implementation |
| `KEM.Encapsulator` | Creates an encapsulation using the recipient's public key |
| `KEM.Decapsulator` | Recovers the key from an encapsulation using the recipient's private key |
| `KEM.Encapsulated` | Encapsulation result, containing the key, encapsulation bytes, and associated parameters |
| `KEM.getInstance()` | Selects the KEM algorithm and provider |
| `newEncapsulator()` | Creates an object that performs encapsulation |
| `newDecapsulator()` | Creates an object that performs decapsulation |

Initialization example:

```java
KEM kem = KEM.getInstance("DHKEM");
System.out.println(kem.getAlgorithm());
KEM.Encapsulator encapsulator = kem.newEncapsulator(recipientPublicKey);
System.out.println(encapsulator.providerName());
```

Supported algorithm names depend on the provider and JDK version. `DHKEM` is a Diffie-Hellman-based KEM algorithm name supported by providers per corresponding configuration. Do not assume every JDK or provider offers the same list of algorithms, curves, or parameter sets.

If no provider is specified in `KEM.getInstance()`, the provider chosen for the encapsulator and decapsulator may differ depending on the passed keys and parameters. The actual provider can be inspected via `providerName()` on each object. Applications can explicitly specify a provider if architecture requires:

```java
KEM kem = KEM.getInstance("DHKEM", provider);
```

In real deployments, verify which providers are permitted and handle `NoSuchAlgorithmException` or initialization errors when an algorithm is unavailable.

## 5. Encapsulation and Decapsulation Example in Java 21+

The snippet below illustrates the basic flow with `DHKEM`. `recipientPublicKey` and `recipientPrivateKey` form a key pair compatible with the chosen algorithm and provider. In the example, both sides ask the API to produce a 128-bit AES key from the same slice of the KEM secret.

```java
import java.security.PrivateKey;
import java.security.PublicKey;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public final class KemExample {
    public record SenderResult(byte[] encapsulation, SecretKey key) {}

    public static SenderResult encapsulate(PublicKey recipientPublicKey)
            throws Exception {
        KEM kem = KEM.getInstance("DHKEM");
        KEM.Encapsulator encapsulator =
                kem.newEncapsulator(recipientPublicKey);

        KEM.Encapsulated result = encapsulator.encapsulate(0, 16, "AES");
        return new SenderResult(result.encapsulation(), result.key());
    }

    public static SecretKey decapsulate(
            PrivateKey recipientPrivateKey,
            byte[] encapsulation) throws Exception {
        KEM kem = KEM.getInstance("DHKEM");
        KEM.Decapsulator decapsulator =
                kem.newDecapsulator(recipientPrivateKey);

        return decapsulator.decapsulate(encapsulation, 0, 16, "AES");
    }
}
```

The sender calls `encapsulate()` and retains `result.key()` as the AES key; the recipient passes the exact `encapsulation` to `decapsulate()` and receives the matching AES key. Both sides must agree on `from`, `to`, and the algorithm name (`AES`). The example uses the byte range from 0 to 16 to create a 128-bit AES key. Other lengths may be selected if supported by the KEM and target algorithm. This illustrates extracting a slice of the KEM secret via the API; production protocols should follow standardized KDFs and key schedules (such as HPKE) to bind keys to their purpose and usage context.

Calling `encapsulate()` with no arguments returns a `SecretKey` holding the entire secret with algorithm name `Generic`; this typically serves as input to a KDF. The `encapsulate(from, to, algorithm)` overload returns a portion of the secret as a key with the specified algorithm name. Providers may not support every combination of byte slice and algorithm name, so verify implementation support.

The snippet only demonstrates key exchange. Applications still need to verify that the recipient's public key comes from the right source, choose approved parameter sets, and use the generated key with an appropriate data protection algorithm.

Some KEMs require an `AlgorithmParameterSpec` when creating an encapsulator. In that case, the sender uses the `newEncapsulator(publicKey, spec, secureRandom)` overload. If parameters must be conveyed to the recipient, the provider may include them in `KEM.Encapsulated.params()`. The recipient must reconstruct the matching `AlgorithmParameterSpec` and pass it into `newDecapsulator(privateKey, spec)`. This metadata must be transmitted and bound to the exact message per protocol.

## 6. Using a KEM Key with AEAD to Encrypt Data

A KEM only produces a secret/key. To encrypt data, applications typically pair that key with an AEAD cipher such as `AES/GCM/NoPadding`. AEAD protects both confidentiality and integrity of the ciphertext and Additional Authenticated Data (AAD).

Sender side after encapsulation:

```java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;

byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
        Cipher.ENCRYPT_MODE,
        senderKey,
        new GCMParameterSpec(128, nonce));
cipher.updateAAD(contextInfo);
byte[] ciphertext = cipher.doFinal(plaintext);
```

Recipient side using the key produced by `decapsulate()` and the exact nonce and AAD:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
        Cipher.DECRYPT_MODE,
        recipientKey,
        new GCMParameterSpec(128, nonce));
cipher.updateAAD(contextInfo);
byte[] plaintext = cipher.doFinal(ciphertext);
```

In the transmitted message, the sender must provide at minimum the encapsulation payload, nonce, ciphertext, and necessary version/algorithm information. Never send the AES key or KEM secret in plaintext. `contextInfo` may hold protocol identifiers, versions, party identities, or metadata to bind to the ciphertext; both sides must construct identical AAD.

With AES-GCM, a 96-bit nonce is a common choice. Never reuse the same nonce with the same AES key. Even if each encapsulation establishes a fresh AES key for a single message, ensure each key/nonce pair cannot be reused due to retries, state recovery, or implementation bugs.

## 7. KEM, KDF, and HPKE

In protocol design, a KEM is commonly combined with a **KDF (Key Derivation Function)** and **AEAD**. The KDF derives purpose-specific keys from the KEM secret and protocol context. AEAD uses the derived keys to protect messages.

**HPKE (Hybrid Public Key Encryption)** is a standardized construction combining KEM, KDF, and AEAD. HPKE specifies context setup, key derivation, nonce handling, and message processing so implementations interoperate cleanly. Java's KEM API provides the KEM primitive; merely calling `KEM.encapsulate()` and `decapsulate()` does not mean the application has implemented full HPKE.

If HPKE interoperability is required, follow the exact RFC version, suite identifiers, KEM, KDF, AEAD, mode, serialization, and test vectors of the specification. Never assemble algorithms that appear compatible and label the result HPKE.

In JCA, the KDF may be supplied by an appropriate API/provider or protocol library. Use a standardized KDF with domain separation and context binding per design. Never use a raw KEM secret directly as a password, IV, or key across multiple distinct algorithms without explicit key derivation.

## 8. Public Keys, Authentication, and Recipient Identity

A KEM ensures the sender and recipient can derive the same secret when keys are used properly, but does not by itself verify which identity owns a public key. If an attacker replaces the server's public key with their own, the sender will encapsulate a secret for the attacker.

Before encapsulating, the application must verify the provenance of the public key, for example:

- Verify the X.509 certificate and trust chain per PKI policy.
- Check certificate validity period, intended usage, algorithm, and revocation status.
- Obtain the public key from an authenticated distribution channel or controlled key store.
- Bind the key to the recipient identifier and application identifier in metadata/AAD.

A KEM also does not inherently authenticate the sender. Anyone holding the recipient's public key can create a new encapsulation. If the protocol requires sender authentication, add digital signatures, certificates, protocol-level authentication, or a standardized authenticated mode. Do not treat successful AEAD decryption as proof of sender identity if the protocol lacks corresponding authentication.

## 9. Managing the KEM Key Lifecycle

The recipient's KEM key is a cryptographic asset that must be managed like other critical private keys. The public key can be distributed more broadly, while ensuring authenticity and association with the proper key identifier. The private key must be protected, restricted for decapsulation, and have replacement procedures upon expiration or compromise.

| Stage | Required Controls |
|---|---|
| Key generation | Use an approved provider and random source; choose algorithm/parameter group per policy |
| Public key distribution | Authenticate recipient identity; publish key ID, algorithm, parameters, and validity |
| Private key storage | Restrict read and decapsulation permissions; consider HSM/KMS if supported by provider |
| Usage | Audit operations, restrict callers authorized for decapsulation, and avoid exporting private keys |
| Rotation | Publish a new public key, update senders, and retain decryption capability for old data during transition |
| Revocation | Stop distributing the old public key, mark key ID inactive, and update acceptance policies |
| Destruction | Handle backups, key copies, and metadata per retention, recovery, and destruction policies |

For long-lived stored data, ciphertexts must carry a key ID and sufficient metadata to select the right private key during decryption. When rotating KEM keys, do not delete the old private key immediately if older data still needs decryption. A common strategy is to generate a DEK for data, use KEM to establish a secret, derive a KEK via a KDF, and wrap the DEK with the KEK; the data ciphertext is stored alongside the encapsulation and key ID. Upon rotation, the DEK can be rewrapped with a new KEK per policy without re-encrypting the entire bulk dataset.

## 10. Protecting Private Keys with KMS/HSM and Providers

JCA selects implementations via providers. A provider may execute KEM in software or interface with cryptographic hardware depending on the deployed service. If a KEM private key is held in an HSM, verify whether the provider supports the KEM algorithm and decapsulation with non-exportable keys.

Not every KMS/HSM supports every KEM or permits direct usage through `javax.crypto.KEM`. A PKCS#11 provider, specialized provider, or service-specific API may be required. Before settling on an architecture, verify:

- Whether the KEM algorithm and parameter group are supported by the device/provider.
- Whether keys can be generated inside the device and kept non-exportable.
- Whether decapsulation permissions can be scoped by service identity and purpose.
- Whether the provider supports auditing, error handling, rate limiting, and rotation.
- Whether keys can be recovered or migrated per business requirements without exposing private keys.

Placing a key in an HSM does not automatically solve public key authentication or metadata management. Applications must still verify public keys, manage key IDs, protect encapsulations/ciphertexts, and monitor key usage.

## 11. Common Errors and Handling

| Situation | Possible Cause | Remediation |
|---|---|---|
| `NoSuchAlgorithmException` | Provider lacks the requested KEM | Check JDK, provider, algorithm name, and deployment config |
| `InvalidKeyException` | Key is unsuitable for the KEM or provider | Check key type, parameter group, and key provenance |
| `InvalidAlgorithmParameterException` | Parameters are unsupported by the provider | Use published parameter sets and test on the exact provider |
| `DecapsulateException` | Malformed, invalid, or unprocessable encapsulation | Reject the message, log safely, and never ignore errors |
| Both sides derive different keys | Mismatched algorithm, parameters, or byte slice/algorithm output | Synchronize KEM configuration and encapsulate/decapsulate calls |
| AEAD authentication fails | Key, nonce, AAD, or ciphertext mismatch; tampered data | Reject message; never return partial plaintext or ignore tag |
| Unable to decrypt historical data | Old private key deleted or key ID unresolvable | Maintain key retention and metadata policies for decryptable data |

Never try multiple private keys indiscriminately until one decrypts the message. Doing so can introduce oracle vulnerabilities or bypass access policies. Route by authenticated key ID, bound retries, and log audits per policy.

## 12. Algorithm Selection and Compatibility

KEM selection should be based on protocol, security level, performance, interoperability requirements, and provider capabilities. Explicitly define:

- KEM algorithm name and corresponding standard version.
- Key type and parameter group in use.
- Required output secret or key length.
- How KDF and AEAD are combined, including key size, nonce, and AAD.
- Serialization format for encapsulation and metadata.
- Interoperability across JDKs/providers and external systems.
- Migration path when standards or cryptographic policies change.

Do not design custom KEMs or modify standard algorithms to fit a local API. If a provider does not support the desired KEM, select a vetted implementation compatible with the protocol, or adjust the architecture through a security review process.

## 13. KEM Implementation Checklist in Java

- Determine the minimum Java runtime; the `javax.crypto.KEM` API requires Java 21 or later.
- Verify the provider implements the required KEM algorithm and key type.
- Authenticate the recipient's public key before encapsulating.
- Use `KEM.Encapsulator` and `KEM.Decapsulator` with matching algorithms, parameters, and output key derivation.
- Transmit the encapsulation with necessary metadata; never transmit the shared secret or AES key.
- Pair the KEM key with AEAD and proper nonce rules; bind context via AAD.
- Add sender authentication if required by the protocol; KEM itself does not authenticate sender identity.
- Manage key IDs, validity, decapsulation permissions, auditing, rotation, revocation, and private key destruction.
- Retain old keys while dependent ciphertexts remain decryptable, and test recovery workflows.
- Test interoperability, encapsulation/decapsulation errors, wrong AAD, tampered ciphertexts, and provider unavailability.

A KEM is an important building block in hybrid encryption architectures. When `javax.crypto.KEM` is used properly, Java applications can establish a secret with a recipient's public key and delegate data protection to AEAD. Ultimate security still depends on public key authentication, provider and parameter selection, private key protection, context binding, and operational governance throughout the key lifecycle.

## References

- [Java SE 21 API: `javax.crypto.KEM`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html)
- [Java SE 21 API: `KEM.Encapsulator`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulator.html) and [`KEM.Decapsulator`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Decapsulator.html)
- [Java SE 21 API: `KEM.Encapsulated`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulated.html)
- [JEP 452: Key Encapsulation Mechanism API](https://openjdk.org/jeps/452)
- [RFC 9180: Hybrid Public Key Encryption (HPKE)](https://www.rfc-editor.org/rfc/rfc9180)
