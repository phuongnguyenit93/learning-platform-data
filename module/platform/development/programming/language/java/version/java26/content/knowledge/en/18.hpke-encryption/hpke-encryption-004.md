# Recipient Keys, Encapsulation Material, and the Decryption Side

In HPKE (*Hybrid Public Key Encryption*), the recipient holds an asymmetric key pair: the public key is distributed to the sender, while the private key stays secret on the recipient side. The sender uses that public key to establish a shared secret and a key encapsulation message (*encapsulation*). The recipient uses the corresponding private key along with the encapsulation to recover the same shared secret, then authenticates and decrypts the ciphertext.

Starting in **JDK 26**, Java provides a `Cipher` with the algorithm name `HPKE` and `HPKEParameterSpec` to configure HPKE per RFC 9180. This is a stable Java SE API (`Since: 26`), not a preview or incubator feature; JDK 27 continues to provide this API. This lesson focuses on the recipient's keys, the `enc` data that must be received from the sender, and the safe decryption flow.

## 1. Role of the recipient's keys

The recipient generates or is provisioned a KEM key pair:

- **Recipient public key (`pkR`)**: sent to the sender over a trusted key distribution channel.
- **Recipient private key (`skR`)**: kept only by the recipient; used to recover the shared secret from the encapsulation.

Example generating an X25519 key pair:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;

KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
KeyPair recipientKeyPair = generator.generateKeyPair();

var recipientPublicKey = recipientKeyPair.getPublic();
var recipientPrivateKey = recipientKeyPair.getPrivate();
```

This snippet only illustrates key generation. In production, a recipient key usually lives longer than a single messaging session. The private key should be stored in a `KeyStore`, HSM, or appropriate key management service; never hard-code, log, or transmit the private key over the network. The public key must be authenticated via certificates, pinning, or the system's key distribution mechanism. If an attacker replaces the recipient's public key with their own, the sender may encrypt for the attacker instead of the real recipient.

Each public key should have a `keyId` or version so the recipient can select the right private key when decrypting. When rotating keys, keep older private keys available as long as older envelopes remain in circulation or can still arrive.

## 2. HPKE combines KEM, KDF, and AEAD

HPKE combines three components:

| Component | Role | Example in JDK |
| --- | --- | --- |
| KEM — Key Encapsulation Mechanism | Uses the public key to produce/recover a shared secret and encapsulation | DHKEM with X25519 |
| KDF — Key Derivation Function | Derives key and nonce from the shared secret | HKDF-SHA256 |
| AEAD — Authenticated Encryption with Associated Data | Encrypts plaintext and authenticates ciphertext along with AAD | AES-128-GCM |

A triple of KEM/KDF/AEAD is called a *cipher suite*. Both sides must use the exact same algorithm identifiers. The JDK defines constants in `HPKEParameterSpec`, for example:

```java
HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256
HPKEParameterSpec.KDF_HKDF_SHA256
HPKEParameterSpec.AEAD_AES_128_GCM
```

Do not pick the three components arbitrarily. Fix the suite in the application protocol and verify that implementations/providers on both ends support that suite.

## 3. Data the sender must pass to the recipient

After initializing `Cipher` in encryption mode with the recipient's public key, the sender retrieves the KEM encapsulation via `Cipher.getIV()`. With HPKE, this value is the **encapsulation message (`enc`)** that the recipient needs to recover the shared secret. Even though the method is named `getIV()`, do not confuse it with manually generating an IV for a regular AES-GCM cipher.

An application envelope may carry the following fields:

| Field | Purpose |
| --- | --- |
| `version` | Envelope/application protocol format version |
| `keyId` | Selects the right recipient private key |
| `kemId`, `kdfId`, `aeadId` | Selects the right HPKE suite, unless fixed by the protocol |
| `enc` | KEM encapsulation obtained from sender `Cipher.getIV()` |
| `ciphertext` | Output of the sender's `doFinal()` |
| `aad` or equivalent metadata | Data outside the ciphertext that is authenticated, if the application uses AAD |

The `info` value is context data for the HPKE key schedule. Both sides must supply the same `info`; the application can define it statically in the protocol or reconstruct it from authenticated metadata. Do not treat `info` as a secret or as a substitute for AAD. Never put PSKs or private keys inside the envelope.

`enc` is not secret, but it must be transmitted intact. If `enc` is lost, truncated, or paired with the wrong ciphertext, the recipient cannot reconstruct the proper context to decrypt.

## 4. Configuring HPKEParameterSpec on the receiving side

`HPKEParameterSpec.of(kemId, kdfId, aeadId)` creates a configuration in `mode_base` with an empty `info`. The `with...` methods return a new `HPKEParameterSpec` without modifying the existing object.

The receiving side needs to provide:

1. The same KEM/KDF/AEAD identifiers used by the sender.
2. The same `info` if the sender set one.
3. The encapsulation received from the sender via `withEncapsulation(enc)`.
4. A PSK or authentication public key if the protocol selects the corresponding mode.

```java
import java.util.HexFormat;
import javax.crypto.spec.HPKEParameterSpec;

byte[] info = HexFormat.of().parseHex("010203040506");
byte[] enc = receivedEnvelope.encapsulation();

HPKEParameterSpec recipientParameters = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM
).withInfo(info)
 .withEncapsulation(enc);
```

`withEncapsulation` copies the input byte array to prevent callers from mutating the array after configuration. `withInfo` also copies the data. Following the RFC 9180 recommendation noted in the JDK API, `info` should be no longer than 64 bytes; `withInfo` requires a non-`null`, non-empty array. If no custom context is needed, leave `info` empty by default instead of calling `withInfo(new byte[0])`.

## 5. Decrypting ciphertext with the recipient's private key

The receiving side uses the single algorithm name `HPKE`, never a transformation string like `HPKE/...`. Initialize the cipher in `DECRYPT_MODE` with the recipient's own private key and the `HPKEParameterSpec` holding the encapsulation.

```java
import java.nio.charset.StandardCharsets;
import java.security.PrivateKey;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

static byte[] decryptEnvelope(
        PrivateKey recipientPrivateKey,
        byte[] enc,
        byte[] ciphertext
) throws Exception {

    byte[] info = HexFormat.of().parseHex("010203040506");

    HPKEParameterSpec parameters = HPKEParameterSpec.of(
            HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
            HPKEParameterSpec.KDF_HKDF_SHA256,
            HPKEParameterSpec.AEAD_AES_128_GCM
    ).withInfo(info)
     .withEncapsulation(enc);

    Cipher recipientCipher = Cipher.getInstance("HPKE");
    recipientCipher.init(
            Cipher.DECRYPT_MODE,
            recipientPrivateKey,
            parameters
    );

    return recipientCipher.doFinal(ciphertext);
}
```

`doFinal(ciphertext)` returns plaintext only after AEAD authentication succeeds. If the ciphertext is tampered with, `enc` mismatches, the key is wrong, or parameters differ from the sender's, decryption fails. Never process partial plaintext or ignore authentication failures.

In production, catch and classify errors internally, but return a generic failure notice to untrusted callers to avoid creating an oracle that leaks information about keys, suites, or ciphertext validity.

## 6. Round-trip example to understand recipient-side data

The complete example below generates a recipient key pair, simulates the sender creating the encapsulation/ciphertext, and then performs decryption on the recipient side. Key generation in the example is for demonstration only; real applications should load a managed private key and distribute an authenticated public key.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

public class HpkeRecipientDemo {
    public static void main(String[] args) throws Exception {
        // Recipient generates a key pair. The private key stays on the recipient side.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = generator.generateKeyPair();

        byte[] info = HexFormat.of().parseHex("010203040506");
        byte[] plaintext = "Thông điệp gửi đến người nhận"
                .getBytes(StandardCharsets.UTF_8);

        // Sender simulation: receives only the recipient's public key.
        Cipher sender = Cipher.getInstance("HPKE");
        HPKEParameterSpec senderParameters = HPKEParameterSpec.of(
                HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                HPKEParameterSpec.KDF_HKDF_SHA256,
                HPKEParameterSpec.AEAD_AES_128_GCM
        ).withInfo(info);

        sender.init(
                Cipher.ENCRYPT_MODE,
                recipientKeys.getPublic(),
                senderParameters
        );

        // enc is the KEM encapsulation; must be sent along with the ciphertext.
        byte[] enc = sender.getIV();
        byte[] ciphertext = sender.doFinal(plaintext);

        // Recipient side: uses the corresponding private key and received enc.
        Cipher recipient = Cipher.getInstance("HPKE");
        HPKEParameterSpec recipientParameters = HPKEParameterSpec.of(
                HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                HPKEParameterSpec.KDF_HKDF_SHA256,
                HPKEParameterSpec.AEAD_AES_128_GCM
        ).withInfo(info)
         .withEncapsulation(enc);

        recipient.init(
                Cipher.DECRYPT_MODE,
                recipientKeys.getPrivate(),
                recipientParameters
        );

        byte[] recovered = recipient.doFinal(ciphertext);
        if (!Arrays.equals(plaintext, recovered)) {
            throw new IllegalStateException("HPKE round-trip failed");
        }

        System.out.println(new String(recovered, StandardCharsets.UTF_8));
    }
}
```

In a real protocol, sender and recipient are separate processes. The sender packages `enc`, `ciphertext`, `keyId`, and required metadata into an envelope. The recipient looks up the private key by `keyId`, builds the matching `HPKEParameterSpec`, and decrypts. Never transmit `recipientKeys.getPrivate()` or the shared secret over the network.

## 7. AAD and info have different roles

`info` and AAD can both bind application context into HPKE, but they are used at different stages:

| Data | Role | What the receiving side must do |
| --- | --- | --- |
| `info` | Participates in the key schedule, separating HPKE usage/context | Supply the exact same byte sequence when creating `HPKEParameterSpec` |
| AAD | Unencrypted data authenticated by AEAD alongside ciphertext | Call `updateAAD()` with the exact byte sequence before `doFinal()` |
| `enc` | KEM encapsulation to recover the shared secret | Pass into `withEncapsulation()` |
| `ciphertext` | Encrypted content including the authentication tag | Pass to `doFinal()` |

For example, if the sender authenticates metadata such as document type and tenant ID using AAD, the recipient must construct that exact same byte sequence:

```java
byte[] aad = (tenantId + ":" + documentType)
        .getBytes(StandardCharsets.UTF_8);

recipientCipher.updateAAD(aad);
byte[] plaintext = recipientCipher.doFinal(ciphertext);
```

The sender must also call `updateAAD(aad)` before processing the ciphertext. AAD is not encrypted, so the recipient can still inspect it, but if it is modified, AEAD verification fails. Use structured, unambiguous encoding; avoid naive string concatenation if different inputs could collide into the same delimiters.

## 8. PSK mode and authenticated mode on the receiving side

HPKE defines four modes. `HPKEParameterSpec.of(...)` creates `mode_base` by default. Base mode protects content for the recipient, but **does not authenticate the sender's identity**. Anyone with the recipient's public key can craft a valid ciphertext.

| Mode | Sender provides | Recipient provides | Purpose |
| --- | --- | --- | --- |
| `mode_base` | Recipient public key | Recipient private key | Encrypts to recipient without authenticating sender |
| `mode_psk` | PSK and `psk_id` per protocol config | Same PSK and `psk_id` | Both sides share an out-of-band secret |
| `mode_auth` | Sender's authentication private key | Sender's corresponding authentication public key | Proves sender possesses the private key |
| `mode_auth_psk` | Sender private key and PSK/ID | Sender public key and same PSK/ID | Combines both authentication factors |

### Receiving with PSK

If the protocol uses `mode_psk`, the receiving side must call `withPsk` with the exact secret key and identifier:

```java
HPKEParameterSpec recipientParameters = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM
).withInfo(info)
 .withPsk(preSharedKey, pskId)
 .withEncapsulation(enc);
```

RFC 9180 requires a PSK to have at least 32 bytes of entropy. `psk_id` must be non-empty; the RFC recommends capping both key and identifier at 64 bytes for better interoperability. PSKs must be distributed/stored securely; never place them in the envelope.

### Receiving with a sender authentication key

With `mode_auth`, the sender configures `withAuthKey(senderPrivateKey)`. The recipient must configure `withAuthKey(senderPublicKey)`:

```java
HPKEParameterSpec recipientParameters = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM
).withInfo(info)
 .withAuthKey(authenticatedSenderPublicKey)
 .withEncapsulation(enc);
```

The sender's authentication public key must also be bound to an identity via certificates, pinning, or trust configuration. `withAuthKey` does not automatically verify certificate chains or sender authorization. Not every KEM supports `mode_auth`/`mode_auth_psk`; the API may throw `InvalidAlgorithmParameterException` on initialization if the mode is unsupported.

## 9. One context can process multiple messages in order

Once the HPKE cipher is initialized, sender and recipient can call `doFinal()` multiple times. Each `doFinal` corresponds to one complete message, and HPKE automatically increments an internal sequence counter to derive distinct nonces.

Example illustrating the recipient-side pattern:

```java
// Cipher was initialized once with private key, suite, and enc.
for (ReceivedMessage message : messagesInOriginalOrder) {
    if (message.aad() != null) {
        recipientCipher.updateAAD(message.aad());
    }

    byte[] plaintext = recipientCipher.doFinal(message.ciphertext());
    handleAuthenticatedPlaintext(plaintext);
}
```

Important conditions:

- Each recipient `doFinal` must receive exactly one complete ciphertext.
- The call count and order must match the sender within the same HPKE context.
- If AAD is used, each message's AAD must match and be supplied before its corresponding `doFinal`.
- Never skip messages, reorder them, or arbitrarily retry a ciphertext within the same context; the sequence counters on both sides will diverge.
- If messages need to be decrypted independently, create a separate HPKE context per message or design explicit protocol sequencing.

This differs from using `AES/GCM/NoPadding` directly: HPKE manages nonces by context sequence. Never take `getIV()` and pass it as an IV to another AES-GCM cipher.

## 10. Authentication, replay, and key lifecycle

HPKE provides ciphertext security for the chosen context and mode, but applications still need to design message handling and identity management:

- **Base mode does not authenticate the sender:** if you need to know who sent the message, pick an authenticated mode or use a separate digital signature/authentication protocol.
- **Application-layer replay:** a valid envelope can be replayed if the application accepts it again. Include a message ID/sequence in AAD and maintain replay-protection state per business policy.
- **Key rotation:** carry `keyId` in the envelope and retain older private keys long enough to decrypt still-valid data.
- **Private-key storage:** protect private keys via keystore/HSM/secret management; restrict access permissions and audit operations.
- **Metadata integrity:** place tenant ID, payload type, version, or critical resource IDs in AAD if they must be authenticated alongside the ciphertext.
- **Error handling:** never hand plaintext to the application before `doFinal` authenticates successfully; never leak detailed decryption error reasons to untrusted callers.

HPKE does not distribute public keys, verify certificate trust, grant data authorization, or replace TLS for transport channels. Applications must combine recipient identification, sender authentication, and appropriate key storage policies.

## 11. Common decryption errors

| Error/scenario | Cause | Resolution |
| --- | --- | --- |
| `NoSuchAlgorithmException` when calling `Cipher.getInstance("HPKE")` | Current provider does not offer HPKE | Check JDK/provider, use a provider supporting HPKE, and verify suite |
| `InvalidKeyException` on `init` | Key type mismatches KEM or implementation does not support the key | Check X25519/P-256/P-384/P-521/X448 and provider |
| `InvalidAlgorithmParameterException` | Missing `enc` on receiving side, unsupported suite, invalid parameters or mode | Check suite, mode, `withEncapsulation`, and auth key |
| `AEADBadTagException` or `BadPaddingException` | Ciphertext tampered with, wrong private key, wrong `enc`, `info`, PSK, or AAD | Treat as an authentication/decryption failure; discard plaintext |
| Second message fails to decrypt | Both sides called `doFinal` in different order/counts or AAD mismatched | Synchronize sequence and AAD within the same context |
| Misusing `getIV()` as an AES-GCM nonce | Confusing the method name with traditional IVs | Treat this HPKE value as the KEM encapsulation and pass via `withEncapsulation()` |
| Switching suite after receiving envelope | Suite metadata out of sync with sender | Use the exact agreed KEM/KDF/AEAD identifiers |

Do not automatically brute-force multiple private keys, suites, or AAD values and return detailed reasons to untrusted clients. Design explicit key IDs and protocol versions to select the right configuration before decrypting.

## 12. Checking provider and support coverage

`HPKEParameterSpec` defines standard constants, yet the Java API notes that an HPKE implementation may support all, some, or none of the listed identifiers. Oracle's JDK 26 Release Notes record that RFC 9180 KEM/KDF/AEAD identifiers are supported in that JDK; other providers may differ in coverage.

You can check which provider is selected:

```java
Cipher cipher = Cipher.getInstance("HPKE");
System.out.println("HPKE provider: " + cipher.getProvider().getName());
```

A successful `Cipher.getInstance` check only confirms a provider supplies the `HPKE` algorithm name; it does not prove the provider supports every suite or mode. Run integration tests with your exact key types, KEM/KDF/AEAD, modes, and production configuration. Do not silently switch providers or suites between peers.

## 13. API status across JDKs

| JDK | HPKE in Java | Status |
| --- | --- | --- |
| JDK 25 and earlier | No `HPKE` Cipher or `HPKEParameterSpec` in Java SE | External library/provider required if HPKE is needed |
| JDK 26 | Added `Cipher` named `HPKE` and `HPKEParameterSpec` (`Since: 26`) | Stable Java SE API |
| JDK 27 | Continues to provide the same HPKE API | Stable Java SE API |

HPKE belongs to module `java.base`, packages `javax.crypto` and `javax.crypto.spec`. Neither `--enable-preview` nor `--add-modules` is needed. For custom runtime images built with `jlink`, module `java.base` is always the base module.

## Takeaways

- The recipient holds a KEM key pair: the public key is distributed to senders, and the private key is protected on the recipient side.
- The sender initializes `Cipher("HPKE")` with the recipient's public key; after `init`, it retrieves `enc` via `senderCipher.getIV()`.
- The recipient uses its private key, the same KEM/KDF/AEAD identifiers, `info`, and `withEncapsulation(enc)` to initialize `DECRYPT_MODE`.
- `getIV()` in HPKE supplies the encapsulation message, not an IV to pass manually to AES-GCM.
- `doFinal(ciphertext)` returns plaintext only after AEAD authentication succeeds.
- Base mode does not authenticate the sender's identity; use `mode_auth`, PSK, or a dedicated authentication mechanism when sender identity is required.
- AAD is supplied via `updateAAD()` before `doFinal()`; `info` is the key schedule context; the two do not substitute for one another.
- An HPKE context can process multiple messages, but order and `doFinal()` counts must match on both sides.
- The HPKE API is a stable Java SE API since JDK 26; JDK 27 continues to support it with no preview flags required.

## References

- [HPKEParameterSpec, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html) — suite identifiers, `withEncapsulation`, `withInfo`, PSK/auth keys, and sequence rules.
- [HPKEParameterSpec, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html) — confirms the API remains available in JDK 27.
- [Cipher, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html) — `getInstance`, `init`, `getIV`, `updateAAD`, and `doFinal`.
- [Java Cryptography Architecture Reference Guide, Java SE 26](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html) — sender/recipient examples and HPKE configuration.
- [Java Cryptography Architecture Reference Guide, Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html) — HPKE guide on JDK 27.
- [JDK 26 Release Notes — Hybrid Public Key Encryption](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — HPKE `Cipher` feature and supported algorithm identifiers in JDK 26.
- [JDK Providers Documentation, SunJCE](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html) — HPKE, DHKEM, and HKDF services in Oracle JDK providers.
- [RFC 9180 — Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180) — definition of HPKE, KEM/KDF/AEAD, modes, encapsulation, and sequences.
