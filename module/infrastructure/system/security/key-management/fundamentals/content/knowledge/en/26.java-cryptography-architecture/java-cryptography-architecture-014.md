# KeyAgreement

KeyAgreement is the API in the Java Cryptography Architecture (JCA) used by two or more parties to collaboratively compute a shared secret over an insecure channel without transmitting that secret directly across the network. Common mechanisms are Diffie-Hellman (DH) and Elliptic Curve Diffie-Hellman (ECDH). Both parties combine their own private key with the peer's public key to compute the same shared secret.

In the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, KeyAgreement illustrates how shared keying material is established and why ephemeral keys, identity authentication, key derivation, and output protection must be managed. The shared secret serves as input to a Key Derivation Function (KDF); applications typically derive encryption or authentication keys from it according to the designed protocol.

## 1. What Problem Does Key Agreement Solve?

Suppose two services, Alice and Bob, need a symmetric key to encrypt exchanged data. If Alice generates a key and sends it directly to Bob, a network eavesdropper can intercept it. Using KeyAgreement, each side generates a key pair. They exchange public keys, and each combines its private key with the peer's public key to derive the same shared secret.

~~~mermaid
sequenceDiagram
    participant A as Alice
    participant N as Network channel
    participant B as Bob
    A->>A: Generate key pair (private A, public A)
    B->>B: Generate key pair (private B, public B)
    A->>N: Send public A
    N->>B: Deliver public A
    B->>N: Send public B
    N->>A: Deliver public B
    A->>A: ECDH(private A, public B)
    B->>B: ECDH(private B, public A)
    Note over A,B: Both sides compute the same shared secret
~~~

An eavesdropper sees only the public keys and handshake messages. With secure algorithms and parameters, they cannot compute the shared secret without knowing one of the corresponding private keys. This underpins many key-establishment protocols such as TLS.

Key agreement produces a shared secret; it does not encrypt application data, authenticate peer identity, or govern key expiration. Those steps belong to higher-layer protocols and key management policies.

## 2. Diffie-Hellman and ECDH

### Diffie-Hellman (DH)

Classical DH relies on the discrete logarithm problem in a finite group. Both parties share public group parameters—a modulus and a generator—and each chooses a private secret. They exchange public values derived from their private secrets and group parameters. Each combines its own secret with the received public value to arrive at the same shared secret.

DH requires strong, validated group parameters. Using weak groups, invalid parameters, or reusing long-term private keys in unsuitable designs can degrade protection.

### Elliptic Curve Diffie-Hellman (ECDH)

ECDH applies the same concept over elliptic curve point groups. Each party holds a private scalar and a public key representing a point on the curve. Combining one's private scalar with the peer's public point yields the same shared point; its secret representation serves as input to a KDF.

ECDH typically achieves security equivalent to classical DH with smaller key sizes, provided standardized, platform-supported curves are chosen. A common example is secp256r1 (P-256). Never define custom curves or implement elliptic curve arithmetic manually.

### Modern Options

X25519 is a key exchange mechanism based on Montgomery curves, widely used in modern protocols. In JCA, XDH is the KeyAgreement service name usable with NamedParameterSpec.X25519 or NamedParameterSpec.X448 starting in Java 11, when supported by the provider. Algorithm names and support must be verified against the actual Java version and provider.

| Mechanism | Mathematical Basis | Common JCA Service Name | Notes |
|---|---|---|---|
| DH | Discrete logarithm in a finite group | DiffieHellman | Requires strong, matching group parameters on both sides |
| ECDH | Elliptic curve point group | ECDH | Choose standard curves and validate public keys |
| X25519/X448 | Elliptic curve Diffie-Hellman per RFC 7748 | XDH | Requires JDK/provider support and proper named parameters |

The final choice should follow the protocol, cryptographic standards, and interoperability requirements. Never alter algorithms or parameters mid-connection unless permitted by the protocol.

## 3. KeyAgreement Steps in JCA

The javax.crypto.KeyAgreement class provides the shared secret establishment workflow. For a two-party exchange, basic steps are:

1. Generate or load key pairs matching the agreed algorithm and parameters.
2. Create a KeyAgreement object using getInstance.
3. Initialize the object with the local party's private key via init.
4. Pass the peer's public key into doPhase with lastPhase set to true for the final phase of a two-party exchange.
5. Call generateSecret to obtain the shared secret.
6. Pass the shared secret through a KDF to derive purpose-specific keys.

~~~mermaid
flowchart TD
    A[KeyPairGenerator or key store] --> B[Local party key pair]
    C[Verified peer public key] --> E[KeyAgreement.doPhase]
    B --> D[KeyAgreement.init with private key]
    D --> E
    E --> F[KeyAgreement.generateSecret]
    F --> G[Shared secret]
    G --> H[KDF with salt and context]
    H --> I[Application keys: AES/HMAC]
~~~

Common errors surface through exceptions:

- NoSuchAlgorithmException: the provider does not support the requested algorithm name.
- InvalidKeyException: private or public key is invalid, incompatible, or rejected by the provider.
- IllegalStateException: state methods called out of order, such as generateSecret before completing the required phase.

Never ignore exceptions and proceed with an empty or default key. If establishing a shared secret fails, the session must fail securely.

## 4. ECDH Example in Java

The example below generates two EC key pairs using the same secp256r1 curve. Alice and Bob compute the shared secret independently and compare outputs to demonstrate both obtain the same value. In real applications, the peer's public key must be authenticated by an appropriate protocol before use.

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.spec.ECGenParameterSpec;
import javax.crypto.KeyAgreement;

public class EcdhExample {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"));

        KeyPair alice = generator.generateKeyPair();
        KeyPair bob = generator.generateKeyPair();

        KeyAgreement aliceAgreement = KeyAgreement.getInstance("ECDH");
        aliceAgreement.init(alice.getPrivate());
        aliceAgreement.doPhase(bob.getPublic(), true);
        byte[] aliceSecret = aliceAgreement.generateSecret();

        KeyAgreement bobAgreement = KeyAgreement.getInstance("ECDH");
        bobAgreement.init(bob.getPrivate());
        bobAgreement.doPhase(alice.getPublic(), true);
        byte[] bobSecret = bobAgreement.generateSecret();

        if (!MessageDigest.isEqual(aliceSecret, bobSecret)) {
            throw new SecurityException("Key agreement failed");
        }

        System.out.println("Both parties derived the same secret.");
    }
}
~~~

This example only illustrates the mathematical operation. It is not a complete key-exchange protocol because public keys are accessed directly from local objects in the same process rather than transmitted and authenticated over a network. Never print shared secrets to logs, console, or telemetry.

In real deployments, each party must generate key pairs with a secure random source. With ECDH, both key pairs must use the same curve and providers must support the keys. Public keys received from the network must be validated for format, parameters, and provenance per protocol.

## 5. Why Not Use the Shared Secret Directly as an AES Key?

generateSecret() returns the shared secret bytes in a representation defined by the algorithm/provider. Never take this byte array directly as an AES key, HMAC key, or multi-purpose key by default. Use a KDF to turn the shared secret into keys with explicit length, purpose isolation, and context.

A KDF typically accepts:

- **Input keying material (IKM):** the shared secret from KeyAgreement.
- **Salt:** an additional derivation input; depending on the KDF, salt can be public and exchanged in the protocol.
- **Info/context:** labels describing purpose, protocol, session, identities, or traffic direction.
- **Output length:** number of key bytes to derive.

HKDF (HMAC-based Extract-and-Expand Key Derivation Function, RFC 5869) is a common choice when protocols specify an HMAC-based KDF. In Java, specific KDF APIs depend on the JDK/provider or chosen cryptographic library; do not assume every JDK version ships standard HKDF built in. Use maintained libraries/providers and follow protocol specifications precisely.

Conceptual derivation illustration:

~~~text
sharedSecret = KeyAgreement(privateKey, peerPublicKey)
prk = HKDF-Extract(salt, sharedSecret)
clientToServerKey = HKDF-Expand(prk, "protocol-v1 client-to-server", 32)
serverToClientKey = HKDF-Expand(prk, "protocol-v1 server-to-client", 32)
~~~

Two distinct context labels yield two purpose-independent keys, even though both originate from the same shared secret. This separation avoids reusing one key across both directions or multiple functions. Salt and context must be created/defined by the protocol so both sides derive identical outputs.

Never invent a custom KDF by arbitrarily concatenating strings or hashing the shared secret once. Use standardized KDFs and protocol-specified parameters.

## 6. Key Agreement Does Not Authenticate the Peer

DH/ECDH public keys can be transmitted openly. Without authentication, an active attacker in the middle can replace Alice's public key with their own when forwarding to Bob, and vice versa. The attacker then establishes one shared secret with Alice and another with Bob, relaying traffic between them.

This is a man-in-the-middle (MITM) attack. Both Alice and Bob compute mathematically valid shared secrets, yet neither shares a secret with the intended peer.

Common authentication mechanisms:

- **Digital signatures and certificates:** sign ephemeral key-exchange data, verify the signature using a trusted public key, and validate identity in the certificate.
- **Pre-shared key (PSK):** use a previously shared secret to authenticate the handshake per protocol.
- **Authenticated key exchange:** use protocols designed to combine key exchange and authentication, such as TLS 1.3.
- **Out-of-band verification:** verify fingerprints or verification codes over an independent channel in suitable system models.

Do not verify a signature over an arbitrary standalone public key. Signatures must cover the key-exchange parameters, identities, algorithms, and session context per protocol; otherwise messages can be replayed or spliced across sessions.

## 7. Ephemeral Keys and Forward Secrecy

An ephemeral key is a temporary key pair generated for a single session or short period. In ECDHE, each side generates an ephemeral EC key pair, exchanges public keys, and computes the shared secret. Once the handshake completes, ephemeral private keys are discarded as supported by the implementation.

If every session uses an independent ephemeral key and ephemeral private keys are destroyed afterward, a future compromise of long-term authentication private keys does not necessarily compromise previously recorded session secrets. This is the basis of forward secrecy.

Forward secrecy depends on protocol design and key lifecycle:

- Ephemeral private keys must be freshly generated per session policy, not reused long-term.
- Ephemeral private keys must be discarded when no longer needed.
- Long-term signing/authentication keys must not substitute for ephemeral keys in key exchange.
- Sessions must be properly authenticated to prevent MITM.

Simply calling KeyAgreement does not automatically provide forward secrecy. If an application reuses a static private key across all sessions or persists ephemeral private keys too long, that benefit is lost.

## 8. Managing and Validating Received Public Keys

Public keys do not need confidentiality, but they require authenticity and validity checks. A public key received over the network may be substituted, carry invalid parameters, or belong to the wrong identity.

Depending on algorithm and protocol, verify:

- The public key matches the agreed key type and algorithm.
- Curve parameters or DH groups are on the allowed list.
- The key is valid according to algorithm/provider rules.
- Certificates or signatures bind the public key to the expected identity.
- Exchange parameters are bound to the session, roles, and negotiated algorithms.

With ECDH, never decode or reconstruct public points using ad-hoc math. Use KeyFactory, KeySpec, and standard providers to parse and validate key encodings. Certain algorithms like X25519 mandate special output checks, such as rejecting an all-zero shared secret per RFC 7748; use specification-compliant providers and protocols and check errors instead of ignoring them.

## 9. Integrating KeyAgreement with TLS and Applications

In TLS 1.3, common cipher suites use ephemeral Diffie-Hellman (ECDHE) or PSK combined with DH to establish session secrets. The TLS handshake also authenticates server/client per configuration, binds messages into a transcript, and derives separate directional traffic keys.

Java applications rarely need to implement a TLS handshake manually using KeyAgreement. Use JSSE (Java Secure Socket Extension), SSLContext, and maintained TLS libraries. KeyAgreement is appropriate when building specialized cryptographic protocols backed by formal specifications and security review; otherwise, custom handshakes easily miss authentication, replay defense, key confirmation, and key separation.

In an application design, an overall flow may be:

1. Authenticate peer identity via certificates, PSK, or chosen mechanism.
2. Negotiate key agreement algorithm and parameters against an allowlist.
3. Generate ephemeral keys and exchange authenticated public keys.
4. Compute the shared secret using KeyAgreement.
5. Derive independent keys using a KDF with session context.
6. Use derived keys with AEAD such as AES-GCM or ChaCha20-Poly1305 per protocol.
7. Manage nonces, sequence numbers, key confirmation, rekeying, and session teardown.
8. Discard ephemeral private keys and shared secrets when no longer needed.

## 10. Connection to KMS/HSM and Key Lifecycle

KeyAgreement produces secret material and must be integrated into key management workflows:

- **Key creation:** use JCA's KeyPairGenerator and SecureRandom/trusted providers; select algorithms, curves, or groups per policy.
- **Provisioning and exchange:** publish only public keys over the protocol; verify peer public keys before computing secrets.
- **Usage:** scope shared secrets to the session; derive separate keys for each purpose and direction.
- **Storage:** avoid storing ephemeral private keys and shared secrets long-term. Store long-term authentication private keys in protected key stores or HSM/KMS as required.
- **Rotation:** generate fresh key pairs per session or cryptoperiod; rotate long-term authentication keys per policy.
- **Revocation:** if authentication keys or certificates are compromised, revoke credentials, replace key pairs, and re-verify peers.
- **Destruction:** clear in-memory secrets within runtime capabilities; never write shared secrets to logs, dumps, or telemetry.

Some HSMs/KMS systems support DH/ECDH operations or PKCS#11 providers may expose KeyAgreement. Exact capabilities depend on hardware, firmware, provider, and policy. Keeping a private key non-exportable inside an HSM does not mean the shared secret or derived keys automatically stay inside the HSM; explicitly determine where the KDF executes and where derived keys are used.

Not every private key belongs in an HSM. Per-session ephemeral keys can be generated and used in process memory following the TLS model; high-value long-term keys typically require centralized protection. The decision depends on risk, performance, and operational requirements.

## 11. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using KeyAgreement without authenticating peer public keys | Vulnerable to MITM | Use TLS or a standardized authenticated key exchange protocol |
| Using weak or unapproved curves/groups | Shared secret may be deduced or public keys insecure | Select curves/groups permitted by standards and policy |
| Using the shared secret directly as an AES key | Missing derivation and purpose separation | Use a standard KDF such as HKDF per protocol |
| Using one key for both traffic directions | Increases role confusion and key reuse risks | Derive separate keys with distinct contexts |
| Reusing ephemeral private keys too long | Reduces forward secrecy and expands compromise impact | Generate fresh keys per session and discard after use |
| Accepting malformed or invalid-parameter public keys | Processing errors or mathematical attacks | Validate keys using the provider and protocol rules |
| Logging shared secrets or private keys | Leaks session secrets or credentials | Scrub secrets from logs, traces, dumps, and telemetry |
| Sharing a KeyAgreement instance across threads | Session state can interleave | Create a dedicated instance per agreement operation |

## 12. Implementation Checklist

- [ ] Select DH, ECDH, or XDH according to protocol and approved cryptographic policy.
- [ ] Use KeyPairGenerator, KeyAgreement, and SecureRandom from JCA/trusted providers.
- [ ] Ensure both parties use compatible algorithms and parameters.
- [ ] Authenticate peer public keys via certificates, signatures, PSK, or standard protocols.
- [ ] Validate public keys and parameters before calling doPhase.
- [ ] Use a standard KDF to derive keys; never use raw shared secrets directly as application keys.
- [ ] Isolate keys by purpose, session, and traffic direction using appropriate context.
- [ ] Create and destroy ephemeral keys per policy to achieve forward secrecy when supported by the protocol.
- [ ] Never write private keys or shared secrets to logs, temp files, or telemetry.
- [ ] Test error handling, invalid public keys, MITM, replay, and key rotation.
- [ ] Verify actual KMS/HSM/provider support if executing key agreement in hardware.

KeyAgreement enables parties to establish a shared secret without transmitting it over the network. To use it safely, authenticate peer public keys, choose strong parameters, derive keys with a KDF, separate purposes, and manage ephemeral private keys across the session lifecycle.
