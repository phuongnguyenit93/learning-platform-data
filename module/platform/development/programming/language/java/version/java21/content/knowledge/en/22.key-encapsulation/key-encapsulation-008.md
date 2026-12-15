# Creating a Decapsulator from a Private Key to Recover the Shared Secret

Java 21 provides the **Key Encapsulation Mechanism (KEM) API** in `javax.crypto`. On the recipient side, the application creates a `KEM.Decapsulator` from the private key corresponding to the public key that the sender used to encapsulate. Upon receiving the encapsulation data, call `decapsulate(...)` to recover the same shared secret that the sender obtained.

KEM is not an operation for decrypting application data ciphertext. The sender uses the recipient's public key to generate a shared secret and a public encapsulation package; the recipient uses the corresponding private key together with that package to regenerate the shared secret. The shared secret is then used as a key or input for the step that protects data using a symmetric algorithm, such as AEAD.

## 1. Role of the Decapsulator in KEM

A basic KEM workflow has two sides:

1. **The recipient** owns an asymmetric key pair consisting of a public key and a private key. The private key is kept secret; the public key is distributed to the sender over an authenticated channel.
2. **The sender** creates a `KEM.Encapsulator` from the recipient's public key, then calls `encapsulate()` to obtain a shared secret and encapsulation data.
3. The sender transmits the encapsulation data alongside the application ciphertext to the recipient. The shared secret does not need to be sent over the network.
4. **The recipient** creates a `KEM.Decapsulator` from its own private key, then calls `decapsulate(encapsulation)` to recover the shared secret.
5. Both parties use the shared secret following the same key derivation and symmetric encryption/decryption procedure.

```text
SENDER                                       RECIPIENT

Receive public key <---------------------- Public/private key pair
      |
KEM.newEncapsulator(publicKey)
      |
encapsulate()
      |                                      Private key
      +-- shared secret (kept locally)            |
      +-- encapsulation -------------------> KEM.newDecapsulator(privateKey)
             + application ciphertext             |
                                             decapsulate(encapsulation)
                                                    |
                                             same shared secret as sender
```

`KEM.Decapsulator` is the object that performs the decapsulation step. It is created from the private key, not from the public key or the application ciphertext.

## 2. Java 21 APIs to Know

The primary types are in the `javax.crypto` package:

| API | Role |
|---|---|
| `KEM` | Obtains a KEM implementation from a provider and creates encapsulators/decapsulators |
| `KEM.getInstance(String)` | Selects a KEM algorithm supported by a provider |
| `KEM.newDecapsulator(PrivateKey)` | Creates a decapsulator from a private key |
| `KEM.Decapsulator` | Object that performs decapsulation |
| `KEM.Decapsulator.decapsulate(byte[])` | Takes encapsulation bytes and returns a `SecretKey` |
| `KEM.Decapsulator.secretSize()` | Reports the shared secret size in bytes |
| `KEM.DecapsulateException` | Signals an error during decapsulation |

The sender side uses the corresponding APIs:

- `KEM.newEncapsulator(PublicKey)` creates an encapsulator from the recipient's public key.
- `KEM.Encapsulator.encapsulate()` creates a `KEM.Encapsulated`.
- `KEM.Encapsulated.key()` returns the sender's shared secret.
- `KEM.Encapsulated.encapsulation()` returns the byte array to transmit to the recipient.

The KEM API is a standard API in Java 21 without needing preview features enabled. However, specific KEM algorithms depend on the providers installed in the runtime. Having the `KEM` API in the JDK does not mean every provider supports every algorithm or every key type.

## 3. Creating a Decapsulator from a Private Key

Suppose the recipient already has the private key and has received the encapsulation byte array from the sender. Core steps:

```java
import java.security.PrivateKey;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

static SecretKey recoverSecret(PrivateKey recipientPrivateKey,
                               byte[] encapsulation)
        throws Exception {

    KEM kem = KEM.getInstance("DHKEM");
    KEM.Decapsulator decapsulator =
            kem.newDecapsulator(recipientPrivateKey);

    return decapsulator.decapsulate(encapsulation);
}
```

Explanation:

- `KEM.getInstance("DHKEM")` requests a provider offering an implementation named `DHKEM`.
- `newDecapsulator(recipientPrivateKey)` initializes a decapsulator from the recipient's private key.
- `decapsulate(encapsulation)` uses the private key and encapsulation data to regenerate the shared secret, returning it as a `SecretKey`.

In production code, declare specific exceptions instead of `throws Exception`. The complete example in the next section uses `GeneralSecurityException` to cover algorithm lookup failures, unsuitable keys, and decapsulation errors.

## 4. Complete Example with DHKEM and X25519

The following example runs both sides inside a single JVM to demonstrate that the two shared secrets match. In a real system, the recipient creates or loads its key pair once, protects the private key in a suitable keystore/HSM, and distributes the public key with authentication.

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class KemDecapsulationDemo {
    public static void main(String[] args) throws GeneralSecurityException {
        // Recipient generates an X25519 key pair for the example.
        KeyPairGenerator keyPairGenerator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = keyPairGenerator.generateKeyPair();

        KEM kem = KEM.getInstance("DHKEM");

        // SENDER: use the recipient's authenticated public key.
        KEM.Encapsulator encapsulator =
                kem.newEncapsulator(recipientKeys.getPublic());
        KEM.Encapsulated encapsulated = encapsulator.encapsulate();

        SecretKey senderSecret = encapsulated.key();
        byte[] encapsulation = encapsulated.encapsulation();

        // RECIPIENT: use the corresponding private key to decapsulate.
        KEM.Decapsulator decapsulator =
                kem.newDecapsulator(recipientKeys.getPrivate());
        SecretKey recipientSecret = decapsulator.decapsulate(encapsulation);

        // Compare only in the example; never print shared secrets to logs.
        byte[] senderBytes = senderSecret.getEncoded();
        byte[] recipientBytes = recipientSecret.getEncoded();

        if (senderBytes == null || recipientBytes == null) {
            throw new IllegalStateException("Provider does not allow exporting key material");
        }

        boolean sameSecret = MessageDigest.isEqual(senderBytes, recipientBytes);
        System.out.println("Shared secrets match: " + sameSecret);
    }
}
```

With JDK 21 and a provider supporting `DHKEM` with X25519 keys, the expected output is:

```text
Shared secrets match: true
```

Using `getEncoded()` is solely for checking both sides in a demo environment. With providers or hardware-protected keys that disallow exporting secrets, `getEncoded()` may return `null`; real applications should pass `SecretKey` directly into downstream cryptographic APIs rather than exporting raw key material.

## 5. What Data Is the Encapsulation and How Is It Transmitted?

The result of `encapsulate()` is `KEM.Encapsulated`, containing:

- `key()`: the shared secret obtained on the sender side.
- `encapsulation()`: the public data that must be sent to the recipient for decapsulation.
- `params()`: algorithm parameters if provided by the implementation.

Only the `encapsulation()` byte array is sent to the recipient in the KEM step. Never send the private key or the shared secret. The encapsulation is not the ciphertext of application content; it is the input data for the recipient to recover the shared secret.

In a real protocol, package and transmit any additional information needed for the recipient to identify the protocol version, algorithm, key identifier, and ciphertext. Do not infer the algorithm from the byte array length; metadata must be explicitly defined by the protocol format and validated.

## 6. Choosing Compatible Algorithms and Keys

The algorithm name passed to `KEM.getInstance(...)` must be supported by a provider. In Java 21 examples, `DHKEM` is the Diffie-Hellman KEM name and X25519 is the key type used for illustration. Support also depends on the provider and key parameters.

```java
KEM kem = KEM.getInstance("DHKEM");
KEM.Decapsulator decapsulator = kem.newDecapsulator(recipientPrivateKey);
```

If no provider has a `DHKEM` implementation, `getInstance` fails with `NoSuchAlgorithmException`. If the private key is incompatible with the KEM or the provider's parameters, creating the decapsulator can fail with the corresponding key/parameter exception.

Conditions that must match between both sides:

- The public key used by the sender must belong to the same pair as the recipient's private key.
- Both sides must use the same KEM parameter set and protocol conventions.
- The recipient must receive the exact encapsulation byte array produced by the sender.
- If the protocol uses non-default algorithm choices or parameters, metadata must be transmitted and validated properly.

Do not generate a new key pair for each decapsulation. The recipient must load the exact private key associated with the public key published to the sender. Key rotation requires a key identifier and a transition window so the recipient selects the right private key for each encapsulation.

## 7. Selecting the Size and Algorithm of `SecretKey`

The default overloads `encapsulate()` and `decapsulate(byte[])` return a `SecretKey` per the provider's default convention. When the application needs a key with a specific algorithm and length, the API provides overloads to select a byte range of the shared secret and an algorithm name:

```java
// Example: create an AES key from the first 16 bytes of the shared secret.
KEM.Encapsulated encapsulated = encapsulator.encapsulate(0, 16, "AES");

// The recipient must use the same byte range and the same algorithm name.
SecretKey aesKey = decapsulator.decapsulate(
        encapsulated.encapsulation(), 0, 16, "AES");
```

The `from` and `to` parameters define the byte slice of the shared secret used to construct the key; `to` is the exclusive upper bound. The selected range must fall within the shared secret size provided by the KEM. Both sides must use the exact same byte range and algorithm to create corresponding keys.

With DHKEM/X25519, the shared secret size follows the KEM specification. Do not assume an arbitrary length for every KEM: check `secretSize()` and the provider/algorithm documentation. If the application needs a different key size or needs to derive multiple keys for different purposes, use a KDF designed for the protocol rather than slicing bytes arbitrarily.

Specifying the algorithm name `AES` does not encrypt data by itself. It only specifies the type of `SecretKey` that the API creates; encrypting content requires using `Cipher` with an appropriate AEAD mode and nonce.

## 8. Handling Errors During Decapsulation

Several errors can occur:

| Error | Common Cause | Handling |
|---|---|---|
| `NoSuchAlgorithmException` | Provider does not support the requested KEM name | Check the provider, algorithm, and deployed runtime |
| `InvalidKeyException` | Private key is unsuitable for the KEM | Load the right private key and check type/parameter set |
| `InvalidAlgorithmParameterException` | KEM parameters are unsupported or invalid | Use provider-published parameters aligned with the sender |
| `DecapsulateException` | Encapsulation is invalid or provider cannot complete decapsulation | Reject the message, log the error safely, and do not use an unverified secret |
| `NullPointerException` | Encapsulation or required argument is null | Validate input data at the protocol boundary |

`DecapsulateException` is a security/input error that must be treated as a failed decapsulation. Never fall back to a default shared secret when decapsulation fails, and never proceed to decrypt ciphertext with an empty or stale key.

Not every malformed byte array necessarily produces the same distinguishable error. Avoid returning detailed feedback to external parties about which private keys exist or which internal cryptographic error occurred; responses should follow the protocol and avoid creating a useful oracle for an attacker.

## 9. KEM Does Not Replace AEAD Encryption or Identity Authentication

KEM only establishes a shared secret. It does not encrypt application payloads, provide AEAD nonce/tag structure, or prove who the sender is.

A data protection design typically follows these steps:

1. Authenticate and obtain the recipient's public key.
2. Encapsulate to produce a shared secret and encapsulation bytes.
3. Use a protocol-appropriate KDF/key schedule to create encryption keys and auxiliary keys if needed.
4. Encrypt the payload using AEAD such as AES-GCM or ChaCha20-Poly1305, with a unique nonce per algorithm requirements.
5. Transmit the encapsulation, nonce, ciphertext, authentication tag, and protocol metadata.
6. The recipient decapsulates, derives the same keys, and verifies and decrypts via AEAD.

If sender authentication is needed, you must add digital signatures, certificates, PSK, or a protocol designed to provide authentication. Public-key KEM does not prevent an attacker from substituting a public key during distribution if the application fails to authenticate the public key.

In real systems, prefer a standardized protocol and tested implementation over designing a custom KEM + KDF + AEAD format. For example, HPKE (Hybrid Public Key Encryption, RFC 9180) defines how to combine KEM, KDF, and AEAD along with modes and context rules.

## 10. Protecting Private Keys and Encapsulation Data

- Private keys must be kept confidential, access-restricted, and protected at rest. For high security requirements, consider a keystore or HSM supporting the required key types and algorithms.
- Public keys may be published, but their origin and binding to the recipient's identity must be authenticated.
- Encapsulation data is typically not secret, but must be properly bound to the message, session, key identifier, and protocol metadata to prevent confusion or out-of-context replay.
- Never write private keys, shared secrets, or key bytes into logs, exception messages, or telemetry.
- Never reuse shared secrets or encapsulations in ways contrary to the KEM/protocol specification; normally the sender generates a fresh encapsulation per session/exchange as required by the protocol.
- When rotating keys, specify key identifiers and a policy for accepting older encapsulations during the transition window.

## 11. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Creating a Decapsulator with a public key | Decapsulation requires the corresponding private key | Use `newDecapsulator(privateKey)` |
| Passing application ciphertext to `decapsulate` | The API expects encapsulation bytes, not encrypted payload | Separate encapsulation and ciphertext fields in the protocol |
| Sending the shared secret over the network | Defeats KEM's secret establishment goal | Send only encapsulation; each side derives the shared secret |
| Using a mismatched private key | Both sides cannot produce the same shared secret | Associate key identifiers with the right key pair |
| Assuming every provider supports `DHKEM` | KEM algorithms are services supplied by providers | Verify provider and algorithm support on the target JDK |
| Printing `SecretKey.getEncoded()` to logs | Exposes key material | Use only in demo checks; never export or log secrets in production |
| Treating KEM as a payload encryption algorithm | KEM only produces a shared secret | Use KDF and AEAD per a designed protocol |
| Treating KEM as sender authentication | Public-key encapsulation alone does not authenticate sender identity | Authenticate public keys and add authentication mechanisms |
| Using a secret when decapsulation fails | Creates an insecure processing path | Abort processing; never fall back to a default key |

## 12. Decapsulator Implementation Checklist

- Use Java 21 with the official KEM API in `javax.crypto`.
- Select a KEM name actually supported by the provider/runtime.
- Create the decapsulator using the private key corresponding to the public key used by the sender.
- Receive the exact encapsulation bytes, not confused with payload ciphertext.
- Use `decapsulate(...)` and handle `DecapsulateException`.
- Both sides must agree on the KEM, parameters, shared secret slice, and `SecretKey` algorithm if using the optional overload.
- Protect the private key; authenticate the public key before the sender encapsulates.
- Never transmit or log the shared secret.
- Use KDF/AEAD or a standard protocol such as HPKE to protect application data.
- Maintain key identifiers, rotation policies, and consistent error handling.

`KEM.newDecapsulator(privateKey)` creates the object that uses the recipient's private key to recover the shared secret from encapsulation bytes. Clearly distinguishing private keys, encapsulations, shared secrets, and application ciphertexts is fundamental to using the KEM API properly in Java 21.
