# HPKE in Java 26 Cipher and the Encrypted Data Exchange Problem

Java 26 adds a cipher algorithm named **HPKE** based on RFC 9180 (Hybrid Public Key Encryption). HPKE lets a sender encrypt data using a recipient's public key without pre-sharing a separate symmetric key for each session. It combines three components: a **KEM** to establish a shared secret, a **KDF** to derive keys, and an **AEAD** for authenticated encryption.

In Java, the API is used through **Cipher.getInstance("HPKE")** and **HPKEParameterSpec**. This is an official Java SE API available since JDK 26, not a preview or incubator feature. Key differences from conventional ciphers are that HPKE does not use an **algorithm/mode/padding** transformation string, requires passing an **HPKEParameterSpec** during initialization, and **Cipher.getIV()** on the sender side returns the KEM encapsulation message.

This lesson explains how two parties exchange data, how to choose KEM/KDF/AEAD and authentication modes, how to pass **info**, AAD, and encapsulation, and the limitations to handle when integrating HPKE into an application protocol.

## 1. What problem does HPKE solve?

Suppose an application needs to send sensitive data to a service. The service already has an asymmetric key pair and publishes its public key to clients. Clients need to encrypt data so that only the service holding the corresponding private key can decrypt it.

A typical hybrid encryption model combines a key exchange or key encapsulation step with a symmetric cipher. When wiring primitives manually, the application becomes responsible for the KDF, context, nonces, message format, and misuse-resistance rules. Getting any part of that composition wrong can break security even when every individual algorithm is strong.

HPKE standardizes how these three components are combined:

| Component | Role | Example in RFC 9180 |
|---|---|---|
| KEM (Key Encapsulation Mechanism) | Establishes a shared secret between sender and recipient; produces an encapsulation to send alongside ciphertext | DHKEM(X25519, HKDF-SHA256) |
| KDF (Key Derivation Function) | Derives keys and nonces from the shared secret and context | HKDF-SHA256 |
| AEAD (Authenticated Encryption with Associated Data) | Encrypts plaintext and authenticates ciphertext/AAD | AES-128-GCM |

The sender uses the recipient's public key to produce a shared secret for the context. The recipient uses the corresponding private key and the received encapsulation to reconstruct the same secret. From that secret, both sides derive identical AEAD state and exchange ciphertext.

The word "hybrid" in HPKE refers to combining KEM, KDF, and AEAD. It does not by itself mean a post-quantum hybrid algorithm. The DHKEM suites defined in RFC 9180 are Diffie-Hellman-based; do not assume RFC 9180 HPKE uses ML-KEM.

## 2. HPKE in Java 26 and API status

JDK 26 adds the **HPKE** algorithm for **javax.crypto.Cipher** and the **javax.crypto.spec.HPKEParameterSpec** class (JDK-8325448). These components are official Java SE APIs introduced in release 26.

| Component | Status in Java 26 | How to use |
|---|---|---|
| **Cipher** with algorithm **HPKE** | Official API | **Cipher.getInstance("HPKE")** |
| **HPKEParameterSpec** | Official API, **Since: 26** | Selects KEM, KDF, AEAD, mode, and context |
| RFC 9180 | Protocol specification | Defines suites, modes, and key schedule |
| **--enable-preview** | Not required | HPKE is not a preview feature |
| **--add-modules** | Not required for APIs in **java.base** | **javax.crypto** belongs to module **java.base** |

HPKE is not a transformation like **AES/GCM/NoPadding**. The correct call is:

~~~java
Cipher cipher = Cipher.getInstance("HPKE");
~~~

Do not append **/mode/padding** after the HPKE name. Also do not initialize the cipher with **init(opmode, key)** alone: HPKE requires **HPKEParameterSpec** when calling **init(opmode, key, params)**.

In Oracle JDK 26, SunJCE provides the HPKE cipher. With other JDKs or providers, check the actual provider with **Cipher.getInstance("HPKE")**; do not assume every provider supports the same suites or modes.

## 3. Choosing KEM, KDF, and AEAD

**HPKEParameterSpec.of(kemId, kdfId, aeadId)** creates a parameter spec with three RFC 9180 algorithm identifiers. Constants in the Java API avoid writing numeric IDs directly.

### 3.1. KEM

The KEM identifiers defined by **HPKEParameterSpec** include:

| Java constant | KEM |
|---|---|
| **KEM_DHKEM_P_256_HKDF_SHA256** | DHKEM with P-256 and HKDF-SHA256 |
| **KEM_DHKEM_P_384_HKDF_SHA384** | DHKEM with P-384 and HKDF-SHA384 |
| **KEM_DHKEM_P_521_HKDF_SHA512** | DHKEM with P-521 and HKDF-SHA512 |
| **KEM_DHKEM_X25519_HKDF_SHA256** | DHKEM with X25519 and HKDF-SHA256 |
| **KEM_DHKEM_X448_HKDF_SHA512** | DHKEM with X448 and HKDF-SHA512 |

The key type must be compatible with the KEM. For example, the X25519 KEM requires X25519 public/private keys; P-256/P-384/P-521 KEMs require EC keys on the exact named curve.

In hands-on examples, X25519 is typically compact and is directly demonstrated in the JDK 26 documentation:

~~~java
KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
KeyPair recipientKeyPair = generator.generateKeyPair();
~~~

In production, the recipient usually generates and manages the key pair in a separate process, storing the private key in a keystore, HSM, or appropriate key management system. The sender receives only an authenticated public key.

### 3.2. KDF

Java 26 defines the KDF identifiers:

- **KDF_HKDF_SHA256**
- **KDF_HKDF_SHA384**
- **KDF_HKDF_SHA512**

The KDF derives the values required by AEAD from the shared secret and HPKE context. Do not swap the KDF or add an ad-hoc hash step when the protocol defines a suite. Both sides must use the same identifier.

### 3.3. AEAD

The main AEAD identifiers:

- **AEAD_AES_128_GCM**
- **AEAD_AES_256_GCM**
- **AEAD_CHACHA20_POLY1305**

**EXPORT_ONLY** is also an identifier defined in RFC 9180 for cases that export secrets instead of encrypting regular ciphertext. When you need message encryption, choose an AEAD that provides encryption/authentication such as AES-GCM or ChaCha20-Poly1305.

Oracle JDK 26 release notes confirm that the KEM, KDF, and AEAD identifiers defined in RFC 9180 are supported by the JDK's HPKE implementation. However, the **HPKEParameterSpec** specification notes that any given provider may support all, some, or none of these identifiers. Therefore, applications using other providers should verify behavior on the exact deployment runtime.

## 4. Base mode: encrypting with the recipient's public key

**HPKEParameterSpec.of(...)** creates a spec in **mode_base** with an empty **info**. This is the simplest mode:

1. The recipient generates a key pair and publishes the public key over an authenticated channel.
2. The sender initializes the HPKE **Cipher** in **ENCRYPT_MODE** with the recipient's public key.
3. The sender retrieves the KEM encapsulation from **Cipher.getIV()**.
4. The sender encrypts the plaintext using **doFinal()**.
5. The sender sends the encapsulation and ciphertext to the recipient.
6. The recipient creates an HPKE spec with the same suite, **info**, and encapsulation.
7. The recipient initializes the cipher in **DECRYPT_MODE** with its private key and decrypts the ciphertext.

Base mode protects the content from anyone without the recipient's private key and authenticates the ciphertext using AEAD. However, base mode **does not authenticate the sender's identity**: anyone who knows the recipient's public key can produce a valid ciphertext addressed to the recipient.

Base mode also does not automatically verify that the public key received by the sender actually belongs to the intended recipient. The application must authenticate the public key via certificates, pinning, a trusted directory, or an appropriate key distribution mechanism.

## 5. Complete example: sending and receiving a message

The following example uses X25519, HKDF-SHA256, and AES-128-GCM. The key pair is generated inline for illustration; in real applications, the recipient private key should be long-lived and protected separately.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

public class HpkeExchange {
    private static final int KEM =
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256;
    private static final int KDF =
        HPKEParameterSpec.KDF_HKDF_SHA256;
    private static final int AEAD =
        HPKEParameterSpec.AEAD_AES_128_GCM;

    public static void main(String[] args) throws Exception {
        // The recipient creates a key pair. Production needs secure private key storage.
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = generator.generateKeyPair();

        byte[] info =
            "example.billing/v1".getBytes(StandardCharsets.UTF_8);
        byte[] aad =
            "content-type=text/plain;message-id=42"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext =
            "Thông điệp bí mật".getBytes(StandardCharsets.UTF_8);

        // Sender: uses the recipient's public key.
        Cipher sender = Cipher.getInstance("HPKE");
        HPKEParameterSpec senderParams =
            HPKEParameterSpec.of(KEM, KDF, AEAD)
                .withInfo(info);

        sender.init(
            Cipher.ENCRYPT_MODE,
            recipientKeys.getPublic(),
            senderParams
        );

        // This is the KEM encapsulation to send to the recipient.
        // Cipher.getIV() is used by the HPKE API to return the encapsulation.
        byte[] encapsulation = sender.getIV();

        // AAD is not encrypted, but is authenticated by AEAD.
        sender.updateAAD(aad);
        byte[] ciphertext = sender.doFinal(plaintext);

        // Recipient: uses the same suite, info, and encapsulation.
        Cipher recipient = Cipher.getInstance("HPKE");
        HPKEParameterSpec recipientParams =
            HPKEParameterSpec.of(KEM, KDF, AEAD)
                .withInfo(info)
                .withEncapsulation(encapsulation);

        recipient.init(
            Cipher.DECRYPT_MODE,
            recipientKeys.getPrivate(),
            recipientParams
        );

        recipient.updateAAD(aad);
        byte[] recovered = recipient.doFinal(ciphertext);

        if (!Arrays.equals(plaintext, recovered)) {
            throw new IllegalStateException("Plaintext mismatch");
        }

        System.out.println(
            new String(recovered, StandardCharsets.UTF_8)
        );
    }
}
~~~

Compile and run with JDK 26:

~~~sh
javac --release 26 HpkeExchange.java
java HpkeExchange
~~~

Neither **--enable-preview** nor **--add-modules** is required.

### 5.1. Understanding the role of encapsulation

After the sender calls **init(ENCRYPT_MODE, recipientPublicKey, params)**, the KEM generates an encapsulation. Java exposes this value via **sender.getIV()**.

The method name **getIV()** is reused from the **Cipher** API, but for HPKE the returned value is the **KEM encapsulation**, not an IV that the application must generate or manage manually as when using AES-GCM directly.

The encapsulation is neither a private key nor a shared secret. It is public data that must be sent to the recipient so the recipient can use its private key to reconstruct the shared secret. Without the encapsulation, the recipient cannot initialize the corresponding HPKE context; passing an encapsulation on the sender side makes initialization invalid.

### 5.2. Data to transmit in the envelope

An application protocol typically needs to package at minimum:

| Field | Purpose |
|---|---|
| Version | Envelope/application protocol version |
| Suite identifiers | Selected KEM, KDF, and AEAD |
| Recipient key ID | Identifies which recipient private key to use |
| Encapsulation (**enc**) | KEM message obtained from sender **getIV()** |
| AAD or deterministic header | Data outside the ciphertext to authenticate |
| Ciphertext | Output of **doFinal()** |

You can use CBOR, JSON with canonicalization rules, protobuf, or a custom binary format. What matters is that both sides agree on the encoding of fields used as AAD. If AAD is reconstructed from a header, it must be canonicalized identically before calling **updateAAD()**.

Never send private keys, shared secrets, or PSKs in the envelope. Algorithm identifiers received from the network must also be checked against an allowlist before creating **HPKEParameterSpec**; do not let an adversary arbitrarily force the application to use a weak or out-of-policy suite.

## 6. Distinguishing info and AAD

**info** and AAD are both additional data, but they serve different roles.

| Property | **info** | AAD |
|---|---|---|
| Java API | **HPKEParameterSpec.withInfo(byte[])** | **Cipher.updateAAD(byte[])** |
| When supplied | When building **HPKEParameterSpec**, before **init()** | After **init()**, before each message's data |
| Role | Context input to the HPKE key schedule for key domain separation | Data outside the ciphertext authenticated by AEAD |
| Encrypted? | No | No |
| Must match on both sides? | Yes | Yes, for each message |
| Scope | HPKE session context | Each encryption/decryption operation |

**info** can contain an application identifier, protocol version, data type, or usage purpose to separate contexts. Both sides must agree on this exact byte sequence.

AAD is suited for binding per-message metadata, such as tenant ID, message ID, content type, or business headers. If metadata is altered in transit, AEAD verification fails when the recipient decrypts.

AAD does not hide metadata. If a header contains sensitive data, place that data inside the encrypted plaintext instead of putting it only in AAD.

Do not use **info** as a digital signature or proof of identity. Do not use AAD as a substitute for authenticating the recipient's public key or authenticating the sender.

## 7. Sending multiple messages within the same HPKE context

HPKE supports multiple consecutive messages after a single initialization. Each **doFinal()** call completes one HPKE encryption/decryption operation using a distinct nonce derived from an internal sequence counter per RFC 9180.

Example:

~~~java
// Sender has initialized once.
sender.updateAAD(aad1);
byte[] ciphertext1 = sender.doFinal(message1);

sender.updateAAD(aad2);
byte[] ciphertext2 = sender.doFinal(message2);

// Recipient has initialized with the same context and encapsulation.
recipient.updateAAD(aad1);
byte[] plaintext1 = recipient.doFinal(ciphertext1);

recipient.updateAAD(aad2);
byte[] plaintext2 = recipient.doFinal(ciphertext2);
~~~

Mandatory rules:

- The number and order of **doFinal()** calls on both sides must match.
- Each decryption receives exactly one complete ciphertext corresponding to one encryption.
- Per-message AAD must match between sender and recipient.
- Do not set an IV manually for each message; HPKE manages nonces via the sequence counter.
- Do not reorder ciphertexts or process the same context concurrently in a way that breaks order.
- When starting an independent context/session, initialize a new cipher context and transmit a new encapsulation.

An HPKE Cipher is a stateful object. Do not share the same sender/recipient instance across multiple threads calling it concurrently. If the application needs parallel transmission or multiple independent data streams, design a separate context per stream and manage framing/sequencing explicitly.

## 8. HPKE authentication modes

RFC 9180 defines four modes. **HPKEParameterSpec.of(...)** starts in **mode_base**; additional methods select modes with a PSK or authentication key.

| Mode | Java configuration | Characteristics |
|---|---|---|
| Base | **of(kem, kdf, aead)** | Encrypts to recipient; does not authenticate sender |
| PSK | **withPsk(psk, pskId)** on both sides | Mixes in a securely distributed shared PSK |
| Auth | **withAuthKey(key)** on both sides | Sender proves possession of a static private key |
| Auth + PSK | Use both **withAuthKey()** and **withPsk()** on both sides | Combines sender key authentication and PSK |

### 8.1. PSK mode

PSK mode requires both sides to have the same pre-shared key and the same **psk_id**:

~~~java
HPKEParameterSpec params =
    HPKEParameterSpec.of(KEM, KDF, AEAD)
        .withPsk(psk, pskId)
        .withInfo(info);
~~~

Sender and recipient must call **withPsk()** with the same PSK and the same identifier. The PSK must be generated, stored, distributed, and rotated via a separate secret management mechanism. Do not use a user password directly as a **SecretKey**, do not hard-code PSKs in source code, and do not transmit the PSK inside the encrypted envelope itself.

### 8.2. Auth mode

Auth mode uses the sender's long-term asymmetric key:

- Sender calls **withAuthKey()** with **the sender's own private key**.
- Recipient calls **withAuthKey()** with **the sender's corresponding public key**.

~~~java
// Sender
HPKEParameterSpec senderParams =
    HPKEParameterSpec.of(KEM, KDF, AEAD)
        .withAuthKey(senderPrivateKey);

// Recipient
HPKEParameterSpec recipientParams =
    HPKEParameterSpec.of(KEM, KDF, AEAD)
        .withAuthKey(senderPublicKey)
        .withEncapsulation(encapsulation);
~~~

The recipient must know and trust that this public key belongs to the right sender. Merely receiving a public key in the same message does not establish identity authentication.

Not every KEM/provider supports every mode. If a mode or key is incompatible with the KEM, **Cipher.init()** may throw **InvalidAlgorithmParameterException** or **InvalidKeyException**.

### 8.3. Auth + PSK

When a protocol requires both factors, both sides configure both:

~~~java
HPKEParameterSpec params =
    HPKEParameterSpec.of(KEM, KDF, AEAD)
        .withPsk(psk, pskId)
        .withAuthKey(authenticationKey)
        .withInfo(info);
~~~

Key roles still follow auth mode rules: the sender uses its private key; the recipient uses the sender's public key. The PSK and PSK identifier must be identical on both sides.

Do not pick a mode merely because its name sounds stronger. Clearly determine who needs to be authenticated, which keys are already trusted, how PSKs are distributed, and which modes the target provider supports.

## 9. HPKE does not replace identity verification and TLS

HPKE protects data at the message layer. It does not automatically define the full network connection flow, certificate validation, protocol version negotiation, user management, or application-level replay protection.

| Need | Provided by HPKE directly? | What application/protocol must do |
|---|---|---|
| Confidentiality against anyone without recipient private key | Yes | Protect private key and authenticate published public key |
| Detecting modified ciphertext/AAD | Yes, via AEAD | Handle authentication failures safely |
| Sender authentication in base mode | No | Use auth mode or a separate signature/authentication mechanism |
| Authenticating recipient public key | No | Certificates, pinning, directory, or trust model |
| Cross-session replay protection | Not automatic | Business nonce, message ID, timestamp, and replay-protection state |
| Routing, framing, retries, and transmission order | No | Transport protocol |
| Certificate management and TLS handshake | No | Use JSSE/TLS when transport channel protection is needed |

Do not treat HPKE as a replacement for TLS. TLS protects the connection and provides peer authentication, cipher suite negotiation, record-level replay protection, and session management. HPKE fits scenarios where payloads must be encrypted to a public key—for instance, data stored or forwarded through intermediaries without allowing intermediaries to read the content.

HPKE can be used inside a protocol running over TLS, as the two layers serve different purposes. Do not drop TLS just because payloads are HPKE-encrypted if the application still needs metadata protection, endpoint authentication, and channel integrity.

## 10. Replay, message ordering, and context management

The internal sequence counter ensures that consecutive **doFinal()** calls within the same context use distinct nonces. That does not automatically create an application-wide replay-protection store.

If an entire envelope is replayed and the application creates a new HPKE context from the same recipient private key and encapsulation, HPKE does not know that message was already processed in another session. Therefore, the protocol needs message IDs, versions, timestamps, business counters, or dedicated replay-protection state.

With multiple messages in the same context, the recipient must decrypt in the exact order. If a ciphertext is lost, duplicated, or arrives out of order, the two sides' sequence counters diverge and subsequent messages may fail to decrypt. The application must clearly define retry behavior, resynchronization, and when to establish a new context.

Do not share one HPKE context across multiple independent streams without clear stream multiplexing and sequence synchronization. Do not store ciphertexts while discarding the encapsulation or suite metadata needed to reconstruct the context on the receiving side.

## 11. Key management and recipient key lifecycle

The recipient private key is the most sensitive asset in base mode. If the private key is compromised, an attacker can decrypt previously captured envelopes carrying matching encapsulations. HPKE with a static recipient key does not automatically provide forward secrecy for long-term stored data.

Operational principles:

- Generate keys using **KeyPairGenerator**/a trusted provider or an organization-approved key management system.
- Keep private keys in an appropriate keystore, HSM, or KMS; never write private keys to logs or envelopes.
- Distribute public keys over an authenticated channel with explicit key IDs/versions.
- When rotating recipient keys, issue a new key ID and maintain a policy for handling older envelopes.
- Restrict private key access permissions and audit key usage.
- Have a revocation or replacement procedure if compromise is suspected.
- Do not reuse private keys across test, staging, and production environments if policy requires isolation.

If forward secrecy is needed for interactive sessions, evaluate a key exchange/session protocol designed for that goal. Do not assume HPKE base mode with a static recipient key inherently has forward secrecy simply because the sender uses an ephemeral KEM key.

## 12. Checking the provider and initialization errors

JCA selects a provider by priority order when calling **Cipher.getInstance("HPKE")**. You can inspect the selected provider:

~~~java
Cipher cipher = Cipher.getInstance("HPKE");
System.out.println(cipher.getProvider().getName());
~~~

General applications should let JCA choose the provider instead of hard-coding **SunJCE**. If an HSM or certified provider is required, confirm that the provider actually supports HPKE and the specific KEM, KDF, AEAD, and mode in use.

Common exceptions you may encounter:

| Exception | Common cause |
|---|---|
| **NoSuchAlgorithmException** | The selected provider does not supply the **HPKE** **Cipher** algorithm |
| **InvalidKeyException** | Key type does not match the KEM or no implementation supports that key |
| **InvalidAlgorithmParameterException** | Unsupported suite identifier, missing encapsulation on recipient, or invalid parameter/mode |
| **AEADBadTagException** | Ciphertext or AAD tampered with, wrong key/context, wrong order, or invalid data |
| **BadPaddingException** | Authentication/decryption error represented via the parent exception class in the API signature |

Do not send internal cryptographic exception details to remote clients. At the protocol boundary, return a generic error and log safely on the server side; do not log plaintext, private keys, PSKs, or secret material.

## 13. How does HPKE differ from the KEM API and traditional ciphers?

Java has included **javax.crypto.KEM** since JDK 21. The KEM API supports encapsulate/decapsulate so two parties obtain a shared secret. HPKE goes further: it standardizes KEM, KDF, and AEAD into a complete message encryption scheme.

| API/approach | Provides | What the application still must handle |
|---|---|---|
| **javax.crypto.KEM** | Encapsulation, decapsulation, and shared secret | KDF, key schedule, AEAD, nonces, framing, and protocol rules |
| **Cipher.getInstance("AES/GCM/NoPadding")** | Authenticated symmetric encryption | Key establishment and distribution, nonce uniqueness, key rotation |
| **Cipher.getInstance("HPKE")** | KEM + KDF + AEAD per RFC 9180 | Public key authentication, envelope/framing, replay policy, key lifecycle |
| TLS/JSSE | Negotiated and authenticated transport channel per configuration | Certificate/trust management, endpoint identity, and application protocol |

If the goal is solely establishing a shared secret for a custom protocol, the KEM API may fit, provided it has dedicated protocol design and security review. If the goal is encrypting messages to a public key per RFC 9180, using HPKE avoids manually composing primitives.

Do not reimplement HPKE by calling KEM, HKDF, and AES-GCM manually without strong justification and expert cryptographic review. Context details, labels, sequence numbers, nonces, and modes in the RFC are easy to get wrong.

## 14. Interoperability and integrity testing

A round-trip test within the same JVM only confirms that sender and recipient under the same provider can decrypt each other's output. It is not enough to prove that two different implementations comply with RFC 9180.

You should test:

1. Use the official RFC 9180 test vectors for the deployed suites and modes.
2. Compare against an independent implementation if the system requires interoperability.
3. Verify both sides agree on KEM/KDF/AEAD identifiers and mode.
4. Verify **info**, PSK/PSK ID, or authentication keys match.
5. Flip one byte in the encapsulation, ciphertext, or AAD and confirm decryption fails.
6. Test wrong recipient keys, wrong suites, missing encapsulation, and incompatible key types.
7. Test multiple **doFinal()** calls in order and test dropped/reordered/duplicated messages.
8. Test key rotation and key ID selection when multiple recipient keys exist.
9. Verify the actual provider in the production runtime, not just on a developer's machine.

For authentication errors, verify that the application never returns partial plaintext before the tag is verified. With AEAD **doFinal()**, use plaintext only after the operation completes successfully.

## 15. Version status and compatibility

HPKE in JDK 26 is a stable Java SE API. **HPKEParameterSpec** has **Since: 26**; the JDK 26 release notes document the **Cipher** algorithm HPKE under JDK-8325448.

| Version | Guidance |
|---|---|
| JDK 25 and earlier | No Java SE **HPKEParameterSpec** API; external provider/library required for HPKE |
| JDK 26 | Use **Cipher.getInstance("HPKE")** and **HPKEParameterSpec**; official API, not preview |
| JDK 27 and later | Check Javadoc and providers of target JDK; no preview flag needed for a Java SE API released in JDK 26 |

Do not confuse **HPKEParameterSpec** with the **KEM** API from JDK 21 or JDK 26's preview **PEMDecoder**. HPKE is a cipher algorithm with its own parameter spec; PEM is a key/certificate encoding format; the KEM API is an encapsulation/decapsulation primitive.

When upgrading the JDK or changing providers, re-run interoperability tests and verify supported suites and modes. Do not rely solely on source code compiling cleanly.

## 16. Common design mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Calling **Cipher.getInstance("HPKE/GCM/NoPadding")** | Invalid transformation name for HPKE | Use only **"HPKE"** |
| Omitting **HPKEParameterSpec** on init | HPKE cannot select suite/context | Use **init(opmode, key, spec)** |
| Sender using recipient private key | Wrong key role | Sender uses recipient public key; recipient uses private key |
| Not transmitting encapsulation | Recipient cannot reconstruct shared secret | Send **sender.getIV()** value and pass via **withEncapsulation()** |
| Treating **getIV()** as a manually managed nonce | Confuses KEM message with regular AEAD IV | Treat it as the public KEM encapsulation |
| Two sides choosing different suites | Different key schedules produced | Agree on KEM/KDF/AEAD identifiers |
| Two sides using different **info** | Different key schedule contexts | Define and reconstruct **info** identically |
| Different AAD | AEAD authentication fails | Canonicalize header and supply identical AAD |
| Assuming base mode authenticates sender | Anyone with recipient public key can send | Use auth/PSK mode or separate signature/auth |
| Trusting a public key taken straight from the message | Recipient key could be substituted | Authenticate public key via trust mechanism |
| Out-of-sync multiple **doFinal()** calls | Sequence counters on both sides diverge | Keep message counts and order identical |
| Reusing a context across concurrent threads | HPKE/sequence state race conditions | Use separate contexts or serialize access |
| Thinking HPKE stops cross-session replay | Old envelopes can be replayed in new contexts | Add message ID/counter and replay-protection state |
| Using HPKE as a TLS replacement | Lacks endpoint auth, negotiation, and transport protection | Use TLS/JSSE for transport; HPKE protects payloads when needed |
| Accepting arbitrary suite IDs from network | Could allow out-of-policy suites | Check against an allowlist before init |

## 17. HPKE implementation checklist

- [ ] Confirm HPKE fits the requirement of encrypting payloads to a recipient public key.
- [ ] Choose an RFC 9180 suite matching security and interoperability requirements.
- [ ] Verify the target provider provides **Cipher** algorithm **HPKE** and supports the chosen suite/mode.
- [ ] Authenticate the recipient public key before the sender uses it.
- [ ] Manage the recipient private key using an appropriate keystore/HSM/KMS.
- [ ] Sender uses recipient public key; recipient uses the corresponding private key.
- [ ] Transmit the encapsulation obtained from **Cipher.getIV()** in the envelope.
- [ ] Both sides use the same KEM/KDF/AEAD and identical **info**.
- [ ] Define AAD from metadata with stable, reproducible encoding.
- [ ] Select base, PSK, auth, or auth_psk according to actual authentication requirements.
- [ ] Never transmit PSKs or private keys inside the envelope.
- [ ] Synchronize order and count of **doFinal()** calls within each context.
- [ ] Use separate contexts for independent sessions/streams and never share a Cipher concurrently.
- [ ] Enforce message IDs/counters and replay protection at the application layer.
- [ ] Test tampering, wrong keys, wrong suites, wrong AAD, and lost/reordered/duplicated messages.
- [ ] Test interoperability with an independent implementation when cross-system exchange is needed.
- [ ] Do not treat HPKE as TLS or an automatic identity verification mechanism.
- [ ] Compile and run on JDK 26 or later without enabling preview flags.

## References

- [RFC 9180 — Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180): specification defining KEM, KDF, AEAD, modes, key schedule, and sequence numbers.
- [Java SE 26 — HPKEParameterSpec API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html): suite identifiers, **of**, **withInfo**, **withPsk**, **withAuthKey**, **withEncapsulation**, and sender/recipient examples.
- [Java SE 26 — Cipher API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html): **getInstance**, **init**, **getIV**, **updateAAD**, and **doFinal**.
- [JDK 26 Release Notes — Hybrid Public Key Encryption (JDK-8325448)](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirms the HPKE **Cipher** algorithm and support for RFC 9180 identifiers in JDK 26.
- [Java SE 26 — JCA Reference Guide: Securely Exchanging Messages with HPKE](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html): X25519 exchange example and mode guidance.
- [Java SE 26 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html): SunJCE provider and list of provided cipher algorithms.
- [Java SE 26 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html): standard name **HPKE** under Cipher algorithms.
