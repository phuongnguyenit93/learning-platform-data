# Combining KEM with Authenticated Protocols and Evaluated Symmetric Encryption

A Key Encapsulation Mechanism (KEM) establishes a shared secret between sender and recipient, but KEM itself does not authenticate the sender's identity. When combining KEM with symmetric encryption, the application must also determine who is permitted to create messages, whether the recipient's public key is trustworthy, whether data has been modified or replayed, and whether both parties are using the same protocol version.

A secure design properly combines distinct responsibilities: authenticating public keys and identities, using KEM to establish the secret, using a KDF to derive context-bound keys, and using AEAD to protect data, alongside session management and replay protection. In practice, prefer evaluated standard protocols such as TLS 1.3 or HPKE with an appropriate authentication mode instead of composing primitives into a custom protocol.

This article focuses on Java 21, the `javax.crypto.KEM` API, digital signatures, AEAD, and protocol selection. The examples illustrate message-binding principles; they do not replace a complete, audited protocol.

## 1. Why Must KEM Be Combined with Authentication?

KEM allows a sender to use the recipient's public key to generate a shared secret and an encapsulation message. The recipient uses the corresponding private key to recover the secret. A network observer cannot compute the secret solely from the public key and encapsulation message if the algorithm and keys are secure.

However, the recipient's public key is typically public information. Anyone holding that public key can create a new encapsulation and encrypt a message to the recipient. Thus, the recipient decrypting successfully does not by itself prove who sent the message.

For example, if an application only performs KEM followed by AES-GCM:

1. Alice fetches Bob's public key.
2. Alice encapsulates to create a shared secret.
3. Alice uses the secret as an AES-GCM key and encrypts the data.
4. Bob decapsulates with his private key and decrypts successfully.

This workflow protects the confidentiality and integrity of the ciphertext against anyone lacking the secret. However, Mallory can also grab Bob's public key, encapsulate herself, create her own secret, and send a valid ciphertext to Bob. Bob can decapsulate and decrypt the message created by Mallory. AEAD confirms the message was created by someone who knows that session's key; because anyone with Bob's public key can initiate a new KEM session, this does not identify the sender.

Therefore, distinguish the following properties:

- **Confidentiality:** only the party with the matching key can read the data.
- **Integrity:** detects whether data has been altered.
- **Sender authentication:** verifies the message was created by a party holding a trusted authentication key.
- **Recipient public-key authentication:** ensures the sender is using the intended recipient's genuine public key.
- **Replay protection:** prevents an old valid message from being re-sent to trigger side effects again.

A design containing only KEM and AEAD does not automatically provide all of these properties.

## 2. Role of Each Component in a Hybrid Cryptography Protocol

A KEM protocol combining authentication and symmetric encryption typically requires the following components:

| Component | Responsibility |
|---|---|
| Public key authentication | Ensures the recipient's public key belongs to the intended identity or service |
| KEM | Establishes a shared secret without transmitting the secret directly |
| KDF | Derives keys per session, role, and intended usage |
| AEAD | Encrypts the payload and authenticates ciphertext alongside associated data |
| Digital signature or authenticated KEM mode | Authenticates the sender under a trusted key model |
| Transcript/context binding | Binds algorithms, roles, key identifiers, and session data into one context |
| Replay protection | Detects duplicate or expired messages |
| Key lifecycle | Manages generation, distribution, storage, rotation, and revocation |

High-level flow:

~~~text
Sender                                              Recipient
------                                              ---------
Verify recipient's public key
       |
       v
Encapsulate with KEM
       |
       +---- shared secret
       |
       +---- encapsulation message -------------------->
       |                                               |
Derive keys with KDF                                   |
       |                                               v
Encrypt payload with AEAD                         Decapsulate
       |                                               |
Create signature / auth mode                           +--> shared secret
       |                                               |
Send envelope ---------------------------------------->|
                                                       v
                                              Derive same keys
                                                       |
                                              Verify sender / AEAD
                                                       |
                                              Check replay & context
                                                       |
                                                       v
                                                Accept payload
~~~

The exact order depends on the protocol. For example, a signature may cover the entire envelope so the recipient verifies it before processing the payload; HPKE Auth mode integrates sender authentication into the KEM mechanism. Do not pick an arbitrary ordering when implementing a standard.

## 3. Authenticating the Recipient's Public Key Before Encapsulating

The sender must know that the public key it uses genuinely belongs to the intended recipient. If an attacker replaces Bob's public key with Mallory's key, Alice can encapsulate and encrypt data for Mallory while still seeing a technically successful outcome.

Common ways to distribute and authenticate public keys:

- **PKI and digital certificates:** validate the certificate chain, validity period, key usage, service name, and revocation status per policy.
- **Key pinning:** compare the public key or fingerprint against a value trusted via an independent channel.
- **Authenticated directory:** retrieve the public key from an authenticated directory service and verify integrity.
- **Managed trusted configuration:** use public keys deployed via a controlled key governance process.

Simply downloading a public key over the same unauthenticated connection and using it to protect data does not establish authentication. An attacker can replace the key within that very connection.

In Java, reading a public key from a certificate or keystore is only the key-loading step. The application must still verify the certificate chain, hostname, or fingerprint per policy before passing the key to `KEM.newEncapsulator(publicKey)`.

## 4. Sender Authentication via Digital Signatures

One way to combine KEM with authentication is for the sender to sign the message transcript. The recipient verifies the signature using the sender's trusted public key.

The signature must bind enough data to prevent altering or transplanting the message into another context. Depending on the protocol, the transcript usually includes:

- Protocol identifier and version.
- Selected KEM, KDF, and AEAD algorithms.
- Sender key identifier and recipient key identifier.
- Encapsulation message.
- Nonce or sequence number.
- Associated data and critical metadata.
- Ciphertext or a well-defined hash of the ciphertext.

Do not sign an ad-hoc concatenated string that could introduce ambiguous field boundaries. Use deterministic serialization, length prefixes, or a protocol-specified standard encoding. Both parties must construct the exact same byte-for-byte transcript.

The signature must be verified with a sender public key obtained from a trusted source. A public key of unknown origin cannot verify identity even if the signature check returns true.

### Signatures and AEAD Serve Different Roles

| Mechanism | What Does It Confirm? |
|---|---|
| AEAD tag | Ciphertext and associated data match the session's secret key |
| Digital signature | The signed message was created by the holder of the private signing key matching a trusted public key |
| Digital certificate/PKI | Binds a public key to an identity according to trust policy |
| KEM | Two parties can establish the same shared secret given the key pair and encapsulation |

AEAD does not replace signatures when sender identity is required. Nor do signatures replace AEAD: signatures do not encrypt payloads by themselves and do not provide the same symmetric data authentication within a session.

## 5. Transcript Binding and Preventing Context Confusion

A common design mistake is signing or authenticating the ciphertext while omitting information indicating which protocol, recipient, or session the ciphertext belongs to. This can open opportunities to replay or redirect the message into a different context.

Transcript/context binding ensures all relevant components are tied together:

- Protocol name and version.
- Sender/recipient roles.
- Sender and recipient key identifiers.
- KEM/KDF/AEAD identifiers.
- Encapsulation message.
- Session identifier or sequence number.
- Nonce and associated data.
- Negotiated parameters affecting decryption.

With AEAD, metadata that does not require encryption but must be protected from tampering can be placed in associated data (AAD). Examples include envelope version, key identifier, message type, or tenant identifier.

If using digital signatures, the signed transcript must also cover those critical fields. Putting metadata only in AAD protects it with the session's AEAD key; a signature or authenticated mode is what binds it to the sender's identity under the chosen authentication model.

Do not design a custom transcript format if a standard protocol already defines the key schedule and context binding.

## 6. Using AEAD to Encrypt Data After Key Establishment

After KEM produces a shared secret, the protocol uses a KDF or standardized derivation mechanism to generate AEAD keys. Common AEAD algorithms include:

- AES-GCM.
- ChaCha20-Poly1305.

AEAD provides simultaneous confidentiality and integrity for the payload. It also authenticates AAD without encrypting that metadata.

When using AES-GCM:

- The nonce must be unique for every encryption under the same key.
- Never reuse a nonce under the same key.
- The authentication tag must verify successfully before using the plaintext.
- If the tag is invalid, treat the entire message as failed; never consume partial plaintext.
- The AAD during decryption must be byte-for-byte identical to the AAD during encryption.

In multi-message protocols, avoid using a single key with randomly generated nonces without collision-probability analysis. Follow the nonce strategy and key schedule of the chosen standard, including sequence numbers and key usage limits.

## 7. HPKE: A Standard Combining KEM, KDF, and AEAD

HPKE (Hybrid Public Key Encryption, RFC 9180) defines a standard structure combining KEM, KDF, and AEAD. HPKE prevents each application from inventing its own way of composing primitives.

HPKE defines four modes:

| Mode | Components | Authentication Model |
|---|---|---|
| Base | KEM + KDF + AEAD | No sender identity authentication |
| PSK | Base + pre-shared key | Authentication based on knowing the PSK; does not distinguish senders if PSK is shared |
| Auth | KEM with sender's static key + KDF + AEAD | Authenticates sender provided the recipient already trusts the sender's public key |
| AuthPSK | Auth + pre-shared key | Combines sender key authentication and PSK |

### Choosing the Right Mode

- Use **Base** when you only need to encrypt to a recipient's public key and do not need sender authentication at the HPKE layer.
- Use **PSK** when both sides already share a secure secret and need to incorporate it into key establishment.
- Use **Auth** when the recipient needs to authenticate the sender via a known sender public key.
- Use **AuthPSK** when the design needs both sender key authentication and a PSK.

In Auth mode, the sender uses its own static private key along with the recipient's public key to create the encapsulation. The recipient needs the sender's trusted public key to decapsulate in the same mode. This authenticates the sender to the recipient; it does not automatically prove to the sender that the recipient has the right identity. The sender must still verify the recipient's public key before use.

PSK mode only proves a participant knows the PSK. If the same PSK is shared among multiple clients, PSK authentication does not identify which specific client created the message.

### HPKE Does Not Solve Every Application Policy

HPKE provides encryption and authentication mechanisms per the selected mode, yet the application must still manage:

- Distribution and verification of public keys.
- Sender identity and authorization.
- Key identifiers, rotation, and revocation.
- Replay protection, sequence numbers, or message expiry.
- Error handling, retries, and business side effects.
- Serialization and framing of messages in the application protocol.

HPKE is not a login protocol, does not replace PKI, and does not automatically supply a replay-protection policy for every application.

## 8. TLS 1.3 for Authenticated Client-Server Connections

If the goal is to protect an interactive network connection between client and server, TLS 1.3 is usually a better choice than assembling KEM, signatures, and AEAD manually.

TLS 1.3 provides a handshake to negotiate key material and protects records with AEAD; when using certificate-based authentication, the handshake authenticates the server via certificate and signature. If client authentication is needed, mutual TLS (mTLS) can be configured with client certificates. TLS 1.3 also offers PSK-based modes per RFC 8446.

Java 21 supports TLS via JSSE, `SSLContext`, `SSLSocket`, and `SSLEngine`. Example initializing a client context:

```java
import javax.net.ssl.SSLContext;

SSLContext context = SSLContext.getInstance("TLS");
context.init(keyManagers, trustManagers, null);
```

In real applications, `keyManagers` and `trustManagers` must be configured from managed key material and trust anchors. Never use a trust manager that accepts all certificates in production.

TLS 1.3 in JSSE manages the handshake, authentication, and record encryption. It does not require applications to call `javax.crypto.KEM` manually to create session keys. Core TLS 1.3 key exchange per RFC 8446 uses (EC)DHE or PSK modes; do not confuse Java 21's KEM API with TLS 1.3 using KEM by default. Support for extended algorithms or hybrid key exchange depends on protocol version, providers, and deployment configuration.

Use TLS 1.3 when protecting a client-server connection stream. Use HPKE when encrypting messages to a recipient's public key without necessarily maintaining an interactive connection.

## 9. Java 21 Example: Binding a Sender Signature to a KEM + AES-GCM Envelope

The following example illustrates the principle of binding a signature to an encrypted envelope. The sender:

1. Uses the recipient's authenticated public key to encapsulate with DHKEM.
2. Uses the generated AES key to encrypt the payload with AES-GCM.
3. Builds a deterministic transcript from protocol version, key identifiers, KEM message, nonce, and ciphertext.
4. Signs the transcript using Ed25519.

The recipient:

1. Checks the sender key identifier and recipient key identifier.
2. Verifies the signature using the sender's trusted public signing key.
3. Decapsulates using the recipient's private key.
4. Authenticates AAD and decrypts AES-GCM.

This code is an educational example of binding between primitives, not a standardized protocol format. Production applications should use HPKE Auth or an evaluated protocol instead of deploying a custom envelope.

```java
import javax.crypto.Cipher;
import javax.crypto.KEM;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.util.Objects;

record Envelope(
        String senderKeyId,
        String recipientKeyId,
        byte[] encapsulation,
        byte[] nonce,
        byte[] ciphertext,
        byte[] signature
) {
    Envelope {
        Objects.requireNonNull(senderKeyId);
        Objects.requireNonNull(recipientKeyId);
        encapsulation = encapsulation.clone();
        nonce = nonce.clone();
        ciphertext = ciphertext.clone();
        signature = signature.clone();
    }

    @Override
    public byte[] encapsulation() {
        return encapsulation.clone();
    }

    @Override
    public byte[] nonce() {
        return nonce.clone();
    }

    @Override
    public byte[] ciphertext() {
        return ciphertext.clone();
    }

    @Override
    public byte[] signature() {
        return signature.clone();
    }
}

public class AuthenticatedKemEnvelope {
    private static final String PROTOCOL = "example-envelope-v1";
    private static final String KEM_ALGORITHM = "DHKEM";
    private static final String AEAD_ALGORITHM = "AES-128-GCM";
    private static final String SIGNATURE_ALGORITHM = "Ed25519";

    static Envelope seal(
            PublicKey trustedRecipientKemPublicKey,
            String recipientKeyId,
            PrivateKey senderSigningPrivateKey,
            String senderKeyId,
            byte[] plaintext
    ) throws Exception {
        KEM kem = KEM.getInstance(KEM_ALGORITHM);

        KEM.Encapsulated result = kem
                .newEncapsulator(trustedRecipientKemPublicKey)
                .encapsulate(0, 16, "AES");

        SecretKey aeadKey = result.key();
        byte[] encapsulation = result.encapsulation();

        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);

        byte[] header = encodeHeader(
                senderKeyId,
                recipientKeyId,
                encapsulation
        );

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                aeadKey,
                new GCMParameterSpec(128, nonce)
        );
        cipher.updateAAD(header);
        byte[] ciphertext = cipher.doFinal(plaintext);

        byte[] signedData = encodeSignedData(header, nonce, ciphertext);

        Signature signer = Signature.getInstance(SIGNATURE_ALGORITHM);
        signer.initSign(senderSigningPrivateKey);
        signer.update(signedData);
        byte[] signature = signer.sign();

        return new Envelope(
                senderKeyId,
                recipientKeyId,
                encapsulation,
                nonce,
                ciphertext,
                signature
        );
    }

    static byte[] open(
            Envelope envelope,
            String expectedSenderKeyId,
            String expectedRecipientKeyId,
            PublicKey trustedSenderSigningPublicKey,
            PrivateKey recipientKemPrivateKey
    ) throws Exception {
        if (!expectedSenderKeyId.equals(envelope.senderKeyId())
                || !expectedRecipientKeyId.equals(envelope.recipientKeyId())) {
            throw new SecurityException("Unexpected key identity");
        }

        byte[] header = encodeHeader(
                envelope.senderKeyId(),
                envelope.recipientKeyId(),
                envelope.encapsulation()
        );

        byte[] signedData = encodeSignedData(
                header,
                envelope.nonce(),
                envelope.ciphertext()
        );

        Signature verifier = Signature.getInstance(SIGNATURE_ALGORITHM);
        verifier.initVerify(trustedSenderSigningPublicKey);
        verifier.update(signedData);

        if (!verifier.verify(envelope.signature())) {
            throw new SecurityException("Invalid sender signature");
        }

        SecretKey aeadKey = KEM.getInstance(KEM_ALGORITHM)
                .newDecapsulator(recipientKemPrivateKey)
                .decapsulate(envelope.encapsulation(), 0, 16, "AES");

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                aeadKey,
                new GCMParameterSpec(128, envelope.nonce())
        );
        cipher.updateAAD(header);

        // doFinal only returns plaintext when AEAD authentication succeeds.
        return cipher.doFinal(envelope.ciphertext());
    }

    private static byte[] encodeHeader(
            String senderKeyId,
            String recipientKeyId,
            byte[] encapsulation
    ) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        try (DataOutputStream out = new DataOutputStream(bytes)) {
            writeField(out, PROTOCOL.getBytes(StandardCharsets.UTF_8));
            writeField(out, KEM_ALGORITHM.getBytes(StandardCharsets.UTF_8));
            writeField(out, AEAD_ALGORITHM.getBytes(StandardCharsets.UTF_8));
            writeField(out, SIGNATURE_ALGORITHM.getBytes(StandardCharsets.UTF_8));
            writeField(out, senderKeyId.getBytes(StandardCharsets.UTF_8));
            writeField(out, recipientKeyId.getBytes(StandardCharsets.UTF_8));
            writeField(out, encapsulation);
        }

        return bytes.toByteArray();
    }

    private static byte[] encodeSignedData(
            byte[] header,
            byte[] nonce,
            byte[] ciphertext
    ) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        try (DataOutputStream out = new DataOutputStream(bytes)) {
            writeField(out, header);
            writeField(out, nonce);
            writeField(out, ciphertext);
        }

        return bytes.toByteArray();
    }

    private static void writeField(
            DataOutputStream out,
            byte[] value
    ) throws Exception {
        out.writeInt(value.length);
        out.write(value);
    }
}
```

Key trust preconditions of the example:

- `trustedRecipientKemPublicKey` must be verified before the sender calls `seal`.
- `trustedSenderSigningPublicKey` must be bound to the sender identity via PKI, pinning, or a managed trust store.
- Key identifiers must be looked up and checked against policy, not merely compared against a self-declared string from the message.
- The sender signature covers the header, encapsulation, nonce, and ciphertext; AES-GCM's AAD is the same header.
- If the GCM tag is invalid, `doFinal` throws an authentication error and plaintext is rejected.

The example does not yet implement a replay cache, message expiry, key rotation, mutual authentication, complete canonical wire framing, or key confirmation for the sender. Those parts must be defined by the protocol. Do not use this snippet as a production protocol merely because the individual primitives are standard APIs.

## 10. Key Confirmation and Mutual Authentication

A sender can produce a valid ciphertext using the shared secret it generated with the recipient's public key. However, the sender cannot tell solely from generating the ciphertext whether the recipient successfully decapsulated it or holds the right private key.

If the application needs the sender to know the recipient received and recovered the same key, a **key confirmation** step is required. For example, the recipient sends a response authenticated using the session key or a separate key derived for the recipient-to-sender direction. The response must be bound to the session identifier and transcript so it cannot be transplanted from another session.

If mutual authentication is required, both identities must be verified per protocol. A sender signature only authenticates the sender to the recipient; it does not authenticate the recipient to the sender. You can use mutual TLS, a mutually authenticated key exchange protocol, or an HPKE design combined with an appropriately authenticated response mechanism.

Do not reuse the same AEAD key for both directions if the protocol requires key separation. The KDF/key schedule should derive distinct keys per direction and per purpose.

## 11. Replay Protection and Session State Management

A valid signature and a valid AEAD tag do not mean a message has never been processed before. An attacker can record a valid envelope and send it again. If the message triggers a payment, alters state, or executes a command, a replay can cause repeated side effects.

The application protocol should use one or more mechanisms:

- Session ID or challenge bound to the session.
- Monotonic sequence number per session.
- Unique message ID and a store recording processed messages.
- Timestamp/expiry with defined clocks and skew policies.
- Idempotency key for operations with side effects.

Anti-replay information must be cryptographically bound into the transcript, signature, or AAD. Placing a sequence number only in unauthenticated metadata allows an attacker to alter it.

KEM does not prevent replay on its own. Nor does HPKE replace the application's replay policy; an HPKE context manages encryption by sequence within the context, yet the application must still decide how to handle duplicate messages, new contexts, and business side effects.

## 12. Choosing Between HPKE and TLS 1.3

The two technologies serve different communication models:

| Need | Typically Suitable Choice |
|---|---|
| Protecting a bidirectional client-server connection | TLS 1.3 |
| Authenticating the server with a certificate | TLS 1.3 with proper trust validation |
| Authenticating both client and server | TLS 1.3 mutual authentication (mTLS) |
| Encrypting a message to a recipient's public key | HPKE |
| Encrypting a message and authenticating the sender via a static sender key | HPKE Auth mode |
| Authenticating based on a pre-shared secret | HPKE PSK/AuthPSK per appropriate model |
| Building a custom KEM + signature + AEAD envelope | Only with an audited protocol design and expert testing |

TLS 1.3 is usually the right choice for persistent connections, handshake management, certificate validation, and multi-record protection. HPKE suits encrypting messages to a recipient without requiring an open TLS connection, such as stored data or messages routed through intermediaries.

Java 21 provides JSSE for TLS and `javax.crypto.KEM` for KEM primitives. Having the KEM API does not mean Java 21 includes a complete HPKE API out of the box. If HPKE is needed, pick a maintained, vetted library implementing RFC 9180; verify its support for modes, KEM, KDF, AEAD, and encodings.

## 13. Managing Key Lifecycle and Rotation

Authentication is only meaningful if key lifecycles are managed properly:

- Generate keys with approved algorithms and parameters.
- Protect private keys with a keystore, HSM, or suitable key management service.
- Distribute public keys through authenticated sources.
- Assign key identifiers and validity periods.
- Support rotation without confusing new keys with old keys.
- Revoke keys when compromise is suspected.
- Limit the lifetime and number of sessions using a key per algorithm policy.
- Never log private keys, shared secrets, or AEAD keys.

During rotation, the recipient may need to recognize multiple key IDs over a transition window. Every message must clearly specify an authenticated recipient key ID, and the server should look up only within the set of currently valid keys. Never accept an arbitrary key ID supplied by the sender if it falls outside the trust policy.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking KEM authenticates the sender automatically | Anyone with the recipient's public key can create an encapsulation | Use HPKE Auth, signatures, or an appropriate authentication protocol |
| Thinking an AEAD tag proves sender identity | The tag only proves knowledge of the session key | Bind sender identity via signatures or an authenticated mode |
| Using a public key downloaded from an unauthenticated source | May encrypt for an attacker's key | Verify certificates, pinning, or an authenticated directory |
| Signing only the ciphertext and omitting critical metadata | Can confuse protocol, key ID, or session | Sign a structured transcript and bind context |
| Combining bytes via ambiguous string concatenation | Can create ambiguous transcripts | Use deterministic serialization with length prefixes or standard encoding |
| Using one key for every direction and purpose | Increases risk of key/nonce misuse | Use a KDF/key schedule to separate keys |
| Assuming signatures prevent replay | A signed message can still be re-sent | Use sequence numbers, message IDs, expiry, and a replay store |
| Composing KEM, KDF, and AEAD into a custom protocol | Easy to miss authentication, context, key confirmation, and replay | Prefer TLS/HPKE or an evaluated design |
| Assuming the Java 21 KEM API means there is an HPKE API | Confuses primitives with a full protocol | Use a suitable HPKE library or JSSE TLS |

## 15. Pre-Production Checklist

Before deploying a protocol combining KEM with authentication and symmetric encryption, verify:

1. Is the goal protecting a connection or encrypting messages; have TLS 1.3 or HPKE been chosen if appropriate?
2. How is the recipient's public key verified via PKI, pinning, or a trusted source?
3. Is sender authentication based on signatures, HPKE Auth, or PSK?
4. How is the sender's public key bound to identity and authorization?
5. Are KEM, KDF, AEAD, and parameter sets agreed upon and supported by providers/libraries?
6. Does the transcript bind protocol version, roles, key IDs, encapsulation, and algorithms?
7. Are nonces and sequence numbers managed per the AEAD contract?
8. Are replay protection and idempotency enforced for messages with side effects?
9. Are key confirmation or mutual authentication present if business requirements demand them?
10. Are key rotation, revocation, safe logging, and consistent error handling in place?
11. Have tampered messages, invalid signatures, wrong key IDs, replays, wrong nonces, invalid tags, and algorithm downgrades been tested?
12. Has the design been reviewed by someone with cryptographic expertise before protecting production data?

## Conclusion

KEM establishes a shared secret, but does not authenticate the sender by itself. To protect a complete protocol, authenticate the recipient's public key, authenticate the sender using signatures or an appropriate mode, derive context-bound keys with a KDF, use AEAD to encrypt and authenticate payloads, and manage replay and key lifecycles.

With Java 21, `javax.crypto.KEM` provides the KEM primitive and JSSE provides TLS. HPKE is the standard combining KEM, KDF, and AEAD with well-defined authentication modes. Prefer standardized protocols and evaluated implementations; build a custom envelope only with thorough design, serialization, testing, and cryptographic review.

## References

- [Java SE 21 API — KEM](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html)
- [Java SE 21 API — Signature](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/Signature.html)
- [Java SE 21 API — Cipher](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Cipher.html)
- [Java SE 21 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html)
- [JEP 452 — Key Encapsulation Mechanism API](https://openjdk.org/jeps/452)
- [RFC 9180 — Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446)
- [NIST SP 800-56C Rev. 2 — Key-Derivation Methods](https://csrc.nist.gov/pubs/sp/800/56/c/r2/final)
