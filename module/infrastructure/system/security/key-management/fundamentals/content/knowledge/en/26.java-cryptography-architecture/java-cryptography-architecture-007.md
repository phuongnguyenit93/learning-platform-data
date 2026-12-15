# Mac

In the Java Cryptography Architecture (JCA), **Mac** is the API class used to create and verify Message Authentication Codes. A MAC is a value computed from a message and a shared secret key. A recipient holding the same key can recompute that value to verify whether the message was modified and whether it was created by a party knowing the key.

In the Java ecosystem, the **javax.crypto.Mac** class provides a unified interface for multiple MAC algorithms. An application can request an algorithm such as **HmacSHA256**, while the selected provider supplies the actual cryptographic implementation. This connects the JCA API directly to key management: MAC keys must be securely generated, stored under access control, provisioned to authorized components, rotated, and revoked when needed.

## 1. What Problem Does a MAC Solve?

When sending data over a network or storing data in a less-than-fully-trusted location, an application needs to know whether the data remains intact and originates from a party authorized with the key. A MAC provides an authentication mechanism based on a shared secret.

Suppose service A and service B share a secret key K. A computes:

\[
T = MAC(K, M)
\]

Where M is the message and T is the authentication tag. A sends M along with T to B. B uses K to recompute the tag from the received M and compares it to T. If the values match, B has cryptographic evidence that the message has not changed since it was created by a party possessing K.

A MAC provides two primary properties:

- **Integrity:** detects message modification.
- **Key-possession source authentication (message authentication):** confirms the message was produced by a party holding the corresponding secret key.

A MAC does not encrypt content. An observer can still read the message unless the application also applies encryption. Nor does a MAC inherently prevent replay of a valid message. If the protocol requires replay protection, include a nonce, sequence number, timestamp, or anti-replay state and include those fields in the authenticated input.

## 2. How Do MAC, Hash, Digital Signatures, and AEAD Differ?

These mechanisms can all relate to integrity, but their trust models differ.

| Mechanism | Uses Secret Key? | Who Can Create the Verification Value? | Characteristics |
|---|---|---|---|
| Cryptographic hash function | No | Anyone with the data | Creates a data fingerprint; does not itself authenticate the sender |
| MAC, e.g., HMAC | Yes, shared symmetric key | Any party holding the key | Authenticates messages among parties trusting a shared key |
| Digital signature | Yes, private/public key pair | Party holding the private key | Recipient verifies using public key; suitable when independent verification is required |
| AEAD, e.g., AES-GCM | Yes, secret key | Party holding the key | Encrypts and authenticates data in one mechanism |

With a MAC, both sender and receiver can create valid tags because both hold the secret. Therefore, a MAC does not provide non-repudiation like digital signatures: the receiver cannot prove to a third party that only the sender could have produced the message.

Do not confuse HMAC with plain SHA-256. SHA-256 merely hashes data, whereas HMAC-SHA-256 combines SHA-256 with a secret key using the HMAC construction. An attacker can recompute SHA-256 over altered data, but cannot forge a valid HMAC without knowing the key.

When you need to encrypt data while simultaneously authenticating the data and metadata, prefer an AEAD mode designed for that purpose, such as AES-GCM. Do not compose MAC and encryption in an arbitrary order; flawed composition can break security guarantees.

## 3. HMAC and MAC Algorithms in JCA

**HMAC (Hash-based Message Authentication Code)** is a MAC mechanism built on a cryptographic hash function. HMAC combines a secret key with a hash function using a construction designed to avoid vulnerabilities that arise from simply concatenating a key and data before hashing.

Common algorithm names in Java:

| Algorithm Name | Description | Typical Tag Length |
|---|---|---:|
| **HmacSHA256** | HMAC using SHA-256 | 32 bytes |
| **HmacSHA384** | HMAC using SHA-384 | 48 bytes |
| **HmacSHA512** | HMAC using SHA-512 | 64 bytes |
| **HmacSHA3-256** | HMAC using SHA3-256, if supported by provider | 32 bytes |

Exact algorithm names and support depend on the JDK, provider, and deployment environment. **HmacSHA256** is a common choice for many new systems. When selecting an algorithm, verify interoperability requirements, organizational cryptographic policy, and algorithms implemented by the provider.

Tag length is the algorithm's output length, not the key length. For example, HmacSHA256 produces a 32-byte tag; an application might generate a 256-bit HMAC key. Do not truncate tags arbitrarily. If a protocol requires truncated tags, the length must be explicitly defined, evaluated for required security strength, and enforced consistently on both sides.

JCA may also provide other MAC algorithms, such as AES-CMAC or Poly1305, depending on the provider. Applications should request the exact algorithm specified by the protocol and confirm the provider implements it.

## 4. Role of Mac in the JCA Architecture

JCA provides high-level API classes called **engine classes**. These classes define how an application requests a cryptographic service without depending directly on vendor-specific implementation code.

For MAC, the main components are:

- **javax.crypto.Mac:** application API used to initialize, feed data, and obtain authentication tags.
- **javax.crypto.MacSpi:** abstract Service Provider Interface (SPI) class extended by providers to perform MAC computations.
- **java.security.Provider:** registers algorithm names and service implementation classes.
- **SecretKey:** object representing the secret key used to initialize Mac.

Processing typically follows these steps:

1. The application calls **Mac.getInstance("HmacSHA256")**.
2. JCA locates a registered provider offering a MAC service for that algorithm.
3. The application calls **init(key)** to load the key into the Mac object.
4. The application feeds the message via **update(...)** or directly into **doFinal(...)**.
5. The provider executes the calculation and returns the authentication tag.

A specific provider can be requested using overloads accepting a provider name or Provider object. Specifying a provider is useful when deployment has compatibility or certification requirements or when keys reside in a security device. Otherwise, letting JCA choose a provider from system configuration generally keeps applications more flexible.

Providers may be pure Java software implementations or connect to an HSM/token via PKCS#11. When using an HSM, the SecretKey object can represent a key residing inside the device; the key does not necessarily need to be exported into application memory. The application still calls the Mac API, while the provider forwards operations into the protected boundary.

## 5. Basic Operations of the Mac Class

Key methods of **javax.crypto.Mac** include:

| Method | Role |
|---|---|
| **getInstance(algorithm)** | Creates a Mac instance for the requested algorithm |
| **init(key)** | Initializes computation with a secret key |
| **init(key, params)** | Initializes with a key and algorithm parameters if required |
| **update(data)** | Feeds all or part of a message |
| **doFinal()** | Finalizes computation and returns the MAC tag |
| **doFinal(data)** | Feeds data and finalizes computation |
| **reset()** | Resets the object to its initialized state |
| **getMacLength()** | Returns the tag length in bytes |
| **getAlgorithm()** | Returns the algorithm name |
| **getProvider()** | Returns the provider supplying the implementation |

The basic sequence is to create the object, initialize with a key, feed data, and call **doFinal**. Upon completion, the Mac object returns to its initialized state so it can perform another calculation with that key. When changing keys, call **init** again.

A Mac object must not be shared concurrently across multiple threads. Internal state mutates with every update and doFinal call. Create a separate instance per calculation or per independent processing thread.

## 6. Generating HMAC Keys Safely

MAC keys must be generated using JCA's cryptographic key generator or a trusted key management system. Never use user passwords directly as HMAC keys, and never construct keys by concatenating strings, timestamps, or general-purpose random numbers.

Example generating an HmacSHA256 key with **KeyGenerator**:

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class HmacKeys {
    private HmacKeys() {
    }

    public static SecretKey generate() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
        generator.init(256);
        return generator.generateKey();
    }
}
~~~

The example requests the generator to produce a 256-bit key. Support for specific key sizes depends on the provider. In production environments, verify key policy and deployed provider capabilities.

Once generated, keys must be stored using an appropriate mechanism. Depending on architecture, use KeyStore with **SecretKeyEntry**, KMS, or HSM. Restrict access by service and intended purpose. Never log keys, commit keys to source code, or transmit keys over unprotected channels.

For keys generated inside an HSM or KMS, prefer executing MAC operations directly on the key object supplied by the provider. Never call **getEncoded()** to export keys if the system is designed to keep keys non-exportable.

## 7. Creating and Verifying HMAC in Java

The following example illustrates generating an HMAC-SHA-256 tag and verifying a received tag. The key is passed in from a key management component; the example does not embed key material in source code.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class HmacService {
    private static final String ALGORITHM = "HmacSHA256";

    private HmacService() {
    }

    public static byte[] createTag(
            SecretKey key,
            byte[] message) throws GeneralSecurityException {

        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(key);
        return mac.doFinal(message);
    }

    public static boolean verifyTag(
            SecretKey key,
            byte[] message,
            byte[] receivedTag) throws GeneralSecurityException {

        if (receivedTag == null) {
            return false;
        }

        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(key);

        byte[] expectedTag = mac.doFinal(message);

        if (receivedTag.length != expectedTag.length) {
            return false;
        }

        return MessageDigest.isEqual(expectedTag, receivedTag);
    }
}
~~~

In this example:

- **Mac.getInstance(ALGORITHM)** asks JCA for an HmacSHA256 implementation.
- **mac.init(key)** binds the secret key to the computation.
- **mac.doFinal(message)** computes the tag across the entire message byte array.
- During verification, the application computes the expected tag itself and compares it against the received tag.
- **MessageDigest.isEqual** performs a comparison appropriate for digest/tag data, avoiding naive comparisons that exit immediately at the first differing byte.

Applications should specify valid tag length per the protocol. For full HmacSHA256, the tag is 32 bytes. If the protocol uses truncated tags, replace the length check with the standardized, security-reviewed fixed length. Never accept an arbitrary length dictated by the sender.

Do not convert MAC tags to strings to compare with **String.equals**. Keep data in byte form and use an appropriate comparison. If tags are transmitted in Base64 or hexadecimal, decode and validate the format before verifying.

## 8. Processing Large Messages Incrementally

It is not necessary to load an entire message into memory. Mac supports incremental updates through multiple **update** calls. This is useful when authenticating large files, network streams, or chunked data.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.security.GeneralSecurityException;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class HmacStream {
    private HmacStream() {
    }

    public static byte[] createTag(
            SecretKey key,
            InputStream input)
            throws GeneralSecurityException, IOException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);

        byte[] buffer = new byte[8192];
        int bytesRead;

        while ((bytesRead = input.read(buffer)) != -1) {
            mac.update(buffer, 0, bytesRead);
        }

        return mac.doFinal();
    }
}
~~~

This snippet assumes the input stream is managed and closed by the caller. Each update call passes only the actual number of bytes read into the calculation. Never pass the entire buffer when fewer bytes than the buffer size are read, as trailing bytes could contain stale data from an earlier read.

When verifying files, the recipient must compute the MAC over the exact byte sequence authenticated by the sender. If data is decompressed, transcoded, or normalized on one side prior to computation without doing the same on the other side, the tags will not match.

## 9. Authenticating the Right Data and Preventing Replay

A MAC only authenticates the bytes actually fed into the calculation. If an application only MACs the body while omitting routing information, user identity, HTTP method, or protocol version, an attacker can transplant a valid message into another context.

Therefore, define the exact structure of authenticated data. For an API request, MAC input might include:

- Protocol version and service identifier.
- Key ID or key version used for verification.
- Normalized HTTP method and path.
- Timestamp or nonce.
- Content-Type and other critical headers/fields.
- Body hash or full body per protocol rules.

Fields must be encoded in an unambiguous format. Do not merely concatenate arbitrary strings: for instance, field pairs ("ab", "c") and ("a", "bc") produce identical byte strings without delimiters or length fields. Use a defined canonical format, length-prefixed encoding before each field, or a schema-backed binary structure.

A MAC does not inherently prevent replay. An old message still carries a valid tag if its content and key remain unchanged. To prevent replay, the protocol must authenticate a nonce, timestamp, or sequence number alongside the message, while the receiver checks freshness and maintains necessary state to reject previously used values. Timestamps only work effectively when clocks and acceptance windows are properly managed.

## 10. Managing the MAC Key Lifecycle

HMAC security depends directly on key security. Accordingly, MAC deployments must adhere to the system's key management policy.

- **Key creation:** use KeyGenerator, KMS, or HSM with an appropriate cryptographic random source. Never use passwords or predictable data as keys.
- **Storage:** store keys as SecretKeyEntry or inside KMS/HSM. Protect backups and restrict read and usage permissions.
- **Provisioning:** grant permissions only to services that genuinely need to create or verify MACs. An alias or key ID is an identifier, not an authorization control.
- **Usage:** use the designated key and algorithm. Never reuse an HMAC key for symmetric encryption or other unrelated purposes.
- **Rotation:** generate a new key, include key ID or version in the protocol, switch producers to the new key, and preserve verification of legacy data during the transition window if policy requires.
- **Revocation:** when a key is compromised or no longer authorized, block access and transition to a new key. Assess messages previously authenticated with the compromised key.
- **Destruction:** remove keys from active stores and handle copies, backups, caches, or devices according to key destruction policy.

During rotation, the system may need to verify using both the current key and a bounded set of still-valid older keys. Each message should carry a key identifier so the receiver selects the right key per policy; this identifier must be included in the MAC-authenticated input so an attacker cannot swap the key ID while preserving a valid tag. Limit the number of accepted older keys and transition window; never try every available key unboundedly, as that increases risk and processing cost.

When deriving multiple keys from a root key, use a suitable KDF with distinct derivation labels for each purpose, algorithm, and service. Never pass the same raw key value to both MAC and encryption merely because both APIs accept a SecretKey.

## 11. Common Mistakes and Mitigations

| Mistake | Impact | Mitigation |
|---|---|---|
| Using SHA-256 instead of HMAC-SHA-256 | No secret-based authentication; attackers can recompute hashes | Use a keyed MAC algorithm such as HmacSHA256 |
| Using passwords or fixed strings as keys | Predictable keys, recoverable from source code or configuration | Generate keys using KeyGenerator or KMS/HSM |
| Comparing tags with standard equality | Can create timing side channels revealing differing byte positions | Use MessageDigest.isEqual and validate tag format |
| Failing to authenticate critical metadata | Valid messages can be shifted to a different context | Include identifying and contextual fields in MAC input |
| Assuming MAC inherently prevents replay | Attackers can resend old messages and tags | Authenticate nonce/timestamp/sequence number and track state |
| Sharing a Mac instance across threads | update/doFinal state can interleave | Create a dedicated Mac instance per calculation or thread |
| Reusing a MAC key across multiple purposes | Increases compromise blast radius and breaks protocol boundaries | Use dedicated keys or derive purpose-specific keys |
| Deleting old keys immediately upon creating new ones | Cannot verify valid data produced prior to rotation | Plan transition windows and verification retention for old keys |
| Selecting an algorithm without checking providers | Application may fail when deployed to another environment | Verify algorithms and providers in target environments |

## 12. Secure Implementation Principles

- Prefer HMAC with a modern policy-approved hash algorithm, such as HmacSHA256.
- Use random keys of appropriate strength and store them in KeyStore, KMS, or HSM.
- Authenticate all security-relevant data accurately, including metadata, version, and context identifiers.
- Use MessageDigest.isEqual to compare tags; validate length and format per protocol.
- Add nonces, timestamps, or sequence numbers if replay protection is required.
- Never use MAC in place of encryption when confidentiality is needed.
- Never invent custom encryption-and-MAC combinations; prefer AEAD when both confidentiality and authentication are required.
- Never share a stateful Mac object across threads.
- Design key IDs, rotation workflows, old-key acceptance windows, and compromise response procedures.
- Log key usage events as needed, without logging secret keys, sensitive tags, or replayable authentication material.

In the Java architecture, Mac serves as the junction between JCA APIs and provider-managed key material. When applications respect this boundary, they can swap providers or migrate keys to an HSM/KMS without rewriting message authentication logic. Crucially, algorithms, message formats, verification rules, and key lifecycle policies must be consistently agreed upon across all participating components.
