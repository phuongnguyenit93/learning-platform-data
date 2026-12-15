# Key Encapsulation Mechanism and the Role of Sharing Symmetric Keys

A Key Encapsulation Mechanism (KEM) is a mechanism that uses public-key cryptography so two parties can establish the same secret without sending that secret directly over the network. The sender uses the recipient's public key to generate a new shared secret and an encapsulation message. The recipient uses the corresponding private key along with that message to recover the same shared secret.

The shared secret is then used as a symmetric key or as input to a Key Derivation Function (KDF), and combined with a symmetric algorithm such as AES-GCM or ChaCha20-Poly1305 to protect data. This is the hybrid cryptography model: public-key cryptography solves secret establishment, while symmetric cryptography handles data efficiently.

In Java 21, the official KEM API resides in the `javax.crypto` package, introduced via JEP 452. JDK 21 provides a DHKEM implementation; other algorithms depend on the installed security provider. This article focuses on the API and behavior available in Java 21, while distinguishing classical DHKEM from post-quantum KEMs that were standardized later.

## 1. The Problem KEM Solves

Symmetric cryptography such as AES is well suited for encrypting large amounts of data, but both parties need to share the same secret key before exchanging data. If an AES key is sent in plaintext over a public channel, an eavesdropper can intercept the key and decrypt the data.

Public-key cryptography provides a way to establish a secret without transmitting a symmetric key directly. A KEM standardizes this workflow into two operations:

- **Encapsulation:** the sender uses the recipient's public key to generate a shared secret and an encapsulation message.
- **Decapsulation:** the recipient uses the corresponding private key and the encapsulation message to regenerate the shared secret.

Both parties end up with the same shared secret, while anyone observing only the public key and the encapsulation message cannot easily compute the secret if the algorithm and keys are properly chosen.

~~~text
Recipient                                     Sender
---------                                     ------
Generate key pair
(public key, private key)
       |
       +------ public key -------------------->
                                               Use public key
                                               to encapsulate
                                               |
                                               +--> shared secret S
                                               |
                                               +--> encapsulation E
       <---------------- E --------------------+
       |
Use private key and E
to decapsulate
       |
       +--> shared secret S

Both parties have the same S
       |
       v
Use S or derived key for symmetric encryption
       |
       v
Exchange data using AEAD
~~~

Key point: the sender does not send the shared secret over the network. The recipient recomputes the secret from its own private key and the encapsulation message.

## 2. The Encapsulation and Decapsulation Workflow

A KEM typically has three logical components:

1. **Recipient's key pair:** consists of a public key distributed to the sender and a private key protected on the recipient side.
2. **Encapsulation message:** public data generated during encapsulation; the recipient must receive this exact message to decapsulate.
3. **Shared secret:** the secret generated on the sender side and recovered on the recipient side.

### Sender Side

The sender already holds a trusted public key of the recipient. It invokes encapsulation to produce:

- A new shared secret.
- An encapsulation message to send to the recipient.
- Possibly additional algorithm parameters if required by the KEM/provider.

Each successful encapsulation creates a new shared secret and encapsulation message. The sender keeps the secret confidential and only sends the encapsulation message along with the protected data.

### Receiver Side

The recipient receives the encapsulation message, uses the corresponding private key to call decapsulation, and obtains the shared secret. If both parties use the right algorithm, keys, and parameters, the resulting shared secrets will match.

If the encapsulation message is invalid or has the wrong size, the decapsulation operation may fail. The application must handle the error according to the protocol and must not continue decrypting with an invalid key.

## 3. How Does KEM Differ from Symmetric Encryption and Key Agreement?

KEM, symmetric encryption, and key agreement all relate to keys, but serve different roles.

| Mechanism | Purpose | Typical Output Data |
|---|---|---|
| KEM | Establish a shared secret via a public key | Shared secret and encapsulation message |
| Symmetric encryption | Protect data using a shared key | Ciphertext and required nonce/tag information |
| Key agreement such as X25519 | Both parties use their own key pairs to jointly compute a shared secret | Shared secret from the key agreement computation |
| KDF | Derive specific keys or key material from a shared secret | One or more keys by intended usage |

KEM is not a bulk data encryption algorithm. It only establishes a key. Do not treat an encapsulation message as the ciphertext of the document or file to be protected.

KEM also does not mean encrypting an existing AES key. Typically, a KEM generates a new shared secret; if an application needs to protect an already existing key, that is a key wrapping problem or another key distribution mechanism.

DHKEM may use Diffie-Hellman operations internally, but the KEM API expresses the workflow as an encapsulate/decapsulate pair of operations. With traditional key agreement, both parties usually generate key pairs and exchange public keys to jointly compute a secret. With KEM, the recipient can generate a key pair ahead of time, and the sender only needs the recipient's public key to encapsulate.

## 4. KEM as the Key-Establishment Part of Hybrid Cryptography

A common pattern is combining KEM with a KDF and Authenticated Encryption with Associated Data (AEAD):

1. KEM generates the shared secret.
2. The KDF derives symmetric keys from the shared secret and session context.
3. AEAD encrypts the data while authenticating both the ciphertext and the associated data.
4. The recipient decapsulates, derives the same keys, and authenticates/decrypts the data.

~~~text
Recipient public key
       |
       v
     KEM --------------------> Encapsulation message
       |
       v
  Shared secret
       |
       v
      KDF <------------------- Context / protocol info
       |
       v
   AEAD key
       |
Plaintext ---> AEAD encrypt ---> Ciphertext + nonce + tag
                                      |
                                      v
                         Send with encapsulation message
~~~

A KDF is useful when keys need to be separated by purpose: for example, one key for data encryption, one key for authentication, or separate keys per transmission direction. The context should contain information distinguishing the protocol, session, party roles, and key purpose to avoid accidentally reusing the same key material across different contexts.

Java 21's KEM API provides the shared secret. It is not a complete API for building an entire hybrid cryptography protocol. Java 21 also does not define a standard KDF engine in `javax.crypto`; if you need a KDF such as HKDF in an application, use a vetted implementation/provider or a standardized high-level protocol. Do not design ad-hoc hashing or arbitrary byte slicing as a substitute for a KDF.

## 5. The KEM API in Java 21

Java 21 adds the `javax.crypto.KEM` class in the `java.base` module. The API provides the following core types:

| Type | Role |
|---|---|
| `KEM` | Obtains a KEM algorithm implementation and creates encapsulators/decapsulators |
| `KEM.Encapsulator` | Performs encapsulation on the sender side |
| `KEM.Decapsulator` | Performs decapsulation on the recipient side |
| `KEM.Encapsulated` | Holds the shared secret, encapsulation message, and optional parameters |

Commonly used methods:

- `KEM.getInstance(algorithm)`: obtains an algorithm implementation from a suitable security provider.
- `newEncapsulator(publicKey)`: creates an encapsulator with the recipient's public key.
- `encapsulate()`: generates a shared secret and encapsulation message.
- `newDecapsulator(privateKey)`: creates a decapsulator with the recipient's private key.
- `decapsulate(encapsulation)`: recovers the shared secret from the encapsulation message.

`KEM`, `Encapsulator`, and `Decapsulator` are immutable objects by API contract. Each call to `encapsulate()` generates a new shared secret and encapsulation message.

### The DHKEM Algorithm Included in JDK 21

The standard KEM algorithm name in JDK 21 is `DHKEM`, defined in RFC 9180. The SunJCE provider in Oracle JDK 21 supports DHKEM with:

- EC keys on the curves `secp256r1`, `secp384r1`, and `secp521r1`.
- XDH keys on `Curve25519` and `Curve448`, commonly referred to as `X25519` and `X448` respectively in the key generation API.

The examples in this article use X25519 to keep the code concise. Whether `KEM.getInstance("DHKEM")` succeeds also depends on whether a runtime provider supports the corresponding algorithm and key type. If no suitable provider exists, Java throws `NoSuchAlgorithmException` or an error related to keys/parameters.

General-purpose applications should normally let JCA select the provider instead of hard-coding a provider name. You can inspect the actually selected provider via `providerName()` on the encapsulator or decapsulator.

## 6. Java 21 Example: Generating a Shared AES Key with DHKEM

The following example demonstrates both sides within a single program:

1. The recipient generates an X25519 key pair.
2. The sender uses the public key to encapsulate and obtain an AES-128 key.
3. The recipient uses the private key along with the encapsulation message to recover the AES-128 key.
4. Both parties use that key with AES-GCM to encrypt and decrypt data.

The Java KEM API supports the overloads `encapsulate(from, to, algorithm)` and `decapsulate(encapsulation, from, to, algorithm)`. With `from = 0`, `to = 16`, and `algorithm = "AES"`, the API requests the first 16 bytes of the shared secret as an AES-128 key. The provider must support this parameter combination.

~~~java
import javax.crypto.Cipher;
import javax.crypto.KEM;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.util.Arrays;

public class KemAesExample {
    public static void main(String[] args) throws Exception {
        // The recipient generates a key pair and protects the private key.
        KeyPairGenerator keyPairGenerator =
                KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeyPair = keyPairGenerator.generateKeyPair();

        // Both parties use the same KEM algorithm.
        KEM kem = KEM.getInstance("DHKEM");

        // Sender: use the recipient's public key to generate an AES-128 key.
        KEM.Encapsulated encapsulated = kem
                .newEncapsulator(recipientKeyPair.getPublic())
                .encapsulate(0, 16, "AES");

        SecretKey senderKey = encapsulated.key();
        byte[] encapsulationMessage = encapsulated.encapsulation();

        // Sender encrypts the payload using AES-GCM.
        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);

        byte[] aad = "protocol=v1;recipient=receiver-01"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Sensitive message"
                .getBytes(StandardCharsets.UTF_8);

        Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding");
        encryptor.init(
                Cipher.ENCRYPT_MODE,
                senderKey,
                new GCMParameterSpec(128, nonce)
        );
        encryptor.updateAAD(aad);
        byte[] ciphertext = encryptor.doFinal(plaintext);

        // Recipient: use the private key and encapsulation to derive the same AES key.
        SecretKey receiverKey = kem
                .newDecapsulator(recipientKeyPair.getPrivate())
                .decapsulate(encapsulationMessage, 0, 16, "AES");

        // Recipient authenticates and decrypts the payload.
        Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding");
        decryptor.init(
                Cipher.DECRYPT_MODE,
                receiverKey,
                new GCMParameterSpec(128, nonce)
        );
        decryptor.updateAAD(aad);
        byte[] recovered = decryptor.doFinal(ciphertext);

        System.out.println(Arrays.equals(
                senderKey.getEncoded(),
                receiverKey.getEncoded()
        )); // true

        System.out.println(
                new String(recovered, StandardCharsets.UTF_8)
        ); // Sensitive message
    }
}
~~~

In a real protocol, the sender transmits at least the following data to the recipient:

- The encapsulation message.
- The AES-GCM nonce.
- The ciphertext, including the authentication tag.
- The algorithm/protocol version identifier and the necessary key identifier.

The recipient must select the right private key by key identifier, decapsulate the correct encapsulation message, and then use the matching nonce and associated data to decrypt.

Generating the key pair inside a single process in the example is solely to illustrate the API. In a real system, the recipient creates and manages key pairs over a longer lifecycle; the private key must be stored securely, and the public key must be distributed over an authenticated channel.

## 7. Using the Full Shared Secret as KDF Input

If you call `encapsulate()` with no arguments, the API returns the full shared secret as a `SecretKey` with the algorithm name `Generic`. The Java API describes this key as typically used as input keying material for a KDF.

~~~java
KEM.Encapsulated result =
        kem.newEncapsulator(recipientPublicKey).encapsulate();

SecretKey inputKeyingMaterial = result.key();
byte[] encapsulationMessage = result.encapsulation();
~~~

The recipient obtains the same input keying material:

~~~java
SecretKey inputKeyingMaterial = kem
        .newDecapsulator(recipientPrivateKey)
        .decapsulate(encapsulationMessage);
~~~

Both parties then use the same KDF and the same context to derive symmetric keys. The context must be defined by the protocol and must not be arbitrarily changed between the two parties. For example, if a session needs an encryption key for the sending direction and an encryption key for the receiving direction, the KDF should generate two separate keys with distinct labels.

The `encapsulate(from, to, algorithm)` overload allows extracting a slice of the shared secret and assigning a key algorithm name, such as AES. This is a convenience feature of the KEM API, not a general-purpose KDF with context separation. For protocols requiring multiple keys or complex derivation requirements, use a standardized KDF and a trusted implementation.

## 8. Encapsulation Message and Optional Parameters

`KEM.Encapsulated` contains three components:

- `key()`: the shared secret as a `SecretKey`.
- `encapsulation()`: the key encapsulation message to send to the recipient.
- `params()`: parameters encoded as a byte array if the algorithm/provider needs to pass additional information for the recipient to create a matching decapsulator.

With the default DHKEM in the example, the application uses a compatible key pair and does not need to package separate parameters itself. However, the API allows an algorithm/provider to accept an `AlgorithmParameterSpec` when creating an encapsulator or decapsulator. If parameters need to be transmitted to the recipient, they can be placed in `params()` of the encapsulation result. The protocol must transmit and restore those exact parameters to create the corresponding decapsulator.

Do not assume every KEM provider supports every combination of `from`, `to`, algorithm name, or parameter spec. The provider's contract determines which combinations are supported. Check the provider documentation and handle `UnsupportedOperationException`, `InvalidAlgorithmParameterException`, or key errors appropriately.

## 9. KEM Does Not Authenticate Sender Identity by Itself

KEM enables the sender to establish a shared secret for the recipient holding the corresponding private key. However, KEM alone does not prove who created the encapsulation message.

Anyone who possesses the recipient's public key can create a new encapsulation and send ciphertext to the recipient. Therefore:

- The sender must verify that the public key genuinely belongs to the recipient, such as via digital certificates, PKI, or key pinning.
- If the recipient needs to know the sender's identity, an authentication mechanism such as digital signatures must be added, or a protocol that defines an appropriate authenticated mode must be used.
- AEAD authenticates the ciphertext and associated data under the session key, but does not by itself prove the sender's identity if anyone can create a KEM session using a public key.
- A replay-protection policy is needed at the protocol layer if receiving a valid message again could cause side effects.

AEAD associated data can bind the protocol version, key identifier, message type, or important metadata to the ciphertext. It does not replace public-key identity verification or digital signatures.

## 10. KEM and HPKE

Hybrid Public Key Encryption (HPKE, RFC 9180) is a hybrid cryptography protocol combining three main components:

- KEM to establish the shared secret.
- KDF to derive the key schedule.
- AEAD to encrypt and authenticate data.

DHKEM in JDK 21 is a KEM algorithm defined in RFC 9180. However, the fact that Java provides `javax.crypto.KEM` does not mean JDK 21 provides a complete HPKE API. Applications that need HPKE should use a tested, RFC 9180-compliant library implementation instead of assembling the steps into a custom protocol.

Using a standard protocol helps reduce the risk of mismatches in context, key schedule, nonce, authentication, and message format between the two parties.

## 11. Providers, Algorithms, and Compatibility

The KEM API follows the JCA provider architecture. `KEM.getInstance("DHKEM")` locates a provider with a matching implementation. Provider selection can also depend on the public key/private key type and the parameter spec passed into `newEncapsulator` or `newDecapsulator`.

You can observe the selected provider:

~~~java
KEM kem = KEM.getInstance("DHKEM");

KEM.Encapsulator encapsulator =
        kem.newEncapsulator(recipientPublicKey);

System.out.println(encapsulator.providerName());
~~~

Do not force a specific provider if the application does not have an explicit deployment requirement. If the sender and recipient run on different runtimes/providers, verify that both sides support the same algorithm, key type, encoding, and parameter spec. A standard API does not guarantee that every provider has the same list of algorithms or the same extensibility.

Possible errors you may encounter:

| Error | Possible Cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException` | No provider supports the requested KEM name | Check the algorithm and installed providers |
| `InvalidKeyException` | Public key or private key is unsuitable for the KEM | Check the key type, curve, and key source |
| `InvalidAlgorithmParameterException` | Parameter spec is invalid or unsupported | Use parameters matching the algorithm documentation |
| `DecapsulateException` | Encapsulation message is invalid or decapsulation failed | Check format, length, algorithm, and handle as a protocol error |
| `UnsupportedOperationException` | Provider does not support the requested overload or parameter combination | Use a combination supported by the provider or another vetted provider |

Do not expose private keys, shared secrets, or sensitive contents in logs when handling these errors. Logs should include error codes, non-sensitive key identifiers, algorithms, and necessary correlation IDs.

## 12. Key and Data Protection Notes

When integrating KEM into an application, protect both the key pair and the generated key material:

- The recipient's private key must be protected using a keystore, HSM, or appropriate secrets management mechanism.
- The public key must be authenticated before the sender uses it.
- Shared secrets and symmetric keys must not be logged, sent to telemetry, or stored arbitrarily.
- Do not transmit the shared secret over the network; transmit only the encapsulation message.
- Each AES-GCM key must use a unique nonce as required by GCM. If a key is reused across multiple messages, a counter/nonce strategy must guarantee that no nonce repeats.
- Use AEAD to both protect confidentiality and detect data tampering.
- Maintain key identifiers, protocol versions, and a rotation process so the recipient knows which private key to use.
- Handle replay protection at the protocol layer; KEM does not prevent a valid encapsulation message from being replayed.

When long-term data protection is needed, choose algorithms and a key lifecycle strategy based on retention period, threat model, and compliance requirements. Do not assume an algorithm available in the JDK is automatically suitable for every system.

## 13. DHKEM and Post-Quantum KEMs

DHKEM in JDK 21 is based on Diffie-Hellman with EC/XDH keys. This is classical public-key cryptography, not a post-quantum KEM. Therefore, DHKEM/X25519 must not be described as resistant to sufficiently large quantum computers.

NIST published FIPS 203 for ML-KEM in August 2024. ML-KEM is a lattice-based KEM standardized for post-quantum cryptography. However, SunJCE's algorithm list in JDK 21 provides DHKEM; do not infer that `KEM.getInstance("ML-KEM")` will work in every Java 21 installation.

If a system requires ML-KEM, verify whether the specific provider implements the FIPS 203 standard, which parameter sets it supports, and how key/encapsulation encoding is compatible between parties. Do not use experimental builds or pre-standardization algorithm names in place of standardized ML-KEM when FIPS 203 compliance is required.

## 14. When Should You Use KEM?

KEM is suitable when an application needs to establish a symmetric secret over a public channel using the recipient's public key. Common scenarios include:

- Establishing a session key to encrypt bulk data.
- Building a hybrid encryption protocol.
- Serving as a building block in HPKE or another high-level security protocol.
- Distributing a new secret to a recipient without transmitting the secret directly.
- Designing an architecture that can swap KEM algorithms via providers as cryptographic requirements evolve.

KEM is not suitable as a direct replacement for AES-GCM when encrypting payloads, nor does it replace digital signatures for identity authentication. If an application simply needs to exchange data over a network, prefer proven protocols like TLS instead of building a custom key-transport and encryption protocol.

## 15. Checklist for Integrating KEM in Java 21

Before deploying KEM to production, verify:

1. Both parties agree on the algorithm name, provider capability, key type, and parameter spec.
2. The recipient's public key is authenticated prior to encapsulation.
3. The private key is stored and accessed through an appropriate protection mechanism.
4. The encapsulation message is transmitted intact and associated with the correct key identifier/protocol version.
5. Both sides use the same KDF and context if deriving keys from the shared secret.
6. Payloads are protected using AEAD with a unique nonce and consistent associated data.
7. A sender authentication mechanism is present if the business logic requires sender identity.
8. Replay protection, key rotation, timeouts, and decapsulation errors are handled.
9. Shared secrets and private keys are never logged or persisted improperly.
10. If post-quantum security is required, the provider must support ML-KEM per FIPS 203; JDK 21's DHKEM does not meet that requirement.

## Conclusion

KEM allows a sender and recipient to establish the same shared secret over a public channel without directly sending the secret key. The sender encapsulates with the public key; the recipient decapsulates with the private key to recover the same secret. This secret is used directly per the algorithm contract or passed through a KDF, then combined with AEAD to protect data.

Java 21 standardizes that workflow via `javax.crypto.KEM` and provides DHKEM in the JDK. During integration, authenticate public keys, manage private keys securely, use KDF/AEAD according to the protocol, handle replay protection, and verify providers. KEM is a key-establishment building block in hybrid cryptography, not a standalone payload encryption or identity authentication mechanism.

## References

- [Java SE 21 API — KEM](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html)
- [Java SE 21 API — KEM.Encapsulator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulator.html)
- [Java SE 21 API — KEM.Decapsulator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Decapsulator.html)
- [Java SE 21 API — KEM.Encapsulated](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulated.html)
- [Oracle JDK 21 — JDK Providers / SunJCE](https://docs.oracle.com/en/java/javase/21/security/oracle-providers.html)
- [JEP 452 — Key Encapsulation Mechanism API](https://openjdk.org/jeps/452)
- [RFC 9180 — Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180)
- [NIST FIPS 203 — Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final)
