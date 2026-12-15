# Creating an Encapsulator from a Public Key and Generating an Encapsulation

Java 21 introduces the Key Encapsulation Mechanism (KEM) API via JEP 452. This API allows a sender to use the recipient's public key to generate a shared secret key and an encapsulation payload. The sender keeps the newly created secret key; the recipient uses the corresponding private key along with the encapsulation payload to recover the same secret key.

In Java, `KEM.Encapsulator` represents the key encapsulation operation based on a public key. Calling `encapsulate()` generates a result containing the secret key, encapsulation bytes, and algorithm parameters if any. This article focuses on creating the Encapsulator and generating the encapsulation; decapsulation is used to illustrate how the recipient consumes the transmitted data.

## 1. What Does KEM Solve?

KEM is a mechanism for establishing a secret key using public-key cryptography. The recipient generates a public/private key pair and publishes the public key. The sender uses that public key to produce:

- **Shared secret key:** the secret key available to the sender immediately after encapsulation.
- **Encapsulation:** public data that must be sent to the recipient so the recipient can recover the same secret key.
- **Parameters:** accompanying algorithm parameters if the KEM provider uses them.

The recipient uses the corresponding private key and the encapsulation bytes to decapsulate. Both parties obtain the same key material without sending the secret key directly over the network.

```text
Recipient                             Sender
---------                             ------
Generate key pair
  public key -----------------------> Receive authenticated public key
  private key (kept secret)            Create KEM.Encapsulator
                                             |
                                             | encapsulate()
                                             v
                                      SecretKey + encapsulation
  Receive encapsulation <------------ Send encapsulation
  Create KEM.Decapsulator
  decapsulate(encapsulation)
          |
          v
     Same shared secret key
```

KEM does not encrypt application content by itself. It establishes a key; the application typically uses that key with an authenticated symmetric encryption algorithm (AEAD) to protect data.

## 2. Core Components in Java 21

The API lives in the `javax.crypto` package and includes these key types:

| Type | Role |
|---|---|
| `KEM` | Obtains a KEM implementation from a provider and creates Encapsulators/Decapsulators |
| `KEM.Encapsulator` | Uses a public key to generate a shared secret key and encapsulation |
| `KEM.Encapsulated` | Result containing `key()`, `encapsulation()`, and `params()` |
| `KEM.Decapsulator` | Uses a private key to recover the shared secret key from an encapsulation |

Steps on the sender side are typically:

1. Obtain an implementation via `KEM.getInstance(algorithm)`.
2. Create an Encapsulator via `kem.newEncapsulator(recipientPublicKey)`.
3. Call `encapsulator.encapsulate()` to generate the result.
4. Retain `result.key()` on the sender side and send `result.encapsulation()` to the recipient.

## 3. Generating the Recipient's Key Pair

The example below uses X25519 as the recipient's public-key algorithm. JDK 21 provides a KeyPairGenerator for X25519, and the SunJCE provider supports the `DHKEM` KEM per RFC 9180.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;

static KeyPair createRecipientKeyPair() throws Exception {
    KeyPairGenerator keyPairGenerator =
            KeyPairGenerator.getInstance("X25519");
    return keyPairGenerator.generateKeyPair();
}
```

In a real system, the recipient generates a key pair once according to an appropriate key lifecycle. The private key must be protected in a keystore, HSM, or suitable key management mechanism; the public key is distributed over an authenticatable channel.

Do not accept a public key from an untrusted source and immediately encapsulate. If an attacker replaces the public key with their own key, the sender may establish a secret with the attacker instead of the intended recipient.

## 4. Obtaining a KEM Implementation

Use `KEM.getInstance("DHKEM")` to request a provider that supplies a DHKEM implementation:

```java
import javax.crypto.KEM;

KEM kem = KEM.getInstance("DHKEM");
```

`getInstance()` uses the Java Cryptography Architecture (JCA) provider mechanism. If the runtime has no provider supporting the algorithm name, the call throws `NoSuchAlgorithmException`. If the public key is incompatible with the chosen KEM or parameters, creating the Encapsulator can fail with a key or parameter error.

With standard JDK 21, SunJCE provides `DHKEM` per RFC 9180 for provider-supported groups, including X25519, X448, and the corresponding elliptic-curve groups. Actual capabilities still depend on the provider and runtime configuration; when using a third-party provider, check that provider's documentation.

## 5. Creating an Encapsulator from a Public Key

`KEM.newEncapsulator(PublicKey)` creates a `KEM.Encapsulator` bound to the recipient's public key:

```java
import java.security.PublicKey;
import javax.crypto.KEM;

static KEM.Encapsulator createEncapsulator(
        KEM kem, PublicKey recipientPublicKey) throws Exception {
    return kem.newEncapsulator(recipientPublicKey);
}
```

The public key determines who can decapsulate the result. The sender does not need, and must never request, the recipient's private key.

You can provide an explicit `SecureRandom` if the application needs to control the provider's randomness source:

```java
import java.security.PublicKey;
import java.security.SecureRandom;
import javax.crypto.KEM;

KEM.Encapsulator encapsulator = kem.newEncapsulator(
        recipientPublicKey, new SecureRandom());
```

Normally, the overload without `SecureRandom` is sufficient for the provider to use an appropriate default randomness source. Only pass a custom randomness source when explicitly required and after understanding how the provider uses it.

## 6. Generating an Encapsulation with encapsulate()

Call `encapsulate()` to produce the shared secret key and encapsulation message:

```java
import javax.crypto.KEM;
import javax.crypto.SecretKey;

KEM.Encapsulated result = encapsulator.encapsulate();

SecretKey senderKey = result.key();
byte[] encapsulation = result.encapsulation();
var parameters = result.params();
```

The three components of the result have different meanings:

- `key()` returns the `SecretKey` containing the shared secret on the sender side. This is confidential data and must be protected.
- `encapsulation()` returns a byte array that can be sent to the recipient. The encapsulation itself is not the shared secret key.
- `params()` returns the algorithm parameters used during encapsulation; it may be `null` if the algorithm needs no additional parameters.

The encapsulation bytes must be delivered intact to the recipient. If stored or transmitted via JSON, encode the binary data into a format like Base64 and decode it accurately before decapsulating.

If the application needs a `SecretKey` with a specific algorithm and length, `Encapsulator` offers the overload `encapsulate(int from, int to, String algorithm)`. The two indices select the slice of bytes from the shared secret used to construct the key; `to` is the exclusive upper bound. The recipient must call the overload `decapsulate(encapsulation, from, to, algorithm)` with the same slice and the same algorithm name.

```java
// For DHKEM/X25519, secretSize() indicates the number of shared secret bytes.
int secretSize = encapsulator.secretSize();

// Select 16 bytes to construct an AES-128 key.
if (secretSize < 16) {
    throw new IllegalStateException("KEM secret is too short");
}
KEM.Encapsulated result = encapsulator.encapsulate(0, 16, "AES");
SecretKey aesKey = result.key();
byte[] encapsulation = result.encapsulation();
```

On the receiver side, use the exact `0`, `16`, and `AES` when decapsulating. Do not manually slice or hash `SecretKey.getEncoded()` to create keys; use the KEM overloads or a standardized KDF for key derivation.

```java
SecretKey receiverAesKey = decapsulator.decapsulate(
        encapsulation, 0, 16, "AES");
```

## 7. Complete Sender-Side Example

The example generates an X25519 key pair for the recipient, creates an Encapsulator from the public key, and generates an encapsulation:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class KemSenderDemo {
    public static void main(String[] args) throws Exception {
        // Simulate a public/private key pair generated on the recipient side.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = generator.generateKeyPair();

        // Obtain the KEM implementation.
        KEM kem = KEM.getInstance("DHKEM");

        // Create an Encapsulator from the recipient's public key.
        KEM.Encapsulator encapsulator =
                kem.newEncapsulator(recipientKeys.getPublic());

        // Generate the shared secret key and encapsulation bytes.
        KEM.Encapsulated result = encapsulator.encapsulate();
        SecretKey senderKey = result.key();
        byte[] encapsulation = result.encapsulation();

        System.out.println("KEM: " + kem.getAlgorithm());
        System.out.println("Encapsulation bytes: " + encapsulation.length);
        System.out.println("Secret key algorithm: " + senderKey.getAlgorithm());

        // Send encapsulation to the recipient via the application protocol.
        // senderKey is kept secret on the sender side.
    }
}
```

Generating the key pair in the same program is solely to illustrate the data flow. In a real system, the sender obtains an authenticated public key from the recipient; the private key on the recipient side is never sent to the sender.

## 8. How Does the Recipient Use the Encapsulation?

The recipient creates a `KEM.Decapsulator` from the corresponding private key, then calls `decapsulate()` with the received encapsulation bytes:

```java
import java.security.PrivateKey;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

static SecretKey recoverSecret(
        PrivateKey recipientPrivateKey, byte[] encapsulation)
        throws Exception {
    KEM kem = KEM.getInstance("DHKEM");
    KEM.Decapsulator decapsulator =
            kem.newDecapsulator(recipientPrivateKey);
    return decapsulator.decapsulate(encapsulation);
}
```

The sender and recipient will have two separate `SecretKey` objects, but the generated key material corresponds to the same shared secret. Do not compare objects using `==`; they are distinct objects on each side.

For testing in a demo environment, you can compare encoded key material if the provider allows exporting. Never log, print to the console, or persist encoded secret keys in real applications.

## 9. Verifying Both Sides in One Example

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class KemRoundTripDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = generator.generateKeyPair();

        KEM senderKem = KEM.getInstance("DHKEM");
        KEM.Encapsulator encapsulator =
                senderKem.newEncapsulator(recipientKeys.getPublic());
        KEM.Encapsulated encapsulated = encapsulator.encapsulate();

        SecretKey senderKey = encapsulated.key();
        byte[] message = encapsulated.encapsulation();

        KEM receiverKem = KEM.getInstance("DHKEM");
        KEM.Decapsulator decapsulator =
                receiverKem.newDecapsulator(recipientKeys.getPrivate());
        SecretKey receiverKey = decapsulator.decapsulate(message);

        // Only compare encoded keys in a test/demo example.
        boolean same = MessageDigest.isEqual(
                senderKey.getEncoded(), receiverKey.getEncoded());
        System.out.println("Same shared secret: " + same);
    }
}
```

`MessageDigest.isEqual()` compares two byte arrays in a way that reduces timing leak risk compared to writing a manual loop that stops at the first differing byte. In production applications, prefer keeping the key as a `SecretKey` and passing it directly to cryptographic APIs; there is no need to export the key merely to compare it.

## 10. The Encapsulator and Transmitted Data

The sender must clearly distinguish between data kept secret and data transmitted:

| Data | Can Be Sent Over a Public Channel? | Handling |
|---|---|---|
| Recipient public key | Yes, but source and integrity must be authenticated | Distribute via certificates, trusted configuration, or key authentication mechanisms |
| Encapsulation bytes | Yes | Send to the party holding the corresponding private key |
| `SecretKey` from `result.key()` | No | Keep in secure memory and use for symmetric encryption/decryption |
| Recipient private key | No | Store only on the recipient side in a protected keystore |
| `params()` | Depends on algorithm and protocol | Transmit with required metadata if the decapsulator requires it |

Never send the secret key over the network alongside the encapsulation. Doing so defeats the entire purpose of KEM.

## 11. Selecting Algorithms and Parameters

`KEM.getInstance("DHKEM")` selects a KEM algorithm supplied by a provider. The public key and parameters must be compatible with that implementation.

- For Java 21 examples, `X25519` is a common choice to illustrate DHKEM.
- Some providers support other groups such as X448 or NIST elliptic curves; the exact list depends on the provider.
- Do not manually convert a public key from one algorithm to another KEM if the provider does not support that pairing.
- If using the `newEncapsulator(publicKey, params)` overload, the parameters must be of the right type and compatible with the public key/KEM implementation.
- Record the KEM name, key group, and protocol parameters so the recipient knows how to decapsulate correspondingly.

Do not hard-code an algorithm merely because it exists on a developer's machine. Verify the algorithm and provider on the deployment runtime, especially when the application runs in FIPS environments or uses managed cryptographic providers.

## 12. Security Notes When Creating an Encapsulator

1. **Authenticate the public key:** KEM does not automatically verify that a public key belongs to the intended recipient. Use certificates, pinning, or appropriate authentication mechanisms.
2. **Keep the private key safe:** the private key must only be used on the decapsulation side and must be protected from unauthorized access.
3. **Never expose the shared secret:** do not write `SecretKey.getEncoded()` to logs, exceptions, or telemetry.
4. **Do not confuse encapsulation with ciphertext:** the encapsulation does not directly contain encrypted application data.
5. **Use AEAD after KEM:** use the shared secret per protocol design to derive or supply a symmetric key for AES-GCM or ChaCha20-Poly1305.
6. **Authenticate the protocol:** KEM alone does not provide sender identity authentication, replay protection, or full session management.
7. **Do not invent a custom KDF:** when deriving multiple keys or binding context, use a standardized KDF and protocol structure, such as HPKE (RFC 9180), rather than concatenating bytes or hashing ad hoc.

KEM is a cryptographic primitive. A secure protocol must also define authentication, key derivation, nonces, AEAD, message formatting, replay protection, and key lifecycle.

## 13. Common Errors

| Issue | Possible Cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException` | Provider does not support the requested KEM name | Check the provider, algorithm name, and runtime version |
| `InvalidKeyException` | Public key is unsuitable for the KEM or parameter group | Use a key pair of the right type and algorithm |
| `InvalidAlgorithmParameterException` | Passed parameters are incompatible | Check `AlgorithmParameterSpec` against provider documentation |
| Recipient cannot recover the same secret | Wrong private key, wrong encapsulation, or mismatched algorithm/parameters | Verify the key pair, transmitted data, and KEM configuration |
| Public key is substituted | Public key source was not authenticated | Authenticate the public key before creating the Encapsulator |

Do not handle errors by sequentially trying unrelated private keys or downgrading to a weaker algorithm. Misconfigurations must be detected and handled explicitly.

## 14. Compiling with Java 21

The KEM API is finalized in Java 21 via JEP 452. You can compile examples with release 21 without enabling Preview features:

```bash
javac --release 21 -d out src/KemRoundTripDemo.java
java -cp out KemRoundTripDemo
```

The API resides in the `java.base` module under the `javax.crypto` package, so no external modules are required. The runtime must include a provider supporting the KEM algorithm and key group being used.

## 15. References

- [JEP 452 — Key Encapsulation Mechanism API](https://openjdk.org/jeps/452)
- [Java SE 21 API — KEM](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html)
- [Java SE 21 API — KEM.Encapsulator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulator.html)
- [Java SE 21 API — KEM.Encapsulated](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulated.html)
- [Java SE 21 API — KEM.Decapsulator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Decapsulator.html)
- [RFC 9180 — Hybrid Public Key Encryption (HPKE)](https://www.rfc-editor.org/rfc/rfc9180)
