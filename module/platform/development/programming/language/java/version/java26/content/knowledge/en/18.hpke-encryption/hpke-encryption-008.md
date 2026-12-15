# Key Management, Providers, and Compatibility

Starting in Java SE 26, applications can use Hybrid Public Key Encryption (HPKE) via the Java Cryptography Architecture (JCA). The API provides a Cipher with the standard algorithm name HPKE and HPKEParameterSpec to configure the KEM, KDF, and AEAD triple along with HPKE mode parameters. This is an official API in JDK 26, not a preview or incubator feature.

HPKE per RFC 9180 combines three components: Key Encapsulation Mechanism (KEM) to establish a shared secret, Key Derivation Function (KDF) to derive keys, and Authenticated Encryption with Associated Data (AEAD) to encrypt messages. Calling the API properly is only one part of deployment. Applications must also manage private keys, distribute public keys, pick providers supporting the right suite, package transmitted data, and control the encryption context lifecycle.

## 1. The HPKE API in JDK 26

Two main components:

- `Cipher.getInstance("HPKE")`: obtains an HPKE implementation from a JCA provider. HPKE does not use a transformation of the form `algorithm/mode/padding`; pass the exact single name `"HPKE"`.
- `HPKEParameterSpec`: configures RFC 9180 KEM, KDF, and AEAD identifiers; attaches `info`, PSK, authentication keys, or encapsulation messages.

The sender initializes `Cipher` in `ENCRYPT_MODE` with **the recipient's public key**. The recipient initializes `Cipher` in `DECRYPT_MODE` with **the recipient's own private key**. Both sides must use the exact same set of identifiers and matching application parameters.

Example exchanging a message using X25519, HKDF-SHA256, and AES-128-GCM:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

public class HpkeRoundTrip {
    public static void main(String[] args) throws Exception {
        // Recipient creates a long-lived key pair; the private key must be protected.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = generator.generateKeyPair();

        byte[] info = "orders-api/v1".getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Order A-1042".getBytes(StandardCharsets.UTF_8);

        HPKEParameterSpec senderParameters = HPKEParameterSpec.of(
                HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                HPKEParameterSpec.KDF_HKDF_SHA256,
                HPKEParameterSpec.AEAD_AES_128_GCM)
                .withInfo(info);

        Cipher sender = Cipher.getInstance("HPKE");
        sender.init(Cipher.ENCRYPT_MODE, recipientKeys.getPublic(),
                senderParameters);

        // This is the KEM encapsulation message (enc), not a regular
        // AEAD IV even though the API returns it via getIV().
        byte[] encapsulation = sender.getIV();
        byte[] ciphertext = sender.doFinal(plaintext);

        HPKEParameterSpec recipientParameters = HPKEParameterSpec.of(
                HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                HPKEParameterSpec.KDF_HKDF_SHA256,
                HPKEParameterSpec.AEAD_AES_128_GCM)
                .withInfo(info)
                .withEncapsulation(encapsulation);

        Cipher recipient = Cipher.getInstance("HPKE");
        recipient.init(Cipher.DECRYPT_MODE, recipientKeys.getPrivate(),
                recipientParameters);

        byte[] recovered = recipient.doFinal(ciphertext);
        if (!Arrays.equals(plaintext, recovered)) {
            throw new IllegalStateException("HPKE round-trip failed");
        }
    }
}
```

This example illustrates the API flow. In a real application, the recipient creates and stores key pairs according to a key management lifecycle; the sender receives only a public key authenticated over a trusted channel. Never generate a brand-new recipient key pair for every request if your application protocol requires a stable recipient identity.

## 2. KEM, KDF, and AEAD identifiers

`HPKEParameterSpec.of(kem_id, kdf_id, aead_id)` accepts numeric codes per RFC 9180 and returns a configuration in `mode_base` with an empty `info`. JDK 26 provides standard constants:

| Component | Constant in JDK 26 | Meaning |
|---|---|---|
| KEM | `KEM_DHKEM_P_256_HKDF_SHA256` | DHKEM with P-256 and HKDF-SHA256 |
| KEM | `KEM_DHKEM_P_384_HKDF_SHA384` | DHKEM with P-384 and HKDF-SHA384 |
| KEM | `KEM_DHKEM_P_521_HKDF_SHA512` | DHKEM with P-521 and HKDF-SHA512 |
| KEM | `KEM_DHKEM_X25519_HKDF_SHA256` | DHKEM with X25519 and HKDF-SHA256 |
| KEM | `KEM_DHKEM_X448_HKDF_SHA512` | DHKEM with X448 and HKDF-SHA512 |
| KDF | `KDF_HKDF_SHA256`, `KDF_HKDF_SHA384`, `KDF_HKDF_SHA512` | Key derivation using the corresponding HKDF |
| AEAD | `AEAD_AES_128_GCM`, `AEAD_AES_256_GCM` | AES-GCM authenticated encryption |
| AEAD | `AEAD_CHACHA20_POLY1305` | ChaCha20-Poly1305 authenticated encryption |
| AEAD | `EXPORT_ONLY` | Export-only secret mode; not an AEAD for payload encryption |

Both sides must agree on all three identifiers exactly. Do not match only the KEM and assume KDF or AEAD will be negotiated automatically. The application protocol must define allowed suites, protocol versions, and how both sides know which suite was used.

In Oracle JDK 26, the release notes announce support for the KEM, KDF, and AEAD identifiers defined in RFC 9180. However, the `HPKEParameterSpec` contract states explicitly that another HPKE implementation may support only a subset or none of those identifiers; providers may also add custom identifiers. Therefore, when moving to a different JDK vendor, provider, or HSM, verify the actual suite.

RFC 9180 HPKE uses DHKEMs based on elliptic/XDH curves. Never infer that the JDK having ML-KEM means RFC 9180 HPKE uses ML-KEM or has become post-quantum HPKE. If post-quantum security is required, you need an explicitly supported HPKE/KEM design and standard; never swap KEM IDs arbitrarily inside an RFC 9180 configuration.

## 3. Managing recipient keys

In the typical HPKE model, the recipient holds an asymmetric key pair:

- **Public key** is distributed to senders so they can encrypt data addressed to the recipient.
- **Private key** stays strictly on the recipient side for decryption.

A public key does not need secrecy, but its integrity and owner identity must be authenticated. If a sender receives a substituted public key, data may be encrypted for an attacker. HPKE does not supply a PKI, directory, or certificate validation flow on its own; applications must authenticate public keys via certificates, pinning, a trusted directory, or equivalent key governance.

Private keys must be protected using a keystore, secret-management system, or HSM per operational requirements. Never write private keys, PSKs, shared secrets, or secret content to logs. Restrict key-read permissions by service identity and separate key administration permissions from routine data access.

Example generating an X25519 key in a test environment:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
KeyPair recipientKeyPair = generator.generateKeyPair();

byte[] publicKeyEncoding = recipientKeyPair.getPublic().getEncoded();
// Store the private key in a KeyStore/HSM per system policy.
// Distribute the public key only after binding it to a trusted identity and key ID.
```

The snippet above only creates keys in memory. Production applications must explicitly specify:

1. Who is authorized to create, activate, rotate, and revoke keys.
2. Which key is used to encrypt new data.
3. Which older keys must remain retained to decrypt stored ciphertexts.
4. How `recipientKeyId` is attached to envelopes to select the right private key during decryption.
5. Retention periods, backup, recovery, and key destruction.

When rotating keys, never overwrite an older private key if stored ciphertexts still need decryption. Use key IDs and lifecycle states so senders select the active public key while recipients can still look up older keys during the retention window.

## 4. JCA providers and compatibility

HPKE is a provider-based JCA service. The `Cipher` and `HPKEParameterSpec` APIs standardize invocation; providers execute the algorithms and decide which key types and suites are accepted.

Oracle JDK 26 and JDK 27 documentation list `HPKE` under SunJCE's `Cipher` services. SunJCE also lists KDFs `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512` and KEM `DHKEM`; provider documentation notes DHKEM accepts EC keys on `secp256r1`, `secp384r1`, `secp521r1` and XDH keys on Curve25519/Curve448.

Do not hard-code a provider name for general applications:

```java
// Prefer letting JCA choose a suitable implementation.
Cipher hpke = Cipher.getInstance("HPKE");
```

Calling `Cipher.getInstance("HPKE")` successfully only proves the runtime found a provider registering that service. It does not prove the provider supports the key type and parameter set your application will pass. The provider may still reject them at `init()` if the key or suite is unsupported.

You can inspect providers registered for `Cipher.HPKE`:

```java
import java.security.Provider;
import java.security.Security;

Provider[] providers = Security.getProviders("Cipher.HPKE");
if (providers == null || providers.length == 0) {
    throw new IllegalStateException("No HPKE Cipher provider is installed");
}

for (Provider provider : providers) {
    System.out.printf("HPKE provider: %s %s%n",
            provider.getName(), provider.getVersionStr());
}
```

Once `Cipher.init()` succeeds, log `cipher.getProvider()` in diagnostics to see which provider was actually selected. JCA may defer provider selection until initialization because a key object may only be accepted by certain providers.

## 5. Probing a provider with exact keys and suites

A compatibility check should run against the exact JDK, provider, key type, KEM/KDF/AEAD, and mode used in production. Do not inspect `Security.getProviders()` alone and conclude all HPKE configurations will work.

Example probing an X25519 suite:

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

static String probeHpkeX25519() throws GeneralSecurityException {
    KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
    KeyPair recipientKeys = generator.generateKeyPair();

    HPKEParameterSpec parameters = HPKEParameterSpec.of(
            HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
            HPKEParameterSpec.KDF_HKDF_SHA256,
            HPKEParameterSpec.AEAD_AES_128_GCM);

    Cipher cipher = Cipher.getInstance("HPKE");
    cipher.init(Cipher.ENCRYPT_MODE, recipientKeys.getPublic(), parameters);
    return cipher.getProvider().getName();
}
```

During testing, distinguish these errors:

| Error | Possible cause | Resolution |
|---|---|---|
| `NoSuchAlgorithmException` | No provider registers `Cipher.HPKE` | Select a supported runtime/provider or add a vetted provider |
| `InvalidKeyException` | No implementation accepts the key type or key is invalid | Check KEM, key algorithm, curve, and provider |
| `InvalidAlgorithmParameterException` | Suite or HPKE parameter rejected by implementation | Check KEM/KDF/AEAD, mode, `info`, PSK, auth key, and encapsulation |
| `InvalidKeyException` on HSM key | HPKE provider cannot use token/non-extractable key | Confirm HPKE provider supports that key; never export private key from HSM to work around errors |

Testing must cover both encryption and decryption, not just sender initialization. A provider may accept a sender key while rejecting a recipient key or encapsulation parameters.

## 6. HSM, PKCS#11, and FIPS environments

In environments using HSMs or smart cards, private keys may be non-exportable key objects. The SunPKCS11 provider bridges JCA to the device's PKCS#11 library; however, a device supporting primitives like ECDH, AES-GCM, or HKDF does not prove it exposes a `Cipher.HPKE` service.

Before selecting an HSM/provider:

- Confirm the provider registers `Cipher.HPKE`.
- Confirm the HPKE implementation can use the actual token key type directly.
- Verify the exact KEM, KDF, AEAD, and mode supported by the device/provider.
- Run round-trip and interoperability tests with non-extractable keys in a production-like environment.
- Verify key rotation, backup, recovery, and HSM access controls.

For FIPS or compliance certification requirements, check the certification scope of the cryptographic module, provider, composite algorithms, and operational configuration. Never assume HPKE is approved simply because a component such as AES-GCM or SHA-256 exists in a certified provider. Confirm explicitly whether the HPKE service and suite configuration fall within the approved scope.

## 7. Four HPKE modes and authentication key management

`HPKEParameterSpec.of(...)` builds a `mode_base` configuration by default. Additional parameters enable the other modes:

| Mode | Additional parameters | Authentication meaning |
|---|---|---|
| `mode_base` | No PSK or sender authentication key | Encrypts to recipient public key; does not authenticate sender identity |
| `mode_psk` | `withPsk(psk, psk_id)` on both sides | Recipient verifies sender knows the corresponding PSK |
| `mode_auth` | `withAuthKey(...)` | Recipient verifies sender possesses the corresponding authentication private key |
| `mode_auth_psk` | Both `withAuthKey(...)` and `withPsk(...)` | Combines asymmetric key authentication and PSK |

For `mode_auth`, the sender calls `withAuthKey()` with its own private key; the recipient calls it with the sender's public key. For PSK mode, both sides must have the same PSK and `psk_id`. PSK and `psk_id` must be supplied together per RFC 9180 rules.

Example building an auth mode configuration:

```java
HPKEParameterSpec senderAuth = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM)
        .withInfo(info)
        .withAuthKey(senderPrivateKey);

HPKEParameterSpec recipientAuth = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM)
        .withInfo(info)
        .withEncapsulation(encapsulation)
        .withAuthKey(senderPublicKey);
```

Do not confuse `mode_base` with mutual authentication. In base mode, anyone with the recipient's public key can create valid ciphertext for the recipient; data gains confidentiality and integrity, yet the recipient does not know who sent it. Auth mode proves possession of the sender private key at the cryptographic level; the application must still map the sender public key to a trusted identity.

With the RFC 9180 DHKEMs, sender authentication guarantees have key-compromise impersonation (KCI) limits as described in the RFC. Never treat Auth mode as an identity certificate or a substitute for verifying sender keys and application trust policies.

PSKs should be generated randomly with strong entropy and stored in an appropriate secret manager or HSM. Never use user passwords directly as PSKs; if a workflow must start from a password, design dedicated password-based key derivation and policy rather than passing raw passwords to `withPsk()`.

## 8. info, AAD, and application context

`info` is application data fed into the key schedule to bind the key-usage context. Sender and recipient must supply the exact same byte sequence. You can use a stable context string containing protocol name, version, tenant, or message type:

```java
byte[] info = "billing-api/v2|invoice-envelope".getBytes(StandardCharsets.UTF_8);
HPKEParameterSpec parameters = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM)
        .withInfo(info);
```

Never put secrets into `info`; it is not a place for passwords or keys. Nor does `info` replace sender authentication, authorization, or public-key verification.

`Cipher.updateAAD(byte[])` can authenticate metadata outside the plaintext, such as content type, message ID, or envelope version. AAD is not encrypted, yet modifying AAD causes ciphertext verification to fail. Both sides must pass identical AAD data and call `updateAAD()` before plaintext/ciphertext data.

Never use AAD or `info` as an automatic replay-protection mechanism. If the application needs replay protection, maintain message IDs/sequence numbers, processed state, and duplicate-rejection policies at the protocol layer.

## 9. Packaging transmitted data

The HPKE API does not define an application envelope. The sender needs to transmit at minimum:

- `recipientKeyId`: identifies the recipient's public key so the receiver picks the right private key.
- `suiteId` or a protocol-fixed suite configuration.
- `encapsulation`: bytes obtained from `senderCipher.getIV()` after initialization.
- `ciphertext`: result of `senderCipher.doFinal(...)`.
- Required metadata such as protocol version, message ID, or content type.

`getIV()` shares its name with typical IV APIs, yet in HPKE it returns the KEM encapsulation message (`enc`) for the recipient to reconstruct the shared secret. Do not treat these bytes as an AES-GCM nonce and do not replace them with an application-generated IV.

The recipient looks up the private key by `recipientKeyId`, checks the suite against the protocol allowlist, constructs `HPKEParameterSpec` with `info`, AAD, and `withEncapsulation(encapsulation)`, and decrypts the ciphertext. Never trust arbitrary suite IDs from messages if doing so lets an attacker force a downgrade to weaker algorithms; suite policies must be configured and enforced by the application.

Conceptual envelope structure example:

```text
Envelope {
  version,
  recipientKeyId,
  suiteId,
  encapsulation,
  messageId,
  ciphertext
}
```

These fields must be serialized in a format with clear framing and size bounds. When metadata needs protection, feed its canonical representation into AAD or authenticate it with an appropriate protocol mechanism. Avoid delimiter-free string concatenation or serializing the same object differently on the two sides.

## 10. Cipher lifecycle and sequence counter

HPKE differs from using a conventional AEAD cipher. Once initialized, each `doFinal()` completes an HPKE message using a distinct nonce derived from an internal sequence counter. You can call `doFinal()` multiple times on the same encryption context.

The recipient must process exactly one complete ciphertext per `doFinal()` call. The count and order of calls on the receiving side must match the sending side. This implies:

- When sending multiple messages in one context, ensure the transport preserves order and drops no messages.
- Never share a single `Cipher` context across concurrent processing threads without proper serialization.
- If messages are stored, distributed independently, or can arrive out of order, consider creating a separate context per message or defining explicit framing/sequencing at the application layer.
- When a context loses state, you cannot arbitrarily reinitialize the recipient and continue decrypting subsequent ciphertexts from the old sender context.

Example adding AAD and processing a message:

```java
byte[] aad = "invoice|tenant-42|message-1001"
        .getBytes(StandardCharsets.UTF_8);

sender.updateAAD(aad);
byte[] ciphertext = sender.doFinal(plaintext);

recipient.updateAAD(aad);
byte[] plaintextAgain = recipient.doFinal(ciphertext);
```

For multiple messages, each `doFinal()` call corresponds to one independent ciphertext in the same context, and that message's AAD must be supplied on both sides before the message data. Managing sequences, message counts, and decryption errors is part of protocol state.

## 11. Security limitations to handle at the application layer

HPKE provides ciphertext encryption and authentication for the chosen suite, yet RFC 9180 does not replace a full communication protocol:

- **Does not distribute keys:** applications must authenticate recipient public keys and manage identities/key IDs.
- **Base mode does not authenticate the sender:** use Auth, PSK, or AuthPSK if business logic needs source authentication.
- **Does not prevent replay automatically:** message IDs, sequence tracking, and anti-replay policies must be designed by the application.
- **Does not handle reordering/loss automatically:** multi-message contexts depend on strict ordering; appropriate framing and transport are required.
- **Does not hide plaintext length:** if length is sensitive data, the application must apply padding or protocol-specific countermeasures.
- **Does not provide forward secrecy against recipient private-key compromise:** an attacker storing ciphertexts can decrypt them if they later capture the matching recipient private key. Key lifecycle management and storage risks must account for this.
- **Does not prevent downgrades automatically:** suite allowlists and protocol versions must be defined, verified, and enforced.

HPKE also does not replace TLS. TLS protects the transport channel, authenticates endpoints, and provides transport guarantees. HPKE can add message-layer encryption when payloads must be protected across multiple hops or stored as ciphertext on intermediary systems.

## 12. Key and provider test matrix

Before deploying HPKE to production, include integration tests for each runtime/provider/key combination:

| Test group | Coverage |
|---|---|
| Provider discovery | `Cipher.HPKE` has a registered provider; record selected provider |
| KEM/key compatibility | Configured X25519, X448, or EC curve actually works |
| KDF/AEAD suite | Every allowlisted suite initializes and round-trips cleanly |
| Mode | Base, PSK, Auth, and AuthPSK tested as required |
| Interoperability | Sender/recipient on two different runtimes or providers decrypt the same envelope |
| Key lifecycle | Key ID, rotation, revocation, decrypting old ciphertexts, and backup recovery |
| Authentication | Wrong sender key, PSK, `psk_id`, `info`, or AAD must fail as expected |
| Message context | Multiple `doFinal()`, out-of-order, missing message, duplicate, and context reset |
| HSM/FIPS | Non-extractable keys, provider executing HPKE, and certification scope |
| Failure handling | NoSuchAlgorithmException, InvalidKeyException, InvalidAlgorithmParameterException, and AEAD tag failures |

Do not test solely with two Ciphers inside the same JVM and the same provider. To confirm real compatibility, test the JDK versions, providers, key encodings, and envelopes used by independent systems. Keep public RFC 9180 test vectors if the deployment must interoperate with non-Java HPKE libraries.

## 13. API status and upgrade requirements

| Component | Status in Java SE 26 |
|---|---|
| `Cipher` algorithm `HPKE` | Official JCA API |
| `HPKEParameterSpec` | Official API, `Since: 26`; remains in Java SE 27 |
| RFC 9180 KEM/KDF/AEAD identifiers | Constants in `HPKEParameterSpec`; execution support depends on provider |
| SunJCE HPKE | Listed under Cipher services in Oracle JDK 26 and 27 |
| External/HSM providers | Must verify service, key type, suite, and concrete mode |

When compiling with JDK 26 or later, the HPKE API is available without `--enable-preview`. When running on JDK 25 or earlier, `HPKEParameterSpec` does not exist in that runtime's Java SE API; applications must upgrade the runtime or use a vetted compatible library/provider. Do not copy JDK 26 APIs into application code to simulate support.

## 14. Key points to remember

- HPKE in Java SE 26 uses `Cipher.getInstance("HPKE")` and `HPKEParameterSpec`; do not use transformations like `HPKE/AES/GCM`.
- Sender uses recipient public key in `ENCRYPT_MODE`; recipient uses the matching private key in `DECRYPT_MODE`.
- `Cipher.getIV()` returns the KEM encapsulation message for the recipient, not a regular AES-GCM IV.
- Both sides must agree on KEM, KDF, AEAD, `info`, PSK/PSK ID, and authentication keys if required by the mode.
- SunJCE in Oracle JDK 26 includes HPKE, HKDF, and DHKEM; other providers may support only a subset or lack the required suite.
- Checking provider discovery alone is insufficient; you must `init()` with actual keys and `HPKEParameterSpec`, then run round-trip/interoperability tests.
- Private keys and PSKs must be managed via keystore, secret manager, or HSM; public keys must be authenticated and bound to key IDs.
- Base mode does not authenticate the sender; choose Auth/PSK/AuthPSK when business rules require it.
- An HPKE context manages a sequence counter; each `doFinal()` is one message and the receiver must preserve exact order.
- HPKE does not distribute keys, prevent replay, prevent downgrades, or replace TLS; those requirements belong to application protocol design.
- RFC 9180 HPKE with DHKEM does not equate to post-quantum HPKE; never assume ML-KEM is integrated into these suites.

## References

- [Java SE 26 API: HPKEParameterSpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html)
- [Java SE 26 JCA Reference Guide: Securely Exchanging Messages with HPKE](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html)
- [Java SE 26: Oracle JDK Providers — SunJCE and HPKE](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html)
- [JDK 26 Release Notes: Hybrid Public Key Encryption](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [RFC 9180: Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html)
- [Java SE 26 API: Cipher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html)
- [Java SE 26 API: Provider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Provider.html)
- [Java SE 26 API: Security](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Security.html)
- [Java SE 27 API: New API List](https://docs.oracle.com/en/java/javase/27/docs/api/new-list.html)
- [Java SE 27: Oracle JDK Providers — SunJCE and HPKE](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html)
