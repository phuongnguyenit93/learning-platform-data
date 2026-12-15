# Distinguishing Context Data (info) and Additional Authenticated Data (AAD)

HPKE (Hybrid Public Key Encryption) coordinates three cryptographic components: a key encapsulation mechanism (KEM), a key derivation function (KDF), and an authenticated encryption with associated data algorithm (AEAD). When using HPKE, applications can supply two kinds of auxiliary data that are easily confused:

- **Context data (info):** fed into the key schedule when establishing the HPKE context. It binds the derived keys to the application's purpose or context.
- **Additional authenticated data (AAD):** fed into each AEAD encryption/decryption operation. AAD is not encrypted, but is authenticated along with the ciphertext to detect metadata tampering.

Java 26 adds the standard HPKE API via **Cipher** with the algorithm name **HPKE** and class **HPKEParameterSpec**. The API belongs to module **java.base**, is marked **Since: 26**, and is a stable Java SE API—not preview or incubator. JDK 27 continues to supply this API. What matters in implementation is passing the right data at the right stage, ensuring both sides reconstruct identical bytes, and preserving message order within an HPKE context.

## 1. How does HPKE establish a context?

In RFC 9180, HPKE splits the process into two phases:

1. **Context setup:** the KEM establishes a shared secret between sender and recipient; the KDF uses the shared secret and parameters to derive keys, base nonce, and exporter secret.
2. **Message exchange:** AEAD uses the context's internal key and nonce to encrypt or decrypt plaintext while authenticating AAD.

Core parameters include:

| Component | Role |
|---|---|
| KEM | Agrees on a shared secret and produces a key encapsulation message |
| KDF | Derives keys and secret values from the shared secret |
| AEAD | Encrypts plaintext and authenticates ciphertext along with AAD |
| info | Binds the key schedule to an application-defined context |
| AAD | Binds per-message metadata to AEAD verification |
| enc | Public key encapsulation message sent by sender to recipient |

In Java, the sender creates a Cipher in encrypt mode using the recipient's public key. The recipient creates a Cipher in decrypt mode using the matching private key and supplies the encapsulation message produced by the sender.

HPKE does not require the application to invent a fresh IV for each message. The context maintains an internal sequence number and derives a distinct nonce for each encryption/decryption. This avoids nonce reuse as long as the application follows the context's message order.

## 2. What is context data info used for?

Per RFC 9180, info is application-supplied data fed into the key schedule to bind derived keys to a specific usage context. You can view info as a cryptographic domain-separation label: using the same public key and same suite with different info values yields different key contexts.

For example, an application might use info to distinguish:

- Protocol name and protocol version.
- Data purpose, such as order payload or backup archive.
- Message format version.
- Tenant or business channel context, if both sides agree on that exact value.

Example of a context label:

    byte[] info = "com.example.orders|v1|order-payload"
            .getBytes(StandardCharsets.UTF_8);

This information is not a secret key. Observers can know the info value if the application transmits it in the protocol. Security comes from the HPKE key schedule and the private key, not from keeping the info string secret.

### Important rules

- Sender and recipient must supply **the exact same byte sequence for info**.
- info is chosen when building HPKEParameterSpec and applies to the entire context initialized from those parameters.
- info is not AAD and is not automatically embedded in each ciphertext.
- If the two sides use different info, the key schedule produces different output; the recipient cannot authenticate/decrypt the ciphertext.
- If no dedicated context data is needed, use HPKEParameterSpec.of(...) with the default empty info. Never call withInfo() with an empty array; the API throws IllegalArgumentException.
- withInfo(byte[]) requires a non-null, non-empty value; the API copies the input array to guard against mutation after creating the parameters.
- For RFC 9180 interoperability, Oracle recommends limiting info to at most 64 bytes.

Do not put large structures or per-message varying data into info. Data that changes per message belongs in AAD or plaintext depending on confidentiality needs.

## 3. What is Additional Authenticated Data (AAD) used for?

AAD is metadata authenticated by AEAD alongside ciphertext, yet **not encrypted**. Observers can read AAD, but modifying AAD before delivering the ciphertext to the recipient causes authentication to fail.

Good candidates for AAD include:

- Message sequence number.
- Message type or content type.
- Header version.
- Stream ID or transaction ID that does not require confidentiality.
- Routing fields or public metadata that must be bound to the encrypted content.

For example, a packet has a public header carrying sequence number and message type. The application feeds those exact header bytes into AAD. Upon receipt, the recipient reads the header and reconstructs or feeds those exact header bytes as AAD before decrypting the ciphertext. If the header was tampered with, the AEAD tag is no longer valid.

AAD is not automatically stored inside the ciphertext. The application protocol must transport that metadata or guarantee both sides can reconstruct the exact same bytes.

### Using AAD in Java

Java provides overloads of **Cipher.updateAAD(...)**:

- updateAAD(byte[]) takes the entire byte array.
- updateAAD(byte[], offset, length) takes a slice of the array.
- updateAAD(ByteBuffer) takes the remaining bytes of the buffer.

With AEAD, supply all AAD for each message **before** calling update(...) or doFinal(...) to process plaintext/ciphertext. HPKE in Java allows repeated doFinal() calls on the same context; each call can be preceded by updateAAD(...) and update(...).

Sender and recipient must supply identical AAD for a given message. Differing by a single byte, field order, or number/string encoding causes authentication to fail.

## 4. Comparing info and AAD

| Criterion | info | AAD |
|---|---|---|
| When used | When setting up the HPKE context/key schedule | Before each encryption or decryption of a message |
| Java API | HPKEParameterSpec.withInfo(byte[]) | Cipher.updateAAD(byte[]) |
| Scope | Entire context | Per message |
| Purpose | Domain separation and binding key usage purpose | Authenticating metadata accompanying ciphertext |
| Must match on both sides? | Yes, identical info bytes | Yes, identical AAD bytes per message |
| Encrypted? | Not a payload; not automatically transported | No |
| What if altered? | Key schedule mismatch; decryption/authentication fails | Invalid AEAD tag; decryption fails |
| Can change between messages in one context? | No; changing info requires a new context | Yes; each message has its own AAD |
| Should contain | Protocol name, version, context purpose | Sequence, message type, public header |
| Should not be used for | Secrets, payloads, per-message varying metadata | Secrets or data that must remain confidential |

A helpful mnemonic:

- **info answers:** "For what purpose was this cryptographic context created?"
- **AAD answers:** "Which public metadata must be authenticated along with this message?"

Do not use info in place of AAD for headers that change per message. Do not use AAD in place of info when separating keys across protocols or usage purposes.

## 5. Creating an HPKE context with info in JDK 26

The example below uses the algorithm suite defined in Java 26:

- KEM: DHKEM(X25519, HKDF-SHA256).
- KDF: HKDF-SHA256.
- AEAD: AES-128-GCM.

This is a standard ciphersuite in RFC 9180. Oracle JDK 26 implements HPKE in SunJCE and supports the RFC 9180 KEM/KDF/AEAD identifiers. With other providers, verify the actual set of supported algorithms.

    import java.nio.charset.StandardCharsets;
    import java.security.KeyPair;
    import java.security.KeyPairGenerator;
    import java.util.Arrays;
    import javax.crypto.Cipher;
    import javax.crypto.spec.HPKEParameterSpec;

    public class HpkeInfoExample {
        public static void main(String[] args) throws Exception {
            // Recipient generates an X25519 key pair and publishes the public key.
            KeyPairGenerator generator =
                    KeyPairGenerator.getInstance("X25519");
            KeyPair recipientKeys = generator.generateKeyPair();

            // Context label matching on sender and recipient.
            byte[] info = "com.example.orders|v1|order-payload"
                    .getBytes(StandardCharsets.UTF_8);

            HPKEParameterSpec senderParameters =
                    HPKEParameterSpec.of(
                            HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                            HPKEParameterSpec.KDF_HKDF_SHA256,
                            HPKEParameterSpec.AEAD_AES_128_GCM
                    ).withInfo(info);

            Cipher sender = Cipher.getInstance("HPKE");
            sender.init(
                    Cipher.ENCRYPT_MODE,
                    recipientKeys.getPublic(),
                    senderParameters
            );

            // This is the KEM encapsulation message, not an AEAD nonce
            // that the application has to manage itself.
            byte[] encapsulation = sender.getIV();

            HPKEParameterSpec recipientParameters =
                    HPKEParameterSpec.of(
                            HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                            HPKEParameterSpec.KDF_HKDF_SHA256,
                            HPKEParameterSpec.AEAD_AES_128_GCM
                    )
                    .withInfo(info)
                    .withEncapsulation(encapsulation);

            Cipher recipient = Cipher.getInstance("HPKE");
            recipient.init(
                    Cipher.DECRYPT_MODE,
                    recipientKeys.getPrivate(),
                    recipientParameters
            );

            byte[] plaintext = "Order ORD-2026-001"
                    .getBytes(StandardCharsets.UTF_8);

            byte[] ciphertext = sender.doFinal(plaintext);
            byte[] recovered = recipient.doFinal(ciphertext);

            if (!Arrays.equals(plaintext, recovered)) {
                throw new IllegalStateException("HPKE round trip failed");
            }
        }
    }

In a real protocol, the sender transmits the encapsulation alongside the ciphertext to the recipient. The recipient needs the right matching private key, algorithm identifiers, and info. Encapsulation is public KEM-step data; it is not secret and does not need separate encryption.

The Cipher.getIV() method carries a generic JCA name, yet for HPKE it returns the key encapsulation message. When initializing the recipient, pass that value into HPKEParameterSpec.withEncapsulation(byte[]).

## 6. Adding AAD for each message

AAD should be encoded into a well-defined byte structure. Avoid naive string concatenation such as tenant + sequence + type without delimiters or length prefixes, since different field combinations can produce the same byte string.

This example uses a fixed header consisting of:

- 8-byte sequence number (big-endian).
- 1-byte message type.

    import java.nio.ByteBuffer;

    static byte[] makeAad(long sequence, byte messageType) {
        return ByteBuffer.allocate(Long.BYTES + Byte.BYTES)
                .putLong(sequence)
                .put(messageType)
                .array();
    }

Sender and recipient must invoke the helper with the same format and values. If the protocol already has a serialized binary header, the exact sent/received header bytes can serve as AAD, provided both sides authenticate the same representation.

### Example with two messages in the same context

Once sender and recipient are initialized as in the previous example, multiple messages can be encrypted sequentially:

    byte[] message1 = "Create order".getBytes(StandardCharsets.UTF_8);
    byte[] aad1 = makeAad(0L, (byte) 1);

    sender.updateAAD(aad1);
    byte[] ciphertext1 = sender.doFinal(message1);

    recipient.updateAAD(aad1);
    byte[] recovered1 = recipient.doFinal(ciphertext1);

    byte[] message2 = "Confirm payment".getBytes(StandardCharsets.UTF_8);
    byte[] aad2 = makeAad(1L, (byte) 2);

    sender.updateAAD(aad2);
    byte[] ciphertext2 = sender.doFinal(message2);

    recipient.updateAAD(aad2);
    byte[] recovered2 = recipient.doFinal(ciphertext2);

Each doFinal() is one complete HPKE message. The corresponding AAD must be supplied before that message's doFinal(). After doFinal() completes, the HPKE Cipher can continue processing the next message on the same context; the internal nonce is derived from the sequence counter.

In the example, sequences 0 and 1 are included in header/AAD to authenticate metadata and reflect the ordering the application must maintain. The sequence inside AAD does not directly drive the HPKE nonce; the nonce is managed internally by the HPKE context. Including the sequence in AAD enables the recipient to detect and verify the header per the application protocol.

## 7. Why must message order be preserved?

An HPKE context is stateful. Sender and recipient advance together through an internal sequence counter:

- The first message uses a nonce derived from sequence 0.
- The next message uses a nonce derived from sequence 1.
- Subsequent messages continue incrementing the sequence per RFC 9180 rules.

Therefore, the recipient must decrypt the exact count and exact order of ciphertexts produced by the sender in that context.

If the application loses, skips, or reorders a ciphertext, the two sides fall out of sequence alignment. Subsequent messages will fail to decrypt with matching nonces and AEAD authentication will fail. RFC 9180 does not design multi-message HPKE contexts to self-recover from packet loss.

Protocol-level handling:

1. Include the sequence number in the public header and AAD.
2. Feed ciphertexts to the same context strictly in the agreed order.
3. If packet loss, sequence mismatch, or loss of context synchronization is detected, establish a new HPKE context per protocol rules.
4. Never skip a record and continue using the old context as if the sequence still matched.

If the system transports over a network prone to reordering/loss, it needs appropriate framing, retransmission, or context re-establishment mechanisms. Never assume HPKE provides reliable delivery by itself.

## 8. AAD is authenticated, not kept secret

AAD is public data. An observer can inspect headers/AAD even without being able to read the plaintext. AEAD only ensures AAD cannot be modified undetected when the recipient verifies the ciphertext.

Appropriate AAD examples:

- Message type = 2.
- Sequence number = 105.
- Protocol version = 1.
- Content type = application/json.

Inappropriate examples:

- Passwords.
- Access tokens.
- Private customer details.
- Content needing confidentiality that is omitted from plaintext.

If metadata requires confidentiality, place it inside the plaintext so HPKE encrypts it. You may include a public counterpart of metadata in AAD to bind it to the ciphertext, but never confuse AAD with encrypted data.

When the recipient decrypts, if either ciphertext or AAD was modified, the AEAD tag is invalid and Cipher throws an authentication error, typically AEADBadTagException. The application must never use plaintext from a failed decryption.

## 9. info and AAD do not replace sender identity authentication

An important security distinction: info and AAD bind data to a context or ciphertext, but do not inherently verify who sent the message.

HPKEParameterSpec.of(...) creates a default configuration in **mode_base**. Base mode encrypts for the recipient without authenticating sender identity. Anyone holding the recipient's public key can create a valid HPKE ciphertext in base mode.

If the business logic requires authenticating the sender, consider the RFC 9180 modes:

| Mode | Java parameter | Meaning |
|---|---|---|
| Base | HPKEParameterSpec.of(...) | Does not authenticate sender identity |
| PSK | withPsk(psk, pskId) | Both sides share a pre-shared key |
| Auth | withAuthKey(...) | Sender uses its own private key; recipient uses matching public key |
| AuthPSK | withPsk(...) and withAuthKey(...) | Combines PSK with asymmetric key authentication |

Not all KEMs support Auth/AuthPSK mode. The Java API may accept withAuthKey(), yet Cipher initialization will fail if the KEM does not support that mode. Check provider documentation and test with the exact suite.

RFC 9180 requires a PSK to have at least 32 bytes of entropy; the PSK identifier must be configured consistently. Never take a short user password and pass it straight into withPsk() as if it were a strong random key.

## 10. Common mistakes when using info and AAD

| Symptom | Possible cause | How to check |
|---|---|---|
| Recipient fails to decrypt on the very first ciphertext | Mismatched info, non-matching private key, wrong encapsulation, different suite, or tampered ciphertext | Compare HPKE parameters and info bytes; verify encapsulation/key/ciphertext |
| Only the second message onward fails | Sender/recipient called doFinal a different number of times or out of order | Log protocol-level sequence and inspect processing order |
| Only certain message types fail | AAD serialized differently or message type mismatched | Compare actual AAD bytes on both sides |
| AEADBadTagException | Ciphertext or AAD does not match current context/sequence | Discard plaintext; check headers, info, context, and ordering |
| InvalidAlgorithmParameterException on init | Provider does not support chosen KEM/KDF/AEAD or mode | Check provider, key type, and algorithm identifiers |
| InvalidKeyException on init | Incompatible key type or missing encapsulation on recipient | Verify public/private keys and withEncapsulation |
| IllegalStateException on updateAAD | Cipher uninitialized, wrong mode, or AAD called after message data processing started | Call updateAAD before update/doFinal for each message |

Compare actual byte values, not merely printed strings in logs. Two strings that look identical can still differ in encoding, normalization, or byte representation.

## 11. Testing context and AAD correctness

Dedicated tests should catch configuration errors before deploying HPKE in a real protocol:

| Test | Action | Expected result |
|---|---|---|
| Basic round trip | Same info, same suite, same encapsulation, and plaintext | Recipient recovers exact plaintext |
| Wrong info | Recipient uses different info from sender | Decryption/authentication fails |
| Wrong AAD | Modify one byte of AAD before decrypting | Invalid AEAD tag |
| Tampered ciphertext | Modify one byte of ciphertext | Invalid AEAD tag |
| Wrong encapsulation | Use an encapsulation not from this context | Init or decryption fails |
| Wrong message type | Recipient builds AAD with a different type | Authentication fails |
| Wrong sequence | Decrypt record out of order | Authentication fails |
| Dropped record | Drop one ciphertext and process the next on the same context | Context sequence diverges; protocol recovery needed |
| Multiple in-order messages | Call updateAAD/doFinal sequentially on both Ciphers | All messages decrypt properly |

Do not test only a single doFinal(). Reusing an HPKE context across multiple messages is a key API capability and must be tested in proper sequence.

## 12. Checking provider and compatibility

HPKEParameterSpec defines standard identifier constants, yet the API specification allows an HPKE implementation to support only a subset of KEM/KDF/AEAD or add custom identifiers. Never assume every Java provider supports every suite.

In Oracle JDK 26, release notes confirm HPKE implementation and support for the KEM, KDF, and AEAD identifiers defined in RFC 9180. SunJCE documentation lists HPKE, DHKEM for EC/XDH keys, and HKDF-SHA256/SHA384/SHA512. Still, applications running on third-party providers or custom runtimes must test on the actual target environment.

You can check the selected provider:

    Cipher hpke = Cipher.getInstance("HPKE");
    System.out.println("HPKE provider: " + hpke.getProvider().getName());

Use the standard algorithm name without pinning a provider name unless there is a specific deployment reason. If hardware key protection or a specialized provider is needed, verify that the provider supports HPKE and the right KEM/key type.

Common errors:

- NoSuchAlgorithmException: the runtime lacks a provider registering a Cipher named HPKE.
- InvalidKeyException: no HPKE implementation supports the provided key type or required parameters are missing.
- InvalidAlgorithmParameterException: the suite or mode is rejected by the provider.
- AEADBadTagException: message authentication failed; possible causes are mismatched ciphertext, AAD, info, or sequence.

## 13. Security principles for protocol design

1. Use info to domain-separate contexts by protocol, version, and intended purpose.
2. Standardize the byte format of info and AAD; avoid non-deterministic serialization order.
3. Use AAD for public headers requiring authentication, never for secret data.
4. Put sequence numbers and message types in AAD when they are part of framing.
5. Never reuse the same context concurrently from multiple threads unless the application serializes Cipher operations.
6. Preserve exact ciphertext counts and ordering on the recipient side.
7. Establish a new context if the protocol needs to recover from packet loss or sequence drift.
8. Never treat info or AAD as proof of sender identity authentication.
9. Choose Auth/PSK modes when sender authentication is required; verify KEM/provider support.
10. Never log private keys, PSKs, plaintexts, or sensitive data.
11. Handle AEADBadTagException as an authentication failure; never pass unauthenticated data to business layers.
12. Choose KEM/KDF/AEAD according to cryptographic policies and peer interoperability.

## 14. Compiling and running on JDK 26

HPKEParameterSpec and Cipher belong to module java.base. This is a stable Java SE API since JDK 26, so preview flags or incubator modules are not needed.

Compile:

    javac --release 26 -encoding UTF-8 -d out src/HpkeInfoExample.java

Run:

    java -cp out HpkeInfoExample

JDK 27 continues to include HPKEParameterSpec and support the HPKE Cipher. In deployment, always verify the concrete suite and provider rather than relying solely on the Java version.

## Official documentation

- [Java SE 26 API — HPKEParameterSpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html): defines info, PSK, authentication keys, encapsulation, algorithm identifiers, and multi-doFinal behavior.
- [Java SE 26 API — Cipher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html): updateAAD, order of feeding AAD to AEAD, and tag verification.
- [Oracle — JCA Reference Guide, Securely Exchanging Messages with HPKE](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html): HPKE examples with X25519, info, encapsulation, and authenticated modes.
- [Oracle — JDK 26 Release Notes, Hybrid Public Key Encryption](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirms HPKE Cipher and HPKEParameterSpec were added in JDK 26.
- [Oracle — JDK 26 Providers Documentation](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html): SunJCE support for HPKE, DHKEM, HKDF, and cryptographic services.
- [Java SE 27 API — HPKEParameterSpec](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html): confirms the API remains in JDK 27.
- [Oracle — JDK 27 JCA Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): HPKE guide in JDK 27.
- [RFC 9180 — Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html): defines info in the key schedule, AAD in Seal/Open, sequence counters, message ordering, and HPKE modes.

HPKE in JDK 26 is a stable API, not preview. Use info once to identify a context's purpose; use AAD for per-message public metadata; keep byte representations and message order consistent on both sides. Neither replaces sender identity authentication or application-protocol framing and recovery design.
