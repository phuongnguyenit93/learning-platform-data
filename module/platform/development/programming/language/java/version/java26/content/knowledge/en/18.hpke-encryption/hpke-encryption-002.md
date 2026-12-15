# Relationship Between KEM, KDF, and AEAD

Hybrid Public Key Encryption (HPKE) combines three cryptographic primitives into a complete public-key encryption scheme: **KEM** establishes a shared secret between sender and recipient, **KDF** turns the shared secret into context-bound keys and nonces, and **AEAD** uses that symmetric key to encrypt and authenticate each message. These three components complement one another; none of them can replace the other two on its own.

In Java 26, you can use `Cipher.getInstance("HPKE")` directly with `HPKEParameterSpec` to implement RFC 9180. The JDK manages KEM encapsulation/decapsulation, the HKDF key schedule, AEAD, and the nonce counter within an HPKE context. This is a stable Java SE API available since Java 26, not a preview or incubator feature. RFC 9180 is an IRTF Informational document, not an Internet Standards Track specification; it defines the ciphersuites and behavior implemented by the JDK's HPKE API. [JDK 26 Release Notes — Hybrid Public Key Encryption](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) · [Java 26 `HPKEParameterSpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html) · [Java Cryptography Architecture Reference Guide — HPKE](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html) · [RFC 9180 status](https://www.rfc-editor.org/rfc/rfc9180.html).

## 1. How does HPKE combine the three primitives?

An HPKE ciphersuite is a triple `(KEM, KDF, AEAD)`. Each component has a distinct responsibility:

| Component | Primary inputs | Outputs | Role |
|---|---|---|---|
| **KEM — Key Encapsulation Mechanism** | Recipient's public key; recipient uses the corresponding private key. | A shared secret and an encapsulation message `enc`. | Establishes a shared secret over an insecure channel without transmitting the shared secret directly. |
| **KDF — Key Derivation Function** | Shared secret, optional PSK, `info`, and ciphersuite context. | AEAD key, base nonce, and exporter secret. | Derives properly sized keys, separates purposes, and binds them to application context. |
| **AEAD — Authenticated Encryption with Associated Data** | Key, nonce, plaintext, and AAD. | Ciphertext with an authentication tag. | Encrypts content and detects tampering. |

Basic flow:

```text
SENDER                                                  RECIPIENT
recipient's public key                                  recipient's private key
        |                                                       |
        v                                                       |
KEM.Encap(pkR)                                                  |
  |                                                             |
  +--> shared_secret                                            |
  +--> enc (public encapsulation message) --------------------->|
        |                                                       v
        |                                                KEM.Decap(enc, skR)
        |                                                       |
        +---------------- shared_secret <-----------------------+
        |                                                       |
        v                                                       v
        KDF / HPKE key schedule (same suite, info, mode, PSK)
        |                                                       |
        +--> AEAD key                                           +--> AEAD key
        +--> base_nonce                                         +--> base_nonce
        +--> exporter_secret                                    +--> exporter_secret
        |                                                       |
        v                                                       v
AEAD.Seal(key, nonce, aad, plaintext)                 AEAD.Open(key, nonce, aad, ciphertext)
        |                                                       |
        +--> ciphertext + tag --------------------------------->+
                                                                |
                                                                v
                                                         authenticated plaintext
```

The sender transmits `enc` along with the ciphertext to the recipient. `enc` is not a private key, not the shared secret, and not the message ciphertext. It is public data enabling the recipient to use its private key to recover the same shared secret.

The KDF ensures both sides derive the same keys and nonces from the shared secret and matching parameters. AEAD then processes each message. HPKE never sends AES keys directly over the network.

## 2. KEM: establishing a shared secret without sending a secret

The KEM handles the shared-secret establishment step. With DHKEM using X25519, the process can be pictured as follows:

1. The recipient already has a key pair `(skR, pkR)` and publishes `pkR` over a channel the sender can verify.
2. The sender generates a fresh ephemeral key pair `(skE, pkE)`.
3. The sender computes Diffie-Hellman between `skE` and `pkR`, then applies an internal Extract-and-Expand step inside DHKEM to produce `shared_secret`.
4. The sender serializes `pkE` into the encapsulation message `enc` and sends `enc` to the recipient.
5. The recipient uses `skR` and `enc` to recompute the same shared secret.

```text
Sender:    DH(skE, pkR) -> KEM internal KDF -> shared_secret
           pkE          -> serialize        -> enc

Recipient: DH(skR, pkE extracted from enc) -> KEM internal KDF -> shared_secret
```

The KEM only establishes a shared secret. It does not encrypt arbitrary-length payloads and does not produce an authentication tag for messages. Payload encryption belongs to AEAD.

### `enc` is public data that must be transmitted

The recipient needs `enc` to decapsulate. With DHKEM, the encapsulation typically contains the sender's ephemeral public key. This data does not need to be kept secret, but it must be delivered intact and paired with the right ciphertext/context. If an application supports multiple recipient keys, the envelope must carry a key identifier or key version so the recipient picks the right private key.

Do not confuse `enc` with an AEAD nonce. In Java HPKE, `senderCipher.getIV()` returns the **KEM encapsulation message** per the `HPKEParameterSpec` contract; it is not an AES-GCM nonce that the application has to manage itself.

### KEM in Java

Java has had the standalone `javax.crypto.KEM` API since Java 21 (JEP 452) for key encapsulation/decapsulation. Java 26 adds the complete HPKE Cipher. When using `Cipher.getInstance("HPKE")`, the application does not need to call `KEM.getInstance(...)` and manually wire KDF and AEAD steps. The HPKE Cipher executes full RFC 9180 according to the selected ciphersuite.

## 3. KDF: turning a shared secret into usable keys

The shared secret from the KEM is raw input material for the key schedule. You should not take the first few bytes of a shared secret and use them directly as an AES key. The KDF derives keys of the required size while binding the output to the algorithms, mode, and application context.

RFC 9180 uses HKDF (HMAC-based Extract-and-Expand Key Derivation Function). Its two main stages are:

- **Extract:** takes input keying material (IKM) and a salt to produce a fixed-size pseudorandom key (PRK).
- **Expand:** takes the PRK, context `info`, and a requested length to produce output keying material of the needed size.

In the HPKE key schedule, the KDF derives at minimum:

| Value | Purpose |
|---|---|
| `key` | AEAD key used to encrypt/decrypt messages. |
| `base_nonce` | Base value used to form distinct per-message nonces within the context. |
| `exporter_secret` | Root secret for applications that need to export additional key material for a specified exporter context. |

`exporter_secret` is part of the HPKE context in RFC 9180. Java 26 `HPKEParameterSpec` does not provide an accessor to read this value directly; do not reconstruct the key schedule outside the HPKE Cipher just to obtain it. If your application needs an HPKE exporter, verify whether your API/provider exposes that capability or use an RFC-tested HPKE implementation.

The KDF also incorporates the mode, PSK identifier, and `info` into the key schedule context. Thus, both sides must agree on the ciphersuite, mode, PSK/PSK ID, and `info`; mismatching even a single parameter causes both sides to derive different keys and decryption to fail.

### Why does DHKEM contain HKDF in its name while the ciphersuite also selects a KDF?

This is the most common point of confusion when reading algorithm names:

```text
KEM identifier: DHKEM(X25519, HKDF-SHA256)
                         |
                         +-- HKDF used inside DHKEM to process DH output

HPKE KDF identifier: HKDF-SHA256
                         |
                         +-- HKDF used in the HPKE key schedule to derive
                             AEAD key, base_nonce, and exporter_secret
```

Those are two separate KDF roles, even when both use HKDF-SHA256. RFC 9180 uses `suite_id` and domain-separation labels: KDF calls inside the KEM are bound to the `KEM` domain, while the overall key schedule is bound to the `HPKE` domain and the full ciphersuite. Consequently, inputs for the two purposes are never mixed merely because they share the HKDF algorithm.

### `info` binds keys to application context

`info` is application-supplied data that binds the key schedule to a specific protocol or purpose, such as a protocol name, message format version, or business stream identifier. Both sides must supply the exact same byte sequence.

`info` is neither AAD nor an encrypted secret message. It participates in key derivation; if both sides use different values, the derived keys differ. Java 26 `HPKEParameterSpec.withInfo(byte[])` requires a non-empty array; RFC 9180 recommends keeping `info` to at most 64 bytes for interoperability.

## 4. AEAD: encrypting and authenticating each message

AEAD takes the symmetric key derived by the KDF, the message nonce, the plaintext, and optional Additional Authenticated Data (AAD). It produces ciphertext plus an authentication tag. Upon decryption, AEAD checks the tag before accepting the plaintext.

| Input | Secret? | Role |
|---|---|---|
| AEAD key | Yes. | Protects confidentiality and integrity. |
| Nonce | Does not need to be secret. | Distinguishes each encryption under the same key; must be unique as required by AEAD. |
| Plaintext | May contain secret data. | Content to be encrypted. |
| AAD | Not encrypted. | Authenticated alongside ciphertext, e.g., header, message type, or protocol version. |
| Ciphertext + tag | Can traverse a public network. | Encrypted data; the tag enables tamper detection. |

AAD is not encrypted, so observers can still read AAD. If AAD changes or ciphertext/tag is modified, AEAD verification fails. Never treat plaintext as valid data when decryption reports an authentication error.

### Nonces are managed by the HPKE context

RFC 9180 derives each message nonce from `base_nonce` and the context's sequence number. In Java 26, the HPKE Cipher manages the sequence counter internally and uses a distinct nonce for each `doFinal` call. Therefore, applications do not pass IVs/nonces manually as they do when using `AES/GCM/NoPadding` directly.

Do not reuse the same HPKE context in a way that breaks sequence-number synchronization. Sender and recipient must process the same number of messages in the exact same order. If a message is lost, duplicated, or processed out of order, the two sides can lose nonce synchronization; the application protocol must specify how to recover or establish a new context.

### `EXPORT_ONLY` is not an AEAD for payload encryption

RFC 9180 defines an `EXPORT_ONLY` identifier for cases that only need an exporter secret. It does not provide `Seal`/`Open` operations to encrypt messages. If the goal is encrypting payloads, choose an AEAD such as AES-GCM or ChaCha20-Poly1305.

## 5. Ciphersuite: choosing all three components properly

An HPKE ciphersuite is a triple of KEM, KDF, and AEAD. Parties must agree on the same identifiers. Changing just one component alters the key schedule and encryption output.

Java 26 `HPKEParameterSpec` defines identifiers per RFC 9180:

| Group | Java constant | Algorithm |
|---|---|---|
| KEM | `KEM_DHKEM_X25519_HKDF_SHA256` | DHKEM with X25519 and internal HKDF-SHA256. |
| KEM | `KEM_DHKEM_X448_HKDF_SHA512` | DHKEM with X448 and internal HKDF-SHA512. |
| KEM | `KEM_DHKEM_P_256_HKDF_SHA256` | DHKEM with NIST P-256. |
| KEM | `KEM_DHKEM_P_384_HKDF_SHA384` | DHKEM with NIST P-384. |
| KEM | `KEM_DHKEM_P_521_HKDF_SHA512` | DHKEM with NIST P-521. |
| KDF | `KDF_HKDF_SHA256` | HKDF-SHA256 for the HPKE key schedule. |
| KDF | `KDF_HKDF_SHA384` | HKDF-SHA384 for the HPKE key schedule. |
| KDF | `KDF_HKDF_SHA512` | HKDF-SHA512 for the HPKE key schedule. |
| AEAD | `AEAD_AES_128_GCM` | AES-128-GCM. |
| AEAD | `AEAD_AES_256_GCM` | AES-256-GCM. |
| AEAD | `AEAD_CHACHA20_POLY1305` | ChaCha20-Poly1305. |
| AEAD | `EXPORT_ONLY` | Secret exporter only; does not encrypt payloads. |

Oracle JDK 26 Release Notes state that the JDK implementation supports the KEM, KDF, and AEAD identifiers defined in RFC 9180. However, the `HPKEParameterSpec` Javadoc allows another HPKE Cipher implementation to support only a subset or none of those identifiers. Applications should verify the actual provider/JDK and test interoperability with the peer.

Do not pick a ciphersuite by arbitrarily mixing algorithms just because constant names exist. Choose a suite defined by the RFC, supported by the provider, and approved by the system's security policy.

## 6. Four HPKE modes and authentication semantics

RFC 9180 defines four modes. `HPKEParameterSpec.of(kemId, kdfId, aeadId)` creates a default configuration in **Base mode**.

| Mode | Additional inputs | What the recipient can verify |
|---|---|---|
| **Base** | Only the recipient's public key. | Content can only be decrypted by the holder of the corresponding private key; does not authenticate sender identity. |
| **PSK** | Both sides hold the same pre-shared key and `psk_id`. | Sender knows the PSK provisioned for the communicating group. |
| **Auth** | Sender uses an authentication private key; recipient has the corresponding public key. | Sender proves possession of an asymmetric private key per KEM authenticated mode. |
| **AuthPSK** | Both a PSK and an asymmetric authentication key. | Combines PSK and asymmetric key authentication. |

In Java:

- Base: use `HPKEParameterSpec.of(...)`.
- PSK: additionally call `.withPsk(psk, pskId)` on both sides.
- Auth: additionally call `.withAuthKey(...)`; sender passes its own private key, recipient passes the sender's public key.
- AuthPSK: use both `.withPsk(...)` and `.withAuthKey(...)` according to each side's role.

Not every KEM supports Auth/AuthPSK. `withAuthKey` creates a parameter spec without guaranteeing the KEM/provider supports that mode; an error may appear during Cipher initialization as `InvalidAlgorithmParameterException`.

### PSK must be a strong random key, not a password

RFC 9180 requires a PSK to have at least 32 bytes of entropy. `HPKEParameterSpec.withPsk` in Java 26 also rejects keys shorter than 32 bytes and empty `psk_id` values; the RFC recommends capping key and identifier sizes at 64 bytes for interoperability. Never use a user password string directly as a PSK. If the source is a password, you must use a separate, properly designed and configured password-based KDF before using it as a secret key; do not simply hash a password once yourself.

Base mode does not prove who sent the ciphertext. If the application needs sender identity, choose an appropriate authenticated mode or an independent authentication mechanism. Even in Auth mode, the sender's public key must still be verified and bound to an identity per application policy.

## 7. Java 26 HPKE Cipher: API and configuration

Java 26 provides:

- `Cipher.getInstance("HPKE")`: creates an HPKE Cipher. Do not use a `algorithm/mode/padding` transformation; the standard name is the single string `HPKE`.
- `HPKEParameterSpec.of(kem_id, kdf_id, aead_id)`: selects the three identifiers and creates Base mode with an empty `info`.
- `withInfo(byte[])`: returns a new parameter spec with application-supplied info.
- `withPsk(SecretKey, byte[])`: adds a PSK and identifier.
- `withAuthKey(AsymmetricKey)`: adds an asymmetric authentication key.
- `withEncapsulation(byte[])`: provides `enc` to the recipient.

`HPKEParameterSpec` is immutable; the `with...` methods return new objects. Byte arrays passed to `withInfo`, `withPsk`, and `withEncapsulation` are copied to prevent callers from mutating data after creating the spec.

### Base mode single-message example with X25519, HKDF-SHA256, and AES-128-GCM

The example uses a single process to simulate both roles. In a real system, the recipient's public key is provisioned ahead of time; `enc` and ciphertext travel over the transport; the recipient retrieves the corresponding private key from a keystore/HSM.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

public final class HpkeExample {
    public static void main(String[] args) throws GeneralSecurityException {
        // Recipient creates a key pair; the public key is provided to the sender.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = generator.generateKeyPair();

        byte[] info = "example.invoice.v1".getBytes(StandardCharsets.UTF_8);
        byte[] aad = "type=invoice;version=1".getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Invoice #1042: total=250000".getBytes(StandardCharsets.UTF_8);

        // Sender: KEM + KDF + AEAD are executed internally by the HPKE Cipher.
        Cipher sender = Cipher.getInstance("HPKE");
        HPKEParameterSpec senderSpec = HPKEParameterSpec.of(
                HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                HPKEParameterSpec.KDF_HKDF_SHA256,
                HPKEParameterSpec.AEAD_AES_128_GCM)
                .withInfo(info);

        sender.init(Cipher.ENCRYPT_MODE, recipientKeys.getPublic(), senderSpec);

        // This is the KEM encapsulation message, not an AEAD nonce.
        byte[] enc = sender.getIV();

        // AAD is authenticated but not encrypted.
        sender.updateAAD(aad);
        byte[] ciphertext = sender.doFinal(plaintext);

        // Transport must deliver enc and ciphertext to the recipient.
        // In a real app, the envelope also carries key ID and protocol suite/version.

        // Recipient: uses the same suite + info and the encapsulation sent by the sender.
        Cipher recipient = Cipher.getInstance("HPKE");
        HPKEParameterSpec recipientSpec = HPKEParameterSpec.of(
                HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                HPKEParameterSpec.KDF_HKDF_SHA256,
                HPKEParameterSpec.AEAD_AES_128_GCM)
                .withInfo(info)
                .withEncapsulation(enc);

        recipient.init(Cipher.DECRYPT_MODE, recipientKeys.getPrivate(), recipientSpec);
        recipient.updateAAD(aad);
        byte[] recovered = recipient.doFinal(ciphertext);

        if (!Arrays.equals(plaintext, recovered)) {
            throw new IllegalStateException("HPKE round trip failed");
        }
    }
}
```

Key takeaways from the example:

1. The sender initializes the Cipher with the recipient's public key and `ENCRYPT_MODE`.
2. The recipient initializes the Cipher with its own private key and `DECRYPT_MODE`.
3. Both sides use the same KEM/KDF/AEAD identifiers and the same `info`.
4. The sender retrieves `enc` via `getIV()` and sends it to the recipient.
5. The recipient passes `enc` into `withEncapsulation(...)` to decapsulate the shared secret.
6. Both sides supply the same AAD before `doFinal`.
7. There is no code manually generating AES keys, nonces, or calling HKDF; the HPKE Cipher manages the key schedule and AEAD context.

### How does `info` differ from AAD?

| Property | `info` | AAD |
|---|---|---|
| When used | In the HPKE key schedule when creating the context. | In each AEAD operation for a message. |
| Effect | Alters the derived keys/nonces. | Does not change keys; binds metadata into the authentication tag. |
| Purpose | Binds the context to a protocol, version, or purpose. | Authenticates headers/metadata of a specific message. |
| Must match on both sides? | Yes. | Yes, for each message. |
| Encrypted? | Not a payload; it is a KDF input. | No; AAD remains readable in transit but is authenticated. |

For example, `info` might be a fixed string `example.invoice.v1`, while per-message AAD might hold `tenant=42`, a message type, or a sequence ID. Never put secret data into AAD expecting it to be hidden.

## 8. Exchanging multiple messages within the same HPKE context

After initialization, sender and recipient can call `doFinal` multiple times. Each sender call encrypts one complete message; HPKE uses its internal sequence counter to produce distinct nonces. The recipient must call it the exact same number of times and in the exact same order corresponding to the sender's ciphertexts.

```java
// Sender context initialized once
sender.updateAAD(aad1);
byte[] ciphertext1 = sender.doFinal(message1);

sender.updateAAD(aad2);
byte[] ciphertext2 = sender.doFinal(message2);

// Recipient context initialized with the same enc, suite, and info
recipient.updateAAD(aad1);
byte[] plaintext1 = recipient.doFinal(ciphertext1);

recipient.updateAAD(aad2);
byte[] plaintext2 = recipient.doFinal(ciphertext2);
```

In each `doFinal`, provide the AAD corresponding to that message before processing the ciphertext. The recipient must preserve message order; do not use the same context to decrypt ciphertexts in arbitrary order.

For independent messages or concurrent processing streams, create a separate HPKE context per stream/session. Never share a Cipher holding sequence state across multiple threads without synchronization and order guarantees. When a context loses synchronization, discard it and establish a new HPKE context per the application protocol.

## 9. Envelope transport and interoperability

HPKE only specifies how to create an encryption context and encrypt/decrypt. The application must specify how transmitted data is packaged. An envelope for a message might contain:

| Field | Purpose |
|---|---|
| `version` | Envelope/protocol format version. |
| `recipientKeyId` | Helps the recipient select the right private key. |
| `kemId`, `kdfId`, `aeadId` | Identifies the agreed ciphersuite. |
| `enc` | KEM encapsulation message obtained from sender Cipher. |
| `ciphertext` | Ciphertext and AEAD tag. |
| `aad` or equivalent metadata | Data the application uses to reconstruct identical AAD on the recipient. |

`info` does not necessarily need to be transmitted inside the envelope; both sides can determine `info` from protocol configuration. However, the recipient must reconstruct that exact byte sequence. If metadata such as tenant ID or message type is used as AAD, both sides must generate identical bytes with a clearly defined encoding and field order.

For interoperability:

- Both sides must use the same algorithm identifiers.
- Both sides must use the same `info`.
- If using PSK, both must use the same PSK and `psk_id`.
- If using Auth, the sender's private key must match the public key the recipient uses for verification.
- The recipient must receive the exact `enc` and ciphertext belonging to the same context.
- Both sides must stay synchronized on message order when reusing a context.
- Encoding, framing, and AAD construction must be agreed upon at the application layer.

Never serialize Java `Cipher` or `HPKEParameterSpec` objects over the network. Only serialize defined protocol fields such as suite IDs, `enc`, ciphertext, and required metadata.

## 10. Security limitations to understand

HPKE provides confidentiality and content integrity/authentication within the scope of the chosen mode and ciphersuite. It does not automatically satisfy every application security requirement.

### Base mode does not authenticate the sender's identity

Base mode encrypts for the holder of the recipient's private key, but anyone with the recipient's public key can craft a valid ciphertext sent to them. If business requirements demand knowing who the sender is, use an appropriate Auth/PSK/AuthPSK mode or an independent signature/authentication mechanism.

### The recipient's public key must be verified

If the sender mistakenly accepts an attacker-supplied public key, the sender may encrypt data for the attacker. Public keys must be verified via certificates, pinning, a trusted directory, or a suitable key distribution mechanism. HPKE does not verify certificates or public-key identities by itself.

### No general application-layer replay protection

The HPKE context sequence counter serves nonce uniqueness and per-context message synchronization. It does not replace replay protection across multiple contexts or multiple runs. If the business logic needs replay protection, include message IDs, business sequences, timestamps/expiry, and persist processed state per system rules.

### Metadata and sizes can still leak

`enc`, suite IDs, recipient key ID, AAD, routing metadata, and ciphertext length may be visible depending on the envelope. HPKE does not hide plaintext length or application metadata by default. If length leakage needs to be mitigated, the application can pad according to a designed and tested format.

### "Hybrid" does not mean post-quantum

The word "Hybrid" in HPKE describes combining a public-key KEM with a KDF and a symmetric AEAD. It does not automatically mean combining classical algorithms with a post-quantum KEM. The RFC 9180 KEM identifiers listed in Java 26's `HPKEParameterSpec` are DHKEMs based on X25519/X448 or the P-256/P-384/P-521 elliptic curves. Do not infer that these HPKE suites resist quantum computers. If post-quantum security is required, choose a standardized protocol/ciphersuite that supports a post-quantum KEM and verify the deployment provider/JDK actually supports it; do not swap ML-KEM into RFC 9180 via an arbitrary identifier.

### Does not replace TLS

HPKE can protect payloads end-to-end or encrypt data for a recipient even when the payload traverses multiple intermediaries. It does not inherently provide transport security, server authentication, TLS session management, or full connection metadata protection. In networked applications, continue using properly configured TLS and add HPKE when message-layer encryption is needed.

## 11. Common errors and diagnostics

| Symptom | Possible cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException` on `Cipher.getInstance("HPKE")` | Installed provider does not supply HPKE Cipher. | Check actual JDK/provider and version; the JDK 26 reference implementation includes HPKE. |
| `InvalidKeyException` on `init` | Key type does not match KEM identifier or provider does not support the key type. | Pick the right key pair matching the KEM and verify the provider. |
| `InvalidAlgorithmParameterException` | Unsupported suite identifier, wrong key type, missing `enc` on recipient, or `enc` passed to sender by mistake. | Check KEM/KDF/AEAD IDs, roles, and parameter spec on each side. |
| Decryption reports authentication/tag error | Ciphertext tampered with, different AAD, different `info`, mismatched PSK/ID, or wrong context/order. | Verify envelope and configuration; never process plaintext if authentication fails. |
| Sender got `getIV()` but recipient fails to decrypt | `enc` missing, truncated, or paired with a different ciphertext. | Transmit the intact encapsulation from the matching sender context. |
| Recipient picks the wrong private key | Envelope does not accurately identify recipient key/version. | Transmit an authenticated key ID and select the matching private key. |
| Second message fails to decrypt | Sender and recipient did not call `doFinal` the same number of times/order, or per-message AAD differed. | Keep context synchronized; use separate contexts for independent streams. |
| Auth mode init fails | KEM/provider does not support Auth/AuthPSK or wrong key role passed. | Check KEM support; sender uses its own private key, recipient uses sender's public key. |
| PSK mode rejected | Insufficient PSK entropy, empty PSK ID, or one side missing/changing PSK. | Provision the same strong PSK and same identifier on both sides. |

Initialization errors typically surface as `InvalidKeyException` or `InvalidAlgorithmParameterException`. Ciphertext authentication errors occur in `doFinal`; treat this as an invalid message and never return partial plaintext to business layers.

## 12. Distinguishing KEM, KDF, and HPKE APIs across JDKs

| API | Available since | Status in Java 26 | Scope |
|---|---|---|---|
| `javax.crypto.KEM` | Java 21, JEP 452 | Stable | Encapsulation/decapsulation primitive. |
| `javax.crypto.KDF` and `HKDFParameterSpec` | Java 25, JEP 510; first previewed in Java 24 | Stable | Standalone algorithm-specific key derivation. |
| `Cipher.getInstance("HPKE")` and `HPKEParameterSpec` | Java 26 | Stable, `Since: 26` | Integrated KEM + KDF + AEAD per RFC 9180. |

No `--enable-preview` or `--add-modules` flag is needed to use HPKE on JDK 26; the classes live in module `java.base`. When compiling with JDK 26, you can use `javac --release 26` to maintain the corresponding API baseline.

If the production runtime is older than Java 26, `Cipher.getInstance("HPKE")` and `HPKEParameterSpec` do not exist in that API baseline. Use a maintained HPKE library tested against RFC 9180, or upgrade the runtime; do not reimplement the key schedule/nonce handling manually by guessing how to wire KEM, KDF, and AES-GCM together.

### Checking the provider on the deployment runtime

```java
Cipher hpke = Cipher.getInstance("HPKE");
System.out.println("HPKE provider: " + hpke.getProvider().getName());
```

Typical applications should call `Cipher.getInstance("HPKE")` without hard-coding a provider name so JCA chooses an appropriate implementation by provider order. However, always test ciphersuites against the actual production JDK/provider, since the API allows different providers to support different sets of identifiers.

## 13. Pre-deployment checklist

- [ ] Selected a concrete ciphersuite of KEM, KDF, and AEAD supported by both sides.
- [ ] Understood that KEM only produces a shared secret and `enc`, and does not encrypt payloads.
- [ ] Understood that KDF derives the AEAD key, base nonce, and exporter secret; never use the shared secret directly as an AES key.
- [ ] Distinguished internal KDF inside DHKEM from the HPKE key-schedule KDF.
- [ ] Left domain separation, key schedule, and nonces to the HPKE Cipher rather than manually wiring primitives with custom code.
- [ ] Verified the recipient's public key and selected the matching private key on the receiving side.
- [ ] Selected the right mode: Base, PSK, Auth, or AuthPSK; never assume Base authenticates the sender.
- [ ] If using PSK, provisioned a secret with at least 32 bytes of entropy and matching `psk_id` on both sides.
- [ ] Used identical `info` on both sides and distinguished it from AAD.
- [ ] Transmitted `enc` intact alongside ciphertext and required metadata.
- [ ] Used identical AAD on both sides; understood that AAD is authenticated but not encrypted.
- [ ] Kept message order and `doFinal` counts synchronized within the same context.
- [ ] Implemented application-layer replay protection and key rotation if required by business rules.
- [ ] Did not mistake "Hybrid" for post-quantum; verified whether the KEM suite satisfies PQC policies.
- [ ] Tested interoperability, tag errors, tampered data, wrong AAD, wrong keys, and deployment provider/JDK.
- [ ] Confirmed the Java 26 HPKE API is stable and avoided unnecessary preview/incubator flags.

## Official references

- [RFC 9180 — Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html)
- [Java SE 26 — `HPKEParameterSpec`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html)
- [Java SE 26 — `Cipher`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html)
- [Java SE 26 — `KEM`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/KEM.html)
- [Java SE 26 — `KDF`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/KDF.html)
- [Java Cryptography Architecture Reference Guide — Securely Exchanging Messages with HPKE](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html)
- [Java Security Standard Algorithm Names — HPKE](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html)
- [JDK 26 Release Notes — Hybrid Public Key Encryption](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JEP 452 — Key Encapsulation Mechanism API](https://openjdk.org/jeps/452)
- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510)

*Content updated: 27-11-2026. The HPKE Cipher and `HPKEParameterSpec` are stable Java SE APIs since Java 26. Examples use RFC 9180; verify the provider, ciphersuite, and system authentication policies before deployment.*
