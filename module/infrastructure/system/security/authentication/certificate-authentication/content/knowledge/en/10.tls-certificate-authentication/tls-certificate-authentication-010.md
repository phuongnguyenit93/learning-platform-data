# Session Keys, Key Agreement, and Forward Secrecy Differ from Certificate Signing

In TLS, digital certificates help verify an endpoint's identity, and signatures during the handshake help prove that the endpoint holds the corresponding private key. Generating keys used to encrypt session data is a separate task. Both sides typically perform key agreement to jointly establish a shared secret, and then derive symmetric keys used to protect data. Forward secrecy is the property that protects recorded sessions from later decryption if the long-term private key used to authenticate certificates is compromised.

These concepts are connected within the same TLS session yet cannot substitute for one another:

- **Certificates and signatures:** bind public keys to identities and authenticate handshake parameters.
- **Key agreement:** allows both endpoints to compute a session secret without transmitting that secret directly over the network.
- **Session keys:** derived from the shared secret and handshake data to encrypt and authenticate transmitted data.
- **Forward secrecy:** limits the ability of a future compromise of long-term authentication keys to expose data from prior sessions.

This lesson focuses on TLS mechanisms and cryptography at a general security level, independent of programming languages, libraries, operating systems, or deployment platforms.

## Four Distinct Cryptographic Tasks in a TLS Connection

A TLS connection needs to resolve multiple questions. Checking the certificate answers which identity is trusted; proof of key possession proves the endpoint can use the private key; key agreement creates a shared secret; symmetric encryption protects data after the handshake.

| Component | Primary input | Output or guarantee |
|---|---|---|
| Certificate validation | Certificate, CA chain, trust anchor, service name, and policy | Identifies a public key bound to an acceptable identity |
| Handshake authentication signature | Long-term private key and handshake data per protocol | Proves key usage rights and binds identity to session parameters |
| Key agreement | Each side's ephemeral private key and the other side's ephemeral public key | Both sides compute a shared secret that an eavesdropper cannot compute without an ephemeral private key |
| Session key derivation | Shared secret, random values, and handshake transcript | Produces separate traffic secrets and symmetric keys for each direction |
| Data protection | Session keys and AEAD algorithm | Encrypts and verifies integrity/authenticity of TLS records |

A valid certificate does not by itself create session keys. Nor does a valid signature by itself encrypt application data. Conversely, two sides might compute a shared secret, yet without proper peer authentication, an intermediary can establish two separate connections and perform a man-in-the-middle attack.

## Long-Term Key in the Certificate Is Used for Authentication

An X.509 certificate contains a public key and identifying information attested by a CA. The subject holds the corresponding private key. In TLS with certificate authentication, the long-term private key is typically used to sign handshake data to prove key usage rights and authenticate negotiated parameters.

For example, in TLS 1.3, the server sends a certificate and a `CertificateVerify` message. The signature in `CertificateVerify` is created using the private key corresponding to the certificate and covers the handshake transcript per protocol rules. The client checks the certificate chain, server name, key usage purpose, and signature. This helps prevent an intermediary from substituting the server's ephemeral public key undetected.

A certificate private key needs long-term protection because it represents the server or client's identity. However, in modern TLS methods using ephemeral key agreement, this private key does not directly encrypt all application data and is not the shared secret used as traffic keys.

### Certificate Signatures Differ from Signing Handshake Data

There are two types of signatures commonly confused:

- **CA signature on the certificate:** the CA signs the certificate contents to attest the binding between identity and public key. The verifier checks this signature when building the trust chain.
- **Subject's signature in the handshake:** the subject uses its own private key to sign handshake data per protocol to prove key usage rights and bind the session to that identity.

A CA signature does not prove the current server holds the private key. Proof during the handshake checks key usage rights at connection time. Conversely, a handshake signature can be mathematically valid yet remain untrustworthy if the certificate is unverified, has a mismatched name, or the CA is not in an accepted trust store.

## Key Agreement and the Shared Secret

Key agreement allows both sides to contribute their own secret information and compute the same shared value. With Diffie-Hellman, each side generates a private value and publishes a corresponding public value. Both sides combine their own private key with the partner's public key to compute the same secret; an observer seeing only public values cannot easily deduce the shared secret as long as the cryptographic problem remains secure.

Simple conceptual illustration:

```text
Client: generates ephemeral private key a, publishes A = g^a
Server: generates ephemeral private key b, publishes B = g^b

Client computes: Z = B^a
Server computes: Z = A^b

Both sides obtain the same secret Z.
An eavesdropper sees A and B but lacks a or b.
```

In practice, TLS uses standardized groups and algorithms, such as ECDHE (Ephemeral Elliptic Curve Diffie-Hellman) or appropriate Diffie-Hellman groups. The example above only illustrates the principle; it is not a guide to implementing cryptographic algorithms manually. One should never design custom math operations or choose arbitrary parameters for a security protocol.

Key agreement by itself does not authenticate the peer. Without binding ephemeral public keys to a verified identity, an intermediary can substitute public values and create separate secrets with each endpoint. TLS combines key agreement with handshake signatures, certificates, or another authentication mechanism to prevent such substitution.

## Ephemeral Keys and the Role of ECDHE

In ECDHE, the trailing `E` indicates ephemeral: each handshake session uses ephemeral private keys generated for that session. Each side sends an ephemeral public key to the other and holds the ephemeral private key only as long as needed to compute the shared secret.

After computing the shared secret and deriving the required keys, the ephemeral private key should be erased from memory per implementation procedures. Do not reuse ephemeral private keys across sessions when the protocol requires fresh ephemeral keys. Prolonged reuse or unnecessary storage can weaken session isolation goals.

Terms to distinguish:

- **Long-term key:** a key persisting beyond a single session, typically tied to an identity in a certificate.
- **Ephemeral key:** a temporary key generated for a single handshake or session scope per protocol.
- **Key share:** a public value sent during the handshake to perform key agreement.
- **Shared secret:** the common secret both sides compute from their private key and the peer's key share.
- **Traffic key:** a symmetric key derived to protect data transmitted in one direction.

Ephemeral public keys may appear in handshake captures without exposing the shared secret. What must be protected are ephemeral private keys and derived secrets. A recorded handshake capture is generally insufficient to recompute the shared secret if ephemeral private keys were deleted and the algorithm remains secure.

## From Shared Secret to Session Keys

The shared secret from ECDHE is not used directly as an application data encryption key. TLS passes the secret and handshake data through a Key Derivation Function (KDF) to produce secrets and keys with clear purposes. TLS 1.3 uses HKDF in the derivation process.

Conceptually, the process consists of:

1. Both sides perform key agreement and obtain the same input secret.
2. The protocol combines the secret with handshake values and transcript per standardized rules.
3. The KDF produces handshake secrets and application traffic secrets.
4. From traffic secrets, the system derives encryption keys and IVs suitable for each transmission direction.
5. AEAD uses the corresponding keys to encrypt and authenticate TLS records.

```mermaid
flowchart TD
    A[Certificate and identity verification] --> B[Signature authenticating transcript]
    C[Client ephemeral private key] --> E[ECDHE key agreement]
    D[Server ephemeral private key] --> E
    E --> F[Shared secret]
    F --> G[KDF and handshake transcript]
    G --> H[Directional traffic secrets]
    H --> I[Symmetric keys and IVs]
    I --> J[AEAD protects application data]
    B --> K[Authenticated connection]
    J --> K
```

The two transmission directions normally have separate traffic secrets and keys. This avoids using the same key for both sending and receiving, while allowing the protocol to manage key updates per direction. A session key is symmetric material used in a connection or a phase of a connection; it differs from the long-term private key in a certificate.

### Why Not Use the Certificate Private Key Directly as the Session Key?

The certificate private key serves authentication and must be protected throughout the certificate's lifetime. If used directly to encrypt data, key compromise could broadly affect data and dependent sessions. Ephemeral key agreement creates a fresh secret per session, while the KDF separates keys by purpose, transmission direction, and protocol stage.

This design also decouples changing certificates from encrypting data. A server can replace an authentication certificate without using the certificate key as a data key. Conversely, updating session keys within a connection does not mean the certificate identity changed.

## What Is Forward Secrecy?

Forward secrecy, also called perfect forward secrecy (PFS) in many contexts, is the property whereby future compromise of a long-term key used for authentication does not compromise session keys of prior sessions, provided ephemeral secrets and session secrets were properly protected and deleted and the key agreement algorithm remains secure.

Example: an attacker records TLS traffic today but cannot decrypt it. Months later, the server certificate's private key is stolen. If the earlier session used ECDHE with a per-session ephemeral key and the ephemeral private key was deleted, exposure of the certificate key alone is generally insufficient to compute the shared secret of the recorded session. Thus, past traffic remains protected.

Forward secrecy limits the fallout of a future compromise of long-term authentication keys. It does not mean all data is safe in every scenario and does not replace endpoint protection.

### Conditions to Achieve Forward Secrecy

This property depends on the entire design and operations:

- The session uses an ephemeral key agreement mechanism providing forward secrecy, such as appropriate ECDHE.
- Ephemeral private keys are generated securely enough and are not reused outside protocol rules.
- Ephemeral private keys and intermediate secrets are erased when no longer needed.
- Cryptographic algorithms, groups, and parameters meet security requirements.
- Traffic keys and session secrets are not written to logs, dumps, or unprotected monitoring systems.
- Transcripts and key shares are authenticated so an intermediary cannot substitute them.
- Endpoints are not compromised while the session is active.

If ephemeral keys are retained, extracted from memory, or reused in a way that breaks isolation, forward secrecy can be weakened. If a server is compromised while a session is running, an attacker can extract active traffic keys or read plaintext data at the endpoint; forward secrecy cannot prevent that.

## Comparing Key Exchange Types and Consequences

Not every historical TLS method provides forward secrecy. Ephemeral key agreement mechanisms must be distinguished from secret transport mechanisms using long-term public keys.

| Method | How session secrets are established | Forward secrecy against future certificate key compromise? |
|---|---|---|
| TLS using ECDHE/DHE | Both sides generate ephemeral private keys and compute a shared secret | Yes, if ephemeral keys and session secrets are properly protected and deleted |
| TLS 1.2 using static RSA key transport | Client creates premaster secret and encrypts with RSA public key in certificate; server decrypts with RSA private key | No; later compromise of the RSA private key can help decrypt recorded sessions |
| TLS 1.3 with (EC)DHE | Ephemeral key agreement combined with handshake authentication | Yes, under the conditions of the ephemeral mechanism |
| TLS 1.3 PSK-only | Relies on pre-shared key without fresh DHE contribution | Does not provide session forward secrecy in the way PSK-DHE provides |
| TLS 1.3 PSK with DHE | Combines PSK with fresh ephemeral key agreement | Provides session forward secrecy when DHE and ephemeral secrets are protected |

TLS 1.3 eliminates cipher suites using static RSA key transport and legacy static key exchange methods. For TLS 1.2, actual cipher suites and configurations must be checked rather than looking solely at whether a certificate is RSA or ECDSA. An RSA certificate can be used to sign ECDHE parameters; that is completely different from using RSA to transport a premaster secret.

### RSA Signature Does Not Mean RSA Key Transport

The key algorithm name in a certificate is insufficient to conclude the key exchange mechanism. For example, a server with an RSA certificate can use its RSA private key to sign ECDHE parameters in a TLS 1.2 handshake. Session secrets still come from ECDHE. This case can provide forward secrecy.

In static RSA key transport of older TLS versions, the client uses the server's RSA public key to encrypt the premaster secret. The server uses its long-term RSA private key to decrypt it. If this private key is later exposed and an attacker recorded matching traffic, they can recover the premaster secret and derive session keys. Therefore, that method lacks forward secrecy.

This distinction is critical when assessing risk: **the certificate's signature algorithm does not fully tell how TLS establishes session keys**. One must examine the TLS version, negotiated key exchange or group, and actual handshake mode.

## TLS 1.2 and TLS 1.3 in Key Establishment

TLS 1.2 has multiple historical key exchange types. With ECDHE cipher suites, client and server exchange ephemeral parameters; the server signs parameters needing authentication using the certificate private key. With RSA key transport, the client encrypts the premaster secret using the server's RSA public key. The two approaches have different forward secrecy consequences.

TLS 1.3 standardizes a more modern handshake. In a typical certificate handshake, both sides exchange key shares for (EC)DHE, verify identity and transcript signature, and derive handshake/application secrets. The certificate key authenticates the transcript; session secrets are formed from key agreement and key derivation.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello and ephemeral key share
    S-->>C: ServerHello and ephemeral key share
    S-->>C: Certificate and CertificateVerify
    Note over C,S: Both sides compute the same ECDHE secret
    Note over C,S: Verify transcript and derive traffic secrets
    C->>S: Finished and protected data
    S-->>C: Finished and protected data
```

The diagram simplifies message groups to emphasize distinct roles; exact ordering and details depend on handshake type, client authentication, PSK, and negotiated extensions. `Finished` is a message authenticating the transcript with derived handshake keys; it is not a signature with the certificate private key.

### Session Resumption and PSK

TLS has session resumption mechanisms to reduce handshake cost. In TLS 1.3, resumption typically relies on a pre-shared key (PSK) formed from a previous session secret or ticket. Resumption can use PSK-only or combine PSK with a fresh DHE key exchange.

- **PSK-only:** does not add a fresh ephemeral key exchange. If the PSK is exposed, protection of the resumed session depends on the secret and handshake data under this mode; there is no new forward secrecy from DHE.
- **PSK-DHE:** combines PSK with a fresh ephemeral key share. DHE adds fresh secrecy to the resumed session and can provide forward secrecy for that session, provided ephemeral secrets are protected and deleted properly.

Ticket resumption should not be treated as equivalent to a fresh certificate handshake. A resumed session may not re-send the certificate and may not repeat the same identity validation workflow as a full connection. Policy must specify ticket lifetimes, PSK protection, ticket revocation or invalidation, and when a full handshake is required to re-verify identity.

## Key Update Is Not Like a New Key Agreement

In TLS 1.3, traffic secrets can be updated to create fresh protection keys within the same connection. Updating helps limit the amount of data protected by a single key and supports traffic key lifecycle management.

However, `KeyUpdate` does not perform a new Diffie-Hellman exchange and does not introduce fresh entropy from the peer. It derives the next key from the current traffic secret per protocol rules. Thus, a key update is not equivalent to a new handshake with DHE and should not be treated as a measure to restore forward secrecy if the current traffic secret has already been compromised.

A new handshake with fresh ephemeral key exchange can create more independent secrets for a new connection. Choosing to close/open connections, resume sessions, or perform full handshakes must follow security, performance, and compatibility policies.

## What Does Forward Secrecy Protect and What Does It Not Protect?

| Scenario | Does forward secrecy help? | Explanation |
|---|---|---|
| Server certificate private key exposed months after an ECDHE session ended | Usually yes | Certificate key is insufficient to compute deleted ephemeral secrets |
| Attacker records public key shares and ciphertext of an ECDHE session | Usually yes | Public values do not expose ephemeral private keys if algorithm is secure |
| Ephemeral private key captured before deletion | No | Attacker can compute the shared secret of the affected session |
| Endpoint compromised while session is active | No | Attacker can extract traffic secrets or plaintext data |
| Traffic key leaked from memory or dump | Does not protect corresponding session | Forward secrecy does not hide session keys directly extracted |
| Session using static RSA key transport and RSA key compromised later | No | Long-term private key can decrypt recorded premaster secrets |
| TLS 1.3 PSK-only session and PSK exposed | No FS from fresh DHE | Session lacks additional ephemeral key exchange |
| TLS 1.3 PSK-DHE session and PSK exposed later | DHE can protect old session | Fresh DHE secret is still needed to reconstruct session secret |
| Plaintext data logged in application or logs | No | Decrypted data lies outside the protection scope of forward secrecy |

Forward secrecy protects the confidentiality of past sessions within a specific threat model. It does not stop an attacker from impersonating a server in the future if the certificate key is compromised and the certificate remains accepted. When a certificate key is compromised, it is necessary to revoke, rotate keys, issue a new certificate, and handle related sessions/tickets.

## Key Lifecycle Management

Because certificate keys, ephemeral keys, and traffic keys serve different purposes, they need separate lifecycle policies:

| Key / secret type | Lifetime | Management requirement |
|---|---|---|
| Certificate private key | Long-term, per certificate lifecycle and organizational policy | Protect in keystore, restrict signing access, monitor, and rotate when needed |
| Ephemeral private key | Short-term, per handshake or session scope | Generate from secure random source, do not reuse outside rules, and erase after use |
| Shared secret | During key derivation | Do not log or disclose; retain only within necessary scope |
| Handshake secret | During corresponding handshake stage | Derive per protocol and discard when no longer needed |
| Application traffic secret/key | During protected data stage | Separate by direction, update per protocol, and protect memory |
| PSK / session ticket secret | Per resumption lifetime | Limit lifetime, protect ticket store, and have suitable invalidation mechanisms |

Certificate private keys should not be copied across every server if the architecture can use separate identities and private keys for each endpoint. Traffic secrets or ephemeral keys must not be logged in diagnostic logs. Memory dumps, VM snapshots, and backups may also contain session secrets if created at inopportune moments; policies for protecting and purging sensitive data are needed.

## Configuration Choices and Review Criteria

When evaluating a TLS deployment, determine the actual negotiated mechanisms rather than inferring from certificate names. Review questions include:

1. Does the session use TLS 1.2 or TLS 1.3? Are legacy versions that no longer meet policy permitted?
2. Is key exchange ECDHE/DHE, PSK-only, PSK-DHE, or another legacy method?
3. Is the certificate key used to sign handshake authentication or for historical key transport mechanisms?
4. Does the handshake signature cover the exact transcript and key share parameters?
5. Are ephemeral keys generated fresh as required, protected during use, and erased upon completion?
6. Are the KDF and AEAD algorithms chosen from secure protocol suites, with keys separated by direction and purpose?
7. How are session tickets/PSKs protected, time-bounded, and invalidated when identities or keys are compromised?
8. Does resumption policy distinguish PSK-only from PSK-DHE and require full handshakes when re-verification is needed?
9. Is `KeyUpdate` mistaken for a new key agreement?
10. Are certificate keys, ephemeral secrets, traffic secrets, and plaintext written to logs, crash dumps, or snapshots?
11. When a certificate key is compromised, does the system revoke, rotate keys, and handle existing sessions/tickets?

In testing, confirm negotiated TLS versions and key exchange groups, verify transcript signatures, verify rejection of unsupported parameters, and evaluate resumption configuration. A test that only checks certificate validity does not prove the session has forward secrecy. Actual key exchange configuration and handshake modes must be observed.

## Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| A certificate contains a public key so it is also the session key | The certificate holds an identity public key; traffic keys are derived separately for the connection |
| The CA signature on a certificate proves the server holds the private key | The CA signature authenticates the certificate; the server must prove key possession during the handshake |
| Using an RSA certificate always lacks forward secrecy | An RSA certificate can sign ECDHE parameters; RSA signatures must be distinguished from RSA key transport |
| ECDHE by itself authenticates the server | ECDHE creates a shared secret yet needs signatures/certificates or another auth mechanism to prevent MITM |
| Having TLS encryption means having forward secrecy | Forward secrecy depends on the key agreement mechanism and ephemeral secret management |
| KeyUpdate generates a new DH secret | KeyUpdate derives the next traffic key, not a fresh DHE key exchange |
| Revoking a certificate automatically decrypts or closes old sessions | Revocation updates trust status; connections, session tickets, and tokens must be handled separately |

## Conclusion

In TLS, certificates and handshake signatures authenticate identity and key usage rights; key agreement such as ECDHE creates a shared secret; KDF derives traffic secrets and symmetric keys to protect data. Forward secrecy comes from using per-session ephemeral secrets and erasing them properly, so future compromise of a long-term certificate key generally cannot decrypt finished ECDHE sessions. Distinguish ECDHE from static RSA key transport, PSK-only from PSK-DHE, and KeyUpdate from a new key agreement. During reviews, inspect TLS versions, actual key exchange mechanisms, transcript authentication, key management, and resumption policies rather than inferring solely from certificate type.
