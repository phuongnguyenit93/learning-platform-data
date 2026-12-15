# HPKE Modes and Corresponding Parameters

HPKE (Hybrid Public Key Encryption) combines public-key cryptography and symmetric-key cryptography to encrypt data of arbitrary length for a recipient's public key. The sender uses a KEM to produce a shared secret and an encapsulation package; a KDF derives keys; and an AEAD encrypts the plaintext and authenticates additional data. RFC 9180 defines four modes: Base, PSK, Auth, and AuthPSK. Each mode determines whether the recipient can authenticate the sender via a pre-shared key (PSK), the sender's KEM key, both, or with no sender authentication mechanism.

Starting in Java 26, JCA provides a `Cipher` with the algorithm name `HPKE` and `HPKEParameterSpec` to select a ciphersuite along with mode parameters. This is an official Java SE API, not a preview or incubator feature. This lesson focuses on choosing the mode, matching the right parameters on both ends, and understanding the security properties each mode provides.

## Learning objectives

After this lesson, you will be able to:

- Distinguish KEM, KDF, and AEAD within an HPKE ciphersuite.
- Explain the four modes Base, PSK, Auth, and AuthPSK and the sender authentication guarantees of each.
- Choose KEM/KDF/AEAD IDs compatible with the key type and provider.
- Use `HPKEParameterSpec.of()`, `withInfo()`, `withPsk()`, `withAuthKey()`, and `withEncapsulation()` on the proper side.
- Distinguish `info`, `psk`, `psk_id`, `encapsulation`, and AAD.
- Exchange `enc` and ciphertext correctly between sender and recipient.
- Understand how `Cipher` manages sequence numbers when encrypting multiple messages within the same context.
- Recognize HPKE's limitations regarding replay, ordering, forward secrecy, sender identity, and wire format.
- Verify HPKE support on the target JDK/provider.

## 1. HPKE combines three cryptographic components

HPKE is not a single encryption algorithm. A ciphersuite consists of three components:

```text
Recipient public key
       │
       ▼
      KEM ───────> enc + shared_secret
                         │
                         ▼
                        KDF <──── info / PSK / PSK ID
                         │
                         ▼
                    AEAD key + nonce
                         │
       plaintext + AAD ──┴──────> ciphertext
```

- **KEM — Key Encapsulation Mechanism:** the sender uses the recipient's public key to generate a shared secret and `enc` (encapsulated key message). The recipient uses the corresponding private key along with `enc` to recover the shared secret. `enc` is public data that must be sent alongside the ciphertext; it is neither a private key nor the encrypted plaintext.
- **KDF — Key Derivation Function:** combines the shared secret with HPKE parameters to produce the AEAD key, base nonce, and exporter secret. RFC 9180 uses HKDF in the defined KDFs.
- **AEAD — Authenticated Encryption with Associated Data:** encrypts plaintext and authenticates AAD. AAD is authenticated but not encrypted; the receiving side must supply the exact same AAD for decryption to succeed.

An HPKE message is usually transmitted as at least the pair `(enc, ciphertext)`. If the application manages multiple recipient keys, it also needs to know which private key corresponds to the message. RFC 9180 does not define a complete application wire format; protocols integrating HPKE must explicitly specify how fields, versions, ciphersuites, and required metadata are packaged.

RFC 9180 was published by the IRTF/Crypto Forum Research Group as an Informational RFC, not an Internet Standards Track RFC. It is the technical specification of HPKE and its associated test vectors; implementations must follow the RFC precisely alongside the JDK/provider API documentation.

## 2. The four HPKE modes

RFC 9180 defines four one-byte mode values:

| Mode | Value | PSK | Sender auth key | What can the recipient verify? |
|---|---:|---|---|---|
| Base | `0x00` | No | No | Decryptable only with recipient's private key; does not authenticate sender identity |
| PSK | `0x01` | Has `psk` and `psk_id` | No | Sender knows the corresponding PSK |
| Auth | `0x02` | No | Has sender's private KEM key | Sender proves possession of the KEM private key matching the public key known to recipient |
| AuthPSK | `0x03` | Has `psk` and `psk_id` | Has sender's private KEM key | Sender proves possession of both the PSK and the KEM private key |

In Java, `HPKEParameterSpec.of(kemId, kdfId, aeadId)` creates a Base configuration by default. There is no separate `mode` argument in this factory. The mode is determined by which parameters are attached:

- Neither `withPsk()` nor `withAuthKey()` called → Base.
- Only `withPsk()` called → PSK.
- Only `withAuthKey()` called → Auth.
- Both `withPsk()` and `withAuthKey()` called → AuthPSK.

You must not supply a PSK in Base or Auth; nor may you omit either `psk` or `psk_id` in PSK/AuthPSK. The RFC requires `psk` and `psk_id` to appear together or both be absent.

### Base — encrypting to the recipient's public key

Base is the simplest mode. The sender only needs the recipient's public key. The KEM establishes the shared secret and encapsulation; the KDF derives keys; AEAD encrypts the data. The recipient uses its private key and `enc` to establish the same context and decrypt.

Base provides confidentiality and ciphertext integrity against anyone lacking the recipient's key. However, Base **does not authenticate the sender**. Anyone knowing the recipient's public key can craft a valid Base-mode HPKE message addressed to the recipient. If the application needs source authentication, it must use Auth/PSK/AuthPSK or a protocol-layer signature/authentication mechanism.

### PSK — authenticating with a pre-shared secret key

PSK mode adds `psk` and `psk_id` to the key schedule. Both sides must be provisioned with the same PSK and identifier. The recipient recovers the matching context only when using the exact PSK.

PSK mode proves the sender knows the PSK. `psk_id` is merely an identifier to look up the PSK; the ID itself is not secret and does not prove identity. Applications must manage PSK lifecycle, distribution, rotation, and revocation securely.

RFC 9180 requires a PSK to have at least 32 bytes of entropy; its length should be at least `Nh` of the KDF whenever possible. Never use a user password directly as a PSK: HKDF is not a slow password hashing/KDF designed to resist dictionary attacks. Generate PSKs from a cryptographic random source and manage them via a secret manager or secure provisioning mechanism.

### Auth — authenticating with the sender's KEM private key

Auth mode uses the sender's long-lived KEM key pair. The sender performs KEM authenticated encapsulation using its own private key; the recipient uses the sender's corresponding public key for authenticated decapsulation. The recipient derives the matching shared secret only if `enc` was created using the matching private key.

The Auth key must be an asymmetric key compatible with the chosen KEM. For DHKEM(X25519), for example, use an X25519 key; for DHKEM(P-256), use an EC key on secp256r1. Never take an arbitrary signing key such as Ed25519 or RSA and assume it works as a DHKEM Auth key.

Auth proves possession of a KEM key pair; it does not inherently verify a person's name, email, organization, or domain. The application needs a trusted way to bind the sender's public key to an identity, such as provisioning, certificates, or a separate key verification mechanism. The RFC recommends placing the identity to bind inside `info` to prevent identity misbinding.

### AuthPSK — combining the sender's KEM key and a PSK

AuthPSK combines Auth with PSK. The sender must prove possession of the KEM private key and knowledge of the PSK; the recipient needs the sender's public key and the same PSK/PSK ID. This configuration is useful when an application requires two independent secret factors or wants stronger resilience under certain threat models.

AuthPSK does not substitute for authenticating and managing the sender's public key. If a public key is bound to the wrong identity or a PSK is shared too broadly, application-layer policy can still break. Nor should AuthPSK with classical DHKEMs be treated as a complete post-quantum solution; the RFC discusses hybrid-quantum properties under specific assumptions and gives no blanket PQ guarantee across all configurations.

## 3. Selecting KEM, KDF, and AEAD

`HPKEParameterSpec.of()` takes three RFC 9180/IANA IDs. Java 26 defines matching constants in `HPKEParameterSpec`:

### KEM — Key Encapsulation Mechanism

| Java constant | RFC ID | KEM | Recipient/sender key type |
|---|---:|---|---|
| `KEM_DHKEM_P_256_HKDF_SHA256` | `0x0010` | DHKEM(P-256, HKDF-SHA256) | EC key on secp256r1 |
| `KEM_DHKEM_P_384_HKDF_SHA384` | `0x0011` | DHKEM(P-384, HKDF-SHA384) | EC key on secp384r1 |
| `KEM_DHKEM_P_521_HKDF_SHA512` | `0x0012` | DHKEM(P-521, HKDF-SHA512) | EC key on secp521r1 |
| `KEM_DHKEM_X25519_HKDF_SHA256` | `0x0020` | DHKEM(X25519, HKDF-SHA256) | XDH/X25519 key |
| `KEM_DHKEM_X448_HKDF_SHA512` | `0x0021` | DHKEM(X448, HKDF-SHA512) | XDH/X448 key |

The KEM determines the public/private key type and authenticated KEM capability. Among the RFC 9180 DHKEMs listed above, the KEMs support `AuthEncap()`/`AuthDecap()`, making them suitable for Auth and AuthPSK. Newer or provider-extended KEMs may not support authenticated modes; check the KEM/provider documentation.

### KDF — Key Derivation Function

| Java constant | RFC ID | KDF | `Nh` |
|---|---:|---|---:|
| `KDF_HKDF_SHA256` | `0x0001` | HKDF-SHA256 | 32 bytes |
| `KDF_HKDF_SHA384` | `0x0002` | HKDF-SHA384 | 48 bytes |
| `KDF_HKDF_SHA512` | `0x0003` | HKDF-SHA512 | 64 bytes |

Select a KDF whose security level matches the KEM and PSK. The RFC recommends a KDF with at least the same security level as the KEM and PSK. Do not pick a KDF purely for speed while ignoring the security margin of the full ciphersuite.

### AEAD — Authenticated Encryption with Associated Data

| Java constant | RFC ID | AEAD | Key length | Nonce | Tag |
|---|---:|---|---:|---:|---:|
| `AEAD_AES_128_GCM` | `0x0001` | AES-128-GCM | 16 bytes | 12 bytes | 16 bytes |
| `AEAD_AES_256_GCM` | `0x0002` | AES-256-GCM | 32 bytes | 12 bytes | 16 bytes |
| `AEAD_CHACHA20_POLY1305` | `0x0003` | ChaCha20-Poly1305 | 32 bytes | 12 bytes | 16 bytes |
| `EXPORT_ONLY` | `0xFFFF` | Export-only | No AEAD key | No nonce | No tag |

AEADs encrypt plaintext and authenticate AAD. The tag is appended to the ciphertext per the AEAD format; for the algorithms in the RFC, the tag is 16 bytes long. Export-only is intended for applications that only need a secret exporter and do not use normal message encryption APIs. If planning to use export-only, verify that your provider/API supplies the proper exporter interface; never treat `0xFFFF` as an AEAD for plaintext encryption.

### Example ciphersuite

A common configuration to start experimenting with is:

```java
HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256
HPKEParameterSpec.KDF_HKDF_SHA256
HPKEParameterSpec.AEAD_AES_128_GCM
```

This is an illustrative ciphersuite choice with test vectors in RFC 9180. Production environments must confirm cryptographic policies, security requirements, provider support, and peer interoperability. Both sides must use the exact same three IDs; differing in any single component produces a different key schedule and decryption will fail.

## 4. Parameters of `HPKEParameterSpec`

`HPKEParameterSpec` is immutable and implements `AlgorithmParameterSpec`. Factory:

```java
HPKEParameterSpec spec = HPKEParameterSpec.of(kemId, kdfId, aeadId);
```

The factory creates a Base configuration with an empty `info`. The `with...()` methods return a new `HPKEParameterSpec`; they do not mutate the existing object.

| Parameter | Java API | Role | Which side supplies it? |
|---|---|---|---|
| KEM/KDF/AEAD IDs | `of(kemId, kdfId, aeadId)` | Selects ciphersuite | Identical on sender and recipient |
| `info` | `withInfo(byte[])` | Binds application context into key schedule | Identical on both sides |
| `psk` | `withPsk(SecretKey, byte[])` | Pre-shared secret key for PSK/AuthPSK | Same secret on both sides |
| `psk_id` | `withPsk(SecretKey, byte[])` | Selects matching PSK; not a secret | Identical on both sides |
| Auth key | `withAuthKey(AsymmetricKey)` | Proves sender possesses KEM private key | Sender uses private key; recipient uses sender's public key |
| `encapsulation` | `withEncapsulation(byte[])` | KEM message for recipient to recover shared secret | Sender retrieves via `Cipher.getIV()`; recipient passes into spec |
| AAD | `Cipher.updateAAD(byte[])` | Per-message auxiliary authenticated data | Identical on both sides per message |

### `info` — shared session context

`info` is a byte string supplied by the application to the key schedule. Use it to domain-separate purposes or protocols, such as protocol name, version, tenant, or data type. If one context is used across multiple messages, `info` applies globally to the entire context.

Example:

```java
byte[] info = "com.example.invoice/v1".getBytes(StandardCharsets.UTF_8);
HPKEParameterSpec spec = HPKEParameterSpec.of(kemId, kdfId, aeadId)
        .withInfo(info);
```

Both sides must provide the exact same byte sequence. Do not rely on the default charset; use UTF-8 or a protocol-specified encoding. `withInfo()` copies the input array; the API requires `info` to be non-empty when calling this method and recommends capping it at 64 bytes for interoperability. When no info is needed, keep the empty default from `of()` rather than calling `.withInfo(new byte[0])`.

`info` is not a password or secret key. Placing an identifier in `info` binds the context, but does not by itself prove the identifier is genuine; the application must still authenticate the source of metadata.

### `psk` and `psk_id`

`withPsk(psk, pskId)` must be called on both sender and recipient in PSK/AuthPSK. Both sides need the exact same secret key bytes and the exact same `psk_id` bytes.

```java
HPKEParameterSpec spec = HPKEParameterSpec.of(kemId, kdfId, aeadId)
        .withInfo(info)
        .withPsk(pskFromSecretStore, pskId);
```

Important rules:

- PSKs must have at least 32 bytes of entropy per RFC 9180.
- The Java API throws `IllegalArgumentException` if the PSK is shorter than 32 bytes or `psk_id` is empty.
- A length check does not prove entropy: the application must generate PSKs from a cryptographic random source or obtain them from quality secret provisioning.
- The RFC recommends limiting `psk`, `psk_id`, and `info` lengths to at most 64 bytes for better interoperability.
- Never use a user password as a PSK. HKDF is not designed to slow down dictionary attacks.
- Never log PSKs, put PSKs into network metadata, or treat `psk_id` as proof of authentication.

### `authKey` — sender's authentication key

With Auth/AuthPSK, both sides call `withAuthKey()` but pass the two different parts of the same KEM key pair:

```java
// Sender: sender's own KEM private key
HPKEParameterSpec senderSpec = baseSpec.withAuthKey(senderKeyPair.getPrivate());

// Recipient: sender's trusted KEM public key
HPKEParameterSpec recipientSpec = baseSpec.withAuthKey(senderKeyPair.getPublic());
```

Never transmit the sender's private key to the recipient. The recipient needs the sender's public key already authenticated and bound to the identity the application expects. If the public key is taken directly from the same untrusted message without verification, the application might authenticate an attacker-chosen key.

`withAuthKey()` only builds the spec; it does not check whether the KEM supports Auth mode. Validation happens during `Cipher.init()`. If the KEM does not support authenticated encapsulation or the key is incompatible, init throws `InvalidAlgorithmParameterException` or `InvalidKeyException`.

### `encapsulation` — KEM data from sender to recipient

After the sender calls `init(ENCRYPT_MODE, recipientPublicKey, spec)`, retrieve the KEM encapsulation message with:

```java
byte[] enc = senderCipher.getIV();
```

The method name `getIV()` can be misleading: in HPKE, this value is the KEM encapsulation `enc`, not an application-supplied AEAD nonce. Do not substitute or alter these bytes. Transmit them intact to the recipient:

```java
HPKEParameterSpec recipientSpec = HPKEParameterSpec.of(kemId, kdfId, aeadId)
        .withInfo(info)
        .withEncapsulation(enc);
```

`withEncapsulation()` is strictly for the recipient side. The sender must not pass an encapsulation in its spec when initializing encrypt mode; the recipient is required to provide it. The API copies the input array to guard against accidental mutation.

## 5. Configuring sender and recipient in Java 26

Java 26 uses JCA `Cipher`:

```java
Cipher cipher = Cipher.getInstance("HPKE");
```

Unlike AES/GCM, the algorithm name is the single string `HPKE`, not a transformation such as `HPKE/GCM/NoPadding`. The sender always initializes with the recipient's public key and `Cipher.ENCRYPT_MODE`; the recipient always initializes with its own private key and `Cipher.DECRYPT_MODE`.

Base mode example with X25519, HKDF-SHA256, and AES-128-GCM:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

KeyPairGenerator keyPairGenerator = KeyPairGenerator.getInstance("X25519");
KeyPair recipientKeyPair = keyPairGenerator.generateKeyPair();

int kem = HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256;
int kdf = HPKEParameterSpec.KDF_HKDF_SHA256;
int aead = HPKEParameterSpec.AEAD_AES_128_GCM;
byte[] info = "example-protocol/v1".getBytes(StandardCharsets.UTF_8);
byte[] aad = "message-type:invoice".getBytes(StandardCharsets.UTF_8);
byte[] plaintext = "Invoice #123".getBytes(StandardCharsets.UTF_8);

// Sender initializes with the recipient's public key.
Cipher sender = Cipher.getInstance("HPKE");
HPKEParameterSpec senderSpec = HPKEParameterSpec.of(kem, kdf, aead)
        .withInfo(info);
sender.init(Cipher.ENCRYPT_MODE, recipientKeyPair.getPublic(), senderSpec);

// Send enc along with ciphertext to the recipient.
byte[] enc = sender.getIV();
sender.updateAAD(aad);
byte[] ciphertext = sender.doFinal(plaintext);

// Recipient uses its private key, the same suite/info, and received enc.
Cipher recipient = Cipher.getInstance("HPKE");
HPKEParameterSpec recipientSpec = HPKEParameterSpec.of(kem, kdf, aead)
        .withInfo(info)
        .withEncapsulation(enc);
recipient.init(Cipher.DECRYPT_MODE, recipientKeyPair.getPrivate(), recipientSpec);

recipient.updateAAD(aad);
byte[] recovered = recipient.doFinal(ciphertext);
assert Arrays.equals(plaintext, recovered);
```

This example demonstrates Base mode because neither `withPsk()` nor `withAuthKey()` is called. In a real application, `enc`, ciphertext, ciphersuite IDs, recipient key ID, and required metadata must be packaged per a defined wire format. Never send private keys or PSKs inside the packet.

## 6. Matching parameters for each mode in Java

Assuming `base` is a spec with the chosen ciphersuite and `info`, the sender/recipient configurations are:

| Mode | Sender spec | Recipient spec |
|---|---|---|
| Base | `base` | `base.withEncapsulation(enc)` |
| PSK | `base.withPsk(psk, pskId)` | `base.withPsk(psk, pskId).withEncapsulation(enc)` |
| Auth | `base.withAuthKey(senderPrivateKey)` | `base.withAuthKey(senderPublicKey).withEncapsulation(enc)` |
| AuthPSK | `base.withPsk(psk, pskId).withAuthKey(senderPrivateKey)` | `base.withPsk(psk, pskId).withAuthKey(senderPublicKey).withEncapsulation(enc)` |

In this table, `base` already includes identical KEM/KDF/AEAD and identical `info` on both sides. `enc` is produced by the sender after init and transmitted to the recipient. `senderPrivateKey` and `senderPublicKey` are the two halves of the same KEM key pair, trusted by the recipient.

PSK mode fragment example:

```java
// psk is a SecretKey fetched from a secret manager; pskId is a non-empty byte[].
HPKEParameterSpec senderPskSpec = HPKEParameterSpec.of(kem, kdf, aead)
        .withInfo(info)
        .withPsk(psk, pskId);

sender.init(Cipher.ENCRYPT_MODE, recipientPublicKey, senderPskSpec);
byte[] enc = sender.getIV();

HPKEParameterSpec recipientPskSpec = HPKEParameterSpec.of(kem, kdf, aead)
        .withInfo(info)
        .withPsk(psk, pskId)
        .withEncapsulation(enc);

recipient.init(Cipher.DECRYPT_MODE, recipientPrivateKey, recipientPskSpec);
```

Auth mode fragment example:

```java
// Sender uses its own KEM private key.
HPKEParameterSpec senderAuthSpec = HPKEParameterSpec.of(kem, kdf, aead)
        .withInfo(info)
        .withAuthKey(senderKemKeyPair.getPrivate());

sender.init(Cipher.ENCRYPT_MODE, recipientPublicKey, senderAuthSpec);
byte[] enc = sender.getIV();

// Recipient uses the sender's trusted KEM public key.
HPKEParameterSpec recipientAuthSpec = HPKEParameterSpec.of(kem, kdf, aead)
        .withInfo(info)
        .withAuthKey(senderKemKeyPair.getPublic())
        .withEncapsulation(enc);

recipient.init(Cipher.DECRYPT_MODE, recipientPrivateKey, recipientAuthSpec);
```

AuthPSK combines both fragments: add the same `.withPsk(psk, pskId)` to the spec on both sides. The sender side still uses its KEM private key; the recipient side still uses the sender's KEM public key.

## 7. How does `info` differ from AAD?

HPKE has two places for cryptographically bound auxiliary data:

| Property | When applied | Scope | Java API |
|---|---|---|---|
| `info` | When creating the HPKE context/key schedule | Whole context; fits protocol/version/tenant/purpose | `HPKEParameterSpec.withInfo()` |
| AAD | Each message encryption/decryption | Per message; fits message type, sequence, routing metadata | `Cipher.updateAAD()` |

`info` participates in key derivation. If the two sides differ on `info`, they derive different contexts and decryption fails. AAD is not encrypted, but is authenticated by AEAD; if AAD differs, tag verification fails. AAD can carry public metadata that needs integrity protection.

Multiple-message example in the same context:

```java
sender.updateAAD(aadForMessage1);
byte[] ciphertext1 = sender.doFinal(plaintext1);

sender.updateAAD(aadForMessage2);
byte[] ciphertext2 = sender.doFinal(plaintext2);

recipient.updateAAD(aadForMessage1);
byte[] plaintext1Recovered = recipient.doFinal(ciphertext1);

recipient.updateAAD(aadForMessage2);
byte[] plaintext2Recovered = recipient.doFinal(ciphertext2);
```

Each `doFinal()` produces or decrypts exactly one complete message. Each message's AAD must match on both sides and be set before its corresponding `doFinal()`. Never carry one message's AAD over to another message.

## 8. Sequence numbers and multi-message usage

Once an HPKE context is established, HPKE manages an internal sequence number. Each message uses a distinct nonce computed from the base nonce and the sequence number. This avoids nonce reuse when reusing the same context multiple times.

The Java 26 `HPKE Cipher` allows calling `doFinal()` multiple times after a single init. Per the API:

- Each `doFinal()` on the sender performs one complete HPKE encryption and consumes the next sequence number.
- Each `doFinal()` on the recipient must receive exactly one complete ciphertext.
- The call count and order on the recipient must match the sender.
- `updateAAD()` and `update()` can be called before each message's `doFinal()`.

Never send the second ciphertext to the recipient before the first if they belong to the same context. If a message is lost or reordered, the context may fail to decrypt subsequent messages properly. The application protocol must number or enforce ordering and place ordering information in AAD when needed.

Never split a single complete ciphertext across multiple `doFinal()` calls on the recipient. You may use `update()` to feed chunks of a single message, finishing with a single `doFinal()` for that exact ciphertext. If independent, concurrent, or loss-tolerant processing is required, design separate contexts per stream/record or a framing protocol with explicit sequences and rekeying.

## 9. Selecting a mode by authentication requirements

| Requirement | Commonly suited mode | Prerequisites |
|---|---|---|
| Encrypt data to recipient's public key; sender authentication not needed | Base | Recipient public key |
| Sender and recipient already provisioned a shared high-entropy random secret | PSK | Recipient public key, PSK, PSK ID |
| Recipient needs to authenticate sender using a trusted KEM key | Auth | Recipient public key, sender KEM private key, and matching public key provisioned on recipient |
| Need both PSK and sender KEM key authentication simultaneously | AuthPSK | All components of PSK and Auth |

Never pick Base merely because it takes fewer parameters if the real application requires sender authentication. Conversely, never pick PSK merely because a user password exists; a PSK must be a high-entropy secret provisioned properly.

## 10. Security limitations that must be handled at the application layer

HPKE is a low-level encryption mechanism, not a complete messaging protocol. The following properties are not automatically provided:

- **Replay protection:** HPKE only provides a degree of replay resistance within a single stream context via sequence/order. There is no general replay protection. Applications must maintain message IDs, sequence numbers, business nonces, or anti-replay state.
- **Ordering and message loss:** the recipient must process ciphertexts in the exact order the sender produced them. Applications must detect missing messages; when unrecoverable, discard the affected context and establish a new one.
- **Downgrade prevention:** HPKE assumes both sides have already agreed on algorithms. If an intermediary can interfere with suite negotiation, the application needs anti-downgrade mechanisms and authenticated suite selection.
- **Sender identity:** Base does not authenticate the sender. Auth only proves possession of a KEM key, not a name or organization by itself. PSK proves possession of a secret, while `psk_id` is just an ID.
- **Key-compromise impersonation:** Auth has KCI limitations discussed in the RFC. If stronger KCI resistance is needed, the application may need an independent digital signature over `(enc, ciphertext)` verified per trust policy.
- **Forward secrecy against recipient compromise:** RFC 9180 states that ciphertexts are not forward-secret against future compromise of the recipient's long-term private key; an attacker holding the recipient private key can decrypt previously captured ciphertexts.
- **Plaintext length:** AEAD ciphertexts do not conceal plaintext length. If length is sensitive, the application must apply protocol-level padding.
- **Metadata:** `enc`, PSK ID, sender public key, and recipient key ID can expose metadata. If concealment is required, design additional metadata protection.

Do not use HPKE to replace TLS or a comprehensive authentication protocol without analyzing transport, identity, replay, ordering, forward secrecy, and key lifecycle requirements.

## 11. Wire format and data to exchange

RFC 9180 does not specify a universal serialization format. At minimum, the application must package:

- `enc` — encapsulated key message retrieved by the sender from `Cipher.getIV()`.
- Ciphertext of each message and their order if sending multiple messages in one context.
- Ciphersuite IDs (KEM, KDF, AEAD) or a fixed suite ID defined by the protocol.
- Recipient key ID if the recipient holds multiple key pairs.
- PSK ID in PSK/AuthPSK if needed to select the matching secret.
- Sender key ID or certificate reference in Auth/AuthPSK.
- `info` if not implied by the protocol; AAD and sequence metadata if used by the protocol.

Never transmit PSKs or private keys. `enc` is not ciphertext; the two fields must be stored/transmitted separately with unambiguous framing. If suite metadata can be altered in transit, bind it into AAD or an authenticated negotiation mechanism.

## 12. Common errors and resolutions

| Error | Common cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException` on `Cipher.getInstance("HPKE")` | JDK/provider does not implement HPKE | Check JDK 26+, provider, and installed service list |
| `InvalidKeyException` | No HPKE implementation supports the key type or init missing parameters | Verify KEM key type, public/private role, and pass `HPKEParameterSpec` |
| `InvalidAlgorithmParameterException` | Unsupported ID, incompatible KEM/key, wrong side for `enc`, Auth mode unsupported | Cross-check suite, key type, sender/recipient specs, and provider |
| Recipient decryption fails | Differing KEM/KDF/AEAD, info, PSK/PSK ID, auth key, AAD, or tampered ciphertext | Ensure all parameters match on both sides and metadata arrives intact |
| PSK mode init fails | PSK under 32 bytes or empty PSK ID | Use a random secret with sufficient entropy and a non-empty ID |
| Auth mode does not work | Wrongly used a signing key or key outside chosen KEM | Use private/public key pair matching the KEM algorithm |
| Recipient init fails | Forgot `withEncapsulation(enc)` | Get `enc` from sender `getIV()` and attach to recipient spec |
| Sender init fails | Passed `withEncapsulation()` in encrypt mode spec | Pass encapsulation only on the decrypt/recipient side |
| Second message decryption fails | Sides out of sync on `doFinal()` count or order | Synchronize framing, ordering, and sequence; drop context on unrecoverable loss |
| Auth succeeds but app accepts wrong identity | Sender public key is not bound to a trusted identity | Provision/trust public key; bind identity in `info` and policy |

`HPKEParameterSpec` is immutable and the `info`, `psk_id`, and `encapsulation` arrays are copied on configuration. Still, the application must protect PSKs and private keys, manage secret lifetimes, and avoid logging sensitive material.

## 13. API status and JDK/provider compatibility

| Component | Status |
|---|---|
| `Cipher.getInstance("HPKE")` | Official API/algorithm in JDK 26 |
| `javax.crypto.spec.HPKEParameterSpec` | Java SE API, `Since: 26` |
| `HPKEParameterSpec.of()` and `with...()` | Final API; `--enable-preview` not required |
| HPKE protocol | RFC 9180; not a Java preview feature |
| Java 25 and earlier | Lacks standard Java 26 `HPKEParameterSpec` |
| Oracle JDK 26 SunJCE | Has `HPKE` cipher; release notes announce support for RFC 9180 KEM/KDF/AEAD IDs |

The `HPKEParameterSpec` documentation notes that an implementation may support all, some, or none of the listed algorithm identifiers; implementations may also add custom IDs. Therefore, do not assume every JDK vendor or third-party provider offers identical coverage. For multi-provider applications, check `Cipher.getInstance("HPKE")` and run interoperability tests with actual suites on the target runtime. Normally, do not hard-code a provider name; let JCA pick an appropriate provider unless an operational requirement dictates otherwise.

JDK 21 introduced `javax.crypto.KEM` for standalone Key Encapsulation Mechanism operations. The KEM API is not synonymous with HPKE: HPKE also integrates KEM, KDF, AEAD, modes, key schedules, contexts, and sequence management. Java 26 adds `HPKEParameterSpec` and the `HPKE` cipher to use the RFC 9180 HPKE construction.

## 14. Practice exercise

A service sends invoices to a recipient over an untrusted storage channel. The recipient needs to ensure the data is readable only with its private key; for certain tenants, sender and recipient also have a shared PSK or a provisioned sender KEM key.

**Requirements:**

1. Generate an X25519 key pair for the recipient and an X25519 key pair for the sender.
2. Use `Cipher.getInstance("HPKE")` with ciphersuite X25519/HKDF-SHA256/AES-128-GCM.
3. Write the Base flow: retrieve `enc` via `getIV()`, encrypt an invoice, and decrypt with the recipient's private key.
4. Add `info` containing protocol name/version and AAD containing message type and sequence number.
5. Write PSK mode using a random PSK with at least 32 bytes of entropy and a non-empty `psk_id`; verify both sides use the same values.
6. Write Auth mode: sender uses its X25519 private key, recipient uses the sender's trusted X25519 public key.
7. Write AuthPSK by combining both parameters.
8. Test wrong `info`, wrong PSK, wrong PSK ID, wrong sender public key, wrong AAD, and tampered ciphertext; observe authentication/decryption errors.
9. Send two messages in the same context, then try reordering and dropping a message to observe the ordering requirement.
10. Run the same code on the target provider/JDK and record supported suites.

**Expected outcomes:**

- Learners distinguish confidentiality from sender authentication.
- Base mode is not mistakenly described as authenticating the sender.
- PSK/Auth/AuthPSK use matching parameters and keys on both sides.
- `enc` is transmitted alongside ciphertext; the recipient never invents an encapsulation.
- `info` and AAD are distinguished by context vs. message scope.
- Multiple `doFinal()` calls use internal sequences and must preserve order.
- The system has its own wire format and replay/downgrade/identity policies.
- Learners recognize the HPKE API is final since JDK 26, needing no preview flags.

## References

- [RFC 9180: Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html): defines the four modes, key schedule, KEM/KDF/AEAD identifiers, sequences, AAD, and security considerations.
- [HPKEParameterSpec — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html): factory, algorithm ID constants, `withInfo`, `withPsk`, `withAuthKey`, `withEncapsulation`, and validation rules.
- [Java Cryptography Architecture Reference Guide — HPKE](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html): sender/recipient examples and encapsulation exchange in JDK 26.
- [JDK Providers Documentation — SunJCE](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html): `HPKE` cipher support and transformation naming notes.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): addition of HPKE Cipher and `HPKEParameterSpec` in JDK 26.
- [IANA HPKE Registries](https://www.iana.org/assignments/hpke/hpke.xhtml): current KEM, KDF, and AEAD identifiers.
