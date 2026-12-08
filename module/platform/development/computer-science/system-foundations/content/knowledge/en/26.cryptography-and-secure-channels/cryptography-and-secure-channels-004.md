# Asymmetric Encryption, Key Exchange, and Digital Signatures

When two computers communicate over an untrusted network, they must protect data from being read, modified, or forged. Symmetric encryption is very fast, yet both sides must share a secret key before exchanging data. Establishing and authenticating that key over the network is a critical challenge.

**Public-key cryptography** solves part of this problem by using a mathematically related key pair: a public key that can be distributed to everyone, and a private key that must be kept secret. From this foundation, systems can perform asymmetric encryption, key exchange or key agreement, and digital signatures.

Three goals must be distinguished:

- **Asymmetric encryption:** ensures only the holder of the corresponding private key can decrypt data encrypted for that public key.
- **Key exchange / key agreement:** enables two parties to establish a shared secret over an eavesdropped channel; requires authentication to defeat man-in-the-middle attacks.
- **Digital signatures:** allow verifying whether data was signed with the corresponding private key and detecting data modification.

These mechanisms typically cooperate with symmetric encryption and key derivation functions to build secure channels like TLS. Never rely on a single algorithm to solve every security goal.

## 1. Public and Private Key Pairs

In a public-key cryptosystem, each entity generates a key pair:

- **Public key:** can be shared with other parties. Senders use this key to encrypt data for the key owner or use it to verify signatures.
- **Private key:** only the owner may control it. This key is used to decrypt corresponding encrypted data or create digital signatures.

The two keys are mathematically related as defined by the algorithm. Knowing the public key must not allow computing the private key within feasible time and resources for the chosen security parameters.

```mermaid
flowchart TD
    A[Owner generates key pair] --> B[Public key]
    A --> C[Private key]
    B --> D[Distribute publicly]
    C --> E[Keep secret and protect]
    D --> F[Others encrypt or verify signatures]
    E --> G[Owner decrypts or signs]
```

For example, An wants to receive a confidential message from Bình. An publishes her public key. Bình encrypts the message using that public key and sends the ciphertext. An uses her corresponding private key to decrypt it.

Conversely, if An signs a message with her private key, others can use An's public key to verify the signature. Verification does not reveal the private key.

**Note:** “encrypting with the private key to create a signature” is a misleading phrasing. A digital signature is a distinct operation defined by a signature algorithm, typically signing a message or its hash; simply reversing textbook RSA encryption does not yield a secure signature.

## 2. How Does Asymmetric Encryption Work?

In a public-key encryption scheme, the sender uses the recipient's public key to produce ciphertext. The recipient uses the matching private key to recover plaintext.

General notation:

\[
c = \operatorname{Enc}(pk, m)
\]

\[
m = \operatorname{Dec}(sk, c)
\]

Where:

- `m` is the plaintext message.
- `pk` is the public key.
- `sk` is the corresponding private key.
- `c` is the ciphertext.
- `Enc` and `Dec` are the scheme's encryption and decryption algorithms.

A secure encryption scheme must use padding/encoding designed for that purpose. Never apply the algorithm's raw mathematical operation directly to arbitrary data.

### RSA

RSA is a public-key algorithm based on modular arithmetic and the difficulty of factoring a large integer into prime factors under appropriate parameters.

High-level RSA key generation:

1. Choose two large prime numbers `p` and `q`.
2. Compute `n = p × q`.
3. Compute Euler's totient `φ(n) = (p - 1)(q - 1)`.
4. Choose public exponent `e` such that `gcd(e, φ(n)) = 1`.
5. Compute `d` as the modular inverse of `e` modulo `φ(n)`, i.e., `e × d ≡ 1 (mod φ(n))`.
6. The public key contains `(n, e)`; the private key contains the necessary secret information, typically `d` and CRT parameters.

In the basic RSA model, the operations take the form:

\[
c = m^e \bmod n
\]

\[
m = c^d \bmod n
\]

This is only the underlying mathematical description. Practical RSA must use a secure padding scheme such as **RSA-OAEP** for encryption or **RSA-PSS** for signatures. Textbook RSA lacks secure padding and should never be used in applications.

RSA typically uses much larger keys than symmetric keys. It is also significantly slower for encrypting bulk data, so it usually processes only small amounts of data, a session secret, or a protocol component.

### Elliptic Curve Cryptography (ECC)

ECC (Elliptic Curve Cryptography) is a family of techniques based on operations over point groups of elliptic curves over finite fields. In some ECC systems, a public key is generated from a private key via scalar point multiplication:

\[
Q = dG
\]

Where `G` is a standardized generator point, `d` is the private scalar, and `Q` is the public point. The inverse problem—finding `d` given `G` and `Q`—is the Elliptic Curve Discrete Logarithm Problem (ECDLP).

ECC supports different purposes:

- **ECDH:** two-party key agreement.
- **ECDSA:** digital signatures.
- **EdDSA**, e.g., Ed25519: digital signatures based on Edwards curves.
- **ECIES** or KEM designs incorporating ECC: hybrid encryption based on public-key mechanisms and symmetric encryption.

Do not say ECC is a single encryption algorithm. ECC is a mathematical foundation for multiple protocols and algorithms serving distinct purposes.

## 3. Key Exchange and Key Agreement

Asymmetric encryption solves sending data to someone with a public key. Yet many protocols need both sides to jointly establish a symmetric session key to encrypt large data volumes.

**Key agreement** allows both sides to combine their own private key with the other party's public information to produce the same shared secret. **Key exchange** is a broader term that may include mechanisms where one party generates a key and securely transmits it to the other.

### Diffie–Hellman (DH)

Diffie–Hellman enables two parties to derive a shared secret over an eavesdropped channel, based on the discrete logarithm problem in a suitable group.

At a high level, both sides agree on public parameters `p` and `g`:

1. An picks secret `a`, computes `A = g^a mod p`, and sends `A` to Bình.
2. Bình picks secret `b`, computes `B = g^b mod p`, and sends `B` to An.
3. An computes `K = B^a mod p`.
4. Bình computes `K = A^b mod p`.

Both obtain the same value because:

\[
K = B^a \bmod p = (g^b)^a \bmod p
= g^{ab} \bmod p
\]

\[
K = A^b \bmod p = (g^a)^b \bmod p
= g^{ab} \bmod p
\]

The value `K` is not used directly as an application key. Both sides typically pass it through a **KDF (Key Derivation Function)** along with context/transcript to produce keys of specific lengths and purposes.

### Small Numerical Example to Understand How Both Compute the Same Secret

Choose illustrative parameters `p = 23`, `g = 5` (these numbers are far too small and completely insecure):

- An picks `a = 6`, computes `A = 5^6 mod 23 = 8`.
- Bình picks `b = 15`, computes `B = 5^15 mod 23 = 19`.
- An computes `K = 19^6 mod 23 = 2`.
- Bình computes `K = 8^15 mod 23 = 2`.

Both receive the same result without transmitting `a`, `b`, or `K` over the network. This example only illustrates the algebraic property, not a configuration for real systems.

### ECDH and ECDHE

ECDH applies the Diffie–Hellman concept over elliptic curve point groups. Each side has a private scalar and public point; combining one's private scalar with the other's public point yields the same shared secret point per protocol rules.

**ECDHE** is ECDH using ephemeral keys for a single session. If the server's long-term private key is later compromised, an attacker still cannot use that private key alone to recover previous session secrets created using ephemeral keys that were properly erased. This property is called **forward secrecy**.

DH/ECDH produces a shared secret yet does not authenticate the peer's identity by itself. This is a critical limitation that protocols must address.

## 4. Man-in-the-Middle Attacks During Key Exchange

Suppose An and Bình perform DH key exchange without authenticating public values. An attacker Minh can sit between them:

1. An sends public value `A`; Minh intercepts it and sends Minh's own public value to Bình.
2. Bình sends public value `B`; Minh intercepts it and sends another public value of Minh's to An.
3. Minh establishes one secret with An and a different secret with Bình.
4. When An sends data encrypted with the first session key, Minh decrypts, reads or modifies the content, and re-encrypts it with the second session key to send to Bình.

```mermaid
sequenceDiagram
    participant A as An
    participant M as Minh (MITM)
    participant B as Bình
    A->>M: Public value A
    M->>B: Public value M_B
    B->>M: Public value B
    M->>A: Public value M_A
    Note over A,M: An and Minh share secret K_AM
    Note over M,B: Minh and Bình share secret K_MB
    A->>M: Data encrypted with K_AM
    M->>B: Data read/modified, encrypted with K_MB
```

Both parties may still derive mathematically strong secret keys, yet neither knows whom they actually share the key with. Therefore, **key secrecy is not synonymous with identity authentication**.

To defeat MITM, a protocol must authenticate keys or the key-exchange transcript. Common approaches include:

- A server digital signature over the key-exchange parameters.
- A digital certificate verified through a trusted CA chain.
- Public-key pinning or distribution over another trusted out-of-band channel in certain systems.
- A pre-shared key (PSK) securely provisioned beforehand and used to authenticate the handshake per the protocol.

## 5. What Is a Digital Signature?

A **digital signature** is a cryptographic mechanism enabling a recipient to verify that:

- The signature was created using the private key corresponding to the public key used for verification.
- The verified content matches what the signer signed, under the algorithm's security assumptions.

Digital signatures support integrity and key-level origin authentication. When the identity bound to the public key is reliably verified, signatures can support signer identity authentication. Digital signatures do not encrypt content on their own, so they provide no confidentiality. A valid signature also does not inherently prove signing time or prevent replay; protocols must include nonces, transcripts, context, or session information inside the signed payload when freshness is needed.

Digital signatures also do not automatically provide absolute legal guarantees of non-repudiation. That depends on how principals are identified, private key protection, key usage access control, signing timestamps, and relevant legal/operational processes.

General workflow:

1. The signer creates message `m`.
2. The signature algorithm uses the private key and message (or its hash per design) to produce signature `σ`.
3. The recipient receives `m`, `σ`, and an authenticated public key.
4. The recipient runs the verify algorithm. A valid result indicates the signature matches that message and public key.

General notation:

\[
\sigma = \operatorname{Sign}(sk, m)
\]

\[
\operatorname{Verify}(pk, m, \sigma) \rightarrow
\{\text{valid},\ \text{invalid}\}
\]

In practice, the algorithm may hash the message internally or require specific preprocessing. For instance, EdDSA defines its own procedure; never manually pre-hash or encode data before calling a library if the API already defines that step.

### Digital Signatures Are Not Encryption

| Goal | Mechanism | Who Can Perform It? |
| --- | --- | --- |
| Keep content confidential for recipient | Encrypt with recipient's public key | Anyone with the recipient's valid public key |
| Recover plaintext | Decrypt with recipient's private key | Holder of the corresponding private key |
| Create signature | Sign with signer's private key | Whoever controls the private key |
| Verify signature | Verify with signer's public key | Anyone with the authenticated public key |

If a message needs both confidentiality and a signature, the system can encrypt for the recipient and sign with the sender's signing key. The protocol must explicitly specify ordering and formatting to avoid validation or interpretation vulnerabilities.

## 6. Cryptographic Hash Functions and Their Role in Signatures

A cryptographic hash function accepts arbitrary-length input and yields a fixed-length output. A suitable hash function requires properties such as:

- **Preimage resistance:** hard to find an input producing a known hash value.
- **Second-preimage resistance:** hard to find a different input producing the same hash value as a given input.
- **Collision resistance:** hard to find any two distinct inputs yielding the same hash value.

For example, SHA-256 outputs a 256-bit digest. Signatures are typically applied to messages via a process involving hashing or internal hashing to handle long messages cleanly and securely.

Not all hash functions remain safe for signatures. MD5 and SHA-1 have known collision weaknesses and should not be used to build new signature systems. Modern choices typically include SHA-256 or SHA-384, depending on the algorithm and applicable standard.

Hashing is not encryption: there is no decryption key to recover plaintext from a digest. Plain hashing also does not authenticate origin because anyone can recompute the digest if they know the content.

## 7. Common Signature Algorithms

### RSA-PSS

RSA-PSS is an RSA-based signature scheme using randomized encoding/padding designed specifically for signatures. When using RSA for new signatures, select appropriate padding and standard libraries; never use raw RSA or invent custom padding.

### ECDSA

ECDSA is a signature algorithm based on elliptic curves. A critical requirement is that the per-signature nonce `k` must be generated properly and never reused or leaked. If the nonce repeats or is predictable, the private key can be recovered.

### EdDSA

EdDSA is a family of signature algorithms based on Edwards curves; Ed25519 is a popular variant. It is designed to be relatively straightforward to use and avoids some common nonce-management pitfalls of ECDSA. Standard libraries and private key protection remain essential.

Never implement RSA, ECDSA, or EdDSA yourself in standard applications. Maintained cryptographic libraries handle encoding, parameter validation, constant-time behavior, and subtle error-prone details.

## 8. Digital Certificates and PKI

A public key is just key material. When receiving a public key over a network, the user does not yet know which server or person it belongs to. An attacker can substitute their own key if the distribution channel is unauthenticated.

A **digital certificate** binds a public key to an identity or domain name according to system policy. In common TLS ecosystems, certificates typically follow the X.509 format and are signed by a Certificate Authority (CA).

An X.509 certificate typically contains:

- Subject or entity identification information.
- Subject Public Key Info (public key and associated algorithm).
- Issuer (the issuing CA).
- Validity period `Not Before` and `Not After`.
- Serial number.
- Subject Alternative Name (SAN), such as domain names covered by the certificate.
- Key Usage and Extended Key Usage, specifying allowed uses for the key/certificate.
- The issuer's digital signature over the certificate contents.

### Public Key Infrastructure (PKI)

**PKI** is the set of policies, roles, procedures, and technologies used to issue, distribute, verify, renew, and revoke public-key certificates.

Common components:

- **Root CA:** the root authority trusted by the operating system or application via a configured trust store.
- **Intermediate CA:** an intermediate authority signed by a root CA or higher-level CA, used to issue end-entity certificates.
- **End-entity certificate:** a certificate for a server, user, or device.
- **Relying party:** the entity receiving the certificate and deciding whether to trust the public key.
- **Trust store:** the collection of root CAs trusted by an OS, browser, or application.

A certificate chain typically looks like:

```text
Root CA (trusted)
   |
   +-- signs Intermediate CA
           |
           +-- signs server certificate api.example.test
```

The client checks the signature at each link, builds a path to a trusted trust anchor, and verifies conditions such as validity period, hostname, intended purpose, CA policies, and revocation status under the active mechanism.

A certificate with a valid signature does not automatically make every connection secure. The client must verify the exact hostname/SAN, validity period, and trust chain; the application must also protect the server's private key.

### Certificate Revocation

A certificate may need to be revoked prior to expiration—for instance, if the private key leaks or issuance data is no longer trustworthy. Common mechanisms include:

- **CRL (Certificate Revocation List):** a list of revoked certificates published by a CA.
- **OCSP (Online Certificate Status Protocol):** a protocol for querying certificate status from a responder service.
- **OCSP stapling:** the server attaches a signed OCSP response during the handshake to reduce direct queries from clients to the CA/OCSP responder.

Revocation checking policies depend on the application, protocol, and environment. Not all clients handle CRL/OCSP identically; you must understand the behavior of the platform in use.

## 9. Hybrid Encryption: Combining Public-Key and Symmetric Cryptography

Asymmetric encryption is convenient for establishing secrets yet is typically slow and unsuitable for encrypting bulk data. Symmetric encryption like AES-GCM or ChaCha20-Poly1305 is faster and suited for session data.

A **KEM (Key Encapsulation Mechanism)** generates and encapsulates a shared secret using a public key. The sender runs encapsulation with the recipient's public key, obtaining a ciphertext and shared secret; the recipient uses their private key for decapsulation to recover the same shared secret. KEMs are often used to establish keys for symmetric encryption. Unlike interactive DH/ECDH where both sides contribute ephemeral keys to agree on a shared secret, KEM encapsulates a secret to a target public key.

**Hybrid encryption** combines both families of mechanisms:

1. Use public-key encryption, a KEM, or key agreement to establish a session secret.
2. Use a KDF to derive symmetric keys from that secret and protocol context.
3. Use AEAD to encrypt and authenticate application data.

```mermaid
flowchart TD
    A[Public key / KEM / Key agreement] --> B[Shared secret or encapsulated key]
    B --> C[KDF: derive session keys]
    C --> D[AEAD key]
    D --> E[Encrypt session data]
    E --> F[Ciphertext + authentication tag]
```

AEAD (Authenticated Encryption with Associated Data) provides both confidentiality and integrity/authenticity verification under a symmetric key. Unencrypted metadata needing protection can be placed into Associated Data.

Hybrid encryption does not solve identity authentication on its own. If the public key or KEM key is unauthenticated, an attacker can still swap keys during setup. Protocols need certificates, signatures, PSKs, or appropriate authentication mechanisms.

## 10. KDFs and Session Key Management

Secrets from DH/ECDH or KEM should generally not be used directly as AEAD keys. A **KDF (Key Derivation Function)** transforms an input secret into one or more keys of appropriate length bound to specific context and purpose.

A good KDF helps:

- Create separate keys per transmission direction or purpose.
- Separate encryption keys, authentication keys, or further derived keys.
- Bind keys to transcript, identities, algorithms, and session information.
- Avoid reusing one key across incompatible protocols or roles.

HKDF is a widely used KDF based on HMAC. In TLS 1.3, HKDF derives traffic secrets and traffic keys across handshake stages.

Session keys require a clear lifecycle: generated via secure randomness or proper key agreement, scoped to bounded usage, rotated as needed, and cleared from memory when no longer needed to the extent supported by the platform.

## 11. How TLS Combines Key Exchange, Certificates, and Digital Signatures

TLS is the protocol protecting data in transit between client and server. In TLS 1.3 with standard certificate authentication and (EC)DHE, components collaborate as follows:

1. Client and server exchange initial messages to agree on version, cipher suite, and matching key share parameters.
2. Both sides use ephemeral Diffie–Hellman (typically ECDHE) to jointly compute the handshake secret.
3. The server sends a `Certificate` containing its public key and identity signed by a CA.
4. The server sends `CertificateVerify`, using the corresponding private key to sign the handshake transcript; the client verifies with the certificate's public key.
5. The client checks the certificate chain, hostname, validity period, and trust conditions.
6. Both sides use HKDF and the transcript to derive handshake keys, then application traffic keys.
7. Application data is protected using AEAD, such as AES-GCM or ChaCha20-Poly1305.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello + ephemeral key share
    S->>C: ServerHello + ephemeral key share
    Note over C,S: Both compute ECDHE secret and derive handshake keys
    S->>C: EncryptedExtensions + Certificate
    S->>C: CertificateVerify (transcript signature)
    S->>C: Finished
    Note over C: Verify chain, hostname, and signature
    C->>S: Finished
    Note over C,S: Derive application traffic keys
    C->>S: Application data protected by AEAD
    S->>C: Application data protected by AEAD
```

This is a high-level flow for a TLS 1.3 handshake using certificate authentication. TLS 1.3 also supports PSK/resumption and other variants; exact messages can vary by mode.

TLS 1.3 no longer uses legacy RSA key transport to encrypt a pre-master secret as in older TLS configurations. RSA may still be used for certificate/handshake signatures where supported, while key agreement generally uses (EC)DHE or PSK.

## 12. Confidentiality, Integrity, and Authentication Are Distinct Goals

A secure channel must combine multiple properties:

| Property | Question | Common Mechanisms |
| --- | --- | --- |
| Confidentiality | Can outsiders read the data? | Properly used symmetric or asymmetric encryption. |
| Integrity | Can data be altered undetected? | MAC, AEAD, or digital signatures. |
| Authentication | Who are we communicating with, or who created the data? | Certificates, signatures, PSK, or other authentication mechanisms. |
| Forward secrecy | Will future leakage of long-term keys expose past sessions? | Ephemeral DH/ECDH and proper erasure of ephemeral keys. |
| Replay protection | Can old messages be resent to trigger side effects? | Nonce, sequence numbers, timestamps, or protocol session state. |

Digital signatures authenticate origin at the key level and protect integrity, yet provide no confidentiality. Public-key encryption keeps data confidential for the recipient, yet if the public key is substituted, the sender may encrypt for an attacker. DH/ECDH creates a shared secret yet does not authenticate who is participating in establishing the key.

## 13. Private Key Management and Certificate Lifecycle

System security relies on protecting private keys. If a server's private key is copied, an attacker can forge signatures or perform operations permitted by that key, depending on the protocol and key type.

Key management principles:

- Generate keys using the OS or a trusted library's CSPRNG.
- Restrict private key read permissions and keep keys out of source code, container images, logs, or public repositories.
- Use HSMs, TPMs, or key management services when risk levels and operational requirements warrant them.
- Distinguish signing keys, encryption keys, CA keys, and session keys; never reuse them arbitrarily.
- Maintain controlled backup, rotation, renewal, and revocation processes.
- When key compromise is suspected, revoke affected certificates, generate new keys, and investigate impact scope.

Private keys should not be sent to external parties. If multiple servers must share an identity, design proper provisioning/delegation mechanisms rather than copying secret keys carelessly.

## 14. Common Implementation Mistakes

- **Using unauthenticated public keys:** attackers can swap keys and execute MITM attacks.
- **Confusing signatures with encryption:** signatures do not make content confidential; encryption does not prove who sent content.
- **Using unpadded or legacy-padded RSA:** can introduce critical vulnerabilities. Use RSA-OAEP for encryption and RSA-PSS for signatures where appropriate.
- **Reusing ECDSA nonces:** can leak the private key.
- **Designing custom protocols:** easily misses transcript authentication, identity binding, domain separation, or replay protection.
- **Using obsolete algorithms/hashes:** MD5, SHA-1, and weak key configurations are unsuitable for new systems.
- **Skipping hostname/SAN verification:** a certificate has a valid signature yet does not represent the server the client intended to connect to.
- **Ignoring certificate validity or status:** may continue trusting expired or revoked keys depending on application policy.
- **Storing private keys insecurely:** keys can leak via file permissions, logs, repositories, or backups.
- **Reusing session keys too long:** expands blast radius on compromise and may violate algorithm usage limits.

In real applications, use maintained TLS and cryptographic libraries. Avoid writing algorithms yourself or assembling primitives into custom protocols.

## 15. Example: Choosing Mechanisms by Goal

| Need | Appropriate Approach |
| --- | --- |
| Send a small secret to a recipient with an authenticated public key | Public-key encryption with a secure scheme such as RSA-OAEP or suitable KEM. |
| Two servers need to establish authenticated session keys | (EC)DHE combined with signatures/certificates or PSK per protocol. |
| Publish software so users can verify origin | Sign artifacts with a private signing key; distribute public key/certificate via a trusted channel. |
| Verify a file was not modified and who signed it | Digital signature over the artifact or digest in a standard format. |
| Encrypt bidirectional bulk data streams | Derive traffic keys and use symmetric AEAD. |
| Connect to APIs over public networks | Properly configured TLS verifying certificates and hostnames. |

### Example: Signing and Verifying a Software Package

1. The publisher computes the software package's digest per the chosen format procedure.
2. The signing tool uses the private signing key to create a signature.
3. The publisher distributes the package, signature, and public key/certificate info.
4. The client verifies the certificate or public key per trust policy.
5. The client verifies the signature over the exact artifact/digest.
6. Only when the signature is valid and the key identity is trusted per policy does the client treat the package as coming from the expected publisher.

If both the package and public key are downloaded from the same unauthenticated server, an attacker controlling that server can replace both. Therefore, the trust anchor must be distributed or verified over an independent trusted channel.

## 16. Summary of How the Three Mechanisms Work Together

```mermaid
flowchart TD
    A[Authenticated public key] --> B[Key exchange / key agreement]
    B --> C[Shared secret]
    C --> D[KDF]
    D --> E[Symmetric session keys]
    E --> F[AEAD protects data]
    G[Private signing key] --> H[Signature on transcript or message]
    H --> I[Public key / certificate for verification]
    I --> J[Peer authentication and integrity]
    J --> B
```

Asymmetric encryption, key exchange, and digital signatures solve different parts of the problem. Public-key encryption protects secrets sent to a private key holder; DH/ECDH creates shared secrets; signatures and certificates bind public keys to identities and authenticate exchanged data. KDFs and AEAD then provide session keys to protect actual data.

## Key Takeaways

- Public keys can be distributed; private keys must be protected. Key pairs support different purposes depending on the algorithm.
- Asymmetric encryption protects confidentiality for the recipient yet requires public-key authentication to prevent MITM.
- Practical RSA requires secure padding: RSA-OAEP for encryption, RSA-PSS for signatures; never use textbook RSA.
- DH/ECDH establishes a shared secret over eavesdropped channels; KDFs derive session keys from that secret.
- ECDHE uses ephemeral keys and can provide forward secrecy when ephemeral keys are properly managed and erased.
- Key exchange does not authenticate identity on its own. Signatures, certificates, or PSKs authenticate the handshake.
- Digital signatures are created with a private key and verified with a public key; signatures support integrity and key-level origin authentication, not confidentiality.
- X.509 certificates and PKI bind public keys to identities via CA chains; clients must verify chains, hostnames, validity periods, and trust policies.
- Hybrid encryption uses public-key mechanisms to establish secrets, KDFs to derive keys, and symmetric AEAD to protect bulk data.
- TLS combines key exchange, certificates/signatures, and AEAD; use standard libraries instead of inventing custom cryptographic protocols.
