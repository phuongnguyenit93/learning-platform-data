# Detecting Tampered Ciphertext or Mismatched Parameters

HPKE (*Hybrid Public Key Encryption*) does more than encrypt data. It combines KEM, KDF, and AEAD so the recipient can both recover the session key and verify the integrity and authenticity of every message. If any byte of the ciphertext, authentication tag, or associated authenticated data is modified, decryption must fail and the application must not use the plaintext.

When integrating HPKE, a hard-to-diagnose error often arises even when both sides use the right private/public keys: sender and recipient configured different `info`, ciphersuites, PSKs, PSK IDs, authentication keys, or key encapsulation messages. Some mismatches are caught immediately when initializing `Cipher`; others surface only during the AEAD verification step when calling `doFinal()`.

This lesson uses the standard HPKE API in Java 26 to distinguish the two failure stages, test tampered ciphertext, test mismatched parameters, and design safe error reporting.

## 1. How does HPKE detect data tampering?

HPKE per RFC 9180 combines three components:

1. **KEM (Key Encapsulation Mechanism):** the sender uses the recipient's public key to produce a shared secret and encapsulation message `enc`; the recipient uses the corresponding private key along with `enc` to recover the shared secret.
2. **KDF (Key Derivation Function):** both sides derive the AEAD key, base nonce, and exporter secret from the shared secret and the HPKE context.
3. **AEAD (Authenticated Encryption with Associated Data):** encrypts plaintext and generates an authentication tag. Upon decryption, the recipient verifies the tag before accepting the plaintext.

```mermaid
flowchart LR
    S[Sender: recipient public key] --> K[KEM creates shared secret and enc]
    K --> D[KDF derives key and nonce]
    D --> A[AEAD encrypts plaintext]
    A --> E[enc + ciphertext + tag]
    E --> R[Recipient: enc + private key]
    R --> K2[KEM recovers shared secret]
    K2 --> D2[KDF with same context]
    D2 --> V[AEAD verifies tag]
    V -->|Valid| P[Accept plaintext]
    V -->|Invalid tag / wrong context| X[Reject message]
```

If ciphertext or tag is modified, AEAD fails tag verification and `doFinal()` throws an exception. If the key-derivation inputs differ, the two sides obtain different keys/nonces, and the tag is likewise invalid. Applications must never partially decrypt, ignore tag errors, or try to "rescue" plaintext by probing multiple configurations.

Because HPKE uses AEAD, it provides both confidentiality and message integrity verification. However, `mode_base` does not authenticate the sender's identity: anyone holding the recipient's public key can craft a valid HPKE ciphertext addressed to the recipient. If source authentication is needed, use Auth/PSK/AuthPSK mode and manage the corresponding authentication keys.

## 2. Components that must match between sender and recipient

Both sides must reconstruct the exact same HPKE context. Key parameters include:

| Component | Sender | Recipient | If mismatched |
|---|---|---|---|
| KEM ID | Selects KEM and recipient public key | Selects same KEM and matching private key | May fail immediately at `init()` if key is incompatible; if decapsulation still yields different output, AEAD fails |
| KDF ID | Selects same KDF | Selects same KDF | Derives different keys, typically failing at `doFinal()` if config was accepted |
| AEAD ID | Selects same AEAD | Selects same AEAD | Cannot decrypt / invalid tag, or suite rejected at init |
| `enc` | Obtained from `senderCipher.getIV()` after init | Passed into `withEncapsulation(enc)` | Decapsulation may fail at init or merely produce a mismatched secret caught later by AEAD, depending on KEM |
| `info` | Uses application-protocol byte array | Uses exact same byte array | Different key schedule; usually fails during AEAD verification |
| PSK and `psk_id` | Supplied if using PSK/AuthPSK | Same PSK and same ID | Different key schedule; AEAD fails |
| Authentication key | Sender private key in Auth mode | Sender's corresponding public key | May be caught at decapsulation or during AEAD verification |
| Per-message AAD | Feeds exact AAD data | Supplies exact AAD before ciphertext | AEAD verification fails |
| Message order | Calls `doFinal()` in order | Calls `doFinal()` in same order | Sequence numbers differ; AEAD verification fails |

Parameters must match byte-for-byte, not just look visually alike. For instance, `"tenant-7"` encoded as UTF-8 and a string with the same characters in another charset are not the same byte array. For `info`, PSK ID, and AAD, agree on encoding and serialization on both sides.

### 2.1. `enc` is neither ciphertext nor an AEAD nonce

HPKE has two pieces of data commonly carried separately in an envelope:

- `enc`: encapsulation message produced by the KEM. Java exposes it via `senderCipher.getIV()` after `init(ENCRYPT_MODE, ...)`.
- `ciphertext`: output of `senderCipher.doFinal(plaintext)`, containing the encrypted data plus the AEAD authentication tag.

The name `getIV()` is a shared `Cipher` API method, but for HPKE this value is the KEM encapsulation message per the `HPKEParameterSpec` contract; do not treat it like a conventional AES-GCM IV. HPKE manages nonces internally via the context's sequence number.

If `enc` is modified, the recipient either cannot decapsulate or derives a different shared secret. If the ciphertext is modified, the recipient fails tag verification. Both cases must result in rejecting the data.

## 3. HPKE API on Java 26

Java 26 adds `javax.crypto.spec.HPKEParameterSpec` and standardizes the cipher name `"HPKE"` in JCA. This API is an official Java SE 26 API, not preview or incubator; neither `--enable-preview` nor `--add-modules` is needed.

```java
Cipher sender = Cipher.getInstance("HPKE");
Cipher recipient = Cipher.getInstance("HPKE");
```

Do not use transformation names like `"HPKE/GCM/NoPadding"`. HPKE specifies KEM, KDF, and AEAD through `HPKEParameterSpec`.

Build a parameter spec using `HPKEParameterSpec.of(kemId, kdfId, aeadId)`, then attach additional values as needed:

- `withInfo(byte[])` for application-supplied information.
- `withEncapsulation(byte[])` to supply `enc` on the recipient side.
- `withPsk(SecretKey, byte[])` for PSK and PSK ID.
- `withAuthKey(AsymmetricKey)` for the sender authentication key.

`HPKEParameterSpec` is immutable; the `with...` methods return a new instance. `info`, `encapsulation`, and `psk_id` are copied to prevent callers from mutating arrays after creating the spec.

Note on provider capabilities: the API defines standard IDs, yet an HPKE implementation may support all, some, or none of those IDs. JDK 26 includes HPKE in SunJCE; when using other providers, verify the actual ciphersuite with integration tests. Never assume every provider supports the same KEMs, KDFs, AEADs, or Auth modes.

## 4. Producing a valid message pair

The following example uses X25519, HKDF-SHA256, and AES-128-GCM following the Java SE 26 Security Guide example:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
KeyPair recipientKeys = generator.generateKeyPair();

byte[] info = "billing-service:invoice:v1"
        .getBytes(StandardCharsets.UTF_8);
byte[] plaintext = "Invoice 2026-0042"
        .getBytes(StandardCharsets.UTF_8);

HPKEParameterSpec senderParams = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM)
    .withInfo(info);

Cipher sender = Cipher.getInstance("HPKE");
sender.init(Cipher.ENCRYPT_MODE, recipientKeys.getPublic(), senderParams);

// KEM encapsulation message: send in the envelope alongside the ciphertext.
byte[] enc = sender.getIV();
byte[] ciphertext = sender.doFinal(plaintext);

HPKEParameterSpec recipientParams = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM)
    .withInfo(info)
    .withEncapsulation(enc);

Cipher recipient = Cipher.getInstance("HPKE");
recipient.init(Cipher.DECRYPT_MODE, recipientKeys.getPrivate(), recipientParams);

byte[] recovered = recipient.doFinal(ciphertext);
assert Arrays.equals(plaintext, recovered);
```

In an application, `enc`, ciphertext, and required metadata must be packaged into a well-defined envelope format. The example only demonstrates the API flow; never hard-code private keys, PSKs, or sensitive data in source code.

## 5. Detecting tampered ciphertext

Try modifying one byte in the ciphertext. The example below flips a bit in the final byte; with the AES-GCM ciphersuite, the trailing bytes belong to the authentication tag:

```java
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import javax.crypto.BadPaddingException;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

static byte[] decryptOnce(
        PrivateKey recipientPrivateKey,
        byte[] enc,
        byte[] info,
        byte[] ciphertext) throws GeneralSecurityException {

    HPKEParameterSpec params = HPKEParameterSpec.of(
            HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
            HPKEParameterSpec.KDF_HKDF_SHA256,
            HPKEParameterSpec.AEAD_AES_128_GCM)
        .withInfo(info)
        .withEncapsulation(enc);

    Cipher recipient = Cipher.getInstance("HPKE");
    recipient.init(Cipher.DECRYPT_MODE, recipientPrivateKey, params);
    return recipient.doFinal(ciphertext);
}

byte[] tampered = ciphertext.clone();
tampered[tampered.length - 1] ^= 0x01;

try {
    byte[] unexpected = decryptOnce(
            recipientKeys.getPrivate(), enc, info, tampered);
    throw new AssertionError("Ciphertext was unexpectedly accepted");
} catch (BadPaddingException expected) {
    // AEAD authentication failed. Do not use any plaintext.
}
```

`BadPaddingException` is the parent exception type declared by `Cipher.doFinal()` for decryption failures; an AEAD implementation may throw its subtype `AEADBadTagException`. Catching `BadPaddingException` lets the code handle that subtype without depending on a specific provider.

It is not only tag changes that cause errors. Modifying any byte in the authenticated ciphertext must cause tag mismatch, except with negligible forgery probability per AEAD's cryptographic guarantees. If the ciphertext is truncated or malformed, the implementation may also report `BadPaddingException`, `IllegalBlockSizeException`, or another appropriate decryption exception. Do not rely on one exact exception subtype to classify precisely what an attacker modified.

## 6. Detecting mismatched `info`

`info` participates in the HPKE key schedule to separate key usage purposes or contexts. Both sides must use the exact same byte array. `info` is not automatically sent inside the ciphertext and is not secret; the application must construct or obtain this value from the protocol contract.

For example, suppose the sender uses `billing-service:invoice:v1`, while the recipient uses `billing-service:invoice:v2`:

```java
byte[] wrongInfo = "billing-service:invoice:v2"
        .getBytes(StandardCharsets.UTF_8);

try {
    decryptOnce(recipientKeys.getPrivate(), enc, wrongInfo, ciphertext);
    throw new AssertionError("Mismatched info was unexpectedly accepted");
} catch (BadPaddingException expected) {
    // Both sides derived different contexts/keys; AEAD cannot verify the tag.
}
```

This is generally not a structural error in `HPKEParameterSpec`, so `Cipher.init()` can still succeed. The mismatch is caught when the recipient verifies the ciphertext in `doFinal()`.

Use `info` to bind session-level purpose and context, such as protocol name, protocol version, tenant, or data type. Serialize it in a deterministic, versioned format with consistent encoding; never concatenate arbitrary fields without delimiters or length prefixes, as two distinct field sets could yield the same byte string.

RFC 9180 recommends keeping `info` to at most 64 bytes for interoperability. Use a short, stable, versioned structure; never place full payloads or unbounded data into `info`.

## 7. Other parameter mismatches

Not every mismatch is detected at the same stage:

| Mismatch | When it may be detected | Typical behavior |
|---|---|---|
| Missing `HPKEParameterSpec` | `Cipher.init()` | `InvalidKeyException` per `HPKEParameterSpec` contract |
| Wrong key type for KEM or incompatible key | `Cipher.init()` | `InvalidKeyException` |
| KEM/KDF/AEAD ID unsupported by provider | `Cipher.init()` | `InvalidAlgorithmParameterException` |
| Passing `enc` on sender or omitting `enc` on recipient | `Cipher.init()` | `InvalidAlgorithmParameterException` |
| Using Auth mode with incompatible key or unsupported KEM | `Cipher.init()` | `InvalidAlgorithmParameterException` |
| Tampered or invalid `enc` | Decapsulation in `init()` or AEAD in `doFinal()` | Depends on KEM/provider; do not assume always the same exception |
| Different `info` | Usually in `doFinal()` | `BadPaddingException`/AEAD authentication failure |
| Different PSK or `psk_id` | Usually in `doFinal()` | Different context/key, AEAD fails |
| Mismatched Auth sender key | May be in decapsulation or `doFinal()` | Context mismatch, AEAD fails |
| Tampered ciphertext/tag | `doFinal()` | AEAD authentication failure |
| Different AAD | `doFinal()` | AEAD authentication failure |
| Out-of-order or dropped message in same context | `doFinal()` | Sequence number mismatch, AEAD fails |

JDK 26 specifies that `Cipher.init()` may throw `InvalidKeyException` if no HPKE implementation supports the key type, and `InvalidAlgorithmParameterException` if the parameter spec is rejected, e.g., unsupported ID, wrong encapsulation role, or Auth mode unsupported by the KEM.

RFC 9180 also notes that not every KEM can detect an invalid public key or invalid encapsulation before running AEAD. Some decapsulation errors surface as authentication failures in `Open()`. Therefore, applications should treat any HPKE processing failure as a message rejection rather than attempting to deduce precisely which byte an attacker altered.

## 8. Checking PSK and PSK ID

When using PSK mode, both sides must have the same PSK and `psk_id`. The PSK must come from a secure random source with at least 32 bytes of entropy per RFC 9180; `psk_id` is a public identifier that must match on both sides. The Java API enforces structural checks such as PSK length at least 32 bytes and non-empty PSK ID; the API cannot prove key entropy. RFC 9180 recommends capping PSK and `psk_id` lengths at 64 bytes for interoperability.

```java
HPKEParameterSpec senderParams = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM)
    .withInfo(info)
    .withPsk(psk, pskId);

HPKEParameterSpec recipientParams = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM)
    .withInfo(info)
    .withPsk(psk, pskId)
    .withEncapsulation(enc);
```

If the recipient uses a different PSK or `psk_id`, the KDF context differs and AEAD cannot verify the ciphertext. Never log PSKs or secret key contents. A PSK ID can be used to look up keys in a secret store, and it is authenticated within the HPKE context.

## 9. Checking ciphersuite and key roles

An HPKE ciphersuite consists of three IDs: KEM, KDF, and AEAD. Java 26 provides constants to avoid writing raw numeric IDs:

```java
HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256
HPKEParameterSpec.KDF_HKDF_SHA256
HPKEParameterSpec.AEAD_AES_128_GCM
```

If the sender uses a different suite from the recipient, the provider may reject the configuration right at `init()`. If both suites are accepted by the provider yet differ, the recipient derives different keys and fails AEAD verification. Store suite IDs in envelope metadata so the recipient knows which suite to pick, while enforcing a suite allowlist at the protocol layer.

Never try suites one after another on the same ciphertext until one decrypts. Such fallback creates downgrade paths and makes the protocol hard to reason about. When suites must change, negotiate or define explicit protocol versions and bind suite information into an authenticated context.

In Auth mode, the sender must configure its own authentication private key using `withAuthKey(senderPrivateKey)`; the recipient must use the matching sender public key. Passing the recipient's public key or another key by mistake prevents both sides from deriving the same context. RFC 9180 notes that some sender public key mismatches in DHKEM Auth may only be detected during AEAD decryption. The application must still verify that the public key belongs to the proper sender identity via PKI, pinning, or a trusted key store; HPKE does not map public keys to user identities automatically.

## 10. Using AAD to authenticate per-message metadata

`info` suits context shared across an entire HPKE context. For data that varies per message, use Additional Authenticated Data (AAD) via `Cipher.updateAAD()` before feeding ciphertext into `doFinal()`.

For example, metadata such as message type, record ID, or sequence number that needs protection without encryption:

```java
byte[] aad = "invoice:42:message:1"
        .getBytes(StandardCharsets.UTF_8);

sender.updateAAD(aad);
byte[] ciphertext = sender.doFinal(plaintext);

recipient.updateAAD(aad);
byte[] plaintextAgain = recipient.doFinal(ciphertext);
```

Both sides must provide the exact same AAD. Call `updateAAD()` before `update()` or `doFinal()` for that message. If AAD differs, the tag is invalid even when the ciphertext itself is untouched.

AAD is not encrypted, so never place secrets in it. It fits metadata that the receiving side needs to inspect prior to decryption while ensuring the metadata was not altered. `info` and AAD do not replace digital signatures or sender identity authentication in Base mode.

## 11. Sequence numbers, message order, and replay

Once `Cipher` is initialized, HPKE can process multiple messages via consecutive `doFinal()` calls. Each call creates or consumes a distinct nonce from the internal sequence counter. The recipient must call `doFinal()` on exactly one complete ciphertext per call; the count and order of calls must match the sender.

This means:

- Never concatenate ciphertexts of multiple messages into a single `doFinal()` call.
- Never reorder ciphertexts when reusing the same context.
- Never drop one message and keep decrypting subsequent messages with the same context as if nothing happened.
- Never create a fresh recipient context per message if the sender is using one continuous context with an incrementing sequence counter.
- If retrying after an authentication failure, create a new context/cipher and process again according to protocol sequencing; do not assume cipher state after an exception remains safe to continue.

HPKE does not automatically provide application-level anti-replay, anti-loss, or anti-reordering. If the system requires replay protection, use application-managed message IDs or sequence numbers, place them in AAD, and durably persist processed state after authentication succeeds. RFC 9180 also does not prevent downgrades automatically; the protocol must enforce suite and version policies.

## 12. Handling errors safely and avoiding oracles

Never publicly distinguish errors like "wrong private key", "tampered ciphertext", "wrong PSK", or "wrong info" to untrusted clients. All of those cases represent an unauthenticatable message. If an API returns different error messages or exhibits significantly different timing, an attacker can harvest information about key state or configuration.

At the protocol boundary, return a generic result such as `invalid encrypted message`. Internally, log technical error categories for operations, while never logging:

- Private keys, PSKs, or derived key material.
- Plaintext before the tag is verified.
- Full ciphertexts or encapsulations if they could expose sensitive protocol details.
- Detailed clues helping an attacker distinguish keys, tenants, or secret ciphersuites.

Exceptions commonly handled:

| Exception | Practical meaning | Handling |
|---|---|---|
| `NoSuchAlgorithmException` | Provider lacks `HPKE` cipher or requested algorithm | Check JDK/provider and deployment configuration |
| `InvalidKeyException` | Key incompatible with KEM or role | Check key type, public/private pair, and encrypt/decrypt direction |
| `InvalidAlgorithmParameterException` | HPKEParameterSpec rejected | Check IDs, `enc`, PSK/Auth mode, and provider capabilities |
| `BadPaddingException` | AEAD verification/decryption failed; possibly tag mismatch | Reject entire message; discard plaintext |
| `AEADBadTagException` | Specific subtype when AEAD tag is invalid | Handle as a generic auth failure; do not require every provider to throw this subtype |
| `IllegalBlockSizeException` | Data cannot be processed with expected size/format | Reject message; check framing and lengths |

Never catch `GeneralSecurityException` and return `null` or an empty string as if decryption succeeded. Clearly separate valid results from authentication failures. If a message fails verification, discard all related output bytes and never write to a database, send emails, or trigger side effects.

## 13. Testing tampering and mismatch detection

An integration test suite should create fresh contexts for each scenario so sequence counters from prior decryptions do not interfere. Cases to include:

| Test case | Action | Expected result |
|---|---|---|
| Round trip | Sender encrypts, recipient uses exact key/enc/suite/info | Plaintext matches exactly |
| Modify ciphertext byte | Flip one bit in body or tag | `doFinal()` rejects |
| Truncate ciphertext | Drop one or more bytes/tag | Rejects, returns no plaintext |
| Modify `enc` | Alter one byte in encapsulation | Decapsulation or AEAD fails |
| Wrong `info` | Recipient uses a different byte array | AEAD fails |
| Wrong PSK/PSK ID | Use mismatched PSK or ID | AEAD fails |
| Wrong recipient private key | Use a different key pair | Decapsulation or AEAD fails |
| Wrong suite | Change KEM/KDF/AEAD ID | Init rejected or AEAD fails |
| Wrong AAD | Both sides supply different metadata | AEAD fails |
| Reordered messages | Decrypt second message before first in same context | AEAD fails |
| Replay | Resend an already processed envelope | Application rejects via message ID/sequence store |

Tamper tests should not merely assert "some exception occurred" for every case; separate provider configuration failures in `init()` from message authentication failures in `doFinal()`. However, do not assert that every KEM/provider detects malformed `enc` at the exact same stage.

A minimal test for `info` mismatch and tampered ciphertext should create a fresh recipient `Cipher` each time:

```java
assertThrows(BadPaddingException.class, () ->
        decryptOnce(recipientKeys.getPrivate(), enc, wrongInfo, ciphertext));

assertThrows(BadPaddingException.class, () ->
        decryptOnce(recipientKeys.getPrivate(), enc, info, tampered));
```

`assertThrows` here is a JUnit assertion. If a provider returns a different documented error for a specific malformed encapsulation, assert the exception matching that provider's contract while still requiring zero plaintext acceptance.

## 14. Implementation checklist

- [ ] Use `Cipher.getInstance("HPKE")` and `HPKEParameterSpec` per Java SE 26.
- [ ] Select KEM, KDF, and AEAD IDs explicitly; verify provider supports that ciphersuite.
- [ ] Sender uses recipient public key; recipient uses the matching private key.
- [ ] Transmit `enc` from `senderCipher.getIV()` in the envelope and pass into `withEncapsulation()` on the recipient.
- [ ] Synchronize `info`, PSK, PSK ID, and authentication keys per mode.
- [ ] Bind protocol version, message type, and tenant/resource context into `info` or AAD per protocol design.
- [ ] Call `updateAAD()` before ciphertext data if using AAD.
- [ ] Accept plaintext only after `doFinal()` completes without exception.
- [ ] On invalid tag or mismatched parameters, reject the entire message; never use partial plaintext.
- [ ] Return uniform external error messages to avoid oracles.
- [ ] Use persistent message IDs/sequences if replay protection is needed; HPKE does not provide replay protection on its own.
- [ ] Keep `doFinal()` counts and order identical on both sides within the same HPKE context.
- [ ] Test tampering of ciphertext, tag, `enc`, `info`, PSK, AAD, suite, and out-of-order messages.

## 15. API status and usage conditions on JDK 26

`HPKEParameterSpec` has `Since: 26` in the Java SE API. It is a final JDK 26 API requiring no preview or incubator flags. Examples in this lesson use standard `Cipher`, `KeyPairGenerator`, `HPKEParameterSpec`, and standard JCA exceptions.

Ciphersuite execution remains provider-dependent. `HPKEParameterSpec` defines IDs per RFC 9180/IANA, yet the API permits providers to support all, some, or none of those IDs. In production deployments, verify the JDK vendor, provider, and ciphersuite on the actual runtime image; never assume compiling successfully means the provider supports the suite.

HPKE is an application-layer data encryption mechanism, not a substitute for TLS transport protection. Requirements like peer authentication, identity management, anti-replay, anti-downgrade, authorization, and key rotation must still be designed at the protocol/application layer.

## References

- [Java SE 26 API: HPKEParameterSpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html)
- [Java SE 26 API: Cipher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html)
- [Java SE 26 API: AEADBadTagException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/AEADBadTagException.html)
- [Java SE 26 Security Developer's Guide: Securely Exchanging Messages with HPKE](https://docs.oracle.com/en/java/javase/26/security/security-developer-guide.pdf)
- [Java SE 26 JDK Providers Documentation: SunJCE](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html)
- [RFC 9180: Hybrid Public Key Encryption, Sections 5, 8.2 and 9](https://www.rfc-editor.org/rfc/rfc9180.html)
